import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))     # para correrlo también desde la raíz
import sonido  # noqa: E402
import sonidos_tribu as tribe  # noqa: E402

NUMPY = importlib.util.find_spec("numpy") and importlib.util.find_spec("scipy")
SKIN, BONE = tribe.PALETTES


class Rules(unittest.TestCase):
    def changed(self, name, index, bars):
        sounds = list(tribe.PALETTES[name])
        sounds[index] = (*sounds[index][:2], bars)
        return mock.patch.dict(tribe.PALETTES, {name: tuple(sounds)})

    def test_the_score_is_valid_but_it_is_too_long_to_be_made_again(self):
        tribe.check_score()
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(tribe.subprocess, "run") as run:
            with self.assertRaisesRegex(SystemExit, "cerrada.*como mucho la mitad"):
                tribe.make(Path(folder) / "salida", Path(folder) / "base")
            run.assert_not_called()

    def test_the_reserved_motif_is_refused(self):
        three = [("bombo", 0, 0, 0), ("bombo", 3, 0, 0)]
        with self.changed(SKIN, 1, (three, [("bombo", 2, 0, 0)])), self.assertRaisesRegex(ValueError, "tres golpes del motivo reservado"):
            tribe.check_score()

    def test_a_shout_under_the_voice_is_refused(self):
        with mock.patch.object(tribe, "HUSHED", ()), self.assertRaisesRegex(ValueError, "un grito cae bajo la voz"):
            tribe.check_score()

    def test_an_orchestra_instrument_is_refused(self):
        with self.changed(BONE, 0, ([("trompas", 0, 0, 0)],) * 2), self.assertRaisesRegex(ValueError, "no es percusión, trozo grabado ni grito"):
            tribe.check_score()

    def test_it_refuses_to_write_inside_the_repo(self):
        with self.assertRaisesRegex(SystemExit, "dentro del repo"):
            tribe.check_folder(sonido.REPO / "salida-de-prueba")

    def test_it_does_not_replace_a_folder_with_other_things(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "ajeno.txt").write_text("x")
            with self.assertRaisesRegex(SystemExit, "cosas que no son de sonidos_tribu.py"):
                tribe.check_folder(folder, True)

    def test_it_looks_inside_the_folders(self):
        with tempfile.TemporaryDirectory() as folder:
            tracks = Path(folder) / "pistas"
            tracks.mkdir()
            (tracks / f"{SKIN}-sin-voz.wav").write_text("x")
            tribe.check_folder(folder, True)
            (tracks / "tema-de-otro.wav").write_text("x")
            with self.assertRaisesRegex(SystemExit, "tema-de-otro"):
                tribe.check_folder(folder, True)


class Publishing(unittest.TestCase):
    def test_a_defect_stops_before_the_folder_is_published(self):
        real = subprocess.run

        def run(args, **kwargs):
            if args[0] != "podman":                              # `check_outside_repo` pregunta a git
                return real(args, **kwargs)
            work = Path(args[args.index("--trabajo") + 1])
            (work / "medidas.json").write_text(json.dumps({SKIN: {"sonidos": {}, "pistas": [SKIN]}}))

        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "base" / "trabajo").mkdir(parents=True)
            recordings = Path(folder) / "grabaciones"
            (recordings / "efectos").mkdir(parents=True)
            for file in tribe.FILES.values():
                (recordings / "efectos" / file).write_bytes(b"x")
            catalogue = {"fuentes": {source: {"sha256": "h"} for source in tribe.FILES}}
            # La prueba ya no se genera por su duración: aquí se acorta para llegar a la comprobación de defectos.
            with mock.patch.object(tribe, "SECONDS", 18.0), mock.patch.object(tribe.procedencia, "BASE", recordings), \
                    mock.patch.object(tribe.procedencia, "load", return_value=catalogue), mock.patch.object(tribe.procedencia, "file_hash", return_value="h"), \
                    mock.patch.object(tribe.apertura, "pcm_of"), mock.patch.object(tribe.sonido, "to_wav"), mock.patch.object(tribe.subprocess, "run", run), \
                    mock.patch.object(tribe.arreglos, "ffmpeg"), mock.patch.object(tribe, "picture"), mock.patch.object(tribe.eco, "read_pcm", return_value=b""), \
                    mock.patch.object(tribe.sonido, "loudness", return_value={"lufs": tribe.LUFS, "pico": -3.0}), \
                    mock.patch.object(tribe.defectos, "defect_problems", return_value=(["clic en 1,2 s"], {})):
                out = Path(folder) / "salida"
                with self.assertRaisesRegex(SystemExit, "clic en 1,2 s"):
                    tribe.make(out, Path(folder) / "base")
                self.assertFalse(out.exists())


@unittest.skipUnless(NUMPY, "hacen falta numpy y scipy")
class Sound(unittest.TestCase):
    def test_a_hole_in_the_music_is_found_in_its_place(self):
        import numpy as np
        blocks = np.full(2000, 0.02)
        self.assertGreater(tribe.quietest(blocks, 0, 20)[0], tribe.NEVER_BELOW)
        blocks[800:835] = 0
        low, at = tribe.quietest(blocks, 0, 20)
        self.assertLess(low, tribe.NEVER_BELOW)
        self.assertAlmostEqual(at, 8.0, delta=0.06)

    def test_the_volume_goes_down_and_comes_back_without_jumps(self):
        import numpy as np
        gain = 20 * np.log10(tribe.curve([(0, 0), (2, 0), (2.4, -12), (4, -12), (4.4, 0)]))
        self.assertAlmostEqual(gain[3 * tribe.RATE], -12, places=6)
        self.assertAlmostEqual(gain[-1], 0, places=6)
        self.assertLess(np.abs(np.diff(gain)).max(), 0.01)


if __name__ == "__main__":
    unittest.main()
