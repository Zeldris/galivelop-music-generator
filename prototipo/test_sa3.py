"""Recorrido de sa3.py con un podman falso: sin pesos, contenedor, GPU ni red."""
import contextlib
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
import sa3  # noqa: E402

ORDERS = sorted((Path(__file__).resolve().parent.parent / "encargos").glob("P-ghffwg-sonido-sa3-*.json"))
ORDER = {"nombre": "prueba", "tipo": "muestra", "pieza_s": 60, "semillas": [7], "peticion": {"prompt": "guitar", "duration": 30}}
FAKE_PODMAN = f"""#!{sys.executable} -S
import fcntl, json, os, sys, time
args = sys.argv[1:]
with open(os.environ["FAKE_LOG"], "a") as log:
    log.write(json.dumps(args) + "\\n")
if args[0] == "image":
    print("abc")
if args[0] != "run":
    sys.exit()
with open(os.environ["FAKE_LOCK"], "a") as lock:
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        sys.exit("el candado de la GPU estaba libre")
    except BlockingIOError:
        pass
if os.environ.get("FAKE_HANG"):
    time.sleep(5)
print("[sa3] backend: " + os.environ.get("FAKE_BACKEND", "Vulkan0 (AMD, 8.0 GB)"))
work = next(a.removesuffix(":/o") for a in args if a.endswith(":/o"))
with open(os.path.join(work, args[args.index("--out") + 1]), "w") as file:
    file.write("audio")
"""


class Sa3(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.source, self.models, self.raw, fake_bin = root / "src", root / "models", root / "crudo", root / "bin"
        for folder in (self.source / "build-vulkan/bin", self.models, fake_bin):
            folder.mkdir(parents=True)
        (self.source / "build-vulkan/bin/sa3-generate").write_text("motor")
        (self.source / "build-vulkan/bin/libggml.so.1").write_text("ggml")
        (self.source / "LICENSE").write_text("MIT License\n")
        git = ["git", "-C", str(self.source), "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
               "-c", "core.hooksPath=/dev/null"]
        for args in (["init", "-q"], ["add", "LICENSE"], ["commit", "-qm", "x"]):
            subprocess.run(git + args, check=True, capture_output=True)
        commit = subprocess.run(git + ["rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
        weights = {}
        for option in sa3.WEIGHTS:
            name, content = f"{option[2:]}.gguf", option.encode()
            (self.models / name).write_bytes(content)
            weights[option] = (name, len(content), hashlib.sha256(content).hexdigest())
        (fake_bin / "podman").write_text(FAKE_PODMAN)
        (fake_bin / "podman").chmod(0o755)
        self.log, self.order = root / "podman.log", root / "encargo.json"
        self.order.write_text(json.dumps(ORDER))
        self.free = mock.Mock(return_value=8.0)
        for patch in (mock.patch.object(sa3, "SOURCE", self.source), mock.patch.object(sa3, "MODELS", self.models),
                      mock.patch.object(sa3, "RAW", self.raw), mock.patch.object(sa3, "COMMIT", commit),
                      mock.patch.object(sa3, "WEIGHTS", weights), mock.patch.object(sa3.tomas, "LOCK", root / "gpu.lock"),
                      mock.patch.object(sa3.tomas, "free_gb", self.free),
                      mock.patch.dict(os.environ, PATH=f"{fake_bin}{os.pathsep}{os.environ['PATH']}", FAKE_LOG=str(self.log),
                                      FAKE_LOCK=str(root / "gpu.lock"))):
            patch.start()
            self.addCleanup(patch.stop)

    def podman(self, verb):
        calls = map(json.loads, self.log.read_text().splitlines()) if self.log.exists() else []
        return [call for call in calls if call[0] == verb]

    def run_main(self, *seeds):
        with contextlib.redirect_stdout(io.StringIO()):
            sa3.main([str(self.order), *seeds])

    def reorder(self, tipo="muestra", **fields):
        self.order.write_text(json.dumps({**ORDER, "tipo": tipo, "peticion": {**ORDER["peticion"], **fields}}))

    def assert_refused(self, reason):
        with self.assertRaisesRegex(SystemExit, reason):
            self.run_main()
        self.assertEqual(self.podman("run"), [])

    def test_keeps_the_raw_take_and_its_card(self):
        self.run_main()
        wav = self.raw / "prueba/prueba-7.wav"
        card = json.loads((self.raw / "prueba/prueba-7.ficha.json").read_text())
        self.assertEqual(wav.read_text(), "audio")
        self.assertEqual(card["huella_wav"], hashlib.sha256(b"audio").hexdigest())
        self.assertEqual((card["semilla"], card["pasos"], card["peticion"]), (7, 8, ORDER["peticion"]))
        self.assertEqual(list(card["binarios"]), ["build-vulkan/bin/sa3-generate", "build-vulkan/bin/libggml.so.1"])

    def test_engine_runs_offline_without_limiter(self):
        self.run_main()
        [call] = self.podman("run")
        self.assertEqual(call[call.index("--network") + 1], "none")
        self.assertIn("--no-limiter", call)
        self.assertEqual(call[call.index("--peak-normalize-db") + 1], "-3")
        for option, (name, _, _) in sa3.WEIGHTS.items():
            self.assertEqual(call[call.index(option) + 1], f"/m/{name}")
        self.assertEqual(self.podman("rm"), [["rm", "-f", "-t", "0", call[call.index("--name") + 1]]])

    def test_missing_weights_are_named(self):
        (self.models / "dit.gguf").unlink()
        self.assert_refused(r"(?s)Faltan pesos.*- dit\.gguf.*licencia")
        self.assertFalse(self.raw.exists())

    def test_weight_with_another_digest_stops(self):
        (self.models / "same.gguf").write_bytes(b"--sams")
        self.assert_refused(r"huella no son los publicados: same\.gguf$")

    def test_only_samples(self):
        self.reorder(tipo="pieza")
        self.assert_refused("solo hace muestras")
        self.reorder(duration=46)
        self.assert_refused("solo hace muestras")

    def test_a_sample_as_long_as_its_piece_is_refused(self):
        self.reorder(duration=36)
        self.assert_refused(r"no es una muestra: dura 36 s y la pieza entera, 60 .*\(30 s de 60\)")
        self.reorder(duration=46)
        self.assert_refused(r"solo hace muestras: .* 45 s o menos, y como mucho la mitad de la pieza \(30 s de 60\)")
        self.order.write_text(json.dumps({key: value for key, value in ORDER.items() if key != "pieza_s"}))
        self.assert_refused("no se sabe cuánto dura la pieza entera")

    def test_ignored_field_is_refused(self):
        self.reorder(negative_prompt="drums")
        self.assert_refused("no pasa al motor: negative_prompt")

    def test_low_memory_stops(self):
        self.free.return_value = 3.9
        self.assert_refused("Solo hay 3.9 GB")

    def test_other_engine_commit_stops(self):
        with mock.patch.object(sa3, "COMMIT", "0" * 40):
            self.assert_refused("no en 0000")

    def test_cpu_fallback_is_not_a_take(self):
        with mock.patch.dict(os.environ, FAKE_BACKEND="CPU (AMD)"), self.assertRaisesRegex(SystemExit, "calculado con Vulkan"):
            self.run_main()
        self.assertFalse((self.raw / "prueba/prueba-7.ficha.json").exists())

    def test_timeout_removes_the_container(self):
        with mock.patch.dict(os.environ, FAKE_HANG="1"), mock.patch.object(sa3, "TIMEOUT", 0.5):
            with self.assertRaises(subprocess.TimeoutExpired):
                self.run_main()
        self.assertEqual(len(self.podman("rm")), 1)

    def test_finished_take_is_not_repeated_and_changed_order_stops(self):
        self.run_main()
        self.log.unlink()
        self.run_main()
        self.assertEqual(self.podman("run"), [])
        self.reorder(prompt="piano")
        self.assert_refused("otra petición")


class Encargos(unittest.TestCase):
    def test_orders_are_valid(self):
        self.assertEqual(len(ORDERS), 3)
        for path in ORDERS:
            with self.subTest(path.name):
                order = sa3.read_order(path)
                self.assertEqual((order["nombre"], order["peticion"]["duration"], len(set(order["semillas"]))), (path.stem, 30, 2))
                # Sin CFG no hay petición negativa: nombrar la batería, aunque sea para negarla, puede traerla.
                self.assertNotRegex(order["peticion"]["prompt"].lower(), r"drum|percussion|vocals|\bno\b|without")


if __name__ == "__main__":
    unittest.main()
