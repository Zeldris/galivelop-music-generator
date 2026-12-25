import contextlib
import copy
import json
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
                           ([[0, 2]], "línea 1: tiene que ser")):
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

    def run_make(self, level=None, sound=None):
        def podman(order, **_):
            work = Path(order[order.index("--trabajo") + 1])
            (work / "medidas.json").write_text(json.dumps({"dudosas": [], "muestras": {n: {} for n in NAMES}}))

        def ffmpeg(*args):
            out = Path(args[-1])
            pcm(out, (sound or {}).get(out.name)) if out.suffix == ".wav" else out.write_text("x")
        with mock.patch.object(eco, "problems", return_value=[]), mock.patch.object(eco.subprocess, "run", podman), \
                mock.patch.object(arreglos, "ffmpeg", ffmpeg), mock.patch.object(sonido, "check_outside_repo"), \
                mock.patch.object(eco, "check_text_outside_repo"), mock.patch.object(eco, "FONT", self.text), \
                mock.patch.object(sonido, "loudness", side_effect=level or (lambda p: {"lufs": -20.0, "pico": -6.0, "lra": 1.0})), \
                contextlib.redirect_stdout(None):
            return eco.make(self.root / "base", self.out, self.text)

    def test_it_leaves_the_samples_and_their_card_without_the_text(self):
        self.run_make()
        self.assertEqual({p.name for p in self.out.iterdir()}, eco.files_of(NAMES))
        self.assertNotIn("inventado", (self.out / "fuentes.json").read_text())
        self.assertEqual(list((self.root / "base" / "trabajo").iterdir()), [])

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

    def test_a_far_hit_is_quieter_darker_and_more_hall_than_dry(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            takes = base / "bancos" / eco.tribu.DRUMS["maza"][0]
            takes.mkdir(parents=True)
            t = numpy.arange(eco.RATE) / eco.RATE
            hit = 0.4 * (numpy.sin(2 * numpy.pi * 130 * t) + numpy.sin(2 * numpy.pi * 3000 * t)) * numpy.exp(-6 * t)
            wavfile.write(takes / "EthnicLargeMallet_hit_f_1.wav", eco.RATE, hit.astype(numpy.float32))
            near, far = (eco.hit_buses(base, [("maza", 100, 1.0, 0.0, d)], 3 * eco.RATE, 14.0, {}, seed=1)[0] for d in (0.0, 1.0))

        def band(x, hz):
            return numpy.abs(numpy.fft.rfft(x[:, 0]))[hz * 3]
        self.assertAlmostEqual(20 * numpy.log10(band(far[0], 130) / band(near[0], 130)), -20, delta=1)
        self.assertAlmostEqual(20 * numpy.log10(band(far[1], 130) / band(near[1], 130)), -8, delta=1)
        self.assertLess(band(far[0], 3000) / band(far[0], 130), 0.2 * band(near[0], 3000) / band(near[0], 130))


if __name__ == "__main__":
    unittest.main()
