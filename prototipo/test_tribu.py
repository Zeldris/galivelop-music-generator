import contextlib
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))     # para correrlo también desde la raíz
import arreglos  # noqa: E402
import sonido  # noqa: E402
import tribu  # noqa: E402

try:
    import numpy
    from scipy.io import wavfile
except ImportError:
    numpy = None


class Music(unittest.TestCase):
    def broken(self, why, **change):
        pieces = copy.deepcopy(tribu.PIECES)
        pieces["muestra-8"].update(change)
        with mock.patch.object(tribu, "PIECES", pieces), self.assertRaisesRegex(ValueError, why):
            tribu.check_music()

    def test_the_written_music_passes(self):
        tribu.check_music()

    def test_overlaps_and_long_notes_outside_the_chord_stop(self):
        self.broken("pisa la siguiente", canto=[(50, 0, 2), (53, 1, 1)])
        self.broken("no es del acorde", canto=[(52, 0, 2)])

    def test_marks_and_bars_must_fit(self):
        with mock.patch.object(tribu, "ANCHORS", ((0, 0.0), (17, 9.9), (71, 42.4))), self.assertRaisesRegex(ValueError, "primer tiempo"):
            tribu.check_music()
        with mock.patch.object(tribu, "BARS", tribu.BARS[:-1]), self.assertRaisesRegex(ValueError, "no encajan"):
            tribu.check_music()

    def test_the_first_two_tilted_scales_go_in_five_and_the_third_and_the_straight_ones_in_four(self):
        self.assertEqual([b for a, b in tribu.BARS if 16 <= a < 31], [5, 5, 5])
        self.assertEqual(dict(tribu.BARS)[31], 4)                      # la 3.ª balanza, en 4 a propósito: así se eligió
        self.assertEqual({b for a, b in tribu.BARS if a >= 47}, {4})

    def test_the_marks_are_those_of_the_commission(self):
        order = json.loads((Path(__file__).resolve().parent.parent / "encargos/P-ghffwg.json").read_text())["marcas"]
        names = ("idea", "balanza1", "balanza2", "balanza3", "juntas", "reescribe", "moneda", "detras")
        self.assertEqual([s for _, s in tribu.ANCHORS], [order[n] for n in names])

    def test_the_answer_is_the_call_backwards(self):
        self.assertEqual([n for n, *_ in tribu.ANSWER], [n for n, *_ in reversed(tribu.CALL)])
        self.assertEqual([d for *_, d in tribu.ANSWER], [d for *_, d in reversed(tribu.CALL)])

    def test_the_straight_mirror_bars_read_the_same_from_both_sides(self):
        for at in (8, *(a for a, _ in tribu.BARS if a >= 47 and a != 63)):
            hits = {(b - at, p > 0) for _, _, b, p in tribu.mirror_drums(at, 4) if p}
            with self.subTest(at=at):
                self.assertTrue(hits)
                self.assertEqual(hits, {(4 - b, not right) for b, right in hits})

    def test_each_bar_in_five_has_one_hit_too_many_on_the_right(self):
        for at in (16, 21, 26):
            extra = [p for _, _, b, p in tribu.mirror_drums(at, 5) if b - at >= 4]
            with self.subTest(at=at):
                self.assertEqual(len(extra), 1)
                self.assertGreater(extra[0], 0)

    def test_with_the_coin_all_the_weight_goes_to_the_right(self):
        sides = [p for _, _, _, p in tribu.mirror_drums(63, 4) if p]
        self.assertTrue(sides)
        self.assertTrue(all(p > 0 for p in sides))


class Playing(unittest.TestCase):
    def test_something_sounds_exactly_on_every_mark(self):
        for name, piece in tribu.PIECES.items():
            begins = {round(b, 6) for notes in tribu.perform(piece).values() for _, _, b, _ in notes}
            hits = {beat for _, _, beat, _ in tribu.drums_of(piece)}
            for beat, second in tribu.ANCHORS:
                with self.subTest(name=name, second=second):
                    self.assertIn(round(second, 6), begins)
                    self.assertIn(beat, hits)

    def test_a_voice_never_steps_on_the_same_note(self):
        for piece in tribu.PIECES.values():
            for notes in tribu.perform(piece).values():
                for i, (note, _, begin, stop) in enumerate(notes):
                    self.assertGreater(stop, begin)
                    self.assertFalse([1 for n, _, b, _ in notes[i + 1:] if n == note and b < stop])

    def test_every_hit_has_a_drum_and_a_layer(self):
        for piece in tribu.PIECES.values():
            for drum, velocity, beat, pan in tribu.drums_of(piece):
                self.assertIn(drum, tribu.DRUMS)
                self.assertTrue(30 < velocity <= 127 and 0 <= beat <= tribu.END and -1 <= pan <= 1)


class Takes(unittest.TestCase):
    def test_the_shared_table_of_instruments_is_left_as_it_was(self):
        before = dict(sonido.INSTRUMENTS)
        self.assertNotIn("tuba", before)
        with self.assertRaises(RuntimeError), tribu.own_instruments():
            self.assertIn("tuba", sonido.INSTRUMENTS)
            raise RuntimeError
        self.assertEqual(sonido.INSTRUMENTS, before)
        tribu.problems("/no/existe")
        self.assertEqual(sonido.INSTRUMENTS, before)

    def test_layers_take_only_their_files_and_what_is_missing_is_said(self):
        with tempfile.TemporaryDirectory() as base:
            folder = Path(base) / "bancos" / tribu.DRUMS["mano"][0] / "hand"
            folder.mkdir(parents=True)
            for name in ("EthnicLargeHand_hit_p_1.wav", "EthnicLargeHand_hit_pp_1.wav", "EthnicLargeHand_brush_1.wav"):
                (folder / name).touch()
            drum = Path(base) / "bancos" / tribu.DRUMS["bombo"][0]
            drum.mkdir(parents=True)
            for name in ("bassdrum_hit_mf2.wav", "bassdrum_hit_f.wav", "bassdrum_hit_ff.wav"):
                (drum / name).touch()
            self.assertEqual([[p.name for p in layer] for layer in tribu.takes(base, "mano")],
                             [["EthnicLargeHand_hit_pp_1.wav"], ["EthnicLargeHand_hit_p_1.wav"], []])
            self.assertEqual([[p.name for p in layer] for layer in tribu.takes(base, "bombo")], [[], [], ["bassdrum_hit_mf2.wav"], ["bassdrum_hit_f.wav"]])
            with mock.patch.object(sonido, "missing", return_value=[]):
                self.assertTrue(any("«mano», capa f/ff" in p for p in tribu.problems(base)))


class Folder(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.out = Path(folder.name) / "tribu"

    def test_what_is_there_is_only_replaced_when_asked(self):
        tribu.check_folder(self.out)
        self.out.mkdir()
        tribu.check_folder(self.out)
        (self.out / "muestra-8.wav").write_text("vieja")
        with self.assertRaisesRegex(SystemExit, "--rehacer"):
            tribu.check_folder(self.out)
        tribu.check_folder(self.out, redo=True)

    def test_a_folder_with_other_things_is_never_replaced(self):
        self.out.mkdir()
        (self.out / "muestra-5.wav").touch()
        with self.assertRaisesRegex(SystemExit, "muestra-5.wav"):
            tribu.check_folder(self.out, redo=True)

    def test_swap_replaces_everything_and_gives_back_the_old_if_it_fails(self):
        self.out.mkdir()
        (self.out / "muestra-8.wav").write_text("vieja")
        with self.assertRaises(FileNotFoundError):
            tribu.swap(self.out.with_name("no-existe"), self.out)
        self.assertEqual((self.out / "muestra-8.wav").read_text(), "vieja")
        new = self.out.with_name("nueva")
        new.mkdir()
        (new / "muestra-9.wav").write_text("nueva")
        tribu.swap(new, self.out)
        self.assertEqual([p.name for p in self.out.parent.rglob("*")], ["tribu", "muestra-9.wav"])


class Make(unittest.TestCase):
    """`make` de verdad, con podman, ffmpeg y los medidores simulados."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.out = self.root / "tribu"
        (self.root / "base").mkdir()

    def run_make(self, seconds=tribu.LENGTH, level=None, during=lambda: None, redo=False):
        self.renders = 0

        def podman(order, **_):
            self.renders += 1
            (Path(order[order.index("--trabajo") + 1]) / "medidas.json").write_text(json.dumps({"dudosas": [], "muestras": {n: {} for n in tribu.PIECES}}))
            during()
        with mock.patch.object(tribu, "problems", return_value=[]), mock.patch.object(tribu.subprocess, "run", podman), \
                mock.patch.object(arreglos, "check_video", Path), mock.patch.object(arreglos, "ffmpeg", lambda *a: Path(a[-1]).write_text("audio")), \
                mock.patch.object(sonido, "check_outside_repo"), mock.patch.object(sonido, "seconds_of", return_value=seconds), \
                mock.patch.object(sonido, "loudness", return_value=level or {"lufs": -20.0, "pico": -6.0, "lra": 1.0}), contextlib.redirect_stdout(None):
            return tribu.make(self.root / "base", self.out, self.root / "video.mp4", redo)

    def test_it_leaves_the_samples_and_their_card(self):
        self.run_make()
        self.assertEqual(sorted(p.name for p in self.out.iterdir()), sorted(["fuentes.json", *(f"{n}.{k}" for n in tribu.PIECES for k in ("wav", "mp3", "mp4"))]))

    def test_another_length_leaves_nothing(self):
        for seconds in (30.0, 45.0):
            with self.subTest(seconds), self.assertRaisesRegex(SystemExit, "tiene que durar"):
                self.run_make(seconds=seconds)
            self.assertFalse(self.out.exists())

    def test_loudness_or_peak_out_of_range_leave_nothing(self):
        # Las dos lecturas (antes y después de la ganancia) dan lo mismo: con -26 LUFS el objetivo sigue en -20.
        for level, why in (({"lufs": -26.0, "pico": -12.0, "lra": 1.0}, "'lufs': -26.0"), ({"lufs": -20.0, "pico": -1.0, "lra": 1.0}, "'pico': -1.0")):
            with self.subTest(why), self.assertRaisesRegex(SystemExit, why):
                self.run_make(level=level)
            self.assertFalse(self.out.exists())

    def test_what_arrives_during_the_render_is_not_deleted(self):
        self.out.mkdir()
        with self.assertRaisesRegex(SystemExit, "ajeno.txt"):
            self.run_make(during=lambda: (self.out / "ajeno.txt").write_text("mío"))
        self.assertEqual((self.out / "ajeno.txt").read_text(), "mío")
        self.assertEqual(sorted(p.name for p in self.root.rglob("*") if p.is_file()), ["ajeno.txt"])

    def test_what_is_left_of_a_cut_attempt_stops_before_the_render(self):
        old = self.root / ".tribu-vieja"
        old.mkdir()
        with self.assertRaisesRegex(SystemExit, "intento anterior"):
            self.run_make()
        self.assertEqual(self.renders, 0)
        self.assertTrue(old.exists())


@unittest.skipUnless(numpy, "sin numpy: estas pruebas se corren dentro de la imagen (motor/muestreado.md)")
class Drums(unittest.TestCase):
    def test_a_hit_sounds_on_its_mark(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            takes = base / "bancos" / tribu.DRUMS["maza"][0]
            takes.mkdir(parents=True)
            t = numpy.arange(sonido.RATE) / sonido.RATE
            hit = 0.5 * numpy.sin(2 * numpy.pi * 130 * t) * numpy.exp(-6 * t)
            wavfile.write(takes / "EthnicLargeMallet_hit_f_1.wav", sonido.RATE, hit.astype(numpy.float32))
            bus = tribu.drum_bus(base, [("maza", 100, 16, 0.0)], numpy.zeros((10, 2)), -12, {})
        level = numpy.abs(bus).max(1)
        first = int(numpy.argmax(level > 0.1 * level.max())) / sonido.RATE
        self.assertAlmostEqual(first, 9.9, delta=0.02)


if __name__ == "__main__":
    unittest.main()
