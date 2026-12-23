"""Pruebas de la puerta de Dirección, el registro de Escuchas y los avisos (direccion.py); sin audio."""
import contextlib
import copy
import io
import json
import sys
import tempfile
import unicodedata
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import direccion  # noqa: E402

SHEET = {
    "id": "X", "video": {"ruta": "v.mp4", "visto": "2026-12-23"}, "funcion": "que pese", "vetos": [],
    "muestras": [
        {"id": "a", "direccion": "Una.", "fuera_de_lo_conocido": False, "ficha": "a.json"},
        {"id": "b", "direccion": "Otra", "fuera_de_lo_conocido": False, "huella": "abc"},
        {"id": "c", "direccion": "La rara: señal y ñu", "fuera_de_lo_conocido": True, "ficha": "c.json"},
    ],
    "eleccion": {"muestra": "c", "fecha": "2026-12-23", "palabras": "esta, sí"},
}


def heard(verdict="elegida", sample="c", encargo="X"):
    return {"fecha": "2026-12-23", "encargo": encargo, "muestra": sample, "veredicto": verdict, "palabras": "esta", "ambito": "este vídeo"}


def make_project(folder, sheet=SHEET, entries=(heard(),), name="X"):
    """Una carpeta como el repo: encargos/<id>.json, su hoja y el registro. Devuelve el archivo del encargo."""
    root = Path(folder)
    order = root / "encargos" / f"{name}.json"
    order.parent.mkdir(parents=True, exist_ok=True)
    order.write_text("{}")
    if sheet is not None:
        (order.parent / f"{name}.direccion.json").write_text(sheet if isinstance(sheet, str) else json.dumps(sheet), encoding="utf-8")
    for entry in entries:
        direccion.append_listening(root / direccion.LOG, entry)
    return order


class Temporary(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = direccion.main([str(a) for a in args])
        return code, out.getvalue() + err.getvalue()


class Gate(Temporary):
    def message(self, change=lambda s: None, entries=(heard(),), seconds=60, kind=None):
        sheet = copy.deepcopy(SHEET)
        change(sheet)
        with tempfile.TemporaryDirectory() as folder:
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
            with self.subTest(content), tempfile.TemporaryDirectory() as folder:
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

    def test_no_video_with_a_reason_passes(self):
        self.assertIsNone(self.message(lambda s: s.update(video=None, sin_video="es un pódcast")))

    def test_three_different_directions(self):
        self.refused("hay 2", lambda s: s["muestras"].pop(0))
        self.refused("hay 0", lambda s: s.update(muestras=[]))

    def test_the_same_direction_written_twice_counts_once(self):
        for copy_of_first in ("una", "  UNA ", "Una!"):
            with self.subTest(copy_of_first):
                self.refused("hay 2", lambda s: s["muestras"][1].update(direccion=copy_of_first))
        accented = lambda s: (s["muestras"][0].update(direccion="Canción"),
                              s["muestras"][1].update(direccion=unicodedata.normalize("NFD", "canción")))
        self.refused("hay 2", accented)

    def test_one_outside_the_known(self):
        self.refused("fuera de lo conocido", lambda s: s["muestras"][2].update(fuera_de_lo_conocido=False))
        self.refused("fuera de lo conocido", lambda s: s["muestras"][2].update(fuera_de_lo_conocido="true"))

    def test_the_choice(self):
        self.refused("falta la `eleccion`", lambda s: s.update(eleccion=None))
        self.refused("`eleccion` lleva", lambda s: s["eleccion"].update(palabras=""))
        self.refused("«z», no está", lambda s: s["eleccion"].update(muestra="z"))

    def test_choice_without_a_listening(self):
        for entries in ((), (heard(encargo="Y"),), (heard(sample="a"),)):
            with self.subTest(entries=entries):
                self.refused("no tiene la de «c»", entries=entries)

    def test_the_last_verdict_counts(self):
        self.assertIsNone(self.message(entries=(heard("rechazada"), heard("aprobada"))))
        self.refused("es «rechazada»", entries=(heard(), heard("rechazada")))

    def test_broken_log_line_closes_the_gate(self):
        order = make_project(self.root)
        with open(self.root / direccion.LOG, "a") as log:
            log.write('\n{"fecha": \n')
        self.assertIn("línea 3: no es JSON", direccion.refusal(order, "X", 60))
        (self.root / direccion.LOG).write_text('{"fecha": "2026-12-23"}\n')
        self.assertIn("línea 1: falta `encargo`", direccion.refusal(order, "X", 60))
        (self.root / direccion.LOG).write_bytes(b"\xff\n")
        self.assertIn("no es UTF-8", direccion.refusal(order, "X", 60))

    def test_short_sample_needs_no_sheet(self):
        order = make_project(self.root, None, ())
        for seconds in (1, 45):
            self.assertIsNone(direccion.refusal(order, "X", seconds, "muestra"))
        for seconds, kind in ((45.1, "muestra"), (30, None), (30, "pieza"), (0, "muestra"), (float("nan"), "muestra"),
                              ("30", "muestra"), (True, "muestra")):
            with self.subTest(seconds=seconds, kind=kind):
                self.assertIsNotNone(direccion.refusal(order, "X", seconds, kind))

    def test_earlier_order_only_while_unchanged(self):
        order = HERE.parent / "encargos" / "D-lofi.json"
        self.assertIsNone(direccion.refusal(order, "D-lofi", 60))
        changed = self.root / "D-lofi.json"
        changed.write_text(order.read_text().replace("74", "80"))
        self.assertIn("no existe la hoja", direccion.refusal(changed, "D-lofi", 60))

    def test_the_sheet_of_the_pending_request_is_well_formed(self):
        # Hoy le faltan muestras y elección; lo demás tiene que estar bien ahora y cuando las tenga.
        message = direccion.refusal(HERE.parent / "encargos" / "P-ghffwg.plan.json", "P-ghffwg", 70.4) or ""
        for wrong in ("no existe la hoja", "no se puede leer", "`id`", "`video`", "`funcion`", "`vetos`", "la muestra "):
            self.assertNotIn(wrong, message)

    def test_cli_gate(self):
        order = make_project(self.root)
        self.assertEqual(self.run_cli("puerta", order, "--id", "X", "--segundos", 60), (0, ""))
        code, text = self.run_cli("puerta", order, "--id", "Y", "--segundos", 60)
        self.assertEqual(code, 3)
        self.assertIn("No se genera la pieza entera de Y", text)


class Log(Temporary):
    def listen(self, *extra):
        return self.run_cli("escucha", "--registro", self.root / "e.jsonl", "--encargo", "X", "--veredicto", "rechazada",
                            "--ambito", "el vídeo de la balanza", "--fecha", "2026-12-23", *extra)

    def test_append_only_and_unicode(self):
        log = self.root / "e.jsonl"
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
                self.assertFalse((self.root / "e.jsonl").exists())

    def test_nothing_is_added_after_a_broken_line(self):
        log = self.root / "e.jsonl"
        log.write_text("roto\n")
        code, text = self.listen("--pieza", "p", "--palabras", "no")
        self.assertEqual(code, 1)
        self.assertIn("línea 1", text)
        self.assertEqual(log.read_text(), "roto\n")

    def test_consult_filters(self):
        log = self.root / "e.jsonl"
        direccion.append_listening(log, heard("rechazada", "a"))
        direccion.append_listening(log, heard("elegida", "b", "Y"))
        every = self.run_cli("consultar", "--registro", log)[1]
        self.assertIn("caso: este vídeo", every)
        self.assertIn("Y  b  elegida", every)
        for args in (("--encargo", "X"), ("--veredicto", "rechazada"), ("--texto", "  A  RECHAZADA")):
            with self.subTest(args):
                text = self.run_cli("consultar", "--registro", log, *args)[1]
                self.assertIn("X  a  rechazada", text)
                self.assertNotIn("elegida", text)
        self.assertEqual(self.run_cli("consultar", "--registro", self.root / "no.jsonl"), (0, ""))

    def test_the_seeded_log_reads(self):
        entries = direccion.read_log(HERE.parent / direccion.LOG)
        self.assertEqual([e["veredicto"] for e in entries if e["encargo"] == "P-ghffwg"][:1], ["rechazada"])

    def test_choose_writes_the_persons_words(self):
        order = make_project(self.root, dict(SHEET, eleccion=None), ())
        sheet = order.with_name("X.direccion.json")
        choose = ("elegir", sheet, "--ambito", "este vídeo", "--fecha", "2026-12-23")
        self.assertEqual(self.run_cli(*choose, "--muestra", "c", "--palabras", "esta, «la rara»")[0], 0)
        self.assertEqual(json.loads(sheet.read_text())["eleccion"], {"muestra": "c", "fecha": "2026-12-23", "palabras": "esta, «la rara»"})
        self.assertIsNone(direccion.refusal(order, "X", 60))

    def test_choose_refuses_without_writing(self):
        order = make_project(self.root, dict(SHEET, eleccion=None), ())
        sheet = order.with_name("X.direccion.json")
        before = sheet.read_bytes()
        for sample, words in (("z", "esta"), ("c", "  ")):
            with self.subTest(sample):
                self.assertEqual(self.run_cli("elegir", sheet, "--muestra", sample, "--palabras", words, "--ambito", "x")[0], 1)
                self.assertEqual(sheet.read_bytes(), before)
                self.assertFalse((self.root / direccion.LOG).exists())
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            direccion.main(["elegir", str(sheet), "--muestra", "c", "--ambito", "x"])


# Cuatro pulsos por compás de 2 s.
GRID = [2.0 * k for k in range(9)]
VARIED = [[t, 60 + i % 5] for i, t in enumerate([0, 0.5, 1.5, 2, 3.2, 3.5, 4.5, 6, 6.4, 7.5, 9, 9.3])]


class WarningsCli(Temporary):
    def test_reads_the_card_and_the_reasons_of_the_plan(self):
        card, plan = self.root / "ficha.json", self.root / "plan.json"
        card.write_text(json.dumps({"propuestas": {"p": {"notas": {"caja": [[0.5 * i, 60 + i] for i in range(16)]}}}}))
        plan.write_text("{}")
        self.assertIn("aviso ritmo_plano (no bloquea): «caja»", self.run_cli("avisos", card, "--plan", plan)[1])
        plan.write_text(json.dumps({"avisos_aceptados": {"ritmo_plano": "es un reloj"}}))
        code, text = self.run_cli("avisos", card, "--plan", plan)
        self.assertEqual(code, 0)
        self.assertIn("sin avisos", text)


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
