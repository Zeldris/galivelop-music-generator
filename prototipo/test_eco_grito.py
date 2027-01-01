import copy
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
import eco_grito as grito  # noqa: E402

NUMPY = importlib.util.find_spec("numpy") and importlib.util.find_spec("scipy")
FONTS = [p for p in (grito.eco.FONT, Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")) if p.is_file()]
RUN = subprocess.run


def no_podman(command, *args, **kwargs):
    if str(command[0]) == "podman":
        raise AssertionError("un test no lanza podman")
    return RUN(command, *args, **kwargs)


def setUpModule():
    guard = mock.patch.object(subprocess, "run", no_podman)
    guard.start()
    unittest.addModuleCleanup(guard.stop)


def write(path, left, frames=grito.FRAMES):
    """Un WAV de 24 bits y dos canales: `left` {muestra: valor de 24 bits} sobre silencio."""
    data = bytearray(frames * 6)
    for at, value in left.items():
        data[at * 6:at * 6 + 3] = value.to_bytes(3, "little", signed=True)
    with wave.open(str(path), "wb") as out:
        out.setnchannels(2)
        out.setsampwidth(3)
        out.setframerate(grito.RATE)
        out.writeframes(bytes(data))
    return path


class Score(unittest.TestCase):
    def refused(self, why, name="1-canon", **change):
        spec = {**grito.VERSIONS[name], **change}
        with mock.patch.dict(grito.VERSIONS, {name: spec}), self.assertRaisesRegex(ValueError, why):
            grito.check_score()

    def hits(self, at, field, value):
        hits = [list(hit) for hit in grito.VERSIONS["1-canon"]["rebotes"]]
        hits[at][field] = value
        return {"rebotes": [tuple(h) for h in hits]}

    def test_the_two_versions_are_valid(self):
        grito.check_score()
        self.assertEqual(len(grito.VERSIONS), 2)

    def test_a_repetition_that_does_not_fade_or_darken_is_refused(self):
        self.refused("más floja", **self.hits(1, 1, -8.0))
        self.refused("más floja", **self.hits(2, 2, 2000))

    def test_the_gaps_widen_the_sides_alternate_and_the_first_is_audible(self):
        self.refused("abriendo", **self.hits(2, 0, 2.9))
        self.refused("alternan", **self.hits(1, 5, -0.5))
        self.refused("primer rebote", **self.hits(0, 1, -3.0))
        self.refused("extremos", **self.hits(1, 5, 1.0))

    def test_the_count_of_bounces(self):
        self.refused("3 o 4", rebotes=grito.VERSIONS["1-canon"]["rebotes"][:2])
        self.refused("un solo rebote", "2-lejania", rebotes=grito.VERSIONS["1-canon"]["rebotes"])


class Files(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)

    def three(self, mix, dry, echo, frames=grito.FRAMES):
        return [write(self.dir / f"{i}.wav", v, frames) for i, v in enumerate((mix, dry, echo))]

    def test_the_stems_must_add_up_last_five_seconds_and_end_in_silence(self):
        self.assertEqual(grito.check_sum(*self.three({10: 5000}, {10: 3000}, {10: 2000})), 0)
        with self.assertRaisesRegex(SystemExit, "no suman"):
            grito.check_sum(*self.three({10: 5000}, {10: 3000}, {10: 1000}))
        with self.assertRaisesRegex(SystemExit, "no son silencio"):
            end = grito.FRAMES - 100
            grito.check_sum(*self.three({end: 5000}, {}, {end: 5000}))
        with self.assertRaisesRegex(SystemExit, "tienen que ser"):
            grito.check_sum(*self.three({}, {}, {}, grito.FRAMES - 1))

    def test_a_voice_that_already_screams_there_is_refused(self):
        grito.check_voice(write(self.dir / "v.wav", {grito.RATE * 41: 2_000_000}, grito.RATE * 51))
        with self.assertRaisesRegex(SystemExit, "la voz suena"):
            grito.check_voice(write(self.dir / "g.wav", {grito.RATE * 45: 2_000_000}, grito.RATE * 51))

    def test_another_recording_is_refused(self):
        path = write(self.dir / "r.wav", {}, 10)
        with self.assertRaisesRegex(SystemExit, "no es la grabación"):
            grito.check_file(path, "0" * 64, "la grabación")

    def test_a_foreign_file_at_any_depth_or_a_folder_in_the_repo_stop_it(self):
        out, banks = self.dir / "salida", self.dir / "bancos"
        (out / "pistas").mkdir(parents=True)
        foreign = out / "pistas" / "mi-toma-ajena.wav"
        foreign.write_text("x")
        with self.assertRaisesRegex(SystemExit, "pistas/mi-toma-ajena.wav"):
            grito.make(out, banks, redo=True)
        self.assertTrue(foreign.is_file())
        RUN(["git", "init", "-q", str(self.dir / "repo")], check=True)
        with mock.patch.object(grito.sonido, "REPO", self.dir / "repo"), self.assertRaisesRegex(SystemExit, "dentro del repo"):
            grito.make(self.dir / "repo" / "salida", banks)
        self.assertFalse(banks.exists())

    def test_its_own_outputs_are_the_ones_it_writes(self):
        out = self.dir / "salida"
        (out / "pistas").mkdir(parents=True)
        for name in grito.VERSIONS:
            (out / f"{name}.mp4").write_text("x")
            for track in grito.tracks_of(name):
                (out / "pistas" / f"{track}.wav").write_text("x")
        for file in ("medidas.json", "fuentes.json"):
            (out / "pistas" / file).write_text("x")
        grito.check_folder(out, redo=True)
        with self.assertRaisesRegex(SystemExit, "--rehacer"):
            grito.check_folder(out)


def scream():
    """Un grito de mentira: armónicos que suben, como en un grito de verdad, y aire."""
    import numpy as np
    t = np.arange(round(1.45 * grito.RATE)) / grito.RATE
    phase = 2 * np.pi * (300 * t + 40 * t ** 2)
    voice = sum(np.sin(n * phase) / (1 + n * 300 / 2000) for n in range(1, 7)) / 4
    air = np.random.default_rng(1).standard_normal(len(t)) * 0.1
    return 0.3 * (voice + air) * np.minimum(t / 0.05, 1) * np.exp(-2 * t)


def glide(seconds, start=0.0):
    """Un silbido de 1100 a 1300 Hz durante `seconds`, desde `start`, en los 5 s."""
    import numpy as np
    t = np.arange(round(seconds * grito.RATE)) / grito.RATE
    out = np.zeros(grito.FRAMES)
    a = round(start * grito.RATE)
    out[a:a + len(t)] = np.sin(2 * np.pi * (1100 * t + 100 * t ** 2 / seconds)) * np.minimum(1, np.minimum(t, t[-1] - t) / 0.02)
    return out


@unittest.skipUnless(NUMPY, "hacen falta numpy y scipy")
class Sound(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scream = scream()
        cls.done = {name: grito.render(cls.scream, name) for name in grito.VERSIONS}

    def test_both_versions_last_five_seconds_keep_the_scream_and_end_in_silence(self):
        import numpy as np
        for name, (dry, hits, room) in self.done.items():
            self.assertTrue(np.array_equal(dry[:len(self.scream), 0], self.scream), name)
            self.assertTrue(np.array_equal(dry[:, 0], dry[:, 1]), name)
            self.assertFalse(dry[len(self.scream):].any(), name)
            report = grito.measure(name, dry, hits, room)
            whole = dry + sum(hits) + room
            self.assertEqual(whole.shape, (240000, 2))
            self.assertEqual(report["ultimos_10_ms_pico"], 0.0)
            spec = grito.VERSIONS[name]
            for got, hit in zip(report["rebotes_db"], spec["rebotes"]):
                self.assertAlmostEqual(got, hit[1], delta=0.5)
            self.assertAlmostEqual(report["cola_db"], spec["cola_db"], delta=1.0)
            self.assertAlmostEqual(report["cola_db"], grito.db(room, dry), delta=0.06)
            bright = report["agudos_grito_y_rebotes_db"]
            self.assertEqual(len(bright), len(hits) + 1)
            self.assertTrue(all(b <= a - grito.DARKER_DB for a, b in zip(bright, bright[1:])), bright)

    def test_a_bounce_is_late_to_one_side_and_diffused(self):
        import numpy as np
        burst = np.random.default_rng(2).standard_normal(grito.RATE // 5) * 0.1
        plain = grito.bounce(burst, (1.0, -10, 3000, 0.0, 0.16, -0.5), 0)
        loud = np.flatnonzero(np.abs(plain[:, 0]) > np.abs(plain).max() * 0.2)
        self.assertAlmostEqual(loud[0] / grito.RATE, 1.0, delta=0.02)
        self.assertGreater((plain[:, 0] ** 2).sum(), 3 * (plain[:, 1] ** 2).sum())
        right = grito.bounce(burst, (1.0, -10, 3000, 0.0, 0.16, 0.5), 0)
        self.assertGreater((right[:, 1] ** 2).sum(), 3 * (right[:, 0] ** 2).sum())
        blurred = grito.bounce(burst, (1.0, -10, 3000, 0.75, 0.16, -0.5), 0)
        later = slice(round(1.3 * grito.RATE), round(1.36 * grito.RATE))
        self.assertGreater((blurred[later] ** 2).sum(), 10 * (plain[later] ** 2).sum())

    def test_the_send_loses_its_gliding_tones_and_keeps_its_colour(self):
        import numpy as np
        air = np.random.default_rng(3).standard_normal(grito.FRAMES) * 0.05
        whistle = air + 0.3 * glide(2.0, 0.5)
        flat = grito.unpitched(whistle)
        self.assertTrue(grito.sliding(np.stack([whistle, whistle], 1)))
        self.assertEqual(grito.sliding(np.stack([flat, flat], 1)), [])
        self.assertAlmostEqual(grito.bright_db(np.stack([flat, flat], 1)), grito.bright_db(np.stack([whistle, whistle], 1)), delta=1.0)

    def refused(self, why, dry=None, hits=None, room=None, name="1-canon"):
        mine = self.done[name]
        with self.assertRaisesRegex(SystemExit, why):
            grito.measure(name, mine[0] if dry is None else dry, mine[1] if hits is None else hits, mine[2] if room is None else room)

    def test_what_the_measures_refuse(self):
        import numpy as np
        dry, hits, room = self.done["1-canon"]
        self.refused("el primer rebote queda", hits=[hits[0] * 3, *hits[1:]])
        self.refused("no bajan en orden", hits=[hits[0], hits[2], hits[1]])
        self.refused("más oscuro", hits=[hits[0], hits[0] * 0.5, hits[2]])
        self.refused("más oscuro", name="2-lejania", hits=[self.done["2-lejania"][0] * 10 ** (-13 / 20)])
        late = room.copy()
        late[-10:] = 0.01
        self.refused("no acaba en silencio", room=late)
        self.refused("sumar a mono", room=room + np.stack([dry[:, 0], -dry[:, 0]], 1))
        self.refused("rebote lejano se pierde", room=self.done["2-lejania"][2] * 40, name="2-lejania")
        grows = np.zeros(grito.FRAMES)
        a, b = round(3.4 * grito.RATE), round(4.98 * grito.RATE)
        grows[a:b] = np.sin(2 * np.pi * 300 * np.arange(b - a) / grito.RATE) * np.linspace(0.005, 0.05, b - a)
        with mock.patch.object(grito, "sliding", return_value=[]):
            self.refused("no cae", room=room + grows[:, None])

    def test_an_echo_whose_tone_glides_longer_than_the_screams_is_refused(self):
        room = self.done["1-canon"][2] + 0.01 * glide(2.5, 1.0)[:, None]
        self.refused("tono que se desliza", room=room)

    def test_the_limit_is_the_screams_longest_also_among_the_gull_tones(self):
        def tones(seconds, hz):
            return {"dura_s": seconds, "hz": hz, "desliza": True}
        own = [tones(0.7, [500, 600]), tones(0.4, [1100, 1200])]
        for echo in ([tones(0.8, [500, 600])], [tones(0.5, [1100, 1200])]):
            with mock.patch.object(grito, "sliding", side_effect=[echo, own]):
                self.refused("tono que se desliza")
        with mock.patch.object(grito, "sliding", side_effect=[[tones(0.6, [500, 600]), tones(0.4, [1100, 1200])], own]):
            self.assertEqual(grito.measure("1-canon", *self.done["1-canon"])["tonos_que_se_deslizan"]["todo"]["eco"]["dura_s"], 0.6)

    def test_a_version_that_does_not_fit_in_five_seconds_is_refused(self):
        with self.assertRaisesRegex(SystemExit, "se sale de los 5 s"):
            grito.bounce(self.scream, (3.8, -10, 1000, 0.5, 0.1, 0.3), 0)


@unittest.skipUnless(NUMPY and shutil.which("ffmpeg"), "hacen falta numpy, scipy y ffmpeg")
class Made(unittest.TestCase):
    """`inside` una vez, con un grito y una voz de mentira, y `make` entero con eso en el sitio de la imagen."""

    @classmethod
    def setUpClass(cls):
        import numpy as np
        from scipy.io import wavfile
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name)
        cls.built = cls.root / "dentro"
        cls.built.mkdir()
        cls.recording, cls.voice, cls.picture = cls.root / "grito.wav", cls.root / "voz-del-video.wav", cls.root / "dibujo.png"
        wavfile.write(cls.recording, grito.RATE, np.stack([scream()] * 2, 1))
        t = np.arange(51 * grito.RATE) / grito.RATE
        said = 0.1 * np.sin(2 * np.pi * 220 * t) * (((t >= 30) & (t < 41.8)) | (t >= 49.5))
        cls.write_voice(cls.voice, said)
        shutil.copyfile(cls.recording, cls.built / f"{grito.SOURCE}.wav")
        grito.arreglos.ffmpeg("-i", cls.voice, "-af", "atrim=41:51,asetpts=PTS-STARTPTS", "-c:a", "pcm_s24le", cls.built / "voz.wav")
        grito.inside(cls.built)
        grito.arreglos.ffmpeg("-f", "lavfi", "-i", "color=c=gray:s=64x36", "-frames:v", 1, cls.picture)

    @staticmethod
    def write_voice(path, mono):
        import numpy as np
        grito.arreglos.ffmpeg("-f", "f64le", "-ar", grito.RATE, "-ac", 1, "-i", Made.raw(path, mono), "-ac", 2, "-af", "pan=stereo|c0=c0|c1=c0", "-c:a", "pcm_s24le", path)

    @staticmethod
    def raw(path, mono):
        raw = path.with_suffix(".raw")
        raw.write_bytes(mono.astype("<f8").tobytes())
        return raw

    def load(self, name):
        return grito.sonido.load(self.built / name)[1]

    def test_inside_puts_the_scream_at_44_over_the_voice_and_only_changes_its_gain(self):
        import numpy as np
        voice, at, mono = self.load("voz.wav"), 3 * grito.RATE, scream()
        reports = json.loads((self.built / "medidas.json").read_text())
        for name in grito.VERSIONS:
            mix, dry, echo = (self.load(f"{name}-{kind}.f64.wav") for kind in grito.SOUNDS)
            gain = 10 ** (reports[name]["grito_ganancia_db"] / 20)
            np.testing.assert_allclose(dry[:len(mono), 0], mono * gain, rtol=2e-3, atol=1e-7)
            np.testing.assert_allclose(mix, dry + echo, atol=1e-9)
            over = self.load(f"{name}-sobre-voz.f64.wav")
            self.assertEqual(over.shape, (10 * grito.RATE, 2))
            expected = voice.copy()
            expected[at:at + grito.FRAMES] += mix
            np.testing.assert_allclose(over, expected, atol=1e-9)
        size = len(mono) // grito.apertura.BLOCK * grito.apertura.BLOCK
        back = voice[round(8.5 * grito.RATE):]
        over_voice = grito.loudness(dry[:size]) - grito.loudness(back[:len(back) // grito.apertura.BLOCK * grito.apertura.BLOCK])
        self.assertAlmostEqual(over_voice, grito.OVER_VOICE_LU, delta=0.05)

    def test_inside_refuses_a_peak_over_the_limit(self):
        folder = Path(tempfile.mkdtemp(dir=self.root))
        shutil.copyfile(self.recording, folder / f"{grito.SOURCE}.wav")
        grito.arreglos.ffmpeg("-i", self.built / "voz.wav", "-af", "volume=24dB", "-c:a", "pcm_f32le", folder / "voz.wav")
        with self.assertRaisesRegex(SystemExit, "pico de"):
            grito.inside(folder)

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(dir=self.root))
        self.out, self.calls = self.dir / "salida", []
        self.catalogue = copy.deepcopy(grito.procedencia.load())
        self.catalogue["fuentes"][grito.SOURCE].update(archivo=str(self.recording), sha256=grito.procedencia.file_hash(self.recording))
        self.patch(grito.procedencia, "load", lambda *a, **k: self.catalogue)
        self.patch(grito, "VOICE", self.voice)
        self.patch(grito, "VOICE_SHA256", grito.procedencia.file_hash(self.voice))
        self.patch(grito, "PICTURE", self.picture)
        self.patch(subprocess, "run", self.podman)
        self.patch(grito, "video", lambda name, wav, folder, mp4: shutil.copyfile(wav, mp4))      # el MP4 de verdad, en su test
        self.tamper = lambda work: None

    def patch(self, where, name, value):
        patcher = mock.patch.object(where, name, value)
        patcher.start()
        self.addCleanup(patcher.stop)

    def podman(self, command, *args, **kwargs):
        if str(command[0]) != "podman":
            return RUN(command, *args, **kwargs)
        self.calls.append(command)
        work = Path(command[-1])
        for file in (*self.built.glob("*.f64.wav"), self.built / "medidas.json"):
            shutil.copyfile(file, work / file.name)
        self.tamper(work)
        return subprocess.CompletedProcess(command, 0)

    def make(self, **kwargs):
        (self.dir / "bancos" / "trabajo").mkdir(parents=True, exist_ok=True)
        return grito.make(self.out, self.dir / "bancos", **kwargs)

    def refused(self, why, **kwargs):
        with self.assertRaisesRegex(SystemExit, why):
            self.make(**kwargs)
        self.assertFalse((self.out / "pistas" / "medidas.json").exists())

    def test_make_writes_exactly_its_outputs_and_declares_the_recording(self):
        reports = self.make()
        written = {str(p.relative_to(self.out)) for p in self.out.rglob("*")}
        self.assertEqual(written, grito.sonidos_tribu.outputs({n: grito.tracks_of(n) for n in grito.VERSIONS}))
        card = json.loads((self.out / "pistas" / "fuentes.json").read_text())
        self.assertEqual(card["piezas"]["1-canon-eco"]["fuentes"], [grito.SOURCE])
        self.assertLessEqual(max(reports["1-canon"]["mp4_se_aparta_db"].values()), grito.MP4_DB)
        self.assertEqual(self.calls[0][self.calls[0].index("--network") + 1], "none")
        self.make(redo=True)

    def test_make_checks_the_fingerprints_of_the_recording_and_the_voice(self):
        with mock.patch.dict(self.catalogue["fuentes"][grito.SOURCE], sha256="0" * 64):
            self.refused("no es la grabación")
        with mock.patch.object(grito, "VOICE_SHA256", "0" * 64):
            self.refused("no es la voz")
        self.assertEqual(self.calls, [])

    def test_make_refuses_a_voice_that_sounds_where_the_scream_goes(self):
        import numpy as np
        loud = self.dir / "gritona.wav"
        self.write_voice(loud, 0.1 * np.ones(51 * grito.RATE))
        with mock.patch.object(grito, "VOICE", loud), mock.patch.object(grito, "VOICE_SHA256", grito.procedencia.file_hash(loud)):
            self.refused("la voz suena")

    def test_make_refuses_stems_that_do_not_add_up(self):
        def halve(work):
            from scipy.io import wavfile
            rate, x = wavfile.read(work / "1-canon-grito.f64.wav")
            wavfile.write(work / "1-canon-grito.f64.wav", rate, x * 0.5)
        self.tamper = halve
        self.refused("no suman")

    def test_make_refuses_an_mp4_without_the_voice_the_scream_or_their_place(self):
        import numpy as np
        voice, mix = self.load("voz.wav"), self.load("1-canon-mezcla.f64.wav")
        silent, early = np.zeros_like(voice), voice.copy()
        silent[3 * grito.RATE:8 * grito.RATE] = mix
        early[:grito.FRAMES] += mix
        for what, sound in (("la voz", silent), ("el grito", voice), ("el grito", early)):
            def video(name, over, work, mp4, sound=sound):
                from scipy.io import wavfile
                wavfile.write(mp4.with_suffix(".wav"), grito.RATE, sound.astype("float32"))
                mp4.with_suffix(".wav").replace(mp4)
            with mock.patch.object(grito, "video", video):
                self.refused(f"no lleva {what}")

    def test_make_refuses_an_mp4_that_peaks_over_the_limit(self):
        real = grito.sonido.loudness
        with mock.patch.object(grito.sonido, "loudness", lambda p: {**real(p), "pico": 0.0} if Path(p).suffix == ".mp4" else real(p)):
            self.refused("el pico, como mucho")

    def test_make_looks_at_the_folder_again_before_replacing_it(self):
        foreign = self.out / "llegado-despues.txt"

        def video(name, wav, work, mp4):
            shutil.copyfile(wav, mp4)
            self.out.mkdir(exist_ok=True)
            foreign.write_text("x")
        with mock.patch.object(grito, "video", video):
            self.refused("llegado-despues")
        self.assertTrue(foreign.is_file())


@unittest.skipUnless(NUMPY and shutil.which("ffmpeg") and FONTS, "sin numpy, scipy, ffmpeg o letra")
class Video(unittest.TestCase):
    def test_the_mp4_of_the_real_video_carries_voice_and_scream_for_ten_seconds(self):
        import numpy as np
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            t = np.arange(10 * grito.RATE) / grito.RATE
            voice = 0.1 * np.sin(2 * np.pi * 220 * t) * (t >= 8.5)
            mix = 0.1 * np.sin(2 * np.pi * 500 * t[:grito.FRAMES]) * (t[:grito.FRAMES] < 2)
            over = voice.copy()
            over[3 * grito.RATE:8 * grito.RATE] += mix
            for name, x in (("voz", voice), ("mezcla", mix), ("sobre", over)):
                Made.write_voice(folder / f"{name}.wav", x)
            picture = folder / "dibujo.png"
            grito.arreglos.ffmpeg("-f", "lavfi", "-i", "color=c=gray:s=64x36", "-frames:v", 1, picture)
            with mock.patch.object(grito, "PICTURE", picture), mock.patch.object(grito.eco, "FONT", FONTS[0]):
                grito.video("1-canon", folder / "sobre.wav", folder, folder / "v.mp4")
            grito.check_mp4(folder / "v.mp4", folder / "voz.wav", folder / "mezcla.wav")
            self.assertAlmostEqual(grito.sonido.seconds_of(folder / "v.mp4"), 10, delta=0.1)


if __name__ == "__main__":
    unittest.main()
