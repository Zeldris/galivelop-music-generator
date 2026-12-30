"""Las muestras de GVTerm, sin los bancos: la música escrita, la guía, el texto que no puede estar en el repo y la carpeta que se sustituye."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import eco  # noqa: E402
import gvterm  # noqa: E402
import marca  # noqa: E402
import sonido  # noqa: E402

SCRIPT = {"cifras": ["uno: 1", "dos: 2"], "preguntas": ["¿a?", "¿b?", "¿c?"], "orden": "/x", "panel": "P", "voz": ["frase 'una'", "frase: dos", "frase, tres"]}


class Music(unittest.TestCase):
    def test_what_is_written_is_valid(self):
        for name, spec in gvterm.SAMPLES.items():
            with self.subTest(name):
                gvterm.check_music(spec["musica"])
                self.assertEqual({voice for voice, *_ in spec["partes"]}, set(spec["musica"]))

    def test_the_motif_is_the_one_of_the_brand(self):
        steps = tuple(b - a for a, b in zip(gvterm.BRAND, gvterm.BRAND[1:]))
        self.assertEqual(steps, tuple(marca.steps([n for n, _ in marca.MOTIFS[marca.CHOSEN]["motivo"]])))

    def test_what_the_brief_or_the_person_ruled_out_is_refused(self):
        good = gvterm.STEPS
        line = good["canto"]
        for change, why in (({"canto": [*line[:-1], (72, 36, 4)]}, "canto: demasiado agudo"), ({"contesta": [(79, 4, 1)]}, "contesta: demasiado agudo"),
                            ({"canto": [(55, .5, 1), *line[1:]]}, "pisa la siguiente"),
                            ({"canto": sorted([*line, (60, 4, 1.4)], key=lambda n: n[1])}, "no deja sitio a la voz"),
                            ({"canto": [n for n in line if n[1] != 16]}, "en el pulso 16 empieza una escena"),
                            ({"bajo": [n for n in good["bajo"] if n[1] != 28]}, "en el pulso 28 empieza una escena"),
                            ({"canto": [(57, *n[1:]) if n[1] == 26.5 else n for n in line]}, "motivo de la entrada"),
                            ({"canto": [*line[:-1], (59, 36, 4)]}, "no acaba en do"), ({"bajo": [*good["bajo"], (36, 39, 1)]}, "sobre el fundido")):
            with self.subTest(why), self.assertRaisesRegex(ValueError, why):
                gvterm.check_music({**good, **change})

    def test_it_is_played_where_it_is_written_and_always_the_same(self):
        for name, spec in gvterm.SAMPLES.items():
            played = gvterm.perform(spec["musica"])
            self.assertEqual(played, gvterm.perform(spec["musica"]))
            for voice, notes in spec["musica"].items():
                with self.subTest(name, voz=voice):
                    self.assertEqual(len(notes), len(played[voice]))
                    for (beat, pitch), (note, force, begin, end) in zip(sorted((n[1], n[0]) for n in notes), played[voice], strict=True):
                        self.assertEqual(note, pitch)
                        self.assertAlmostEqual(begin, gvterm.seconds(beat) + 0.01, delta=0.0121)
                        self.assertTrue(0 < force < 100 and end > begin)


class Guide(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder)

    def test_a_text_inside_the_repo_or_incomplete_is_refused(self):
        with self.assertRaisesRegex(SystemExit, "dentro del repo"):
            gvterm.read_text(Path(gvterm.__file__).with_name("texto.json"))
        path = self.folder / "t.json"
        with self.assertRaisesRegex(SystemExit, "falta el texto"):
            gvterm.read_text(path)
        for key, value in (("preguntas", ["secreto", "b"]), ("voz", ["secreto", " ", "c"]), ("orden", None)):
            path.write_text(json.dumps({**SCRIPT, key: value}))
            with self.subTest(key), self.assertRaisesRegex(SystemExit, f"en «{key}»") as caught:
                gvterm.read_text(path)
            self.assertNotIn("secreto", str(caught.exception))
        path.write_text(json.dumps(SCRIPT))
        self.assertEqual(gvterm.read_text(path), SCRIPT)

    @unittest.skipUnless(shutil.which("ffmpeg") and eco.FONT.is_file(), "sin ffmpeg o sin la letra")
    def test_the_picture_lasts_what_the_music_and_changes_with_the_scenes(self):
        out = self.folder / "guia.mp4"
        gvterm.guide(SCRIPT, self.folder, out)
        self.assertAlmostEqual(sonido.seconds_of(out), gvterm.SECONDS, delta=0.05)

        def pixel(second):          # un punto del panel que se abre en la tercera escena
            return subprocess.run(["ffmpeg", "-v", "error", "-ss", str(second), "-i", out, "-frames:v", "1", "-vf", "crop=2:2:1000:380,scale=1:1",
                                   "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout[0]
        panel = gvterm.seconds(gvterm.SCENES[2])
        self.assertGreater(pixel(panel + 0.2), pixel(panel - 0.2) + 10)


class Folder(unittest.TestCase):
    def setUp(self):
        self.out = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.out)

    def test_only_what_is_ours_is_replaced(self):
        gvterm.check_folder(self.out)
        (self.out / "pistas").mkdir()
        (self.out / "pistas/gvterm-1-paso.wav").touch()
        with self.assertRaisesRegex(SystemExit, "--rehacer"):
            gvterm.check_folder(self.out)
        gvterm.check_folder(self.out, redo=True)
        (self.out / "pistas/mio.wav").touch()
        with self.assertRaisesRegex(SystemExit, "pistas/mio.wav"):
            gvterm.check_folder(self.out, redo=True)


if __name__ == "__main__":
    unittest.main()
