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
            (Path(folder) / "medidas.json").write_text("{}")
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


@unittest.skipUnless(importlib.util.find_spec("numpy") and importlib.util.find_spec("scipy") and shutil.which("ffmpeg"), "sin numpy, scipy o ffmpeg")
class Make(unittest.TestCase):
    """`make` entero, con `podman` doblado (deja los `.f64.wav`) y el ffmpeg de verdad."""

    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder, True)
        fake_banks(self.folder)
        self.out = self.folder / "salida"
        self.hz = 110.0                                     # ciclos enteros en 20 s: el bucle cierra

    def make(self):
        import numpy as np
        from scipy.io import wavfile
        real = subprocess.run

        def run(args, *rest, **kwargs):
            if args[0] != "podman":
                return real(args, *rest, **kwargs)
            work = Path(args[args.index("--trabajo") + 1])
            t = np.arange(gorhorn.SIZE) / gorhorn.RATE
            x = 0.3 * np.sin(2 * np.pi * self.hz * t)
            for name in gorhorn.CANDIDATES:
                wavfile.write(work / f"{name}.f64.wav", gorhorn.RATE, np.stack([x, x], 1))
            (work / "medidas.json").write_text(json.dumps({name: {"golpes": 1} for name in gorhorn.CANDIDATES}))
        with mock.patch.object(gorhorn.subprocess, "run", run):
            return gorhorn.make(self.folder, self.out)

    def one(self):
        """Los rechazos, con una sola candidata: se rinde antes."""
        return mock.patch.dict(gorhorn.CANDIDATES, {"latido": gorhorn.CANDIDATES["latido"]}, clear=True)

    def test_what_is_written_is_20_s_of_24_bits_within_the_caps_and_is_what_outputs_says(self):
        card = self.make()
        self.assertEqual({p.name for p in self.out.iterdir()}, gorhorn.outputs())
        for name in gorhorn.CANDIDATES:
            wav = self.out / f"tambores-{name}.wav"
            with wave.open(str(wav)) as f:
                self.assertEqual((f.getframerate(), f.getsampwidth(), f.getnchannels(), f.getnframes()), (48000, 3, 2, 960000))
            got = gorhorn.sonido.loudness(wav)
            self.assertLessEqual(got["pico"], gorhorn.sonido.PEAK)
            self.assertAlmostEqual(got["lufs"], gorhorn.LUFS, delta=0.3)
            data = json.loads((self.out / f"tambores-{name}.json").read_text())
            self.assertEqual(data["sha256"], hashlib.sha256(wav.read_bytes()).hexdigest())
            self.assertEqual(card["candidatas"][name]["lufs"], got["lufs"])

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
        self.assertFalse(list((self.folder / "trabajo").iterdir()))


if __name__ == "__main__":
    unittest.main()
