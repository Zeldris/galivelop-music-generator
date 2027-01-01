import importlib.util
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))     # para correrlo también desde la raíz
import base_tribu as base  # noqa: E402
import cuerno_tribu as cuerno  # noqa: E402

NUMPY = importlib.util.find_spec("numpy") and importlib.util.find_spec("scipy")


class Line(unittest.TestCase):
    def refused(self, notes, why):
        with mock.patch.dict(cuerno.LINES, {"prueba": notes}), self.assertRaisesRegex(ValueError, why):
            cuerno.check_line()

    def test_the_lines_are_valid_and_short_enough_for_a_sample(self):
        cuerno.check_line()
        self.assertLessEqual(cuerno.SECONDS, 36.6 / 2)

    def test_the_score_is_checked_as_it_sounds_here_with_the_woods_from_the_start(self):
        with mock.patch.object(base, "check_score") as check, mock.patch.object(base, "produce") as produce:
            cuerno.make("salida")
        check.assert_called_once_with(0)
        self.assertEqual(produce.call_args.args[-1], 3)             # tambor, maderas y cuerno, sueltos

    def test_the_label_of_the_horn_comes_when_the_horn_comes_in(self):
        for name, beat in (("1-cuerno-que-llama", 8), ("2-cuerno-de-fondo", 12)):
            before, after = cuerno.labels()[name]
            self.assertEqual((before[1], after[0]), (base.second(beat), base.second(beat)), name)

    def test_a_piece_longer_than_a_sample_is_not_made(self):
        with mock.patch.object(cuerno, "SECONDS", 20.0), mock.patch.object(base.subprocess, "run") as run, \
                self.assertRaisesRegex(SystemExit, "como mucho la mitad"):
            cuerno.make("/nonexistent/salida")
        run.assert_not_called()

    def test_a_note_outside_the_chord_of_the_base_is_refused(self):
        self.refused([(52, 8, 1, 0, 0)], "no es del acorde")

    def test_a_note_too_far_from_the_recording_is_refused(self):
        self.refused([(46, 8, 1, 0, 0)], "no llega a esa nota")

    def test_the_horn_waits_for_the_base(self):
        self.refused([(51, 7, 1, 0, 0)], "la base sola")

    def test_a_horn_that_hardly_rests_is_refused(self):
        self.refused([(51, 8, 4, 0, 0), (51, 14, 4, 0, 0)], "demasiado seguido")

    def test_the_final_chord_counts_as_no_insistence(self):
        with mock.patch.dict(cuerno.LINES, {"prueba": [(51, 8, 6, 0, 0), (51, base.end(), 4, 0, 0)]}):
            cuerno.check_line()


@unittest.skipUnless(NUMPY, "hacen falta numpy y scipy")
class Sound(unittest.TestCase):
    def blown(self, hz):
        """Una grabación de 50 s con una nota de `hz(t)` y dos armónicos."""
        import numpy as np
        t = np.arange(50 * cuerno.RATE) / cuerno.RATE
        phase = 2 * np.pi * np.cumsum(np.broadcast_to(hz(t), t.shape)) / cuerno.RATE
        return np.sin(phase) + 0.3 * np.sin(2 * phase) + 0.1 * np.sin(3 * phase)

    def test_a_blow_ends_up_in_tune_even_if_the_recording_is_not(self):
        recording = self.blown(lambda t: 228.0)
        for note in (51, 54, 58):
            x, before, wrong, slide = cuerno.blow(recording, 0, note, 1.0)
            self.assertLess(abs(wrong), 2)
            self.assertLess(slide, 5)
            self.assertAlmostEqual(len(x) / cuerno.RATE, before + 1.0 + cuerno.RELEASE_S, delta=0.01)

    def test_a_louder_harmonic_is_not_taken_for_the_note(self):
        import numpy as np
        t = np.arange(2 * cuerno.RATE) / cuerno.RATE
        low = 440 * 2 ** ((54 - 69) / 12)                          # fa#3: su segundo armónico cae por debajo de 400 Hz
        x = np.sin(2 * np.pi * low * t) + 1.5 * np.sin(4 * np.pi * low * t)
        self.assertLess(abs(cuerno.cents(cuerno.pitch(x, 54), 54)), 2)

    def test_the_slide_of_a_note_is_measured(self):
        rising = self.blown(lambda t: 233.0 * 2 ** (t / 12))[:2 * cuerno.RATE]          # un semitono por segundo
        self.assertAlmostEqual(cuerno.glide(rising, 58), 175, delta=20)
        self.assertLess(cuerno.glide(self.blown(lambda t: 233.0)[:2 * cuerno.RATE], 58), 2)

    def test_a_note_that_slides_is_refused(self):
        with mock.patch.object(cuerno, "glide", return_value=cuerno.SLIDE + 1), self.assertRaisesRegex(SystemExit, "resbala demasiado"):
            cuerno.horn("1-cuerno-que-llama", self.blown(lambda t: 233.0), round(cuerno.SECONDS * cuerno.RATE))

    def test_a_blow_too_short_for_its_note_is_refused(self):
        with self.assertRaisesRegex(SystemExit, "no da para"):
            cuerno.blow(self.blown(lambda t: 233.0), 0, 58, 5.0)


if __name__ == "__main__":
    unittest.main()
