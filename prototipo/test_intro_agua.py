import importlib.util
import json
import shutil
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))     # para correrlo también desde la raíz
import intro_agua  # noqa: E402

NUMPY = bool(importlib.util.find_spec("numpy") and importlib.util.find_spec("scipy"))
MARKS = (("G", 7.81, 0.43), ("A", 8.37, 0.49), ("L", 8.93, 0.53), ("I", 9.68, 0.56), ("V", 10.03, 0.59),
         ("E", 10.57, 0.65), ("L", 11.11, 0.67), ("O", 11.63, 0.72), ("P", 12.13, 0.75))


def good_report():
    return {"que": intro_agua.WHAT, "mar_en_calma_dbfs": -37.0, "sucesos_en_calma": [],
            "subida_ola_db": [-40.0, -38.0, -36.0, -34.0, -32.0, -30.0, -28.0, -26.0, -24.0],
            "roturas": [{"letra": n, "marca": m, "desvio_ms": 3.0, "subida_db": 20.0, "sobre_mar_db": 12.0} for n, m, _ in MARKS],
            "pistas": {name: {"tonos_sueltos": [], "pico_dbfs": -9.0} for name in intro_agua.STEMS}}


class Table(unittest.TestCase):
    def test_the_nine_letters_have_the_marks_and_places_of_the_record(self):
        self.assertEqual(tuple(row[:3] for row in intro_agua.LETTERS), MARKS)

    def test_the_length_is_that_of_the_539_frames_at_24_fps(self):
        self.assertEqual((intro_agua.FRAMES, intro_agua.FPS, intro_agua.SIZE), (539, 24, 1078000))

    def test_no_two_breaks_sound_alike_and_g_and_i_are_the_biggest(self):
        takes = [row[4] for row in intro_agua.LETTERS]
        self.assertEqual(len(set(takes)), 9)
        big = [row[3] for row in intro_agua.LETTERS if row[0] in intro_agua.BIG]
        self.assertGreater(min(big), max(row[3] for row in intro_agua.LETTERS if row[0] not in intro_agua.BIG))

    def test_every_recording_is_in_the_catalogue_with_a_free_licence_and_no_gulls(self):
        sources = intro_agua.procedencia.load()["fuentes"]
        for stem in intro_agua.STEMS:
            for name in intro_agua.sources_of(stem):
                with self.subTest(name):
                    self.assertIn(sources[name]["licencia"], ("CC0-1.0", "PDM-1.0", "dominio-publico"))
        self.assertNotIn("gaviota", intro_agua.sources_of("agua"))


class Problems(unittest.TestCase):
    def one(self, **change):
        report = good_report()
        report["roturas"][3].update(change)
        return "; ".join(intro_agua.problems(report))

    def test_a_good_report_has_none(self):
        self.assertEqual(intro_agua.problems(good_report()), [])

    def test_a_late_a_quiet_and_a_loud_break_are_told_with_their_letter(self):
        self.assertRegex(self.one(desvio_ms=-25.0), r"^I \(9.68 s\): la rotura cae a -25.0 ms")
        self.assertRegex(self.one(sobre_mar_db=9.0), "9.0 dB sobre el mar")
        self.assertRegex(self.one(sobre_mar_db=14.5), "14.5 dB sobre el mar")

    def test_a_maximum_that_does_not_rise_is_no_break(self):
        self.assertRegex(self.one(subida_db=2.0), "no hay rotura")

    def test_a_loose_tone_is_told(self):
        report = good_report()
        report["pistas"]["mar"]["tonos_sueltos"] = [(1.0, 1200)]
        self.assertRegex(intro_agua.problems(report)[0], "mar: tonos sueltos")

    def test_an_event_with_pitch_in_the_calm_sea_is_told(self):
        report = good_report()
        report["sucesos_en_calma"] = [(6.44, 1230)]
        self.assertRegex(intro_agua.problems(report)[0], "mar: sucesos con tono")

    def test_a_wave_that_falls_back_or_hardly_grows_is_told(self):
        for levels in ([-40, -33, -41, -34, -32, -30, -28, -26, -24], [-30.0] * 9):
            report = good_report()
            report["subida_ola_db"] = levels
            self.assertRegex("; ".join(intro_agua.problems(report)), "la ola no crece")


def own_folder(folder, what=intro_agua.WHAT):
    (folder / "pistas").mkdir(parents=True)
    (folder / "pistas" / "medidas.json").write_text(json.dumps({"que": what}))
    (folder / "pistas" / "agua.wav").write_bytes(b"x")


class Folder(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder, True)

    def refused(self, out, why):
        with self.assertRaisesRegex(SystemExit, why):
            intro_agua.check_folder(out, redo=True)

    def test_a_new_an_empty_and_an_own_folder_with_redo_are_accepted(self):
        intro_agua.check_folder(self.folder / "nueva")
        intro_agua.check_folder(self.folder)
        own_folder(self.folder / "mia")
        intro_agua.check_folder(self.folder / "mia", redo=True)
        with self.assertRaisesRegex(SystemExit, "--rehacer"):
            intro_agua.check_folder(self.folder / "mia")

    def test_foreign_names_a_file_and_the_repo_are_refused(self):
        own_folder(self.folder / "a")
        (self.folder / "a" / "otro.txt").write_text("ajeno")
        self.refused(self.folder / "a", "no son de intro_agua")
        self.refused(self.folder / "a" / "otro.txt", "no es una carpeta")
        self.refused(Path(intro_agua.__file__).parent / "salida", "dentro del repo")

    def test_the_right_names_of_the_wrong_type_are_refused(self):
        own_folder(self.folder / "a")
        (self.folder / "a" / "pistas" / "mar.wav").mkdir()
        self.refused(self.folder / "a", "por el tipo")
        own_folder(self.folder / "b")
        (self.folder / "b" / "pistas" / "mar.wav").symlink_to(self.folder / "a")
        self.refused(self.folder / "b", "por el tipo")
        (self.folder / "c").mkdir()
        (self.folder / "c" / "pistas").write_text("ajeno")
        self.refused(self.folder / "c", "por el tipo")

    def test_the_right_names_without_its_own_measures_are_refused(self):
        own_folder(self.folder / "a", what="otra cosa")
        self.refused(self.folder / "a", "medidas.json")
        (self.folder / "a" / "pistas" / "medidas.json").unlink()
        self.refused(self.folder / "a", "medidas.json")

    def test_a_copy_left_by_an_earlier_try_stops_it_before_anything(self):
        (self.folder / ".salida-vieja").mkdir()
        with mock.patch.object(intro_agua, "recordings", side_effect=AssertionError("llegó a mirar las grabaciones")):
            with self.assertRaisesRegex(SystemExit, "copia de un intento anterior"):
                intro_agua.make(self.folder / "salida")


def write_wav(path, frames):
    with wave.open(str(path), "wb") as f:
        f.setnchannels(2)
        f.setsampwidth(3)
        f.setframerate(48000)
        f.writeframes((b"\0\0\x10" * 2 + b"\0\0\xf0" * 2) * (frames // 2))


def noise_clips():
    """{recorte: señal} de ruido inventado, del largo que pide la tabla: cada rotura es un golpe de agua que cae."""
    import numpy as np
    rng = np.random.default_rng(1)
    clips = {}
    for name, (_, start, end) in intro_agua.cuts().items():
        x = rng.standard_normal((round((end - start) * 48000), 2)) * 0.05
        if name.startswith("rotura"):
            t = np.arange(len(x)) / 48000 - 0.2
            x *= (0.02 + np.where(t < 0, 0, 10 * np.exp(-np.maximum(t, 0) * 9)))[:, None]
        clips[name] = x
    return clips


@unittest.skipUnless(shutil.which("ffmpeg"), "sin ffmpeg")
class Make(unittest.TestCase):
    """`make` con el ffmpeg de verdad y `podman` doblado: con numpy corre `inside` sobre recortes de ruido; sin él, deja unas pistas inventadas.
    Las grabaciones son otras de un décimo."""

    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.out, self.audio = self.folder / "salida", self.folder / "audio"
        self.audio.mkdir()
        self.catalogue = intro_agua.procedencia.load()
        for name in intro_agua.sources_of("agua"):
            write_wav(self.audio / f"{name}.wav", 4800)
            self.catalogue["fuentes"][name] = {**self.catalogue["fuentes"][name], "archivo": f"{name}.wav",
                                               "sha256": intro_agua.procedencia.file_hash(self.audio / f"{name}.wav")}

    def make(self, during=lambda: None, redo=False):
        real = intro_agua.subprocess.run

        def run(args, *rest, **kwargs):
            if args[0] != "podman":
                return real(args, *rest, **kwargs)
            work = Path(args[args.index("--trabajo") + 1])
            if NUMPY:
                from scipy.io import wavfile
                for name, x in noise_clips().items():          # las grabaciones de un décimo no dan para los recortes
                    wavfile.write(work / f"corte-{name}.wav", 48000, x.astype("float32"))
                intro_agua.inside(work)          # la señal de verdad
            else:
                for name in intro_agua.STEMS:
                    write_wav(work / f"{name}.f64.wav", intro_agua.SIZE)
                (work / "medidas.json").write_text(json.dumps(good_report()))
            self.before = json.loads((work / "medidas.json").read_text())
            during()
        # El ruido inventado se queda 1 dB corto del margen que se pide a las grabaciones: se ensancha solo aquí.
        with mock.patch.object(intro_agua.subprocess, "run", run), mock.patch.object(intro_agua, "OVER_SEA_DB", (8.0, 14.0)):
            return intro_agua.make(self.out, redo, self.audio, self.catalogue)

    def test_it_leaves_the_four_stems_of_the_exact_length_with_their_sources_and_can_redo(self):
        self.make()
        self.assertEqual({str(p.relative_to(self.out)) for p in self.out.rglob("*")}, intro_agua.outputs())
        for name in intro_agua.STEMS:
            with wave.open(str(self.out / "pistas" / f"{name}.wav")) as f:
                self.assertEqual((f.getframerate(), f.getsampwidth(), f.getnchannels(), f.getnframes()), (48000, 3, 2, 1078000), name)
        delivery = json.loads((self.out / "pistas" / "fuentes.json").read_text())
        self.assertEqual(intro_agua.procedencia.delivery_problems(delivery, self.catalogue)[0], [])
        self.make(redo=True)

    def test_the_measures_say_the_levels_of_what_is_written(self):
        with mock.patch.object(intro_agua, "CEILING_DBTP", -40.0):          # obliga a bajar la ganancia
            self.make()
        got = json.loads((self.out / "pistas" / "medidas.json").read_text())
        self.assertLess(got["ganancia_db"], -20)
        self.assertAlmostEqual(got["mar_en_calma_dbfs"], self.before["mar_en_calma_dbfs"] + got["ganancia_db"], delta=0.06)
        self.assertAlmostEqual(got["pistas"]["agua"]["pico_dbfs"], self.before["pistas"]["agua"]["pico_dbfs"] + got["ganancia_db"], delta=0.06)

    def test_what_arrives_while_it_runs_is_not_overwritten(self):
        def arrives():
            self.out.mkdir()
            (self.out / "ajeno.txt").write_text("de otro")
        with self.assertRaisesRegex(SystemExit, "no son de intro_agua"):
            self.make(arrives, redo=True)
        self.assertEqual([p.name for p in self.out.iterdir()], ["ajeno.txt"])

    def test_a_recording_that_is_not_the_one_in_the_catalogue_is_refused(self):
        (self.audio / "chapuzon.wav").write_bytes(b"otra")
        with self.assertRaisesRegex(SystemExit, "no es la grabación del catálogo"):
            self.make()
        self.assertFalse(self.out.exists())


@unittest.skipUnless(NUMPY, "sin numpy y scipy")
class Signal(unittest.TestCase):
    """Las pistas montadas sobre ruido inventado: cada recorte de rotura es un golpe de agua que cae."""

    @classmethod
    def setUpClass(cls):
        cls.clips = noise_clips()
        cls.made = intro_agua.stems(cls.clips)
        cls.report = intro_agua.measures(cls.made)

    def test_the_four_last_exactly_end_in_silence_and_agua_is_their_sum(self):
        import numpy as np
        for name, x in self.made.items():
            self.assertEqual(x.shape, (1078000, 2), name)
            self.assertEqual(float(np.abs(x[-1]).max()), 0.0, name)
        self.assertTrue(np.allclose(self.made["agua"], self.made["mar"] + self.made["letras"] + self.made["ola"]))

    def test_each_break_falls_on_its_mark_rises_and_stands_over_the_calm_sea(self):
        for got in self.report["roturas"]:
            with self.subTest(got["letra"]):
                self.assertLessEqual(abs(got["desvio_ms"]), 20)
                self.assertGreaterEqual(got["subida_db"], 6)
                target = intro_agua.LETTERS[[m for _, m, _ in MARKS].index(got["marca"])][3]
                self.assertAlmostEqual(got["sobre_mar_db"], target, delta=3.0)

    def test_each_break_is_heard_where_the_letter_comes_out(self):
        sides = [got["lados_db"] for got in self.report["roturas"]]
        self.assertLess(sides[0], 0)          # la G, a la izquierda del centro
        self.assertGreater(sides[-1], 4)      # la P, a la derecha

    def test_the_break_is_measured_in_the_letters_and_without_them_there_is_none(self):
        import numpy as np
        flat = {**self.made, "letras": np.random.default_rng(2).standard_normal((1078000, 2)) * 0.01}
        report = intro_agua.measures(flat)
        self.assertEqual(sum("no hay rotura" in p for p in intro_agua.problems(report)), 9)

    def test_the_sea_almost_goes_while_the_beam_blinds_and_the_wave_rises_to_its_crash(self):
        import numpy as np

        def db(name, at):
            return 10 * np.log10(np.mean(self.made[name][round(at * 48000):round((at + 0.3) * 48000)] ** 2) + 1e-20)
        self.assertLess(db("mar", 3.65) - db("mar", 2.0), -15)
        self.assertLess(db("ola", 14.0), -150)
        self.assertLess(db("ola", 15.5), db("ola", 17.5))
        self.assertLess(db("ola", 17.5), db("ola", 19.5))
        self.assertLess(db("ola", 22.1), db("ola", 20.2) - 12)

    def test_a_high_tone_and_a_short_call_are_found(self):
        import numpy as np
        t = np.arange(5 * 48000) / 48000
        noise = np.random.default_rng(4).standard_normal((len(t), 2)) * 0.05
        high = noise + (0.03 * np.sin(2 * np.pi * 5000 * t) * ((t > 2) & (t < 2.4)))[:, None]
        self.assertAlmostEqual(intro_agua.tones(high)[0][1], 5000, delta=15)
        self.assertEqual(intro_agua.events(noise), [])
        call = noise + (0.012 * np.sin(2 * np.pi * 1220 * t) * ((t > 2) & (t < 2.11)))[:, None]
        found = intro_agua.events(call)
        self.assertTrue(found and abs(found[0][0] - 2) < 0.15 and abs(found[0][1] - 1220) < 30, found)

    def test_a_sea_with_a_wave_of_its_own_is_held_even(self):
        import numpy as np
        t = np.arange(intro_agua.SIZE) / 48000
        x = np.random.default_rng(5).standard_normal((len(t), 2)) * 0.02
        x *= (1 + 3 * np.exp(-((t - 16.5) / 0.5) ** 2))[:, None]
        levels = intro_agua.climb(intro_agua.even(x))
        self.assertLess(max(levels) - min(levels), 4.0)
        self.assertGreater(max(intro_agua.climb(x)) - min(intro_agua.climb(x)), 8.0)

    def test_dentro_leaves_the_four_stems_and_their_measures(self):
        from scipy.io import wavfile
        work = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, work, True)
        for name, x in self.clips.items():
            wavfile.write(work / f"corte-{name}.wav", 48000, x.astype("float32"))
        self.assertEqual(intro_agua.main(["dentro", "--trabajo", str(work)]), 0)
        self.assertEqual({p.name for p in work.glob("*.f64.wav")}, {f"{n}.f64.wav" for n in intro_agua.STEMS})
        self.assertEqual(json.loads((work / "medidas.json").read_text())["que"], intro_agua.WHAT)

    def test_a_tone_is_found_and_noise_has_none(self):
        import numpy as np
        noise = np.random.default_rng(3).standard_normal((96000, 2)) * 0.05
        self.assertEqual(intro_agua.tones(noise), [])
        tone = noise + 0.1 * np.sin(2 * np.pi * 1500 * np.arange(96000) / 48000)[:, None]
        self.assertAlmostEqual(intro_agua.tones(tone)[0][1], 1500, delta=15)


if __name__ == "__main__":
    unittest.main()
