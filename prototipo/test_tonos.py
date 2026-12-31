import contextlib
import functools
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))     # para correrlo también desde la raíz
import correr_tests  # noqa: E402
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

    def test_a_fast_slide_and_a_row_of_gulls_are_not_broken_into_pieces(self):
        import numpy as np
        for seconds in (0.3, 0.25, 0.2):
            found = tonos.find(with_tone(1000, seconds, to=1750), RATE)
            self.assertEqual((len(found), found and found[0]["desliza"]), (1, True), (seconds, found))
            self.assertLess(found[0]["hz"][0], 1150)
            self.assertGreater(found[0]["hz"][1], 1600)
        for seconds in (0.2, 0.15):                              # lo que tarda en subir de 1000 a 1900 Hz, y en bajar
            t = np.arange(round(8 * 2 * seconds * RATE)) / RATE
            hz = 1000 + 900 * (1 - np.abs(1 - t / seconds % 2))
            x = 0.1 * wind()
            x[RATE // 2:RATE // 2 + len(t)] += 0.05 * np.sin(2 * np.pi * np.cumsum(hz) / RATE)[:len(x) - RATE // 2, None]
            found = tonos.find(x, RATE)
            self.assertGreater(sum(tone["dura_s"] for tone in found if tone["desliza"]), 0.8 * t[-1], (seconds, found))

    def test_a_quiet_whistle_is_found_after_a_huge_beginning(self):
        import numpy as np
        x = wind() * 10 ** (-70 / 20)
        x[:RATE] = wind()[:RATE] * 5
        t = np.arange(RATE) / RATE
        x[2 * RATE:3 * RATE] += 10 ** (-82 / 20) * np.sqrt(2) * np.sin(2 * np.pi * 1500 * t)[:, None]
        found = tonos.find(x, RATE)
        self.assertEqual(len(found), 1, found)
        self.assertAlmostEqual(found[0]["segundos"][0], 2.0, delta=0.1)

    def test_a_tone_at_the_very_beginning_and_at_the_very_end_is_found(self):
        import numpy as np
        tone = 0.08 * np.sin(2 * np.pi * 1200 * np.arange(round(0.3 * RATE)) / RATE)[:, None]
        for start, seconds in ((0, (0.0, 0.3)), (len(wind()) - len(tone), (3.7, 4.0))):
            x = wind().copy()
            x[start:start + len(tone)] += tone
            found = tonos.find(x, RATE)
            self.assertEqual(len(found), 1, found)
            for got, wanted in zip(found[0]["segundos"], seconds):
                self.assertAlmostEqual(got, wanted, delta=0.1)

    def test_a_tone_in_antiphase_does_not_cancel(self):
        x = wind().copy()
        tone = with_tone(1200, 1.0) - wind()
        tone[:, 1] *= -1
        self.assertEqual(len(tonos.find(x + tone, RATE)), 1)

    def test_other_sample_rates_give_the_same_seconds_and_hz(self):
        import numpy as np
        for rate in (44100, 22050, 96000):
            t = np.arange(2 * rate) / rate
            x = 0.001 * np.random.default_rng(4).standard_normal(len(t))
            x[rate // 2:rate] += 0.05 * np.sin(2 * np.pi * 1500 * t[:rate - rate // 2])
            found = tonos.find(x, rate)
            self.assertEqual(len(found), 1, (rate, found))
            self.assertAlmostEqual(found[0]["segundos"][0], 0.5, delta=0.06)
            self.assertAlmostEqual(found[0]["segundos"][1], 1.0, delta=0.06)
            self.assertTrue(all(abs(hz - 1500) < 20 for hz in found[0]["hz"]), (rate, found))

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

    def test_json_is_the_summary_with_the_same_exit_code(self):
        import numpy as np
        from scipy.io import wavfile
        with tempfile.TemporaryDirectory() as folder:
            for name, x, code in (("silba", with_tone(1000, 1.0, to=1750), 1), ("viento", wind(), 0)):
                path = Path(folder) / f"{name}.wav"
                wavfile.write(path, RATE, x.astype(np.float32))
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    self.assertEqual(tonos.main([str(path), "--json"]), code)
                got = json.loads(out.getvalue())
                self.assertEqual((got["cuantos"], got["se_deslizan"], len(got["peores"])), (code, code, code))

    def test_a_recording_too_short_to_measure_is_said_and_is_not_no_tones(self):
        import numpy as np
        from scipy.io import wavfile
        with self.assertRaisesRegex(ValueError, "dura 100 ms y hacen falta 128"):
            tonos.find(wind()[:4800], RATE)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "corto.wav"
            wavfile.write(path, RATE, wind()[:4800].astype(np.float32))
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), self.assertRaises(SystemExit) as stop:
                tonos.main([str(path)])
        self.assertEqual((stop.exception.code, out.getvalue()), (2, ""))
        self.assertRegex(err.getvalue(), "corto.wav: dura 100 ms")

    @unittest.skipUnless(REJECTED.is_file(), "la tormenta rechazada solo está en el disco de la persona")
    def test_the_storm_that_sounded_like_gulls_is_refused(self):
        found = tonos.summary(tonos.find(*tonos.read(REJECTED)))
        self.assertGreater(found["cuantos"], 30)
        self.assertGreater(found["se_deslizan"], 3)


class Relaunch(unittest.TestCase):
    """Sin scipy en este Python: se relanza con el de los tests, una vez como mucho."""

    def without_scipy(self, interpreter, env=()):
        ran = mock.Mock(return_value=mock.Mock(returncode=1))
        with mock.patch.dict(sys.modules, {"numpy": None, "scipy": None}), mock.patch.object(correr_tests, "interpreter", return_value=interpreter), \
                mock.patch.object(tonos.subprocess, "run", ran), mock.patch.dict(os.environ, env):
            try:
                return tonos.main(["a.wav", "--json"]), ran
            except SystemExit as error:
                return str(error), ran

    def test_it_runs_once_with_the_python_that_measures_and_gives_its_code(self):
        code, ran = self.without_scipy(("/venv/python", True))
        self.assertEqual(code, 1)
        ran.assert_called_once()
        self.assertEqual(ran.call_args.args[0], ["/venv/python", str(Path(tonos.__file__).resolve()), "a.wav", "--json"])
        self.assertEqual(ran.call_args.kwargs["env"][tonos.RELAUNCHED], "1")

    def test_an_environment_without_scipy_and_a_second_relaunch_say_how_to_install_it(self):
        for interpreter, env in (((sys.executable, False), {}), (("/venv/python", True), {tonos.RELAUNCHED: "1"})):
            said, ran = self.without_scipy(interpreter, env)
            self.assertRegex(str(said), "necesita numpy y scipy: cómo se instalan")
            ran.assert_not_called()


if __name__ == "__main__":
    unittest.main()
