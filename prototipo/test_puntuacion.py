"""Pruebas de la Puntuación (puntuacion.py): el timbre, el orden y que el comprobador no la usa."""
import ast
import contextlib
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import encargo  # noqa: E402
import familias  # noqa: E402
import puntuacion  # noqa: E402
import test_comprobador as base  # noqa: E402
from test_comprobador import bare, mark, setUpModule, tearDownModule, tone  # noqa: E402, F401
from test_familias import written  # noqa: E402

# Lo medido el 2026-12-26 con `puntuacion.py medir` en las tres bases que se descartaron por agudas (`base-A-26/`): el audio no está en git.
TOO_SHARP = {
    "A-1": [-8.52, -9.97, -5.31, -4.27, -9.22, -17.45, -27.51, -40.0],
    "A-2": [-8.81, -10.09, -5.28, -4.11, -9.29, -17.79, -28.0, -40.0],
    "A-3": [-8.88, -8.99, -5.59, -4.89, -8.27, -14.23, -21.91, -32.63],
}


def approved(name, levels):
    return {"pieza": name, "fuente": "Q-1", "sha256": "0" * 64, "timbre": levels}


def alone(band, floor=-40.0):
    """El timbre de un tono que solo está en una banda."""
    return [0.0 if k == band else floor for k in range(len(familias.BANDS))]


class Timbre(base.Audio):
    def test_a_tone_is_in_its_band_and_the_rest_stops_at_the_floor(self):
        levels = puntuacion.timbre(self.wav("tono_grave", [tone(0, 2, 200, 0.1)], 2))
        self.assertEqual(levels.index(max(levels)), 1, levels)
        self.assertEqual(levels[-1], -40, levels)
        self.assertGreaterEqual(min(levels), -40)

    def test_nothing_to_measure(self):
        with self.assertRaisesRegex(ValueError, "no suena nada"):
            puntuacion.timbre(self.wav("nada", [], 1))
        with self.assertRaisesRegex(ValueError, "no es un audio que se pueda leer"):
            puntuacion.timbre(Path(base.FOLDER.name) / "no.wav")


class Comparing(unittest.TestCase):
    def test_distance_to_the_closest_and_the_band_that_differs_most(self):
        near, far = approved("cerca", [-10.0] * 8), approved("lejos", [-30.0] * 8)
        levels = [-10.0] * 8
        levels[5] = -6.0
        apart, name, band, by = puntuacion.closest(levels, [far, near])
        self.assertAlmostEqual(apart, (16 / 8) ** 0.5)
        self.assertEqual((name, band, by), ("cerca", 5, 4.0))

    def test_a_family_with_less_than_two_borrows_all(self):
        data = {"camara": {"aprobadas": [approved("a", [-1.0] * 8), approved("b", [-2.0] * 8)]}, "marca": {"aprobadas": [approved("c", [-3.0] * 8)]}}
        self.assertEqual(([e["pieza"] for e in puntuacion.references(data, "camara")[0]], puntuacion.references(data, "camara")[1]), (["a", "b"], False))
        for family in ("marca", "lo-fi"):
            found, borrowed = puntuacion.references(data, family)
            self.assertEqual(([e["pieza"] for e in found], borrowed), (["a", "b", "c"], True), family)

    def test_the_chosen_base_comes_before_the_ones_dropped_as_too_sharp(self):
        data = familias.load()
        chosen = next(e["timbre"] for e in data["camara"]["aprobadas"] if e["pieza"] == "A-5")
        data["camara"]["aprobadas"] = [e for e in data["camara"]["aprobadas"] if e["pieza"] != "A-5"]
        found, borrowed = puntuacion.references(data, "camara")
        self.assertFalse(borrowed)
        mine = puntuacion.closest(chosen, found)[0]
        for name, levels in TOO_SHARP.items():
            self.assertLess(mine, puntuacion.closest(levels, found)[0], name)


class Order(base.Audio):
    def setUp(self):
        grave = puntuacion.timbre(self.wav("igual", [tone(0, 2, 200, 0.1)], 2))          # lo aprobado, medido en un audio como el candidato
        written(self, {"camara": {"aprobadas": [approved("grave", grave), approved("aguda", alone(5))]}})

    def brief(self, **changes):
        data = {"esquema": encargo.SCHEMA, "id": "P-prueba3", "piezas": {"una": bare(segundos=2, familia="camara", **changes)}}
        path = Path(base.FOLDER.name) / "P-prueba3.encargo.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return str(path)

    def run_main(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = puntuacion.main([str(a) for a in args])
        said = out.getvalue()
        self.assertNotIn("vale ", said)
        self.assertNotIn("FALLA", said)
        return code, said

    def test_orders_and_leaves_apart_what_does_not_pass(self):
        same = self.wav("igual", [tone(0, 2, 200, 0.1)], 2)
        other = self.wav("otra", [tone(0, 2, 200, 0.1), tone(0, 2, 800, 0.05)], 2)
        short = self.wav("corta", [tone(0, 1, 200, 0.1)], 1)
        code, said = self.run_main("ordenar", self.brief(), "una", other, short, same)
        self.assertEqual(code, 0, said)
        lines = said.splitlines()
        self.assertTrue(lines[0].startswith(f"1. {same}: distancia "), said)
        self.assertIn("la aprobada más cercana es grave", lines[0])
        self.assertTrue(lines[1].startswith(f"2. {other}: distancia "), said)
        self.assertIn("1200-2400 Hz", lines[1])
        self.assertIn(" más", lines[1])
        self.assertEqual(lines[2], f"sin ordenar, no pasa las Medidas: {short}")
        self.assertIn("duración", lines[3])
        self.assertEqual(lines[-1], puntuacion.REMINDER)

    def test_none_passing_is_not_an_error(self):
        code, said = self.run_main("ordenar", self.brief(marcas={"golpe": mark(1, "ataque")}), "una", self.wav("igual", [tone(0, 2, 200, 0.1)], 2))
        self.assertEqual(code, 0, said)
        for part in ("sin ordenar, no pasa las Medidas", "no hay un ataque", puntuacion.REMINDER):
            self.assertIn(part, said)

    def test_borrowing_is_said(self):
        written(self, {"camara": {"aprobadas": [approved("grave", alone(1))]}, "marca": {"aprobadas": [approved("aguda", alone(5))]}})
        code, said = self.run_main("ordenar", self.brief(), "una", self.wav("igual", [tone(0, 2, 200, 0.1)], 2))
        self.assertEqual(code, 0, said)
        self.assertIn("la familia camara tiene menos de dos aprobadas: se compara con las de todas", said)

    def test_what_cannot_be_looked_at(self):
        good = self.wav("igual", [tone(0, 2, 200, 0.1)], 2)
        code, said = self.run_main("ordenar", self.brief(), "una", good, Path(base.FOLDER.name) / "no.wav")
        self.assertEqual(code, 1, said)
        self.assertIn("no se ha podido mirar", said)
        self.assertIn("no existe el archivo", said)
        self.assertIn(f"1. {good}", said)                  # lo demás sí se ordena
        for args, why in ((["ordenar", self.brief(), "otra", good], "no tiene la pieza «otra»"),
                          (["ordenar", Path(base.FOLDER.name) / "no.encargo.json", "una", good], "no se puede leer")):
            code, said = self.run_main(*args)
            self.assertEqual(code, 1, said)
            self.assertIn(why, said)
        for content, why in (("{", "familias.json: no es JSON"), ({}, "no hay ninguna pieza aprobada")):
            written(self, content)
            code, said = self.run_main("ordenar", self.brief(), "una", good)
            self.assertEqual(code, 1, said)
            self.assertIn(why, said)

    def test_a_truncated_file_has_no_timbre(self):
        cut = Path(base.FOLDER.name) / "cortado.wav"
        data = self.wav("igual", [tone(0, 2, 200, 0.1)], 2).read_bytes()
        cut.write_bytes(data[:len(data) // 2])
        code, said = self.run_main("medir", cut)
        self.assertEqual(code, 1, said)
        self.assertIn("no se ha podido medir", said)
        self.assertIn("está truncado", said)

    def test_what_the_checks_could_not_see_is_not_a_failure_of_the_audio(self):
        blind = "audio: no se ha podido mirar: sin ffmpeg"
        good = self.wav("igual", [tone(0, 2, 200, 0.1)], 2)
        with mock.patch.object(puntuacion.comprobador, "audio_problems", return_value=([blind], {})):
            why, _, levels = puntuacion.look(good, bare(segundos=2, familia="camara"))          # en este proceso: el parche no llega a los trabajadores
        self.assertEqual((why, levels), (blind, None))

    def test_measure_gives_the_stamp_and_the_timbre(self):
        good = self.wav("igual", [tone(0, 2, 200, 0.1)], 2)
        code, said = self.run_main("medir", good, Path(base.FOLDER.name) / "no.wav")
        self.assertEqual(code, 1, said)
        self.assertIn(f"{puntuacion.comprobador.sha256_of(good)} [", said)
        self.assertIn("no se ha podido medir", said)


class Apart(unittest.TestCase):
    def test_the_checker_never_imports_the_score(self):
        for name in ("comprobador.py", "familias.py", "montaje.py", "encargo.py"):
            tree = ast.parse((HERE / name).read_text(encoding="utf-8"))
            imported = {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
            imported |= {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
            self.assertNotIn("puntuacion", imported, name)
            self.assertNotIn("\"puntuacion\"", (HERE / name).read_text(encoding="utf-8"), name)


if __name__ == "__main__":
    unittest.main()
