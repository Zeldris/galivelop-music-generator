"""Pruebas de la prueba de sonido (sonido.py); sin muestras reales, sin podman y sin audio."""
import contextlib
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sonido  # noqa: E402

F = sonido.FIRST
# Cuatro voces inventadas; la del cantus repite nota y la del tenor empieza en unísono con el altus.
TRACKS = [[(67, F, F + 1), (67, F + 1, F + 1.5), (67, F + 1.5, F + 2), (69, F + 2, F + 24)], [(62, F, F + 2), (64, F + 2, F + 24)],
          [(62, F, F + 2), (60, F + 2, F + 24)], [(43, F - 2, F), (43, F, F + 24)]]


def spelled(number):
    return "C C# D D# E F F# G G# A A# B".split()[number % 12] + str(number // 12 - 1)


def fake_base(folder):
    """Una instalación con archivos vacíos que se llaman como los de verdad."""
    base = Path(folder)
    names = {"arpa": "KS_{n}_{c}1.wav", "arpa celta": "EW_{n}_v{c}_RR1.wav", "strumstick": "S_{n}_vl{c}_rr1.wav", "marimba": "M_{n}_{c}_01.wav",
             "piano": "{n}v{c}.flac", "contrabajo pizz.": "B_{n}_v{c}_rr1.wav", "violas pizz.": "V_{n}_v{c}_rr1.wav", "chelos pizz.": "C_{n}_v{c}_RR1.wav"}
    for name, spec in sonido.INSTRUMENTS.items():
        target = base / "bancos" / spec["banco"] / spec["carpeta"]
        target.mkdir(parents=True, exist_ok=True)
        for layer in spec["capas"]:
            for number in range(36, 85):         # cubre de sobra lo que se toca
                (target / names[name].format(n=spelled(number - spec["octava"]), c=layer)).touch()
    (base / "obra").mkdir()
    (base / sonido.WORK["archivo"]).write_bytes(b"obra")
    return base


def head(folder):
    return sonido.BANKS[Path(folder).name]["commit"]


class Score(unittest.TestCase):
    def test_note_names(self):
        self.assertEqual([sonido.note_number(n) for n in ("C4", "F#3", "A0")], [60, 54, 21])
        with self.assertRaisesRegex(ValueError, "nota ilegible"):
            sonido.note_number("H2")

    def test_midi_goes_out_and_back(self):
        # Al escribir, 1000 pasos por segundo y 500 por negra: un segundo es una mínima al leer.
        events = [(60, 80, 0.0, 0.5), (64, 70, 0.25, 3.0)]
        self.assertEqual(sonido.read_midi(sonido.write_midi(events)), [[(60, 0.0, 0.5), (64, 0.25, 3.0)]])

    def test_not_a_midi(self):
        with self.assertRaisesRegex(ValueError, "no es un MIDI"):
            sonido.read_midi(b"RIFF0000")

    def test_excerpt_keeps_only_the_refrain(self):
        voices = sonido.excerpt(TRACKS)
        self.assertEqual(voices["bassus"], [(43, 0, 24)])
        self.assertEqual(len(voices["cantus"]), 4)

    def test_other_number_of_voices(self):
        with self.assertRaisesRegex(ValueError, "4 voces y el MIDI trae 1"):
            sonido.excerpt(TRACKS[:1])


class Performance(unittest.TestCase):
    def setUp(self):
        self.voices = sonido.excerpt(TRACKS)
        self.played = sonido.perform(self.voices)

    def test_every_note_is_played_and_always_the_same_way(self):
        for voice, notes in self.voices.items():
            self.assertEqual([n[0] for n in notes], [n[0] for n in self.played[voice]])
        self.assertEqual(self.played, sonido.perform(self.voices))

    def test_repeated_notes_differ_and_do_not_overlap(self):
        first, second, third = self.played["cantus"][:3]
        self.assertEqual(len({first[1], second[1], third[1]}), 3)
        self.assertLess(first[3], second[2])

    def test_chords_are_rolled_from_the_bass(self):
        starts = [self.played[v][0][2] for v in reversed(sonido.VOICES)]
        self.assertEqual(starts, sorted(starts))
        self.assertLess(starts[-1] - starts[0], 0.1)

    def test_phrase_grows_and_slows_at_the_end(self):
        self.assertGreater(sonido.curve(sonido.DYNAMICS, 10), sonido.curve(sonido.DYNAMICS, 0) + 20)
        self.assertGreater(sonido.clock(24) - sonido.clock(23), 1.2 * (sonido.clock(9) - sonido.clock(8)))

    def test_same_instrument_unison_sounds_once(self):
        parts = [("altus", "piano", 0, 0), ("tenor", "piano", 0, 0), ("tenor", "arpa", 0, 0)]
        altus, tenor, harp = sonido.without_unisons(parts, self.played)
        self.assertEqual([len(altus), len(tenor), len(harp)], [2, 1, 2])


class Instruments(unittest.TestCase):
    def test_two_takes_alternate(self):
        found = [(60, 0, Path("a_rr1")), (60, 0, Path("a_rr2")), (62, 0, Path("b"))]
        self.assertEqual([str(s[2]) for s in sonido.choose(found, 61, 0)], ["a_rr1", "a_rr2"])

    def test_a_single_take_alternates_with_its_neighbour(self):
        found = [(60, 0, Path("a")), (64, 0, Path("b")), (80, 0, Path("c"))]
        self.assertEqual([str(s[2]) for s in sonido.choose(found, 61, 0)], ["a", "b"])
        self.assertEqual([str(s[2]) for s in sonido.choose(found, 79, 0)], ["c"])

    def test_sfz_covers_every_velocity_once(self):
        with tempfile.TemporaryDirectory() as folder:
            base = fake_base(folder)
            for name, spec in sonido.INSTRUMENTS.items():
                found = sonido.samples(base, name)
                facts = {str(s[2]): {"cents": 7, "rms": -40.0, "cresta": 13.0, "offset": 5} for s in found}
                text = sonido.sfz(name, found, facts, [60], base)
                ranges = [tuple(map(int, m)) for m in re.findall(r"lovel=(\d+) hivel=(\d+) seq_length=\d+ seq_position=1 ", text)]
                self.assertEqual([v for a, b in ranges for v in range(a, b + 1)], list(range(128)), name)
                self.assertIn("tune=-7 volume=16.0 offset=5", text)
                self.assertEqual(len(ranges), len(spec["capas"]))


class Installed(unittest.TestCase):
    def test_complete_installation(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict(sonido.WORK, sha256=hashlib.sha256(b"obra").hexdigest()):
            self.assertEqual(sonido.missing(fake_base(folder), head), [])

    def test_each_gap_is_named(self):
        with tempfile.TemporaryDirectory() as folder:
            base = fake_base(folder)
            for path in (base / "bancos/vcsl").rglob("M_*_med_01.wav"):
                path.unlink()
            text = "\n".join(sonido.missing(base, lambda f: "otro" if f.endswith("vsco2") else head(f)))
        self.assertIn("la obra no es la esperada", text)
        self.assertIn("VSCO 2 Community Edition no está en el commit 440300901dfe", text)
        self.assertIn("faltan muestras de «marimba», capa med", text)
        self.assertEqual(text.count("\n"), 2)

    def test_making_without_samples_fails_clearly(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(SystemExit, "motor/muestreado.md"):
                sonido.main(["hacer", "--base", folder, "--salida", folder + "/out"])
            self.assertFalse(Path(folder, "out").exists())
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(sonido.main(["comprobar", "--base", folder]), 1)
            self.assertIn("falta el banco Salamander", out.getvalue())


class Gaps(unittest.TestCase):
    """Una descarga a medias: no se toca transportando desde una muestra lejana."""
    def test_a_missing_note_is_named_and_stops_the_check_and_the_render(self):
        run = subprocess.run

        def git(order, **kw):
            return mock.Mock(stdout=head(order[2])) if order[-1] == "HEAD" else run(order, **kw)
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict(sonido.WORK, sha256=hashlib.sha256(b"obra").hexdigest()), \
                mock.patch.object(sonido.subprocess, "run", git):
            base = fake_base(folder)
            for number in (59, 60, 61):
                (base / "bancos/salamander/Samples" / f"{spelled(number)}v5.flac").unlink()
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = sonido.main(["comprobar", "--base", str(base)])
            self.assertIn("faltan muestras de «piano», capa 5: ninguna a 1 semitono(s) o menos de C4:", out.getvalue())
            self.assertEqual((code, out.getvalue().count("faltan")), (1, 1))
            with self.assertRaisesRegex(SystemExit, "«piano», capa 5"):
                sonido.make(str(base), folder + "/out", [])

    def test_only_two_notes_per_layer_is_not_enough(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict(sonido.WORK, sha256=hashlib.sha256(b"obra").hexdigest()):
            base = fake_base(folder)
            for path in (base / "bancos/vcsl").rglob("M_*.wav"):
                if path.name.split("_")[1] not in ("C3", "F#3"):
                    path.unlink()
            text = "\n".join(sonido.missing(base, head))
        self.assertRegex(text, "«marimba», capa loud: ninguna a 3 semitono.s. o menos de .*D5")

    def test_a_voice_outside_the_checked_range_is_refused(self):
        with self.assertRaisesRegex(ValueError, "la voz bassus se sale de su ámbito"):
            sonido.excerpt(TRACKS[:3] + [[(30, F, F + 1)]])


class AnyLayer(unittest.TestCase):
    def test_a_note_in_another_layer_is_enough_and_a_note_in_none_is_not(self):
        with tempfile.TemporaryDirectory() as folder:
            base = fake_base(folder)
            bank = base / "bancos/salamander/Samples"
            for path in bank.glob("*.flac"):
                path.unlink()
            # Cada capa tiene un do grave; el do central solo está en la 5.
            for name in (*(f"C3v{c}.flac" for c in sonido.INSTRUMENTS["piano"]["capas"]), "C4v5.flac"):
                (bank / name).touch()
            def gaps(note, **kw):
                return "\n".join(sonido.missing(base, head, works=[], reach={"piano": {note}}, **kw))
            self.assertIn("C4", gaps(60))
            self.assertEqual(gaps(60, any_layer=True), "")
            self.assertRegex(gaps(120, any_layer=True), r"ninguna a 1 semitono\(s\) o menos de C9")


try:
    import numpy
except ImportError:
    numpy = None


@unittest.skipUnless(numpy, "sin numpy: estas pruebas se corren dentro de la imagen (motor/muestreado.md)")
class Audio(unittest.TestCase):
    def test_a_wide_take_is_levelled_by_what_is_heard_not_by_its_mono_sum(self):
        t = numpy.arange(48000) / 48000
        tone = sum(numpy.sin(2 * numpy.pi * 440 * h * t) / h for h in (1, 2, 3)) * 0.1
        wide = numpy.stack([tone, -0.6 * tone], 1)         # casi en contrafase: en mono se cancela
        with mock.patch.object(sonido, "load", return_value=(48000, wide)):
            mono, heard = sonido.measure_sample("x", 69), sonido.measure_sample("x", 69, 0.6)
        expected = 10 * numpy.log10(numpy.mean(tone[:19200] ** 2) * (0.2 ** 2 + (0.8 * 0.6) ** 2))
        self.assertAlmostEqual(heard["rms"], expected, delta=0.1)
        self.assertGreater(heard["rms"] - mono["rms"], 8)
        peak = 20 * numpy.log10(numpy.abs(tone).max() * (0.2 + 0.8 * 0.6))        # máx |M ± 0,6·S|, no el de los canales sin estrechar
        self.assertAlmostEqual(heard["cresta"], peak - expected, delta=0.1)

    def test_a_take_measured_with_another_width_is_refused(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(sonido, "samples", return_value=[(60, 0, Path(folder, "bancos/a"))]):
            facts = {str(Path(folder, "bancos/a")): {"width": None}}
            with self.assertRaisesRegex(ValueError, "medida con otro ancho"):
                sonido.mix_parts(Path(folder), Path(folder), "p", (("v", "piano", 0, 0.0),), [[(60, 60, 0.0, 1.0)]], None, -16, 2.0, facts, {}, {},
                                 measure_width=0.6)

    @unittest.skipUnless(shutil.which("sfizz_render"), "sin sfizz_render: solo dentro de la imagen")
    def test_with_padding_a_part_sounds_until_its_release_ends(self):
        from scipy.io import wavfile
        with tempfile.TemporaryDirectory() as folder:
            take = Path(folder, "bancos", "do.wav")
            take.parent.mkdir()
            tone = numpy.sin(2 * numpy.pi * 261.63 * numpy.arange(3 * sonido.RATE) / sonido.RATE) * 0.2
            wavfile.write(take, sonido.RATE, numpy.stack([tone, tone], 1).astype(numpy.float32))
            hall = numpy.zeros((10, 2))
            hall[0] = 1
            with mock.patch.object(sonido, "samples", return_value=[(60, 0, take)]), \
                    mock.patch.object(sonido, "measure_sample", return_value={"cents": 0, "rms": -17.0, "cresta": 13.0, "offset": 0}):
                mix = sonido.mix_parts(Path(folder), Path(folder), "p", (("v", "piano", 0, 0.0),), [[(60, 80, 0.0, 1.0)]], hall, -16, 3.0, {}, {},
                                       {}, tail_s=0.5, pad=True)
        sounding = numpy.abs(mix).max(1)
        last = numpy.nonzero(sounding > 1e-5)[0][-1]
        self.assertGreater(last / sonido.RATE, 1.1)                                # sigue tras soltar la nota
        self.assertLess(sounding[last - 47:last + 1].max(), 0.01 * sounding.max())  # y acaba sin salto


    def test_with_padding_the_fade_ends_where_it_says(self):
        short = numpy.ones((sonido.RATE, 2)) * 0.1         # las notas acaban al segundo y se piden dos
        def fake(order, **kw):
            Path(order[order.index("--wav") + 1]).touch()
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(sonido, "samples", return_value=[(60, 0, Path(folder, "bancos/a"))]), \
                mock.patch.object(sonido, "measure_sample", return_value={"cents": 0, "rms": -20.0, "cresta": 13.0, "offset": 0}), \
                mock.patch.object(sonido.subprocess, "run", fake), mock.patch.object(sonido, "load", return_value=(sonido.RATE, short)):
            hall = numpy.zeros((10, 2))
            hall[0] = 1
            def mix(**kw):
                return sonido.mix_parts(Path(folder), Path(folder), "p", (("v", "piano", 0, 0.0),), [[(60, 60, 0.0, 1.0)]], hall, -16, 2.0, {}, {}, {},
                                        tail_s=0.5, **kw)
            self.assertEqual(len(mix()), sonido.RATE)
            self.assertEqual(len(mix(pad=True)), 2 * sonido.RATE)


class Output(unittest.TestCase):
    def refused(self, out, base):
        with self.assertRaisesRegex(SystemExit, "dentro del repo"):
            sonido.main(["hacer", "--base", base, "--salida", str(out)])

    def test_this_repo_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            link = Path(folder, "enlace")
            link.symlink_to(HERE)
            for out in (HERE.parent, HERE.parent / "no" / "existe", link / "prueba", os.path.relpath(HERE / "prueba")):
                self.refused(out, folder)

    def test_worktrees_and_nested_repos_are_refused_and_outside_passes(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        with tempfile.TemporaryDirectory() as folder:
            repo, tree = Path(folder, "repo"), Path(folder, "arbol")

            def git(*args):
                subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.hooksPath=/dev/null", *args],
                               check=True, capture_output=True, env=env)
            git("init", "-q", str(repo))
            git("-C", str(repo), "commit", "-q", "--allow-empty", "-m", "uno")
            git("-C", str(repo), "worktree", "add", "-q", str(tree))
            git("init", "-q", str(repo / "dentro"))
            for ours, out in ((repo, tree / "prueba"), (tree, repo / "prueba"), (repo, repo / "dentro" / "prueba")):
                with mock.patch.object(sonido, "REPO", ours, create=True):
                    self.refused(out, folder)
            with mock.patch.object(sonido, "REPO", repo, create=True), self.assertRaisesRegex(SystemExit, "motor/muestreado.md"):
                sonido.main(["hacer", "--base", folder, "--salida", folder + "/fuera"])


class Card(unittest.TestCase):
    def test_each_excerpt_says_how_it_was_played(self):
        run = subprocess.run

        def fake(order, **kw):
            if order[0] == "git":
                return run(order, **kw)
            if order[0] == "podman":
                work = Path(order[order.index("--trabajo") + 1])
                (work / "medidas.json").write_text(json.dumps({"extractos": {n: {} for n in sonido.EXCERPTS}, "referencias": {}, "dudosas": []}))
            else:
                Path(order[-1]).write_bytes(b"audio")
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(sonido, "missing", return_value=[]), \
                mock.patch.object(sonido.subprocess, "run", fake), mock.patch.object(sonido, "seconds_of", return_value=30.0), \
                mock.patch.object(sonido, "loudness", return_value={"lufs": sonido.LUFS, "pico": -10.0, "lra": 1.0}):
            sonido.make(folder + "/base", folder + "/out", [])
            card = json.loads(Path(folder, "out", "fuentes.json").read_text())
        how = {n: (e.get("acordes_desplegados"), e.get("cola_de_nota_s")) for n, e in card["extractos"].items()}
        self.assertEqual(how, {"sonido-1": (True, 0.12), "sonido-2": (False, 0.05), "sonido-3": (True, 0.12), "sonido-4": (False, 0.05)})
        self.assertNotIn("desplegados", card["cadena"]["interpretacion"])


class Limits(unittest.TestCase):
    def test_a_whole_piece_is_refused(self):
        sonido.check_length(45)
        with self.assertRaisesRegex(SystemExit, "puerta de direccion.py"):
            sonido.check_length(45.1)

    def test_make_refuses_a_long_excerpt_before_rendering(self):
        with mock.patch.object(sonido, "missing", return_value=[]), mock.patch.object(sonido, "LAST", 90), \
                mock.patch.object(sonido.subprocess, "run") as run, self.assertRaisesRegex(SystemExit, "el máximo son 45"):
            sonido.make("/no", "/no", [])
        run.assert_not_called()

    def test_same_loudness_and_never_over_the_peak(self):
        levels = {"a": {"lufs": -30.0, "pico": -20.0}, "b": {"lufs": -25.0, "pico": -8.0}}
        target, gains = sonido.shared_gain(levels)
        self.assertAlmostEqual(target, -20.2)
        for name, m in levels.items():
            self.assertAlmostEqual(m["lufs"] + gains[name], target)
            self.assertLessEqual(m["pico"] + gains[name], sonido.PEAK)
        self.assertEqual(sonido.shared_gain({"a": levels["a"]})[0], sonido.LUFS)


if __name__ == "__main__":
    unittest.main()
