import importlib.util
import math
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))     # para correrlo también desde la raíz
import base_tribu as base  # noqa: E402
import coro_tribu as coro  # noqa: E402
import efectos_tribu as fx  # noqa: E402
import sonidos_tribu as tribe  # noqa: E402

NUMPY = importlib.util.find_spec("numpy") and importlib.util.find_spec("scipy")


class Score(unittest.TestCase):
    def refused(self, why, **changes):
        with mock.patch.multiple(fx, **changes), self.assertRaisesRegex(ValueError, why):
            fx.check_score()

    def test_the_score_is_valid(self):
        fx.check_score()

    def test_the_final_stroke_lands_on_the_knees_and_the_music_comes_in_on_beat_4(self):
        self.assertAlmostEqual(fx.START + fx.SHIFT + base.second(base.end()), 43.18)
        self.assertAlmostEqual(fx.MUSIC_IN, 32.27, delta=0.005)
        self.assertAlmostEqual(fx.MUSIC_IN, fx.START + fx.SHIFT + base.second(4))
        self.assertEqual((fx.SECONDS, fx.FRAMES), (20.3, 974400))

    def test_a_final_stroke_off_the_knees_is_refused(self):
        self.assertAlmostEqual(fx.check_landing(11.0), 43.191)
        for ms in (13.0, -13.0, None):
            with self.assertRaisesRegex(SystemExit, "las rodillas son el 43.18"):
                fx.check_landing(ms)

    def test_only_one_version_goes_on_after_the_final_stroke_and_with_the_normal_phrase(self):
        chosen, far, alone = base.hits_of("1-tambor-y-maderas", 0), fx.hits_of("1-tambor-lejano"), fx.hits_of("2-solo-el-coro")
        self.assertEqual(alone, chosen)
        for label, hits in far.items():
            self.assertEqual(hits[:len(chosen[label])], chosen[label])
            after = [beat for _, beat, *_ in hits[len(chosen[label]):]]
            self.assertTrue(after and min(after) > base.end())
            self.assertGreater(fx.START + fx.SHIFT + base.second(max(after)), 48.5)
            self.assertLess(base.second(max(after)), fx.MUSIC_FRAMES / fx.RATE)
        drum = far["tambor grande"]
        self.assertIn(("maza", 27.0, 0, 0), drum)                      # «X.....X.....X...»: la frase normal, no la que cierra
        self.assertNotIn(("maza", 34.5, 0, 0), drum)                   # la que cierra daría otros golpes en su segundo compás

    def test_the_held_choir_must_breathe_after_the_final_stroke_each_on_its_own_and_never_mostly_silent(self):
        self.refused("ninguna a la vez que otra", HOLD=((26.0,),) * 6)
        self.refused("entre el golpe final y el pulso 36", HOLD=((24.5,), (28.0,), (29.25,), (30.75,), (26.5,), (32.5,)))
        self.refused("no da ni para subir y caer", HOLD=((25.5,), (28.0,), (29.25,), (30.75,), (26.5,), (35.9,)))
        self.refused("se vacía: .* callan a la vez", HOLD=((26.0,), (26.05,), (26.1,), (26.15,), (26.2,), (26.25,)))

    def test_the_held_choir_sings_the_same_as_the_chosen_one_until_the_final_stroke(self):
        for (*_, breath, _, _, strikes), more in zip(coro.SINGERS, fx.HOLD):
            usual, held = coro.spans(breath, strikes), coro.spans(breath, strikes, more, fx.HOLD_LAST)
            self.assertEqual(held[:len(usual) - 1], usual[:-1])
            self.assertEqual(held[len(usual) - 1][:1] + held[len(usual) - 1][2:3], usual[-1][:1] + usual[-1][2:3])
            self.assertEqual((held[-1][1], held[-1][3]), (fx.HOLD_LAST, coro.DYING_S))
            self.assertGreater(base.second(min(more)) - coro.BREAK_S - coro.RELEASE_S, base.second(base.end()))
        self.assertEqual(coro.spans(20.0, True, (), coro.LAST), coro.spans(20.0, True))

    def test_the_music_curve_goes_down_but_never_to_zero(self):
        db = [d for _, d in fx.MUSIC_CURVE]
        self.assertGreater(min(db), -30)
        self.assertEqual([at for at, d in fx.MUSIC_CURVE if d == 0], [35.0, 43.7])
        self.assertEqual(fx.MUSIC_CURVE[-1], (fx.END, fx.DUCK_DB))
        self.assertEqual(dict(fx.MUSIC_CURVE)[44.0], fx.DUCK_DB)

    def test_the_captions_say_what_comes_in_and_when(self):
        for name, last in fx.VERSIONS.items():
            found = [(round(a + fx.START, 2), text) for a, _, text in fx.labels_of(name)]
            self.assertEqual(found, [(29.2, "solo viento"), (32.27, "+ tambor y maderas"), (36.63, "+ cuerno"), (38.82, "+ coro de hombres"),
                                     (41.7, "cae de rodillas (falta el dibujo)"), (44.0, f"grito y eco · {last}")])
        self.assertEqual(sorted(fx.VERSIONS.values()), ["solo el coro", "tambor lejano"])

    def test_the_sample_is_half_of_the_40_6_second_opening_at_most(self):
        fx.check_length()
        with mock.patch.object(fx, "SECONDS", 20.6), self.assertRaisesRegex(SystemExit, "40.6"):
            fx.check_length()
        with self.assertRaisesRegex(SystemExit, "36.6"):                 # sin decir la pieza, la de siempre
            tribe.check_sample(20.3, "x")

    def test_a_peak_over_the_limit_in_the_wav_or_the_mp4_is_refused(self):
        fx.check_peak("x", {"pico": -1.5}, {"pico": -1.6})
        for wav, mp4 in ((-1.4, -2.0), (-2.0, -1.4)):
            with self.assertRaisesRegex(SystemExit, "como mucho -1.5 dBTP"):
                fx.check_peak("x", {"pico": wav}, {"pico": mp4})

    def test_the_folder_only_takes_what_the_module_writes(self):
        with mock.patch.object(tribe, "only_ours") as only:
            fx.check_folder("salida")
        ours = only.call_args.args[2]
        self.assertEqual(len([f for f in ours if f.endswith(".wav")]), 8)
        self.assertIn("pistas/2-solo-el-coro-grito-y-eco.wav", ours)


@unittest.skipUnless(NUMPY, "hacen falta numpy y scipy")
class Measures(unittest.TestCase):
    def noise(self, lufs, a=fx.START, b=fx.END, seed=1):
        """Ruido estéreo a esa sonoridad entre dos segundos del vídeo, y cero fuera."""
        import numpy as np
        x = np.zeros((fx.FRAMES, 2))
        part = fx.span_of(a, b)
        x[part] = np.random.default_rng(seed).standard_normal(x[part].shape)
        return x * 10 ** ((lufs - fx.lufs(x, a, b)) / 20)

    def parts(self, music=-18.0, wind=-36.0, scream=-10.0, echo=-22.0, calm=-28.0):
        w = self.noise(wind, 32.2, fx.END) + self.noise(calm, fx.START, 32.2, 2)
        m = self.noise(music, 32.3, 43.9, 3) + self.noise(music - 15, 43.9, fx.END, 4)
        return m, w, self.noise(scream, 44.0, 45.45, 5), self.noise(echo, 45.5, 49.0, 6)

    def refused(self, why, parts):
        with self.assertRaisesRegex(SystemExit, why):
            fx.measure("x", *parts)

    def test_a_mix_that_follows_the_table_is_measured(self):
        report = fx.measure("x", *self.parts())
        self.assertAlmostEqual(report["calma_lufs"], -28.0, delta=0.2)
        self.assertGreater(report["viento_bajo_la_musica_lu"], 12)
        self.assertGreater(report["grito_sobre_la_musica_lu"], 10)

    def test_something_else_than_wind_in_the_calm_is_refused(self):
        music, wind, dry, echo = self.parts()
        self.refused("solo suena el viento", (music + self.noise(-50, 30.0, 31.0), wind, dry, echo))

    def test_a_calm_too_quiet_or_too_loud_is_refused(self):
        self.refused("el viento de la calma queda a -40", self.parts(calm=-40.0))
        self.refused("el viento de la calma queda a -20", self.parts(calm=-20.0))

    def test_a_wind_too_near_the_music_is_refused(self):
        self.refused("el viento queda a 6.0 LU de la música", self.parts(wind=-24.0))

    def test_a_scream_without_room_is_refused(self):
        self.refused("el grito queda .* y hacen falta 10", self.parts(scream=-26.0, echo=-32.0))

    def test_music_that_cuts_is_refused(self):
        music, wind, dry, echo = self.parts()
        music[fx.span_of(47.0, 47.4)] = 0
        self.refused("la música se corta en el 47", (music, wind, dry, echo))

    def test_an_echo_under_the_music_is_refused(self):
        self.refused("la música tapa el eco", self.parts(echo=-40.0))

    def test_a_whistling_wind_is_refused(self):
        import numpy as np
        music, wind, dry, echo = self.parts()
        t = np.arange(fx.FRAMES) / fx.RATE
        part = fx.span_of(47.0, 48.0)
        wind[part] += 0.05 * np.sin(2 * np.pi * (1200 * t[part] + 300 * (t[part] - t[part][0]) ** 2))[:, None]
        self.refused("el viento silba", (music, wind, dry, echo))

    def test_the_scream_and_echo_keep_their_balance_at_any_level(self):
        import numpy as np
        mono = np.random.default_rng(7).standard_normal(fx.RATE) * np.hanning(fx.RATE)

        def render(x, name):
            self.assertEqual(name, "2-lejania")
            dry = np.zeros((round(5 * fx.RATE), 2))
            dry[:len(x)] = x[:, None]
            return dry, [dry * 0.2], dry * 0.1
        with mock.patch.object(fx.eco_grito, "render", render):
            dry, echo = fx.scream_of(mono, self.noise(-18.0))
        np.testing.assert_allclose(echo, dry * 0.3)
        self.assertAlmostEqual(fx.loudest(dry, 44.0, 45.45)[0], -18.0 + fx.SCREAM_OVER, delta=0.1)
        self.assertEqual(np.abs(dry[:round(14.8 * fx.RATE)]).max(), 0)

    def test_everything_but_the_music_after_the_final_stroke_is_the_same_in_both(self):
        import numpy as np
        music, wind, dry, echo = self.parts()
        other = music + self.noise(-40.0, 44.0, fx.END, 8)
        with mock.patch.object(fx, "scream_of", return_value=(dry, echo)):
            made = fx.mixes({"1-tambor-lejano": music, "2-solo-el-coro": other}, None, wind)
        (one, a, first), (two, b, second) = made.values()
        self.assertEqual(first["ganancia_db"], second["ganancia_db"])
        for kind in ("viento", "grito-y-eco"):
            np.testing.assert_allclose(a[kind], b[kind])
        np.testing.assert_allclose(one[:fx.span_of(29.2, 44.0).stop], two[:fx.span_of(29.2, 44.0).stop])
        np.testing.assert_allclose(one, sum(a.values()), atol=1e-12)
        self.assertEqual(np.abs(one[-1]).max() < 1e-9, True)
        self.assertLessEqual(fx.apertura.true_peak(one), tribe.PEAK + 0.05)

    def test_the_first_bar_is_taken_out_and_the_takes_of_the_rest_are_the_chosen_ones(self):
        import numpy as np
        rng = np.random.default_rng(9)

        def stem(folder, banks, shouts, hits, hall, used):
            out = np.zeros((fx.MUSIC_FRAMES, 2))
            for i, (_, beat, *_rest) in enumerate(hits):                # cada golpe, según su turno: como las tomas y su azar
                at = round(base.second(beat) * fx.RATE)
                out[at:at + 2400] += 0.01 * (1 + i % 7)
            return out
        with mock.patch.object(tribe, "stem", stem), mock.patch.object(fx.orquesta, "rooms", return_value={"grande": None}):
            x, late = fx.woods("2-solo-el-coro", "tambor grande", "f", "b", 2.0, set())
        full = stem(None, None, None, fx.hits_of("2-solo-el-coro")["tambor grande"], None, None)
        start = round(base.second(4) * fx.RATE)
        self.assertEqual(np.abs(x[:start - 480]).max(), 0)
        np.testing.assert_allclose(x[start:], 2 * full[start:])
        self.assertEqual(late[0][0], 4)


if __name__ == "__main__":
    unittest.main()
