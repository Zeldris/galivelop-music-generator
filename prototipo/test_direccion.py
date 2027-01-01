"""Pruebas de la puerta de Dirección, el registro de Escuchas y los avisos (direccion.py); sin audio."""
import contextlib
import copy
import datetime
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import direccion  # noqa: E402

LOG = Path("docs/records/escuchas.jsonl")
def scenes(first=None, second=None):
    """Dos escenas que valen, con los cambios que se pidan en cada una."""
    rows = [{"de": 0, "a": 1.5, "pasa": "abre", "manda": "ambiente", "energia": 6, "musica": "un golpe"},
            {"de": 1.5, "a": 3, "pasa": "habla", "manda": "voz", "energia": 3, "musica": "un pedal"}]
    for row, change in zip(rows, (first, second)):
        row.update(change or {})
    return rows


CLOSED = {"imagen": {"estado": "cerrado", "fecha": "2026-12-23", "fuente": "hilo de X"}, "voz": {"estado": "no lleva", "motivo": "sin narrador"},
          "efectos": {"estado": "cerrado", "fecha": "2026-12-23", "fuente": "hilo de X"}}
SHEET = {
    "id": "X", "video": {"ruta": "v.mp4", "visto": "2026-12-23"}, "funcion": "que pese", "vetos": [],
    "muestras": [
        {"id": "a", "direccion": "Una.", "fuera_de_lo_conocido": False, "ficha": "a.json"},
        {"id": "b", "direccion": "Otra", "fuera_de_lo_conocido": False, "huella": "b" * 64, "segundos": 30},
        {"id": "c", "direccion": "La rara: señal y ñu", "fuera_de_lo_conocido": True, "ficha": "c.json"},
    ],
    "eleccion": {"muestra": "c", "fecha": "2026-12-23", "palabras": "esta"},
    "escenas": scenes(second={"a": 60}), "materiales": CLOSED,
}


def card(digest, seconds=30):
    """Lo que la puerta mira de una Ficha de tomas.py."""
    return {"huellas_audio": {"original": "0" * 64, "wav": digest * 64}, "final": {"segundos": seconds}}


CAUSE = {"que": "no gusta", "sin_medir": "es de gusto"}
# Los rechazos anteriores a GVMG-13, sin `causas`: el Registro solo crece y se quedan como están.
BEFORE_CAUSES = sorted(
    [("2026-12-23", "P-nqezbg", "A"), ("2026-12-23", "P-ghffwg", "vals desde el plan P-ghffwg")]
    + [("2026-12-23", "P-ghffwg", f"muestra-{n}") for n in (1, 2, 3, 4)]
    + [("2026-12-24", "P-ghffwg", f"muestra-{n}") for n in (5, 6, 7, 8)]
    + [("2026-12-25", "P-nqezbg", f"eco-{n}") for n in "ABC"]
    + [("2026-12-25", "P-b9n7r3", f"A-{n}") for n in (1, 2, 3)])


def heard(verdict="elegida", sample="c", encargo="X"):
    entry = {"fecha": "2026-12-23", "encargo": encargo, "muestra": sample, "veredicto": verdict, "palabras": "esta", "ambito": "este vídeo"}
    return dict(entry, causas=[dict(CAUSE)]) if verdict == "rechazada" else entry


def without_causes(entries):
    return sorted((e["fecha"], e["encargo"], e.get("muestra") or e.get("pieza")) for e in entries
                  if e["veredicto"] == "rechazada" and "causas" not in e)


def make_project(folder, sheet=SHEET, entries=(heard(),), name="X"):
    """Una carpeta como el repo: encargos/<id>.json, su hoja, las fichas y el registro. Devuelve el archivo del encargo."""
    root = Path(folder)
    order = root / "encargos" / f"{name}.json"
    order.parent.mkdir(parents=True, exist_ok=True)
    order.write_text('{"muestra": "c", "pieza_s": 60}')
    for sample in "ac":
        (order.parent / f"{sample}.json").write_text(json.dumps(card(sample)))
    if sheet is not None:
        (order.parent / f"{name}.direccion.json").write_text(sheet if isinstance(sheet, str) else json.dumps(sheet), encoding="utf-8")
    for entry in entries:
        direccion.append_listening(root / LOG, entry)
    return order


def as_repo(folder):
    """La carpeta hace de repo: de ella salen el registro y las hojas."""
    return mock.patch.multiple(direccion, ROOT=Path(folder), LOG=Path(folder) / LOG)


class Temporary(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        repo = as_repo(self.root)
        repo.start()
        self.addCleanup(repo.stop)

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = direccion.main([str(a) for a in args])
        return code, out.getvalue() + err.getvalue()


class Gate(Temporary):
    def message(self, change=lambda s: None, entries=(heard(),), seconds=60, kind=None):
        sheet = copy.deepcopy(SHEET)
        change(sheet)
        with tempfile.TemporaryDirectory() as folder, as_repo(folder):
            return direccion.refusal(make_project(folder, sheet, entries), "X", seconds, kind)

    def refused(self, reason, *args, **kwargs):
        message = self.message(*args, **kwargs)
        self.assertIsNotNone(message)
        self.assertIn(reason, message)

    def test_complete_sheet_passes(self):
        self.assertIsNone(self.message())

    def test_missing_sheet_says_where_and_how(self):
        message = direccion.refusal(make_project(self.root, None, ()), "X", 60)
        self.assertIn("X.direccion.json", message)
        self.assertIn("no existe la hoja", message)

    def test_unreadable_sheet(self):
        for content, reason in (("", "no se puede leer"), ("{", "no se puede leer"), ("[]", "no es un objeto"), ("null", "no es un objeto")):
            with self.subTest(content), tempfile.TemporaryDirectory() as folder, as_repo(folder):
                self.assertIn(reason, direccion.refusal(make_project(folder, content, ()), "X", 60))

    def test_every_field(self):
        for change, reason in (
            (lambda s: s.update(id="Y"), "`id` tiene que ser «X»"),
            (lambda s: s.update(video=None), "di por qué en `sin_video`"),
            (lambda s: s["video"].pop("visto"), "`video` lleva"),
            (lambda s: s["video"].update(visto="ayer"), "`video` lleva"),
            (lambda s: s["video"].update(visto="2026-13-01"), "`video` lleva"),
            (lambda s: s.update(funcion="  "), "falta `funcion`"),
            (lambda s: s.update(vetos=[{"que": "batería"}]), "`vetos`"),
            (lambda s: s.pop("vetos"), "`vetos`"),
            (lambda s: s.update(muestras=None), "`muestras` tiene que ser una lista"),
            (lambda s: s["muestras"].append("d"), "la muestra 4"),
            (lambda s: s["muestras"][0].pop("ficha"), "la muestra 1"),
            (lambda s: s["muestras"][0].update(direccion=7), "la muestra 1"),
            (lambda s: s["muestras"][1].update(id="a"), "mismo `id`"),
        ):
            with self.subTest(reason):
                self.refused(reason, change)

    def test_only_the_sheets_of_the_list_go_without_the_new_fields(self):
        def message(name, *without, **changes):
            with tempfile.TemporaryDirectory() as folder, as_repo(folder):
                sheet = {key: value for key, value in dict(SHEET, id=name, **changes).items() if key not in without}
                return direccion.refusal(make_project(folder, sheet, (heard(encargo=name),), name), name, 60)
        # La fecha de la elección no exime a nadie: la de aquí es anterior a la regla.
        self.assertIn("falta `materiales`", message("X", "materiales") or "PASA")
        self.assertIn("faltan las `escenas`", message("X", "escenas") or "PASA")
        self.assertIsNone(message("X"))
        self.assertIsNone(message("P-rcq2hn", "materiales", "escenas"))
        waiting = dict(CLOSED, imagen={"estado": "pendiente", "falta": "la caída animada"})
        for name in ("X", "P-rcq2hn"):        # si los lleva, se miran aunque la hoja sea anterior
            self.assertIn("`materiales`, imagen: pendiente (la caída animada). Pide el definitivo", message(name, materiales=waiting) or "PASA")

    def test_nothing_is_closed_nor_chosen_in_the_future(self):
        today = datetime.date.today()
        tomorrow = (today + datetime.timedelta(days=1)).isoformat()

        def closed(date):
            return direccion.material_problems(dict(CLOSED, voz={"estado": "cerrado", "fecha": date, "fuente": "x"}))
        self.assertEqual(closed(today.isoformat()), [])
        self.assertIn(f"voz: «cerrado» con `fecha` {tomorrow}, posterior a hoy", "; ".join(closed(tomorrow)))
        self.refused(f"`eleccion`: su `fecha`, {tomorrow}, es posterior a hoy", lambda s: s["eleccion"].update(fecha=tomorrow))

    def test_every_material_says_its_state_and_what_goes_with_it(self):
        self.assertEqual(direccion.material_problems(CLOSED), [])
        for name, row, reason in (
            ("voz", None, "voz: falta su `estado`, uno de cerrado, pendiente, no lleva"),
            ("voz", {"estado": "casi"}, "voz: falta su `estado`"),
            ("voz", {"estado": ["cerrado"]}, "voz: falta su `estado`"),
            ("imagen", {"estado": "cerrado", "fuente": "x"}, "imagen: «cerrado» lleva `fecha` y `fuente` (AAAA-MM-DD); falta o no vale: fecha"),
            ("imagen", {"estado": "cerrado", "fecha": "2026-12-31", "fuente": " "}, "falta o no vale: fuente"),
            ("efectos", {"estado": "pendiente"}, "efectos: «pendiente» lleva `falta`"),
            ("efectos", {"estado": "no lleva"}, "efectos: «no lleva» lleva `motivo`"),
            ("voz", {"estado": "cerrado", "fecha": "2026-12-23", "fuente": "x", "falta": "el final"}, "voz: dice «cerrado» y lleva `falta`"),
            ("vos", {}, "claves que no se conocen: vos"),
        ):
            with self.subTest(reason):
                found = direccion.material_problems({**CLOSED, name: row})
                self.assertEqual(len(found), 1, found)
                self.assertIn(reason, found[0])

    def test_a_script_passes_the_whole_gate(self):
        path = make_project(self.root).with_name("X.direccion.json")
        self.assertIsNone(direccion.script_refusal(path))
        self.assertIsNone(direccion.script_refusal(path, "c"))
        self.assertIn("la elegida es «c» y esta pieza nace de «a»", direccion.script_refusal(path, "a") or "PASA")
        for content, reason in ((json.dumps(dict(SHEET, eleccion=None)), "falta la `eleccion`"), ("{", "no se puede leer"), ("[]", "no es un objeto")):
            path.write_text(content)
            with self.subTest(reason):
                self.assertIn(reason, direccion.script_refusal(path, "c") or "PASA")

    def test_the_sheets_chosen_before_the_rule_do_not_change(self):
        # Sobre copias sin los campos nuevos, y con lo que daban antes de la regla: añadirlos un día no rompe esto.
        outside = "falta una muestra fuera de lo conocido (`fuera_de_lo_conocido`: true)"
        before = {name: [] for name in direccion.EARLIER_SHEETS}
        before["P-rcq2hn"] = [outside]
        before["P-b9n7r3"] = [outside, "la última elegida del registro de Escuchas es «A-5-corregida» y la hoja dice «base-A-madera»: apunta la buena con "
                                       "`direccion.py elegir`"]
        folder = HERE.parent / "encargos"
        entries = direccion.read_log(HERE.parent / LOG)
        for name, expected in before.items():
            with self.subTest(name):
                sheet = json.loads((folder / f"{name}.direccion.json").read_text(encoding="utf-8"))
                for key in ("materiales", "escenas"):
                    sheet.pop(key, None)
                self.assertEqual(direccion.sheet_problems(sheet, name, entries, folder), expected)

    def test_scenes(self):
        self.assertIsNone(self.message(lambda s: s.update(escenas=scenes(second={"a": 60}))))
        self.assertIsNone(self.message(lambda s: s.update(escenas=scenes({"a": 1.5000000001}, {"a": 60}))))

    def test_scenes_are_a_non_empty_list(self):
        for value in ([], {}, None, "x"):
            with self.subTest(value=value):
                self.refused("`escenas` es una lista con al menos una fila", lambda s: s.update(escenas=value))
        self.refused("la escena 1 no es un objeto", lambda s: s.update(escenas=[7]))

    def refused_scene(self, reason, *changes):
        with self.subTest(reason=reason, changes=changes):
            self.refused(reason, lambda s: s.update(escenas=scenes(*changes)))

    def test_scene_keys_are_exact(self):
        self.refused("la escena 1 lleva justo las claves de, a, pasa, manda, energia, musica; sobran: nota",
                     lambda s: s.update(escenas=scenes({"nota": "x"})))

        def drop(sheet):
            sheet["escenas"] = scenes()
            del sheet["escenas"][1]["musica"]
        self.refused("la escena 2 lleva justo las claves de, a, pasa, manda, energia, musica; faltan: musica", drop)

    def test_scene_times_are_finite_numbers(self):
        for key in ("de", "a"):
            for value in ("1", None, True, float("nan"), float("inf"), 10 ** 400):
                self.refused_scene("la escena 1: `de` y `a` son números de segundos", {key: value})

    def test_scene_starts_before_it_ends(self):
        for end in (0, -1):
            self.refused_scene("la escena 1: `de` tiene que ser menor que `a`", {"a": end})

    def test_scenes_start_at_zero(self):
        self.refused_scene("la escena 1 empieza en 0.5 s: la primera empieza en 0", {"de": 0.5})

    def test_scenes_have_no_gaps_nor_overlaps(self):
        for start in (1.6, 1.4):
            self.refused_scene(f"la escena 2 empieza en {start} s: la anterior acaba en 1.5 s, y no puede haber huecos ni solapes",
                               {}, {"de": start})

    def test_scene_lead(self):
        for value in ("tambor", "", None, ["voz"]):
            self.refused_scene("la escena 1: `manda` no es uno de voz, musica, ambiente, efecto, silencio", {"manda": value})

    def test_scene_energy(self):
        for value in (-1, 11, 5.0, True, "5"):
            self.refused_scene("la escena 1: `energia` es un entero de 0 a 10", {"energia": value})

    def test_scene_single_peak(self):
        self.refused_scene("las escenas 1, 2 comparten la energía máxima (6): el máximo es uno solo", {}, {"energia": 6})

    def test_scene_texts(self):
        for key in ("pasa", "musica"):
            for value in ("", " \u200b", 7):
                self.refused_scene(f"la escena 1: `{key}` es un texto que no puede estar vacío", {key: value})

    def test_scenes_of_the_opening(self):
        sheet = json.loads((HERE.parent / "encargos" / "P-hfva98.direccion.json").read_text(encoding="utf-8"))
        self.assertEqual(direccion.scene_problems(sheet["escenas"]), [])

    def test_no_video_with_a_reason_passes(self):
        self.assertIsNone(self.message(lambda s: s.update(video=None, sin_video="es un pódcast")))

    def test_two_different_directions(self):
        self.assertIsNone(self.message(lambda s: s["muestras"].pop(0)))
        self.refused("hacen falta 2 muestras con `direccion` distinta y hay 1", lambda s: s.update(muestras=s["muestras"][2:]))
        self.refused("hay 0", lambda s: s.update(muestras=[]))

    def test_the_same_direction_written_twice_counts_once(self):
        def two(first, second):
            def change(sheet):
                sheet["muestras"] = sheet["muestras"][1:]
                for sample, direction in zip(sheet["muestras"], (first, second)):
                    sample["direccion"] = direction
            return change
        for copy_of_first in ("una", "  UNA ", "Una!", "U\u200bna", "\ufeffÚna"):
            with self.subTest(copy_of_first):
                self.refused("hay 1", two("una", copy_of_first))
        self.refused("hay 1", two("Canción", unicodedata.normalize("NFD", "canción")))
        self.refused("hay 1", two("Canción", "Cancion"))
        self.refused("la muestra 1 lleva", lambda s: s["muestras"][0].update(direccion="\u200b"))

    def test_one_outside_the_known(self):
        self.refused("fuera de lo conocido", lambda s: s["muestras"][2].update(fuera_de_lo_conocido=False))
        self.refused("fuera de lo conocido", lambda s: s["muestras"][2].update(fuera_de_lo_conocido="true"))

    def test_the_choice(self):
        self.refused("falta la `eleccion`", lambda s: s.update(eleccion=None))
        self.refused("`eleccion` lleva", lambda s: s["eleccion"].update(palabras=""))
        self.refused("«z», no está", lambda s: s["eleccion"].update(muestra="z"))

    def test_choice_without_a_listening(self):
        for entries in ((), (heard(encargo="Y"),), (heard("rechazada", "a"),), (heard("aprobada"),)):
            with self.subTest(entries=entries):
                self.refused("no tiene la elección de «c»", entries=entries)

    def test_the_last_chosen_sample_is_the_one_of_the_sheet(self):
        self.refused("la última elegida del registro de Escuchas es «b» y la hoja dice «c»", entries=(heard(), heard(sample="b")))
        self.assertIsNone(self.message(entries=(heard(sample="b"), heard(), heard("rechazada", "b"))))
        # Elegir entre las Tomas de la pieza entera no cambia de Dirección.
        whole = {key: value for key, value in heard().items() if key != "muestra"}
        self.assertIsNone(self.message(entries=(heard(), dict(whole, pieza="X-2"))))

    def test_the_sheet_repeats_the_words_and_the_date_of_the_log(self):
        self.refused("no coincide con el registro de Escuchas (palabras)", lambda s: s["eleccion"].update(palabras="otra cosa"))
        self.refused("no coincide con el registro de Escuchas (fecha)", lambda s: s["eleccion"].update(fecha="2026-12-22"))

    def test_the_order_comes_from_the_chosen_sample(self):
        for content, reason in (("{}", "no nace de ninguna Muestra"), ('{"muestra": " "}', "no nace de ninguna Muestra"), ("[]", "no nace de ninguna"),
                                ('{"muestra": "a"}', "nace de la muestra «a» y la elegida es «c»"), ("{", "no se puede leer")):
            with self.subTest(content):
                order = make_project(self.root)
                order.write_text(content)
                self.assertIn(reason, direccion.refusal(order, "X", 60) or "PASA")

    def test_one_log_wherever_the_order_is(self):
        # Con una copia del código y sin sustituir nada: el registro es el del repo en el que está direccion.py.
        order = make_project(self.root / "encargos" / "tarkor", dict(SHEET, eleccion=None), ())
        script = self.root / "prototipo" / "direccion.py"
        script.parent.mkdir()
        shutil.copy(HERE / "direccion.py", script)
        def run(*args):
            done = subprocess.run([sys.executable, str(script), *map(str, args)], capture_output=True, text=True)
            return done.returncode, done.stderr
        said = ("--muestra", "c", "--palabras", "esta", "--ambito", "este vídeo")
        gate = ("puerta", order, "--id", "X", "--segundos", 60)
        self.assertEqual(run("elegir", order.with_name("X.direccion.json"), *said), (0, ""))
        self.assertEqual([path.relative_to(self.root) for path in self.root.rglob("escuchas.jsonl")], [LOG])
        self.assertEqual(run(*gate), (0, ""))
        self.assertEqual(run("escucha", "--encargo", "X", "--veredicto", "rechazada", *said, "--causa-sin-medir", "no", "gusto"), (0, ""))
        code, text = run(*gate)
        self.assertEqual(code, 3)
        self.assertIn("es «rechazada»", text)

    def test_the_audio_of_each_sample(self):
        first = lambda **fields: lambda s: s["muestras"][0].update(fields)
        for change, reason in (
            (first(ficha="no.json"), "la muestra 1: no existe la ficha"),
            (first(ficha="no.json", huella="a" * 64), "deja solo `huella`"),
            (first(ficha="X.json"), "no lleva `final.segundos`"),
            (first(ficha=None, huella="abc"), "la muestra 1: `huella` no es el sha256"),
            (first(huella="d" * 64), "la muestra 1: `huella` no es la del WAV"),
            (first(ficha="c.json"), "el mismo audio"),
            (first(ficha=None, huella="C" * 64), "el mismo audio"),
        ):
            with self.subTest(reason):
                self.refused(reason, change)
        alone = dict(ficha=None, huella="a" * 64)
        self.assertIsNone(self.message(first(**alone, segundos=30)))
        for seconds in (None, "30", True, 0, float("nan")):
            self.refused("la muestra 1: con `huella` sola lleva `segundos`", first(**alone, segundos=seconds))
        self.refused("la muestra 1: dura 46 s, y una muestra dura 45 s o menos", first(**alone, segundos=46))
        order = make_project(self.root)
        for seconds, passes in ((45, True), (45.1, False), ("30", False)):
            (order.parent / "a.json").write_text(json.dumps(card("a", seconds)))
            message = direccion.refusal(order, "X", 60)
            self.assertEqual(message is None, passes, message)
            self.assertIn("" if passes else "una muestra dura 45 s o menos", message or "")

    def test_the_last_verdict_counts(self):
        self.assertIsNone(self.message(entries=(heard("rechazada"), heard())))
        self.assertIsNone(self.message(entries=(heard(), heard("rechazada"), heard("aprobada"))))
        self.refused("es «rechazada»", entries=(heard(), heard("rechazada")))

    def test_broken_log_line_closes_the_gate(self):
        order = make_project(self.root)
        with open(direccion.LOG, "a") as log:
            log.write('\n{"fecha": \n')
        self.assertIn("línea 3: no es JSON", direccion.refusal(order, "X", 60))
        direccion.LOG.write_text('{"fecha": "2026-12-23"}\n')
        self.assertIn("línea 1: falta `encargo`", direccion.refusal(order, "X", 60))
        direccion.LOG.write_bytes(b"\xff\n")
        self.assertIn("no es UTF-8", direccion.refusal(order, "X", 60))

    def test_short_sample_needs_no_sheet(self):
        order = make_project(self.root, None, ())
        order.write_text('{"pieza_s": 120}')
        for seconds in (1, 45):
            self.assertIsNone(direccion.refusal(order, "X", seconds, "muestra"))
        for seconds, kind in ((45.1, "muestra"), (30, None), (30, "pieza"), (0, "muestra"), (float("nan"), "muestra"),
                              ("30", "muestra"), (True, "muestra")):
            with self.subTest(seconds=seconds, kind=kind):
                self.assertIsNotNone(direccion.refusal(order, "X", seconds, kind))

    def test_a_sample_as_long_as_the_piece_is_the_piece(self):
        order = make_project(self.root, None, ())
        order.write_text('{"pieza_s": 36.6}')
        self.assertIsNone(direccion.refusal(order, "X", 18.3, "muestra"))
        for seconds in (36.6, 36, 18.5):
            with self.subTest(seconds=seconds):
                message = direccion.refusal(order, "X", seconds, "muestra") or "PASA"
                self.assertIn(f"X no es una muestra: dura {seconds:g} s y la pieza entera, 36.6", message)
                self.assertIn("45 s o menos, y como mucho la mitad de la pieza (18.3 s de 36.6)", message)

    def test_no_sample_without_the_length_of_the_piece(self):
        # Con hoja o sin ella, y se llame como se llame el encargo.
        for name, folder in (("X", ""), ("x", ""), ("X_2", ""), ("X.2", ""), ("X-2", "tarkor"), ("apertura", "")):
            order = make_project(self.root, SHEET).parent / folder / f"{name}.json"
            order.parent.mkdir(exist_ok=True)
            for given in ({}, {"pieza_s": None}, {"pieza_s": "60"}, {"pieza_s": True}, {"pieza_s": 0}, {"pieza_s": float("inf")}, []):
                order.write_text(json.dumps(given))
                with self.subTest(name=name, given=given):
                    message = direccion.refusal(order, name, 20, "muestra") or "PASA"
                    self.assertIn("no se sabe cuánto dura la pieza entera", message)
                    self.assertIn('`"pieza_s": 60`', message)
        order.write_text("{")
        self.assertIn("su encargo no se puede leer", direccion.refusal(order, "X", 20, "muestra") or "PASA")
        self.assertIn("su encargo no se puede leer", direccion.refusal(self.root / "no.json", "X", 20, "muestra") or "PASA")

    def test_the_sample_orders_already_made_only_while_unchanged(self):
        for name in direccion.EARLIER_SAMPLES:
            with self.subTest(name):
                order = HERE.parent / "encargos" / f"{name}.json"
                self.assertIsNone(direccion.refusal(order, name, 45, "muestra"))
                changed = self.root / order.name
                changed.write_text(order.read_text(encoding="utf-8") + "\n", encoding="utf-8")
                self.assertIn("no se sabe cuánto dura", direccion.refusal(changed, name, 45, "muestra") or "PASA")

    def test_what_may_be_generated_is_accepted_once_measured(self):
        order = make_project(self.root, dict(SHEET, escenas=scenes(second={"a": 25.5})))
        order.write_text('{"muestra": "c", "pieza_s": 25.5}')
        for seconds, passes in ((12.75, True), (13, False)):
            with self.subTest(seconds):
                (order.parent / "c.json").write_text(json.dumps(card("c", round(seconds, 1))))        # como `tomas.measure`
                for message in (direccion.refusal(order, "X", seconds, "muestra"), direccion.refusal(order, "X", 25.5)):
                    self.assertEqual(message is None, passes, message)
                    self.assertIn("" if passes else "la mitad de la pieza (12.75 s de 25.5)", message or "")

    def test_only_the_chosen_sample_has_to_fit_in_half_the_piece(self):
        def long(number):
            def change(sheet):
                sheet["muestras"][number].update(ficha=None, huella="e" * 64, segundos=36.6)
            return change
        self.assertIsNone(self.message(long(0)))
        self.refused("la elegida, «c», dura 36.6 s y la pieza, 60: una muestra dura 45 s o menos, y como mucho la mitad de la pieza (30 s de 60)", long(2))

    def test_the_missing_samples_say_how_long_they_may_be(self):
        self.refused("genera muestras de 45 s o menos, y como mucho la mitad de la pieza (30 s de 60)", lambda s: s.update(muestras=[]))

    def test_earlier_order_only_while_unchanged(self):
        order = HERE.parent / "encargos" / "D-lofi.json"
        self.assertIsNone(direccion.refusal(order, "D-lofi", 60))
        changed = self.root / "D-lofi.json"
        changed.write_text(order.read_text().replace("74", "80"))
        self.assertIn("no existe la hoja", direccion.refusal(changed, "D-lofi", 60))

    def test_the_sheet_of_the_pending_request_is_well_formed(self):
        # Hoy le faltan muestras y elección; lo demás tiene que estar bien ahora y cuando las tenga.
        message = direccion.refusal(HERE.parent / "encargos" / "P-ghffwg.plan.json", "P-ghffwg", 70.4)
        # El plan es el vals rechazado: no nace de ninguna Muestra y no se genera nunca, se elija lo que se elija.
        self.assertIn("no nace de ninguna Muestra", message)
        for wrong in ("no existe la hoja", "no se puede leer", "`id`", "`video`", "`funcion`", "`vetos`", "la muestra "):
            self.assertNotIn(wrong, message)

    def test_cli_gate(self):
        order = make_project(self.root)
        self.assertEqual(self.run_cli("puerta", order, "--id", "X", "--segundos", 60), (0, ""))
        waiting = dict(CLOSED, efectos={"estado": "pendiente", "falta": "el trueno"})
        order.with_name("X.direccion.json").write_text(json.dumps(dict(SHEET, materiales=waiting)))
        code, text = self.run_cli("puerta", order, "--id", "X", "--segundos", 60)
        self.assertEqual(code, 3)
        self.assertIn("efectos: pendiente (el trueno)", text)
        code, text = self.run_cli("puerta", order, "--id", "Y", "--segundos", 60)
        self.assertEqual(code, 3)
        self.assertIn("No se genera la pieza entera de Y", text)


class Log(Temporary):
    def listen(self, *extra, causes=("--causa-sin-medir", "no gusta", "es de gusto")):
        return self.run_cli("escucha", "--encargo", "X", "--veredicto", "rechazada", *causes,
                            "--ambito", "el vídeo de la balanza", "--fecha", "2026-12-23", *extra)

    def test_append_only_and_unicode(self):
        make_project(self.root, entries=())
        log = direccion.LOG
        self.assertEqual(self.listen("--pieza", "vals", "--palabras", "suena a niño «aprendiendo»")[0], 0)
        first = log.read_bytes()
        log.write_bytes(first.rstrip(b"\n"))
        self.assertEqual(self.listen("--muestra", "a", "--palabras", "no 🙂")[0], 0)
        self.assertTrue(log.read_bytes().startswith(first))
        self.assertIn("niño".encode(), first)
        self.assertEqual([e["palabras"] for e in direccion.read_log(log)], ["suena a niño «aprendiendo»", "no 🙂"])

    def test_refused_entries_write_nothing(self):
        for extra in (("--palabras", "no"), ("--palabras", " ", "--pieza", "p"), ("--palabras", "no", "--pieza", "p", "--muestra", "a")):
            with self.subTest(extra):
                self.assertEqual(self.listen(*extra)[0], 1)
                self.assertFalse(direccion.LOG.exists())

    def test_a_sample_that_is_not_in_the_sheet(self):
        self.assertIn("no hay hoja X.direccion.json", self.listen("--muestra", "c", "--palabras", "no")[1])
        make_project(self.root, entries=())
        for sample in ("C", "c ", ""):
            with self.subTest(sample):
                code, text = self.listen("--muestra", sample, "--palabras", "no")
                self.assertEqual(code, 1)
                self.assertIn(f"«{sample}» no está en las `muestras`", text)
        self.assertFalse(direccion.LOG.exists())

    def test_a_rejection_without_causes_is_not_written(self):
        code, said = self.listen("--pieza", "p", "--palabras", "no", causes=())
        self.assertEqual(code, 1)
        self.assertIn("un rechazo lleva sus `causas`", said)
        self.assertFalse(direccion.LOG.exists())

    def test_the_shape_of_the_causes(self):
        rejected = heard("rechazada")
        for causes, reason in (
            ([], "al menos una causa"),
            ({"que": "x"}, "al menos una causa"),
            ("x", "al menos una causa"),
            (["x"], "la causa 1 no es un objeto"),
            ([{"sin_medir": "x"}], "la causa 1 no dice `que`"),
            ([CAUSE, {"que": " ", "sin_medir": "x"}], "la causa 2 no dice `que`"),
            ([{"que": "x", "sin_medir": "y", "comprobacion": "direccion.warnings"}], "una de las dos"),
            ([{"que": "x"}], "una de las dos"),
            ([{"que": "x", "sin_medir": "\u200b"}], "`sin_medir` está vacío"),
            ([{"que": "x", "comprobacion": "  "}], "`comprobacion` está vacío"),
            ([dict(CAUSE, otra="y")], "claves que no se conocen: otra"),
        ):
            with self.subTest(causes=causes):
                with self.assertRaisesRegex(ValueError, reason):
                    direccion.append_listening(direccion.LOG, dict(rejected, causas=causes))
                self.assertFalse(direccion.LOG.exists())
                # También al leer: una causa a medias escrita a mano no pasa.
                self.assertIn(reason, "; ".join(direccion.entry_problems(dict(rejected, causas=causes))))
        with self.assertRaisesRegex(ValueError, "solo va en una `rechazada`"):
            direccion.append_listening(direccion.LOG, dict(heard(), causas=[CAUSE]))
        self.assertFalse(direccion.LOG.exists())

    def test_the_check_of_a_cause_has_to_exist(self):
        for name, reason in (
            ("comprobador.no_esta", "no tiene una función de primer nivel «no_esta»"),
            ("comprobador.mean", "no tiene una función de primer nivel «mean»"),        # solo es un método de Levels
            ("comprobador.Levels", "no tiene una función de primer nivel «Levels»"),
            ("no_esta.algo", "no existe prototipo/no_esta.py"),
            ("../prototipo/comprobador.high_share", "no es `<módulo>.<función>`"),
            ("prototipo/comprobador.high_share", "no es `<módulo>.<función>`"),
            ("comprobador.py.high_share", "no es `<módulo>.<función>`"),
            (".high_share", "no es `<módulo>.<función>`"),
            ("comprobador.", "no es `<módulo>.<función>`"),
            ("high_share", "no es `<módulo>.<función>`"),
        ):
            with self.subTest(name):
                code, said = self.listen("--pieza", "p", "--palabras", "no", causes=("--causa-medida", "aguda", name))
                self.assertEqual(code, 1)
                self.assertIn(reason, said)
                self.assertNotIn("Traceback", said)
                self.assertFalse(direccion.LOG.exists())

    def test_causes_are_written_shown_and_searched(self):
        causes = ("--causa-medida", "demasiado aguda", "comprobador.high_share", "--causa-sin-medir", "lúgubre", "ni el timbre la separa",
                  "--causa-sin-medir", "se eligió otra", "no es un fallo")
        self.assertEqual(self.listen("--pieza", "p", "--palabras", "no", causes=causes), (0, ""))
        self.assertEqual(direccion.read_log(direccion.LOG)[0]["causas"], [
            {"que": "demasiado aguda", "comprobacion": "comprobador.high_share"},
            {"que": "lúgubre", "sin_medir": "ni el timbre la separa"}, {"que": "se eligió otra", "sin_medir": "no es un fallo"}])
        shown = self.run_cli("consultar")[1]
        self.assertIn("causa: demasiado aguda (comprobación: comprobador.high_share)\n    causa: lúgubre (sin medir: ni el timbre la separa)", shown)
        for wanted in ("LUGUBRE", "high_share", "timbre la separa"):
            self.assertIn("X  p  rechazada", self.run_cli("consultar", "--texto", wanted)[1], wanted)
        self.assertEqual(self.run_cli("consultar", "--texto", "chirría"), (0, ""))

    def test_reading_does_not_ask_for_causes_nor_for_the_check(self):
        old = {key: value for key, value in heard("rechazada").items() if key != "causas"}
        gone = dict(heard("rechazada"), causas=[{"que": "x", "comprobacion": "no_esta.algo"}])
        direccion.LOG.parent.mkdir(parents=True)
        direccion.LOG.write_text(json.dumps(old) + "\n" + json.dumps(gone) + "\n")
        self.assertEqual(direccion.read_log(direccion.LOG), [old, gone])

    def test_the_rejections_without_causes_are_the_old_ones(self):
        entries = direccion.read_log(HERE.parent / LOG)
        self.assertEqual(len(BEFORE_CAUSES), 16)
        self.assertEqual(without_causes(entries), BEFORE_CAUSES)
        for entry in entries:
            for cause in entry.get("causas", []):
                if "comprobacion" in cause:
                    self.assertIsNone(direccion.function_problem(cause["comprobacion"]))
        added = {key: value for key, value in heard("rechazada").items() if key != "causas"}
        self.assertNotEqual(without_causes([*entries, added]), BEFORE_CAUSES)

    def test_a_summary_is_not_a_quote(self):
        self.assertEqual(self.listen("--pieza", "vals", "--resumen", "no le convence", "--fuente", "docs/x.md")[0], 0)
        entry = direccion.read_log(direccion.LOG)[0]
        self.assertEqual((entry["resumen"], entry["fuente"], "palabras" in entry), ("no le convence", "docs/x.md", False))
        text = self.run_cli("consultar")[1]
        self.assertIn("resumen: no le convence\n    caso: el vídeo de la balanza\n    fuente: docs/x.md\n", text)
        self.assertNotIn("«", text)
        summary = {key: value for key, value in heard().items() if key != "palabras"}
        with self.assertRaisesRegex(ValueError, "`palabras` literales"):
            direccion.append_listening(direccion.LOG, dict(summary, resumen="le gusta la c"))

    def test_nothing_is_added_after_a_broken_line(self):
        log = direccion.LOG
        log.parent.mkdir(parents=True)
        log.write_text("roto\n")
        code, text = self.listen("--pieza", "p", "--palabras", "no")
        self.assertEqual(code, 1)
        self.assertIn("línea 1", text)
        self.assertEqual(log.read_text(), "roto\n")

    def test_consult_filters(self):
        log = direccion.LOG
        self.assertEqual(self.run_cli("consultar"), (0, ""))
        direccion.append_listening(log, heard("rechazada", "a"))
        direccion.append_listening(log, heard("elegida", "b", "Y"))
        every = self.run_cli("consultar")[1]
        self.assertIn("caso: este vídeo", every)
        self.assertIn("Y  b  elegida", every)
        for args in (("--encargo", "X"), ("--veredicto", "rechazada"), ("--texto", "  A  RECHAZADA")):
            with self.subTest(args):
                text = self.run_cli("consultar", *args)[1]
                self.assertIn("X  a  rechazada", text)
                self.assertNotIn("elegida", text)

    def test_the_seeded_log_reads(self):
        entries = direccion.read_log(HERE.parent / LOG)
        # Son resúmenes de docs/tasks, no citas de la persona.
        self.assertEqual([e["encargo"] for e in entries if "palabras" in e and "no cita literal" in e.get("fuente", "")], [])
        self.assertEqual([e["veredicto"] for e in entries if e["encargo"] == "P-ghffwg"][:1], ["rechazada"])

    def test_choose_writes_the_persons_words(self):
        order = make_project(self.root, dict(SHEET, eleccion=None), ())
        sheet = order.with_name("X.direccion.json")
        choose = ("elegir", sheet, "--ambito", "este vídeo", "--fecha", "2026-12-23")
        self.assertEqual(self.run_cli(*choose, "--muestra", "c", "--palabras", "esta, «la rara»")[0], 0)
        self.assertEqual(json.loads(sheet.read_text())["eleccion"], {"muestra": "c", "fecha": "2026-12-23", "palabras": "esta, «la rara»"})
        self.assertIsNone(direccion.refusal(order, "X", 60))
        # Un corte entre el registro y la hoja, al cambiar de elección, deja la puerta cerrada.
        with mock.patch.object(direccion.os, "replace", side_effect=OSError("corte")):
            self.assertIn("corte", self.run_cli(*choose, "--muestra", "b", "--palabras", "mejor esta")[1])
        self.assertIn("es «b» y la hoja dice «c»", direccion.refusal(order, "X", 60) or "PASA")

    def test_choose_refuses_a_date_to_come(self):
        order = make_project(self.root, dict(SHEET, eleccion=None), ())
        tomorrow = (datetime.date.today() + datetime.timedelta(days=1)).isoformat()
        code, text = self.run_cli("elegir", order.with_name("X.direccion.json"), "--muestra", "c", "--palabras", "esta", "--ambito", "x", "--fecha", tomorrow)
        self.assertEqual(code, 1)
        self.assertIn(f"`fecha`: {tomorrow} es posterior a hoy", text)
        self.assertFalse(direccion.LOG.exists())

    def test_choose_refuses_without_writing(self):
        order = make_project(self.root, dict(SHEET, eleccion=None), ())
        sheet = order.with_name("X.direccion.json")
        before = sheet.read_bytes()
        for sample, words in (("z", "esta"), ("c", "  ")):
            with self.subTest(sample):
                self.assertEqual(self.run_cli("elegir", sheet, "--muestra", sample, "--palabras", words, "--ambito", "x")[0], 1)
                self.assertEqual(sheet.read_bytes(), before)
                self.assertFalse(direccion.LOG.exists())
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            direccion.main(["elegir", str(sheet), "--muestra", "c", "--ambito", "x"])


# Cuatro pulsos por compás de 2 s.
GRID = [2.0 * k for k in range(9)]
VARIED = [[t, 60 + i % 5] for i, t in enumerate([0, 0.5, 1.5, 2, 3.2, 3.5, 4.5, 6, 6.4, 7.5, 9, 9.3])]


class WarningsCli(Temporary):
    def test_reads_the_card_and_the_reasons_of_the_plan(self):
        ficha, plan = self.root / "ficha.json", self.root / "plan.json"
        ficha.write_text(json.dumps({"propuestas": {"p": {"notas": {"caja": [[0.5 * i, 60 + i] for i in range(16)]}}}}))
        plan.write_text("{}")
        self.assertIn("aviso ritmo_plano (no bloquea): «caja»", self.run_cli("avisos", ficha, "--plan", plan)[1])
        plan.write_text(json.dumps({"avisos_aceptados": {"ritmo_plano": "es un reloj"}}))
        code, text = self.run_cli("avisos", ficha, "--plan", plan)
        self.assertEqual(code, 0)
        self.assertIn("sin avisos", text)

    def test_a_card_without_notes_is_not_a_clean_one(self):
        ficha, plan = self.root / "ficha.json", self.root / "plan.json"
        plan.write_text("{}")
        for content in (card("a"), {"propuestas": {"p": {"notas": {"caja": []}}}}):
            ficha.write_text(json.dumps(content))
            code, text = self.run_cli("avisos", ficha, "--plan", plan)
            self.assertEqual(code, 0)
            self.assertIn("no hay notas que mirar", text)
            self.assertNotIn("sin avisos", text)


class Warnings(unittest.TestCase):
    def test_nothing_to_judge(self):
        for voices in ({}, {"v": []}, {"v": [[0, 60], [1, 60], [2, 60]]}, {"v": VARIED}):
            self.assertEqual(direccion.warnings(voices, GRID), {}, voices)

    def test_flat_rhythm(self):
        flat = {"v": [[0.5 * i, 60 + i] for i in range(16)]}
        self.assertEqual(list(direccion.warnings(flat, GRID)), ["ritmo_plano"])
        self.assertEqual(list(direccion.warnings(flat)), ["ritmo_plano"])

    def test_tempo_change_is_not_a_change_of_rhythm(self):
        grid = [0, 2, 4, 7, 10]
        onsets = [a + k * (b - a) / 4 for a, b in zip(grid, grid[1:]) for k in range(4)]
        self.assertIn("ritmo_plano", direccion.warnings({"v": [[t, 60 + i] for i, t in enumerate(onsets)]}, grid))

    def test_identical_bars(self):
        def bars(n):
            return {"v": [[2 * k + t, m] for k in range(n) for t, m in ((0, 60), (0.3, 64), (1.4, 67))]}
        self.assertEqual(list(direccion.warnings(bars(5), GRID)), ["compases_repetidos"])
        self.assertEqual(direccion.warnings(bars(4), GRID), {})

    def test_two_voices_doubled(self):
        octave = {"a": VARIED, "b": [[t + 0.01, m - 12] for t, m in VARIED]}
        self.assertEqual(list(direccion.warnings(octave, GRID)), ["voces_dobladas"])
        fifth = {"a": VARIED, "b": [[t, m - 7] for t, m in VARIED]}
        self.assertEqual(direccion.warnings(fifth, GRID), {})
        short = {"a": VARIED + [[40.0 + 0.7 * i * i, 50] for i in range(8)], "b": [[t, m - 12] for t, m in VARIED]}
        self.assertNotIn("voces_dobladas", direccion.warnings(short, GRID))

    def test_silenced_only_with_a_reason(self):
        flat = {"v": [[0.5 * i, 60 + i] for i in range(16)]}
        self.assertEqual(direccion.warnings(flat, GRID, {"ritmo_plano": "es un reloj"}), {})
        for accepted in ({"ritmo_plano": ""}, {"ritmo_plano": "  "}, {"ritmo_plano": True}, {"otro": "x"}, ["ritmo_plano"], None):
            self.assertIn("ritmo_plano", direccion.warnings(flat, GRID, accepted), accepted)

    def test_bars_from_a_plan(self):
        plan = {"plan": {"tramos": [{"desde_s": 0, "hasta_s": 4, "compases": 2}, {"desde_s": 4, "hasta_s": 10, "compases": 2}]}}
        self.assertEqual(direccion.bar_grid(plan), [0, 2, 4, 7, 10])
        for broken in ({}, {"plan": {"tramos": []}}, {"plan": {"tramos": [{"compases": 0, "desde_s": 0, "hasta_s": 1}]}}):
            self.assertEqual(direccion.bar_grid(broken), [])


if __name__ == "__main__":
    unittest.main()
