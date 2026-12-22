"""Recorrido entero de tomas.py con el motor simulado: sin podman ni GPU; necesita ffmpeg y git."""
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
import tomas  # noqa: E402

SUMS = dict(reversed(line.split()) for line in (Path(__file__).parent.parent / "motor/SHA256SUMS").read_text().splitlines())
IMAGE_ID = "5e3c9ddb" * 8
ORDER = {"nombre": "prueba", "peticion": {"caption": "lo-fi", "duration": 6, "bpm": 74}}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Recorrido(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        base, self.out, fake_bin = root / "base", root / "salida", root / "bin"
        self.work = base / "trabajo/prueba"
        source = base / "src/acestep.cpp"
        for folder in (source, base / "models", fake_bin):
            folder.mkdir(parents=True)
        for model in SUMS:
            (base / "models" / model).touch()
        (source / "LICENSE").write_text("MIT License\n\nCopyright\n")
        git = ["git", "-C", str(source), "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
               "-c", "core.hooksPath=/dev/null"]
        for args in (["init", "-q"], ["add", "LICENSE"], ["commit", "-qm", "x"]):
            subprocess.run(git + args, check=True, capture_output=True)
        self.commit = subprocess.run(git + ["rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
        (fake_bin / "podman").write_text(f"#!/bin/sh\n[ \"$1 $2\" = 'image inspect' ] && echo {IMAGE_ID}\n")
        (fake_bin / "podman").chmod(0o755)
        self.base = base
        self.order = root / "encargo.json"
        self.order.write_text(json.dumps(ORDER))
        self.calls = []
        for patch in (mock.patch.object(tomas, "BASE", base), mock.patch.object(tomas, "LOCK", root / "gpu.lock"),
                      mock.patch.object(tomas, "engine", self.engine), mock.patch.object(tomas, "free_gb", lambda: 8.0),
                      mock.patch.dict(os.environ, PATH=f"{fake_bin}{os.pathsep}{os.environ['PATH']}")):
            patch.start()
            self.addCleanup(patch.stop)

    def engine(self, tool, work, request):
        """Hace lo que las herramientas: ace-lm escribe <nombre>-0.json y ace-synth, <nombre>-00.wav."""
        self.calls.append(tool)
        data = json.loads((work / request).read_text())
        stem = request.removesuffix(".json")
        if tool == "ace-lm":
            (work / f"{stem}0.json").write_text(json.dumps({**data, "audio_codes": "1,2,3", "keyscale": "C major"}))
        else:
            tomas.ffmpeg("-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=48000:duration={data['duration']}", "-ac", "2",
                         "-c:a", "pcm_s24le", work / f"{stem}0.wav")
        return 1.0

    def run_main(self, seed=7):
        with contextlib.redirect_stdout(io.StringIO()):
            tomas.main([str(self.order), str(self.out), str(seed)])

    def card(self, seed=7):
        return json.loads((self.out / f"prueba-{seed}.ficha.json").read_text())

    def test_card_copy_next_to_audio(self):
        self.run_main()
        for suffix in ("wav", "mp3"):
            self.assertTrue((self.out / f"prueba-7.{suffix}").exists())
        self.assertEqual((self.out / "prueba-7.ficha.json").read_text(), (self.work / "prueba-7.ficha.json").read_text())

    def test_card_holds_what_repeats_the_take(self):
        self.run_main()
        card = self.card()
        self.assertEqual(card["modelos"], SUMS)
        self.assertEqual(card["commit_acestep_cpp"], self.commit)
        self.assertEqual(card["imagen_podman"], {"nombre": tomas.IMAGE, "id": IMAGE_ID})
        self.assertTrue(card["ffmpeg"].startswith("ffmpeg version "))
        self.assertEqual(card["semilla"], 7)
        self.assertEqual(card["peticion"], {**ORDER["peticion"], "seed": 7, "lm_seed": 7})
        self.assertEqual(card["peticion_de_ace_lm"], json.loads((self.work / "prueba-7-0.json").read_text()))
        self.assertEqual(card["peticion_de_ace_lm"]["audio_codes"], "1,2,3")
        self.assertRegex(card["masterizado"]["filtro"], r"^volume=-?[\d.]+dB,.*alimiter=")
        self.assertEqual(card["masterizado"]["mp3"], "320k")

    def test_card_holds_audio_digests(self):
        self.run_main()
        self.assertEqual(self.card()["huellas_audio"], {
            "original": digest(self.work / "prueba-7-00.wav"), "wav": digest(self.out / "prueba-7.wav"),
            "mp3": digest(self.out / "prueba-7.mp3")})

    def test_card_holds_licenses(self):
        self.run_main()
        licenses = self.card()["licencias"]
        self.assertEqual(licenses["motor"], "MIT License (acestep.cpp)")
        self.assertIn("MIT", licenses["pesos"])
        self.assertIn("https://huggingface.co/Serveurperso/ACE-Step-1.5-GGUF", licenses["pesos"])

    def test_order_lm_seed_wins(self):
        self.order.write_text(json.dumps({**ORDER, "peticion": {**ORDER["peticion"], "lm_seed": 99}}))
        self.run_main()
        self.assertEqual(self.card()["peticion"]["lm_seed"], 99)

    def test_finished_take_is_not_repeated(self):
        self.run_main()
        self.calls.clear()
        self.run_main()
        self.assertEqual(self.calls, [])

    def test_take_without_card_is_repeated(self):
        self.run_main()
        (self.out / "prueba-7.ficha.json").unlink()
        self.calls.clear()
        self.run_main()
        self.assertEqual(self.calls, ["ace-lm", "ace-synth"])
        self.assertEqual(self.card()["semilla"], 7)

    def test_model_without_digest_stops_before_generating(self):
        (self.base / "models/otro.gguf").touch()
        with self.assertRaisesRegex(SystemExit, "otro.gguf"):
            self.run_main()
        self.assertEqual(self.calls, [])


if __name__ == "__main__":
    unittest.main()
