import copy
import hashlib
import inspect
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))     # para correrlo también desde la raíz
import arreglos  # noqa: E402
import direccion  # noqa: E402
import sonido  # noqa: E402
import tarkor  # noqa: E402
import tribu  # noqa: E402
import voz  # noqa: E402

try:
    import numpy
    from scipy.io import wavfile
    from scipy.signal import resample_poly
except ImportError:
    numpy = None

ORDER = json.loads(tarkor.ENCARGO.read_text())


def plan_rows():
    """Las filas de la tabla de la pieza entera en `docs/tasks/P-ghffwg.md`, por el nombre del tramo."""
    plan = (tarkor.ENCARGO.parent.parent / "docs/tasks/P-ghffwg.md").read_text().split("## Pieza entera desde", 1)[1]
    cells = [line.split("|")[1:3] for line in plan.splitlines() if line.startswith("| ")]
    return {key: what for when, what in cells for key in ("pregunta", "cita", "motivo", "cierre") if key in when}


def written(row, who):
    """[(nota, pulso, duración)] que la fila da a «Chelos» o «Trombones»."""
    runs = re.findall(who + r"[^:.()]*: ((?:\(\d+,\d+,\d+\) ?)+)", row)
    return [tuple(map(int, t)) for run in runs for t in re.findall(r"\((\d+),(\d+),(\d+)\)", run)]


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
        """En los dos sentidos: ni sobra ni falta una nota respecto a la fila de la tabla."""
        rows = plan_rows()
        for name in ("pregunta", "cita", "motivo"):
            for voice, who in (("canto", "Chelos"), ("respuesta", "Trombones")):
                played = [n for n in tarkor.BLOCKS[name]["voces"].get(voice, []) if n[1] != tarkor.CLOSE]     # el cierre va escrito con palabras
                with self.subTest(name=name, voice=voice):
                    self.assertEqual(sorted(played, key=lambda n: n[1]), sorted(written(rows[name], who), key=lambda n: n[1]))
        self.assertRegex(rows["cierre"], r"Pulso 38: chelos en re \(74\), trombones en re \(50\), acorde D5")
        self.assertEqual([[n for n in v if n[1] == 38] for v in (tarkor.MOTIF, tarkor.BACKWARDS)], [[(74, 38, 2)], [(50, 38, 2)]])
        self.assertEqual(set(tarkor.BLOCKS["cita"]["voces"]), {"canto"})

    def test_the_bass_is_that_of_the_plan(self):
        rows = plan_rows()
        roots = {"Dm": 38, "Bb": 34, "Gm": 31, "A5": 33, "C": 36, "D5": 38}
        said = lambda name: [(roots[c], int(a), int(b) - int(a)) for c, a, b in re.findall(r"(Dm|Bb|Gm|A5|C) (\d+)-(\d+)", rows[name])]
        self.assertEqual(tarkor.BLOCKS["pregunta"]["voces"]["suelo"], said("pregunta"))
        self.assertEqual(tarkor.BLOCKS["motivo"]["voces"]["suelo"], said("motivo") + [(38, 38, 2)])
        self.assertEqual(len(said("pregunta")) + len(said("motivo")), 6)

    def test_the_tuba_and_the_choir_are_in_the_motif_only(self):
        self.assertEqual({n: set(b["voces"]) for n, b in tarkor.BLOCKS.items()},
                         {"pregunta": {"canto", "respuesta", "suelo"}, "cita": {"canto"}, "motivo": {"canto", "respuesta", "coro", "ronco", "suelo"}})
        motif = tarkor.BLOCKS["motivo"]["voces"]
        self.assertEqual(motif["ronco"], [(38, 32, 4), (36, 36, 2), (38, 38, 2)])
        self.assertEqual(sorted(motif["coro"], key=lambda n: (n[1], n[0])),
                         [(45, 32, 4), (50, 32, 4), (53, 32, 4), (43, 36, 2), (48, 36, 2), (52, 36, 2), (45, 38, 2), (50, 38, 2), (57, 38, 2)])
        self.assertEqual([p[:2] for p in tarkor.parts_of(tarkor.BLOCKS["motivo"]) if p[0] == "ronco"], [("ronco", "tuba")])

    def test_the_hits_and_the_forces_are_those_that_were_heard(self):
        soft = [h for bar in (0, 4, 8, 12, 16) for h in (("mano", 44, bar, 0.0), ("mano", 40, bar + 1.5, 0.0), ("tronco", 46, bar + 3, 0.6 if bar % 8 else -0.6))]
        self.assertEqual(tarkor.BLOCKS["pregunta"]["golpes"], soft)
        self.assertEqual(tarkor.BLOCKS["cita"]["golpes"], [])
        self.assertEqual(sorted(tarkor.BLOCKS["motivo"]["golpes"], key=lambda h: (h[2], h[0])),
                         [("bombo", 90, 32, 0.0), ("maza", 94, 32, 0.0), ("tronco", 66, 33, -0.6), ("mano", 82, 34, -0.5), ("mano", 82, 36, 0.5),
                          ("tronco", 66, 37, 0.6), ("bombo", 97, 38, 0.0), ("maza", 97, 38, 0.0)])
        self.assertEqual({n: b["fuerza"] for n, b in tarkor.BLOCKS.items()},
                         {"pregunta": ((0, 50), (22, 50)), "cita": ((26, 48), (32, 48)), "motivo": ((32, 86), (37, 94), (38, 100))})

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

    def order(self, accepted=None):
        """El encargo real, en otra carpeta, con la excepción de volumen que se diga o sin ninguna."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        medidas = {k: v for k, v in ORDER["medidas"].items() if k != "lufs_aceptado"}
        if accepted is not None:
            medidas["lufs_aceptado"] = accepted
        path = Path(folder.name) / tarkor.ENCARGO.name
        path.write_text(json.dumps({**ORDER, "medidas": medidas}))
        sheet = tarkor.ENCARGO.with_name("P-ghffwg.direccion.json")
        (path.parent / sheet.name).write_text(sheet.read_text())
        return path

    def run_make(self, redo=False, during=lambda: None, samples=3379200, lufs=None, peak=-1.2, brake=lambda gain: 2.0, same=-140.0, final=None, renders=None,
                 encargo=None, extra=(), measured=None):
        gains, renders, self.ffmpegs = [], iter(renders or ["igual", "igual"]), []
        encargo = encargo or self.order()

        def ffmpeg(*a):
            self.ffmpegs.append([str(x) for x in a])
            Path(a[-1]).write_text("audio")

        def in_image(base, work, chosen, step, *rest):
            if step == "dentro":
                (work / "entera.f32.wav").write_text(next(renders))
                (work / "medidas.json").write_text(json.dumps({"igual_que_la_muestra_antes_del_freno": {"residuo_db": same}, "dudosas": [], "muestras": {}}))
                return
            gains.append(float(rest[1]))
            (work / "frenada.f32.wav").write_text("frenada")
            (work / "final.json").write_text(json.dumps(final or self.final(brake(gains[-1]))))
            during()

        def loudness(path):
            if path.name == "entera.f32.wav":
                return {"lufs": -20.0, "pico": -4.0, "lra": 5.0}
            now = round(-20 + gains[-1], 2) if measured is None else measured
            return {"lufs": now if path.name == "frenada.f32.wav" or lufs is None else lufs, "pico": peak, "lra": 5.0}

        fakes = [(tarkor, "in_image", in_image), (sonido, "loudness", loudness), (sonido, "seconds_of", lambda _: 70.4), (tarkor, "problems", lambda _: []),
                 (arreglos, "ffmpeg", ffmpeg), (tarkor, "check_chosen", lambda _: self.film),
                 (tarkor, "format_of", lambda _: {"codec": "pcm_s24le", "hz": 48000, "canales": 2, "muestras_por_canal": samples}), *extra]
        patches = [mock.patch.object(*fake) for fake in fakes]
        for patch in patches:
            patch.start()
        try:
            return tarkor.make(self.root / "base", self.out, self.film, encargo=encargo, redo=redo)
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
        def flat(f): f["marcas"]["cita"]["subida_db"] = 8.9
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
        card = self.run_make(brake=lambda gain: gain - 0.5, encargo=self.order({"lufs": -16.0, "fuente": "Q-0"}))          # a -15 (5 dB más) pide 4,5
        self.assertEqual((card["lufs_pedidos"], card["freno"]["maximo_db"]), (-16.0, 3.5))
        self.assertEqual(card["freno_maximo_por_volumen_db"], {"-15.0": 4.5, "-16.0": 3.5})
        self.refused("basta con frenar", brake=lambda gain: 9.0, redo=True)

    def test_out_of_the_asked_volume_it_stops_without_a_written_exception(self):
        self.refused(r"sale a -15.1 LUFS y la Petición pide -14 ±1; no hay excepción", lufs=-15.1)
        self.refused(r"solo acepta -15.3 ±0,1 \(Q-0\)", lufs=-15.1, encargo=self.order({"lufs": -15.3, "fuente": "Q-0"}))
        self.refused("tiene que ser", lufs=-15.1, encargo=self.order({"lufs": -15.2}))
        self.assertFalse(self.out.exists())

    def test_the_written_exception_lets_it_through_and_the_card_says_it(self):
        card = self.run_make(lufs=-15.1, encargo=self.order({"lufs": -15.2, "fuente": "Q-31"}))
        said = {"medido": -15.1, "pedido": {"lufs": -14, "tolerancia_lufs": 1}, "aceptado": -15.2, "fuente": "Q-31"}
        self.assertEqual(card["excepcion_de_volumen"], said)
        self.assertEqual(json.loads((self.out / "ficha.json").read_text())["excepcion_de_volumen"], said)
        self.assertNotIn("excepcion_de_volumen", self.run_make(redo=True))

    def test_four_turns_without_the_volume_do_not_blame_the_brake(self):
        self.refused("tras 4 vueltas de volumen", measured=-19.0)

    def test_every_gate_is_passed_before_anything_is_played(self):
        for module, name in ((tribu, "check_music"), (tarkor, "check_score"), (voz, "check_video"), (tarkor, "check_chosen")):
            def closed(*_, name=name):
                raise SystemExit(f"puerta {name}")
            with self.subTest(name), self.assertRaisesRegex(SystemExit, f"puerta {name}"):
                self.run_make(extra=[(module, name, closed)])
            self.assertFalse((self.root / "base/trabajo").exists())
        seen = []
        self.run_make(extra=[(voz, "check_video", lambda *a: seen.append(a) or self.film), (tarkor, "check_chosen", lambda *a: seen.append(a) or self.film)])
        self.assertEqual(seen, [(self.film, 70.4), (tarkor.CHOSEN,)])

    def test_the_video_carries_the_sound_of_the_piece(self):
        self.run_make()
        wav, mp3, mp4 = self.ffmpegs
        self.assertEqual((Path(wav[1]).name, wav[-1].rsplit("/", 1)[1]), ("frenada.f32.wav", "pieza-1.wav"))
        self.assertEqual([mp4[i + 1] for i, x in enumerate(mp4) if x == "-i"], [str(self.film), wav[-1]])
        self.assertEqual([mp4[i + 1] for i, x in enumerate(mp4) if x == "-map"], ["0:v:0", "1:a:0"])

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


class Image(unittest.TestCase):
    def test_every_module_and_the_chosen_wav_are_mounted(self):
        with mock.patch.object(tarkor.subprocess, "run") as run:
            tarkor.in_image(Path("/base"), Path("/work"), Path("/muestra.wav"), "dentro")
        command = run.call_args.args[0]
        mounts = dict(reversed(command[i + 1].split(":")[:2]) for i, x in enumerate(command) if x == "-v")
        here = Path(tarkor.__file__).resolve().parent
        for name in ("sonido.py", "arreglos.py", "tribu.py", "voz.py", "tarkor.py"):
            with self.subTest(name):
                self.assertEqual(mounts.get(f"/{name}"), str(here / name))
        self.assertEqual(mounts["/elegida.wav"], "/muestra.wav")
        self.assertIn("--network none", " ".join(command))


def true_peak_db(x):
    return 20 * numpy.log10(numpy.abs(resample_poly(x, 4, 1, axis=0)).max())


@unittest.skipUnless(numpy, "sin numpy: estas pruebas se corren dentro de la imagen (motor/muestreado.md)")
class Signal(unittest.TestCase):
    """Con señal sintética, lo que hace dentro de la imagen."""

    def test_the_brake_only_touches_the_peak_and_leaves_it_under_the_ceiling(self):
        x = numpy.zeros((sonido.RATE, 2))
        x[24000] = 1.0
        down = tarkor.reduction(x)
        self.assertLess(true_peak_db(x * 10 ** (-down / 20)[:, None]), -1.15)
        self.assertAlmostEqual(down.max(), 1.2, delta=0.1)
        self.assertLess(down[:sonido.RATE // 4].max(), 1e-9)
        self.assertAlmostEqual((24000 - numpy.flatnonzero(down > 1e-6)[0]) / sonido.RATE, 0.01, delta=0.0015)

    def test_the_braked_mix_is_the_louder_one_with_its_peaks_down(self):
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            (work / "encargo.json").write_text(json.dumps(ORDER))
            t = numpy.arange(round(70.4 * sonido.RATE)) / sonido.RATE
            x = numpy.repeat((0.05 * numpy.sin(2 * numpy.pi * 100 * t))[:, None], 2, 1)
            x[48000] = 0.9
            wavfile.write(work / "entera.f32.wav", sonido.RATE, x.astype(numpy.float32))
            tarkor.brake(work, 6.0)
            _, out = sonido.load(work / "frenada.f32.wav")
            found = json.loads((work / "final.json").read_text())
        self.assertLess(true_peak_db(out[43200:52800]), -1.15)
        self.assertAlmostEqual(found["freno"]["maximo_db"], 20 * numpy.log10(0.9) + 6 + 1.2, delta=0.2)
        self.assertAlmostEqual(numpy.abs(out[96000:144000]).max(), 0.05 * 10 ** (6 / 20), delta=1e-4)

    def test_what_is_braked_is_counted_and_what_is_far_from_a_hit_is_said(self):
        down = numpy.zeros(10 * sonido.RATE)
        down[48000:48480], down[240000:240960] = 3.0, 2.0
        found = tarkor.braked_spans(down, [1.0])
        self.assertEqual(found, {"maximo_db": 3.0, "segundos_en_total": 0.03, "tanto_por_ciento": 0.3,
                                 "veces": [{"s": 1.0, "db": 3.0, "ms": 10}, {"s": 5.0, "db": 2.0, "ms": 20}], "lejos_de_un_golpe": [5.0]})

    def test_the_difference_with_the_chosen_wav_sees_what_is_not_a_gain(self):
        rng = numpy.random.default_rng(1)
        ours = 0.1 * rng.standard_normal((sonido.RATE, 2))
        same = tarkor.difference(ours, ours * 0.5)
        self.assertAlmostEqual(same["ganancia_db"], -6.021, places=3)
        self.assertLess(same["residuo_db"], tarkor.SAME_DB)
        other = tarkor.difference(ours, ours * 0.5 + 0.001 * rng.standard_normal(ours.shape))
        self.assertAlmostEqual(other["residuo_db"], -60, delta=0.5)
        self.assertGreater(other["residuo_pico_db"], -55)

    def test_an_attack_is_told_from_its_absence_and_from_a_late_one(self):
        t = numpy.arange(4 * sonido.RATE) / sonido.RATE
        tone = numpy.sin(2 * numpy.pi * 100 * t)
        for label, begins, heard, late in (("sin ataque", None, False, False), ("en la marca", 2.0, True, False), ("tarde", 2.35, True, True)):
            x = 0.05 * tone + (0.5 * tone * (t >= begins) if begins else 0)
            second, db = tarkor.attacks(x, {"m": 2.0}, ORDER["margen_s"] + tarkor.PAST_MARGIN_S)["m"]
            with self.subTest(label):
                self.assertEqual(db >= tarkor.MIN_RISE_DB, heard, db)
                if heard:
                    self.assertAlmostEqual(second, begins, delta=0.02)
                    self.assertEqual(abs(second - 2.0) > ORDER["margen_s"], late)

    def test_the_takes_of_both_parts_are_in_the_report(self):
        with tempfile.TemporaryDirectory() as folder:
            base, work = Path(folder) / "base", Path(folder)
            (work / "encargo.json").write_text(json.dumps(ORDER))

            def first(base_, work_, pieces):
                (work_ / "medidas.json").write_text(json.dumps({"muestras": {tarkor.SAMPLE: {"muestras": {"marco": ["m.wav"]}}}, "dudosas": ["a.wav"]}))

            def second(base_, work_, order, facts, report):
                facts[str(base / "bancos/b.wav")] = {"dudosa": True}
                report["muestras"]["cita"] = {"chelos": {"c.wav"}}
                return numpy.zeros((sonido.RATE, 2))
            with mock.patch.object(tribu, "inside", first), mock.patch.object(tarkor, "second_part", second), \
                 mock.patch.object(sonido, "load", return_value=(sonido.RATE, numpy.full((45 * sonido.RATE, 2), 0.1))):
                tarkor.inside(base, work, "elegida.wav")
            report = json.loads((work / "medidas.json").read_text())
        self.assertEqual(report["muestras"], {tarkor.SAMPLE: {"marco": ["m.wav"]}, "cita": {"chelos": ["c.wav"]}})
        self.assertEqual(report["dudosas"], ["a.wav", "b.wav"])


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
