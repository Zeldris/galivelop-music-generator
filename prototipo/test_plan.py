"""Pruebas del plan musical y de la música de P-ghffwg (plan.mjs y ghffwg.mjs; necesita node y ffmpeg)."""
import array
import copy
import json
import math
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import tomas  # noqa: E402
import test_prueba  # noqa: E402
from test_direccion import SHEET, heard, make_project  # noqa: E402

RATE = 48000
PLAN_PATH = HERE.parent / "encargos" / "P-ghffwg.plan.json"
PLAN = json.loads(PLAN_PATH.read_text())
MARKS = {m["id"]: m["segundo"] for m in PLAN["marcas"]}
GOOD = {"lufs": -14.0, "pico": -1.5, "hz": 48000, "canales": 2}
MOTIF = [76, 79, 81, 79, 84]  # mi sol la sol do


def node(*args):
    run = subprocess.run(["node", *map(str, args)], capture_output=True, text=True)
    return run.stdout + run.stderr, run.returncode


def copy_repo(folder):
    """Copia el código en folder/prototipo, con su commit: el registro de Escuchas que mira es el de esa copia, no el del repo."""
    shutil.copytree(HERE, folder / "prototipo", ignore=shutil.ignore_patterns("__pycache__", "test_*"))
    git = ["git", "-C", str(folder), "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null"]
    for args in (["init", "-q"], ["add", "prototipo"], ["commit", "-qm", "x"]):
        subprocess.run(git + args, check=True)
    return folder / "prototipo" / "ghffwg.mjs"


def mark(plan, name):
    return next(m for m in plan["marcas"] if m["id"] == name)


class Plan(unittest.TestCase):
    def check(self, change):
        plan = copy.deepcopy(PLAN)
        change(plan)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "plan.json"
            path.write_text(json.dumps(plan))
            return node(HERE / "plan.mjs", path)

    def refused(self, change, reason):
        text, code = self.check(change)
        self.assertEqual(code, 1, text)
        self.assertIn(reason, text)

    def test_the_request_plan_passes(self):
        self.assertEqual(node(HERE / "plan.mjs", PLAN_PATH), ("el plan pasa\n", 0))

    def test_marks_in_order_and_inside(self):
        self.refused(lambda p: mark(p, "balanza2").update(segundo=9), "marca balanza2 fuera de orden")
        self.refused(lambda p: mark(p, "cierre").update(segundo=71), "marca cierre fuera de la duración")

    def test_silences(self):
        self.refused(lambda p: p["silencios"][1].update(desde_s=44), "se solapa")
        self.refused(lambda p: p["silencios"][1].update(hasta_s=71), "silencio 58.8-71 fuera de la duración")

    def test_tramos_cover_everything(self):
        self.refused(lambda p: p["plan"]["tramos"][1].update(desde_s=10), "dejan un hueco")
        self.refused(lambda p: p["plan"]["tramos"].pop(), "no llegan hasta 70.4")

    def test_every_mark_has_a_beat(self):
        self.refused(lambda p: p.update(margen_s=0.05), "sin pulso a menos de 0.05 s")
        # La marca de 63,6 está a 0,29 s de su pulso: pasa con 0,3 y no si es exacta.
        self.refused(lambda p: mark(p, "resolucion").update(exacta=True), "marca resolucion sin pulso a menos de 0.05 s")

    def test_bpm(self):
        self.refused(lambda p: p["plan"]["tramos"][0].update(bpm=92), "son 90.9 BPM, no 92")
        self.refused(lambda p: p["plan"]["tramos"][0].update(compases=4, bpm=72.7), "se aleja más del 6 %")

    def test_measures(self):
        self.refused(lambda p: p["medidas"].pop("cola_db"), "medidas.cola_db falta")
        self.refused(lambda p: p.pop("medidas"), "medidas.lufs falta")
        self.refused(lambda p: p["medidas"].update(pico_dbtp="-1"), "medidas.pico_dbtp falta o no es un número")

    def test_the_generator_refuses_a_bad_plan(self):
        for change, reason in ((lambda p: mark(p, "cierre").update(segundo=71), "fuera de la duración"),
                               (lambda p: p["marcas"].remove(mark(p, "cita")), "falta la marca cita")):
            plan = copy.deepcopy(PLAN)
            change(plan)
            with tempfile.TemporaryDirectory() as folder:
                path, out = Path(folder) / "plan.json", Path(folder) / "salida"
                path.write_text(json.dumps(plan))
                text, code = node(HERE / "ghffwg.mjs", out, path)
                self.assertEqual(code, 2, text)
                self.assertIn(reason, text)
                self.assertFalse(out.exists())


class Door(unittest.TestCase):
    def test_the_request_is_refused_until_the_person_chooses(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "salida"
            order = make_project(folder, dict(SHEET, id="P-ghffwg", eleccion=None), (), "P-ghffwg")
            planned = order.with_name("plan.json")
            planned.write_text(PLAN_PATH.read_text())
            text, code = node(HERE / "ghffwg.mjs", out, planned)
            self.assertEqual(code, 3, text)
            self.assertIn("No se genera la pieza entera de P-ghffwg", text)
            self.assertIn("falta la `eleccion`", text)
            self.assertFalse(out.exists())

    def test_the_rejected_waltz_is_refused_whatever_is_chosen(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            order = make_project(folder, dict(SHEET, id="P-ghffwg"), [heard(encargo="P-ghffwg")], "P-ghffwg")
            script, planned = copy_repo(folder), order.with_name("plan.json")
            for origin, reason in ((None, "no nace de ninguna Muestra"), ("a", "nace de la muestra «a» y la elegida es «c»")):
                planned.write_text(json.dumps({**PLAN, **({"muestra": origin} if origin else {})}))
                text, code = node(script, folder / "salida", planned)
                self.assertEqual(code, 3, text)
                self.assertIn(reason, text)
                # Es lo único que falta.
                self.assertEqual(text.count("\n- "), 1, text)
                self.assertFalse((folder / "salida").exists())


class Music(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.folder = Path(folder.name)
        cls.out = cls.folder / "salida"
        # La pieza entera pide su Dirección: una copia del código y del plan, que aquí sí nace de la muestra elegida.
        order = make_project(cls.folder, dict(SHEET, id="P-ghffwg"), [heard(encargo="P-ghffwg")], "P-ghffwg")
        planned = order.with_name("plan.json")
        planned.write_text(json.dumps({**PLAN, "muestra": "c"}))
        text, code = node(copy_repo(cls.folder), cls.out, planned)
        cls.text = text
        if code:
            raise AssertionError(f"ghffwg.mjs ha fallado:\n{text}")
        cls.card = json.loads((cls.out / "P-ghffwg.ficha.json").read_text())
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(cls.out / "P-ghffwg.wav"), "-f", "f32le", "-"], capture_output=True, check=True).stdout
        cls.audio = array.array("f", raw)

    def problems(self, change=lambda a: a, measured=GOOD):
        audio = array.array("f", self.audio)
        audio = change(audio)
        raw, wav = self.folder / "mal.raw", self.folder / "mal.wav"
        raw.write_bytes(audio.tobytes())
        tomas.ffmpeg("-f", "f32le", "-ar", str(RATE), "-ac", "2", "-i", raw, "-c:a", "pcm_f32le", wav)
        text, code = node(HERE / "ghffwg.mjs", "--revisar", PLAN_PATH, wav, json.dumps(measured))
        self.assertEqual(code, 0, text)
        return "; ".join(json.loads(text))

    @staticmethod
    def paint(begin, end, value):
        """Cambia cada muestra entre dos segundos por value(segundo, muestra)."""
        def change(audio):
            for i in range(int(begin * RATE) * 2, min(len(audio), int(end * RATE) * 2)):
                audio[i] = value(i // 2 / RATE, audio[i])
            return audio
        return change

    @staticmethod
    def tone(t, x):
        return x + 0.1 * math.sin(2 * math.pi * 440 * t)

    def test_files_and_card(self):
        data = self.card["audios"]
        self.assertEqual(list(data), ["P-ghffwg"])
        self.assertEqual(data["P-ghffwg"]["descartada_por"], [])
        for kind in ("wav", "mp3"):
            self.assertEqual(data["P-ghffwg"]["huellas"][kind], tomas.sha256(self.out / f"P-ghffwg.{kind}"))
        self.assertEqual((self.card["peticion"], self.card["version_marcas"], self.card["marcas"]), ("P-ghffwg", PLAN["version_marcas"], MARKS))
        self.assertAlmostEqual(len(self.audio) / 2 / RATE, 70.4, delta=0.05)

    def test_warnings_are_printed_and_do_not_block(self):
        self.assertIn("aviso voces_dobladas (no bloquea): «caja» y «piano_melodia» se doblan", self.text)

    def test_good_audio_passes(self):
        self.assertEqual(self.problems(), "")

    def test_format_and_levels(self):
        for measured, reason in ((dict(GOOD, hz=44100), "formato 44100 Hz"), (dict(GOOD, lufs=-16), "volumen -16"), (dict(GOOD, pico=-0.9), "pico -0.9")):
            self.assertIn(reason, self.problems(measured=measured))

    def test_wrong_length(self):
        self.assertIn("dura 70.20 s", self.problems(lambda a: a[:int(70.2 * RATE) * 2]))

    def test_attack_in_a_silence(self):
        self.assertIn("ataque nuevo en el silencio", self.problems(self.paint(43.6, 44.2, self.tone)))

    def test_attack_right_at_the_start_of_a_silence(self):
        for begin in (42.4, 58.8):
            bad = self.problems(self.paint(begin, begin + 0.3, lambda t, x: x + 0.2 * math.sin(2 * math.pi * 440 * t)))
            self.assertIn("ataque nuevo en el silencio, en %.2f" % begin, bad)

    def test_a_silent_ending_is_not_a_tail(self):
        self.assertIn("hueco de 67.00", self.problems(self.paint(67, 70.5, lambda t, x: 0.0)))

    def test_a_dry_cut_is_not_a_decay(self):
        self.assertIn("se corta en seco en 42.4", self.problems(self.paint(42.4, 44.8, lambda t, x: 0.0)))

    def test_a_silence_that_never_fades(self):
        self.assertIn("el silencio de 58.8 s no llega a apagarse", self.problems(self.paint(58.8, 59.9, self.tone)))

    def test_an_undeclared_gap(self):
        self.assertIn("hueco de 30.0", self.problems(self.paint(30, 31.1, lambda t, x: 0.0)))

    def test_the_tail(self):
        self.assertIn("la cola no se apaga", self.problems(self.paint(70, 70.5, self.tone)))

    def notes(self, kind, begin, end):
        return [(t, m) for t, m in sorted(self.card["propuestas"]["P-ghffwg"]["notas"][kind]) if begin - 1e-3 <= t < end - 1e-3]

    def test_motif_and_mirror_at_the_start_and_clean_at_28(self):
        for begin, end in ((0, MARKS["balanza1"]), (MARKS["reescribe"], MARKS["moneda"])):
            self.assertEqual([m for _, m in self.notes("caja", begin, end)], MOTIF + MOTIF[::-1], begin)

    def test_one_note_out_of_place_on_each_scale(self):
        heard = self.notes("caja", MARKS["balanza1"], MARKS["juntas"])
        scale = {0, 2, 4, 5, 7, 9, 11}
        wrong = [t for t, m in heard if m % 12 not in scale]
        self.assertEqual(wrong, [MARKS["balanza1"], MARKS["balanza2"], MARKS["balanza3"]])

    def test_suspended_without_resolving(self):
        heard = self.notes("caja", MARKS["juntas"], MARKS["reescribe"]) + self.notes("piano", MARKS["juntas"], MARKS["reescribe"])
        self.assertNotEqual(max(heard)[1] % 12, 0)

    def test_only_arpeggio_then_very_little(self):
        self.assertEqual(self.notes("caja", MARKS["moneda"], MARKS["cita"]), [])
        self.assertEqual(self.notes("piano", MARKS["detras"], MARKS["pregunta"]), [])
        loose = self.notes("piano", MARKS["pregunta"], MARKS["cita"])
        self.assertTrue(loose)
        self.assertLess(len(loose) / (MARKS["pausa"] - MARKS["pregunta"]), 1)
        self.assertEqual(self.notes("piano", MARKS["pausa"], MARKS["cita"]), [])

    def test_box_alone_then_the_whole_motif_resolved(self):
        self.assertTrue(self.notes("caja", MARKS["cita"], MARKS["resolucion"]))
        self.assertEqual(self.notes("piano", MARKS["cita"], MARKS["resolucion"]), [])
        self.assertEqual([m for _, m in self.notes("caja", MARKS["resolucion"], MARKS["cierre"])], MOTIF)


if __name__ == "__main__":
    unittest.main()
