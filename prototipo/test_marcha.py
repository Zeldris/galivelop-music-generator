import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))     # para correrlo también desde la raíz
import marcha  # noqa: E402

try:
    import numpy as np
    import scipy  # noqa: F401
except ImportError:
    np = None


class Music(unittest.TestCase):
    def test_what_is_written_is_valid(self):
        marcha.check_music()

    def test_a_note_past_the_cut_is_refused(self):
        with mock.patch.object(marcha, "RIFF", marcha.RIFF[:-1] + [(62, marcha.END, 2)]), self.assertRaisesRegex(ValueError, "pasa del corte"):
            marcha.check_music()

    def test_a_note_over_the_next_is_refused(self):
        with mock.patch.object(marcha, "RIFF", [(50, 9, 1)] + marcha.RIFF[1:]), self.assertRaisesRegex(ValueError, "canto: la nota"):
            marcha.check_music()

    def test_a_shout_that_would_start_before_the_music_is_refused(self):
        with mock.patch.object(marcha, "CALLS", [("orco-1", 1, 0, 0)]), self.assertRaisesRegex(ValueError, "el grito empezaría"):
            marcha.check_music()

    def test_each_shout_breaks_on_a_bass_drum(self):
        drums = {beat for drum, _, beat, _ in marcha.drums() if drum == "bombo"}
        for (voice, beat, *_), (_, start, *_) in zip(marcha.CALLS, marcha.calls()):
            self.assertIn(beat, drums, voice)
            self.assertAlmostEqual(start + marcha.SHOUTS[voice], marcha.clock(beat))

    def test_the_brass_leaves_room_to_each_single_shout(self):
        for voice, beat, db, _ in marcha.CALLS:
            if db == 0:
                self.assertFalse([n for n in marcha.RIFF if beat <= n[1] < beat + .5], voice)

    def test_nothing_starts_after_the_cut(self):
        notes, hits = marcha.perform()
        starts = [n[2] for line in notes.values() for n in line] + [h[2] for h in hits]
        self.assertLess(max(starts), marcha.clock(marcha.CUT))
        self.assertGreaterEqual(min(starts), 0)


class Folder(unittest.TestCase):
    def test_a_folder_with_other_things_is_never_replaced(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "ajeno.txt").write_text("x")
            with self.assertRaisesRegex(SystemExit, "no son de marcha.py"):
                marcha.check_folder(folder, redo=True)

    def test_a_previous_render_needs_redo(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "marcha.mp3").write_text("x")
            with self.assertRaisesRegex(SystemExit, "--rehacer"):
                marcha.check_folder(folder)
            marcha.check_folder(folder, redo=True)


@unittest.skipIf(np is None, "hacen falta numpy y scipy")
class Syllables(unittest.TestCase):
    def test_both_syllables_end_at_the_same_level(self):
        rate = marcha.RATE
        tone = np.sin(np.arange(rate // 4) * 0.1)
        x = np.concatenate([tone * 0.8, np.zeros(rate // 20), tone * 0.2])
        out = marcha.level_syllables(x, round(0.30 * rate))
        first, second = out[:rate // 4], out[-(rate // 4):]
        self.assertAlmostEqual(float(np.sqrt(np.mean(first ** 2))), 1, delta=0.05)
        self.assertAlmostEqual(float(np.sqrt(np.mean(second ** 2))), 1, delta=0.05)


if __name__ == "__main__":
    unittest.main()
