import contextlib
import copy
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))     # para correrlo también desde la raíz
import arreglos  # noqa: E402
import eco  # noqa: E402
import sonido  # noqa: E402

try:
    import numpy
    from scipy.io import wavfile
except ImportError:
    numpy = None

SCORE = eco.load_score()
NAMES = list(SCORE["muestras"])


def pcm(path, samples=None, seconds=SCORE["segundos"]):
    """Un WAV de 24 bits a cero salvo `samples`: {segundo: valor}."""
    data = bytearray(round(seconds * eco.RATE) * 6)
    for second, value in (samples or {}).items():
        at = round(second * eco.RATE) * 6
        data[at:at + 3] = value.to_bytes(3, "little", signed=True)
    with wave.open(str(path), "wb") as f:
        f.setnchannels(2)
        f.setsampwidth(3)
        f.setframerate(eco.RATE)
        f.writeframes(bytes(data))
    return path


class Score(unittest.TestCase):
    def broken(self, why, name="eco-C", key="golpes", add=None, **change):
        score = copy.deepcopy(SCORE)
        spec = score["muestras"][name]
        spec.update(change)
        if add:
            (spec["voces"][key] if key in spec["voces"] else spec[key]).append(add)
        with self.assertRaisesRegex(ValueError, why):
            eco.check_score(score)

    def test_the_written_scores_pass(self):
        eco.check_score(SCORE)

    def test_no_hit_or_note_starts_in_a_gap(self):
        # En eco-C los pulsos son segundos.
        for key, add in (("golpes", ["maza", 80, 30.6, 0]), ("pasos", ["maza", 80, 34.6, 0]), ("canto", [50, 35.0, 0.3])):
            with self.subTest(key):
                self.broken(f"{key}: algo empieza en .* dentro del hueco", key=key, add=add)

    def test_nothing_starts_in_the_silence(self):
        self.broken("golpes: algo empieza en 15.000 s, dentro del silencio", add=["maza", 80, 15.0, 0])

    def test_a_note_held_into_the_silence_stops(self):
        voices = copy.deepcopy(SCORE["muestras"]["eco-C"]["voces"])
        voices["suelo"][1] = [38, 9.2, 5.0]
        self.broken("se mantiene dentro del silencio", voces=voices)

    def test_unknown_drums_and_instruments_stop(self):
        self.broken("tambor desconocido en golpes", add=["gong", 80, 1.0, 0])
        self.broken("instrumento desconocido: theremín", partes=[["canto", "theremín", 0, 0]])

    def test_bows_and_winds_do_not_step_on_themselves_but_chords_are_fine(self):
        self.broken("pisa la siguiente", key="canto", add=[52, 6.0, 1.0])
        score = copy.deepcopy(SCORE)
        score["muestras"]["eco-C"]["voces"]["canto"].append([53, 5.0, 4.2])
        eco.check_score(score)

    def test_anchors_grow_and_reach_every_mark(self):
        self.broken("crecer en pulsos", anclas=[[0, 0.0], [10, 9.0], [9, 43.0]])
        self.broken("el reloj no llega a las marcas .*cierre", anclas=[[0, 0.0], [38, 38.0]])

    def test_past_the_last_anchor_the_tempo_goes_on(self):
        clock = eco.clock_of(SCORE["muestras"]["eco-A"])      # acaba en [61, 35,6] y [69, 39,6]: 0,5 s por pulso
        self.assertAlmostEqual(clock(72), 41.1)
        self.assertAlmostEqual(clock(26), 14.0)

    def test_humanising_never_pushes_a_start_into_a_gap_or_the_silence(self):
        score = copy.deepcopy(SCORE)
        score["muestras"]["eco-C"]["golpes"] = [["mano", 60, at, 0] for at in (13.999, 18.001, 30.399, 31.601, 34.399, 35.601)]
        moved = False
        for seed in range(30):
            starts = [e[2] for e in eco.perform(score, "eco-C", seed)["golpes"]]
            eco.check_starts("eco-C", eco.perform(score, "eco-C", seed), score)
            moved = moved or any(abs(s - 30.399) > 1e-6 for s in starts[2:3])
        self.assertTrue(moved)

    def test_marks_are_played_exactly(self):
        starts = {round(e[2], 6) for e in eco.perform(SCORE, "eco-C")["golpes"]}
        self.assertLessEqual({31.6, 35.6}, starts)


class Text(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def written(self, lines):
        path = self.root / "texto.json"
        path.write_text(json.dumps(lines))
        return path

    def test_a_text_inside_the_repo_is_refused(self):
        with self.assertRaisesRegex(SystemExit, "dentro del repo"):
            eco.read_text(eco.SCORE, 43.0)

    def test_times_in_order_without_overlap(self):
        self.assertEqual(len(eco.read_text(self.written([[0, 2, "uno"], [2, 3, "dos"]]), 43.0)), 2)
        for lines, why in (([[0, 2, "uno"], [1, 3, "secreto"]], "línea 2: 1-3 no va en orden"), ([[0, 50, "secreto"]], "sale de los 43"),
                           ([[0, 2]], "línea 1: tiene que ser"), ([["0", 2, "secreto"]], "línea 1: .*tienen que ser números"),
                           ([[0, 1, "uno"], [1, None, "secreto"]], "línea 2: .*tienen que ser números")):
            with self.subTest(why), self.assertRaisesRegex(SystemExit, why) as raised:
                eco.read_text(self.written(lines), 43.0)
            self.assertNotIn("secreto", str(raised.exception))

    def test_long_lines_are_wrapped_and_shown_only_in_their_time(self):
        text = "«Una frase inventada» con acentos: camión, pingüino… y 'comillas' al 100% " * 2
        found = eco.text_filter([[1.5, 9.0, text]], self.root)
        rows = [p.read_text() for p in sorted(self.root.glob("texto-0-*.txt"))]
        self.assertGreater(len(rows), 2)
        self.assertEqual(" ".join(rows), " ".join(text.split()))
        self.assertTrue(all(len(r) <= eco.WRAP for r in rows))
        self.assertEqual(found.count("enable='gte(t,1.5)*lt(t,9.0)'"), len(rows))
        self.assertNotIn("inventada", found)


class Sound(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.paths = [Path(folder.name) / f"eco-A{stem}.wav" for stem in eco.STEMS]

    def write(self, mix=None, music=None, steps=None, **kw):
        for path, samples in zip(self.paths, (mix, music, steps)):
            pcm(path, samples, **kw)

    def test_stems_that_add_up_and_a_silence_at_zero_pass(self):
        self.write({1.0: -700, 20.0: 1000}, {1.0: -701, 20.0: 400}, {20.0: 600})
        self.assertEqual(eco.check_sound(self.paths, SCORE)["suma_de_pistas_error_maximo_lsb"], 1)

    def test_one_sample_in_the_silence_of_any_stem_stops(self):
        for i, second in ((0, 14.0), (1, 15.5), (2, 17.99998)):
            samples = [None, None, None]
            samples[i] = {second: 1}
            self.write(*samples)
            with self.subTest(i), self.assertRaisesRegex(SystemExit, "no está a cero"):
                eco.check_sound(self.paths, SCORE)

    def test_stems_that_do_not_add_up_stop(self):
        self.write({20.0: 1000}, {20.0: 400}, {20.0: 500})
        with self.assertRaisesRegex(SystemExit, "no suman"):
            eco.check_sound(self.paths, SCORE)

    def test_another_length_stops(self):
        self.write(seconds=42.0)
        with self.assertRaisesRegex(SystemExit, "tiene que durar"):
            eco.check_sound(self.paths, SCORE)


class Folder(unittest.TestCase):
    def test_only_our_files_are_replaced_and_only_when_asked(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "eco"
            out.mkdir()
            eco.check_folder(out, NAMES)
            (out / "eco-A-pasos.wav").touch()
            with self.assertRaisesRegex(SystemExit, "--rehacer"):
                eco.check_folder(out, NAMES)
            eco.check_folder(out, NAMES, redo=True)
            (out / "muestra-8.wav").touch()
            with self.assertRaisesRegex(SystemExit, "muestra-8.wav"):
                eco.check_folder(out, NAMES, redo=True)

    def test_what_is_missing_in_the_banks_is_said(self):
        found = "\n".join(eco.problems(SCORE, "/no/existe"))
        for name in ("arpa", "contrabajo pizz.", "violas pizz.", "tuba", "«maza»", "«tronco»"):
            self.assertIn(name, found)
        self.assertNotIn("tuba", sonido.INSTRUMENTS)


class Make(unittest.TestCase):
    """`make` de verdad, con podman, ffmpeg y los medidores simulados."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.out = self.root / "eco"
        (self.root / "base").mkdir()
        self.text = self.root / "texto.json"
        self.text.write_text(json.dumps([[1, 2, "texto inventado"]]))

    def run_make(self, level=None, sound=None, out=None, redo=False, score_path=eco.SCORE, fail=None):
        self.renders, self.gains, self.words = [], {}, []

        def podman(order, **_):
            self.renders.append(order)
            work = Path(order[order.index("--trabajo") + 1])
            (work / "medidas.json").write_text(json.dumps({"dudosas": [], "muestras": {n: {} for n in NAMES}}))

        def ffmpeg(*args):
            args, out = [str(a) for a in args], Path(args[-1])
            if out.name == fail:
                raise RuntimeError("fallo a medias")
            if "-vf" in args:
                self.words = [Path(p) for p in re.findall("textfile=([^:]+):", args[args.index("-vf") + 1])]
                self.assertTrue(all(p.is_file() for p in self.words))
            if out.suffix == ".wav":
                self.gains[out.name] = args[args.index("-af") + 1]
                pcm(out, (sound or {}).get(out.name))
            else:
                out.write_text("x")
        real = subprocess.run

        def run(order, **kw):
            return podman(order, **kw) if order[0] == "podman" else real(order, **kw)
        with mock.patch.object(eco, "problems", return_value=[]), mock.patch.object(eco.subprocess, "run", run), \
                mock.patch.object(arreglos, "ffmpeg", ffmpeg), \
                mock.patch.object(eco, "check_text_outside_repo"), mock.patch.object(eco, "FONT", self.text), \
                mock.patch.object(sonido, "loudness", side_effect=level or (lambda p: {"lufs": -20.0, "pico": -6.0, "lra": 1.0})), \
                contextlib.redirect_stdout(None):
            return eco.make(self.root / "base", out or self.out, self.text, redo, score_path)

    def old_samples(self):
        self.out.mkdir()
        for name in eco.files_of(NAMES):
            (self.out / name).write_text("viejo")

    def assert_old_samples(self):
        self.assertEqual({p.name: p.read_bytes() for p in self.out.iterdir()}, dict.fromkeys(eco.files_of(NAMES), b"viejo"))

    def test_an_output_inside_the_repo_is_refused(self):
        repo = self.root / "repo"        # uno de mentira: si la guarda faltara, no se escribe en el de verdad
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        subprocess.run(["git", "init", "-q", str(repo)], check=True, env=env)
        with mock.patch.object(sonido, "REPO", repo), self.assertRaisesRegex(SystemExit, "--salida está dentro del repo"):
            self.run_make(out=repo / "eco")
        self.assertEqual(self.renders, [])
        self.assertFalse((repo / "eco").exists())

    def test_the_render_has_no_network(self):
        self.run_make()
        options = self.renders[0][:self.renders[0].index(sonido.IMAGE)]
        self.assertIn("--network none", " ".join(options))

    def test_the_only_filter_is_one_gain_shared_by_the_three_stems(self):
        def level(path):
            return {"lufs": -23.0 if path.name.startswith("eco-B") else -20.0, "pico": -6.0, "lra": 1.0} if ".f64" in path.name \
                else {"lufs": -20.0, "pico": -6.0, "lra": 1.0}
        self.run_make(level=level)
        for name in NAMES:
            found = {self.gains[f"{name}{stem}.wav"] for stem in eco.STEMS}
            self.assertEqual(len(found), 1, found)
            self.assertRegex(found.pop(), r"^volume=-?\d+\.\d+dB:precision=double$")

    def test_old_samples_are_not_touched_without_redo(self):
        self.old_samples()
        with self.assertRaisesRegex(SystemExit, "--rehacer"):
            self.run_make()
        self.assertEqual(self.renders, [])
        self.assert_old_samples()

    def test_old_samples_survive_a_failure_halfway_through_the_render(self):
        self.old_samples()
        with self.assertRaisesRegex(RuntimeError, "a medias"):
            self.run_make(redo=True, fail="eco-B.mp3")
        self.assert_old_samples()

    def test_old_samples_come_back_if_the_new_folder_cannot_take_their_place(self):
        self.old_samples()
        move = Path.replace

        def replace(path, target):
            if path.name.startswith(".nuevas-"):
                raise OSError("no se puede mover")
            return move(path, target)
        with mock.patch.object(Path, "replace", replace), self.assertRaisesRegex(OSError, "no se puede mover"):
            self.run_make(redo=True)
        self.assert_old_samples()

    def test_redo_replaces_the_old_samples(self):
        self.old_samples()
        self.run_make(redo=True)
        self.assertEqual({p.name for p in self.out.iterdir()}, eco.files_of(NAMES))
        self.assertNotEqual((self.out / "eco-A.mp3").read_text(), "viejo")
        self.assertEqual({p.name for p in self.root.iterdir()}, {"base", "eco", "texto.json"})

    def test_a_sample_over_the_length_limit_is_refused(self):
        score = copy.deepcopy(SCORE)
        score["segundos"] = sonido.MAX_S + 1
        path = self.root / "partituras.json"
        path.write_text(json.dumps(score))
        with self.assertRaisesRegex(SystemExit, "la muestra dura .* máximo"):
            self.run_make(score_path=path)

    def test_it_leaves_the_samples_and_their_card_without_the_text(self):
        self.run_make()
        self.assertEqual({p.name for p in self.out.iterdir()}, eco.files_of(NAMES))
        self.assertNotIn("inventado", (self.out / "fuentes.json").read_text())
        self.assertEqual(list((self.root / "base" / "trabajo").iterdir()), [])
        self.assertTrue(self.words)        # los renglones: fuera de `base` y borrados al acabar
        self.assertFalse(any(p.is_relative_to((self.root / "base").resolve()) or p.exists() for p in self.words))

    def test_a_peak_over_the_top_in_one_stem_or_a_noisy_silence_leave_nothing(self):
        def level(path):
            return {"lufs": -20.0, "pico": -1.0 if path.name == "eco-B-pasos.wav" else -6.0, "lra": 1.0}
        for kw, why in (({"level": level}, "eco-B-pasos.wav: el pico"), ({"sound": {"eco-C.wav": {16.0: 5}}}, "no está a cero")):
            with self.subTest(why), self.assertRaisesRegex(SystemExit, why):
                self.run_make(**kw)
            self.assertFalse(self.out.exists())


@unittest.skipUnless(numpy, "sin numpy: estas pruebas se corren dentro de la imagen (motor/muestreado.md)")
class Signal(unittest.TestCase):
    def test_the_silence_is_exact_and_nothing_from_before_comes_back(self):
        size = 43 * eco.RATE
        x = eco.join(numpy.ones((size, 2)), 2 * numpy.ones((size, 2)), [14.0, 18.0])
        at = 14 * eco.RATE
        self.assertFalse(x[at:18 * eco.RATE].any())
        self.assertEqual(x[at - 1500, 0], 1)
        self.assertLess(x[at - 100, 0], 0.1)
        self.assertEqual(x[18 * eco.RATE, 0], 2)

    def mallet(self):
        """Una carpeta `base` con una sola toma de «maza», inventada."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        takes = Path(folder.name) / "bancos" / eco.tribu.DRUMS["maza"][0]
        takes.mkdir(parents=True)
        t = numpy.arange(eco.RATE) / eco.RATE
        hit = 0.4 * (numpy.sin(2 * numpy.pi * 130 * t) + numpy.sin(2 * numpy.pi * 3000 * t)) * numpy.exp(-6 * t)
        wavfile.write(takes / "EthnicLargeMallet_hit_f_1.wav", eco.RATE, hit.astype(numpy.float32))
        return Path(folder.name)

    def test_each_hit_goes_to_its_own_side_of_the_silence(self):
        hits = [("maza", 100, 13.9, 0.0, 0.0), ("maza", 100, 18.5, 0.0, 0.0)]
        before, after = eco.hit_buses(self.mallet(), hits, 22 * eco.RATE, 14.0, {}, seed=1)
        at = round(18.5 * eco.RATE)
        for dry_or_send in (0, 1):
            self.assertTrue(before[dry_or_send][:at].any())
            self.assertFalse(before[dry_or_send][at:].any())
            self.assertTrue(after[dry_or_send][at:].any())
            self.assertFalse(after[dry_or_send][:at].any())

    def test_no_echo_of_a_note_or_a_hit_from_before_comes_back_after_the_silence(self):
        # Golpes solo a la izquierda, notas solo a la derecha y una sala que repite a los 4,2 s: lo de 13,9 volvería a los 18,1.
        score = copy.deepcopy(SCORE)
        score["muestras"] = {"x": {"anclas": [[0, 0.0], [43, 43.0]], "voces": {"canto": [[60, 13.9, 0.5], [62, 18.5, 0.5]]},
                                   "partes": [["canto", "arpa", 0, 0]], "fuerza": SCORE["muestras"]["eco-C"]["fuerza"], "sala": -6, "tambores_db": 0,
                                   "golpes": [["maza", 100, 13.9, -1], ["maza", 100, 18.5, -1]], "pasos": []}}
        hall = numpy.zeros((5 * eco.RATE, 2))
        hall[0] = hall[round(4.2 * eco.RATE)] = 1

        def voice_bus(base, work, tag, part, notes, facts, used, size):
            x = numpy.zeros((size, 2))
            for _, _, begin, end in notes:
                x[int(begin * eco.RATE):int(end * eco.RATE), 1] = 0.1
            return x
        with mock.patch.object(eco, "voice_bus", voice_bus):
            music, _ = eco.render(self.mallet(), None, score, "x", hall, {}, {})
        for channel, what in ((0, "golpes"), (1, "notas")):
            with self.subTest(what):
                self.assertLess(numpy.abs(music[18 * eco.RATE:round(18.45 * eco.RATE), channel]).max(), 1e-9)
                self.assertGreater(numpy.abs(music[round(18.5 * eco.RATE):19 * eco.RATE, channel]).max(), 1e-3)

    def test_a_far_hit_is_quieter_darker_and_more_hall_than_dry(self):
        base = self.mallet()
        near, far = (eco.hit_buses(base, [("maza", 100, 1.0, 0.0, d)], 3 * eco.RATE, 14.0, {}, seed=1)[0] for d in (0.0, 1.0))

        def band(x, hz):
            return numpy.abs(numpy.fft.rfft(x[:, 0]))[hz * 3]
        self.assertAlmostEqual(20 * numpy.log10(band(far[0], 130) / band(near[0], 130)), -20, delta=1)
        self.assertAlmostEqual(20 * numpy.log10(band(far[1], 130) / band(near[1], 130)), -8, delta=1)
        self.assertLess(band(far[0], 3000) / band(far[0], 130), 0.2 * band(near[0], 3000) / band(near[0], 130))


if __name__ == "__main__":
    unittest.main()
