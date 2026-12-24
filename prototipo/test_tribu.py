import copy
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import sonido
import tribu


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

    def test_the_tilted_scales_go_in_five_and_the_straight_ones_in_four(self):
        self.assertEqual([b for a, b in tribu.BARS if 16 <= a < 31], [5, 5, 5])
        self.assertEqual({b for a, b in tribu.BARS if a >= 47}, {4})

    def test_the_answer_is_the_call_backwards(self):
        self.assertEqual([n for n, *_ in tribu.ANSWER], [n for n, *_ in reversed(tribu.CALL)])
        self.assertEqual([d for *_, d in tribu.ANSWER], [d for *_, d in reversed(tribu.CALL)])

    def test_the_straight_mirror_bar_reads_the_same_from_both_sides(self):
        hits = {(b, p > 0) for _, _, b, p in tribu.mirror_drums(8, 4) if p}
        self.assertEqual({(b - 8, right) for b, right in hits}, {(4 - (b - 8), not right) for b, right in hits})

    def test_a_tilted_bar_has_one_hit_too_many_on_the_right(self):
        extra = [(b, p) for _, _, b, p in tribu.mirror_drums(16, 5) if b - 16 >= 4]
        self.assertEqual(len(extra), 1)
        self.assertGreater(extra[0][1], 0)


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


if __name__ == "__main__":
    unittest.main()
