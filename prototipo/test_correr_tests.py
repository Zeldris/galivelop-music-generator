import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import correr_tests

GOOD = "import unittest\nclass A(unittest.TestCase):\n    def test_a(self): pass\n    @unittest.skip('x')\n    def test_b(self): pass\n"
BAD = "import unittest\nclass B(unittest.TestCase):\n    def test_c(self): self.fail('motivo de prueba')\n"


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

    def test_tests_that_did_not_run_are_a_failure(self):
        silent = {"name": "test_cinco", "code": 0, "text": "", "seconds": 0, "ran": 0, "skipped": 0}
        with mock.patch.object(correr_tests, "run", return_value=silent):
            code, text = self.launch({"test_cinco_bueno.py": GOOD})
        self.assertEqual(code, 1)
        self.assertIn("faltan 2 tests por correr", text)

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
            folder = Path(correr_tests.environment(home)["TMPDIR"])
            self.assertEqual(folder, Path(home) / ".cache/gvmg-tmp")
            self.assertTrue(folder.is_dir())

    def test_a_given_tmpdir_is_kept(self):
        with mock.patch.dict(os.environ, TMPDIR="/otra"):
            self.assertEqual(correr_tests.environment()["TMPDIR"], "/otra")


if __name__ == "__main__":
    unittest.main()
