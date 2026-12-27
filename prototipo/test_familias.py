"""Pruebas de los umbrales por familia (familias.py) y de cómo los usa el comprobador, con audio sintético."""
import contextlib
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import comprobador  # noqa: E402
import encargo  # noqa: E402
import familias  # noqa: E402
import test_comprobador as base  # noqa: E402
from test_comprobador import bare, mark, piece, setUpModule, tearDownModule, tone  # noqa: E402, F401

ENTRY = {"pieza": "una", "fuente": "Q-1", "sha256": "0" * 64, "timbre": [-10.0] * 8}


def own(**values):
    """Un `familias.json` donde `camara` tiene esos umbrales propios, y una aprobada en la que se midieron."""
    return {"camara": {"umbrales": {key: {"valor": value, "fuente": "medido en una"} for key, value in values.items()}, "aprobadas": [ENTRY]}}


def written(testcase, content):
    """Pone ese `familias.json` en el sitio del de verdad mientras dure la prueba."""
    path = Path(base.FOLDER.name) / "familias.json"
    path.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")
    patch = mock.patch.object(familias, "PATH", path)
    patch.start()
    testcase.addCleanup(patch.stop)


class File(unittest.TestCase):
    def fails(self, data, *expected):
        found = familias.problems(data)
        self.assertEqual(len(found), 1, found)
        for part in expected:
            self.assertIn(part, found[0])

    def camara(self, **entry):
        return {"camara": {"aprobadas": [{**ENTRY, **entry}]}}

    def test_the_real_one_is_good(self):
        data = familias.load()
        self.assertEqual([name for name in encargo.FAMILIES if familias.calibrated(name, data)], ["camara", "clasica", "tambores", "marca"])

    def test_own_thresholds_go_on_top_of_the_common_ones(self):
        data = own(hueco_s=1.0)
        self.assertEqual(familias.problems(data), [])
        self.assertEqual(familias.limits("camara", data), {**familias.COMUNES, "hueco_s": 1.0})
        self.assertEqual(familias.limits("lo-fi", data), familias.COMUNES)
        self.assertEqual((familias.calibrated("camara", data), familias.calibrated("lo-fi", data)), (True, False))
        self.assertFalse(familias.calibrated("camara", {"camara": {"aprobadas": []}}))

    def test_each_failure_says_where_and_why(self):
        self.fails([], "no es un objeto")
        self.fails({"polka": {}}, "polka", "no es una familia")
        self.fails({"camara": {"otra": 1}}, "camara.otra", "no es un campo")
        self.fails(own(final_s=1), "camara.umbrales.final_s", "no es un umbral que una familia pueda cambiar")
        for bad in (0, -1, float("nan"), float("inf"), True, "1"):
            with self.subTest(bad=bad):
                self.fails(own(hueco_s=bad), "camara.umbrales.hueco_s.valor", "número finito mayor que 0")
        data = own(hueco_s=1)
        del data["camara"]["umbrales"]["hueco_s"]["fuente"]
        self.fails(data, "camara.umbrales.hueco_s.fuente", "falta")
        data["camara"]["umbrales"]["hueco_s"]["fuente"] = " "
        self.fails(data, "camara.umbrales.hueco_s.fuente", "en qué pieza aprobada")
        data = own(hueco_s=1)
        del data["camara"]["aprobadas"]
        self.fails(data, "camara.umbrales", "no tiene `aprobadas`")
        self.fails(self.camara(timbre=[-1.0] * 7), "camara.aprobadas[0].timbre", "8 bandas")
        self.fails(self.camara(timbre=[float("nan")] * 8), "camara.aprobadas[0].timbre", "números finitos")
        for bad in ("abc", "A" * 64, 5):
            with self.subTest(sha256=bad):
                self.fails(self.camara(sha256=bad), "camara.aprobadas[0].sha256", "64 cifras")
        self.fails(self.camara(fuente="la persona"), "camara.aprobadas[0].fuente", "Q-n o D-n")
        data = self.camara()
        del data["camara"]["aprobadas"][0]["fuente"]
        self.fails(data, "camara.aprobadas[0].fuente", "falta")
        for bad in (" ", 5):
            with self.subTest(pieza=bad):
                self.fails(self.camara(pieza=bad), "camara.aprobadas[0].pieza: tiene que ser el nombre de la pieza")
        self.fails({"camara": {"aprobadas": {}}}, "camara.aprobadas: no es una lista")
        self.fails({"camara": {"umbrales": []}}, "camara.umbrales: no es un objeto")

    def test_too_deep(self):
        written(self, "{}")
        # Con un doble: hasta dónde llega un anidado de verdad depende del tamaño de la pila.
        with mock.patch.object(familias.json, "loads", side_effect=RecursionError):
            with self.assertRaisesRegex(ValueError, "^el JSON está demasiado anidado para leerlo$"):
                familias.load()

    def test_unreadable_broken_or_repeated(self):
        for content, said in (("{", "no es JSON"), ('{"camara": {}, "camara": {}}', "«camara» está repetido")):
            with self.subTest(said):
                written(self, content)
                with self.assertRaisesRegex(ValueError, said):
                    familias.load()
        with self.assertRaisesRegex(ValueError, "no se puede leer"):
            familias.load(Path(base.FOLDER.name) / "no.json")


class Verdict(base.Audio):
    """Cada umbral propio cambia el veredicto en su familia y no en otra."""

    def changes(self, path, asked, values, *why):
        """Con los comunes falla por `why`; con los umbrales propios pasa en `camara` y sigue fallando igual en otra familia."""
        written(self, own(**values))
        self.assertFails(path, {**asked, "familia": "lo-fi"}, *why)
        self.assertPasses(path, {**asked, "familia": "camara"})

    def test_how_long_a_gap_is(self):
        path = self.wav("hueco", [tone(0, 2, 440, 0.1), tone(2.6, 4, 440, 0.1)], 4)
        self.changes(path, bare(segundos=4), {"hueco_s": 1.0}, "hueco", "0.60 s")

    def test_how_deep_a_gap_is(self):
        path = self.wav("flojo", [tone(0, 2, 440, 0.1), tone(2, 2.8, 440, 0.0006), tone(2.8, 4, 440, 0.1)], 4)
        self.changes(path, bare(segundos=4), {"hueco_db": 55}, "hueco", "en 2")

    def test_how_deep_the_edges_of_a_loop_are(self):
        """Los bordes son iguales para todas: un `hueco_db` propio no los afloja."""
        path = self.wav("borde_flojo", [tone(0, 3.8, 440, 0.1), tone(3.8, 4, 440, 0.0006)], 4)
        written(self, own(hueco_db=55))
        for family in ("lo-fi", "camara"):
            with self.subTest(family):
                self.assertFails(path, bare(segundos=4, final="bucle", familia=family), "el final no suena")

    def test_an_own_attack_threshold_does_not_loosen_a_tail(self):
        path = self.wav("golpe_en_cola", [tone(0, 5, 440, 0.1, fall=(2, 5, 0)), tone(3.6, 3.75, 1800, 0.04, tau=0.03)])
        written(self, own(ataque_db=100))
        asked = bare(segundos=6, final="cola", silencios=[{"desde_s": 3, "hasta_s": 6, "tipo": "cola"}])
        for family in ("lo-fi", "camara"):
            with self.subTest(family):
                self.assertFails(path, {**asked, "familia": family}, "empieza algo", "en 3.6 s")

    def test_how_much_the_level_may_move(self):
        path = self.wav("escalon", [tone(0, 6, 440, 0.1, rise=(2.95, 3.05, 1.41))])
        self.changes(path, bare(marcas={"igual": mark(3, "sigue")}), {"sigue_db": 4}, "siga igual", "máximo 1.5")

    def test_how_much_an_attack_rises(self):
        path = self.wav("golpes", [tone(0, 4, 440, 0.05), tone(2, 2.4, 880, 0.4, tau=0.05)], 4)
        written(self, own(ataque_db=100))
        asked = bare(segundos=4, marcas={"golpe": mark(2, "ataque")})
        self.assertPasses(path, {**asked, "familia": "lo-fi"})
        self.assertFails(path, {**asked, "familia": "camara"}, "no hay un ataque")

    def test_a_lower_own_attack_threshold_hears_a_smaller_rise(self):
        path = self.wav("golpe_flojo", [tone(0, 4, 440, 0.05, rise=(1.995, 2.005, 2.2))], 4)          # sube unos 7 dB: menos que los 9 comunes
        self.changes(path, bare(segundos=4, marcas={"golpe": mark(2, "ataque")}), {"ataque_db": 5}, "no hay un ataque")

    def test_how_much_a_slight_change_rises_or_moves(self):
        path = self.wav("cambio_leve", [tone(0, 4, 440, 0.1, rise=(1.98, 2.02, 1.26))], 4)
        for name in ("leve_db", "cambio_db"):
            with self.subTest(name):
                self.changes(path, bare(segundos=4, marcas={"gira": mark(2, "cambio")}), {name: 1.0}, "ni cambio de nivel")


class Order(base.Audio):
    """Lo que dice la orden sobre la familia."""

    def run_main(self, family, parts="tono", **changes):
        data = {"esquema": encargo.SCHEMA, "id": "P-prueba2", "piezas": {"una": bare(segundos=2, familia=family, **changes)}}
        path = Path(base.FOLDER.name) / "P-prueba2.encargo.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = comprobador.main([str(path), "una", str(self.wav(parts, [tone(0, 2, 440, 0.1)], 2))])
        return code, out.getvalue()

    def test_an_uncalibrated_family_is_warned_without_changing_the_verdict(self):
        warning = "aviso: la familia lo-fi no está calibrada: umbrales comunes"
        code, said = self.run_main("lo-fi")
        self.assertEqual(code, 0, said)
        self.assertIn(warning, said)
        self.assertTrue(said.startswith("vale"), said)
        code, said = self.run_main("lo-fi", marcas={"golpe": mark(1, "ataque")})
        self.assertEqual(code, 1, said)
        self.assertTrue(said.startswith("FALLA"), said)
        self.assertIn(warning, said)
        code, said = self.run_main("camara")
        self.assertEqual(code, 0, said)
        self.assertNotIn("aviso", said)

    def test_a_broken_file_is_a_failure_with_its_reason(self):
        for content, why in (("{", "familias.json: no es JSON"), ({"polka": {}}, "familias.json: polka: no es una familia")):
            with self.subTest(why):
                written(self, content)
                code, said = self.run_main("camara")
                self.assertEqual(code, 1, said)
                self.assertTrue(said.startswith("FALLA"), said)
                self.assertIn(why, said)


if __name__ == "__main__":
    unittest.main()
