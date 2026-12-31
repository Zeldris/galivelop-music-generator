import contextlib
import copy
import functools
import importlib.util
import json
import math
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))     # para correrlo también desde la raíz
import apertura_tiempos as tiempos  # noqa: E402
import tormenta  # noqa: E402

RATE = tormenta.RATE
NUMPY = importlib.util.find_spec("numpy") and importlib.util.find_spec("scipy")


def curve_at(second, part):
    """La bajada (dB) que pide la curva a esa banda en ese segundo."""
    index, points = list(tormenta.PARTS).index(part), tormenta.points()
    for (a, before), (b, after) in zip(points, points[1:]):
        if a <= second <= b:
            return before[index] + (after[index] - before[index]) * ((second - a) / (b - a) if b > a else 0)
    raise AssertionError(second)


class Plan(unittest.TestCase):
    def test_the_plan_is_valid_and_the_whistling_recordings_are_refused(self):
        tormenta.check_plan()
        self.assertEqual({source for source, *_ in tormenta.cuts().values()}, {"soplido-grave"})
        for source in ("viento-ulula", "soplido-silbido", "pluma-roce"):
            with mock.patch.dict(tormenta.BEDS, {"lejos-1": {**tormenta.BEDS["lejos-1"], "fuente": source}}), \
                    self.assertRaisesRegex(ValueError, f"solo viento sin silbidos: sobra {source}"):
                tormenta.check_plan()

    def test_every_cut_has_room_before_it_for_the_filters_and_an_octave_down_reads_half(self):
        for name, (_, start, end) in tormenta.cuts().items():
            spec = tormenta.BEDS[name]
            self.assertGreaterEqual(start, tormenta.gorhorn.PRE_S, name)
            self.assertAlmostEqual(end - start, (spec["acaba"] - spec["entra"]) * (0.5 if spec.get("doble") else 1), msg=name)

    def test_a_gust_over_a_phrase_written_or_measured_is_refused(self):
        with mock.patch.dict(tormenta.GUSTS, {"pausa-4": {**tormenta.GUSTS["pausa-4"], "maximo": 30.0}}), \
                self.assertRaisesRegex(ValueError, "«pausa-4».*30.00 s, sobre la frase de 29.00 s"):
            tormenta.check_plan()
        with self.assertRaisesRegex(ValueError, "«pausa-1».*sobre la frase de 3.50 s"):
            tormenta.check_maxima({"entrada": 0.5, "pausa-1": 3.6})
        with self.assertRaisesRegex(ValueError, "«pausa-5» tiene su máximo en 31.40 s y está escrito en 31.70 s"):
            tormenta.check_maxima({"entrada": 0.5, "pausa-5": 31.4})

    def test_a_gust_is_compared_with_the_phrases_on_both_sides_and_not_with_a_far_one(self):
        wanted = {"entrada": (0.0, 2.25), "pausa-1": (1.7, 4.91), "pausa-5": (29.2, 34.74), "caida": (12.78, 15.25)}
        for name, (start, end) in wanted.items():
            got = tormenta.around(name)
            self.assertAlmostEqual(got[0], start, msg=name)
            self.assertAlmostEqual(got[1], end, msg=name)

    def test_a_gust_that_does_not_fit_in_the_opening_is_refused(self):
        with mock.patch.dict(tormenta.GUSTS, {"pausa-5": {**tormenta.GUSTS["pausa-5"], "maximo": 36.4}}), \
                self.assertRaisesRegex(ValueError, "«pausa-5» se sale"):
            tormenta.check_plan()


class Curve(unittest.TestCase):
    def test_it_yields_in_every_phrase_from_its_start_to_its_end_and_more_where_the_voice_is(self):
        seconds = [second for second, _ in tormenta.points()]
        self.assertEqual(seconds, sorted(seconds))
        for start, end in tiempos.PHRASES:
            for second in (start, (start + end) / 2, end):
                low, body, high = (curve_at(second, part) for part in tormenta.PARTS)
                self.assertLessEqual(low, -13, second)
                self.assertLessEqual(body, low - 7, second)
                self.assertLess(high, body, second)

    def test_it_breathes_only_a_little_in_the_long_pauses_and_not_in_the_short_ones(self):
        breaths = {(2.45, 3.5): 5, (9.81, 10.62): 4, (12.0, 12.58): 0, (22.76, 23.82): 4, (25.54, 26.01): 0, (31.13, 32.09): 4}
        for (end, start), wanted in breaths.items():
            top = max(curve_at(end + i * (start - end) / 50, "cuerpo") for i in range(51))
            self.assertAlmostEqual(top - curve_at(end, "cuerpo"), wanted, msg=str((end, start)))

    def test_each_stretch_is_where_the_direction_puts_it(self):
        entry, calm, back, far, thread, soft, last = (curve_at(second, "cuerpo") for second in (0.5, 4.8, 6.0, 9.0, 18.0, 25.0, 36.0))
        self.assertEqual(entry, 0)
        self.assertLess(back, -10, "vuelve por debajo de la música")
        self.assertGreater(back, far + 10)
        self.assertGreater(far, thread + 10)
        self.assertLessEqual(calm, thread)
        self.assertLess(thread, soft - 10)
        self.assertLess(last, soft, "al final no compite")
        falling = [curve_at(13.7 + i * 0.25, "cuerpo") for i in range(10)]
        self.assertEqual(falling, sorted(falling, reverse=True))


def report():
    """Lo que mide una tormenta que cumple; cada test le estropea una cosa."""
    def stretch(low, voice):
        return {"nivel": {"grave": low, "voz": voice}}
    return {"maximos": {name: spec["maximo"] for name, spec in tormenta.GUSTS.items()}, "recortes": {"cerca-1": 0.05},
            "tonos": {"cuantos": 0, "peores": []}, "curva": {"fps": 30, "fuerza": [1.0], "soplidos": []},
            "tramos": {**{name: stretch(-50, -60) for name in tormenta.STRETCHES}, "entrada": stretch(-15, -15), "frase-1": stretch(-30, -38),
                       "frase-2": stretch(-30, -38), "calma": stretch(-45, -55)}}


class Report(unittest.TestCase):
    def refused(self, reason, change):
        bad = copy.deepcopy(report())
        change(bad)
        with self.assertRaisesRegex(SystemExit, reason):
            tormenta.check_report(bad)

    def test_a_storm_that_follows_the_direction_passes_and_says_how_much_it_yields(self):
        self.assertEqual(tormenta.check_report(report()), {"calma": 17, **{f"frase-{n}": {"grave": 15, "voz": 23} if n < 3 else {"grave": 35, "voz": 45}
                                                                          for n in range(1, 11)}})

    def test_a_storm_that_whistles_is_refused_with_seconds_and_hz(self):
        tone = {"segundos": [0.6, 1.4], "hz": [1000, 1750], "dura_s": 0.8, "prominencia_db": 18.0, "desliza": True}
        self.refused("silba, 1 tonos:\n- 0.60-1.40 s, 1000-1750 Hz.*se desliza", lambda r: r.update(tonos={"cuantos": 1, "peores": [tone]}))

    def test_running_sand_no_calm_and_a_gust_over_a_phrase_are_refused(self):
        self.refused(r"suena a roce .*antes del filtro\): lejos-1$", lambda r: r["recortes"].update({"lejos-1": 0.5}))
        self.refused("la calma baja 2 dB", lambda r: r["tramos"]["calma"]["nivel"].update(voz=-40))
        self.refused("«pausa-4».*frase de 26.01", lambda r: r["maximos"].update({"pausa-4": 27.9}))

    def test_a_storm_that_does_not_yield_to_the_voice_or_yields_the_same_in_the_low_is_refused(self):
        self.refused("no cede en la frase-1: baja 10.0 dB", lambda r: r["tramos"]["frase-1"]["nivel"].update(voz=-25, grave=-16))
        self.refused("no cede en la frase-2: baja 23.0 dB.* y 22.0 en el grave", lambda r: r["tramos"]["frase-2"]["nivel"].update(grave=-37))
        self.refused("no cede en la frase-1: baja 19.0 dB", lambda r: r["tramos"]["frase-1"]["nivel"].update(voz=-34))

    def test_every_phrase_is_measured_whole_but_for_the_calm(self):
        for number, phrase in enumerate(tiempos.PHRASES, 1):
            name = f"frase-{number}"
            self.assertEqual(tormenta.STRETCHES[name], phrase if number != 2 else (3.5, tiempos.CALM[0] - tormenta.YIELD_S))
            self.refused(f"no cede en la {name}: baja 5.0 dB", lambda r: r["tramos"][name]["nivel"].update(voz=-20))


class Folder(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder, True)

    def test_a_new_an_empty_and_an_own_folder_with_redo_are_accepted(self):
        tormenta.check_folder(self.folder / "nueva")
        tormenta.check_folder(self.folder)
        (self.folder / "tormenta.wav").write_bytes(b"x")
        tormenta.check_folder(self.folder, redo=True)
        with self.assertRaisesRegex(SystemExit, "--rehacer"):
            tormenta.check_folder(self.folder)

    def test_a_foreign_folder_a_file_and_the_repo_are_refused_before_anything_is_touched(self):
        mine = self.folder / "otra.wav"
        mine.write_bytes(b"ajeno")
        for redo in (False, True):
            with self.assertRaisesRegex(SystemExit, r"no son de tormenta.py \(otra.wav\)"):
                tormenta.make(self.folder, self.folder, redo)
        with self.assertRaisesRegex(SystemExit, "no es una carpeta"):
            tormenta.make(self.folder, mine, redo=True)
        self.assertEqual([(p.name, p.read_bytes()) for p in self.folder.iterdir()], [("otra.wav", b"ajeno")])
        inside = Path(tormenta.__file__).parent / "salida"
        with self.assertRaisesRegex(SystemExit, "dentro del repo"):
            tormenta.make(self.folder, inside)
        self.assertFalse(inside.exists())

    def test_a_folder_named_like_an_output_is_not_ours_and_what_it_holds_survives(self):
        inside = self.folder / "tormenta.wav"
        inside.mkdir()
        with self.assertRaisesRegex(SystemExit, r"no son de tormenta.py \(tormenta.wav\)"):
            tormenta.check_folder(self.folder, redo=True)
        (inside / "ajeno.txt").write_bytes(b"ajeno")
        with self.assertRaisesRegex(SystemExit, r"no son de tormenta.py \(tormenta.wav, tormenta.wav/ajeno.txt\)"):
            tormenta.make(self.folder, self.folder, redo=True)
        self.assertEqual((inside / "ajeno.txt").read_bytes(), b"ajeno")

    def test_a_base_inside_the_repo_is_refused_and_not_created(self):
        inside = Path(tormenta.__file__).parent / "base-que-no-va"
        self.addCleanup(shutil.rmtree, inside, True)
        with self.assertRaisesRegex(SystemExit, "--base está dentro del repo"):
            tormenta.make(inside, self.folder / "salida", audio=self.folder / "vacia")
        self.assertFalse(inside.exists())

    def test_the_copy_of_a_failed_attempt_is_not_overwritten(self):
        (self.folder / ".salida-vieja").mkdir()
        with self.assertRaisesRegex(SystemExit, "intento anterior"):
            tormenta.check_folder(self.folder / "salida", redo=True)


def recorded(seconds, seed):
    """Una grabación inventada, solo para medir: viento ancho, estéreo y con la fuerza pareja."""
    import numpy as np
    from scipy.signal import butter, sosfilt
    x = np.random.default_rng(seed).standard_normal((round(seconds * RATE), 2))
    x[:, 1] = 0.8 * x[:, 0] + 0.2 * x[:, 1]
    x = sosfilt(butter(2, 300, "low", fs=RATE, output="sos"), x, axis=0)
    return x * (0.1 / x.std())


def invented_cut(name):
    _, start, end = tormenta.cuts()[name]
    return recorded(end - start + tormenta.gorhorn.PRE_S, sum(map(ord, name)))


@functools.lru_cache(maxsize=1)
def invented_storm():
    """La tormenta entera con grabaciones inventadas, una vez para todos los tests: nadie la cambia."""
    return tormenta.storm(invented_cut)


@unittest.skipUnless(NUMPY, "sin numpy y scipy")
class Storm(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.x, cls.maxima = invented_storm()

    def level(self, start, end):
        import numpy as np
        return float(10 * np.log10(np.mean(self.x[round(start * RATE):round(end * RATE)] ** 2)))

    def bands(self, name):
        start, end = tormenta.STRETCHES[name]
        return tormenta.masking(self.x[round(start * RATE):round(end * RATE)])

    def test_it_lasts_exactly_the_opening(self):
        self.assertEqual((self.x.shape, tormenta.SIZE), ((1756800, 2), 1756800))

    def test_it_is_huge_from_the_first_sample_and_everything_else_is_far_below(self):
        entry = self.level(*tormenta.STRETCHES["entrada"])
        self.assertAlmostEqual(self.level(0, 0.1), entry, delta=4)
        for name in tormenta.STRETCHES:
            if name != "entrada":
                self.assertLess(self.level(*tormenta.STRETCHES[name]), entry - 6, name)

    def test_the_sound_yields_more_where_the_voice_is_than_in_the_low(self):
        entry = self.bands("entrada")
        for name in (*tormenta.SPOKEN, "lejos", "suave"):
            low, voice = (entry[band] - self.bands(name)[band] for band in ("grave", "voz"))
            self.assertGreater(voice, tormenta.VOICE_DROP_DB, name)
            self.assertGreater(voice - low, tormenta.MORE_IN_VOICE_DB, name)

    def test_it_almost_disappears_in_the_calm_without_a_hard_cut(self):
        self.assertGreater(self.bands("frase-2")["voz"] - self.bands("calma")["voz"], tormenta.CALM_DROP_DB)
        start = tiempos.CALM[0] - tormenta.YIELD_S
        steps = [self.level(start + i * 0.05, start + (i + 1) * 0.05) for i in range(8)]
        self.assertLess(max(a - b for a, b in zip(steps, steps[1:])), 8, "cede poco a poco")

    def test_a_gust_opens_the_filter_while_it_rises(self):
        import numpy as np
        gains, at = tormenta.levels(), round(tormenta.GUSTS["vuelta"]["maximo"] * RATE)
        with mock.patch.dict(tormenta.GUSTS, clear=True):
            still = tormenta.levels()
        low, body, high = (float(20 * np.log10(gains[part][at, 0] / still[part][at, 0])) for part in tormenta.PARTS)
        self.assertGreater(low, 1)
        self.assertGreater(body, low + 1)
        self.assertGreater(high, body + 1)

    def test_an_octave_down_sounds_at_half_the_pitch(self):
        import numpy as np
        t = np.arange(round(6 * RATE)) / RATE
        x = tormenta.bed("cerca-doble", np.stack([np.sin(2 * np.pi * 200 * t)] * 2, 1))["grave"]
        power = np.abs(np.fft.rfft(x[RATE:3 * RATE, 0]))
        self.assertAlmostEqual(float(np.argmax(power)) / 2, 100, delta=1)

    def test_it_starts_and_ends_at_zero_and_is_still_sounding_just_before_the_end(self):
        import numpy as np
        self.assertLess(np.abs(self.x[[0, -1]]).max(), 1e-9)
        self.assertLess(np.abs(np.diff(self.x[-48:], axis=0)).max(), 0.01)
        self.assertGreater(self.level(36.3, 36.45), self.level(35.3, 36.3) - 6)

    def test_the_measured_maxima_are_where_they_are_written_and_out_of_every_phrase(self):
        self.assertEqual(sorted(self.maxima), sorted(tormenta.GUSTS))
        for name, spec in tormenta.GUSTS.items():
            self.assertAlmostEqual(self.maxima[name], spec["maximo"], delta=0.12, msg=name)
            self.assertIsNone(tormenta.phrase_at(self.maxima[name]), name)
        tormenta.check_maxima(self.maxima)

    def test_a_phrase_louder_than_its_pause_takes_the_maximum_and_is_refused(self):
        x = self.x.copy()
        x[round(29.3 * RATE):round(29.8 * RATE)] *= 4
        maxima = tormenta.maxima_of(x)
        self.assertAlmostEqual(maxima["pausa-5"], 29.55, delta=0.2)
        with self.assertRaisesRegex(ValueError, "sobre la frase de 29.00 s"):
            tormenta.check_maxima({"pausa-5": maxima["pausa-5"]})

    def test_the_flatness_tells_running_sand_from_a_gust(self):
        import numpy as np
        noise = np.random.default_rng(1).standard_normal((RATE, 2))
        self.assertGreater(tormenta.flatness(noise), 0.5)
        self.assertLess(tormenta.flatness(self.x[:RATE]), tormenta.FLATNESS)

    def test_one_value_per_frame_from_0_to_1_that_follows_the_sound(self):
        import numpy as np
        x = np.concatenate([np.full((RATE, 2), 0.1), np.full((RATE, 2), 0.4)])                       # 1 s flojo y 1 s cuatro veces más fuerte
        with mock.patch.object(tormenta.tiempos, "SECONDS", 2.0):
            curve = tormenta.frame_curve(x, {name: spec["maximo"] for name, spec in tormenta.GUSTS.items()})
        self.assertEqual(sorted(curve), ["fps", "fuerza", "soplidos"])
        self.assertEqual((curve["fps"], len(curve["fuerza"]), curve["fuerza"][15], curve["fuerza"][45]), (30, 60, 0.25, 1.0))
        self.assertEqual([sorted(g) for g in curve["soplidos"]], [["final", "inicio", "maximo", "nombre"]] * len(tormenta.GUSTS))
        for got in curve["soplidos"]:
            self.assertTrue(got["inicio"] < got["maximo"] < got["final"], got)


@unittest.skipUnless(NUMPY and shutil.which("ffmpeg"), "sin numpy, scipy o ffmpeg")
class Written(unittest.TestCase):
    """`write_storm` sobre 3 s de viento: basta para el nivel, el pico, la duración y los cortes."""

    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder, True)

    def write(self, x, size=3 * RATE):
        import numpy as np
        from scipy.io import wavfile
        wavfile.write(self.folder / "crudo.wav", RATE, np.asarray(x))
        with mock.patch.object(tormenta, "SIZE", size):
            return tormenta.write_storm(self.folder / "crudo.wav", self.folder / "tormenta.wav", self.folder)

    def wind(self):
        import numpy as np
        return tormenta.gorhorn.faded(0.2 * np.tanh(recorded(3, 5) / 0.2), 0.005, 0.12)             # picos redondeados: manda el volumen

    def test_the_entry_is_at_its_loudness_and_the_peak_rules_when_it_does_not_fit(self):
        import numpy as np
        _, final, frames = self.write(self.wind())
        self.assertEqual(frames, 3 * RATE)
        self.assertAlmostEqual(tormenta.loudness_between(self.folder / "tormenta.wav", *tormenta.STRETCHES["entrada"], self.folder), -15.0, delta=0.3)
        spike = self.wind()
        spike[RATE:RATE + 96] += np.hanning(96)[:, None] * 0.9
        self.assertAlmostEqual(self.write(spike)[1]["pico"], tormenta.sonido.PEAK - 0.2, delta=0.15)

    def test_a_wrong_length_a_peak_over_the_limit_and_a_hard_cut_are_refused(self):
        with self.assertRaisesRegex(SystemExit, "143990 muestras.*tienen que ser 144000"):
            self.write(self.wind()[:-10])
        real = tormenta.gorhorn.write24
        with mock.patch.object(tormenta.gorhorn, "write24", lambda raw, wav, gain: real(raw, wav, gain + 30)), \
                self.assertRaisesRegex(SystemExit, "dBTP; tienen que ser"):
            self.write(self.wind())
        broken = self.wind()
        broken[round(1.5 * RATE):2 * RATE] = 0
        with self.assertRaisesRegex(SystemExit, "tormenta.wav: .*microcorte"):
            self.write(broken)


def tape(path, seconds):
    """Una grabación inventada, larga: ruido que no se repite, a 48 kHz como las de verdad."""
    import numpy as np
    from scipy.io import wavfile
    from scipy.signal import lfilter
    noise = np.random.default_rng(3).standard_normal(round(seconds * RATE), dtype=np.float32)
    wavfile.write(path, RATE, (0.002 * lfilter([1], [1, -1.94, 0.9409], noise)).astype(np.float32))


class Making(unittest.TestCase):
    """`make`, con `podman` y lo que haga falta doblados."""

    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.out = self.folder / "salida"

    @contextlib.contextmanager
    def doubled(self, inside, recording="cinta.wav"):
        real_run = subprocess.run

        def run(args, *rest, **kwargs):
            if args[0] != "podman":
                return real_run(args, *rest, **kwargs)
            self.assertEqual(args[args.index("--network") + 1], "none")
            inside(Path(args[args.index("--trabajo") + 1]))

        with mock.patch.object(tormenta.subprocess, "run", run), \
                mock.patch.object(tormenta, "recordings", return_value=({source: recording for source in tormenta.WIND}, [])):
            yield

    def old_storm(self):
        self.out.mkdir()
        for name in tormenta.FILES:
            (self.out / name).write_bytes(b"vieja")


class Swap(Making):
    """Las carpetas: sin audio, con `fill` y el corte de ffmpeg doblados."""

    def make(self, redo=False, during=lambda work: None, fill=None):
        def filled(work, new, catalogue):
            for name in tormenta.FILES:
                (new / name).write_bytes(b"nueva")

        with self.doubled(during), mock.patch.object(tormenta.arreglos, "ffmpeg"), mock.patch.object(tormenta, "fill", fill or filled):
            return tormenta.make(self.folder, self.out, redo)

    def test_an_own_storm_is_replaced_only_with_redo(self):
        self.old_storm()
        with self.assertRaisesRegex(SystemExit, "--rehacer"):
            self.make()
        self.make(redo=True)
        self.assertEqual({p.name: p.read_bytes() for p in self.out.iterdir()}, dict.fromkeys(tormenta.FILES, b"nueva"))

    def test_a_foreign_file_that_arrives_during_the_render_survives(self):
        self.old_storm()
        with self.assertRaisesRegex(SystemExit, r"no son de tormenta.py \(ajeno.txt\)"):
            self.make(redo=True, during=lambda work: (self.out / "ajeno.txt").write_bytes(b"ajeno"))
        self.assertEqual((self.out / "ajeno.txt").read_bytes(), b"ajeno")
        self.assertEqual((self.out / "tormenta.wav").read_bytes(), b"vieja")

    def test_a_storm_that_is_refused_leaves_nothing(self):
        whistles = report()
        whistles["tonos"] = {"cuantos": 1, "peores": []}
        with self.assertRaisesRegex(SystemExit, "silba, 1 tonos"):
            self.make(during=lambda work: (work / "medidas.json").write_text(json.dumps(whistles)), fill=tormenta.fill)
        self.assertEqual([p.name for p in self.folder.iterdir()], ["trabajo"])
        self.assertFalse(list((self.folder / "trabajo").iterdir()))

    def test_a_delivery_that_does_not_pass_provenance_is_refused(self):
        with mock.patch.object(tormenta, "write_storm", return_value=(0.0, {}, 0)), mock.patch.object(tormenta, "loudness_between", return_value=-20.0), \
                mock.patch.object(tormenta.procedencia, "file_hash", return_value="sin-huella"), \
                self.assertRaisesRegex(SystemExit, "(?s)procedencia:.*tormenta.sha256: tiene que ser 64 cifras"):
            self.make(during=lambda work: (work / "medidas.json").write_text(json.dumps(report())), fill=tormenta.fill)
        self.assertFalse(self.out.exists())


@unittest.skipUnless(NUMPY and shutil.which("ffmpeg"), "sin numpy, scipy o ffmpeg")
class Make(Making):
    """Una vez entera, con el ffmpeg de verdad sobre una grabación inventada: `podman` doblado corre `inside` aquí."""

    def test_the_cuts_the_four_files_the_length_the_peak_the_curve_and_the_tones(self):
        import numpy as np
        from scipy.io import wavfile
        long = self.folder / "cinta.wav"
        tape(long, max(end for _, _, end in tormenta.cuts().values()) + 1)
        seen = []

        def inside(work):
            for name, (_, start, end) in tormenta.cuts().items():
                got = wavfile.read(work / f"corte-{name}.wav")[1][:, 0]
                self.assertEqual(len(got), math.ceil((end - start + tormenta.gorhorn.PRE_S) * RATE), name)
                first = round((start - tormenta.gorhorn.PRE_S) * RATE)
                self.assertGreater(np.corrcoef(got, wavfile.read(long, mmap=True)[1][first:first + len(got)])[0, 1], 0.99, name)
                seen.append(name)
            with mock.patch.object(tormenta, "storm", return_value=invented_storm()):
                tormenta.inside(work)

        with self.doubled(inside, long):
            card = tormenta.make(self.folder, self.out)
        self.assertEqual(seen, list(tormenta.cuts()))
        self.assertEqual(sorted(p.name for p in self.out.iterdir()), sorted(tormenta.FILES))
        with wave.open(str(self.out / "tormenta.wav")) as f:
            self.assertEqual((f.getframerate(), f.getsampwidth(), f.getnchannels(), f.getnframes()), (48000, 3, 2, 1756800))
        self.assertLessEqual(card["pico"], -3)
        self.assertEqual(json.loads((self.out / "medidas.json").read_text()), card)
        self.assertEqual(card["tonos"], {"cuantos": 0, "se_deslizan": 0, "segundos_en_total": 0, "peores": []})
        self.assertGreater(card["bajadas_db"]["calma"], tormenta.CALM_DROP_DB)
        strength = json.loads((self.out / "tormenta-por-fotograma.json").read_text())["fuerza"]
        self.assertEqual((len(strength), max(strength), min(strength) >= 0), (1098, 1.0, True))
        self.assertLess(strength[144], 0.4 * strength[110], "la calma se ve")
        delivery = json.loads((self.out / "fuentes.json").read_text())
        self.assertEqual(sorted(delivery["licencias"]), sorted(tormenta.WIND))
        self.assertEqual({s["licencia"] for s in delivery["licencias"].values()}, {"CC0-1.0"})
        self.assertEqual(delivery["piezas"]["tormenta"]["sha256"], tormenta.procedencia.file_hash(self.out / "tormenta.wav"))
        self.assertFalse(list((self.folder / "trabajo").iterdir()))

    def test_a_whistle_in_the_sound_reaches_the_report(self):
        import numpy as np
        from scipy.io import wavfile
        x, maxima = invented_storm()
        x, t = x.copy(), np.arange(RATE) / RATE
        x[6 * RATE:7 * RATE] += 0.05 * np.sin(2 * np.pi * (1000 * t + 300 * t ** 2))[:, None]
        for name in tormenta.cuts():
            wavfile.write(self.folder / f"corte-{name}.wav", RATE, recorded(0.5, 1))
        with mock.patch.object(tormenta, "storm", lambda cut: (x, maxima)):
            tormenta.inside(self.folder)
        with self.assertRaisesRegex(SystemExit, "silba, .*tonos:\n- .*Hz.*se desliza"):
            tormenta.check_report(json.loads((self.folder / "medidas.json").read_text()))


    def test_running_sand_in_a_recording_is_measured_before_the_filter_and_refused(self):
        import numpy as np
        from scipy.io import wavfile
        name = "cerca-1"
        size = round((tormenta.BEDS[name]["acaba"] + tormenta.gorhorn.PRE_S) * RATE)
        sand = 0.1 * np.random.default_rng(1).standard_normal((size, 2))
        wavfile.write(self.folder / f"corte-{name}.wav", RATE, sand)
        self.assertLess(tormenta.flatness(sum(tormenta.bed(name, sand).values())), tormenta.FLATNESS, "tras el filtro ya no se distingue")
        storm = invented_storm()                                  # antes de doblar `cuts`, que usa
        with mock.patch.object(tormenta, "cuts", return_value={name: tormenta.cuts()[name]}), \
                mock.patch.object(tormenta, "storm", return_value=storm):
            tormenta.inside(self.folder)
        with self.assertRaisesRegex(SystemExit, rf"suena a roce .*: {name}$"):
            tormenta.check_report(json.loads((self.folder / "medidas.json").read_text()))


class Recordings(unittest.TestCase):
    def test_a_recording_that_is_not_there_is_said_and_nothing_is_written(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(SystemExit, "no es la grabación del catálogo"):
                tormenta.make(folder, Path(folder) / "salida", audio=Path(folder) / "vacia")
            self.assertEqual(list(Path(folder).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
