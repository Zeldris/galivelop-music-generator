"""Pruebas de prueba2.mjs (escenas 5 a 7): genera la escena de verdad y mira los audios (necesita node y ffmpeg)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import tomas  # noqa: E402
from test_prueba import RATE, level, samples  # noqa: E402
import test_prueba  # noqa: E402

VERSIONS = ["B-5-7", "B-5-7-sin-golpes"]
MOTIF = [4, 7, 9, 7, 0]  # mi sol la sol do
MOVED = {"pausa": 28.0, "cita": 28.7}


def start(out, *extra):
    return test_prueba.start(out, *extra, script="prueba2.mjs")


def finish(run):
    return run.communicate()[0], run.returncode


def card(folder):
    return json.loads((folder / "prueba-5-7.ficha.json").read_text())


class Scene(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.one, cls.two, cls.moved = (Path(folder.name) / name for name in ("una", "dos", "movida"))
        # En «dos», antes, una pasada con un silencio de más de dos segundos: no puede pasar las Medidas.
        runs = [start(cls.one), start(cls.moved, json.dumps(MOVED)), start(cls.two, '{"pausa": 26}')]
        results = [finish(run) for run in runs]
        cls.rejected = results.pop()
        cls.rejected_files = sorted(str(path.relative_to(cls.two)) for path in cls.two.rglob("*") if path.is_file())
        cls.rejected_card = card(cls.two) if cls.rejected_files else None
        results.append(finish(start(cls.two)))
        for text, code in results:
            if code:
                raise AssertionError(f"prueba2.mjs ha fallado:\n{text}")

    def test_card_matches_audio(self):
        audios = card(self.one)["audios"]
        self.assertEqual(sorted(audios), VERSIONS)
        for version, data in audios.items():
            self.assertEqual(data["descartada_por"], [], version)
            for kind in ("wav", "mp3"):
                self.assertEqual(data["huellas"][kind], tomas.sha256(self.one / f"{version}.{kind}"))

    def test_same_audio_twice(self):
        for version in VERSIONS:
            self.assertEqual(tomas.sha256(self.one / f"{version}.wav"), tomas.sha256(self.two / f"{version}.wav"), version)

    def test_rejected_versions_go_apart(self):
        text, code = self.rejected
        self.assertEqual(code, 1, text)
        self.assertEqual(self.rejected_files, sorted([f"descartadas/{v}.{kind}" for v in VERSIONS for kind in ("wav", "mp3")] + ["prueba-5-7.ficha.json"]))
        for version in VERSIONS:
            self.assertIn("silencios en", "; ".join(self.rejected_card["audios"][version]["descartada_por"]))
        # La pasada buena de después no deja la descartada al lado.
        self.assertEqual(list((self.two / "descartadas").iterdir()), [])

    def test_only_one_hit_and_on_its_cue(self):
        for folder in (self.one, self.moved):
            cue = card(folder)["marcas"]["cita"]
            full, bare = (samples(folder / f"{version}.wav") for version in VERSIONS)
            hit = [a - b for a, b in zip(full, bare, strict=True)]
            first = next(i for i, x in enumerate(hit) if abs(x) > 0.005) / RATE
            self.assertAlmostEqual(first, cue, delta=0.02)
            self.assertLess(level(hit, cue + 3, len(hit) / RATE), -60)
        self.assertEqual(cue, MOVED["cita"])

    def test_music_stops_at_the_coin_and_before_the_quote(self):
        cues, bare = card(self.one)["marcas"], samples(self.one / "B-5-7-sin-golpes.wav")
        for begin, end in ((cues["corte"], cues["escena7"]), (cues["pausa"], cues["cita"])):
            self.assertLess(level(bare, begin + 0.05, end - 0.02), level(bare, begin - 1, begin) - 22, begin)

    def test_the_motif_is_never_whole(self):
        notes = [midi % 12 for _, midi in sorted(card(self.one)["propuestas"]["B-5-7"]["melodia"])]
        self.assertIn(MOTIF[:4], [notes[i:i + 4] for i in range(len(notes))])
        self.assertNotIn(MOTIF, [notes[i:i + 5] for i in range(len(notes))])


if __name__ == "__main__":
    unittest.main()
