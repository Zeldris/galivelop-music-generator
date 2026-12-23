"""Pruebas de la prueba de sonido (sonido.py); sin muestras reales, sin podman y sin audio."""
import contextlib
import hashlib
import io
import re
import sys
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


def fake_base(folder):
    """Una instalación con archivos vacíos que se llaman como los de verdad."""
    base = Path(folder)
    names = {"arpa": "KS_{n}_{c}1.wav", "arpa celta": "EW_{n}_v{c}_RR1.wav", "strumstick": "S_{n}_vl{c}_rr1.wav", "marimba": "M_{n}_{c}_01.wav",
             "piano": "{n}v{c}.flac", "contrabajo pizz.": "B_{n}_v{c}_rr1.wav", "violas pizz.": "V_{n}_v{c}_rr1.wav", "chelos pizz.": "C_{n}_v{c}_RR1.wav"}
    for name, spec in sonido.INSTRUMENTS.items():
        target = base / "bancos" / spec["banco"] / spec["carpeta"]
        target.mkdir(parents=True, exist_ok=True)
        for layer in spec["capas"]:
            for note in ("C3", "F#3"):
                (target / names[name].format(n=note, c=layer)).touch()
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
