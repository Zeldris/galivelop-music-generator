import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))     # para correrlo también desde la raíz
import faro_trailer as faro  # noqa: E402
import sonido  # noqa: E402


class Music(unittest.TestCase):
    def test_every_hit_is_written_on_its_mark_and_nothing_in_the_silence(self):
        self.assertEqual(len(faro.CANDIDATES), 2)
        for name, c in faro.CANDIDATES.items():
            with self.subTest(name):
                faro.check_music(c)
                times = [t for _, t, _, _ in c["golpes"] + c["golpes_final"]]
                for mark in faro.HITS:
                    self.assertIn(mark, times)
                    self.assertAlmostEqual(mark / faro.BEAT, round(mark / faro.BEAT), places=6)

    def test_what_breaks_the_request_is_refused(self):
        c = faro.CANDIDATES["faro-1"]
        for change, why in (({"golpes": c["golpes"] + [("mano", 13.5, 0, 0)]}, "silencio"),
                            ({"golpes_final": c["golpes_final"] + [("mano", 14.0, 0, 0)]}, "antes de tiempo"),
                            ({"golpes": [h for h in c["golpes"] if h[1] != 9.6]}, "sin golpe"),
                            ({"golpes": c["golpes"] + [("mano", 2.0, 0, 0)]}, "antes del primero")):
            with self.subTest(why), self.assertRaisesRegex(ValueError, why):
                faro.check_music({**c, **change})

    def test_measures_out_of_the_request_are_refused(self):
        good = {"ataques_s": {"4.8": 4.81}, "pico_en_el_silencio": 0.0, "nivel_por_golpe_db": {"4.8": -3, "12.0": 0.0}}
        faro.check_measured("x", good)
        for change, why in (({"ataques_s": {"4.8": 4.84}}, "fuera de su marca"), ({"pico_en_el_silencio": 1e-4}, "silencio"),
                            ({"nivel_por_golpe_db": {"14.4": 0.5}}, "más fuerte")):
            with self.subTest(why), self.assertRaisesRegex(SystemExit, why):
                faro.check_measured("x", {**good, **change})

    def test_the_sheet_returns_the_fingerprint_and_the_pulse(self):
        with tempfile.TemporaryDirectory() as folder:
            wav = Path(folder) / "faro-1.wav"
            wav.write_bytes(b"x")
            sheet = faro.sheet(wav, "faro-1", ["vcsl"])
        self.assertEqual((sheet["huella_marcas"], sheet["pulsos_por_minuto"], sheet["primer_pulso_s"], sheet["segundos"]), ("f9073867", 100, 0.0, 18.0))
        self.assertEqual([m["segundo"] for m in sheet["marcas"]], [0.0, 4.8, 7.2, 9.6, 10.8, 12.0, 13.2, 14.4])

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe") and shutil.which("fc-match"), "sin ffmpeg o fc-match")
    def test_the_guide_video_lasts_the_piece(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            with wave.open(str(folder / "faro-1.wav"), "wb") as f:
                f.setnchannels(2)
                f.setsampwidth(3)
                f.setframerate(faro.RATE)
                f.writeframes(bytes(6 * round(faro.SECONDS * faro.RATE)))
            faro.video(1, folder / "faro-1.wav", folder / "faro-1.mp4", folder)
            probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type", "-of", "json", folder / "faro-1.mp4"],
                                   capture_output=True, text=True, check=True)
        got = json.loads(probe.stdout)
        self.assertAlmostEqual(float(got["format"]["duration"]), 18, delta=.1)
        self.assertEqual(sorted(s["codec_type"] for s in got["streams"]), ["audio", "video"])


@unittest.skipUnless(importlib.util.find_spec("numpy") and importlib.util.find_spec("scipy"), "sin numpy y scipy")
class Signal(unittest.TestCase):
    """Con tomas inventadas (un golpe de ruido que se apaga): sin los bancos, que no están en el CI."""

    def test_the_rendered_hits_fall_on_their_marks_with_real_silence_and_18_s(self):
        import numpy as np
        from scipy.io import wavfile
        rng = np.random.default_rng(1)
        t = np.arange(44100 * 2) / 44100          # a 44,1 kHz, como algunos bancos
        noise = (rng.standard_normal((len(t), 2)) * np.exp(-t * 6)[:, None] * 0.2).astype(np.float32)
        noise[:441] = 0                           # una toma no empieza en su ataque
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "golpe.wav"
            wavfile.write(path, 44100, noise)
            files, hall = dict.fromkeys(faro.DRUMS, [path]), sonido.room()
            c = faro.CANDIDATES["faro-2"]
            drums = faro.strokes(files, [h for h in c["golpes"] if h[0] != "redoble"], hall)
            final = faro.strokes(files, c["golpes_final"], hall)
        size = round(faro.SECONDS * faro.RATE)
        hum = np.tile(0.01 * np.sin(2 * np.pi * 55 * np.arange(size) / faro.RATE)[:, None], 2)      # un fondo grave, como el de verdad
        mix, stems = faro.assemble({"golpes": drums, "final_golpes": final, "lecho": hum, "notas": hum, "final_notas": hum}, -24, -6)
        got = faro.measure(mix)
        self.assertEqual(got["segundos"], 18.0)
        for mark, at in got["ataques_s"].items():
            self.assertAlmostEqual(at, float(mark), delta=faro.TOLERANCE, msg=mark)
        self.assertFalse(mix[round(13.2 * faro.RATE):round(14.395 * faro.RATE)].any())
        self.assertTrue(mix[round(13.0 * faro.RATE):round(13.1 * faro.RATE)].any())
        self.assertLess(np.abs(mix[-1]).max(), 1e-9)
        np.testing.assert_allclose(sum(stems.values()), mix)
        faro.check_measured("x", got)


if __name__ == "__main__":
    unittest.main()
