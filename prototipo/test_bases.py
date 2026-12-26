import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))     # para correrlo también desde la raíz
import bases  # noqa: E402
import sonido  # noqa: E402


A = bases.WORKS["A"]
SCORES = [(name, spec["musica"], work) for work in bases.WORKS.values() for name, spec in work["muestras"].items()]


def pcm(path, seconds=A["segundos"], sound_at=None):
    data = bytearray(round(seconds * bases.RATE) * 6)
    if sound_at is not None:
        data[round(sound_at * bases.RATE) * 6] = 1
    with wave.open(str(path), "wb") as f:
        f.setnchannels(2)
        f.setsampwidth(3)
        f.setframerate(bases.RATE)
        f.writeframes(bytes(data))
    return Path(path)


def phrase(score, start):
    return [(n, b - start, d) for n, b, d in score["canto"] if start <= b < start + 4]


class Music(unittest.TestCase):
    def test_what_is_written_is_valid(self):
        for name, score, work in SCORES:
            with self.subTest(name):
                bases.check_music(score, work)

    def test_a_note_over_the_fade_the_next_or_a_silence_is_refused(self):
        good = bases.WALKING
        for voice, notes, why in (("bajo", [(43, 40, 1)], "sobre el fundido"), ("canto", [(74, 0, .4)], "demasiado agudo"),
                                  ("canto", [(62, 0, 1), (67, .5, 1)], "pisa la siguiente"), ("bajo", [(43, 23, 6)], "dentro de un silencio")):
            with self.assertRaisesRegex(ValueError, why):
                bases.check_music({**good, voice: notes}, A)

    def test_the_question_comes_back_the_same_and_the_crooked_one_misses_a_single_note(self):
        for name, spec in A["muestras"].items():
            with self.subTest(name):
                first, *rings, crooked = (phrase(spec["musica"], b) for b in (0, 8, 12, 16, 20))
                self.assertEqual(rings, [first] * 3)
                self.assertEqual(sum(a[0] != b[0] for a, b in zip(crooked, first)), 1)

    def test_the_parts_fall_where_they_were_asked(self):
        found = bases.times(A)
        asked = {"golpe": 0, "pregunta": 4, "igual-1": 9, "torcida": 15, "golpe-corto": 18, "respuesta": 21}
        for part, second in asked.items():
            self.assertLessEqual(abs(found[part] - second), 1, part)

    def test_the_times_follow_a_moved_hit_silence_or_entry(self):
        moved = {**A, "golpes": ((0.3, 2.2, 0), (18.2, 19.2, -1)), "silencios": ((2.4, 4.0), (19.4, 20.9)), "entradas": ((0, 4.5), (24, 21.4))}
        before, after = bases.times(A), bases.times(moved)
        shift = {k: round(after[k] - before[k], 2) for k in before}
        self.assertEqual(shift, {"golpe": 0.2, "silencio": 0.2, "pregunta": 0.5, "igual-1": 0.5, "igual-2": 0.5, "igual-3": 0.5, "torcida": 0.5,
                                 "golpe-corto": 0.2, "silencio-2": 0.2, "respuesta": 0.5, "nota-final": 0.5})

    def test_the_music_starts_again_where_the_entry_says(self):
        self.assertEqual([bases.clock(b, A["entradas"]) for b in (0, 24)], [4.0, 20.9])
        self.assertAlmostEqual(bases.clock(23, A["entradas"]), 4 + 23 * 60 / bases.BPM)


class Folder(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def test_a_sound_in_any_silence_is_refused(self):
        bases.check_silence(pcm(self.folder / "bien.wav", sound_at=1), A)
        for second in (3, 20):
            with self.assertRaisesRegex(SystemExit, "no está a cero"):
                bases.check_silence(pcm(self.folder / "mal.wav", sound_at=second), A)
        with self.assertRaisesRegex(SystemExit, "no dura"):
            bases.check_silence(pcm(self.folder / "corto.wav", seconds=3), A)

    def test_other_files_and_samples_already_there_are_respected(self):
        (self.folder / "fuentes.json").touch()
        with self.assertRaisesRegex(SystemExit, "--rehacer"):
            bases.check_folder(self.folder, A)
        bases.check_folder(self.folder, A, redo=True)
        (self.folder / "otra.txt").touch()
        with self.assertRaisesRegex(SystemExit, "otra.txt"):
            bases.check_folder(self.folder, A, redo=True)

    def test_it_says_what_is_missing_and_plays_nothing(self):
        with mock.patch.object(bases.subprocess, "run") as run, self.assertRaisesRegex(SystemExit, "falta el golpe de metal"):
            with mock.patch.object(sonido, "missing", return_value=[]), mock.patch.object(sonido, "check_outside_repo"):
                bases.make(self.folder, self.folder / "salida", "A")
        run.assert_not_called()

    def refused(self, out, why, redo=False):
        """`make` se para por `why` sin llegar a tocar; sin bancos en `--base`, sin la guarda tampoco escribe nada: fallaría por el golpe."""
        # El nombre en `bases`, no `subprocess.run`: la guarda del repo llama a git con él desde `sonido`.
        with mock.patch.object(bases, "subprocess") as tools, mock.patch.object(sonido, "missing", return_value=[]):
            with self.assertRaisesRegex(SystemExit, why):
                bases.make(self.folder / "base", out, "A", redo)
        tools.run.assert_not_called()

    def test_a_folder_with_someone_elses_file_is_not_replaced(self):
        out = self.folder / "salida"
        out.mkdir()
        (out / "otra.txt").write_text("ajeno")
        with mock.patch.object(sonido, "check_outside_repo"):
            self.refused(out, "no son de esta orden .*otra.txt", redo=True)
        self.assertEqual((out / "otra.txt").read_text(), "ajeno")

    def test_an_output_inside_the_repo_is_refused(self):
        out = sonido.REPO / "salida-que-no-debe-crearse"
        self.refused(out, "dentro del repo")
        self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main()
