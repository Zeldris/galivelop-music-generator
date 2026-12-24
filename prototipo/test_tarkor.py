import copy
import hashlib
import inspect
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import arreglos
import direccion
import sonido
import tarkor
import tribu
import voz

ORDER = json.loads(tarkor.ENCARGO.read_text())


class Order(unittest.TestCase):
    def changed(self, **change):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / tarkor.ENCARGO.name
        path.write_text(json.dumps({**ORDER, **change}))
        sheet = tarkor.ENCARGO.with_name("P-ghffwg.direccion.json")
        (path.parent / sheet.name).write_text(sheet.read_text())
        return path

    def test_the_real_order_passes_the_gate(self):
        self.assertEqual(tarkor.read_order()["muestra"], tarkor.SAMPLE)

    def test_the_gate_refuses_another_sample(self):
        with self.assertRaisesRegex(SystemExit, "la elegida es «muestra-9»"):
            tarkor.read_order(self.changed(muestra="muestra-8"))

    def test_another_order_or_other_marks_stop(self):
        with self.assertRaisesRegex(SystemExit, "`id` tiene que ser"):
            tarkor.read_order(self.changed(id="P-otro"))
        for name, second, why in (("moneda", 37.0, "primera parte"), ("pregunta", 45.0, "la muestra acaba en")):
            with self.subTest(name), self.assertRaisesRegex(SystemExit, why):
                tarkor.read_order(self.changed(marcas={**ORDER["marcas"], name: second}))
        with self.assertRaisesRegex(SystemExit, "segunda parte no son"):
            tarkor.read_order(self.changed(marcas={**ORDER["marcas"], "otra": 65.0}))

    def test_a_closed_gate_stops_make_before_anything_else(self):
        with mock.patch.object(direccion, "refusal", return_value="la puerta dice no"), mock.patch.object(voz, "check_video") as video, \
             mock.patch.object(tempfile, "mkdtemp") as folder, self.assertRaisesRegex(SystemExit, "la puerta dice no"):
            tarkor.make("base", "salida", "video.mp4")
        video.assert_not_called()
        folder.assert_not_called()


class Score(unittest.TestCase):
    def test_the_score_passes(self):
        tarkor.check_score()

    def test_the_notes_are_those_of_the_plan(self):
        """Las filas de la tabla de `docs/tasks/P-ghffwg.md`, leídas de allí."""
        plan = (tarkor.ENCARGO.parent.parent / "docs/tasks/P-ghffwg.md").read_text().split("## Pieza entera desde", 1)[1]
        for name, block in tarkor.BLOCKS.items():
            for voice in ("canto", "respuesta"):
                for note in block["voces"].get(voice, []):
                    if note[1] != tarkor.CLOSE:                 # el cierre va escrito con palabras
                        with self.subTest(name=name, note=note):
                            self.assertIn("({},{},{})".format(*note), plan)
        self.assertEqual((tarkor.MOTIF[-1][0], tarkor.BACKWARDS[-1][0]), (74, 50))

    def test_a_broken_mirror_stops(self):
        for name, value, why in (("BACKWARDS", tarkor.BACKWARDS[:-1] + [(53, 38, 2)], "leído del final"),
                                 ("BACKWARDS", [(62, 32, 1)] + tarkor.BACKWARDS[1:], "a la vez"),
                                 ("MOTIF_HITS", tarkor.MOTIF_HITS[:2] + tarkor.MOTIF_HITS[3:], "no se leen igual")):
            with self.subTest(why), mock.patch.object(tarkor, name, value), self.assertRaisesRegex(ValueError, why):
                tarkor.check_score()

    def test_the_pause_and_the_lines_are_watched(self):
        for note, why in (((57, 20, 3), "pasa del pulso 22"), ((57, 18.5, 1), "pisa la siguiente")):
            blocks = copy.deepcopy(tarkor.BLOCKS)
            blocks["pregunta"]["voces"]["canto"].append(note)
            with self.subTest(why), mock.patch.object(tarkor, "BLOCKS", blocks), self.assertRaisesRegex(ValueError, why):
                tarkor.check_score()


class Times(unittest.TestCase):
    def test_a_note_starts_on_every_mark_except_the_pause(self):
        notes, _ = tarkor.starts(ORDER)
        for name, second in ORDER["marcas"].items():
            if name != "pausa":
                with self.subTest(name):
                    self.assertLess(min(abs(b - second) for b in notes), 1e-6)

    def test_nothing_starts_in_the_silences_and_it_would_be_seen(self):
        notes, hits = tarkor.starts(ORDER)
        tarkor.check_silences(ORDER, notes + hits)
        for second in (43.0, 59.0):
            with self.subTest(second), self.assertRaisesRegex(SystemExit, "empieza algo"):
                tarkor.check_silences(ORDER, notes + [second])

    def test_everything_is_let_go_well_before_the_pause(self):
        last = max(stop for notes in tarkor.perform("pregunta", ORDER).values() for *_, stop in notes)
        self.assertLess(44.8 + last, ORDER["marcas"]["pausa"] - 1)

    def test_every_drum_is_known_and_the_question_is_the_softest(self):
        loud = {name: [v for _, v, _, _ in block["golpes"]] for name, block in tarkor.BLOCKS.items()}
        self.assertTrue(all(h[0] in tribu.DRUMS for block in tarkor.BLOCKS.values() for h in block["golpes"]))
        self.assertLess(max(loud["pregunta"]), min(loud["motivo"]))
        self.assertEqual(loud["cita"], [])


class SampleUntouched(unittest.TestCase):
    """Los parámetros que `tarkor.py` pidió a `tribu.py` no cambian lo que suena sin ellos."""

    def test_the_default_performance_is_the_one_that_was_heard(self):
        # Huellas sacadas del commit 63bfc92, antes de que hubiera parámetros.
        for name, print_of in (("muestra-8", "0cef123a71ed235c"), ("muestra-9", "6c1aa4f309b56f76")):
            played = {v: [(a, b, round(c, 6), round(d, 6)) for a, b, c, d in notes] for v, notes in tribu.perform(tribu.PIECES[name]).items()}
            with self.subTest(name):
                self.assertEqual(hashlib.sha256(repr(played).encode()).hexdigest()[:16], print_of)

    def test_the_defaults_of_the_drums(self):
        def default(function, name):
            return inspect.signature(function).parameters[name].default
        self.assertEqual((default(tribu.one_hit, "fade_out"), default(tribu.drum_bus, "fade_out")), (0, 0))
        self.assertEqual(default(tribu.drum_bus, "seconds"), tribu.FADE[1])
        self.assertIs(default(tribu.drum_bus, "clock"), tribu.CLOCK)
        self.assertIs(default(tribu.drum_bus, "anchors"), tribu.ANCHORS)
        self.assertIsNone(default(tribu.inside, "pieces"))


class Folder(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.out = Path(folder.name) / "pieza"

    def test_other_things_stop_it_even_with_redo(self):
        self.out.mkdir()
        (self.out / "muestra-9.wav").touch()
        with self.assertRaisesRegex(SystemExit, r"no son de tarkor.py \(muestra-9.wav\)"):
            tarkor.check_folder(self.out, redo=True)

    def test_a_done_piece_needs_redo(self):
        self.out.mkdir()
        tarkor.check_folder(self.out)
        (self.out / "ficha.json").touch()
        with self.assertRaisesRegex(SystemExit, "--rehacer"):
            tarkor.check_folder(self.out)
        tarkor.check_folder(self.out, redo=True)

    def test_what_a_cut_attempt_left_is_said_at_the_start(self):
        self.out.with_name(".pieza-vieja").mkdir()
        with self.assertRaisesRegex(SystemExit, "intento anterior"):
            tarkor.check_folder(self.out)


class Make(unittest.TestCase):
    """`make` de verdad, con la puerta real, y podman, ffmpeg y los medidores simulados."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.out = self.root / "pieza"
        (self.root / "base").mkdir()
        self.film = self.root / "video.mp4"
        self.film.write_bytes(b"video")

    def final(self, brake=2.0):
        return {"freno": {"maximo_db": brake}, "marcas": {n: {"s_pedido": s, "s_medido": s, "subida_db": 0.8 if n == "pausa" else 9.0} for n, s in ORDER["marcas"].items()},
                "silencios": [{"desde_s": q["desde_s"], "al_empezar_db": -90.0 if q["desde_s"] > 50 else 9.0, "al_acabar_db": -90.0} for q in ORDER["silencios"]], "ultimos_0_1_s_db": -120.0,
                "nivel_por_tramo_db": {"pregunta": -8.0, "cita": -10.0, "resolucion": 0.0}, "perdida_en_mono_db": 1.0}

    def run_make(self, redo=False, during=lambda: None, samples=3379200, lufs=None, peak=-1.2, brake=lambda gain: 2.0, same=-140.0, final=None, renders=None):
        gains, renders = [], iter(renders or ["igual", "igual"])

        def in_image(base, work, chosen, step, *rest):
            if step == "dentro":
                (work / "entera.f32.wav").write_text(next(renders))
                (work / "medidas.json").write_text(json.dumps({"igual_que_la_muestra": {"residuo_db": same}, "dudosas": [], "muestras": {}}))
                return
            gains.append(float(rest[1]))
            (work / "frenada.f32.wav").write_text("frenada")
            (work / "final.json").write_text(json.dumps(final or self.final(brake(gains[-1]))))
            during()

        def loudness(path):
            if path.name == "entera.f32.wav":
                return {"lufs": -20.0, "pico": -4.0, "lra": 5.0}
            now = round(-20 + gains[-1], 2)
            return {"lufs": now if path.name == "frenada.f32.wav" or lufs is None else lufs, "pico": peak, "lra": 5.0}

        fakes = [(tarkor, "in_image", in_image), (sonido, "loudness", loudness), (sonido, "seconds_of", lambda _: 70.4), (tarkor, "problems", lambda _: []),
                 (arreglos, "ffmpeg", lambda *a: Path(a[-1]).write_text("audio")), (tarkor, "check_chosen", lambda _: self.film),
                 (tarkor, "format_of", lambda _: {"codec": "pcm_s24le", "hz": 48000, "canales": 2, "muestras_por_canal": samples})]
        patches = [mock.patch.object(*fake) for fake in fakes]
        for patch in patches:
            patch.start()
        try:
            return tarkor.make(self.root / "base", self.out, self.film, redo=redo)
        finally:
            for patch in patches:
                patch.stop()

    def refused(self, why, **how):
        with self.assertRaisesRegex(SystemExit, why):
            self.run_make(**how)
        self.assertEqual(sorted(p.name for p in self.root.iterdir() if p != self.out), ["base", "video.mp4"])       # sin restos
        self.assertEqual(list((self.root / "base/trabajo").iterdir()), [])

    def test_it_writes_the_four_files_and_the_card_says_what_was_measured(self):
        card = self.run_make()
        self.assertEqual({p.name for p in self.out.iterdir()}, set(tarkor.FILES))
        self.assertEqual((card["lufs"], card["lufs_pedidos"], card["pico"]), (-15.0, -15.0, -1.2))
        self.assertEqual(json.loads((self.out / "ficha.json").read_text())["sha256"][f"{tarkor.NAME}.wav"], hashlib.sha256(b"audio").hexdigest())

    def test_what_is_out_of_range_is_not_written(self):
        for why, how in (("la duración es", {"samples": 3379199}), ("sale a -15.4 LUFS", {"lufs": -15.4}), ("el pico es -0.9", {"peak": -0.9}),
                         ("no es la muestra elegida", {"same": -90.0}), ("no dan lo mismo", {"renders": ["uno", "otro"]})):
            with self.subTest(why):
                self.refused(why, **how)
                self.assertFalse(self.out.exists())

    def test_marks_silences_and_levels_out_of_range_stop(self):
        def late(f): f["marcas"]["cita"]["s_medido"] = 60.3
        def flat(f): f["marcas"]["cita"]["subida_db"] = 1.0
        def loud(f): f["silencios"][1]["al_acabar_db"] = -40.0
        def late_pause(f): f["silencios"][1]["al_empezar_db"] = -40.0
        def ringing(f): f["ultimos_0_1_s_db"] = -30.0
        def level(f): f["nivel_por_tramo_db"]["pregunta"] = -4.0
        for change, why in ((late, "marca «cita»"), (flat, "marca «cita»"), (loud, "el silencio de 58.8 s acaba"), (late_pause, "aún suena algo"), (ringing, "no se ha apagado"), (level, "tramo «pregunta»")):
            final = self.final()
            change(final)
            with self.subTest(change.__name__):
                self.refused(why, final=final)

    def test_something_starting_in_a_silence_stops_before_rendering(self):
        with mock.patch.object(tarkor, "starts", return_value=([59.0], [])), self.assertRaisesRegex(SystemExit, "empieza algo"):
            self.run_make()
        self.assertFalse((self.root / "base/trabajo").exists())

    def test_too_much_brake_lowers_the_volume_instead_of_forcing(self):
        card = self.run_make(brake=lambda gain: gain - 0.5)          # a -15 (5 dB más) pide 4,5
        self.assertEqual((card["lufs_pedidos"], card["freno"]["maximo_db"]), (-16.0, 3.5))
        self.assertEqual(card["freno_maximo_por_volumen_db"], {"-15.0": 4.5, "-16.0": 3.5})
        self.refused("basta con frenar", brake=lambda gain: 9.0, redo=True)

    def test_something_saved_there_during_the_render_is_kept(self):
        for name, why in (("nota.txt", "cosas que no son"), ("pieza-1.wav", "ya está la pieza")):
            def save():
                self.out.mkdir(exist_ok=True)
                (self.out / name).write_text("de otro")
            with self.subTest(name):
                self.refused(why, during=save)
                self.assertEqual((self.out / name).read_text(), "de otro")
                (self.out / name).unlink()

    def test_it_does_not_write_inside_the_repo(self):
        self.out = Path(tarkor.__file__).resolve().parent / "salida-que-no-debe-existir"
        with self.assertRaisesRegex(SystemExit, "dentro del repo"):
            self.run_make()
        self.assertFalse(self.out.exists())


class Door(unittest.TestCase):
    def test_the_steps_inside_are_only_for_the_image(self):
        for step in ("dentro", "frenar"):
            with self.subTest(step), self.assertRaisesRegex(SystemExit, "solo corre dentro de la imagen"):
                tarkor.main([step, "--trabajo", "x"])

    def test_only_the_chosen_wav_is_compared(self):
        with tempfile.NamedTemporaryFile() as other, self.assertRaisesRegex(SystemExit, "no es la muestra-9 que eligió"):
            tarkor.check_chosen(other.name)


if __name__ == "__main__":
    unittest.main()
