"""Los efectos de cartón, sin las grabaciones: se hacen sobre ruido generado aquí, con un catálogo que apunta a él."""
import hashlib
import json
import random
import shutil
import struct
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import efectos  # noqa: E402
import procedencia  # noqa: E402

LABELS = {mood: f"rótulo {mood}" for mood in efectos.cambia.MOODS}


class Recipes(unittest.TestCase):
    def test_lengths_and_sources(self):
        efectos.check_recipes()
        catalogue = procedencia.load()["fuentes"]
        self.assertEqual(sorted(efectos.EFFECTS), ["encaje-1", "encaje-2", "roce-1", "roce-2"])
        for name, spec in efectos.EFFECTS.items():
            for source in efectos.sources_of(spec):
                with self.subTest(name, source=source):
                    self.assertEqual((catalogue[source]["tipo"], catalogue[source]["licencia"]), ("grabacion", "CC0-1.0"))

    def test_a_long_thud_is_refused(self):
        long = {"partes": (("x", 0.0, 0.4, 0.0, 0.1),)}
        original = efectos.EFFECTS["encaje-1"]
        efectos.EFFECTS["encaje-1"] = long
        try:
            with self.assertRaisesRegex(ValueError, "encaje-1: dura"):
                efectos.check_recipes()
        finally:
            efectos.EFFECTS["encaje-1"] = original

    def test_the_guide_changes_the_card_twice(self):
        changes = efectos.timeline("1")
        self.assertEqual(len(changes), 2)
        for i, (start, seat) in enumerate(changes, 1):
            self.assertLess(start, seat)
            self.assertLess(seat, i * efectos.STEP_S)              # asienta antes de que entre la música siguiente
        with tempfile.TemporaryDirectory() as folder:
            graph = efectos.video_graph("1", "/x.ttf", Path(folder), LABELS)
            said = [p.read_text(encoding="utf-8") for p in Path(folder).iterdir()]
        self.assertEqual((said.count("ROCE"), said.count("ENCAJE")), (2, 2))
        self.assertIn("overlay=", graph)
        self.assertIn("amix=inputs=7", efectos.audio_graph("1"))


@unittest.skipUnless(shutil.which("ffmpeg"), "sin ffmpeg")
class Making(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        base = cls.base = Path(cls.temp.name)
        rng = random.Random(1)
        catalogue = procedencia.load()
        noise = b"".join(struct.pack("<h", int(rng.gauss(0, 3000))) for _ in range(12 * 48000))
        with wave.open(str(base / "ruido.wav"), "wb") as file:
            file.setnchannels(1)
            file.setsampwidth(2)
            file.setframerate(48000)
            file.writeframes(noise)
        stamp = hashlib.sha256((base / "ruido.wav").read_bytes()).hexdigest()
        for spec in efectos.EFFECTS.values():
            for source in efectos.sources_of(spec):
                catalogue["fuentes"][source].update(archivo="ruido.wav", sha256=stamp)
        cls.catalogue = catalogue
        cls.card = efectos.make(base, base / "salida", None, catalogue=catalogue, videos=False)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_the_four_tracks(self):
        for name in efectos.EFFECTS:
            with self.subTest(name), wave.open(str(self.base / "salida/pistas" / f"{name}.wav")) as file:
                self.assertEqual((file.getframerate(), file.getsampwidth(), file.getnchannels()), (48000, 3, 2))
                low, high = efectos.LENGTH_S[efectos.kind(name)]
                self.assertTrue(low <= file.getnframes() / 48000 <= high)
                got = self.card["muestras"][name]
                self.assertLessEqual(got["primer_sonido_ms"], 20)
                self.assertLessEqual(got["pico_dbfs"], efectos.CEILING_DB + 0.1)
                self.assertLessEqual(got["nivel_50ms_dbfs"], efectos.LEVEL_DB[efectos.kind(name)] + 0.2)

    def test_delivery_and_licence(self):
        delivery = json.loads((self.base / "salida/fuentes.json").read_text())
        self.assertEqual(procedencia.delivery_problems(delivery, self.catalogue)[0], [])
        self.assertIsNone(delivery["creditos"])
        self.assertIn("CC0-1.0", (self.base / "salida/licencia.txt").read_text(encoding="utf-8"))

    def test_another_recording_is_refused(self):
        changed = json.loads(json.dumps(self.catalogue))
        changed["fuentes"]["carton-golpe"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(SystemExit, "no es la grabación del catálogo"):
            efectos.make(self.base, self.base / "otra", None, catalogue=changed, videos=False)

    def test_it_does_not_overwrite(self):
        with self.assertRaisesRegex(SystemExit, "--rehacer"):
            efectos.make(self.base, self.base / "salida", None, catalogue=self.catalogue, videos=False)

    def content(self, folder):
        return {str(p.relative_to(folder)): p.read_bytes() for p in folder.rglob("*") if p.is_file()}

    def test_a_folder_of_another_order_is_refused(self):
        cases = {"una ficha ajena": ({"fuentes.json": "{}"}, "no es una salida de"),
                 "las fichas de otra orden": ({"medidas.json": '{"que": "otra"}', "fuentes.json": "{}", "licencia.txt": "x"}, "no es una salida de"),
                 "un audio ajeno": ({"traviesa-1.wav": "x"}, "no son de esta orden"),
                 "una pista ajena": ({"medidas.json": json.dumps({"que": "efectos de cartón de P-xdmjw5"}), "pistas/otra.wav": "x"}, "no son de esta orden")}
        for i, (title, (files, why)) in enumerate(cases.items()):
            folder = self.base / f"ajena-{i}"
            for name, said in files.items():
                (folder / name).parent.mkdir(parents=True, exist_ok=True)
                (folder / name).write_text(said)
            before = self.content(folder)
            for redo in (False, True):
                with self.subTest(title, redo=redo):
                    with self.assertRaisesRegex(SystemExit, why):
                        efectos.make(self.base, folder, None, redo=redo, catalogue=self.catalogue, videos=False)
                    self.assertEqual(self.content(folder), before)

    def test_a_failure_halfway_keeps_the_old_output(self):
        folder = self.base / "a-medias"
        shutil.copytree(self.base / "salida", folder)
        (folder / "licencia.txt").write_text("la de antes")
        before, real = self.content(folder), efectos.render

        def fails_at_the_third(name, inputs, out):
            if name == "roce-2":
                raise RuntimeError("se ha cortado")
            out.write_bytes(b"nuevo")
            return self.card["muestras"][name]

        with mock.patch.object(efectos, "render", fails_at_the_third), self.assertRaisesRegex(RuntimeError, "se ha cortado"):
            efectos.make(self.base, folder, None, redo=True, catalogue=self.catalogue, videos=False)
        self.assertEqual(self.content(folder), before)
        self.assertEqual(list(self.base.glob(".*")), [])
        with mock.patch.object(efectos, "render", real):
            efectos.make(self.base, folder, None, redo=True, catalogue=self.catalogue, videos=False)
        self.assertNotEqual((folder / "licencia.txt").read_text(encoding="utf-8"), "la de antes")
        self.assertEqual(list(self.base.glob(".*")), [])


if __name__ == "__main__":
    unittest.main()
