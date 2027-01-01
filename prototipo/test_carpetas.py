"""`--rehacer` sustituye la carpeta entera: un archivo ajeno dentro de una subcarpeta, aunque esta se llame como una salida, para la orden y se queda."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))     # para correrlo también desde la raíz
import base_tribu  # noqa: E402
import bases  # noqa: E402
import eco  # noqa: E402
import faro_trailer  # noqa: E402
import hueste  # noqa: E402
import marca  # noqa: E402
import marcha  # noqa: E402
import sonidos_tribu  # noqa: E402
import tarkor  # noqa: E402
import tribu  # noqa: E402

# módulo: (una salida suya, su comprobación de la carpeta pidiendo `--rehacer`)
CHECKS = {
    "base_tribu": ("pistas", lambda out: base_tribu.check_folder(out, redo=True)),
    "sonidos_tribu": ("pistas", lambda out: sonidos_tribu.only_ours(out, True, {"pistas"}, "quien la importa de aquí")),
    "bases": ("fuentes.json", lambda out: bases.check_folder(out, bases.WORKS["A"], redo=True)),
    "eco": ("fuentes.json", lambda out: eco.check_folder(out, ["eco-A"], redo=True)),
    "faro_trailer": ("stems", lambda out: faro_trailer.check_folder(out, redo=True)),
    "hueste": (hueste.FILES[0], lambda out: hueste.check_folder(out, redo=True)),
    "marcha": ("marcha.wav", lambda out: marcha.check_folder(out, "marcha", redo=True)),
    "tarkor": (tarkor.FILES[0], lambda out: tarkor.check_folder(out, redo=True)),
    "tribu": ("fuentes.json", lambda out: tribu.check_folder(out, redo=True)),
    "marca": (f"{next(iter(marca.family('cierre')))}-sobre-algo.mp4", lambda out: marca.check_folder(out, "cierre", redo=True)),
}


class Foreign(unittest.TestCase):
    def test_a_file_inside_a_subfolder_stops_the_order_and_stays(self):
        for module, (output, check) in CHECKS.items():
            with self.subTest(module), tempfile.TemporaryDirectory() as folder:
                out = Path(folder) / "salida"
                mine = out / output / "mias" / "ajeno.txt"
                mine.parent.mkdir(parents=True)
                mine.write_text("no se toca")
                with self.assertRaisesRegex(SystemExit, f"no son de .*{output}/mias/ajeno.txt"):
                    check(out)
                self.assertEqual(mine.read_text(), "no se toca")


if __name__ == "__main__":
    unittest.main()
