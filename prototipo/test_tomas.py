"""Recorrido entero de tomas.py con un podman falso: sin contenedor ni GPU; necesita ffmpeg y git."""
import contextlib
import hashlib
import io
import json
import os
import signal
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
import procedencia  # noqa: E402
import tomas  # noqa: E402

IMAGE_ID = "5e3c9ddb" * 8
ORDER = {"nombre": "prueba", "tipo": "muestra", "pieza_s": 60, "peticion": {"caption": "lo-fi", "duration": 1, "bpm": 74}}
MODELS = {"uno.gguf": b"uno", "dos.gguf": b"dos"}
BINARIES = ("build/ace-lm", "build/ace-synth", "build/libggml.so.1.2.0", "build/libggml-vulkan.so.1.2.0")
# Apunta cada llamada y hace de motor: como el real, da MP3 si la petición no dice otro formato.
FAKE_PODMAN = f"""#!{sys.executable} -S
import json, os, shutil, signal, sys, time
args = sys.argv[1:]
with open(os.environ["FAKE_LOG"], "a") as log:
    log.write(json.dumps(args) + "\\n")
if args[:2] == ["image", "inspect"]:
    print("{IMAGE_ID}")
if args[0] == "rm" and os.environ.get("FAKE_RM_FAIL"):
    sys.exit("Error: el contenedor no se deja quitar")
if args[0] != "run":
    sys.exit()
if os.environ.get("FAKE_HANG") == "int":
    os.kill(os.getppid(), signal.SIGINT)
if os.environ.get("FAKE_HANG"):
    time.sleep(5)
work = next(a.removesuffix(":/o") for a in args if a.endswith(":/o"))
tool = next(a for a in args if a.startswith("/w/build/")).rsplit("/", 1)[1]
name = args[args.index("--request") + 1]
with open(os.path.join(work, name)) as file:
    data = json.load(file)
stem = os.path.join(work, name.removesuffix(".json"))
if not os.environ.get("FAKE_MUTE"):
    print("[Load] " + ("LM" if tool == "ace-lm" else "DiT") + " backend: Vulkan0 (CPU threads: 4)")
if tool == "ace-lm":
    with open(stem + "0.json", "w") as file:
        json.dump(dict(data, audio_codes="1,2,3"), file)
else:
    shutil.copy(os.environ["FAKE_WAV"], stem + ("0.wav" if data.get("output_format") == "wav24" else "0.mp3"))
if os.environ.get("FAKE_FAIL") == tool:
    sys.exit(3)
"""


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fake_ffmpeg(*args):
    Path(args[-1]).write_bytes(Path(args[args.index("-i") + 1]).read_bytes())


class Montaje(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.base, self.out, fake_bin = root / "base", root / "salida", root / "bin"
        self.work = self.base / "trabajo/prueba"
        self.source = self.base / "src/acestep.cpp"
        for folder in (self.source / "build", self.base / "models", fake_bin):
            folder.mkdir(parents=True)
        for model, content in MODELS.items():
            (self.base / "models" / model).write_bytes(content)
        sums = root / "SHA256SUMS"
        sums.write_text("".join(f"{hashlib.sha256(content).hexdigest()}  {model}\n" for model, content in MODELS.items()))
        for binary in BINARIES:
            (self.source / binary).write_text(binary)
        (self.source / "build/libggml.so").symlink_to("libggml.so.1.2.0")
        (self.source / "LICENSE").write_text("MIT License\n\nCopyright\n")
        git = ["git", "-C", str(self.source), "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
               "-c", "core.hooksPath=/dev/null"]
        for args in (["init", "-q"], ["add", "LICENSE"], ["commit", "-qm", "x"]):
            subprocess.run(git + args, check=True, capture_output=True)
        self.commit = subprocess.run(git + ["rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
        (fake_bin / "podman").write_text(FAKE_PODMAN)
        (fake_bin / "podman").chmod(0o755)
        self.log = root / "podman.log"
        self.wav = root / "tono.wav"
        self.wav.write_bytes(b"audio")
        self.order = root / "encargo.json"
        self.order.write_text(json.dumps(ORDER))
        for patch in (mock.patch.object(tomas, "BASE", self.base), mock.patch.object(tomas, "LOCK", root / "gpu.lock"),
                      mock.patch.object(tomas, "SUMS", sums), mock.patch.object(tomas, "free_gb", lambda: 8.0),
                      mock.patch.dict(os.environ, PATH=f"{fake_bin}{os.pathsep}{os.environ['PATH']}", FAKE_LOG=str(self.log),
                                      FAKE_WAV=str(self.wav))):
            patch.start()
            self.addCleanup(patch.stop)

    def podman(self, verb):
        """Argumentos de cada llamada a podman con ese verbo."""
        if not self.log.exists():
            return []
        return [call for call in map(json.loads, self.log.read_text().splitlines()) if call[0] == verb]

    def run_main(self):
        with contextlib.redirect_stdout(io.StringIO()):
            tomas.main([str(self.order), str(self.out), "7"])

    def card(self):
        return json.loads((self.out / "prueba-7.ficha.json").read_text())

    def reorder(self, **fields):
        self.order.write_text(json.dumps({**ORDER, "peticion": {**ORDER["peticion"], **fields}}))


class ConAudio(Montaje):
    """El único recorrido con el ffmpeg de verdad; los demás lo simulan, que la suite corre en cada push."""

    def test_card_holds_what_repeats_the_take(self):
        tomas.ffmpeg("-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=1", "-ac", "2", "-c:a", "pcm_s24le", self.wav)
        self.run_main()
        card = self.card()
        self.assertEqual(card["modelos"], {name: digest(self.base / "models" / name) for name in MODELS})
        self.assertEqual(card["commit_acestep_cpp"], self.commit)
        self.assertEqual(card["imagen_podman"], {"nombre": tomas.IMAGE, "id": IMAGE_ID})
        self.assertTrue(card["ffmpeg"].startswith("ffmpeg version "))
        self.assertEqual(card["semilla"], 7)
        self.assertEqual(card["peticion"], {**ORDER["peticion"], "seed": 7, "lm_seed": 7, "output_format": "wav24"})
        self.assertEqual(card["peticion_de_ace_lm"], json.loads((self.work / "prueba-7-0.json").read_text()))
        self.assertEqual(card["peticion_de_ace_lm"]["audio_codes"], "1,2,3")
        self.assertRegex(card["masterizado"]["filtro"], r"^volume=-?[\d.]+dB,.*alimiter=")
        self.assertEqual(card["masterizado"]["mp3"], "320k")
        for suffix in ("wav", "mp3"):
            self.assertTrue((self.out / f"prueba-7.{suffix}").exists())
        self.assertEqual((self.out / "prueba-7.ficha.json").read_text(), (self.work / "prueba-7.ficha.json").read_text())


class Recorrido(Montaje):
    def setUp(self):
        super().setUp()
        level = {"lufs": -14.0, "pico": -2.0, "rango": 1.0}
        final = {**level, "hz": 48000, "canales": 2, "segundos": 1.0, "huecos": []}
        for name, fake in (("ffmpeg", fake_ffmpeg), ("loudness", lambda path: level), ("measure", lambda path, seconds: final)):
            patch = mock.patch.object(tomas, name, fake)
            patch.start()
            self.addCleanup(patch.stop)

    def test_discarded_take_is_set_apart_and_not_repeated(self):
        good = tomas.measure(None, 1)
        files = [f"prueba-7.{suffix}" for suffix in ("wav", "mp3", "ficha.json")]
        with mock.patch.object(tomas, "measure", lambda path, seconds: {**good, "huecos": [0.5]}):
            self.run_main()
        for name in files:
            self.assertFalse((self.out / name).exists(), name)
            self.assertTrue((self.out / "descartadas" / name).exists(), name)
        self.log.unlink()
        (self.out / "descartadas/prueba-7.mp3").unlink()
        self.run_main()
        self.assertEqual(self.podman("run"), [])
        self.assertTrue((self.out / "descartadas/prueba-7.mp3").exists())
        self.assertFalse((self.out / "prueba-7.mp3").exists())
        (self.out / "descartadas/prueba-7.wav").unlink()
        self.run_main()
        for name in files:
            self.assertTrue((self.out / name).exists(), name)
            self.assertFalse((self.out / "descartadas" / name).exists(), name)

    def test_card_holds_audio_digests(self):
        self.run_main()
        self.assertEqual(self.card()["huellas_audio"], {
            "original": digest(self.work / "prueba-7-00.wav"), "wav": digest(self.out / "prueba-7.wav"),
            "mp3": digest(self.out / "prueba-7.mp3")})

    def test_card_holds_licenses(self):
        self.run_main()
        licenses = self.card()["licencias"]
        self.assertEqual(licenses["motor"], "MIT License (acestep.cpp)")
        source = procedencia.load()["fuentes"]["ace-step"]
        for key in ("licencia", "url", "comprobada"):
            self.assertIn(source[key], licenses["pesos"])

    def test_card_holds_binaries_and_device(self):
        self.run_main()
        card = self.card()
        self.assertEqual(card["binarios"], {binary: digest(self.source / binary) for binary in BINARIES})
        self.assertEqual(card["dispositivo"], "Vulkan0")
        self.assertEqual(card["backends"], {"ace-lm": ["[Load] LM backend: Vulkan0 (CPU threads: 4)"],
                                            "ace-synth": ["[Load] DiT backend: Vulkan0 (CPU threads: 4)"]})

    def test_podman_command(self):
        self.run_main()
        calls = self.podman("run")
        names = [call[call.index("--name") + 1] for call in calls]
        self.assertEqual(len(set(names)), 2)
        for call, name, tool, request in zip(calls, names, ("ace-lm", "ace-synth"), ("prueba-7_nuevo-.json", "prueba-7_nuevo-0.json")):
            self.assertEqual(call, [
                "run", "--rm", "--name", name, "--timeout", str(tomas.TIMEOUT), "--network", "none", "--device", "/dev/dri",
                "--memory", "7g", "--security-opt", "label=disable", "-v", f"{self.source}:/w:ro", "-v", f"{self.base}/models:/m:ro",
                "-v", f"{self.work}:/o", "-w", "/o", tomas.IMAGE, f"/w/build/{tool}", "--models", "/m", "--request", request,
                "--device", "Vulkan0"])
        self.assertEqual(self.podman("rm"), [["rm", "-f", "-t", "0", name] for name in names])

    def assert_container_removed(self):
        [call] = self.podman("run")
        self.assertEqual(self.podman("rm"), [["rm", "-f", "-t", "0", call[call.index("--name") + 1]]])

    def test_timeout_removes_the_container(self):
        with mock.patch.dict(os.environ, FAKE_HANG="sleep"), mock.patch.object(tomas, "TIMEOUT", 1, create=True):
            with self.assertRaises(subprocess.TimeoutExpired):
                self.run_main()
        self.assert_container_removed()

    def test_ctrl_c_removes_the_container(self):
        # En segundo plano, la consola arranca los procesos con SIGINT ignorada.
        self.addCleanup(signal.signal, signal.SIGINT, signal.signal(signal.SIGINT, signal.default_int_handler))
        with mock.patch.dict(os.environ, FAKE_HANG="int"), self.assertRaises(KeyboardInterrupt):
            self.run_main()
        self.assert_container_removed()

    def test_order_lm_seed_wins(self):
        self.reorder(lm_seed=99, output_format="mp3")
        self.run_main()
        self.assertEqual(self.card()["peticion"]["lm_seed"], 99)
        self.assertEqual(self.card()["peticion"]["output_format"], "wav24")

    def test_finished_take_is_not_repeated(self):
        self.run_main()
        self.log.unlink()
        self.run_main()
        self.assertEqual(self.podman("run"), [])

    def test_incomplete_take_is_repeated(self):
        self.run_main()
        for missing in ("wav", "ficha.json"):
            with self.subTest(missing):
                (self.out / f"prueba-7.{missing}").unlink()
                self.log.unlink()
                self.run_main()
                self.assertEqual(len(self.podman("run")), 2)
                self.assertTrue((self.out / f"prueba-7.{missing}").exists())

    def test_whole_piece_without_direction_is_refused(self):
        self.order.write_text(json.dumps({key: value for key, value in ORDER.items() if key != "tipo"}))
        self.assert_stops_before_generating("(?s)No se genera la pieza entera de encargo.*no existe la hoja")
        self.assertFalse(self.out.exists())
        self.assertFalse(self.work.exists())

    def test_long_sample_is_refused(self):
        self.reorder(duration=46)
        self.assert_stops_before_generating("falta decidir su Dirección")

    def test_sample_with_audio_codes_is_refused(self):
        self.reorder(audio_codes="1,2,3")
        self.assert_stops_before_generating("Una muestra no puede llevar `audio_codes`")

    def test_changed_order_stops(self):
        self.run_main()
        card = self.card()
        self.reorder(bpm=80)
        self.log.unlink()
        with self.assertRaisesRegex(SystemExit, "otra petición"):
            self.run_main()
        self.assertEqual(self.podman("run"), [])
        self.assertEqual(self.card(), card)

    def cut_at(self, end):
        """Corta al ir a poner en su sitio el primer archivo cuyo nombre acaba en `end`."""
        replace = os.replace

        def fake(source, target):
            if str(target).endswith(end):
                raise OSError("corte")
            replace(source, target)
        with mock.patch.object(tomas.os, "replace", fake), self.assertRaisesRegex(OSError, "corte"):
            self.run_main()

    def contents(self):
        """Lo que hay en la salida y en la carpeta de trabajo, sin los temporales ni los registros."""
        return {path: path.read_bytes() for folder in (self.out, self.work) for path in folder.iterdir()
                if "nuevo" not in path.name and path.suffix != ".log"}

    def test_failed_container_removal_stops(self):
        with mock.patch.dict(os.environ, FAKE_RM_FAIL="1"):
            with self.assertRaisesRegex(SystemExit, "galivelop-ace-lm-[0-9a-f]{12}.*no se deja quitar"):
                self.run_main()
        self.assertEqual(len(self.podman("run")), 1)

    def test_failed_removal_keeps_the_engine_error(self):
        with mock.patch.dict(os.environ, FAKE_RM_FAIL="1", FAKE_FAIL="ace-lm"):
            with self.assertRaisesRegex(SystemExit, "(?s)no se deja quitar.*fallado el motor: CalledProcessError"):
                self.run_main()

    def test_engine_without_backend_stops(self):
        with mock.patch.dict(os.environ, FAKE_MUTE="1"), self.assertRaisesRegex(SystemExit, "no dice en qué dispositivo"):
            self.run_main()
        self.assertFalse((self.out / "prueba-7.ficha.json").exists())

    def test_missing_mp3_is_rebuilt_from_the_wav(self):
        self.run_main()
        card, wav = self.card(), (self.out / "prueba-7.wav").read_bytes()
        (self.out / "prueba-7.mp3").unlink()
        self.log.unlink()
        with mock.patch.object(tomas, "ffmpeg", lambda *args: Path(args[-1]).write_bytes(b"otro mp3")):
            self.run_main()
        self.assertEqual(self.podman("run"), [])
        self.assertEqual((self.out / "prueba-7.wav").read_bytes(), wav)
        card["huellas_audio"]["mp3"] = digest(self.out / "prueba-7.mp3")
        self.assertEqual(self.card(), card)
        self.assertEqual(json.loads((self.work / "prueba-7.ficha.json").read_text()), card)

    def test_cut_while_rebuilding_mp3_leaves_no_foreign_audio(self):
        self.run_main()
        (self.out / "prueba-7.mp3").unlink()
        self.cut_at(".ficha.json")
        self.assertFalse((self.out / "prueba-7.mp3").exists())

    def test_altered_wav_is_not_overwritten(self):
        self.run_main()
        (self.out / "prueba-7.mp3").unlink()
        (self.out / "prueba-7.wav").write_bytes(b"retocado")
        self.log.unlink()
        self.assert_stops_before_generating("no casa con su huella")
        self.assertEqual((self.out / "prueba-7.wav").read_bytes(), b"retocado")

    def test_engine_failure_while_redoing_touches_nothing(self):
        self.run_main()
        (self.out / "prueba-7.wav").unlink()
        before = self.contents()
        self.wav.write_bytes(b"otro audio")
        with mock.patch.dict(os.environ, FAKE_FAIL="ace-synth"), self.assertRaises(subprocess.CalledProcessError):
            self.run_main()
        self.assertEqual(self.contents(), before)

    def test_cut_between_files_leaves_no_card(self):
        for end in ("-00.wav", "prueba-7.wav", "prueba-7.mp3", "ficha.json"):
            with self.subTest(end):
                self.run_main()
                (self.out / "prueba-7.wav").unlink(missing_ok=True)
                self.cut_at(end)
                self.assertFalse((self.out / "prueba-7.ficha.json").exists())
                self.assertFalse((self.work / "prueba-7.ficha.json").exists())

    def test_changed_order_stops_in_another_folder(self):
        self.run_main()
        before = self.contents()
        self.reorder(bpm=80)
        self.out = self.out.with_name("otra")
        self.log.unlink()
        self.assert_stops_before_generating(r"otra petición.*Usa otro `nombre`$")
        self.out = self.out.with_name("salida")
        self.assertEqual(self.contents(), before)

    def test_interrupted_card_is_not_left_half_written(self):
        self.cut_at(".ficha.json")
        self.assertFalse((self.out / "prueba-7.ficha.json").exists())
        self.assertFalse((self.work / "prueba-7.ficha.json").exists())

    def assert_stops_before_generating(self, reason):
        with self.assertRaisesRegex(SystemExit, reason):
            self.run_main()
        self.assertEqual(self.podman("run"), [])

    def test_model_without_digest_stops(self):
        (self.base / "models/otro.gguf").touch()
        self.assert_stops_before_generating("otro.gguf")

    def test_truncated_model_stops(self):
        (self.base / "models/dos.gguf").write_bytes(b"d")
        self.assert_stops_before_generating("huella.*dos.gguf")

    def test_modified_engine_source_stops(self):
        (self.source / "LICENSE").write_text("otra\n")
        self.assert_stops_before_generating("(?s)cambios sin commit.*LICENSE")


if __name__ == "__main__":
    unittest.main()
