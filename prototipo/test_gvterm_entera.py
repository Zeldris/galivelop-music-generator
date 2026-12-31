"""La pieza entera de GVTerm, sin los bancos: las ocho escenas, el Encargo, la elección de la persona y el texto de la guía."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import eco  # noqa: E402
import encargo  # noqa: E402
import gvterm  # noqa: E402
import gvterm_entera as entera  # noqa: E402
import sonido  # noqa: E402

SCRIPT = [{"ve": [["uno: 1", 0], ["dos, 'dos'", 4]], "voz": f"frase: {i}"} for i in range(8)]


class Music(unittest.TestCase):
    def test_what_is_written_is_valid_and_opens_like_the_sample(self):
        entera.check_music()
        self.assertEqual({voice for voice, *_ in entera.PIECE["partes"]}, set(entera.MUSIC))
        sample = gvterm.SAMPLES[entera.SAMPLE]["musica"]
        for voice in entera.MUSIC:
            with self.subTest(voice):
                self.assertEqual(*(sorted(n for n in music[voice] if n[1] < 16) for music in (entera.MUSIC, sample)))

    def test_a_note_outside_its_scene_or_a_lost_motif_is_refused(self):
        def changed(index, voice, change):
            name, bars, notes = entera.STORY[index]
            return [*entera.STORY[:index], (name, bars, {**notes, voice: change(notes[voice])}), *entera.STORY[index + 1:]]
        with mock.patch.object(entera, "STORY", changed(1, "bajo", lambda n: [*n, (43, 12, 1)])), self.assertRaisesRegex(ValueError, "se-pierde, bajo: .*fuera de su escena"):
            entera.check_music()
        for beat in entera.MOTIF_AT:
            broken = {**entera.MUSIC, "canto": [(57, *n[1:]) if n[1] == beat - 1.5 else n for n in entera.MUSIC["canto"]]}
            with self.subTest(beat), mock.patch.object(entera, "MUSIC", broken), self.assertRaisesRegex(ValueError, f"motivo de la entrada no abre la escena del pulso {beat}"):
                entera.check_music()

    def test_the_brief_asks_for_this_music(self):
        piece = encargo.load(entera.SHEET.with_name("P-knz35d.encargo.json"))["piezas"][entera.NAME]
        self.assertEqual((piece["segundos"], piece["uso"], piece["familia"]), (entera.SECONDS, "bajo-voz", "camara"))
        self.assertEqual({name: mark["s"] for name, mark in piece["marcas"].items()},
                         {name: gvterm.seconds(start) for start, (name, *_) in zip(entera.SCENES[1:], entera.STORY[1:])})

    def test_it_is_not_made_without_the_choice_of_the_person(self):
        entera.check_choice()
        with tempfile.TemporaryDirectory() as folder:
            sheet = Path(folder) / "h.json"
            good = json.loads(entera.SHEET.read_text(encoding="utf-8"))
            for choice, why in ((None, "no ha elegido"), ({**good["eleccion"], "palabras": "otra cosa"}, "no se genera")):
                sheet.write_text(json.dumps({**good, "eleccion": choice}))
                with self.subTest(why), mock.patch.object(entera, "SHEET", sheet), self.assertRaisesRegex(SystemExit, why):
                    entera.check_choice()


class Guide(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder)

    def test_a_text_inside_the_repo_or_incomplete_is_refused_without_saying_it(self):
        with self.assertRaisesRegex(SystemExit, "dentro del repo"):
            entera.read_text(Path(entera.__file__).with_name("texto.json"))
        path = self.folder / "t.json"
        path.write_text(json.dumps(SCRIPT[1:]))
        with self.assertRaisesRegex(SystemExit, "lista de 8 escenas"):
            entera.read_text(path)
        for bad in ({"ve": [["secreto", 99]], "voz": "a"}, {"ve": [], "voz": "secreto"}, {"ve": [["secreto", 0]], "voz": " "}, {"voz": "secreto"}, "secreto"):
            path.write_text(json.dumps([*SCRIPT[:2], bad, *SCRIPT[3:]]))
            with self.subTest(bad), self.assertRaisesRegex(SystemExit, "la escena 3 lleva") as caught:
                entera.read_text(path)
            self.assertNotIn("secreto", str(caught.exception))
        path.write_text(json.dumps(SCRIPT))
        self.assertEqual(entera.read_text(path), SCRIPT)

    @unittest.skipUnless(shutil.which("ffmpeg") and eco.FONT.is_file(), "sin ffmpeg o sin la letra")
    def test_the_picture_lasts_what_the_music(self):
        out = self.folder / "guia.mp4"
        entera.guide(SCRIPT, self.folder, out)
        self.assertAlmostEqual(sonido.seconds_of(out), entera.SECONDS, delta=0.05)


if __name__ == "__main__":
    unittest.main()
