import contextlib
import functools
import importlib.util
import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))     # para correrlo también desde la raíz
import tonos  # noqa: E402

RATE = 48000
REJECTED = Path.home() / ".local/share/galivelop-audio/escuchas/tarkor-apertura-tormenta/tormenta.wav"


@functools.lru_cache(maxsize=1)
def wind():
    """4 s de viento ancho inventado, en estéreo, con su cuerpo entre 200 y 900 Hz."""
    import numpy as np
    from scipy.signal import butter, sosfilt
    x = np.random.default_rng(2).standard_normal((4 * RATE, 2))
    x = sosfilt(butter(1, 200, "low", fs=RATE, output="sos"), x, axis=0) + 0.05 * sosfilt(butter(1, (200, 900), "band", fs=RATE, output="sos"), x, axis=0)
    return x * (0.1 / x.std())


def with_tone(hz, seconds, level=0.08, to=None):
    """El viento con un tono desde el segundo 1, de `hz` a `to`."""
    import numpy as np
    t = np.arange(round(seconds * RATE)) / RATE
    x = wind().copy()
    x[RATE:RATE + len(t)] += level * (np.sin(2 * np.pi * (hz * t + ((to or hz) - hz) * t ** 2 / (2 * seconds))) * np.hanning(len(t)) ** 0.25)[:, None]
    return x


@unittest.skipUnless(importlib.util.find_spec("numpy") and importlib.util.find_spec("scipy"), "sin numpy y scipy")
class Tones(unittest.TestCase):
    def test_wide_wind_white_noise_and_silence_have_none(self):
        import numpy as np
        self.assertEqual(tonos.find(wind(), RATE), [])
        self.assertEqual(tonos.find(np.random.default_rng(1).standard_normal(4 * RATE), RATE), [])
        self.assertEqual(tonos.find(np.zeros((RATE, 2)), RATE), [])
        self.assertEqual(tonos.find(wind()[:100], RATE), [])

    def test_a_held_tone_is_found_with_its_seconds_and_hz(self):
        found = tonos.find(with_tone(1200, 1.0), RATE)
        self.assertEqual(len(found), 1, found)
        self.assertAlmostEqual(found[0]["segundos"][0], 1.0, delta=0.1)
        self.assertAlmostEqual(found[0]["segundos"][1], 2.0, delta=0.1)
        self.assertTrue(all(abs(hz - 1200) < 20 for hz in found[0]["hz"]), found)
        self.assertFalse(found[0]["desliza"])

    def test_a_tone_that_slides_like_a_gull_is_one_tone_and_worse(self):
        found = tonos.find(with_tone(1000, 1.0, to=1750), RATE)
        self.assertEqual((len(found), found[0]["desliza"]), (1, True), found)
        self.assertLess(found[0]["hz"][0], 1100)
        self.assertGreater(found[0]["hz"][1], 1650)
        self.assertEqual(tonos.summary(found)["se_deslizan"], 1)

    def test_a_tone_in_one_channel_only_is_found_too(self):
        x = with_tone(2500, 0.8)
        x[:, 0] = wind()[:, 0]
        self.assertEqual(len(tonos.find(x, RATE)), 1)

    def test_a_short_a_low_and_an_inaudible_tone_do_not_count(self):
        import numpy as np
        self.assertEqual(tonos.find(with_tone(1200, 0.08), RATE), [])
        self.assertEqual(tonos.find(with_tone(250, 1.0, level=0.1), RATE), [])
        quiet = np.zeros((2 * RATE, 1))
        quiet[:RATE // 2, 0] = wind()[:RATE // 2, 0]
        quiet[RATE:, 0] = 1e-6 * np.sin(2 * np.pi * 1200 * np.arange(RATE) / RATE)
        self.assertEqual(tonos.find(quiet, RATE), [])

    def test_the_command_says_each_tone_and_exits_in_1_only_if_there_is_one(self):
        import numpy as np
        from scipy.io import wavfile
        with tempfile.TemporaryDirectory() as folder:
            for name, x, code, text in (("silba", with_tone(1000, 1.0, to=1750), 1, r"Hz, .* se desliza\n1 tonos, 1 se deslizan"), ("viento", wind(), 0, "^Sin tonos.\n$")):
                path = Path(folder) / f"{name}.wav"
                wavfile.write(path, RATE, np.round(x * 32767).astype(np.int16))
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    self.assertEqual(tonos.main([str(path)]), code)
                self.assertRegex(out.getvalue(), text)

    @unittest.skipUnless(REJECTED.is_file(), "la tormenta rechazada solo está en el disco de la persona")
    def test_the_storm_that_sounded_like_gulls_is_refused(self):
        found = tonos.summary(tonos.find(*tonos.read(REJECTED)))
        self.assertGreater(found["cuantos"], 30)
        self.assertGreater(found["se_deslizan"], 3)


if __name__ == "__main__":
    unittest.main()
