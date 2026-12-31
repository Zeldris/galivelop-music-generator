import importlib.util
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

    def test_the_score_is_valid_and_the_videos_are_short(self):
        tribe.check_score()
        self.assertLessEqual(tribe.SECONDS, 25)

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
            tribe.make(sonido.REPO / "salida-de-prueba")

    def test_it_does_not_replace_a_folder_with_other_things(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "ajeno.txt").write_text("x")
            with self.assertRaisesRegex(SystemExit, "cosas que no son de sonidos_tribu.py"):
                tribe.check_folder(folder, True)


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
