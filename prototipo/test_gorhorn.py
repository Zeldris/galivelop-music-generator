import contextlib
import importlib.util
import hashlib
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
import gorhorn  # noqa: E402
import tribu  # noqa: E402


class Music(unittest.TestCase):
    def test_both_candidates_fill_32_beats_that_are_exactly_20_s(self):
        gorhorn.check_music()
        self.assertEqual(sorted(gorhorn.CANDIDATES), ["hoguera", "latido"])
        self.assertEqual((gorhorn.BPM, gorhorn.BEATS * gorhorn.BEAT, gorhorn.SIZE), (96, 20.0, 960000))
        with mock.patch.object(gorhorn, "BPM", 100), mock.patch.object(gorhorn, "BEAT", .6), self.assertRaisesRegex(ValueError, "no son 20 s"):
            gorhorn.check_music()

    def test_the_heart_the_answering_frame_drum_and_the_hand_in_eighths(self):
        for name, c in gorhorn.CANDIDATES.items():
            with self.subTest(name):
                self.assertEqual(sorted(h[2] for h in c["golpes"]() if h[0] == "bombo" and h[4] == 0 and h[2] < 8), [0, 1.5, 4, 5.5])
        latido, hoguera = gorhorn.latido(), gorhorn.hoguera()
        self.assertFalse([h for h in latido if h[0] == "mano"])
        self.assertTrue(0 < len({int(h[2] // 4) for h in latido if h[0] == "marco"}) < 7, "con aire: no en todos los compases")
        bars = [[h for h in hoguera if h[0] == "mano" and h[2] // 4 == bar] for bar in range(7)]
        self.assertEqual({len(b) for b in bars}, {8})
        self.assertEqual(len({tuple(i for i, h in enumerate(b) if h[1] > 60) for b in bars}), 7, "los acentos no se repiten")

    def test_the_last_bar_has_the_three_distant_hits_of_tarkor_each_farther(self):
        for name, c in gorhorn.CANDIDATES.items():
            with self.subTest(name):
                far = [h for h in c["golpes"]() if h[0] in ("bombo", "maza") and h[4] > 0]
                self.assertEqual(sorted({h[2] for h in far}), [29, 30, 31])
                distances = [next(h[4] for h in far if h[2] == beat) for beat in (29, 30, 31)]
                self.assertEqual(distances, sorted(set(distances)))
        with mock.patch.dict(gorhorn.CANDIDATES, {"latido": {"golpes": gorhorn.floor}}), self.assertRaisesRegex(ValueError, "tres golpes"):
            gorhorn.check_music()

    def test_the_hand_is_repeatable_with_a_seed_and_no_hit_is_written_twice_alike(self):
        for name in gorhorn.CANDIDATES:
            with self.subTest(name):
                played = gorhorn.perform(name)
                self.assertEqual(played, gorhorn.perform(name))
                self.assertNotEqual(played, gorhorn.perform(name, 2))
                last = {}
                for drum, velocity, second, *_ in played:
                    off = second / gorhorn.BEAT - round(second / gorhorn.BEAT * 2) / 2     # lo que se aparta de la corchea
                    if drum in last:
                        self.assertNotAlmostEqual(velocity, last[drum][0], places=6)
                        self.assertNotAlmostEqual(off, last[drum][1], places=6)
                    last[drum] = (velocity, off)


class Folder(unittest.TestCase):
    def test_a_new_an_empty_and_an_own_folder_with_redo_are_accepted(self):
        with tempfile.TemporaryDirectory() as folder:
            gorhorn.check_folder(Path(folder) / "nueva")
            gorhorn.check_folder(folder)
            (Path(folder) / "medidas.json").write_text("{}")          # lo que dejaba antes, en la raíz
            (Path(folder) / "pistas").mkdir()
            (Path(folder) / "pistas" / "cuero.wav").write_bytes(b"x")
            gorhorn.check_folder(folder, redo=True)
            with self.assertRaisesRegex(SystemExit, "--rehacer"):
                gorhorn.check_folder(folder)

    def test_foreign_things_a_file_and_the_repo_are_refused_and_left_as_they_were(self):
        with tempfile.TemporaryDirectory() as folder:
            mine = Path(folder) / "viento.wav"
            mine.write_bytes(b"ajeno")
            with self.assertRaisesRegex(SystemExit, "no son de gorhorn"):
                gorhorn.make(folder, folder, redo=True)
            self.assertEqual(mine.read_bytes(), b"ajeno")
            (Path(folder) / "pistas").mkdir()
            (Path(folder) / "pistas" / "otro.wav").write_bytes(b"x")
            with self.assertRaisesRegex(SystemExit, "pistas/otro.wav"):
                gorhorn.check_folder(folder, redo=True)
            with self.assertRaisesRegex(SystemExit, "no es una carpeta"):
                gorhorn.check_folder(mine, redo=True)
        with self.assertRaisesRegex(SystemExit, "dentro del repo"):
            gorhorn.check_folder(Path(gorhorn.__file__).parent / "salida")


def fake_banks(base):
    """Golpes inventados (graves que se apagan despacio) en las carpetas y con los nombres de los bancos: en el CI no están."""
    import numpy as np
    names = {"bombo": ("pp", "mp", "mf", "f"), "marco": ("v2_rr1", "v2_rr2", "v3_rr1"), "mano": ("ppp_1", "pp_2", "p_1", "mp_2", "f_1"), "maza": ("pp_1", "mf_1", "f_1")}
    t = np.arange(round(2.5 * gorhorn.RATE)) / gorhorn.RATE
    for drum, takes in names.items():
        folder, prefix = base / "bancos" / tribu.DRUMS[drum][0], tribu.DRUMS[drum][1]
        folder.mkdir(parents=True, exist_ok=True)
        for k, take in enumerate(takes):
            x = (0.5 * np.sin(2 * np.pi * (90 + 11 * k) * t) * np.exp(-t * 1.2) * 32767).astype("<i2")
            write(folder / f"{prefix}{take}.wav", np.repeat(x[:, None], 2, 1), 2)


def write(path, ints, width):
    with wave.open(str(path), "wb") as f:
        f.setnchannels(2)
        f.setsampwidth(width)
        f.setframerate(gorhorn.RATE)
        f.writeframes(ints.tobytes() if width == 2 else ints.astype("<i4").view("u1").reshape(-1, 4)[:, :3].tobytes())


@unittest.skipUnless(importlib.util.find_spec("numpy") and importlib.util.find_spec("scipy"), "sin numpy y scipy")
class Signal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = Path(tempfile.mkdtemp())
        fake_banks(cls.folder)
        cls.used = {}
        cls.mix = gorhorn.render(cls.folder, "latido", cls.used)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.folder, ignore_errors=True)

    def test_what_passes_the_end_is_added_to_the_beginning(self):
        import numpy as np
        got = gorhorn.loop(np.array([1., 2, 3, 4, 5, 6, 7])[:, None], lead=1, size=4)
        self.assertEqual(got[:, 0].tolist(), [2 + 6, 3 + 7, 4, 1 + 5])

    def test_the_render_lasts_exactly_20_s_repeats_with_the_seed_and_alternates_takes(self):
        import numpy as np
        self.assertEqual(self.mix.shape, (960000, 2))
        self.assertAlmostEqual(float(np.abs(self.mix).max()), 0.5)
        self.assertTrue(np.array_equal(self.mix, gorhorn.render(self.folder, "latido", {})))
        self.assertFalse(np.array_equal(self.mix, gorhorn.render(self.folder, "latido", {}, seed=2)))
        self.assertGreater(len(self.used["marco"]), 1)

    @unittest.skipUnless(shutil.which("ffmpeg"), "sin ffmpeg")
    def test_the_loop_has_no_jump_at_the_seam_and_a_cut_one_does(self):
        def cut(x, lead=0, size=None):
            return x[lead:lead + gorhorn.SIZE].copy()
        # Una vuelta de 4 s: lo mismo que se mira, con la quinta parte de muestras. Los golpes que caen después no entran.
        with mock.patch.object(gorhorn, "SECONDS", 4.0), mock.patch.object(gorhorn, "SIZE", 4 * gorhorn.RATE):
            whole = gorhorn.render(self.folder, "latido", {})
            with mock.patch.object(gorhorn, "loop", cut):
                broken = gorhorn.render(self.folder, "latido", {})
            for name, mix in (("bien", whole), ("cortada", broken)):
                write(self.folder / f"{name}.wav", (mix * (2 ** 23 - 1)).astype("int32"), 3)
            self.assertEqual(gorhorn.seam(self.folder / "bien.wav")[0], [])
            self.assertRegex("; ".join(gorhorn.seam(self.folder / "cortada.wav")[0]), "costura")

    def test_the_tone_keeps_the_body_and_leaves_room_for_the_voice(self):
        import numpy as np
        t = np.arange(gorhorn.RATE) / gorhorn.RATE

        def left(hz):
            x = np.sin(2 * np.pi * hz * t)[:, None]
            return float(np.sqrt(np.mean(gorhorn.shaped(x)[gorhorn.RATE // 2:] ** 2) / np.mean(x ** 2)))
        self.assertGreater(left(140), 1.2)
        self.assertLess(left(2500), 0.25)
        self.assertLess(left(25), 0.4)

    def test_each_hit_reaches_the_room_once_with_the_send_alone(self):
        import numpy as np
        dry, send = np.zeros((960000 + round(5.05 * gorhorn.RATE), 2)), np.zeros((960000 + round(5.05 * gorhorn.RATE), 2))
        dry[10000], send[20000] = 1.0, 1.0
        with mock.patch.object(gorhorn.eco, "hit_buses", return_value=((dry, send), None)), mock.patch.object(gorhorn.eco, "wet", lambda x, hall: x), \
                mock.patch.object(gorhorn, "shaped", lambda x: x):
            got = gorhorn.render(self.folder, "latido", {})
        lead = round(gorhorn.LEAD_S * gorhorn.RATE)
        self.assertAlmostEqual(float(got[20000 - lead, 0] / got[10000 - lead, 0]), 10 ** (gorhorn.ROOM_DB / 20))

    def test_the_measures_tell_the_band_and_the_loss_in_mono(self):
        import numpy as np
        x = np.sin(2 * np.pi * 120 * np.arange(gorhorn.RATE) / gorhorn.RATE)
        got = gorhorn.measure(np.stack([x, x * 0.0], 1))
        self.assertAlmostEqual(got["bandas"]["80-250"], 0.0, places=1)
        self.assertAlmostEqual(got["perdida_en_mono_db"], 3.0, places=1)


@unittest.skipUnless(importlib.util.find_spec("numpy") and importlib.util.find_spec("scipy"), "sin numpy y scipy")
class Layers(unittest.TestCase):
    """El viento y los efectos, con señales inventadas."""

    def setUp(self):
        import numpy as np
        self.rng = np.random.default_rng(1)

    def test_the_wind_loop_follows_the_recording_round_the_turn_at_constant_power(self):
        import numpy as np
        t = np.arange(12000)[:, None] * 1.0
        ramp = gorhorn.crossfaded(t, 10000)
        self.assertEqual(float(ramp[0, 0]), 10000.0)                 # tras la última muestra (9999) sigue la que seguía en la grabación
        self.assertEqual(float(ramp[2000, 0]), 2000.0)
        x = self.rng.standard_normal((288000, 2))
        out = gorhorn.crossfaded(x, 192000)
        self.assertAlmostEqual(float(np.mean(out[:96000] ** 2) / np.mean(x ** 2)), 1.0, delta=0.03)

    def test_the_ambient_wind_keeps_its_own_swell(self):
        import numpy as np
        x = self.rng.standard_normal((round(25 * gorhorn.RATE), 2))
        x[:12 * gorhorn.RATE] *= 4                                  # 12 dB más al principio
        out = gorhorn.ambient(x)
        step = 10 * np.log10(np.mean(out[5 * gorhorn.RATE:9 * gorhorn.RATE] ** 2) / np.mean(out[13 * gorhorn.RATE:17 * gorhorn.RATE] ** 2))
        self.assertAlmostEqual(float(step), 12.0, delta=1)

    def test_the_maxima_of_body_and_whistle_meet_at_the_rise_and_the_gust_comes_from_the_left(self):
        import numpy as np
        rate, spec = gorhorn.RATE, gorhorn.GUSTS["rafaga-arena"]
        length = round((gorhorn.PRE_S + 2 * gorhorn.SEEK_S + spec["subida"] + spec["caida"]) * rate)
        noted = gorhorn.PRE_S + gorhorn.SEEK_S + spec["subida"]

        def bumped(off):
            x = self.rng.standard_normal((length, 2)) * 0.02
            n = round(gorhorn.ENVELOPE_S * rate)
            first = round((noted + off) * rate) - n // 2
            x[first:first + n] += self.rng.standard_normal((n, 2))
            return x

        def top(y):
            sums, n = np.concatenate([[0.0], np.cumsum((y ** 2).sum(1))]), round(gorhorn.ENVELOPE_S * rate)
            return float(np.argmax(sums[n:] - sums[:-n]) / rate + gorhorn.ENVELOPE_S / 2)
        for off in (-0.25, 0.3):
            with self.subTest(off):
                part = gorhorn.aligned(bumped(off), spec["subida"], round((spec["subida"] + spec["caida"]) * rate))
                self.assertAlmostEqual(top(part), spec["subida"], delta=0.04)
        out = gorhorn.gust("rafaga-arena", bumped(-0.25), bumped(0.3))
        self.assertEqual(len(out), round((spec["subida"] + spec["caida"]) * rate))
        self.assertAlmostEqual(top(out), spec["subida"], delta=0.1)
        self.assertEqual((float(np.abs(out[0]).max()), float(np.abs(out[-1]).max())), (0.0, 0.0))

        def sides(part):
            return 10 * np.log10(np.mean(part[:, 0] ** 2) / np.mean(part[:, 1] ** 2))
        self.assertGreater(float(sides(out[:rate]) - sides(out[-rate:])), 2)     # entra por la izquierda y llega al centro
        noise = self.rng.standard_normal((length, 2))
        out = gorhorn.panned(noise)
        self.assertGreater(float(sides(out[:rate // 2])), 4)
        self.assertLess(abs(float(sides(out[-rate // 2:]))), 1)
        self.assertLessEqual(gorhorn.measure(out)["perdida_en_mono_db"], 1.0)

    def test_below_the_cut_the_two_channels_are_one_and_above_they_stay_apart(self):
        import numpy as np
        t = np.arange(gorhorn.RATE) / gorhorn.RATE
        low, high = np.sin(2 * np.pi * 30 * t), np.sin(2 * np.pi * 2000 * t)
        for wave_, kept in ((low, False), (high, True)):
            out = gorhorn.narrow_below(np.stack([wave_, -wave_], 1), 150)[gorhorn.RATE // 2:]
            self.assertEqual(float(np.abs(out).max()) > 0.9, kept)

    def test_each_effect_starts_and_ends_at_zero_and_the_thunder_has_no_highs(self):
        import numpy as np
        for name, spec in gorhorn.EFFECTS.items():
            with self.subTest(name):
                length = round((spec[2] - spec[1] + gorhorn.PRE_S) * gorhorn.RATE)
                noise = self.rng.standard_normal((length, 2))
                out = gorhorn.effect(name, noise)
                self.assertEqual(len(out), round((spec[2] - spec[1]) * gorhorn.RATE))
                self.assertEqual((float(np.abs(out[0]).max()), float(np.abs(out[-1]).max())), (0.0, 0.0))
                self.assertAlmostEqual(float(np.abs(out).max()), 0.5)
                if name == "trueno-lejano":
                    self.assertLess(gorhorn.measure(out)["bandas"]["1000-4000"], -15)


@unittest.skipUnless(importlib.util.find_spec("numpy") and importlib.util.find_spec("scipy") and shutil.which("ffmpeg"), "sin numpy, scipy o ffmpeg")
class Mix(unittest.TestCase):
    def test_the_drums_enter_at_12_47_and_go_round_and_an_effect_falls_on_its_second(self):
        import numpy as np
        from scipy.io import wavfile
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            drums, hit = np.zeros((960000, 2), "float32"), np.zeros((4800, 2), "float32")
            drums[round(12.5 * 48000)], drums[48000], hit[0] = 0.5, 0.25, 0.1
            wavfile.write(folder / "d.wav", 48000, drums)
            wavfile.write(folder / "e.wav", 48000, hit)
            gorhorn.mix([(folder / "d.wav", 0.0, 0.0, gorhorn.DRUMS_FROM_S), (folder / "e.wav", -6.0, 3.0, 0.0)], folder / "m.wav")
            out = wavfile.read(folder / "m.wav")[1][:, 0]
        self.assertEqual(len(out), 9 * 48000)
        found = np.flatnonzero(np.abs(out) > 0.01)
        self.assertEqual([round(i / 48000, 2) for i in found], [0.03, 3.0, 8.53])      # el segundo 1 de la vuelta siguiente, con el fundido final
        self.assertAlmostEqual(float(out[144000]), 0.1 * 10 ** (-6 / 20), places=4)

    def test_the_background_rises_with_each_gust_and_goes_back(self):
        import numpy as np
        from scipy.io import wavfile
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            wavfile.write(folder / "a.wav", 48000, np.full((960000, 2), 0.1, "float32"))
            gorhorn.mix([(folder / "a.wav", gorhorn.swell(-6.0), 0.0, 0.0)], folder / "m.wav")
            out = wavfile.read(folder / "m.wav")[1][:, 0]
        got = [20 * np.log10(float(out[round(t * 48000)]) / 0.1) for t in (1.0, 2.5, 5.2, 8.0)]
        rises = [rise for *_, rise in gorhorn.MIX_GUSTS]
        for found, wanted in zip(got, (-6, -6 + rises[0], -6 + rises[1], -6)):
            self.assertAlmostEqual(float(found), wanted, delta=0.05)

    def test_each_gust_enters_so_that_its_measured_maximum_falls_on_its_second(self):
        import numpy as np
        from scipy.io import wavfile
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            for (name, *_), top in zip(gorhorn.MIX_GUSTS, (0.7, 1.2)):
                x = np.zeros((96000, 2), "float32")
                x[round((top - 0.05) * 48000):round((top + 0.05) * 48000)] = 0.5
                wavfile.write(folder / f"{name}.wav", 48000, x)
            got = gorhorn.placed(folder)
        for (name, second, *_), top in zip(gorhorn.MIX_GUSTS, (0.7, 1.2)):
            at, peak, length = got[name]
            self.assertAlmostEqual(peak, top, delta=0.16)          # con una ventana de 0,4 s, lo plano de arriba mide 0,3 s
            self.assertAlmostEqual(at + peak, second)
            self.assertEqual(length, 2.0)


@unittest.skipUnless(importlib.util.find_spec("numpy") and importlib.util.find_spec("scipy") and shutil.which("ffmpeg"), "sin numpy, scipy o ffmpeg")
class Make(unittest.TestCase):
    """`make` entero con el ffmpeg de verdad: `podman` doblado corre `inside` aquí, con los tambores cambiados por un tono, y las grabaciones son ruido."""

    @classmethod
    def setUpClass(cls):
        """Los bancos, las grabaciones y el vídeo, una vez para todas: nada de eso se cambia."""
        import numpy as np
        cls.shared = Path(tempfile.mkdtemp())
        cls.addClassCleanup(shutil.rmtree, cls.shared, True)
        fake_banks(cls.shared / "base")
        catalogue = gorhorn.procedencia.load()
        rng = np.random.default_rng(1)
        cls.recorded = {}
        for source in sorted({c[0] for c in gorhorn.cuts().values()}):
            x = np.repeat((rng.standard_normal((26 * 48000, 1)) * 1500).astype("<i2"), 2, 1)     # los dos canales iguales: nada se anula en mono
            write(cls.shared / f"{source}.wav", x, 2)
            cls.recorded[source] = {**catalogue["fuentes"][source], "archivo": f"{source}.wav",
                                    "sha256": gorhorn.procedencia.file_hash(cls.shared / f"{source}.wav")}
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=64x36:r=30:d=9", "-pix_fmt", "yuv420p", str(cls.shared / "muda.mp4")],
                       check=True)

    def setUp(self):
        import copy
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.base, self.audio, self.out, self.video = self.shared / "base", self.folder / "audio", self.folder / "salida", self.shared / "muda.mp4"
        self.audio.mkdir()
        self.catalogue = copy.deepcopy(gorhorn.procedencia.load())
        for source, entry in self.recorded.items():
            (self.audio / entry["archivo"]).symlink_to(self.shared / entry["archivo"])
            self.catalogue["fuentes"][source] = entry
        # Tramos cortos, para que lo que se mira de las grabaciones inventadas sea pequeño.
        short = {name: (spec[0], 1.0, 2.0 + 0.5 * i, min(spec[3], 0.3), min(spec[4], 0.5), *spec[5:])
                 for i, (name, spec) in enumerate(gorhorn.EFFECTS.items())}
        gusts = {name: {**spec, "cuerpo": (spec["cuerpo"][0], 8.0), "silbido": (spec["silbido"][0], 12.0, spec["silbido"][2])}
                 for name, spec in gorhorn.GUSTS.items()}
        for patcher in (mock.patch.dict(gorhorn.EFFECTS, short), mock.patch.dict(gorhorn.GUSTS, gusts),
                        mock.patch.object(gorhorn, "AMBIENT", ("viento-ulula", 1.0, 25.0))):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.hz = 110.0                                     # ciclos enteros en 20 s: el bucle cierra

    def make(self):
        import numpy as np
        real = subprocess.run

        def tone(_base, name, *_):
            x = 0.3 * np.sin(2 * np.pi * self.hz * np.arange(gorhorn.SIZE) / gorhorn.RATE)
            if name == "hoguera":
                x[gorhorn.SIZE // 2:] *= 0.8            # otra forma: en los 9 s de la mezcla no suena igual de fuerte que la otra
            return np.stack([x, x], 1)

        def run(args, *rest, **kwargs):
            if args[0] != "podman":
                return real(args, *rest, **kwargs)
            with mock.patch.object(gorhorn, "render", tone):
                gorhorn.inside(args[args.index("--base") + 1], args[args.index("--trabajo") + 1])
        with mock.patch.object(gorhorn.subprocess, "run", run):
            return gorhorn.make(self.base, self.out, audio=self.audio, video=self.video, catalogue=self.catalogue)

    @contextlib.contextmanager
    def one(self):
        """Los rechazos saltan en los tambores: con una sola candidata y un solo efecto se llega antes."""
        with mock.patch.dict(gorhorn.CANDIDATES, {"latido": gorhorn.CANDIDATES["latido"]}, clear=True), \
                mock.patch.dict(gorhorn.EFFECTS, {"plumas": gorhorn.EFFECTS["plumas"]}, clear=True), mock.patch.dict(gorhorn.GUSTS, clear=True):
            yield

    def video_stream(self, path):
        return subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:v", "-c", "copy", "-f", "md5", "-"], capture_output=True, check=True).stdout

    def test_two_videos_at_the_root_and_the_rest_in_tracks_within_the_caps(self):
        before = self.video.read_bytes()
        real, mixes = gorhorn.mix, []

        def seen(layers, out):
            mixes.append((Path(out).name, layers))
            return real(layers, out)
        with mock.patch.object(gorhorn, "mix", seen):
            card = self.make()
        self.assertEqual({str(p.relative_to(self.out)) for p in self.out.rglob("*")}, gorhorn.outputs())
        self.assertEqual(sorted(p.name for p in self.out.iterdir()), ["1-latido.mp4", "2-hoguera.mp4", "pistas"])
        self.assertEqual(self.video.read_bytes(), before)
        tracks = self.out / "pistas"
        for name, frames in (("tambores-latido", 960000), ("ambiente-viento", 960000), ("mezcla-latido", 432000), ("mezcla-hoguera", 432000)):
            with wave.open(str(tracks / f"{name}.wav")) as f:
                self.assertEqual((f.getframerate(), f.getsampwidth(), f.getnchannels(), f.getnframes()), (48000, 3, 2, frames), name)
            got = gorhorn.sonido.loudness(tracks / f"{name}.wav")
            self.assertLessEqual(got["pico"], gorhorn.sonido.PEAK, name)
        self.assertAlmostEqual(card["candidatas"]["latido"]["lufs"], gorhorn.LUFS, delta=0.3)
        self.assertAlmostEqual(card["mezcla"]["latido"]["lufs"], gorhorn.MIX_LUFS, delta=1)
        self.assertGreater(card["mezcla"]["latido"]["viento_bajo_tambores_db"], 0)
        for video in ("1-latido.mp4", "2-hoguera.mp4"):
            self.assertEqual(self.video_stream(self.out / video), self.video_stream(self.video))
        delivery = json.loads((tracks / "fuentes.json").read_text())
        self.assertEqual(gorhorn.procedencia.delivery_problems(delivery, self.catalogue)[0], [])
        for name, piece in delivery["piezas"].items():
            self.assertEqual(piece["sha256"], hashlib.sha256((tracks / f"{name}.wav").read_bytes()).hexdigest(), name)
        self.assertEqual(delivery["piezas"]["rafaga-arena"]["fuentes"], ["soplido-grave", "soplido-silbido"])

        # El cuero, pista suelta: no entra en ninguna mezcla. El fondo sube con los soplidos.
        final = [layers for name, layers in mixes if name.startswith("mezcla-")]
        self.assertEqual(len(final), 2)
        for layers in final:
            self.assertEqual([wav.stem.removeprefix("tambores-") for wav, *_ in layers][1:],
                             ["ambiente-viento", "rafaga-suave", "rafaga-arena", "trueno-lejano", "plumas"])
            self.assertEqual(layers[1][1], gorhorn.swell(gorhorn.WIND_DB))
        self.assertNotIn("cuero-tension", delivery["piezas"]["mezcla-latido"]["fuentes"])

        # Una sola ganancia: entre las dos mezclas solo cambian los tambores.
        latido, hoguera = card["mezcla"]["latido"], card["mezcla"]["hoguera"]
        self.assertEqual(latido["ganancia_db"], hoguera["ganancia_db"])
        self.assertGreater(abs(latido["lufs"] - hoguera["lufs"]), 0.3)
        self.assertAlmostEqual(hoguera["lufs"], gorhorn.MIX_LUFS, delta=1)

        # La curva para el vídeo: la fuerza del viento, sin tambores, fotograma a fotograma, y los segundos de cada soplido.
        curve = json.loads((tracks / "viento-por-fotograma.json").read_text())
        strength = curve["fuerza"]
        self.assertEqual((curve["fps"], len(strength), min(strength) >= 0, max(strength)), (30, 270, True, 1.0))
        self.assertLess(strength[15], 0.5)
        for gust, (name, second, *_) in zip(curve["soplidos"], gorhorn.MIX_GUSTS):
            spec = gorhorn.GUSTS[name]
            self.assertEqual(gust["nombre"], name)
            for key, wanted in (("inicio", second - spec["subida"]), ("maximo", second), ("final", second + spec["caida"])):
                self.assertAlmostEqual(gust[key], wanted, delta=0.15, msg=f"{name} {key}")
            around = range(round((second - 0.7) * 30), round((second + 0.7) * 30))
            self.assertAlmostEqual(max(around, key=strength.__getitem__) / 30, second, delta=0.2, msg=name)

    def test_a_loudness_over_the_cap_is_refused_and_nothing_is_left(self):
        loud = lambda levels, top: (top, {name: 20.0 for name in levels})
        with self.one(), mock.patch.object(gorhorn.sonido, "shared_gain", loud), self.assertRaisesRegex(SystemExit, "tienen que ser 960000"):
            self.make()
        self.assertFalse(self.out.exists())

    def test_a_loop_that_does_not_close_is_refused_for_the_seam(self):
        self.hz = 110.025                                   # medio ciclo de más: un salto al volver
        with self.one(), self.assertRaisesRegex(SystemExit, "costura"):
            self.make()
        self.assertFalse(self.out.exists())
        self.assertFalse(list((self.base / "trabajo").iterdir()))

    def test_a_recording_that_is_not_the_one_in_the_catalogue_is_refused(self):
        (self.audio / "pluma-roce.wav").unlink()                 # es un enlace a la compartida
        (self.audio / "pluma-roce.wav").write_bytes(b"otra")
        with self.assertRaisesRegex(SystemExit, "no es la grabación del catálogo"):
            self.make()
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
