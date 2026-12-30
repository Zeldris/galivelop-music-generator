import contextlib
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
import intro_faro  # noqa: E402

NUMPY = bool(importlib.util.find_spec("numpy") and importlib.util.find_spec("scipy"))
FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
GIT = bool(shutil.which("git"))     # la puerta de «fuera del repo» lo usa; la imagen del taller no lo trae
RATE, SIZE = intro_faro.RATE, intro_faro.SIZE


def write(path, x=None):
    """Un WAV de 24 bits y 48 kHz; sin `x`, silencio del largo del vídeo."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if x is None:
        data = bytes(SIZE * 6)
    else:
        import numpy as np
        data = (np.clip(x, -1, 1) * (2 ** 31 - 256)).astype("<i4").reshape(-1, 1).view(np.uint8)[:, 1:].tobytes()
    with wave.open(str(path), "wb") as f:
        f.setnchannels(2)
        f.setsampwidth(3)
        f.setframerate(RATE)
        f.writeframes(data)


def signals():
    """(pistas del agua, músicas) inventadas: mar flojo, un golpe de ruido en cada letra, una ola que crece; un tono por nota."""
    import numpy as np
    rng, t = np.random.default_rng(1), np.arange(SIZE) / RATE
    noise = lambda level: rng.standard_normal((SIZE, 2)) * level          # noqa: E731
    span = lambda a, b: ((t >= a) & (t < b))[:, None]                     # noqa: E731
    water = {"mar": noise(0.004), "letras": sum(noise(0.05) * span(at, at + 0.3) for _, at in intro_faro.LETTERS),
             "ola": noise(0.02) * np.interp(t, (0, 15, 19, 20.5, SIZE / RATE), (0, 0, 1, 1, 0.3))[:, None]}
    water["agua"] = water["mar"] + water["letras"] + water["ola"]
    musics = {}
    for name in intro_faro.NAMES:
        x = 0.03 * np.sin(2 * np.pi * 110 * t)[:, None] * span(0, 6)
        for (_, at), pitch in zip(intro_faro.LETTERS, intro_faro.pitches(name)):
            x = x + 0.07 * np.sin(2 * np.pi * 440 * 2 ** ((pitch - 69) / 12) * t)[:, None] * span(at, at + 0.7)
        x = x + 0.12 * np.sin(2 * np.pi * 523 * t)[:, None] * span(12.7, 19) + 0.02 * np.sin(2 * np.pi * 392 * t)[:, None] * span(19, 22)
        musics[name] = np.repeat(x, 2, 1) if x.shape[1] == 1 else x
    return water, musics


def inputs(folder, made=None):
    """Las carpetas del agua y de la música con sus fichas, como las dejan sus módulos."""
    water, musics = made or ({}, {})
    agua, musica = Path(folder) / "agua" / "pistas", Path(folder) / "musica"
    for stem in (*intro_faro.STEMS, "agua"):
        write(agua / f"{stem}.wav", water.get(stem))
    for name in intro_faro.NAMES:
        write(musica / f"{name}.wav", musics.get(name))
    stamp = intro_faro.procedencia.file_hash
    (agua / "medidas.json").write_text(json.dumps({"que": intro_faro.intro_agua.WHAT,
                                                  "roturas": [{"letra": n, "marca": m} for n, m in intro_faro.LETTERS]}))
    (agua / "fuentes.json").write_text(json.dumps({"piezas": {s: {"sha256": stamp(agua / f"{s}.wav"), "fuentes": ["mar-rocas"]}
                                                              for s in (*intro_faro.STEMS, "agua")}}))
    (musica / "medidas.json").write_text(json.dumps({"candidatas": {n: {"sha256": stamp(musica / f"{n}.wav"), "fuentes": [bank]}
                                                                    for n, bank in zip(intro_faro.NAMES, ("vsco2", "salamander"))}}))
    return Path(folder) / "agua", musica


class Inputs(unittest.TestCase):
    @unittest.skipUnless(GIT, "sin git")
    def test_a_stamp_that_does_not_match_stops_with_the_file_and_the_reason(self):
        with tempfile.TemporaryDirectory() as folder:
            agua, musica = inputs(folder)
            self.assertEqual(intro_faro.inputs(agua, musica)[2], [])
            for path in (musica / "2-piano.wav", agua / "pistas" / "letras.wav"):
                before = path.read_bytes()
                path.write_bytes(before[:-1] + b"\x01")
                self.assertEqual(intro_faro.inputs(agua, musica)[2], [f"{path}: la huella no es la de su ficha"])
                with mock.patch.object(intro_faro, "video_problems", return_value=[]), self.assertRaisesRegex(SystemExit, "la huella no es"):
                    intro_faro.make(Path(folder) / "salida", water=agua, music=musica, video=path)
                path.write_bytes(before)

    def test_water_of_another_module_or_with_other_marks_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            agua, musica = inputs(folder)
            (agua / "pistas" / "medidas.json").write_text(json.dumps({"que": "otra", "roturas": []}))
            said = "; ".join(intro_faro.inputs(agua, musica)[2])
            self.assertRegex(said, "no es la ficha del agua")
            self.assertRegex(said, "no caen en las marcas")


@unittest.skipUnless(GIT, "sin git")
class Folder(unittest.TestCase):
    def test_only_an_own_folder_is_replaced_and_only_with_redo(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "mezcla"
            intro_faro.check_folder(out)
            (out / "pistas").mkdir(parents=True)
            (out / "1-orquesta.mp4").write_bytes(b"x")
            with self.assertRaisesRegex(SystemExit, "no son de intro_faro.py: pistas/medidas.json"):
                intro_faro.check_folder(out, redo=True)          # sin su ficha no es suya
            (out / "pistas" / "medidas.json").write_text(json.dumps({"que": intro_faro.WHAT}))
            intro_faro.check_folder(out, redo=True)
            with self.assertRaisesRegex(SystemExit, "--rehacer"):
                intro_faro.check_folder(out)
            (out / "foto.jpg").write_bytes(b"ajeno")
            with self.assertRaisesRegex(SystemExit, "no son de intro_faro.py: foto.jpg"):
                intro_faro.make(out, redo=True)
            self.assertEqual((out / "foto.jpg").read_bytes(), b"ajeno")


@unittest.skipUnless(NUMPY, "sin numpy y scipy")
class Signal(unittest.TestCase):
    def test_water_that_peaks_gives_way_in_volume_and_the_duck_stays_in_its_limit(self):
        water, musics = signals()
        W = water["agua"]
        W[round(7.82 * RATE)] = 0.9
        gw, gains = intro_faro.solve(W, musics)
        for name, (gm, depth) in gains.items():
            mix = W * 10 ** (gw / 20) + musics[name] * intro_faro.ducking(depth)[:, None] * 10 ** (gm / 20)
            self.assertLessEqual(depth, intro_faro.DUCK_MAX_DB)
            self.assertLessEqual(intro_faro.true_peak(mix), intro_faro.CEILING + 0.01)
            self.assertLess(intro_faro.loudness(mix), intro_faro.LUFS - 1)


@unittest.skipUnless(NUMPY and FFMPEG and GIT, "sin numpy, scipy, ffmpeg y git")
class Made(unittest.TestCase):
    """`make` de punta a punta, con la señal que iría en la imagen corriendo aquí."""

    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        folder = Path(cls.folder.name)
        cls.water, cls.musics = signals()
        agua, musica = inputs(folder, (cls.water, cls.musics))
        cls.video, cls.out = folder / "intro.mp4", folder / "mezcla"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=64x36:r=24", "-frames:v", "539", "-pix_fmt", "yuv420p", cls.video],
                       check=True)
        with mock.patch.object(intro_faro, "run_inside", intro_faro.inside), contextlib.redirect_stdout(None):
            cls.card = intro_faro.make(cls.out, water=agua, music=musica, video=cls.video)
        cls.got = {t: intro_faro.read(cls.out / "pistas" / f"{t}.wav") for t in intro_faro.TRACKS}

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_the_root_has_only_the_two_videos_with_the_same_picture_and_audio(self):
        self.assertEqual(sorted(p.name for p in self.out.iterdir()), ["1-orquesta.mp4", "2-piano.mp4", "pistas"])
        for name in intro_faro.NAMES:
            mp4 = self.out / f"{name}.mp4"
            self.assertEqual(intro_faro.video_md5(mp4), intro_faro.video_md5(self.video))
            self.assertEqual(intro_faro.stream(mp4, "nb_frames"), "539")
            self.assertLessEqual(intro_faro.sonido.loudness(mp4)["pico"], intro_faro.PEAK)

    def test_every_track_has_the_samples_of_the_video_and_starts_and_ends_at_zero(self):
        for track, x in self.got.items():
            with self.subTest(track):
                self.assertEqual(intro_faro.intro_musica.frames_of(self.out / "pistas" / f"{track}.wav"), (1078000, 48000, 2, 24))
                self.assertLess(abs(x[[0, -1]]).max(), 1e-5)

    def test_the_loudness_reaches_the_target_when_the_peak_fits(self):
        for name, got in self.card["candidatas"].items():
            with self.subTest(name):
                self.assertEqual(got["cedido_db"], 0.0)
                self.assertAlmostEqual(intro_faro.sonido.loudness(self.out / "pistas" / f"{name}.wav")["lufs"], -18, delta=0.3)

    def test_the_water_is_the_same_in_both(self):
        for name in intro_faro.NAMES:
            with self.subTest(name):
                self.assertLess(abs(self.got[name] - self.got[f"{name}-musica"] - self.got["agua"]).max(), 4 / 2 ** 23)

    def test_without_a_limiter_water_and_music_only_change_by_the_written_gains(self):
        def same(made, source):
            faded = intro_faro.gorhorn.faded(source, intro_faro.RISE_S, intro_faro.FALL_S)
            self.assertLess(abs(made - faded).max(), 1e-5)

        water_gain = 10 ** (self.card["ganancia_agua_db"] / 20)
        same(self.got["agua"] / water_gain, self.water["agua"])
        for name in intro_faro.NAMES:
            got = self.card["candidatas"][name]
            gain = intro_faro.ducking(got["agachado_db"])[:, None] * 10 ** (got["ganancia_musica_db"] / 20)
            same(self.got[f"{name}-musica"] / gain, self.musics[name])

    def test_each_break_is_over_the_ducked_music_and_the_card_says_so(self):
        for name in intro_faro.NAMES:
            got = self.card["candidatas"][name]
            self.assertGreater(got["agachado_db"], 0)
            water, music = intro_faro.banded(self.got["agua"]), intro_faro.banded(self.got[f"{name}-musica"])
            for (letter, at), said in zip(intro_faro.LETTERS, got["roturas"]):
                with self.subTest(name=name, letter=letter, at=at):
                    over = intro_faro.db(intro_faro.part(water, at, at + 0.25)) - intro_faro.db(intro_faro.part(music, at, at + 0.25))
                    self.assertGreater(over, 0)
                    self.assertAlmostEqual(over, said["agua_sobre_musica_db"], delta=0.2)
            for key in ("lufs", "pico", "lra", "perdida_en_mono_db", "bandas", "bajo_150_hz", "cedido_db"):
                self.assertIn(key, got)
        self.assertRegex(self.card["creditos"], "Salamander")
        self.assertRegex((self.out / "pistas" / "licencia.txt").read_text(), "Crédito obligatorio: Salamander")


if __name__ == "__main__":
    unittest.main()
