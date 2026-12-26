"""Pruebas del esquema del Encargo (encargo.py) y de los Encargos del repo; sin audio."""
import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import encargo  # noqa: E402

PIECE = {
    "familia": "lo-fi", "uso": "solo", "segundos": 30, "margen_s": 0, "final": "cola",
    "volumen": {"lufs": -14, "tolerancia_lu": 1, "pico_dbtp": -1},
    "marcas": {"entra": {"s": 0, "margen_s": 0.1, "pide": "ataque"}, "gira": {"s": 12.5, "margen_s": 0.2, "pide": "cambio"}},
    "silencios": [{"desde_s": 5, "hasta_s": 6, "tipo": "cero"}, {"desde_s": 20, "hasta_s": 21.5, "tipo": "cola"}],
    "aceptado": {},
}


def order(**changes):
    piece = copy.deepcopy(PIECE)
    piece.update(changes)
    return {"esquema": encargo.SCHEMA, "id": "P-abc123", "piezas": {"una": piece}}


class Schema(unittest.TestCase):
    def assertProblem(self, data, *expected):
        """Un solo fallo, y por ese motivo."""
        found = encargo.problems(data)
        self.assertEqual(len(found), 1, found)
        for part in expected:
            self.assertIn(part, found[0])

    def test_a_good_order_passes(self):
        self.assertEqual(encargo.problems(order()), [])
        self.assertEqual(encargo.problems(order(marcas={}, silencios=[])), [])

    def test_there_are_thirty_families(self):
        self.assertEqual(len(encargo.FAMILIES), 30)
        self.assertEqual(len(set(encargo.FAMILIES)), 30)

    def test_root(self):
        self.assertProblem([], "no es un objeto")
        self.assertProblem({**order(), "esquema": "gvmg.encargo/2"}, "esquema", "gvmg.encargo/1")
        self.assertProblem({**order(), "id": " "}, "id")
        self.assertProblem({**order(), "piezas": {}}, "piezas", "ninguna")
        self.assertProblem({**order(), "extra": 1}, "extra", "no es un campo")

    def test_every_field_is_required_and_no_other_is_allowed(self):
        for key in PIECE:
            data = order()
            del data["piezas"]["una"][key]
            self.assertProblem(data, f"piezas.una.{key}", "falta")
        self.assertProblem(order(margne_s=1), "piezas.una.margne_s", "no es un campo")

    def test_closed_lists(self):
        for key in ("familia", "uso", "final"):
            for value in ("otra", None, ["solo"]):
                self.assertProblem(order(**{key: value}), f"piezas.una.{key}", "tiene que ser")

    def test_numbers(self):
        for value in (True, "30", None, float("nan"), float("inf"), 0, -3):
            self.assertProblem(order(segundos=value, marcas={}, silencios=[]), "piezas.una.segundos")
        self.assertProblem(order(margen_s=-0.1), "piezas.una.margen_s")
        self.assertProblem(order(margen_s=30), "piezas.una.margen_s", "menor que")

    def test_voice_margin_goes_with_its_use(self):
        self.assertProblem(order(uso="bajo-voz"), "piezas.una.lu_bajo_la_voz", "falta")
        self.assertEqual(encargo.problems(order(uso="bajo-voz", lu_bajo_la_voz=15)), [])
        self.assertProblem(order(uso="bajo-voz", lu_bajo_la_voz=0), "piezas.una.lu_bajo_la_voz")
        self.assertProblem(order(lu_bajo_la_voz=15), "piezas.una.lu_bajo_la_voz", "bajo-voz")

    def test_marks_fingerprint_is_optional(self):
        self.assertEqual(encargo.problems(order(huella_marcas="c4b9baf6")), [])
        for value in ("c4b9", "C4B9BAF6", None, 12345678):
            self.assertProblem(order(huella_marcas=value), "piezas.una.huella_marcas", "hexadecimales")

    def test_volume(self):
        good = PIECE["volumen"]
        self.assertEqual(encargo.problems(order(volumen={"lufs": None, "pico_dbtp": -1})), [])
        self.assertProblem(order(volumen={"lufs": None, "tolerancia_lu": 1, "pico_dbtp": -1}), "volumen.tolerancia_lu", "sin `lufs`")
        self.assertProblem(order(volumen={"lufs": -14, "pico_dbtp": -1}), "volumen.tolerancia_lu", "falta")
        self.assertProblem(order(volumen={**good, "lufs": 3}), "volumen.lufs")
        self.assertProblem(order(volumen={**good, "pico_dbtp": 0.5}), "volumen.pico_dbtp")
        self.assertProblem(order(volumen={**good, "tolerancia_lu": 0}), "volumen.tolerancia_lu")
        self.assertProblem(order(volumen=-14), "piezas.una.volumen", "no es un objeto")

    def test_marks(self):
        good = {"s": 1, "margen_s": 0.1, "pide": "ataque"}
        self.assertEqual(encargo.problems(order(marcas={"fin": {**good, "s": 30, "pide": "cambio"}})), [])
        self.assertProblem(order(marcas={"x": {**good, "s": 30.1}}), "marcas.x.s", "30")
        self.assertProblem(order(marcas={"x": {**good, "s": -1}}), "marcas.x.s")
        self.assertProblem(order(marcas={"x": {**good, "margen_s": 0}}), "marcas.x.margen_s")
        self.assertProblem(order(marcas={"x": {**good, "pide": "golpe"}}), "marcas.x.pide", "tiene que ser")
        self.assertProblem(order(marcas={"x": 3}), "marcas.x", "no es un objeto")
        self.assertProblem(order(marcas=[]), "piezas.una.marcas", "no es un objeto")

    def test_an_attack_cannot_be_asked_inside_a_silence(self):
        quiet = [{"desde_s": 5, "hasta_s": 6, "tipo": "cola"}]
        mark = {"s": 5.5, "margen_s": 0.1, "pide": "ataque"}
        self.assertProblem(order(silencios=quiet, marcas={"x": mark}), "marcas.x.s", "silencio de 5 a 6")
        for good in ({**mark, "pide": "cambio"}, {**mark, "s": 5}, {**mark, "s": 6}):
            self.assertEqual(encargo.problems(order(silencios=quiet, marcas={"x": good})), [])
        # En el borde de entrada de un silencio a cero no cabe un ataque: se cortaría al nacer.
        zero = [{**quiet[0], "tipo": "cero"}]
        self.assertProblem(order(silencios=zero, marcas={"x": {**mark, "s": 5}}), "marcas.x.s", "silencio de 5 a 6")
        self.assertEqual(encargo.problems(order(silencios=zero, marcas={"x": {**mark, "s": 6}})), [])

    def test_silences(self):
        def quiet(begin, end, kind="cero"):
            return {"desde_s": begin, "hasta_s": end, "tipo": kind}
        self.assertProblem(order(marcas={}, silencios=[quiet(3, 3)]), "silencios[0]", "acaba antes")
        self.assertProblem(order(marcas={}, silencios=[quiet(29, 31)]), "silencios[0].hasta_s", "30")
        self.assertProblem(order(marcas={}, silencios=[quiet(1, 3), quiet(2, 4)]), "silencios[1]", "pisa")
        self.assertProblem(order(marcas={}, silencios=[quiet(1, 3, "suave")]), "silencios[0].tipo", "tiene que ser")
        self.assertProblem(order(marcas={}, silencios={}), "piezas.una.silencios", "no es una lista")
        self.assertEqual(encargo.problems(order(marcas={}, silencios=[quiet(1, 3), quiet(3, 4, "cola")])), [])

    def test_accepted_exceptions_say_who_accepted_them(self):
        self.assertEqual(encargo.problems(order(aceptado={"lufs": {"valor": -15.2, "fuente": "Q-31"}})), [])
        self.assertProblem(order(aceptado={"lufs": {"valor": -15.2, "fuente": "el agente"}}), "aceptado.lufs.fuente", "Q-n")
        self.assertProblem(order(aceptado={"lufs": {"valor": -15.2}}), "aceptado.lufs.fuente", "falta")
        self.assertProblem(order(aceptado={"segundos": {"valor": 3, "fuente": "Q-31"}}), "aceptado.segundos", "no es un campo")
        self.assertProblem(order(aceptado={"lufs": {"valor": -14.5, "fuente": "Q-31"}}), "aceptado.lufs.valor", "ya entra")
        self.assertProblem(order(volumen={"lufs": None, "pico_dbtp": -1}, aceptado={"lufs": {"valor": -15.2, "fuente": "Q-31"}}),
                           "aceptado.lufs", "no fija")

    def test_a_mark_can_ask_the_music_to_stay(self):
        self.assertEqual(encargo.problems(order(marcas={"x": {"s": 3, "margen_s": 0.1, "pide": "sigue"}})), [])

    def test_the_silences_cannot_cover_the_whole_piece(self):
        for silences in ([(0, 30, "cero")], [(0, 10, "cero"), (10, 30, "cero")], [(10, 30, "cero"), (0, 10, "cero")],
                         [(0, 10, "cero"), (10, 30, "cola")], [(0, 5, "cero"), (5, 10, "cola"), (10, 30, "cero")]):
            quiets = [{"desde_s": a, "hasta_s": b, "tipo": kind} for a, b, kind in silences]
            for final in ("cola", "corte"):
                self.assertProblem(order(final=final, marcas={}, silencios=quiets), "piezas.una.silencios", "tapan la pieza entera")
        gap = [{"desde_s": 0, "hasta_s": 10, "tipo": "cero"}, {"desde_s": 11, "hasta_s": 30, "tipo": "cero"}]
        self.assertEqual(encargo.problems(order(marcas={}, silencios=gap)), [])

    def test_a_tail_needs_something_before_it(self):
        for end in (3, 30):
            quiets = [{"desde_s": 0, "hasta_s": end, "tipo": "cola"}]
            self.assertProblem(order(final="corte", marcas={}, silencios=quiets), "silencios[0]", "nada antes que se apague")

    def test_music_cannot_be_asked_inside_a_zero_silence(self):
        for asks in ("cambio", "sigue"):
            def marked(second, kind="cero"):
                return order(silencios=[{"desde_s": 5, "hasta_s": 6, "tipo": kind}], marcas={"x": {"s": second, "margen_s": 0.1, "pide": asks}})
            self.assertProblem(marked(5.5), "marcas.x.s", f"`{asks}`", "silencio a cero de 5 a 6")
            for good in (marked(5), marked(6), marked(5.5, "cola")):
                self.assertEqual(encargo.problems(good), [])

    def test_an_attack_cannot_be_asked_when_the_piece_ends(self):
        self.assertProblem(order(marcas={"x": {"s": 30, "margen_s": 0.1, "pide": "ataque"}}), "marcas.x.s", "justo cuando la pieza acaba")

    def test_a_hard_cut_needs_sound_at_the_end(self):
        for kind in ("cero", "cola"):
            quiets = [{"desde_s": 25, "hasta_s": 30, "tipo": kind}]
            self.assertProblem(order(final="corte", marcas={}, silencios=quiets), "piezas.una.silencios", "cortar en seco")
            self.assertEqual(encargo.problems(order(final="cola", marcas={}, silencios=quiets)), [])
        self.assertEqual(encargo.problems(order(final="corte")), [])

    def test_two_touching_silences_of_a_kind_are_one(self):
        for kind in ("cero", "cola"):
            pair = [{"desde_s": 1, "hasta_s": 3, "tipo": kind}, {"desde_s": 3, "hasta_s": 4, "tipo": kind}]
            for quiets in (pair, pair[::-1]):
                self.assertProblem(order(marcas={}, silencios=quiets), "silencios[1]", "son uno solo")
        # Sin un `tipo` bueno no se sabe si son del mismo: ya se acusa al tipo.
        odd = [{"desde_s": 1, "hasta_s": 3, "tipo": "x"}, {"desde_s": 3, "hasta_s": 4, "tipo": "x"}]
        self.assertEqual(len(encargo.problems(order(marcas={}, silencios=odd))), 2)

    def test_the_accepted_voice_margin(self):
        def voiced(value, source="Q-22", **changes):
            accepted = {"lu_bajo_la_voz": {"valor": value, "fuente": source}}
            return order(**{"uso": "bajo-voz", "lu_bajo_la_voz": 18, "aceptado": accepted, **changes})
        self.assertEqual(encargo.problems(voiced(15)), [])
        self.assertProblem(voiced(18), "aceptado.lu_bajo_la_voz.valor", "sobra")
        self.assertProblem(voiced(0), "aceptado.lu_bajo_la_voz.valor", "mayor que 0")
        self.assertProblem(voiced(15, "el agente"), "aceptado.lu_bajo_la_voz.fuente", "Q-n")
        solo = order(aceptado={"lu_bajo_la_voz": {"valor": 15, "fuente": "Q-22"}})
        self.assertProblem(solo, "aceptado.lu_bajo_la_voz", "no es `bajo-voz`")

    def test_a_peak_too_low_for_the_loudness(self):
        def volume(lufs, peak, tolerance=1):
            return order(volumen={"lufs": lufs, "tolerancia_lu": tolerance, "pico_dbtp": peak})
        self.assertEqual(encargo.problems(volume(-14, -22)), [])
        self.assertProblem(volume(-14, -22.1), "volumen.pico_dbtp", "no hay audio así")
        for bad in (volume(-14, -40, 0), volume(3, -40), volume(-14, "x")):
            self.assertEqual(len(encargo.problems(bad)), 1)

    def test_a_mark_margin_is_shorter_than_the_piece(self):
        mark = {"s": 1, "margen_s": 30, "pide": "cambio"}
        self.assertProblem(order(marcas={"x": mark}), "marcas.x.margen_s", "menor que")

    def test_names_carry_no_outer_spaces(self):
        mark = PIECE["marcas"]["entra"]
        for name in (" x", "x ", "x\n"):
            self.assertProblem(order(marcas={name: mark}), "piezas.una.marcas", "espacios en los extremos")
            self.assertProblem({**order(), "piezas": {name: PIECE}}, "piezas", "espacios en los extremos")
            self.assertProblem({**order(), "id": name}, "id", "espacios en los extremos")

    def test_pieces_and_marks_have_a_name(self):
        for name in ("", " "):
            self.assertProblem({**order(), "piezas": {name: PIECE}}, "piezas", "pieza sin nombre")
            self.assertProblem(order(marcas={name: PIECE["marcas"]["entra"]}), "piezas.una.marcas", "marca sin nombre")

    def test_pieces_is_an_object(self):
        for value in ([], [1], "una"):
            self.assertProblem({**order(), "piezas": value}, "piezas", "no es un objeto")

    def test_limits(self):
        self.assertProblem(order(marcas={}, silencios=[{"desde_s": -1, "hasta_s": 3, "tipo": "cero"}]), "silencios[0].desde_s", "0 o más")
        self.assertProblem(order(segundos=1e9, marcas={}, silencios=[]), "piezas.una.segundos")
        self.assertEqual(encargo.problems(order(volumen={**PIECE["volumen"], "lufs": -7, "pico_dbtp": 0})), [])
        for value in (0, 3):
            self.assertProblem(order(aceptado={"lufs": {"valor": value, "fuente": "Q-31"}}), "aceptado.lufs.valor", "menor que 0")

    def test_nothing_trails_a_fingerprint_or_a_source(self):
        for value in ("c4b9baf6x", "c4b9baf6\n"):
            self.assertProblem(order(huella_marcas=value), "piezas.una.huella_marcas", "hexadecimales")
        for source in ("Q-31 ", "Q-31\n", "Q-\u0663\u0661"):
            self.assertProblem(order(aceptado={"lufs": {"valor": -15.2, "fuente": source}}), "aceptado.lufs.fuente", "Q-n")

    def test_several_problems_come_out_together(self):
        self.assertEqual(len(encargo.problems(order(familia="x", final="x", margen_s=-1))), 3)


class Files(unittest.TestCase):
    def check(self, *paths):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = encargo.main(["comprobar", *map(str, paths)])
        return code, out.getvalue()

    def test_command(self):
        with tempfile.TemporaryDirectory() as folder:
            good, bad = Path(folder) / "P-abc123.encargo.json", Path(folder) / "P-otro.encargo.json"
            good.write_text(json.dumps(order()))
            self.assertEqual(self.check(good), (0, f"vale  {good}\n"))
            bad.write_text(json.dumps(order()))
            code, text = self.check(good, bad)
            self.assertEqual(code, 1)
            self.assertIn("«P-abc123» no es el del nombre del archivo", text)
            bad.write_text("{")
            self.assertIn("no es JSON", self.check(bad)[1])
            bad.write_text('{"id": "a", "id": "b"}')
            self.assertIn("«id» está repetido", self.check(bad)[1])
            code, text = self.check(Path(folder) / "P-no.encargo.json")
            self.assertEqual(code, 1)
            self.assertIn("no se puede leer", text)

    def test_a_repeated_key_shows_both_values(self):
        with tempfile.TemporaryDirectory() as folder:
            bad = Path(folder) / "P-x.encargo.json"
            bad.write_text(json.dumps({"a": 1})[:-1] + ', "a": "' + "z" * 100 + '"}')
            text = self.check(bad)[1]
            self.assertIn("«a» está repetido, con 1 y con \"zzz", text)
            self.assertIn("z…", text)
            self.assertNotIn("z" * 60, text)

    def test_a_bad_file_does_not_stop_the_rest(self):
        lone = "\\ud800"          # escrito así en el JSON: al leerlo queda un sustituto suelto
        bad_contents = ("[" * 100000, '{"%s": 1}' % lone, '{"%s": 1, "%s": 2}' % (lone, lone),
                        json.dumps(order()).replace("P-abc123", lone))
        with tempfile.TemporaryDirectory() as folder:
            good, bad = Path(folder) / "P-abc123.encargo.json", Path(folder) / "P-malo.encargo.json"
            good.write_text(json.dumps(order()))
            for content in bad_contents:
                bad.write_text(content)
                for encoding in ("utf-8", "ascii"):
                    raw = io.BytesIO()
                    out = io.TextIOWrapper(raw, encoding=encoding)
                    with contextlib.redirect_stdout(out):
                        code = encargo.main(["comprobar", str(bad), str(good)])
                    out.flush()
                    written = raw.getvalue().decode(encoding)
                    self.assertEqual(code, 1)
                    self.assertIn(f"vale  {good}".encode(encoding, "backslashreplace").decode(encoding), written)
                    # Si 100.000 niveles caben o no depende de la pila de la máquina: vale cualquiera de los dos motivos.
                    self.assertRegex(written, "demasiado anidado|no es JSON" if content.startswith("[") else "ud800")

    def test_too_deep_to_read_is_a_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            good, deep = Path(folder) / "P-abc123.encargo.json", Path(folder) / "P-hondo.encargo.json"
            good.write_text(json.dumps(order()))
            deep.write_text(json.dumps({**order(), "id": "P-hondo"}))
            # La recursión se agota al leer el JSON o al recorrerlo; se provoca aquí para que no dependa de la máquina.
            for where, name in ((encargo.json, "loads"), (encargo, "problems")):
                real = getattr(where, name)

                def exhausted(data, *rest, real=real, **options):
                    if "P-hondo" in str(data):
                        raise RecursionError
                    return real(data, *rest, **options)
                with mock.patch.object(where, name, exhausted):
                    code, text = self.check(deep, good)
                self.assertEqual(code, 1)
                self.assertIn("demasiado anidado", text)
                self.assertIn(f"vale  {good}", text)

    def test_no_orders_is_a_failure(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(encargo, "FOLDER", Path(folder)):
            code, text = self.check()
            self.assertEqual(code, 1)
            self.assertIn("no hay ningún", text)

    def test_every_order_of_the_repo_is_valid(self):
        self.assertEqual({path.name.split(".")[0] for path in encargo.orders()}, {"P-h7jkhy", "P-afnkdj", "P-ghffwg", "P-rcq2hn"})
        code, text = self.check()
        self.assertEqual(code, 0, text)

    def test_the_approved_pieces_meet_their_order(self):
        """Lo que mide cada entrega cabe en lo que pide su Encargo, o en una excepción aceptada."""
        for path in encargo.orders():
            asked = encargo.load(path)["piezas"]
            given = json.loads(path.with_name(path.name.replace(".encargo.", ".entrega.")).read_text())["piezas"]
            self.assertEqual(sorted(asked), sorted(given), path.name)
            for name, piece in asked.items():
                with self.subTest(path.name, pieza=name):
                    volume, found = piece["volumen"], given[name]
                    self.assertLessEqual(abs(found["segundos"] - piece["segundos"]), piece["margen_s"] + 1e-9)
                    self.assertLessEqual(found["pico_dbtp"], volume["pico_dbtp"])
                    accepted = piece["aceptado"].get("lufs")
                    if accepted:
                        self.assertEqual(found["lufs"], accepted["valor"])
                    elif volume["lufs"] is not None:
                        self.assertLessEqual(abs(found["lufs"] - volume["lufs"]), volume["tolerancia_lu"] + 1e-9)


if __name__ == "__main__":
    unittest.main()
