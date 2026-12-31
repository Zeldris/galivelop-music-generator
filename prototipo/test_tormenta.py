import copy
import functools
import importlib.util
import json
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
OFF_S = 0.3
NUMPY = importlib.util.find_spec("numpy") and importlib.util.find_spec("scipy")


class Plan(unittest.TestCase):
    def test_the_plan_is_valid_and_only_wind_recordings_are_read(self):
        tormenta.check_plan()
        self.assertEqual({source for source, *_ in tormenta.cuts().values()}, set(tormenta.WIND))
        spec = {**tormenta.BEDS["cuerpo-lejos"], "fuente": "pluma-roce"}
        with mock.patch.dict(tormenta.BEDS, {"cuerpo-lejos": spec}), self.assertRaisesRegex(ValueError, "solo viento: sobra pluma-roce"):
            tormenta.check_plan()

    def test_every_cut_has_room_before_it_for_the_filters(self):
        for name, (_, start, end) in tormenta.cuts().items():
            self.assertGreaterEqual(start, tormenta.gorhorn.PRE_S, name)
            self.assertGreater(end, start, name)

    def test_the_late_gusts_fall_in_the_gaps_and_one_over_a_paragraph_is_refused(self):
        late = [spec["maximo"] for spec in tormenta.GUSTS.values() if spec["maximo"] >= tiempos.IMAGES["hoy"]]
        self.assertEqual(len(late), 2)
        self.assertEqual([tormenta.spoken(second) for second in late], [None, None])
        with mock.patch.dict(tormenta.GUSTS, {"hueco": {**tormenta.GUSTS["hueco"], "maximo": 30.0}}), self.assertRaisesRegex(ValueError, "«hueco».*párrafo 4"):
            tormenta.check_plan()
        with self.assertRaisesRegex(ValueError, "«final».*párrafo 3"):
            tormenta.check_maxima({"golpe-3": 2.9, "final": 28.0})

    def test_a_gust_that_does_not_fit_in_the_opening_is_refused(self):
        with mock.patch.dict(tormenta.GUSTS, {"final": {**tormenta.GUSTS["final"], "maximo": 36.4}}), self.assertRaisesRegex(ValueError, "«final» se sale"):
            tormenta.check_plan()


class Curve(unittest.TestCase):
    def test_one_value_per_frame_from_0_to_1_that_follows_the_sound(self):
        with mock.patch.object(tormenta.tiempos, "SECONDS", 2.0):
            data = [0.1] * (2 * RATE) + [0.4] * (2 * RATE)                  # 1 s flojo y 1 s cuatro veces más fuerte, estéreo
            curve = tormenta.frame_curve(data, {name: spec["maximo"] for name, spec in tormenta.GUSTS.items()})
        self.assertEqual(sorted(curve), ["fps", "fuerza", "soplidos"])
        self.assertEqual((curve["fps"], len(curve["fuerza"]), curve["fuerza"][15], curve["fuerza"][45]), (30, 60, 0.25, 1.0))
        self.assertEqual([sorted(g) for g in curve["soplidos"]], [["final", "inicio", "maximo", "nombre"]] * len(tormenta.GUSTS))
        for got in curve["soplidos"]:
            self.assertTrue(got["inicio"] < got["maximo"] < got["final"], got)

    def test_the_level_of_a_stretch_reads_only_that_stretch(self):
        data = [0.1] * (2 * RATE) + [1.0] * (2 * RATE)
        self.assertAlmostEqual(tormenta.rms_db(data, 0, 1), -20, places=6)
        self.assertAlmostEqual(tormenta.rms_db(data, 1, 2), 0, places=6)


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

    def test_the_copy_of_a_failed_attempt_is_not_overwritten(self):
        (self.folder / ".salida-vieja").mkdir()
        with self.assertRaisesRegex(SystemExit, "intento anterior"):
            tormenta.check_folder(self.folder / "salida", redo=True)


def recorded(seconds, seed):
    """Una grabación inventada, solo para medir: grave, estéreo y con la fuerza pareja."""
    import numpy as np
    from scipy.signal import butter, sosfilt
    x = np.random.default_rng(seed).standard_normal((round(seconds * RATE), 2))
    x[:, 1] = 0.8 * x[:, 0] + 0.2 * x[:, 1]
    x = sosfilt(butter(2, 300, "low", fs=RATE, output="sos"), x, axis=0)
    return x * (0.1 / x.std())


def invented_cut(name):
    """El recorte que pide `cuts()`; los de los soplidos, con su máximo `OFF_S` más tarde de lo apuntado, que es lo que hay que corregir."""
    import numpy as np
    _, start, end = tormenta.cuts()[name]
    x = recorded(end - start + tormenta.gorhorn.PRE_S, sum(map(ord, name)))
    spec = tormenta.GUSTS.get(name.removesuffix("-silbido"))
    if spec:
        top = tormenta.gorhorn.PRE_S + tormenta.gorhorn.SEEK_S + spec["subida"] + OFF_S
        x = x * (0.1 + np.exp(-((np.arange(len(x)) / RATE - top) / 0.2) ** 2))[:, None]
    return x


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

    def stretch(self, name):
        return self.level(*tormenta.STRETCHES[name])

    def test_it_lasts_exactly_the_opening(self):
        self.assertEqual(self.x.shape, (1756800, 2))
        self.assertEqual(tormenta.SIZE, 1756800)

    def test_it_almost_disappears_in_the_calm_without_a_hard_cut_and_comes_back_big(self):
        self.assertGreater(self.stretch("antes-de-la-calma") - self.stretch("calma"), tormenta.CALM_DROP_DB)
        self.assertGreater(self.stretch("vuelta"), self.stretch("antes-de-la-calma"))
        start = tiempos.CALM[0] - tormenta.YIELD_S
        steps = [self.level(start + i * 0.05, start + (i + 1) * 0.05) for i in range(8)]
        self.assertLess(max(a - b for a, b in zip(steps, steps[1:])), 8, "cede poco a poco")

    def test_it_is_strong_from_the_start_yields_to_the_voice_and_each_stretch_has_its_level(self):
        self.assertAlmostEqual(self.level(0.1, 0.4), self.stretch("entrada"), delta=5)
        self.assertGreater(self.stretch("entrada"), self.stretch("bajo-la-voz") + 2)
        self.assertGreater(self.stretch("bajo-la-voz"), self.stretch("lejos") + 6)
        self.assertGreater(self.stretch("lejos"), self.stretch("hilo") + 10)
        self.assertGreater(self.stretch("suave"), self.stretch("hilo") + 10)

    def test_it_starts_and_ends_at_zero_and_is_still_sounding_just_before_the_end(self):
        import numpy as np
        self.assertLess(np.abs(self.x[[0, -1]]).max(), 1e-9)
        self.assertLess(np.abs(np.diff(self.x[:48], axis=0)).max(), 0.01)
        self.assertLess(np.abs(np.diff(self.x[-48:], axis=0)).max(), 0.01)
        self.assertGreater(self.level(36.3, 36.45), self.stretch("suave") - 6)

    def test_the_measured_maxima_are_where_they_were_written(self):
        for name, spec in tormenta.GUSTS.items():
            self.assertAlmostEqual(self.maxima[name], spec["maximo"], delta=0.12, msg=name)
        tormenta.check_maxima(self.maxima)

    def test_the_flatness_tells_running_sand_from_a_gust(self):
        import numpy as np
        noise = np.random.default_rng(1).standard_normal((RATE, 2))
        self.assertGreater(tormenta.flatness(noise), 0.5)
        self.assertLess(tormenta.flatness(self.x[:RATE]), tormenta.FLATNESS)


@unittest.skipUnless(NUMPY and shutil.which("ffmpeg"), "sin numpy, scipy o ffmpeg")
class Make(unittest.TestCase):
    """`make` entero con el ffmpeg de verdad: `podman` doblado corre `inside` aquí, y los recortes son inventados."""

    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.out, self.catalogue = self.folder / "salida", copy.deepcopy(tormenta.procedencia.load())

    def make(self, sound, redo=False):
        """`sound` es (pista, máximos): lo que dejaría `storm`."""
        real_run, real_ffmpeg = subprocess.run, tormenta.arreglos.ffmpeg

        def run(args, *rest, **kwargs):
            if args[0] != "podman":
                return real_run(args, *rest, **kwargs)
            self.assertEqual(args[args.index("--network") + 1], "none")
            tormenta.inside(args[args.index("--trabajo") + 1])

        def ffmpeg(*args):
            return None if args[0] == "-ss" else real_ffmpeg(*args)           # los recortes de las grabaciones, que en el CI no están

        paths = {source: self.folder / source for source in tormenta.WIND}
        with mock.patch.object(tormenta.subprocess, "run", run), mock.patch.object(tormenta.arreglos, "ffmpeg", ffmpeg), \
                mock.patch.object(tormenta.gorhorn, "recordings", return_value=(paths, [])), mock.patch.object(tormenta, "storm", return_value=sound):
            return tormenta.make(self.folder, self.out, redo, catalogue=self.catalogue)

    def test_the_four_files_with_the_exact_length_under_the_peak_and_a_curve_that_follows(self):
        card = self.make(invented_storm())
        self.assertEqual(sorted(p.name for p in self.out.iterdir()), sorted(tormenta.FILES))
        with wave.open(str(self.out / "tormenta.wav")) as f:
            self.assertEqual((f.getframerate(), f.getsampwidth(), f.getnchannels(), f.getnframes()), (48000, 3, 2, 1756800))
        self.assertLessEqual(tormenta.sonido.loudness(self.out / "tormenta.wav")["pico"], -3)
        self.assertGreater(card["bajada_en_la_calma_db"], 12)
        curve = json.loads((self.out / "tormenta-por-fotograma.json").read_text())
        strength = curve["fuerza"]
        self.assertEqual((curve["fps"], len(strength), max(strength), min(strength) >= 0), (30, 1098, 1.0, True))
        self.assertLess(strength[144], 0.4 * strength[110], "la calma se ve")
        delivery = json.loads((self.out / "fuentes.json").read_text())
        self.assertEqual(sorted(delivery["licencias"]), sorted(tormenta.WIND))
        self.assertEqual({s["licencia"] for s in delivery["licencias"].values()}, {"CC0-1.0"})
        self.assertEqual(delivery["piezas"]["tormenta"]["sha256"], tormenta.procedencia.file_hash(self.out / "tormenta.wav"))
        self.assertFalse(list((self.folder / "trabajo").iterdir()))

    def test_a_storm_without_calm_or_with_a_late_gust_over_the_voice_is_refused_and_nothing_is_left(self):
        x, maxima = invented_storm()
        flat = recorded(tiempos.SECONDS, 5)
        for sound, reason in (((tormenta.gorhorn.faded(flat, 0.02, 0.12), maxima), "la calma baja"), ((x, {**maxima, "hueco": 27.9}), "«hueco».*párrafo 3"),
                              ((x[:-10], maxima), "1756790 muestras")):
            with self.assertRaisesRegex(SystemExit, reason):
                self.make(sound)
            self.assertFalse(self.out.exists())


class Recordings(unittest.TestCase):
    def test_a_recording_that_is_not_there_is_said_and_nothing_is_written(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(SystemExit, "no es la grabación del catálogo"):
                tormenta.make(folder, Path(folder) / "salida", audio=Path(folder) / "vacia")
            self.assertEqual(list(Path(folder).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
