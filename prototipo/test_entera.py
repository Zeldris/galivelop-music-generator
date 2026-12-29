import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))     # para correrlo también desde la raíz
import eco  # noqa: E402
import entera  # noqa: E402
import marcha  # noqa: E402
import sonido  # noqa: E402
from test_marcha import pcm  # noqa: E402

try:
    import numpy as np
    import scipy  # noqa: F401
except ImportError:
    np = None


class Times(unittest.TestCase):
    def test_eleven_scenes_one_after_another(self):
        at = entera.starts()
        self.assertEqual(list(at), list(range(1, 12)))
        for scene in range(1, 11):
            self.assertAlmostEqual(at[scene] + entera.SCENES[scene], at[scene + 1], places=3)
        self.assertAlmostEqual(at[11] + entera.SCENES[11], entera.total(), places=3)

    def test_the_spoken_scenes_hold_their_voice(self):
        for scene, seconds in entera.VOICE_S.items():
            self.assertGreaterEqual(entera.SCENES[scene], 0.6 + seconds)     # más el respiro entre escenas

    def test_the_march_lasts_scenes_7_and_8(self):
        work = entera.march_78()
        self.assertAlmostEqual(work["segundos"], entera.SCENES[7] + entera.SCENES[8], places=3)
        self.assertAlmostEqual(work["anclas"][-1][1], work["segundos"], places=3)


class March(unittest.TestCase):
    def test_marcha_b2_does_not_change(self):
        before = marcha.march_b_two_words()
        entera.march_78()
        self.assertEqual(marcha.march_b_two_words(), before)
        self.assertEqual(marcha.WORKS["marcha-B2"], marcha.march_b_two_words)

    def test_scene_7_is_the_chosen_one(self):
        old, new = marcha.march_b_two_words(), entera.march_78()
        self.assertEqual([h for h in new["golpes"] if h[2] < 32], [h for h in old["golpes"] if h[2] < 32])
        self.assertEqual([c for c in new["gritos"] if c[1] < 32], [c for c in old["gritos"] if c[1] < 32])
        for voice, notes in old["voces"].items():
            self.assertEqual([n for n in new["voces"][voice] if n[1] < 32], [n for n in notes if n[1] < 32])
        for beat in (0, 10, 29, 32):
            self.assertAlmostEqual(marcha.clock_of(new)(beat), marcha.clock_of(old)(beat), places=6)

    def test_scene_8_keeps_the_end_later_and_keeps_every_shout(self):
        old, new = marcha.march_b_two_words(), entera.march_78()
        self.assertEqual([c[0] for c in new["gritos"]], [c[0] for c in old["gritos"]])
        self.assertEqual({c[1] for c in new["gritos"] if c[1] >= 32}, {72 + entera.EXTRA})

    def test_nothing_starts_in_the_dry_gap_of_the_joke(self):
        work = entera.march_78()
        a, b = entera.HOLE_ADDED
        self.assertIn((a, b), work["huecos"])
        self.assertFalse([h for h in work["golpes"] if a <= h[2] < b])
        self.assertFalse([n for notes in work["voces"].values() for n in notes if a <= n[1] < b])


class Music(unittest.TestCase):
    def test_what_is_written_is_valid(self):
        entera.check_music()

    def refused(self, reason, **changes):
        entry = {**entera.block("prueba", changes.pop("scene", 6), -9, (0, 1)), **changes}
        with mock.patch.object(entera, "blocks", lambda: [entry]), self.assertRaisesRegex(ValueError, reason):
            entera.check_music()

    def test_what_breaks_the_rules_is_refused(self):
        self.refused("en un hueco", huecos=((8.0, 9.0),), golpes=[("maza", 90, 8.5, 0.0, 0.0)])
        self.refused("fuera de su escena", golpes=[("maza", 90, 30.0, 0.0, 0.0)])
        self.refused("silencio de la escena 7", scene=7, golpes=[("maza", 90, 17.0, 0.0, 0.0)])
        self.refused("tambor sin ganancia", golpes=[("tronco", 90, 1.0, 0.0, 0.0)])
        self.refused("voz sin instrumento", notas={"marimba": [(60, 1.0, 1.0, 80)]})

    def test_a_block_drops_what_falls_in_its_gaps(self):
        entry = entera.block("prueba", 6, -9, (0, 1), {"suelo": [(38, 1.0, 0.5, 80), (38, 7.8, 0.5, 80)]}, [("maza", 90, 8.2, 0.0, 0.0)], holes=((8.0, 9.0),))
        self.assertEqual(entry["notas"]["suelo"], [(38, 1.0, 0.5, 80)])
        self.assertEqual(entry["golpes"], [])

    def test_the_motif_is_three_hits_and_the_trombones_only_answer_it_in_scene_10(self):
        entries = {e["nombre"]: e for e in entera.blocks()}
        for name, scene in (("eco", 2), ("motivo-10", 10)):
            drums = sorted({h[2] for h in entries[name]["golpes"] if h[0] == "bombo" and h[2] >= entera.MOTIF_AT[scene]})
            self.assertEqual(len(drums), 3, name)
            for first, second in zip(drums, drums[1:]):
                self.assertAlmostEqual(second - first, entera.MOTIF_GAP, places=6)
        self.assertEqual([h[4] for h in entries["eco"]["golpes"] if h[0] == "bombo"], [0.0, 0.45, 0.9])
        self.assertFalse(entries["eco"]["notas"])
        self.assertEqual([e["nombre"] for e in entera.blocks() if e["notas"].get("canto")], ["motivo-10"])
        self.assertEqual(len(entries["motivo-10"]["notas"]["canto"]), 3)

    def test_recorded_instruments_without_marimba(self):
        self.assertFalse({instrument for instrument, *_ in entera.PARTS.values()} & {"marimba", "piano"})


class Lines(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.shouts = Path(folder.name)
        for voice in entera.march_78()["gritos"]:
            pcm(self.shouts / f"{voice[0]}-grave.wav", 1.0, channels=1)

    def test_a_line_across_two_scenes_is_refused(self):
        entera.check_lines([(1.0, 2.0, "x")], self.shouts)
        with self.assertRaisesRegex(ValueError, "no cabe en una sola escena"):
            entera.check_lines([(7.5, 8.5, "x")], self.shouts)

    def test_a_shout_over_the_narration_is_refused(self):
        first = entera.starts()[7] + marcha.calls(entera.march_78())[0][1]
        with self.assertRaisesRegex(ValueError, "pisa el texto"):
            entera.check_lines([(first, first + 0.5, "x")], self.shouts)


class Sound(unittest.TestCase):
    def files(self, folder, **samples):
        paths = []
        for stem in ("entera", "musica", "gritos"):
            paths.append(Path(folder) / f"{stem}.wav")
            pcm(paths[-1], entera.total(), samples.get(stem))
        return paths

    def test_the_silence_the_shouts_and_the_sum_are_checked_on_the_files(self):
        silence = entera.march_silence()
        inside, out = silence[0] + 1, 10.0
        with tempfile.TemporaryDirectory() as folder:
            entera.check_sound(self.files(folder, entera={100.0: 500}, gritos={100.0: 500}), entera.total(), silence)
            for reason, samples in (("no está a cero", {"entera": {inside: 500}, "musica": {inside: 500}}),
                                    ("fuera de las escenas 7 y 8", {"entera": {out: 500}, "gritos": {out: 500}}),
                                    ("no suman la entera", {"entera": {out: 5000}})):
                with self.subTest(reason), self.assertRaisesRegex(SystemExit, reason):
                    entera.check_sound(self.files(folder, **samples), entera.total(), silence)

    def test_the_video_shows_each_scene_number(self):
        with tempfile.TemporaryDirectory() as folder:
            filters = entera.scene_filter(folder)
            self.assertEqual(filters.count("drawtext="), 11)
            self.assertEqual((Path(folder) / "escena-10.txt").read_text(), "Escena 10")

    def test_no_output_inside_the_repo(self):
        with self.assertRaisesRegex(SystemExit, "dentro del repo"):
            entera.make(sonido.BASE, entera.Path(__file__).resolve().parent / "salida")

    @unittest.skipIf(np is None, "faltan numpy y scipy")
    def test_the_wind_has_no_hiss_and_the_keys_are_always_the_same(self):
        size = 4 * entera.RATE
        air = entera.wind(size, ((0.0, 1.0), (4.0, 1.0)))
        power = np.abs(np.fft.rfft(air.mean(1))) ** 2
        high = power[np.fft.rfftfreq(size, 1 / entera.RATE) > 3000].sum()
        self.assertGreater(power.sum(), 0)
        self.assertLess(high / power.sum(), 1e-3)
        strokes = [(0.5, 1.0), (1.0, 1.8)]
        self.assertTrue(np.array_equal(entera.typing(size, strokes), entera.typing(size, strokes)))
        self.assertEqual(np.abs(entera.typing(size, strokes)[:int(0.49 * entera.RATE)]).max(), 0)


if __name__ == "__main__":
    unittest.main()
