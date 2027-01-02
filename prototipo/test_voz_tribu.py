import hashlib
import importlib.util
import json
import math
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))     # para correrlo también desde la raíz
import efectos_tribu as fx  # noqa: E402
import voz_tribu as v  # noqa: E402

NUMPY = importlib.util.find_spec("numpy") and importlib.util.find_spec("scipy")
REAL = v.procedencia.BASE / "escuchas/tarkor-efectos/pistas"


def write24(path, samples, rate=48000, channels=2):
    """Un WAV de 24 bits con esos enteros, el mismo en los dos canales."""
    with wave.open(str(path), "wb") as out:
        out.setnchannels(channels)
        out.setsampwidth(3)
        out.setframerate(rate)
        out.writeframes(b"".join(int(s).to_bytes(3, "little", signed=True) * channels for s in samples))


class Score(unittest.TestCase):
    def points(self, name, gains=(-13.0, -13.5, -14.5)):
        return v.curves(name, list(gains))

    def test_the_music_only_goes_up_to_the_level_under_the_voice_and_is_back_at_42_2(self):
        middle, sides = self.points("1-contesta")
        self.assertEqual((dict(middle)[35.0], dict(sides)[35.0]), (-13.0, -8.0))       # 5 dB menos de recorte en los extremos, y no llega a su 0
        self.assertEqual((dict(middle)[42.2], dict(sides)[42.2]), (0.0, 0.0))
        for points in (middle, sides):
            self.assertEqual([p for p in points if p[0] < v.APPROACH or p[0] > v.BACK_AT], [p for p in fx.MUSIC_CURVE if p[0] < v.APPROACH or p[0] > v.BACK_AT])

    def test_only_the_one_that_answers_goes_up_in_the_pauses_as_far_as_it_fits(self):
        answers, still = dict(self.points("1-contesta")[0]), dict(self.points("2-sigue-debajo")[0])
        self.assertEqual(answers[37.83 + v.PAUSE_RAMP_S], 0.0)                          # en la primera cabe subir del todo
        short = (40.58 - 40.01) / 2
        self.assertAlmostEqual(answers[40.01 + short], -14.5 + v.STEEPEST * short * 2 / math.pi, delta=1e-3)
        self.assertEqual([at for at in still if 37.83 < at < 38.62 or 40.01 < at < 40.58], [])

    def test_both_curves_are_valid_and_a_jump_or_a_disorder_is_refused(self):
        for name in v.VERSIONS:
            middle, sides = self.points(name)
            v.check_curves(middle, sides)
            self.assertLessEqual(v.steepest(middle)[0], v.STEEPEST)
        with self.assertRaisesRegex(SystemExit, "la música salta: .* dB/s en el 41.54 s y como mucho 60"):
            with mock.patch.object(v, "BACK_AT", 41.7):
                v.check_curves(*self.points("2-sigue-debajo"))
        with self.assertRaisesRegex(SystemExit, "no va en orden"):
            v.check_curves([(35.0, 0.0), (34.0, 0.0)], [])

    def test_the_fixed_one_takes_one_gain_and_only_goes_down_where_it_has_to(self):
        self.assertEqual(len(set(v.fixed_gains([-11.0, -10.8, -10.6], [-12.0] * 3, 10.5))), 1)
        gains = v.fixed_gains([-9.87, -9.39, -8.34], [-11.0] * 3, 10.5)                 # a 1,53 LU unas de otras: ninguna vale para las tres
        self.assertEqual(gains[0], gains[1])
        self.assertLess(gains[2], gains[1])
        for lu, db in zip((-9.87, -9.39, -8.34), gains):
            found = lu + db + 11.0
            self.assertTrue(-11.5 - 1e-9 <= found <= -10.0 - v.FIXED_SPARE_LU + 1e-9, found)
        with self.assertRaisesRegex(SystemExit, "no hay sitio"), mock.patch.object(v, "FIXED_SPARE_LU", 2.0):
            v.fixed_gains([-10.0, -10.0, -10.0], [-11.0] * 3, 10.5)

    def test_the_captions_say_what_the_music_does_and_carry_no_script(self):
        for name, said in v.VERSIONS.items():
            found = [(round(a + fx.START, 2), text) for a, _, text in v.labels_of(name)]
            self.assertEqual(found, [(29.2, "solo viento"), (32.27, "+ música"), (35.0, f"voz · la música {said}"), (41.7, "cae de rodillas (falta el dibujo)"),
                                     (44.0, "grito y eco")])

    def test_the_video_takes_the_captions_of_this_layer(self):
        with mock.patch.object(fx.arreglos, "ffmpeg"), mock.patch.object(Path, "write_text") as text:
            fx.video("1-contesta", "w.wav", "f", "out.mp4", "clip.mp4", v.labels_of("1-contesta"))
        self.assertIn(mock.call("voz · la música contesta", encoding="utf-8"), text.call_args_list)

    def test_the_folder_takes_the_ten_tracks_and_nothing_of_the_effects_layer(self):
        with mock.patch.object(fx.tribe, "only_ours") as only:
            fx.check_folder("salida", False, v.VERSIONS, v.KINDS, "voz_tribu.py")
        ours, what = only.call_args.args[2], only.call_args.args[3]
        self.assertEqual((len([f for f in ours if f.endswith(".wav")]), what), (10, "voz_tribu.py"))
        self.assertIn("pistas/2-sigue-debajo-voz.wav", ours)

    def test_two_versions_not_equally_loud_are_refused(self):
        v.check_loudness([-17.3, -17.6], "mp4")
        with self.assertRaisesRegex(SystemExit, "no suenan igual de fuertes en mp4"):
            v.check_loudness([-17.3, -17.7], "mp4")


class Borrowed(unittest.TestCase):
    def test_the_values_of_other_modules_come_from_them_even_if_they_move(self):
        curve = tuple((33.5 if at == v.APPROACH else at, db) for at, db in fx.MUSIC_CURVE)
        spec = importlib.util.spec_from_file_location("voz_tribu_otra", v.__file__)
        other = importlib.util.module_from_spec(spec)
        with mock.patch.multiple(fx, MUSIC_CURVE=curve, FULL_AT=34.9, FALLING=(41.6, 44.0)), \
                mock.patch.object(v.eco_grito, "VOICE", Path("otra.wav")), mock.patch.object(v.apertura, "EXTREMES_DB", 4.0):
            spec.loader.exec_module(other)
            middle = other.curves("1-contesta", [-13.0] * 3)[0]
            caption = [round(a + fx.START, 2) for a, _, text in other.labels_of("1-contesta") if text.startswith("cae")]
        self.assertEqual((other.VOICE, other.EQ_DB, other.FULL_AT, other.APPROACH, caption), (Path("otra.wav"), 4.0, 34.9, 33.5, [41.6]))
        self.assertIn((33.5, -13.0), middle)


@unittest.skipUnless(NUMPY, "hacen falta numpy y scipy")
class Inside(unittest.TestCase):
    def test_each_track_of_each_version_goes_to_its_file(self):
        import numpy as np
        from scipy.io import wavfile
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            for number, stem in enumerate((*(f"elegida-{kind}" for kind in v.PARTS), "voz"), 1):
                wavfile.write(work / f"{stem}.wav", fx.RATE, np.full((48, 2), number / 10))
            made = {name: (np.full((48, 2), base), {kind: np.full((48, 2), base + i / 100) for i, kind in enumerate(v.KINDS[1:], 1)}, {"n": base})
                    for name, base in zip(v.VERSIONS, (0.2, 0.5))}
            with mock.patch.object(v, "mixes", return_value=made) as mixes:
                v.inside(work)
            chosen, said = mixes.call_args.args
            self.assertEqual([float(chosen[kind][0, 0]) for kind in v.PARTS] + [float(said[0, 0])], [0.1, 0.2, 0.3, 0.4])
            for name, base in zip(v.VERSIONS, (0.2, 0.5)):
                for i, kind in enumerate(v.KINDS):
                    self.assertAlmostEqual(float(wavfile.read(work / f"{fx.track_of(name, kind)}.f64.wav")[1][0, 0]), base + i / 100)
            self.assertEqual(json.loads((work / "medidas.json").read_text()), {name: {"n": base} for name, base in zip(v.VERSIONS, (0.2, 0.5))})


class Make(unittest.TestCase):
    """`make` con podman, ffmpeg, las entradas y el catálogo sustituidos."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.out, there = self.folder / "salida", self.folder / "hay"
        there.write_text("x")
        (self.folder / "bancos/trabajo").mkdir(parents=True)
        paths = {}
        for kind in fx.KINDS:
            paths[kind] = self.folder / f"{kind}.wav"
            paths[kind].write_text(kind)
        self.peak = -2.0

        run = v.subprocess.run

        def podman(command, **how):
            if command[0] != "podman":                       # el git de `check_folder`
                return run(command, **how)
            work = Path(command[-1])
            self.assertEqual([(work / f"elegida-{kind}.wav").read_text() for kind in v.PARTS], list(v.PARTS))
            for name in v.VERSIONS:
                for kind in v.KINDS:
                    (work / f"{fx.track_of(name, kind)}.f64.wav").write_text(f"{name}/{kind}")
            (work / "medidas.json").write_text(json.dumps({name: {} for name in v.VERSIONS}))

        def ffmpeg(*args):
            args[-1].write_bytes(args[1].read_bytes())

        source = {"nombre": "n", "autor": "a", "licencia": "l", "url": "u"}
        for patch in (mock.patch.object(v.subprocess, "run", podman), mock.patch.object(v.arreglos, "ffmpeg", ffmpeg),
                      mock.patch.object(v, "check_voice", lambda path, out: out.write_text("voz")),
                      mock.patch.object(v, "check_chosen", lambda _: (paths, {kind: [f"de-{kind}"] for kind in fx.KINDS})),
                      mock.patch.object(fx, "CLIP", there), mock.patch.object(v.eco_grito, "PICTURE", there),
                      mock.patch.object(fx, "video", lambda name, wav, work, mp4, clip, marks: mp4.write_text("mp4")),
                      mock.patch.object(v.eco, "read_pcm", return_value=b""), mock.patch.object(v.defectos, "defect_problems", return_value=([], None)),
                      mock.patch.object(v.sonido, "loudness", lambda path: {"lufs": -17.0, "pico": self.peak}),
                      mock.patch.object(v.procedencia, "load", return_value={"fuentes": {f"de-{kind}": source for kind in fx.KINDS}}),
                      mock.patch.object(v.procedencia, "credits", return_value=[]), mock.patch.object(v.procedencia, "delivery_problems", return_value=([], []))):
            patch.start()
            self.addCleanup(patch.stop)

    def test_each_track_goes_to_its_file_and_the_voice_apart_in_the_card(self):
        v.make(self.out, self.folder / "bancos")
        tracks = self.out / "pistas"
        for name in v.VERSIONS:
            self.assertTrue((self.out / f"{name}.mp4").is_file())
            for kind in v.KINDS:
                self.assertEqual((tracks / f"{fx.track_of(name, kind)}.wav").read_text(), f"{name}/{kind}")
        card = json.loads((tracks / "fuentes.json").read_text())
        self.assertEqual({stem: piece["fuentes"] for stem, piece in card["piezas"].items()},
                         {fx.track_of(name, kind): [f"de-{kind}"] for name in v.VERSIONS for kind in fx.KINDS})
        self.assertEqual(sorted(card["voz"]["pistas"]), sorted(f"{name}-voz" for name in v.VERSIONS))
        self.assertEqual(card["voz"]["sha256_de_las_muestras_de_la_ventana"], v.VOICE_SHA)

    def test_a_peak_over_the_limit_leaves_nothing(self):
        self.peak = -1.0
        with self.assertRaisesRegex(SystemExit, "el pico, como mucho"):
            v.make(self.out, self.folder / "bancos")
        self.assertFalse(self.out.exists())


class Inputs(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        patch = mock.patch.multiple(fx, START=0.001, END=0.002, FRAMES=48)
        patch.start()
        self.addCleanup(patch.stop)

    def voice(self, **how):
        path = self.folder / "voz.wav"
        write24(path, range(0, 96 * 100, 100), **how)
        with wave.open(str(path)) as f:
            f.setpos(48)
            return path, hashlib.sha256(f.readframes(48)).hexdigest()

    def test_only_the_window_of_the_voice_has_to_be_the_measured_one(self):
        path, stamp = self.voice()
        with mock.patch.object(v, "VOICE_SHA", stamp):
            v.check_voice(path, self.folder / "ventana.wav")
            with wave.open(str(self.folder / "ventana.wav")) as f:
                self.assertEqual(hashlib.sha256(f.readframes(100)).hexdigest(), stamp)
        with self.assertRaisesRegex(SystemExit, "ya no es la que se midió"):
            v.check_voice(path, self.folder / "otra.wav")

    def test_a_voice_missing_short_or_of_another_format_is_refused(self):
        with self.assertRaisesRegex(SystemExit, "falta la voz"):
            v.check_voice(self.folder / "no.wav", self.folder / "v.wav")
        with self.assertRaisesRegex(SystemExit, "no es un WAV estéreo"):
            v.check_voice(self.voice(channels=1)[0], self.folder / "v.wav")
        path = self.voice()[0]
        with mock.patch.object(fx, "END", 1.0), self.assertRaisesRegex(SystemExit, "acaba antes"):
            v.check_voice(path, self.folder / "v.wav")

    def test_the_real_test_is_skipped_with_the_reason_when_the_voice_is_another(self):
        path = self.voice()[0]
        with self.assertRaisesRegex(unittest.SkipTest, "ya no es la que se midió"):
            measured_window(self, path, self.folder / "v.wav")
        with self.assertRaisesRegex(SystemExit, "falta la voz"):
            measured_window(self, self.folder / "no.wav", self.folder / "v.wav")

    def chosen(self, off=0, frames=48):
        stems = {"musica": [1000] * frames, "viento": [200] * frames, "grito-y-eco": [30] * frames, "mezcla": [1230 + off] * frames}
        pieces = {}
        for kind, samples in stems.items():
            path = self.folder / f"{fx.track_of(v.CHOSEN, kind)}.wav"
            write24(path, samples)
            pieces[path.stem] = {"sha256": v.procedencia.file_hash(path), "fuentes": [kind]}
        (self.folder / "fuentes.json").write_text(json.dumps({"piezas": pieces}))

    def test_the_chosen_tracks_are_checked_before_using_them(self):
        self.chosen(off=3)
        paths, sources = v.check_chosen(self.folder)
        self.assertEqual((sorted(paths), sources["musica"]), (sorted(fx.KINDS), ["musica"]))
        self.chosen(off=4)
        with self.assertRaisesRegex(SystemExit, "no suman la mezcla"):
            v.check_chosen(self.folder)
        self.chosen(frames=47)
        with self.assertRaisesRegex(SystemExit, "tiene 47 muestras y tienen que ser 48"):
            v.check_chosen(self.folder)
        self.chosen()
        write24(self.folder / f"{v.CHOSEN}-viento.wav", [201] * 48)
        with self.assertRaisesRegex(SystemExit, "no es el de fuentes.json"):
            v.check_chosen(self.folder)
        (self.folder / f"{v.CHOSEN}-viento.wav").unlink()
        with self.assertRaisesRegex(SystemExit, "falta .*viento.wav"):
            v.check_chosen(self.folder)
        (self.folder / "fuentes.json").unlink()
        with self.assertRaisesRegex(SystemExit, "falta .*fuentes.json"):
            v.check_chosen(self.folder)


@unittest.skipUnless(NUMPY, "hacen falta numpy y scipy")
class Measures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        music = cls.noise(-17.0, fx.MUSIC_IN, fx.END, 1) * fx.music_gain()
        wind = cls.noise(-26.0, fx.START, 34.6, 2) + cls.noise(-38.0, 34.6, fx.END, 3) + cls.noise(-29.0, *fx.FALLING, 40)       # la racha de la caída
        cls.chosen = {"musica": music, "viento": wind, "grito-y-eco": cls.noise(-18.0, 44.0, 45.45, 4)}
        cls.said = sum(cls.noise(-20.0, a, b, 5 + i) for i, (a, b) in enumerate(v.PHRASES))
        cls.made = v.mixes(cls.chosen, cls.said)

    @staticmethod
    def noise(lufs, a, b, seed):
        """Ruido estéreo a esa sonoridad entre dos segundos del vídeo, y cero fuera."""
        import numpy as np
        x = np.zeros((fx.FRAMES, 2))
        part = fx.span_of(a, b)
        x[part] = np.random.default_rng(seed).standard_normal(x[part].shape)
        return x * 10 ** ((lufs - fx.lufs(x, a, b)) / 20)

    def parts(self, name="1-contesta"):
        return ({kind: x.copy() for kind, x in self.made[name][1].items()}, {kind: x.copy() for kind, x in self.chosen.items()})

    def refused(self, why, tracks, chosen, name="1-contesta"):
        with self.assertRaisesRegex(SystemExit, why):
            v.measure(name, tracks, chosen, self.said)

    def louder(self, x, db, a, b):
        x[fx.span_of(a, b)] *= 10 ** (db / 20)

    def added(self, tracks, chosen, kind, sound):
        tracks[kind] = tracks[kind] + sound
        chosen[kind] = chosen[kind] + sound

    def test_both_versions_keep_every_rule(self):
        one, two = (report for _, _, report in self.made.values())
        for report, below in ((one, 12.0), (two, 10.5)):
            self.assertEqual(report["ganancia_comun_db"], 0.0)
            self.assertAlmostEqual(report["voz_lufs"], -16.0, delta=0.1)
            for row in report["frases"]:
                self.assertAlmostEqual(-row["musica_respecto_a_la_voz_lu"], below, delta=1.0)
                self.assertAlmostEqual(row["recorte_de_mas_en_el_medio_db"], 5.0, delta=0.2)
        self.assertTrue(all(row["sube_db"] >= v.RISE_LU for row in one["pausas"]))
        self.assertTrue(all(max(row["sube_db"], row["sube_extremos_db"]) <= v.FLAT_LU for row in two["pausas"]))
        self.assertNotIn("nivel_fijo_se_mueve_db", one)

    def test_from_42_2_the_tracks_are_the_chosen_ones_and_the_voice_only_takes_a_gain(self):
        import numpy as np
        whole, tracks, _ = self.made["1-contesta"]
        tail = slice(fx.span_of(42.2, fx.END).start, None)
        np.testing.assert_array_equal(tracks["musica"][tail], self.chosen["musica"][tail])
        for kind in ("viento", "grito-y-eco"):
            np.testing.assert_array_equal(tracks[kind], self.chosen[kind])
        gain = np.abs(tracks["voz"]).max() / np.abs(self.said).max()
        np.testing.assert_allclose(tracks["voz"], gain * self.said)
        np.testing.assert_allclose(whole, sum(tracks.values()))

    def test_a_track_that_is_not_the_chosen_one_is_refused(self):
        for kind, at in (("musica", 43.0), ("viento", 31.0), ("grito-y-eco", 44.5)):
            tracks, chosen = self.parts()
            self.louder(tracks[kind], 0.1, at, at + 0.2)
            self.refused(f"la pista {kind} no es la de la elegida", tracks, chosen)

    def test_music_changed_before_33_8_is_refused(self):
        tracks, chosen = self.parts()
        self.louder(tracks["musica"], 0.1, 32.8, 33.0)
        self.refused("la pista musica no es la de la elegida", tracks, chosen)

    def test_a_voice_that_is_not_the_original_by_one_gain_is_refused(self):
        tracks, chosen = self.parts()
        self.louder(tracks["voz"], 0.2, 38.62, 40.01)
        self.refused("la pista voz no es la original por una sola ganancia", tracks, chosen)

    def test_the_other_one_must_not_go_up_in_a_pause_at_the_ends_either(self):
        tracks, chosen = self.parts("2-sigue-debajo")
        middle = v.apertura.banded(tracks["musica"], *v.apertura.MIDDLE)
        ends = tracks["musica"] - middle
        self.louder(ends, 8.0, 37.83, 38.62)
        tracks["musica"] = middle + ends
        self.refused("pausa 1: la música sube .* dB en los extremos y aquí no sube", tracks, chosen, "2-sigue-debajo")

    def test_music_louder_just_before_the_voice_than_under_it_is_refused(self):
        for name in v.VERSIONS:
            tracks, chosen = self.parts(name)
            self.louder(tracks["musica"], 6.0, 34.6, 35.04)
            self.refused("antes de la voz la música sube .* dB más que bajo la primera frase en el medio", tracks, chosen, name)

    def test_a_gust_of_the_fall_too_close_to_the_music_is_refused(self):
        tracks, chosen = self.parts()
        self.added(tracks, chosen, "viento", self.noise(-22.0, 42.3, 44.0, 41))
        self.refused("la racha de la caída queda a .* LU de la música y va entre 8 y 14", tracks, chosen)

    def test_a_dry_cut_of_20_ms_is_refused(self):
        for at in (41.0, 41.003, 41.007):
            tracks, chosen = self.parts()
            self.louder(tracks["musica"], -6.0, at, at + 0.02)
            self.refused("la música da un corte: .* dB en 20 ms en el (40.9|41.0)", tracks, chosen)

    def test_a_voice_off_its_loudness_is_refused(self):
        tracks, chosen = self.parts()
        tracks["voz"] *= 10 ** (0.5 / 20)
        self.refused("la voz queda a -15.5 LUFS y va a -16.0", tracks, chosen)

    def test_music_off_its_distance_under_a_phrase_is_refused(self):
        for name, db, why in (("1-contesta", 1.5, "van 12±1"), ("1-contesta", -1.5, "van 12±1"), ("2-sigue-debajo", 1.5, "van 10.5±1")):
            tracks, chosen = self.parts(name)
            self.louder(tracks["musica"], db, 38.62, 40.01)
            self.refused(f"frase 2: la música queda .* LU bajo la voz y {why}", tracks, chosen, name)

    def test_the_range_holds_even_inside_the_margin(self):
        tracks, chosen = self.parts("2-sigue-debajo")
        with mock.patch.object(v, "UNDER_MARGIN_LU", 3.0):
            self.louder(tracks["musica"], 1.6, 35.04, 37.83)
            self.refused("frase 1: la música queda .* entre 10 y 13", tracks, chosen, "2-sigue-debajo")

    def test_a_cut_that_is_not_5_db_deeper_in_the_middle_is_refused(self):
        tracks, chosen = self.parts()
        with mock.patch.object(v, "EQ_DB", 0.0):
            flat = v.curves("1-contesta", [-12.0] * 3)
        tracks["musica"] = v.shaped(chosen["musica"], v.apertura.banded(chosen["musica"], *v.apertura.MIDDLE), *flat)
        with mock.patch.multiple(v, UNDER_MARGIN_LU=5.0, UNDER_RANGE_LU=(5.0, 20.0)):          # sin el recorte de más, la frase queda más baja
            self.refused("se recortan -?0.0 dB más que en los extremos y son 5", tracks, chosen)

    def test_a_voice_not_10_lu_over_everything_else_is_refused(self):
        tracks, chosen = self.parts()
        self.added(tracks, chosen, "grito-y-eco", self.noise(-23.0, 38.62, 40.01, 20))
        self.refused("frase 2: la voz queda .* sobre todo lo demás y hacen falta 10", tracks, chosen)

    def test_consonants_covered_between_1_and_4_khz_are_refused(self):
        import numpy as np
        tracks, chosen = self.parts()
        tone = np.zeros((fx.FRAMES, 2))
        part = fx.span_of(38.62, 40.01)
        tone[part] = np.sin(2 * np.pi * 2000 * np.arange(part.stop - part.start) / fx.RATE)[:, None]
        tone *= 10 ** ((-30.0 - fx.lufs(tone, 38.62, 40.01)) / 20)
        self.added(tracks, chosen, "grito-y-eco", tone)
        with mock.patch.object(v, "OVER_LU", 0.0):
            self.refused("frase 2: de 1 a 4 kHz la voz queda .* y hacen falta 8", tracks, chosen)

    def test_a_wind_not_15_lu_under_the_voice_is_refused(self):
        tracks, chosen = self.parts()
        self.added(tracks, chosen, "viento", self.noise(-29.0, 38.62, 40.01, 21))
        with mock.patch.object(v, "OVER_LU", 0.0):               # si no, salta antes la suma de todo
            self.refused("frase 2: el viento queda .* bajo la voz y hacen falta 15", tracks, chosen)

    def test_a_first_pause_over_or_far_under_the_voice_is_refused(self):
        for db in (4.0, -6.0):
            tracks, chosen = self.parts()
            self.louder(tracks["musica"], db, 37.83, 38.62)
            self.refused("pausa 1: la música queda a .* LU de la voz y va entre -4 y 0", tracks, chosen)

    def test_the_one_that_answers_has_to_go_up_in_each_pause(self):
        for number, (a, b) in enumerate(v.PAUSES, 1):
            tracks, chosen = self.parts()
            self.louder(tracks["musica"], -13.0 if number == 1 else -9.0, a, b)
            self.refused(f"pausa {number}: la música no sube", tracks, chosen)

    def test_the_other_one_must_not_go_up_in_a_pause(self):
        tracks, chosen = self.parts("2-sigue-debajo")
        self.louder(tracks["musica"], 2.0, 37.83, 38.62)
        self.refused("pausa 1: la música sube .* y aquí no sube", tracks, chosen, "2-sigue-debajo")

    def test_the_other_one_stays_at_a_fixed_level(self):
        for gains in ((-12.6, -12.6, -11.8), (-12.0, -12.9, -13.0)):
            tracks, chosen = self.parts("2-sigue-debajo")
            middle = v.apertura.banded(chosen["musica"], *v.apertura.MIDDLE)
            tracks["musica"] = v.shaped(chosen["musica"], middle, *v.curves("2-sigue-debajo", list(gains)))
            with mock.patch.multiple(v, UNDER_MARGIN_LU=3.0, UNDER_RANGE_LU=(5.0, 20.0), OVER_LU=0.0, FLAT_LU=3.0):
                self.refused("no se queda a un nivel fijo", tracks, chosen, "2-sigue-debajo")

    def test_wind_that_does_not_lead_before_34_6_is_refused(self):
        tracks, chosen = self.parts()
        tracks["viento"] *= 0.2
        chosen["viento"] *= 0.2
        self.refused("antes del 34.6 s el viento va delante", tracks, chosen)

    def test_music_that_cuts_is_refused(self):
        tracks, chosen = self.parts()
        for x in (tracks["musica"], chosen["musica"]):
            x[fx.span_of(47.0, 47.4)] = 0
        self.refused("la música se corta en el 47", tracks, chosen)

    def test_a_step_in_the_music_is_refused(self):
        tracks, chosen = self.parts()
        self.louder(tracks["musica"], -10.0, 41.9, 42.2)
        self.refused("la música salta .* dB en 100 ms en el (41.9|42.)", tracks, chosen)

    def test_versions_that_differ_outside_the_voice_or_in_loudness_are_refused(self):
        v.check_same(self.made)
        for kind, at, why in (("musica", 31.0, "musica"), ("viento", 38.0, "viento"), ("voz", 38.0, "voz")):
            (one, two) = self.made.items()
            tracks = dict(two[1][1])
            tracks[kind] = tracks[kind] + self.noise(-50.0, at, at + 0.2, 30)
            with self.assertRaisesRegex(SystemExit, f"la pista {why} cambia fuera del tramo"):
                v.check_same(dict([one, (two[0], (two[1][0], tracks, two[1][2]))]))
        (name, (whole, tracks, report)) = list(self.made.items())[1]
        other = (whole, tracks, {**report, "mezcla_lufs": report["mezcla_lufs"] + 0.5})
        with self.assertRaisesRegex(SystemExit, "no suenan igual de fuertes"):
            v.check_same({**self.made, name: other})

    def test_a_voice_outside_its_phrases_is_refused(self):
        with self.assertRaisesRegex(SystemExit, "fuera de sus frases"):
            v.mixes(self.chosen, self.said + self.noise(-30.0, 43.0, 43.5, 31))

    def test_a_peak_that_does_not_fit_takes_everything_down_by_one_gain(self):
        import numpy as np
        chosen = dict(self.chosen)
        chosen["grito-y-eco"] = chosen["grito-y-eco"].copy()
        chosen["grito-y-eco"][fx.span_of(44.5, 44.5005)] = 0.9
        made = v.mixes(chosen, self.said)
        gains = [report["ganancia_comun_db"] for _, _, report in made.values()]
        self.assertTrue(gains[0] == gains[1] < 0, gains)
        for whole, tracks, _ in made.values():
            self.assertLessEqual(v.apertura.true_peak(whole), v.tribe.PEAK + 0.06)
            np.testing.assert_allclose(tracks["viento"], chosen["viento"] * 10 ** (gains[0] / 20), atol=1e-4)


def measured_window(test, path, out):
    """`v.check_voice`, saltando el test, con el motivo, si vídeo ha rehecho la voz en la ventana. Rechazarla es cosa de `make`."""
    try:
        v.check_voice(path, out)
    except SystemExit as why:
        if "ya no es la que se midió" not in str(why):
            raise
        test.skipTest(str(why))


@unittest.skipUnless(NUMPY and (REAL / "fuentes.json").is_file() and v.VOICE.is_file(), "faltan numpy, las pistas elegidas o la voz")
class Real(unittest.TestCase):
    def test_the_real_layer_keeps_every_rule(self):
        paths, _ = v.check_chosen(REAL)
        with tempfile.TemporaryDirectory() as folder:
            window = Path(folder) / "voz.wav"
            measured_window(self, v.VOICE, window)
            made = v.mixes({kind: v.sonido.load(paths[kind])[1] for kind in v.PARTS}, v.sonido.load(window)[1])
        for whole, _, report in made.values():
            self.assertEqual(report["ganancia_comun_db"], 0.0)
            self.assertLessEqual(v.apertura.true_peak(whole), v.apertura.MIX_PEAK)


if __name__ == "__main__":
    unittest.main()
