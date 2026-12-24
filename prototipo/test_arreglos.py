"""Pruebas de las tres muestras de dirección (arreglos.py); sin muestras, sin podman y sin audio."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import arreglos  # noqa: E402
import sonido  # noqa: E402

MIDI_PRESENT = all((sonido.BASE / w["archivo"]).is_file() for w in arreglos.MIDIS)


def grid(line):
    """La nota que suena en cada corchea del canon."""
    cells = [None] * arreglos.CANON_END
    for note, start, length in line:
        cells[start:start + length] = [note] * length
    return cells


class Canon(unittest.TestCase):
    def setUp(self):
        self.voices = arreglos.canon_voices()[0]

    def test_eighteen_bars_and_every_written_note_once(self):
        first = self.voices["voz1"]
        self.assertEqual(max(a + d for _, a, d in first), 144)
        written = [t for t in arreglos.CANON.replace("\n", "|").replace("|", " ").split() if t[0] != "r"]
        self.assertEqual(len(first), len(written) - sum(t.endswith("~") for t in written))

    def test_the_second_voice_is_the_first_one_backwards(self):
        self.assertEqual(grid(self.voices["voz2"]), grid(self.voices["voz1"])[::-1])
        self.assertEqual(arreglos.mirrored(self.voices["voz2"]), self.voices["voz1"])
        self.assertEqual(len(self.voices["voz2"]), len(self.voices["voz1"]))

    def test_a_tie_is_one_note(self):
        self.assertIn((67, 22, 4), self.voices["voz1"])
        self.assertIn((67, 144 - 26, 4), self.voices["voz2"])

    def test_a_tie_between_two_notes_is_refused(self):
        with self.assertRaisesRegex(ValueError, "ligadura entre notas distintas"):
            arreglos.canon_line("c/4 d/4~|e/4 f/4")

    def test_the_bass_doubles_the_theme_an_octave_below(self):
        theme = grid(self.voices["voz1"])[:72] + grid(self.voices["voz2"])[72:]
        self.assertEqual(grid(self.voices["bajo"]), [n and n - 12 for n in theme])


# Dos pistas inventadas, en blancas, como las da `sonido.read_midi`: la forma de la pieza de Schumann.
UPPER = [(71, 0.0, 0.5), (67, 1 / 3, 0.5), (67, 8.0, 8.5), (71, 8.0, 8.5), (74, 14.0, 14.5)]
LOWER = [(55, 0.0, 0.25), (59, 0.0, 1 / 6), (62, 1 / 6, 1 / 3), (50, 13.0, 14.0), (47, 13.0, 13.375), (59, 21 + 1 / 6, 21 + 2 / 3)]


class Voices(unittest.TestCase):
    def test_the_split_of_schumann_loses_nothing(self):
        parts = arreglos.schumann_split([UPPER, LOWER])
        self.assertEqual(sum(map(len, parts.values())), len(UPPER) + len(LOWER))
        self.assertEqual([n for n, _, _ in parts["melodia"]], [71, 71, 74])
        self.assertEqual([n for n, _, _ in parts["segunda"]], [67])
        self.assertEqual([n for n, _, _ in parts["bajo"]], [55, 47])
        self.assertEqual(sorted(n for n, _, _ in parts["interior"]), [50, 59, 59, 62, 67])

    def test_rameau_doubles_only_the_top_line_and_the_long_bass_notes(self):
        right = [(67, 0.0, 2.0), (62, 0.25, 2.0), (70, 2.0, 2.5)]
        left = [(31, 0.0, 0.5), (43, 0.0, 0.5), (26, 0.5, 1.0), (45, 1.0, 1.25), (64, 1.25, 2.0)]
        voices, about = arreglos.rameau_voices([right, left])
        self.assertEqual([n for n, _, _ in voices["doble"]], [67, 70])
        # El sol grave se queda escrito, el re sube una octava, la corchea no se dobla y el mi agudo baja.
        self.assertEqual([n for n, _, _ in voices["bajo"]], [31, 38, 52])
        self.assertEqual(about["contrabajo_notas_cambiadas_de_octava"], 2)

    def test_rameau_bass_drops_what_starts_over_a_lower_note(self):
        # Compás 23: mi bemol de dos tiempos abajo y un re encima que, bajado de octava, chocaría con él.
        left = [(51, 44.0, 45.0), (62, 44.5, 45.0)]
        voices, _ = arreglos.rameau_voices([[], left])
        self.assertEqual([n for n, _, _ in voices["bajo"]], [51])

    def test_rameau_ends_on_the_first_beat_of_bar_32_and_lets_it_ring(self):
        right = [(69, 61.75, 62.0), (70, 62.0, 64.0)]
        left = [(41, 61.5, 62.0), (46, 62.0, 62.25), (50, 62.25, 62.5), (62, 63.0, 63.25)]
        voices, _ = arreglos.rameau_voices([right, left])
        self.assertEqual(voices["derecha"][-1], (70, 124.0, 2.0))
        self.assertEqual(voices["izquierda"][1:], [(46, 124.0, 2.0), (50, 124.5, 1.5)])
        self.assertEqual([n for n, _, _ in voices["bajo"]], [41, 46])

    def test_other_number_of_tracks(self):
        with self.assertRaisesRegex(ValueError, "2 pistas y el MIDI trae 1"):
            arreglos.quarters([UPPER], 44)

    def test_the_canon_fits_the_instruments(self):
        self.check({"muestra-5": arreglos.canon_voices()})

    @unittest.skipUnless(MIDI_PRESENT, "los MIDI no están en git: sin ellos no hay qué comprobar")
    def test_every_piece_fits_its_instruments(self):
        self.check(arreglos.load_pieces(sonido.BASE))

    def check(self, pieces):
        for name, (voices, _) in pieces.items():
            played = arreglos.perform(name, voices)
            for voice, instrument, *_ in arreglos.PIECES[name]["partes"]:
                low, high = arreglos.SPAN[instrument]
                self.assertEqual([n for n, *_ in played[voice]], [n for n, _, _ in sorted(voices[voice], key=lambda x: (x[1], x[0]))])
                self.assertTrue(all(low <= n <= high for n, *_ in played[voice]), f"{name} {voice}")
                self.assertTrue(all(0 <= begin < stop <= arreglos.HOLD for _, _, begin, stop in played[voice]), f"{name} {voice}")

    def test_a_low_note_is_taken_from_the_layer_that_has_it(self):
        found = [(35, 0, Path("suave")), (31, 1, Path("fuerte"))]
        self.assertEqual(str(sonido.choose(found, 31, 0, 2)[0][2]), "fuerte")
        self.assertEqual(str(sonido.choose(found, 35, 0, 2)[0][2]), "suave")
        self.assertEqual(str(sonido.choose(found, 31, 0)[0][2]), "suave")


class Timing(unittest.TestCase):
    def clock(self, name):
        piece = arreglos.PIECES[name]
        return arreglos.tempo_clock(piece["anclas"], piece["forma"])

    def test_the_boundaries_fall_on_the_picture(self):
        for name, position, seconds in (("muestra-5", 72, 21.2), ("muestra-5", 144, 42.4), ("muestra-6", 64, 21.2), ("muestra-6", 124, 42.4),
                                        ("muestra-7", 28, 28.2), ("muestra-7", 44, 42.4)):
            self.assertAlmostEqual(self.clock(name)(position), seconds, places=9)
        self.assertLess(abs(self.clock("muestra-7")(16) - 14.4), 0.3)

    def test_the_theme_comes_back_at_nearly_the_same_tempo(self):
        clock = self.clock("muestra-7")
        first, again = (12 / (clock(a + 12) - clock(a)) for a in (0, 28))
        self.assertLess(abs(again / first - 1), 0.06)

    def test_the_tempo_never_stops_nor_goes_back(self):
        for name, piece in arreglos.PIECES.items():
            clock, end = self.clock(name), piece["anclas"][-1][0]
            times = [clock(i / 16) for i in range(end * 16 + 1)]
            self.assertTrue(all(b > a for a, b in zip(times, times[1:])), name)

    def test_the_note_on_the_boundary_is_not_displaced(self):
        voices = arreglos.canon_voices()[0]
        played = arreglos.perform("muestra-5", voices)
        onsets = [begin for notes in played.values() for _, _, begin, _ in notes if abs(begin - 21.2) < 0.05]
        self.assertTrue(onsets)
        self.assertTrue(all(abs(b - 21.2) < 1e-9 for b in onsets))
        self.assertEqual(played, arreglos.perform("muestra-5", voices))

    def test_under_the_limit(self):
        self.assertLessEqual(arreglos.LENGTH, sonido.MAX_S)
        self.assertLess(arreglos.FADE[1], arreglos.LENGTH)
        self.assertGreater(arreglos.HOLD, arreglos.FADE[1])      # nada se suelta dentro del fundido


class Publishing(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base, self.out = Path(folder.name, "base"), Path(folder.name, "out")
        self.out.mkdir()
        (self.out / "muestra-5.wav").write_bytes(b"de antes")
        (self.out / "fuentes.json").write_text("de antes")

    def make(self, broken=None):
        run, level = subprocess.run, {"lufs": -20.0, "pico": -10.0, "lra": 1.0}

        def fake(order, **kw):
            if order[0] == "git":
                return run(order, **kw)
            if order[0] == "podman":
                work = Path(order[order.index("--trabajo") + 1])
                empty = {"muestras": {n: {} for n in arreglos.PIECES}, "partes_sueltas": {}, "dudosas": []}
                (work / "medidas.json").write_text(json.dumps(empty))
            elif broken and Path(order[-1]).name == broken:
                raise subprocess.CalledProcessError(1, order)
            else:
                Path(order[-1]).write_bytes(b"audio")
        with mock.patch.object(arreglos, "check_video", return_value=Path("video.mp4")), mock.patch.object(arreglos, "problems", return_value=[]), \
                mock.patch.object(arreglos.subprocess, "run", fake), mock.patch.object(sonido, "seconds_of", return_value=arreglos.LENGTH), \
                mock.patch.object(sonido, "loudness", return_value=level):
            arreglos.make(self.base, self.out, "video.mp4")

    def test_a_failure_half_way_leaves_what_was_there(self):
        with self.assertRaises(subprocess.CalledProcessError):
            self.make(broken="muestra-6.mp3")
        self.assertEqual(sorted(p.name for p in self.out.iterdir()), ["fuentes.json", "muestra-5.wav"])
        self.assertEqual((self.out / "muestra-5.wav").read_bytes(), b"de antes")
        self.assertEqual((self.out / "fuentes.json").read_text(), "de antes")

    def test_the_card_carries_the_whole_piano_credit(self):
        self.make()
        card = json.loads((self.out / "fuentes.json").read_text())
        self.assertEqual((self.out / "muestra-5.wav").read_bytes(), b"audio")
        self.assertEqual(len(list(self.out.iterdir())), 10)
        self.assertEqual(card["cadena"]["objetivo_lufs"], -20.0)
        doc = " ".join((HERE.parent / "motor/muestreado.md").read_text().split())
        self.assertIn(f"«{card['creditos']}»", doc)


class Refusals(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.video = self.folder / "video.mp4"
        self.video.write_bytes(b"video")
        seconds = mock.patch.object(sonido, "seconds_of", return_value=70.0)
        seconds.start()
        self.addCleanup(seconds.stop)

    def refused(self, reason, out=None, video=None):
        with mock.patch.object(arreglos.shutil, "rmtree") as rmtree, self.assertRaisesRegex(SystemExit, reason):
            arreglos.make(self.folder / "base", out or self.folder / "out", video or self.video)
        rmtree.assert_not_called()

    def test_missing_video_before_anything_else(self):
        with mock.patch.object(arreglos, "problems") as problems:
            self.refused("falta el vídeo", video=self.folder / "no.mp4")
        problems.assert_not_called()

    def test_short_video(self):
        with mock.patch.object(sonido, "seconds_of", return_value=30.0):
            self.refused("el vídeo dura 30.0 s")

    def test_output_inside_the_repo(self):
        self.refused("dentro del repo", out=HERE / "salida")

    def test_wrong_fingerprint(self):
        (self.folder / "base" / "obra").mkdir(parents=True)
        for work in arreglos.MIDIS:
            (self.folder / "base" / work["archivo"]).write_bytes(b"otra cosa")
        self.refused("no es la esperada")


if __name__ == "__main__":
    unittest.main()
