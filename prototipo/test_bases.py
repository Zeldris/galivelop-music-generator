import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))     # para correrlo también desde la raíz
import bases  # noqa: E402
import sonido  # noqa: E402


def pcm(path, seconds=bases.SECONDS, sound_at=None):
    data = bytearray(round(seconds * bases.RATE) * 6)
    if sound_at is not None:
        data[round(sound_at * bases.RATE) * 6] = 1
    with wave.open(str(path), "wb") as f:
        f.setnchannels(2)
        f.setsampwidth(3)
        f.setframerate(bases.RATE)
        f.writeframes(bytes(data))
    return Path(path)


class Music(unittest.TestCase):
    def test_what_is_written_is_valid(self):
        bases.check_music(bases.SCORE)

    def test_a_note_over_the_fade_or_over_the_next_is_refused(self):
        with self.assertRaisesRegex(ValueError, "sobre el fundido"):
            bases.check_music({**bases.SCORE, "bajo": [(43, 30, 1)]})
        with self.assertRaisesRegex(ValueError, "pisa la siguiente"):
            bases.check_music({**bases.SCORE, "canto": [(74, 0, 1), (79, .5, 1)]})

    def test_the_question_is_the_same_twice_and_the_crooked_one_misses_a_single_note(self):
        line = [[(n, b - bar, d) for n, b, d in bases.SCORE["canto"] if bar <= b < bar + 4] for bar in (0, 4, 8)]
        self.assertEqual(line[0], line[1])
        self.assertEqual([a[0] - b[0] for a, b in zip(line[2], line[0])], [0, 0, 2])

    def test_both_samples_play_the_same_voices(self):
        first, second = ([p[0] for p in s["partes"]] for s in bases.SAMPLES.values())
        self.assertEqual(first, second)

    def test_the_double_goes_with_the_melody(self):
        played = bases.perform(bases.SCORE)
        melody = {(n, begin) for n, _, begin, _ in played["canto"]}
        self.assertTrue(played["doble"])
        self.assertLessEqual({(n, begin) for n, _, begin, _ in played["doble"]}, melody)

    def test_the_answer_waits_a_breath(self):
        self.assertAlmostEqual(bases.clock(12) - bases.clock(11), 60 / bases.BPM + bases.BREATH[1])

    def test_the_psaltery_does_not_stay_in_the_table(self):
        with bases.own_instruments():
            self.assertIn("salterio", sonido.INSTRUMENTS)
        self.assertNotIn("salterio", sonido.INSTRUMENTS)


class Folder(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def test_a_sound_in_the_silence_is_refused(self):
        bases.check_silence(pcm(self.folder / "bien.wav", sound_at=1))
        with self.assertRaisesRegex(SystemExit, "el silencio no está a cero"):
            bases.check_silence(pcm(self.folder / "mal.wav", sound_at=2))
        with self.assertRaisesRegex(SystemExit, "no dura"):
            bases.check_silence(pcm(self.folder / "corto.wav", seconds=3))

    def test_other_files_and_samples_already_there_are_respected(self):
        (self.folder / "fuentes.json").touch()
        with self.assertRaisesRegex(SystemExit, "--rehacer"):
            bases.check_folder(self.folder)
        bases.check_folder(self.folder, redo=True)
        (self.folder / "otra.txt").touch()
        with self.assertRaisesRegex(SystemExit, "otra.txt"):
            bases.check_folder(self.folder, redo=True)

    def test_it_says_what_is_missing_and_plays_nothing(self):
        with mock.patch.object(bases.subprocess, "run") as run, self.assertRaisesRegex(SystemExit, "falta el golpe de metal"):
            with mock.patch.object(sonido, "missing", return_value=[]), mock.patch.object(sonido, "check_outside_repo"):
                bases.make(self.folder, self.folder / "salida")
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
