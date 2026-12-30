import contextlib
import io
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import correr_tests

GOOD = "import unittest\nclass A(unittest.TestCase):\n    def test_a(self): pass\n    @unittest.skip('x')\n    def test_b(self): pass\n"
BAD = "import unittest\nclass B(unittest.TestCase):\n    def test_c(self): self.fail('motivo de prueba')\n"

# Muere en verde sin correr nada, y lo que imprime parece el resumen de unittest.
SILENT = ("import os, unittest\nclass C(unittest.TestCase):\n    def test_d(self):\n"
          "        print('Ran 9 tests in 0s', flush=True)\n        os._exit(0)\n")
# Deja su pid en un archivo con su nombre y se queda esperando.
WAITS = ("import os, pathlib, time, unittest\nclass D(unittest.TestCase):\n    def test_e(self):\n"
         "        pathlib.Path(__file__).with_suffix('.pid').write_text(str(os.getpid()))\n        time.sleep(60)\n")


class Runner(unittest.TestCase):
    def launch(self, files):
        with tempfile.TemporaryDirectory() as tmp:
            for name, text in files.items():
                (Path(tmp) / name).write_text(text)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = correr_tests.main([tmp])
            return code, out.getvalue()

    def test_every_module_runs_and_the_skipped_are_counted(self):
        code, text = self.launch({"test_uno_bueno.py": GOOD, "test_dos_bueno.py": GOOD})
        self.assertEqual(code, 0, text)
        self.assertIn("4 de 4 tests, 2 saltados", text)

    def test_a_failure_names_the_module_and_shows_why(self):
        code, text = self.launch({"test_tres_bueno.py": GOOD, "test_cuatro_malo.py": BAD})
        self.assertEqual(code, 1)
        self.assertIn("fallan: test_cuatro_malo", text)
        self.assertIn("motivo de prueba", text)

    def test_a_module_that_runs_nothing_is_a_failure(self):
        code, text = self.launch({"test_cinco_mudo.py": SILENT, "test_seis_bueno.py": GOOD})
        self.assertEqual(code, 1)
        self.assertIn("FALLA test_cinco_mudo: 0 de 1 tests", text)
        self.assertIn("2 de 3 tests", text)
        self.assertRegex(text, r"(?m)^fallan: test_cinco_mudo$")

    def test_cutting_the_suite_stops_what_runs_and_what_waits(self):
        # Lanzada con `&` desde un script, SIGINT llega ignorada y la suite de la prueba la heredaría.
        self.addCleanup(signal.signal, signal.SIGINT, signal.signal(signal.SIGINT, signal.default_int_handler))
        for sent, code in ((signal.SIGINT, -signal.SIGINT), (signal.SIGTERM, 143)):
            with self.subTest(sent=sent.name), tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as left:
                for name in ("test_a", "test_b"):
                    (Path(tmp) / f"{name}.py").write_text(WAITS)
                suite = subprocess.Popen([sys.executable, correr_tests.__file__, tmp, "--a-la-vez", "1"],
                                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=dict(os.environ, TMPDIR=left))
                self.addCleanup(suite.kill)
                mark, limit = Path(tmp) / "test_a.pid", time.monotonic() + 30
                while not (mark.exists() and mark.read_text()) and time.monotonic() < limit:
                    time.sleep(0.05)
                child = int(mark.read_text())
                suite.send_signal(sent)
                self.assertEqual(suite.wait(20), code)
                self.assertEqual(os.listdir(left), [], "ha dejado sus temporales")
                self.assertFalse((Path(tmp) / "test_b.pid").exists(), "ha arrancado el que esperaba")
                with self.assertRaises(ProcessLookupError):
                    os.kill(child, 0)

    def test_an_empty_folder_is_a_failure(self):
        code, text = self.launch({})
        self.assertEqual(code, 1)
        self.assertIn("no hay ningún test_*.py", text)

    def test_the_slow_ones_start_first(self):
        names = correr_tests.modules(correr_tests.HERE)
        self.assertEqual(tuple(names[:len(correr_tests.SLOW)]), correr_tests.SLOW)
        self.assertIn("test_correr_tests", names)


class Temporary(unittest.TestCase):
    def test_without_tmpdir_it_goes_to_the_cache(self):
        with tempfile.TemporaryDirectory() as home, mock.patch.dict(os.environ):
            os.environ.pop("TMPDIR", None)
            folder = Path(correr_tests.temporary(home))
            self.assertEqual(folder.parent, Path(home) / ".cache/gvmg-tmp")
            self.assertTrue(folder.is_dir())

    def test_what_the_tests_leave_is_deleted_and_the_rest_of_the_folder_is_kept(self):
        leaves = ("import pathlib, tempfile, unittest\nclass E(unittest.TestCase):\n    def test_f(self):\n"
                  "        made = tempfile.mkdtemp()\n        pathlib.Path(__file__).with_suffix('.made').write_text(made)\n")
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as tests:
            (Path(tmp) / "de-otro").mkdir()
            (Path(tests) / "test_deja.py").write_text(leaves)
            with mock.patch.dict(os.environ, TMPDIR=tmp), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(correr_tests.main([tests]), 0)
            made = Path((Path(tests) / "test_deja.made").read_text())
            self.assertEqual(made.parent.parent, Path(tmp))
            self.assertEqual([path.name for path in Path(tmp).iterdir()], ["de-otro"])


class Interpreter(unittest.TestCase):
    def test_this_python_first_then_the_one_of_the_environment(self):
        other = str(Path("/casa") / correr_tests.VENV / "bin/python")
        for have, expected in (((sys.executable, other), (sys.executable, True)), ((other,), (other, True)), ((), (sys.executable, False))):
            with self.subTest(have), mock.patch.object(correr_tests, "measures_audio", lambda python: python in have):
                self.assertEqual(correr_tests.interpreter("/casa"), expected)

    def test_an_environment_that_is_not_there_does_not_count(self):
        self.assertFalse(correr_tests.measures_audio("/no/existe/python"))

    def test_the_tests_run_with_the_one_chosen_and_without_numpy_it_is_said(self):
        for complete in (True, False):
            with self.subTest(complete), tempfile.TemporaryDirectory() as tests:
                (Path(tests) / f"test_con_{complete}.py".lower()).write_text(GOOD)
                chosen, out = Path(tests) / "elegido", io.StringIO()
                chosen.write_text(f'#!/bin/sh\ntouch "$0.usado"\nexec "{sys.executable}" "$@"\n')
                chosen.chmod(0o755)
                with mock.patch.object(correr_tests, "interpreter", return_value=(str(chosen), complete)), contextlib.redirect_stdout(out):
                    self.assertEqual(correr_tests.main([tests]), 0)
                self.assertTrue(chosen.with_name("elegido.usado").exists())
                self.assertEqual("sin numpy y scipy" in out.getvalue(), not complete)


if __name__ == "__main__":
    unittest.main()
