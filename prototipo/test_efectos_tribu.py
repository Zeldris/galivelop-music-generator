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
        self.refused("entre el golpe final y el pulso 38.5", HOLD=((24.5,), (28.0,), (29.25,), (30.75,), (26.5,), (32.5,)))
        self.refused("no da ni para subir y caer", HOLD=((25.5,), (28.0,), (29.25,), (30.75,), (26.5,), (38.4,)))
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

    def test_a_held_choir_that_starts_dying_inside_the_sample_is_refused(self):
        self.assertGreaterEqual(fx.START + fx.SHIFT + base.second(fx.HOLD_LAST) - coro.DYING_S, fx.END)
        self.refused("empieza a caer en el 48.33 s, dentro de la muestra", HOLD_LAST=36.0, HOLD=((25.5,), (28.0,), (29.25,), (30.75,), (26.5,), (32.5,)))

    def test_music_that_jumps_falls_back_or_is_not_full_at_35_is_refused(self):
        head, tail = fx.MUSIC_CURVE[:2], ((43.7, 0.0), (44.0, fx.DUCK_DB), (fx.END, fx.DUCK_DB))
        self.refused("sin salto", MUSIC_CURVE=(*head, (34.9, -17.0), (35.0, 0.0), *tail))
        self.refused("sube seguida", MUSIC_CURVE=(*head, (33.0, -20.0), (35.0, 0.0), *tail))
        self.refused("a su nivel en el 35", MUSIC_CURVE=(*head, (36.0, 0.0), *tail))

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

    def parts(self, rising=-22.0, music_in=-30.0, music=-18.0, wind=-36.0, gust=-29.0, thread=-38.0, scream=-10.0, echo=-22.0, calm=-28.0):
        w = (self.noise(calm, fx.START, 32.2, 2) + self.noise(rising, 32.2, 35.0) + self.noise(wind, 35.0, 41.7, 12) + self.noise(gust, 41.7, 44.0, 13)
             + self.noise(thread, 44.0, fx.END, 14))
        m = self.noise(music_in, 32.3, 35.0, 15) + self.noise(music, 35.0, 43.9, 3) + self.noise(music - 15, 43.9, fx.END, 4)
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

    def test_a_wind_that_does_not_lead_as_the_sand_comes_back_is_refused(self):
        self.refused("manda el viento: queda 0.* LU", self.parts(music_in=-22.0))

    def test_a_wind_that_does_not_grow_is_refused(self):
        self.refused("el viento no crece", self.parts(rising=-26.0, music_in=-34.0))

    def test_a_gust_too_far_from_the_music_or_too_near_is_refused(self):
        self.refused("la racha de la caída queda a 1[789].* LU", self.parts(gust=-36.0))
        self.refused("la racha de la caída queda a [345].* LU", self.parts(gust=-22.0))

    def test_no_thread_of_wind_after_the_scream_is_refused(self):
        self.refused("ni un hilo de viento", self.parts(thread=-60.0))

    def test_a_held_choir_that_fades_away_is_refused_only_in_its_version(self):
        music, wind, dry, echo = self.parts()
        music[fx.span_of(48.2, fx.END)] *= 0.5
        with self.assertRaisesRegex(SystemExit, "el coro tenido se va"):
            fx.measure("2-solo-el-coro", music, wind, dry, echo)
        self.assertNotIn("coro_tenido_baja_lu", fx.measure("1-tambor-lejano", music, wind, dry, echo))

    def test_the_stroke_is_measured_on_the_sample_counting_from_the_knees(self):
        import numpy as np
        def drum(at):
            x = np.zeros((fx.FRAMES, 2))
            x[round(at * fx.RATE):round((at + 0.2) * fx.RATE)] = 0.5
            return x
        self.assertAlmostEqual(fx.landing(drum(43.18 - 29.2)), 43.18, delta=0.005)
        for off in (-1.0, 1.0, 0.05):
            with self.assertRaisesRegex(SystemExit, "las rodillas son el 43.18"):
                fx.landing(drum(43.18 - 29.2 + off))

    def musics(self):
        """`musics` con cada capa reducida a un toque en su segundo de la base, sobre las ganancias que da la mezcla elegida."""
        import numpy as np
        held = []

        def tap(second, level):
            x = np.zeros((fx.MUSIC_FRAMES, 2))
            x[round(second * fx.RATE):round((second + 0.1) * fx.RATE)] = level
            return x
        drum, woods = (label for label, *_ in base.BASES[fx.horn.BASE])

        def mix(name, folder, banks, gains=None):
            gains.update({drum: 2.0, woods: 3.0, fx.horn.LABEL: 5.0, coro.LABEL: 7.0})
            return None, None, {"sonidos": {}}

        def one(name, label, folder, banks, gain, used):
            return tap(base.second(base.end()) if label == drum else 4.0, 0.01 * gain), [(base.end(), 0.0)]

        def choir(name, folder, frames, hold=None):
            held.append(hold)
            return tap(16.0 if hold else 17.0, 0.01), {}
        with mock.patch.object(fx.coro, "mix", mix), mock.patch.object(fx.coro, "choir", choir), mock.patch.object(fx, "woods", one), \
                mock.patch.object(fx.horn, "horn", return_value=(tap(8.0, 0.01),)), mock.patch.object(fx.sonido, "load", return_value=(fx.RATE, np.zeros((10, 2)))):
            return (*fx.musics("f", "b"), held)

    def test_each_layer_keeps_its_chosen_gain_in_its_place_under_the_music_curve(self):
        out, reports, held = self.musics()
        self.assertEqual(held, [None, (fx.HOLD, fx.HOLD_LAST)])                  # la que sigue con tambor es la primera y no tiene el coro tenido
        self.assertEqual(list(out), ["1-tambor-lejano", "2-solo-el-coro"])

        def at(name, second):
            return out[name][round((fx.SHIFT + second + 0.05) * fx.RATE), 0]
        gain = fx.music_gain()
        curve = lambda second: gain[round((fx.SHIFT + second + 0.05) * fx.RATE), 0]      # noqa: E731
        for second, level in ((4.0, 0.03), (8.0, 0.05), (13.340909, 0.02), (17.0, 0.07)):
            self.assertAlmostEqual(at("1-tambor-lejano", second), level * curve(second), delta=1e-6)
        self.assertAlmostEqual(at("2-solo-el-coro", 16.0), 0.07 * curve(16.0), delta=1e-6)
        self.assertAlmostEqual(reports["1-tambor-lejano"]["golpe_final_en_s"], 43.18, delta=0.012)

    def test_music_moved_a_second_in_the_sample_misses_the_knees(self):
        with mock.patch.object(fx, "SHIFT", fx.SHIFT + 1), self.assertRaisesRegex(SystemExit, "las rodillas son el 43.18"):
            self.musics()

    def test_the_music_curve_is_applied_at_its_video_seconds(self):
        gain = fx.music_gain()
        for second, db in ((30.0, -17.0), (33.8, -13.0), (38.0, 0.0), (46.0, -15.0)):
            self.assertAlmostEqual(20 * math.log10(gain[round((second - 29.2) * fx.RATE), 0]), db, delta=0.01)

    def test_the_wind_follows_its_curve_at_video_seconds_with_the_high_bands_under(self):
        import numpy as np
        flat = {part: np.ones((fx.FRAMES, 2)) for part in fx.tormenta.PARTS}
        with mock.patch.object(fx.tormenta, "bed", return_value=flat), mock.patch.object(fx.tormenta, "flatness", return_value=0.0):
            x = fx.wind_of(lambda name: None)
        whole = 3 * (1 + 10 ** -0.3 + 10 ** -0.6)                                 # tres capas; grave 0, cuerpo -6 y alta -12 dB
        for second, db in ((31.0, 0.0), (34.6, 8.0), (38.0, -9.0), (43.0, 4.0), (46.0, -11.0)):
            self.assertAlmostEqual(x[round((second - 29.2) * fx.RATE), 0], whole * 10 ** (db / 20), delta=0.01)

    def test_a_bed_of_ones_own_is_read_by_its_own_card(self):
        import numpy as np
        raw = np.random.default_rng(3).standard_normal((round((2 + fx.gorhorn.PRE_S) * fx.RATE), 2))
        found = fx.tormenta.bed("lejos-1", raw, {"desde": 0.0, "entra": 0.0, "acaba": 2.0, "db": {"cuerpo": 0}})
        self.assertEqual({part: len(x) for part, x in found.items()}, {"cuerpo": 2 * fx.RATE})

    def test_the_clip_starts_where_the_sample_falls_in_it(self):
        with mock.patch.object(fx.arreglos, "ffmpeg") as run, mock.patch.object(Path, "write_text"):
            fx.video("1-tambor-lejano", "w.wav", "f", "out.mp4", "clip.mp4")
        args = run.call_args.args
        self.assertEqual(args[:2], ("-ss", 5.7))                                  # su 0,5 es el 24,0
        self.assertEqual(args[args.index("clip.mp4") - 1], "-i")

    def test_the_real_echo_takes_the_scream_and_lands_from_44(self):
        import numpy as np
        mono = np.random.default_rng(11).standard_normal(round(1.2 * fx.RATE)) * np.hanning(round(1.2 * fx.RATE))
        dry, echo = fx.scream_of(mono, self.noise(-18.0))
        start = round((44.0 - 29.2) * fx.RATE)
        self.assertEqual(np.abs(dry[:start]).max(), 0)
        self.assertEqual(np.abs(echo[:start]).max(), 0)
        self.assertAlmostEqual(fx.loudest(dry, 44.0, 45.45)[0], -18.0 + fx.SCREAM_OVER, delta=0.1)
        self.assertGreater(np.abs(echo[round((46.0 - 29.2) * fx.RATE):]).max(), 0)

    def test_the_held_choir_is_sample_for_sample_the_chosen_one_up_to_the_final_stroke(self):
        import numpy as np
        rng = np.random.default_rng(21)
        takes = {}

        def tuned(x, take, note, skip, top=5000):
            if (take, note, skip) not in takes:
                takes[take, note, skip] = rng.standard_normal(12 * fx.RATE) * np.linspace(0.6, 1.0, 12 * fx.RATE)      # cada vez más fuerte: su `before` depende de lo que dura
            return takes[take, note, skip], 0.0, 0.0
        frames = fx.MUSIC_FRAMES
        with mock.patch.multiple(coro, tuned=tuned, recording=lambda folder, name: None, SAME_S=0.0, arrival=lambda x, beat: 0, drop=lambda x: (0.0, 0.0)), \
                mock.patch.object(coro.eco, "wet", lambda x, room: 0 * x), mock.patch.object(coro.orquesta, "rooms", return_value={"corta": None}):
            usual = coro.choir(fx.CHOIR, "f", frames)[0]
            held = coro.choir(fx.CHOIR, "f", frames, (fx.HOLD, fx.HOLD_LAST))[0]
        until = round((base.second(base.end()) + 0.4) * fx.RATE)
        np.testing.assert_array_equal(held[:until], usual[:until])
        self.assertGreater(np.abs(held[until:] - usual[until:]).max(), 0.1)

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

    def test_a_tone_that_holds_still_in_the_wind_is_refused_too(self):
        import numpy as np
        music, wind, dry, echo = self.parts()
        part = fx.span_of(47.0, 48.0)
        wind[part] += 0.05 * np.sin(2 * np.pi * 1200 * np.arange(part.stop - part.start) / fx.RATE)[:, None]
        self.refused("el viento silba, 1 tonos", (music, wind, dry, echo))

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
            made = fx.mixes({"1-tambor-lejano": music, "2-solo-el-coro": other}, None, 0.1 * wind)      # el viento, sin nivelar
        (one, a, first), (two, b, second) = made.values()
        self.assertEqual(first["ganancia_db"], second["ganancia_db"])
        self.assertAlmostEqual(first["calma_lufs"], fx.WIND_LUFS, delta=1.0)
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
