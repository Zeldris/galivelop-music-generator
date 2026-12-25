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
        for name, build in marcha.WORKS.items():
            with self.subTest(name):
                marcha.check_music(build())

    def refused(self, reason, **changes):
        with self.assertRaisesRegex(ValueError, reason):
            marcha.check_music({**marcha.march_a(), **changes})

    def test_a_note_in_the_silence_or_in_a_gap_is_refused(self):
        for note in ((62, 28, 2), (62, 30, 1), (62, 53, 2)):
            self.refused("suena en el silencio o en un hueco", voces={"canto": [note]})

    def test_a_note_over_the_next_is_refused(self):
        self.refused("canto: la nota .* pisa la siguiente", voces={"canto": [(50, 9, 1), (50, 9.5, .5)]})

    def test_a_hit_in_the_silence_or_in_a_gap_is_refused(self):
        for beat in (29, 31.5, 54, 63):
            self.refused("golpe fuera de margen", golpes=[("maza", 90, beat, 0.0, 0.0)])

    def test_a_shout_that_would_start_before_the_music_or_in_the_silence_is_refused(self):
        for beat in (1, 32):
            self.refused("el grito empezaría", gritos=[("orco-1", beat, 0, 0)])

    def test_a_shout_over_the_narration_is_refused(self):
        work = {**marcha.march_a(), "gritos": [("orco-1", 4, 0, 0)]}        # rompe en 2,18 s
        marcha.check_text(work, [(0.0, 1.5, "antes"), (2.7, 4.0, "después")])
        for line in ((0.0, 1.7, "x"), (2.6, 4.0, "x")):
            with self.assertRaisesRegex(ValueError, "pisa el texto"):
                marcha.check_text(work, [line])

    def test_each_shout_breaks_on_a_bass_drum_or_a_hand(self):
        for name, build in marcha.WORKS.items():
            work = build()
            clock, drums = marcha.clock_of(work), {h[2] for h in work["golpes"] if h[0] in ("bombo", "mano")}
            for (voice, beat, *_), (_, start, *_) in zip(work["gritos"], marcha.calls(work)):
                self.assertIn(beat, drums, (name, voice))
                self.assertAlmostEqual(start + marcha.SHOUTS[voice], clock(beat))

    def test_the_brass_leaves_room_to_each_single_shout(self):
        for name, build in marcha.WORKS.items():
            work = build()
            for voice, beat, db, _ in work["gritos"]:
                if db == 0:
                    self.assertFalse([n for n in work["voces"]["canto"] if beat <= n[1] < beat + .5], (name, voice))

    def test_nothing_played_starts_in_the_silence(self):
        for name, build in marcha.WORKS.items():
            work = build()
            clock = marcha.clock_of(work)
            notes, hits = marcha.perform(work)
            starts = [n[2] for line in notes.values() for n in line] + [h[2] for h in hits]
            self.assertGreaterEqual(min(starts), 0)
            self.assertLess(max(starts), work["segundos"])
            cut, back = (clock(b) for b in work["silencio"])
            self.assertFalse([s for s in starts if cut <= s < back - .001], name)

    def test_the_clock_passes_through_its_anchors(self):
        clock = marcha.clock_of(marcha.march_a())
        for beat, second in marcha.SCENES["anclas"]:
            self.assertAlmostEqual(clock(beat), second)


class Folder(unittest.TestCase):
    def test_a_folder_with_other_things_is_never_replaced(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "ajeno.txt").write_text("x")
            with self.assertRaisesRegex(SystemExit, "no son de marcha.py"):
                marcha.check_folder(folder, "marcha", redo=True)

    def test_a_previous_render_needs_redo(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "marcha.mp3").write_text("x")
            with self.assertRaisesRegex(SystemExit, "--rehacer"):
                marcha.check_folder(folder, "marcha")
            marcha.check_folder(folder, "marcha", redo=True)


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
