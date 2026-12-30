import math
import struct
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))     # para correrlo también desde la raíz
import arreglos  # noqa: E402
import marca  # noqa: E402
import sonido  # noqa: E402
import taller  # noqa: E402

SCORES = {name: spec["musica"] for name, spec in taller.WORK["muestras"].items()}


def tone(path, silences=(), seconds=taller.SECONDS):
    """Un tono con tramos a cero."""
    cycle = [struct.pack("<i", round(math.sin(2 * math.pi * k / 100) * 2 ** 20))[:3] * 2 for k in range(100)]
    data = bytearray(b"".join(cycle) * (round(seconds * taller.RATE) // 100))
    for a, b in silences:
        data[round(a * taller.RATE) * 6:round(b * taller.RATE) * 6] = bytes((round(b * taller.RATE) - round(a * taller.RATE)) * 6)
    with wave.open(str(path), "wb") as f:
        f.setnchannels(2)
        f.setsampwidth(3)
        f.setframerate(taller.RATE)
        f.writeframes(bytes(data))
    return Path(path)


class Music(unittest.TestCase):
    def test_what_is_written_is_valid(self):
        for name, score in SCORES.items():
            with self.subTest(name):
                taller.check_music(score)

    def test_the_motif_is_the_one_of_the_brand(self):
        self.assertEqual(taller.BRAND, marca.steps([n for n, _ in marca.MOTIFS[marca.CHOSEN]["motivo"]]))

    def test_what_the_brief_or_the_person_ruled_out_is_refused(self):
        good = taller.PIANO
        line = good["canto"]
        for change, why in (({"canto": [*line[:-1], (72, 36, 4)]}, "demasiado agudo"), ({"canto": [(55, 1.5, 1), *line[1:]]}, "pisa la siguiente"),
                            ({"canto": [(57, 1.5, .5), *line[1:]]}, "motivo de la entrada"), ({"canto": [*line[:-1], (59, 36, 4)]}, "no acaba en do"),
                            ({"bajo": [*good["bajo"], (36, 39, 1)]}, "sobre el fundido"), ({"bajo": []}, "no tiene notas"),
                            ({"canto": [n for n in line if n[1] != 20]}, "«cambio-3» no cambia nada"),
                            ({"solo": [(55, 31, 2.5)]}, "«cambio-4» no cambia nada")):
            with self.subTest(why), self.assertRaisesRegex(ValueError, why):
                taller.check_music({**good, **change})

    def test_it_is_played_where_it_is_written_and_always_the_same(self):
        for name, score in SCORES.items():
            with self.subTest(name):
                played = taller.perform(score)
                self.assertEqual(played, taller.perform(score))
                for voice, notes in score.items():
                    written = sorted((n[1], n[0]) for n in notes)
                    for (beat, _), (_, force, begin, end) in zip(written, played[voice], strict=True):
                        self.assertLess(abs(begin - taller.seconds(beat)), 0.03)
                        self.assertGreater(end, begin)
                        self.assertTrue(25 <= force <= 110)


class Audio(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def test_the_tail_and_a_short_rest_are_not_gaps(self):
        taller.check_wav(tone(self.folder / "bien.wav", [(10, 10.3), (24.3, 25)]))

    def test_a_gap_or_another_length_is_refused(self):
        for silences in ([(12, 12.6)], [(0, 0.6)], [(23, 25)], [(24.1, 25)]):
            with self.subTest(silences), self.assertRaisesRegex(SystemExit, "hay huecos"):
                taller.check_wav(tone(self.folder / "hueco.wav", silences))
        with self.assertRaisesRegex(SystemExit, "no dura"):
            taller.check_wav(tone(self.folder / "corto.wav", seconds=24))

    def refused(self, why, **options):
        with mock.patch.object(taller, "subprocess") as tools, mock.patch.object(sonido, "missing", return_value=[]):
            with self.assertRaisesRegex(SystemExit, why):
                taller.make(self.folder / "base", options.pop("out", self.folder / "salida"), **options)
        tools.run.assert_not_called()

    def test_it_stops_before_playing_when_it_should_not_write(self):
        self.refused("dentro del repo", out=sonido.REPO / "salida-que-no-debe-crearse")
        with mock.patch.object(sonido, "check_outside_repo"):
            self.refused("falta para el montaje", video=self.folder / "no-esta.mp4", brand=self.folder)
            for seconds in (24, 26):
                video = self.folder / f"{seconds}.mp4"
                arreglos.ffmpeg("-f", "lavfi", "-i", f"color=s=64x36:r=30:d={seconds}", "-c:v", "libx264", "-preset", "ultrafast", video)
                self.refused("el vídeo no dura", video=video, brand=self.folder)
            out = self.folder / "salida"
            out.mkdir()
            (out / "taller-2-arpa-montada.mp4").touch()
            self.refused("--rehacer")
            (out / "otra.txt").write_text("ajeno")
            self.refused("no son de esta orden .*otra.txt", redo=True)
            self.assertEqual((out / "otra.txt").read_text(), "ajeno")


if __name__ == "__main__":
    unittest.main()
