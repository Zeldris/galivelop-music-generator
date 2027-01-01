import importlib.util
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))     # para correrlo también desde la raíz
import base_tribu as base  # noqa: E402
import coro_tribu as coro  # noqa: E402
import cuerno_tribu as cuerno  # noqa: E402
import procedencia  # noqa: E402

NUMPY = importlib.util.find_spec("numpy") and importlib.util.find_spec("scipy")


def singer(note=42, voices="A", db=0, pan=0, cents=0, late=0, breath=20.0, first=0, skip=0.0, strikes=False):
    return (note, voices, db, pan, cents, late, breath, first, skip, strikes)


class Score(unittest.TestCase):
    def refused(self, why, *singers):
        with mock.patch.object(coro, "SINGERS", singers), self.assertRaisesRegex(ValueError, why):
            coro.check_score()

    def test_the_score_is_valid_and_both_versions_sing_it(self):
        coro.check_score()
        self.assertEqual(sorted({s[0] for s in coro.SINGERS}), [42, 46])
        self.assertEqual(len(coro.VERSIONS), 2)

    def test_a_note_outside_the_chord_is_refused(self):
        self.refused("no es del acorde", singer(note=40))

    def test_a_note_of_the_horn_is_refused(self):
        self.refused("del sitio del cuerno", singer(note=51))

    def test_a_note_too_far_from_a_take_is_refused(self):
        self.refused("coro de hombres: la nota 39 está a -8", singer(note=39))

    def test_breathing_outside_the_phrase_is_refused(self):
        self.refused("entra en el pulso 16", singer(breath=15.0))

    def test_breathing_all_at_once_is_refused(self):
        self.refused("respira a la vez", singer(), singer(note=46))

    def test_a_singer_too_far_from_the_others_is_refused(self):
        self.refused("es demasiado", singer(cents=30))

    def test_each_label_comes_when_its_instrument_comes_in(self):
        for name, spans in coro.labels().items():
            self.assertEqual([round(a, 2) for a, _, _ in spans], [0.0, 6.8, 8.98])
            self.assertEqual([text.startswith("+ cuerno") for _, _, text in spans], [False, True, False])
            self.assertIn("coro", spans[-1][2])

    def test_too_many_singers_attacking_the_final_stroke_are_refused(self):
        self.refused("se vacía: 3 de 4 callan a la vez", *(singer(breath=b, strikes=b < 21) for b in (18.5, 19.5, 20.0, 21.0)))

    def test_breaths_too_close_together_are_refused(self):
        self.refused("se vacía: 3 de 4 callan a la vez", *(singer(breath=b, strikes=b == 18.0) for b in (18.0, 20.0, 20.1, 20.2)))

    def test_nobody_attacking_the_final_stroke_is_refused(self):
        self.refused("nadie ataca el golpe final", singer(), singer(breath=22.0))

    def test_a_piece_shorter_than_its_rise_and_fall_is_refused(self):
        self.refused("del pulso 16 al 16.1 dura", singer(breath=16.1))

    def test_the_whole_score_is_checked_and_both_videos_are_made_with_four_loose_tracks(self):
        with mock.patch.object(base, "check_score") as woods, mock.patch.object(cuerno, "check_line") as horn, mock.patch.object(coro, "check_score") as own, \
                mock.patch.object(base, "produce") as produce:
            coro.make("salida")
        woods.assert_called_once_with(0)
        horn.assert_called_once_with()
        own.assert_called_once_with()
        labels, seconds, grains, loose = produce.call_args.args[4:]
        self.assertEqual((list(labels), seconds, loose), (list(coro.VERSIONS), cuerno.SECONDS, 4))
        self.assertEqual(set(grains), {cuerno.HORN, *coro.TAKES})

    def test_every_recording_is_in_the_catalogue_with_a_licence_that_can_be_used(self):
        sources = procedencia.load()["fuentes"]
        for name in coro.TAKES:
            self.assertIn(sources[name]["licencia"], ("CC0-1.0", "CC-BY-4.0"))
        self.assertIn("VocalSet", procedencia.credits(["vocalset-m7-u"], {"fuentes": sources}))


@unittest.skipUnless(NUMPY, "hacen falta numpy y scipy")
class Sound(unittest.TestCase):
    def note(self, midi, seconds=50.0, silence=(17.2, 22.5)):
        """Una nota con armónicos, el segundo más fuerte que la fundamental, y un silencio donde no cae ninguna toma."""
        import numpy as np
        t = np.arange(round(seconds * coro.RATE)) / coro.RATE
        phase = 2 * np.pi * 440 * 2 ** ((midi - 69) / 12) * t
        return (np.sin(phase) + 1.5 * np.sin(2 * phase) + 0.4 * np.sin(3 * phase)) * ((t < silence[0]) | (t > silence[1]))

    def recordings(self, path):
        name = Path(path).stem
        midi = coro.TAKES[name][0][0] if name in coro.TAKES else 58
        return coro.RATE, self.note(midi)[:, None]

    def layers(self):
        """La base (dos ruidos) y el cuerno, sin imagen ni bancos."""
        import numpy as np

        def stems(*args, **kwargs):
            rng = np.random.default_rng(1)
            frames = round(cuerno.SECONDS * coro.RATE)
            return {k: rng.standard_normal((frames, 2)) * 0.05 for k in ("tambor grande", "maderas")}, {"sonidos": {}}
        return mock.patch.object(base, "stems", stems), mock.patch.object(coro.sonido, "load", self.recordings)

    def test_the_base_and_the_horn_only_change_by_one_common_gain(self):
        import numpy as np
        stems, load = self.layers()
        with stems, load, mock.patch.object(coro, "arrival", return_value=0):      # las voces sintéticas baten entre sí; su ataque se mide aparte
            _, before, _ = cuerno.mix(coro.LINE, "x", "x")
            for name in coro.VERSIONS:
                whole, after, report = coro.mix(name, "x", "x")
                self.assertEqual(list(after), [*before, coro.LABEL])
                gains = []
                for label, x in before.items():
                    loud = np.abs(x) > 1e-3
                    ratio = after[label][loud] / x[loud]
                    self.assertLess(ratio.std(), 1e-9, label)
                    gains.append(ratio.mean())
                self.assertLess(max(gains) - min(gains), 1e-9)
                np.testing.assert_allclose(whole, sum(after.values()), atol=1e-12)
                early = np.abs(after[coro.LABEL][:round((base.second(coro.ENTRY) - 0.6) * coro.RATE)]).max()      # la sala, por FFT, deja un resto
                self.assertLess(early, 1e-9, "el coro suena antes de tiempo")
                facts = report["sonidos"][coro.LABEL]
                self.assertAlmostEqual(facts["respecto_al_cuerno_lu"], coro.CORO_LU, delta=0.15)
                self.assertLessEqual(abs(facts["desafinacion_centesimas"]), coro.DETUNE)

    def test_the_note_is_tuned_by_its_fundamental_even_if_a_harmonic_is_louder(self):
        x = self.note(43.3, 5.0)
        for note in (42, 46):
            y, wrong, slide = coro.tuned(x, (43.3, 1.0, 4.0), note, 0.0)
            self.assertLess(abs(wrong), 2)
            self.assertLess(abs(cuerno.cents(cuerno.pitch(y, note), note)), 2)
            self.assertLess(slide, 10)

    def test_a_take_carried_too_far_is_refused(self):
        with self.assertRaisesRegex(SystemExit, "como mucho 7"):
            coro.tuned(self.note(47.5, 5.0), (47.5, 1.0, 4.0), 39, 0.0)

    def test_takes_are_chained_and_never_repeated(self):
        import numpy as np
        pool = (("a", 0), ("b", 0), ("c", 0))

        def sound(name, i, jump):
            return np.ones(coro.RATE)
        x, used = coro.phrase(sound, pool, 42, 1, 0.0, 2.0)
        self.assertEqual(len(x), 2 * coro.RATE)
        self.assertEqual([u[0] for u in used], ["b", "c", "a"])
        with self.assertRaisesRegex(SystemExit, "sin repetir ninguna"):
            coro.phrase(sound, pool, 42, 0, 0.0, 3.0)

    def test_a_take_shorter_than_the_crossfade_is_refused(self):
        import numpy as np
        with self.assertRaisesRegex(SystemExit, "no llega a los 0.3 s"):
            coro.phrase(lambda name, i, jump: np.ones(coro.RATE // 10), (("a", 0), ("b", 0)), 42, 0, 0.0, 2.0)

    def sung(self, *singers, **limits):
        """`choir` con su `arrival` de verdad."""
        with self.layers()[1], mock.patch.object(coro, "SINGERS", singers), mock.patch.multiple(coro, **{"DROP_DB": coro.DROP_DB, **limits}):
            return coro.choir("1-coro-de-garganta", "x", round(cuerno.SECONDS * coro.RATE))[1]

    def test_the_choir_as_placed_comes_in_on_its_pulses(self):
        facts = self.sung(singer(strikes=True), DROP_DB=100.0)        # uno solo no bate; suelta antes del golpe y el coro queda vacío
        for beat, ms in facts["ataque_ms"].items():
            self.assertLessEqual(abs(ms), coro.LATE_MS, beat)

    def test_a_choir_placed_off_its_pulse_is_refused(self):
        with self.assertRaisesRegex(SystemExit, "no entra en su pulso: 16"):
            self.sung(singer(late=200, strikes=True), DROP_DB=100.0)

    def test_the_final_attack_is_measured_in_those_who_attack_it(self):
        facts = self.sung(singer(46), singer(late=10, breath=20.5, first=1, strikes=True))
        self.assertLessEqual(abs(facts["ataque_ms"][coro.FINAL]), coro.LATE_MS)
        self.assertLessEqual(facts["mayor_bajada_db"], coro.DROP_DB)

    def test_a_choir_that_empties_is_refused(self):
        with self.assertRaisesRegex(SystemExit, "el coro se vacía: cae"):
            self.sung(singer(strikes=True), singer(late=10, breath=20.5, first=1, strikes=True))

    def test_the_drop_is_against_the_second_before(self):
        import numpy as np
        x = np.ones((round(cuerno.SECONDS * coro.RATE), 2))
        x[round(base.second(20) * coro.RATE):round((base.second(20) + 0.2) * coro.RATE)] = 0.25
        db, at = coro.drop(x)
        self.assertAlmostEqual(db, 12.0, delta=0.1)
        self.assertAlmostEqual(at, base.second(20), delta=0.06)

    def test_a_mix_whose_choir_does_not_grow_is_refused(self):
        import numpy as np
        flat = np.random.default_rng(1).standard_normal((round(cuerno.SECONDS * coro.RATE), 2)) * 0.1
        stems, load = self.layers()
        with stems, load, mock.patch.object(coro, "choir", return_value=(flat, {})), self.assertRaisesRegex(SystemExit, "no crece"):
            coro.mix("1-coro-de-garganta", "x", "x")

    def test_both_videos_get_the_same_gain_the_lowest(self):
        import numpy as np
        stems, load = self.layers()
        with stems, load, mock.patch.object(coro, "arrival", return_value=0), mock.patch.object(coro, "DROP_DB", 100.0):
            alone = [coro.mix(name, "x", "x") for name in coro.VERSIONS]
            with mock.patch.object(base, "inside") as render:
                coro.inside("x", "x")
        banks, folder, names, made = render.call_args.args
        one, two = (made(name, folder, banks) for name in names)
        low = min(report["ganancia_db"] for _, _, report in alone)
        self.assertNotAlmostEqual(alone[0][2]["ganancia_db"], alone[1][2]["ganancia_db"], places=3)
        self.assertEqual((one[2]["ganancia_db"], two[2]["ganancia_db"]), (round(low, 2), round(low, 2)))
        for label in ("tambor grande", "maderas", cuerno.LABEL):
            np.testing.assert_allclose(one[1][label], two[1][label], rtol=1e-9)
        for whole, tracks, _ in (one, two):
            np.testing.assert_allclose(whole, sum(tracks.values()), atol=1e-12)

    def test_half_the_strength_of_a_swell_is_where_it_says(self):
        import numpy as np
        x, before = coro.swelled(np.ones(2 * coro.RATE), 0.4, 0.2)
        self.assertAlmostEqual(before, 0.2, delta=0.02)
        self.assertEqual((x[0], x[-1]), (0, 0))

    def test_the_arrival_of_the_choir_is_measured_from_its_pulse(self):
        import numpy as np
        for late in (0, 120):
            x = np.zeros((round(cuerno.SECONDS * coro.RATE), 2))
            x[round((base.second(16) + late / 1000) * coro.RATE):] = 1
            self.assertAlmostEqual(coro.arrival(x, 16), late, delta=15)
        self.assertIsNone(coro.arrival(np.ones((len(x), 2)), 16))

    def test_a_choir_that_comes_in_late_is_refused(self):
        stems, load = self.layers()
        with load, mock.patch.object(coro, "arrival", return_value=coro.LATE_MS + 1), self.assertRaisesRegex(SystemExit, "no entra en su pulso"):
            coro.choir("1-coro-de-garganta", "x", round(cuerno.SECONDS * coro.RATE))

    def test_a_choir_out_of_tune_or_sliding_is_refused(self):
        frames = round(cuerno.SECONDS * coro.RATE)
        for wrong, slide, why in ((coro.CENTS + coro.DETUNE + 1, 0, "desafinado"), (0, coro.SLIDE + 1, "resbala demasiado")):
            with self.layers()[1], mock.patch.object(coro, "tuned", return_value=(self.note(42, 4.0), wrong, slide)), self.assertRaisesRegex(SystemExit, why):
                coro.choir("1-coro-de-garganta", "x", frames)

    def test_two_singers_reading_the_same_take_at_once_are_refused(self):
        twins = (singer(breath=20.0), singer(late=20, breath=20.5))
        with self.layers()[1], mock.patch.object(coro, "SINGERS", twins), self.assertRaisesRegex(SystemExit, "voz doblada"):
            coro.choir("1-coro-de-garganta", "x", round(cuerno.SECONDS * coro.RATE))

    def test_a_choir_that_does_not_grow_is_refused(self):
        import numpy as np
        with self.assertRaisesRegex(SystemExit, "no crece"):
            coro.grows(np.random.default_rng(1).standard_normal((round(cuerno.SECONDS * coro.RATE), 2)) * 0.1)

    def test_the_hiss_goes_and_the_voice_stays(self):
        import numpy as np
        rng, clean = np.random.default_rng(2), self.note(43, 12.0, (10.0, 12.0))
        noisy = clean + rng.standard_normal(len(clean)) * 0.05
        out = coro.denoised(noisy)
        t = np.arange(len(clean)) / coro.RATE
        quiet, sung = (t > 10.2) & (t < 11.8), (t > 2) & (t < 9)
        rms = lambda y: float(np.sqrt(np.mean(y ** 2)))                # noqa: E731
        self.assertLess(rms(out[quiet]), rms(noisy[quiet]) / 3)
        self.assertLess(rms(out[sung] - clean[sung]), rms(noisy[sung] - clean[sung]))


if __name__ == "__main__":
    unittest.main()
