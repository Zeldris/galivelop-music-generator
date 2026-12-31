"""Lo que sirve para escribir música debajo de una voz: la rejilla, las pausas y lo que se comprueba de lo escrito."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))     # para correrlo también desde la raíz
import apertura_tiempos as tiempos  # noqa: E402
import entera  # noqa: E402
import frases  # noqa: E402

BAR = 4 * entera.BEAT


class Grid(unittest.TestCase):
    def test_scene_5_enters_at_the_beginning_of_a_bar(self):
        bars = (tiempos.SECONDS - frases.SECOND_AT) / BAR
        self.assertAlmostEqual(bars, round(bars), places=9)

    def test_the_blow_falls_inside_the_fall_and_before_the_silence(self):
        blow = frases.second_of(frases.BLOW, frases.FIRST_AT)
        self.assertAlmostEqual(blow, 15.18, places=2)
        self.assertTrue(tiempos.FALL[0] < blow < tiempos.FALL[1])
        self.assertTrue(blow < frases.SILENCE[0] <= tiempos.SCREAM[0] and tiempos.ECHO_END <= frases.SILENCE[1])


class Strokes(unittest.TestCase):
    def test_hands_take_turns_and_a_drum_stays_in_its_place(self):
        self.assertEqual(frases.hands([(0, 60), (1, 70)], 5), [("mano", 65, 0, 0.3, 0.0), ("mano", 75, 1, -0.3, 0.0)])
        self.assertEqual(frases.drum("bombo", [(2, 90)], 0.1), [("bombo", 90, 2, 0.1, 0.0)])

    def test_a_roll_grows_and_stops_before_its_end(self):
        self.assertEqual(frases.roll(4, 6, 0.5, 60, 90), [(4, 60), (4.5, 70), (5, 80), (5.5, 90)])
        self.assertEqual(frases.roll(4, 4.5, 0.5, 60, 90), [(4, 60)])


class Written(unittest.TestCase):
    def test_equal_bars_in_a_row_are_counted_by_what_sounds_and_where(self):
        start = frases.SECOND_AT
        hits = [("mano", 60 + b, start + b * BAR, 0.0, 0.0) for b in range(3)] + [("bombo", 60, start + 3 * BAR, 0.0, 0.0)]
        bars = frases.shapes({"golpes": hits, "notas": {"suelo": [(38, start + 4 * BAR + entera.BEAT, 1.0, 80)]}}, start)
        self.assertEqual(bars[4], {("suelo", 1.0)})
        self.assertEqual(frases.longest_repeat(bars), 3)
        same = {"x": 1}
        self.assertEqual(frases.longest_repeat({0: same, 2: same}), 1)

    def test_the_motif_of_scene_10_is_heard_also_among_soft_hits(self):
        soft = [("bombo", 60, 9.0 + i * entera.BEAT, 0.0, 0.0) for i in range(7)]
        self.assertTrue(frases.has_motif(entera.echo()["golpes"]))
        self.assertTrue(frases.has_motif(entera.echo()["golpes"] + soft))
        self.assertFalse(frases.has_motif(soft))

    def test_any_low_stroke_makes_the_motif_and_a_high_one_does_not(self):
        times = [9.0 + i * entera.MOTIF_GAP for i in range(3)]
        for name in ("bombo", "maza", "tenor grave", "freno", "gong", "marco"):
            with self.subTest(name):
                self.assertTrue(frases.has_motif([(name, 90, at, 0.0, 0.0) for at in times]))
        self.assertFalse(frases.has_motif([("tenor agudo", 90, at, 0.0, 0.0) for at in times]))

    def test_the_motif_is_heard_in_the_timpani_and_among_other_drums(self):
        times = [9.0 + i * entera.MOTIF_GAP for i in range(3)]
        self.assertTrue(frases.has_motif([], [(38, at, 1.0, 100) for at in times]))
        self.assertFalse(frases.has_motif([], [(38, at, 1.0, 100) for at in times[:2]]))
        between = [("bombo", 100, 9.0 + beat * entera.BEAT, 0.0, 0.0) for beat in (1, 5)]          # juntos, ya no son tres seguidos
        self.assertFalse(frases.has_motif(between))
        self.assertTrue(frases.has_motif([("gong", 90, at, 0.0, 0.0) for at in times] + between))


class Voice(unittest.TestCase):
    def test_a_gap_goes_from_the_end_of_a_phrase_to_the_next(self):
        found = frases.gaps()
        self.assertEqual(len(found), len(tiempos.PHRASES) - 1)
        self.assertEqual((found[0], found[3]), ((2.45, 3.5), (12.0, 12.58)))

    def test_melody_over_a_phrase_is_named_and_one_in_the_gap_is_not(self):
        inside, over, whole, touching = (62, 2.5, 0.9, 80), (64, 3.2, 0.5, 80), (65, 2.0, 2.0, 80), (67, 2.45, 1.05, 80)
        self.assertEqual(frases.melody_under_voice([inside, over, whole, touching]), [over, whole])
        self.assertEqual(frases.melody_under_voice([inside, over, whole, touching], 0.25), [whole])


if __name__ == "__main__":
    unittest.main()
