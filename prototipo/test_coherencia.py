"""Pruebas de la coherencia con lo declarado (GVMG-31): tonalidad, nota en la marca y Motivo, con audio sintético."""
import array
import math
import random
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import coherencia  # noqa: E402
import comprobador  # noqa: E402
import notas  # noqa: E402
import test_comprobador as base  # noqa: E402

RATE = 48000
FOLDER = None


def setUpModule():
    global FOLDER
    FOLDER = tempfile.TemporaryDirectory()


def tearDownModule():
    FOLDER.cleanup()


def tone(name, start, length, amp=0.2):
    """(nota, inicio, duración, fuerza): ataque de 8 ms, tres armónicos y caída, como una cuerda pulsada."""
    return name, start, length, amp


def mix(seconds, tones, rate=RATE):
    out = [0.0] * round(seconds * rate)
    for name, start, length, amp in tones:
        hertz = 440 * 2 ** ((notas.midi(name) - 69) / 12)
        first = round(start * rate)
        for k in range(min(round(length * rate), len(out) - first)):
            t = k / rate
            shape = min(t / 0.008, 1, (length - t) / 0.02) * math.exp(-t / 0.8)
            out[first + k] += amp * shape * sum(math.sin(2 * math.pi * n * hertz * t) / 2 ** (n - 1) for n in (1, 2, 3) if n * hertz < rate / 2)
    return out


def write(name, mono, rate=RATE, width=2):
    path = Path(FOLDER.name) / name
    full = 2 ** (8 * width - 1) - 1
    with wave.open(str(path), "wb") as file:
        file.setparams((2, width, rate, 0, "NONE", ""))
        if width == 2:
            file.writeframes(array.array("h", (round(max(-1, min(v, 1)) * full) for v in mono for _ in "LR")).tobytes())
        else:
            file.writeframes(b"".join(round(max(-1, min(v, 1)) * full).to_bytes(width, "little", signed=True) * 2 for v in mono))
    return path


def look(path, coherent=None, **marks):
    piece = {"marcas": marks}
    if coherent is not None:
        piece["coherencia"] = coherent
    return coherencia.coherence_problems(path, piece, None, None, None)


def mark(second, note, margin=0.2):
    return {"s": second, "margen_s": margin, "pide": "ataque", "nota": note}


def key(name):
    return {"tonalidad": name}


def motif(written, times=(0, 0.5, 1, 1.5), veces=1):
    return {"motivo": {"notas": [list(pair) for pair in zip(written.split(), times)], "veces": veces}}


def scale(names, step=0.4):
    return [tone(name, k * step, step) for k, name in enumerate(names.split())]


DO = "do4 mi4 sol4 do5 sol4 mi4 do4 fa4 la4 do5 sol4 si4 re5 do5 mi4 re4 do4"
MOTIF = "sol3 do4 si3 mi4"


def phrase(start, written=MOTIF, times=(0, 0.3, 0.6, 0.9), amp=0.2):
    return [tone(name, start + at, 0.3, amp) for name, at in zip(written.split(), times)]


class Keys(unittest.TestCase):
    def test_the_declared_key_passes_and_another_fails_with_both_figures(self):
        path = write("do.wav", mix(7, scale(DO)))
        found, measures = look(path, key("do mayor"))
        self.assertEqual(found, [])
        self.assertEqual(measures["tonalidad"]["mejor"], "do mayor")
        found, _ = look(path, key("fa# mayor"))
        self.assertEqual(len(found), 1, found)
        self.assertRegex(found[0], r"^coherencia\.tonalidad: se pide fa# mayor \(-?0\.\d\d\) y lo que más se parece es do mayor \(0\.\d\d\): "
                                   r"la diferencia pasa de 0\.1$")

    def test_the_same_music_a_tone_higher_is_not_the_declared_key(self):
        higher = " ".join(notas.spoken(notas.midi(n) + 2) for n in DO.split())
        found, _ = look(write("re.wav", mix(7, scale(higher))), key("do mayor"))
        self.assertIn("lo que más se parece es re mayor", "\n".join(found))

    def test_noise_drum_and_silence_have_no_key(self):
        chance = random.Random(1)
        noise = [chance.uniform(-0.3, 0.3) for _ in range(5 * RATE)]
        drum = [(0.5 * chance.uniform(-1, 1) * math.exp(-30 * (k / RATE % 0.5))
                 + 0.6 * math.sin(2 * math.pi * (50 + 90 * math.exp(-25 * (k / RATE % 0.5))) * (k / RATE % 0.5)) * math.exp(-9 * (k / RATE % 0.5)))
                for k in range(5 * RATE)]
        for name, mono in (("ruido", noise), ("tambor", drum), ("silencio", [0.0] * RATE)):
            with self.subTest(name):
                found, _ = look(write(f"{name}.wav", mono), key("do mayor"))
                self.assertEqual(len(found), 1, found)
                self.assertRegex(found[0], r"^coherencia\.tonalidad: se pide do mayor y no se puede decir: el audio no tiene altura clara")


class Notes(unittest.TestCase):
    def one(self, name, tones, second, note, seconds=4, margin=0.2):
        return look(write(name, mix(seconds, tones)), golpe=mark(second, note, margin))

    def assertStarts(self, result, second):
        found, measures = result
        self.assertEqual(found, [])
        self.assertAlmostEqual(measures["notas"]["golpe"]["s"], second, delta=0.05)

    def assertMissing(self, result, *texts):
        found, _ = result
        self.assertEqual(len(found), 1, found)
        for text in ("marcas.golpe: se pide", *texts):
            self.assertIn(text, found[0])

    def test_the_note_on_the_mark_and_another_one(self):
        self.assertStarts(self.one("mi.wav", [tone("mi4", 1.5, 1)], 1.5, "mi4"), 1.5)
        self.assertMissing(self.one("sol.wav", [tone("sol4", 1.5, 1)], 1.5, "mi4"), "que empiece mi4 a 0.2 s o menos", "ahí empieza sol4 (en 1.5 s)",
                           "en 1.5 s")

    def test_a_note_already_sounding_does_not_start(self):
        self.assertMissing(self.one("ya.wav", [tone("mi4", 0.5, 3)], 1.5, "mi4"), "ahí no empieza ninguna nota clara")

    def test_struck_again_while_it_rings(self):
        self.assertStarts(self.one("otra.wav", [tone("mi4", 0.5, 3, 0.1), tone("mi4", 1.5, 1, 0.4)], 1.5, "mi4"), 1.5)

    def test_outside_the_margin(self):
        self.assertMissing(self.one("tarde.wav", [tone("mi4", 1.9, 1)], 1.5, "mi4"), "ahí no empieza", "en 1.5 s")

    def test_at_the_very_start_and_end(self):
        self.assertStarts(self.one("principio.wav", [tone("mi4", 0, 1)], 0, "mi4"), 0)
        self.assertStarts(self.one("final.wav", [tone("mi4", 3.7, 0.3)], 3.7, "mi4"), 3.7)

    def test_a_piece_shorter_than_the_window(self):
        self.assertStarts(self.one("corta.wav", [tone("mi4", 0, 0.1)], 0, "mi4", seconds=0.1), 0)

    def test_the_lowest_and_highest_notes_and_beyond(self):
        self.assertStarts(self.one("grave.wav", [tone("la1", 1, 1.5)], 1, "la1"), 1)
        self.assertStarts(self.one("agudo.wav", [tone("do7", 1, 1)], 1, "do7"), 1)
        for name in ("lab1", "do#7"):
            self.assertMissing(self.one("fuera.wav", [tone("mi4", 1, 1)], 1, name), "no se puede mirar: solo se miran de la1 a do7")

    def test_the_harmonic_of_a_lower_note_is_not_the_note(self):
        self.assertMissing(self.one("armonico.wav", [tone("mi3", 1, 1)], 1, "mi6"), "ahí empieza mi3")

    def test_another_sample_rate(self):
        path = write("cd.wav", mix(3, [tone("mi4", 1, 1)], 44100), 44100)
        self.assertStarts(look(path, golpe=mark(1, "mi4")), 1)


class Motifs(unittest.TestCase):
    TWICE = phrase(0.5) + phrase(1.7)                     # pegados: el segundo empieza donde tocaría la nota siguiente

    def check(self, name, tones, asked, seconds=4):
        return look(write(name, mix(seconds, tones)), asked)

    def assertHeard(self, result, *seconds):
        found, measures = result
        self.assertEqual(found, [])
        self.assertEqual(measures["motivo"]["veces"], len(seconds))
        for heard, expected in zip(measures["motivo"]["s"], seconds):
            self.assertAlmostEqual(heard, expected, delta=0.05)

    def assertNotHeard(self, result, written, times):
        found, _ = result
        self.assertEqual(len(found), 1, found)
        self.assertRegex(found[0], rf"^coherencia\.motivo: se pide {written} \d+ veces y suena {times}( \(en [\d., ]+ s\))?$")

    def test_twice_in_a_row(self):
        self.assertHeard(self.check("dos.wav", self.TWICE, motif(MOTIF, veces=2)), 0.5, 1.7)
        self.assertNotHeard(self.check("dos.wav", self.TWICE, motif(MOTIF, veces=3)), MOTIF, 2)

    def test_at_another_speed_and_with_other_units(self):
        self.assertHeard(self.check("lento.wav", phrase(0.5, times=(0, 0.7, 1.4, 2.1)), motif(MOTIF, (0, 1, 2, 3))), 0.5)

    def test_other_note_order_rhythm_or_octave(self):
        for written, times in (("sol3 do4 si3 fa4", (0, 0.5, 1, 1.5)), ("do4 sol3 si3 mi4", (0, 0.5, 1, 1.5)), (MOTIF, (0, 1, 1.5, 2)),
                               ("sol4 do5 si4 mi5", (0, 0.5, 1, 1.5))):
            with self.subTest(written=written, times=times):
                self.assertNotHeard(self.check("uno.wav", phrase(0.5), motif(written, times)), written, 0)

    def test_a_note_between_two_of_the_motif_breaks_it(self):
        apart = (0, 0.6, 1.2, 1.8)
        self.assertHeard(self.check("limpio.wav", phrase(0.5, times=apart), motif(MOTIF)), 0.5)
        self.assertNotHeard(self.check("cruzado.wav", phrase(0.5, times=apart) + [tone("la3", 0.8, 0.3)], motif(MOTIF)), MOTIF, 0)

    def test_what_cannot_be_looked_at(self):
        path = write("uno.wav", mix(3, phrase(0.5)))
        found, _ = look(path, motif("sol3 do4", (0, 0)))
        self.assertEqual(found, ["coherencia.motivo: se pide sol3 do4 y no se puede mirar: hacen falta dos notas a distinto tiempo"])
        found, _ = look(path, motif("sol0 do4", (0, 1)))
        self.assertIn("no se puede mirar: solo se miran notas de la1 a do7", "\n".join(found))


class Declared(unittest.TestCase):
    def test_nothing_declared_nothing_built(self):
        with mock.patch.object(coherencia, "Base", side_effect=AssertionError):
            for coherent in (None, {}, {"tempo": []}):
                self.assertEqual(look("no-existe.wav", coherent, golpe={"s": 1, "margen_s": 0.2, "pide": "ataque"}), ([], {}))

    def test_an_unreadable_audio_fails_each_thing_declared(self):
        path = Path(FOLDER.name) / "roto.wav"
        path.write_bytes(b"esto no es un audio")
        found, measures = look(path, {**key("do mayor"), **motif(MOTIF)}, golpe=mark(1, "mi4"))
        self.assertEqual([line.split(": no se ha podido mirar: ")[0] for line in found], ["coherencia.tonalidad", "coherencia.motivo", "marcas.golpe"], found)
        self.assertEqual(measures, {})

    def test_the_checker_asks_and_reports(self):
        path = write("pieza.wav", mix(3, [tone("mi4", 1, 1.5)]), width=3)
        piece = base.bare(segundos=3, marcas={"golpe": mark(1, "sol4")}, coherencia=key("do mayor"))
        found, measures = comprobador.audio_problems(path, piece)
        self.assertIn("marcas.golpe: se pide que empiece sol4 a 0.2 s o menos y ahí empieza mi4 (en 1 s), en 1 s", found)
        self.assertIn("tonalidad", measures["coherencia"])


if __name__ == "__main__":
    unittest.main()
