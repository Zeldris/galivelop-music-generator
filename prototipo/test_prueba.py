"""Pruebas de prueba.mjs: genera la escena de verdad y mira los audios (unos 20 s; necesita node y ffmpeg)."""
import array
import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import tomas  # noqa: E402

RATE = 48000
VERSIONS = ["A", "A-sin-golpes", "B", "B-sin-golpes"]
MOVED = {"corte": 9.9, "moneda": 19.4}


def start(out, *extra, script="prueba.mjs", env=None):
    return subprocess.Popen(["node", str(HERE / script), str(out), *extra], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)


def samples(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return array.array("f", raw)


def level(audio, begin, end):
    part = audio[int(begin * RATE):int(end * RATE)]
    return 10 * math.log10(sum(x * x for x in part) / len(part) + 1e-12)


class Scene(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.one, cls.two, cls.moved = (Path(folder.name) / name for name in ("una", "dos", "movida"))
        runs = [start(cls.one), start(cls.two), start(cls.moved, json.dumps(MOVED))]
        for run in runs:
            text = run.communicate()[0]
            if run.returncode:
                raise AssertionError(f"prueba.mjs ha fallado:\n{text}")
        cls.card = cls.read(cls.one)

    @staticmethod
    def read(folder):
        return json.loads((folder / "prueba-8-10.ficha.json").read_text())

    def hits(self, folder, name):
        """Lo que solo está en la versión con golpes."""
        full, bare = (samples(folder / f"{version}.wav") for version in (name, f"{name}-sin-golpes"))
        return [a - b for a, b in zip(full, bare, strict=True)], bare

    def check_hits(self, folder):
        cues = self.read(folder)["marcas"]
        for name in "AB":
            hits, _ = self.hits(folder, name)
            for cue in ("corte", "moneda"):
                before = int((cues[cue] - 0.3) * RATE)
                first = next(i for i in range(before, len(hits)) if abs(hits[i]) > 0.02) / RATE
                self.assertAlmostEqual(first, cues[cue], delta=0.02, msg=f"{name}, {cue}")
            for begin, end in ((0, cues["corte"] - 0.05), (cues["pausa"], cues["moneda"] - 0.05), (cues["escena10"], cues["fin"])):
                self.assertLess(level(hits, begin, end), -60, f"{name}: golpe fuera de su marca, {begin}-{end}")

    def test_card_matches_audio(self):
        self.assertEqual(sorted(self.card["audios"]), VERSIONS)
        for version, data in self.card["audios"].items():
            self.assertEqual(data["descartada_por"], [], version)
            for kind in ("wav", "mp3"):
                self.assertEqual(data["huellas"][kind], tomas.sha256(self.one / f"{version}.{kind}"))
            bits = tomas.output("ffprobe", "-v", "error", "-show_entries", "stream=codec_name,sample_rate", "-of", "csv=p=0", str(self.one / f"{version}.wav"))
            self.assertEqual(bits, "pcm_s24le,48000")

    def test_same_audio_twice(self):
        for version in VERSIONS:
            self.assertEqual(tomas.sha256(self.one / f"{version}.wav"), tomas.sha256(self.two / f"{version}.wav"), version)

    def test_hits_land_on_their_cues(self):
        self.check_hits(self.one)

    def test_moved_cues_move_the_hits(self):
        cues = self.read(self.moved)["marcas"]
        self.assertEqual({key: cues[key] for key in MOVED}, MOVED)
        self.check_hits(self.moved)

    def test_music_stops_at_the_cut_and_the_pause(self):
        cues = self.card["marcas"]
        for name in "AB":
            _, bare = self.hits(self.one, name)
            for begin, end in ((cues["corte"], cues["escena9"]), (cues["pausa"], cues["moneda"])):
                quiet, playing = level(bare, begin + 0.05, end - 0.02), level(bare, begin - 1, begin)
                self.assertLess(quiet, playing - 22, f"{name}, {begin}")

    def test_wrong_cues_are_refused(self):
        for change, reason in (({"moneda": 5}, "no van en orden"), ({"modena": 19}, "marcas que no existen: modena"), ({"fin": 30}, "no cabe el motivo")):
            with tempfile.TemporaryDirectory() as folder:
                run = start(folder, json.dumps(change))
                text = run.communicate()[0]
                self.assertEqual(run.returncode, 2, text)
                self.assertIn(reason, text)
                self.assertEqual(list(Path(folder).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
