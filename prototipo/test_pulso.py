"""Pruebas del tempo y la repetición (GVMG-31): el tempo con listas de ataques, la repetición con audio sintético."""
import math
import random
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import coherencia  # noqa: E402
import comprobador  # noqa: E402
import notas  # noqa: E402
import pulso  # noqa: E402
import test_comprobador as base  # noqa: E402
from test_coherencia import RATE, look, mix, setUpModule, tearDownModule, tone, write  # noqa: E402, F401

STEP = 60 / 96 / 2                          # corcheas a 96


def grid(count, step=STEP, begin=0.1):
    return [begin + k * step for k in range(count)]


def tempo(attacks, ppm=96, begin=0, end=25, parts=2):
    return pulso.tempo_problems(attacks, [{"desde_s": begin, "hasta_s": end, "ppm": ppm, "partes": parts}])


class Tempo(unittest.TestCase):
    def passes(self, attacks, **asked):
        self.assertEqual(tempo(attacks, **asked)[0], [])

    def fails(self, attacks, text, **asked):
        found = tempo(attacks, **asked)[0]
        self.assertEqual(len(found), 1, found)
        self.assertRegex(found[0], r"^coherencia\.tempo\[0\]: se pide .*" + text)

    def test_the_declared_pace_passes_and_another_says_which_one_fits(self):
        self.passes(grid(79))
        self.assertEqual(tempo(grid(79))[1][0]["ppm"], 96)
        for ppm in (93, 99):
            with self.subTest(ppm):
                self.fails(grid(79), r"el paso no es ese: lo que casa cerca son 96\.[0-9] ppm, en 0 s$", ppm=ppm)

    def test_no_pulse_and_hardly_any_attack(self):
        chance = random.Random(3)
        self.fails(sorted(chance.uniform(0, 25) for _ in range(60)), r"no hay un pulso claro: los ataques no caen en la rejilla .*, en 0 s$")
        self.fails(grid(5), r"no se puede mirar: hay 5 ataques, y hacen falta 8, en 0 s$")
        self.fails(grid(12), r"no hay un pulso claro: hay pocos ataques, en 4 s$")
        self.fails([], r"hay 0 ataques")

    def test_a_pace_slightly_off_runs_away_along_the_stretch(self):
        for off, way in ((1.005, "retrasa"), (0.995, "adelanta"), (1.01, "retrasa")):
            with self.subTest(off):
                self.fails(grid(79, STEP * off), rf"el pulso se corre: va a 9\d\.\d ppm, y en \d+ s se {way} \d+ ms, en 0 s$")
        self.passes(grid(79, STEP * 1.002))

    def test_the_pace_is_estimated_with_all_the_attacks(self):
        for ppm, end, way, seen in ((94.08, 25, "retrasa", r"94\.[01]"), (97.97, 25, "adelanta", r"9(7\.9|8\.0)"), (94.1, 10, "retrasa", r"94\.[01]")):
            with self.subTest(ppm=ppm, end=end):
                step = 30 / ppm
                self.fails(grid(int((end - 0.1) / step) + 1, step), rf"el pulso se corre: va a {seen} ppm, y en \d+ s se {way} \d+ ms, en 0 s$", end=end)

    def test_under_fifty_milliseconds_it_is_not_running_away(self):
        step = STEP * 1.005                                   # 45 ms en 9 s, 60 ms en 12 s
        self.passes(grid(29, step), end=10)
        self.fails(grid(39, step), r"el pulso se corre: va a 95\.5 ppm, y en 12 s se retrasa 60 ms", end=13)

    def test_three_of_every_four_chunks_have_to_fit(self):
        def off_beat(begin, end):
            return [t + STEP / 2 if begin <= t < end and k % 2 else t for k, t in enumerate(grid(64))]

        self.passes(off_beat(0, 4), end=20)                   # cuatro trozos, y uno no casa
        two = [t + STEP / 2 if (t < 4 or t >= 16) and k % 2 else t for k, t in enumerate(grid(64))]
        self.fails(two, r"no hay un pulso claro: los ataques no caen en la rejilla", end=20)

    def test_with_sparse_regular_attacks_the_nearest_pace_is_the_one(self):
        for seed in range(6):
            with self.subTest(seed):                          # una nota cada 2 s: a 232,5 ppm caen casi igual de bien
                chance = random.Random(seed)
                attacks = [0.1 + k * 2 + chance.gauss(0, 0.004) for k in range(10)]
                found, measures = tempo(attacks, ppm=240, end=20, parts=4)
                self.assertEqual(found, [])
                self.assertAlmostEqual(measures[0]["ppm"], 240, delta=0.5)
        late = [0.1 + k * 2 * 1.004 for k in range(10)]       # corrido de verdad, un 0,4 %: sigue fallando
        self.fails(late, r"el pulso se corre: va a 239\.\d ppm", ppm=240, end=20, parts=4)

    def test_without_three_attacks_between_pauses_there_is_no_pace_to_give(self):
        pairs = [at + k * STEP for at in grid(6, STEP * 12, 0.1) for k in (0, 1)]
        found, measures = tempo(pairs, end=23)
        self.assertEqual(found, [])
        self.assertNotIn("ppm", measures[0])

    def test_a_late_second_eighth_a_stray_attack_and_a_little_rubato_pass(self):
        chance = random.Random(4)
        swung = [t + (0.04 if k % 2 else 0) + chance.uniform(-0.015, 0.015) for k, t in enumerate(grid(79))]
        self.passes(sorted([*swung, 5.27, 17.4]))

    def test_a_pulse_that_stops_and_comes_back_in_another_phase(self):
        self.passes([*grid(36), *grid(40, begin=0.1 + 36 * STEP + 5.73)])

    def test_triplets_need_three_parts(self):
        triplets = grid(118, 60 / 96 / 3)
        self.passes(triplets, parts=3)
        self.fails(triplets, r"no hay un pulso claro")

    def test_half_is_told_apart_and_double_is_not(self):
        self.fails(grid(79), r"no hay un pulso claro", ppm=48)
        self.passes(grid(79), ppm=192)                       # límite: caen en una de cada dos líneas de la rejilla

    def test_each_stretch_on_its_own_and_from_its_own_second(self):
        attacks = [*grid(32), *grid(24, 60 / 120 / 2, begin=12)]
        stretches = [{"desde_s": 0, "hasta_s": 10, "ppm": 96, "partes": 2}, {"desde_s": 12, "hasta_s": 18, "ppm": 112, "partes": 2}]
        found, measures = pulso.tempo_problems(attacks, stretches)
        self.assertEqual(len(found), 1, found)
        self.assertRegex(found[0], r"^coherencia\.tempo\[1\]: se pide 112 ppm en 2 partes de 12 a 18 s y el paso no es ese: .* 120\.\d ppm, en 12 s$")
        self.assertEqual(len(measures), 2)

    def test_the_checker_hands_over_the_attacks_of_the_audio(self):
        def played(name, step, count, jitter=0.0):
            chance = random.Random(1)
            notes = [tone(("do4", "mi4", "sol4")[k % 3], 0.2 + k * step + chance.uniform(0, jitter), 0.25, 0.3) for k in range(count)]
            return write(name, mix(12.5, notes, 48000), 48000, width=3)

        for name, path, ppm, reason in (("a su paso", played("a-su-paso.wav", STEP, 38), 96, None),
                                        ("otro paso", played("otro-paso.wav", STEP, 38), 103, "el paso no es ese: lo que casa cerca son 96"),
                                        ("se corre", played("se-corre.wav", 30 / 95.2, 38), 96, "el pulso se corre: va a 95"),
                                        ("sin pulso", played("sin-pulso.wav", STEP, 36, 0.3), 96, "no hay un pulso claro")):
            with self.subTest(name):
                piece = base.bare(segundos=12.5, coherencia={"tempo": [{"desde_s": 0, "hasta_s": 12.5, "ppm": ppm, "partes": 2}]})
                found, measures = comprobador.audio_problems(path, piece)
                said_so = [line for line in found if line.startswith("coherencia.tempo")]
                self.assertEqual(len(said_so), 0 if reason is None else 1, found)
                if reason:
                    self.assertRegex(said_so[0], r"^coherencia\.tempo\[0\]: se pide .*" + reason)
                self.assertIn("tempo", measures["coherencia"])


def tune(seed, begin, seconds):
    """Notas secas cada cuarto de segundo, al azar pero siempre las mismas para la misma semilla."""
    chance = random.Random(seed)
    names = "do4 re4 mi4 fa4 sol4 la4 si4 do5 re5 mi5 do3 sol3".split()
    return [tone(chance.choice(names), begin + k * 0.25, 0.22) for k in range(round(seconds * 4))]


def looped(name, period, times):
    """Una frase de `period` s repetida `times` veces."""
    once = mix(period, tune(1, 0, period // 0.25 * 0.25))
    return write(name, once * times)


def said(path, accepted=None):
    piece = {"marcas": {}}
    if accepted is not None:
        piece["aceptado"] = {"repetido_pct": {"valor": accepted, "fuente": "Q-1"}}
    found, measures = coherencia.coherence_problems(path, piece, None, None, None)
    return found, measures.get("repetido_pct")


class Repetition(unittest.TestCase):
    def healthy(self, path, most=0):
        found, part = said(path)
        self.assertEqual(found, [])
        self.assertLessEqual(part, most)

    def test_a_loop_is_said_with_its_part_and_an_example(self):
        found, part = said(looped("bucle.wav", 5.0, 3))
        self.assertEqual(part, 100)
        self.assertEqual(len(found), 1, found)
        self.assertRegex(found[0], r"^la repetición: el 100 % de la pieza \(ventanas de 4 s\) es casi un calco de otra parte y el límite es 30 %; "
                                   r"de \d+\.\d\d a \d+\.\d\d s está casi igual en \d+\.\d\d s$")
        self.healthy(write("sin-bucle.wav", mix(15, tune(2, 0, 15))))

    def test_a_loop_that_does_not_fit_the_instants(self):
        self.assertGreater(said(looped("bucle-105.wav", 60 / 105 * 8, 6))[1], 30)

    def test_one_short_phrase_again_is_little(self):
        phrase = tune(3, 0, 4.5)
        again = [(name, at + 15, length, amp) for name, at, length, amp in phrase]
        self.healthy(write("una-vez.wav", mix(25, phrase + tune(4, 4.5, 10.5) + again + tune(5, 19.5, 5.5))), most=20)

    def test_a_held_note_with_vibrato_is_not_repetition(self):
        chance, phase, rate, held = random.Random(2), 0.0, 5.3, []
        for k in range(10 * RATE):
            if k % (RATE // 4) == 0:
                rate = 5.3 * (1 + chance.uniform(-0.15, 0.15))
            phase += 2 * math.pi * rate / RATE
            held.append(sum(0.12 / h * math.sin(2 * math.pi * f * h * k / RATE + f * h * (2 ** (0.3 / 12) - 1) / 5.3 * math.sin(phase))
                            for h in (1, 2, 3) for f in (220, 330)))
        self.healthy(write("vibrato.wav", held))

    def test_an_ostinato_of_half_a_second_is_repetition(self):
        notes = [tone(("la3", "si3")[k % 2], k * 0.25, 0.22) for k in range(40)]
        found, part = said(write("ostinato.wav", mix(10, notes)))
        self.assertGreater(part, 90)
        self.assertRegex(found[0], r"^la repetición: el \d+ % de la pieza")

    def test_a_window_counts_from_half_of_it_sounding(self):
        one, other, hush = [1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]
        self.assertEqual(pulso.moving([one, other, hush, hush], [True, True, False, False], 4), [True])
        self.assertEqual(pulso.moving([one, other, hush, hush, hush, hush], [True, True] + [False] * 4, 6), [False])

    def test_forty_db_under_the_loudest_is_silence(self):
        for under, heard in ((39, True), (41, False)):
            with self.subTest(under):
                quiet = 1.5 * 10 ** (-under / 10)
                self.assertEqual(pulso.profiles([[1.0, 0.5], [quiet * 2 / 3, quiet / 3]])[1], [True, heard])

    def test_a_held_chord_silence_and_a_fading_end_are_not_repetition(self):
        hertz = [440 * 2 ** ((notas.midi(name) - 69) / 12) for name in ("do3", "mi4", "sol4")]
        held = [sum(0.2 * math.sin(2 * math.pi * f * k / RATE) for f in hertz) for k in range(12 * RATE)]
        self.healthy(write("tenido.wav", held), most=2)
        self.healthy(write("apagado.wav", [v * 0.55 ** (k / RATE) for k, v in enumerate(held)]), most=2)          # 5 dB cada segundo
        self.healthy(write("callado.wav", mix(16, tune(6, 0, 2) + tune(7, 14, 2))))

    def test_the_accepted_part_only_loosens(self):
        path = looped("bucle.wav", 5.0, 3)
        self.assertEqual(said(path, 100), ([], 100))
        self.assertIn("el límite es 60 %, lo aceptado (sin la excepción, 30);", said(path, 60)[0][0])
        self.assertIn("el límite es 30 %", said(path, 5)[0][0])

    def test_a_short_piece_is_not_looked_at(self):
        with mock.patch.object(coherencia, "Base", side_effect=AssertionError):
            levels = types.SimpleNamespace(count=799)
            self.assertEqual(coherencia.coherence_problems("no-existe.wav", {"marcas": {}}, levels, None, None), ([], {}))
        self.assertEqual(said(looped("corto.wav", 3.9, 2)), ([], None))


if __name__ == "__main__":
    unittest.main()
