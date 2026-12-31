"""Pruebas de la orquesta muestreada de GVMG-94 (`orquesta.py`): el reparto entre músicos, los transportes, las salas y las llegadas. Con sonidos inventados: no cargan bancos.

  python3 -m unittest prototipo/test_orquesta.py
"""
import itertools
import math
import re
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import orquesta  # noqa: E402
import sonido  # noqa: E402
import tribu  # noqa: E402

try:
    import numpy
    import scipy  # noqa: F401
except ImportError:
    numpy = None

RATE = 48000
HORNS = [(root, layer, Path(f"/b/trompa_{root}_{layer}.wav")) for root in range(40, 66, 3) for layer in range(3)]


def played(notes, name="trompas", found=HORNS, position=0.0, **fact):
    return orquesta.score(name, found, notes, lambda path, root: {"dura": 5.0, "cents": 0.0, "golpe": 0.0, **fact}, position)


def speed(event, cents=0.0):
    """Lo que acelera sfizz una toma al transportarla."""
    return 2 ** ((event["nota"] - event["altura"] + (event["cents"] - cents) / 100) / 12)


def write_wav(path, sound, rate=RATE):
    data = (numpy.clip(sound, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as f:
        f.setnchannels(2)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(data.tobytes())


class Section(unittest.TestCase):
    def test_every_player_has_another_take(self):
        """La misma toma dos veces a la vez, con unos milisegundos de diferencia, es un filtro de peine."""
        for note in range(41, 65):
            group = played([(note, 0, 1, 100)])
            self.assertEqual(len(group), 6)
            self.assertEqual(len({e["archivo"] for e in group}), 6, note)
            self.assertLessEqual(max(abs(e["altura"] - note) for e in group), 5)

    def test_players_are_detuned_late_and_apart(self):
        group = played([(50, 1, 1, 100)], position=-0.3)
        self.assertEqual({abs(e["cents"]) for e in group} - set(range(4, 13)), set())
        self.assertLess(abs(sum(e["cents"] for e in group)), 1)
        late = sorted(e["desde"] - 1 for e in group)
        self.assertEqual(late[0], 0)
        self.assertTrue(all(0.005 <= t <= 0.025 for t in late[1:]), late)
        self.assertEqual(sorted(round(e["posicion"], 2) for e in group), [-0.65, -0.51, -0.37, -0.23, -0.09, 0.05])

    def test_fewer_takes_fewer_players(self):
        self.assertEqual(len(played([(50, 0, 1, 100)], found=[(50, 0, Path("/b/a.wav")), (51, 0, Path("/b/b.wav"))])), 2)

    def test_repeated_notes_rotate_the_takes(self):
        group = played([(50, i * 0.3, 0.2, 100) for i in range(3)], "trompas cortas", HORNS + [(root, layer, Path(f"{path}2")) for root, layer, path in HORNS])
        by_note = [frozenset(e["archivo"] for e in group[i:i + 6]) for i in (0, 6, 12)]
        self.assertFalse(by_note[0] & by_note[1])
        self.assertEqual(by_note[0], by_note[2])

    def test_long_notes_breathe_one_by_one(self):
        """Nadie pasa del final de su toma, que se acorta al subirla, no queda ningún hueco y no respiran todos a la vez."""
        group = played([(51, 0, 20, 100)], found=[t for t in HORNS if t[0] in (46, 49)], cents=-20.0)
        self.assertGreater(min(speed(e, -20) for e in group), 1.1)
        breaths = []
        for seat in {e["posicion"] for e in group}:
            line = sorted((e for e in group if e["posicion"] == seat), key=lambda e: e["desde"])
            self.assertGreaterEqual(line[-1]["hasta"], 20)
            for e in line:
                self.assertLessEqual((e["hasta"] - e["desde"]) * speed(e, -20) + (orquesta.DEEP_S if e["enlace"] else 0), 5.0001)
            for one, other in itertools.pairwise(line):
                self.assertAlmostEqual(one["hasta"] - other["desde"], orquesta.JOIN_S)
                self.assertNotEqual(one["archivo"], other["archivo"])
            breaths.append(line[1]["desde"])
        self.assertGreater(max(breaths) - min(breaths), 0.5)

    def test_a_lone_player_changes_takes_if_there_are_two(self):
        drums = [(52, layer, Path(f"/b/{layer}.wav")) for layer in range(2)]
        line = played([(52, 0, 12, 100)], "redoble de timbales", drums)
        self.assertGreater(len(line), 2)
        for one, other in itertools.pairwise(line):
            self.assertNotEqual(one["archivo"], other["archivo"])

    def test_short_notes_strike_when_written(self):
        """La toma tarda en subir, y menos si se acelera: se adelanta eso, sin entrar antes de 0."""
        group = played([(51, 0, 0.3, 100), (51, 2, 0.02, 100)], "trompas cortas", golpe=0.08)
        self.assertEqual({e["desde"] for e in group[:6]}, {0})
        late = [e["desde"] + 0.08 / speed(e) - 2 for e in group[6:]]
        self.assertAlmostEqual(late[0], 0)
        self.assertTrue(all(0.005 <= t <= 0.025 for t in late[1:]), late)
        self.assertTrue(all(e["hasta"] >= 2.05 for e in group[6:]))
        self.assertEqual(played([(51, 2, 1, 100)], golpe=0.08)[0]["desde"], 2)                      # las sostenidas, no

    def test_same_seed_same_players(self):
        notes = [(50, 0, 9, 100), (57, 2, 1, 80)]
        self.assertEqual(played(notes), played(notes))

    def test_layer_follows_the_velocity(self):
        spec = orquesta.INSTRUMENTS["trompas"]
        self.assertEqual([orquesta.layer_of(spec, v) for v in (1, 59, 60, 79, 80, 127)], [0, 0, 1, 1, 2, 2])
        found = [(50, layer, Path(f"/b/{layer}.wav")) for layer in range(3)]
        self.assertEqual([orquesta.ranked(found, 50, layer, 5)[0][1] for layer in range(3)], [0, 1, 2])
        self.assertEqual(orquesta.ranked([(48, 2, Path("/b/a")), (50, 0, Path("/b/b"))], 50, 2, 5)[0][0], 48)


class Patches(unittest.TestCase):
    FACT = {"cents": -20.0, "rms": -40.0, "offset": 100, "dura": 5.0, "golpe": 0.0, "rate": 44100}

    def text(self, notes, name="trompas", found=HORNS):
        group = played(notes, name, found)
        return group, orquesta.patches(group, {str(e["archivo"]): self.FACT for e in group}, orquesta.INSTRUMENTS[name], "/b")

    def test_transposes_from_the_real_pitch(self):
        """Lo que se transporta más lo que desafina la toma tiene que dar la nota, con los cents del músico."""
        group, [(text, notes)] = self.text([(51, 0, 1, 100)])
        rows = re.findall(r"key=(\d+) pitch_keycenter=(\d+) transpose=(-?\d+) tune=(-?\d+).*sample=(\S+)", text)
        self.assertEqual(len(rows), 6)
        for (key, center, semitones, cents, name), e in zip(rows, group):
            self.assertEqual(key, center)
            self.assertEqual(name, e["archivo"].name)
            self.assertAlmostEqual(e["altura"] + self.FACT["cents"] / 100 + int(semitones) + int(cents) / 100, 51 + e["cents"] / 100, delta=0.011)

    def test_a_breath_enters_past_the_attack(self):
        _, [(text, _)] = self.text([(50, 0, 9, 100)])
        self.assertIn(f"offset={100 + round(orquesta.DEEP_S * 44100)} ampeg_attack={orquesta.JOIN_S}", text)
        self.assertIn("offset=100 ampeg_attack=0.012", text)

    def test_a_take_joined_to_itself_is_not_damped(self):
        """Con una sola toma, el cruce es de ella con ella misma: en la misma tecla, la entrada cortaría la anterior y quedaría un bajón."""
        _, [(_, events)] = self.text([(50, 0, 30, 100)], "redoble de timbales", [(50, 0, Path("/b/a.wav"))])
        self.assertGreater(len(events), 4)
        for (*_, stop), (_, _, begin, _) in itertools.pairwise(events):
            self.assertAlmostEqual(stop - begin, orquesta.JOIN_S)

    def test_many_patches_go_in_several_passes(self):
        notes = [(n, n - 40, 0.5, 100) for n in range(41, 65)]
        group, passes = self.text(notes)
        self.assertEqual(sum(len(events) for _, events in passes), len(group))
        self.assertGreater(len(passes), 1)
        self.assertLessEqual(max(key for _, events in passes for key, *_ in events), 127)

    def test_a_section_is_as_loud_as_one(self):
        alone, six = (float(re.search(r"volume=(-?[\d.]+)", self.text([(50, 0, 1, 100)], found=found)[1][0][0])[1]) for found in (HORNS[9:10], HORNS))
        self.assertAlmostEqual(alone - six, 10 * math.log10(6), delta=0.11)


class Banks(unittest.TestCase):
    def bank(self, folder, names):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        place = Path(root.name) / "bancos" / folder
        place.mkdir(parents=True)
        for name in names:
            (place / name).touch()
        return root.name

    def test_misnamed_and_bad_takes(self):
        base = self.bank("vsco2/Strings/Cello Section/trem", ["trem_B2_v2_1.wav", "trem_B2_v1_1.wav"])
        self.assertEqual({(p.name, root) for root, _, p in orquesta.takes(base, "chelos trémolo")}, {("trem_B2_v2_1.wav", 47), ("trem_B2_v1_1.wav", 59)})
        base = self.bank("vsco2/Brass/Tuba/stac", ["Tuba3_stac_F1_v1_rr1_Sum.wav", "Tuba3_stac_F1_v1_rr2_Sum.wav"])
        self.assertEqual([(p.name, root) for root, _, p in orquesta.takes(base, "tuba corta")], [("Tuba3_stac_F1_v1_rr2_Sum.wav", 41)])

    def test_timpani_use_the_measured_pitch(self):
        base = self.bank("vsco2/Percussion/Timpani", [f"Timpani{i}_Hit_v{v}_rr{r}_Sum.wav" for i in range(1, 6) for v in (1, 3, 4) for r in (1, 2) if (i, v) != (1, 4)])
        found = orquesta.takes(base, "timbales")
        self.assertEqual(len(found), 18)                                # sin la capa 1, que es casi todo ruido
        for note, drum in ((38, 1), (45, 2), (49, 3), (52, 4), (57, 5)):
            group = orquesta.score("timbales", found, [(note, 0, 1, 110)], lambda path, root: {"dura": 1.0, "cents": 0.0, "golpe": 0.0})
            self.assertEqual([e["archivo"].name[7] for e in group], [str(drum)])
            self.assertLess(abs(group[0]["altura"] - note), 4)

    def test_tables_are_put_back(self):
        """`tribu.py` tiene sus «trombones» y su «tuba», con otras capas: no se le pueden quedar los de aquí."""
        with tribu.own_instruments():
            before, drums = dict(sonido.INSTRUMENTS), dict(tribu.DRUMS)
            with self.assertRaises(ZeroDivisionError), orquesta.own_tables():
                self.assertIs(sonido.INSTRUMENTS["tuba"], orquesta.INSTRUMENTS["tuba"])
                self.assertIn("freno", tribu.DRUMS)
                1 / 0
            self.assertEqual((sonido.INSTRUMENTS, tribu.DRUMS), (before, drums))

    def test_missing_takes_are_said(self):
        with tempfile.TemporaryDirectory() as base, mock.patch.object(sonido, "missing", return_value=[]):
            found = orquesta.problems(base, ["trompas", "freno", "gong"])
        self.assertEqual([sum(word in line for line in found) for word in ("«trompas»", "«freno»", "«gong»")], [1, 3, 6])

    def test_play_refuses_an_incomplete_bank(self):
        """Con parte de las tomas la sección sonaría con menos músicos, y nadie lo diría."""
        base = self.bank("vsco2/Strings/Cello Section/trem", ["trem_B2_v2_1.wav", "trem_B2_v1_1.wav"])
        voices = {"a": {"instrumento": "chelos trémolo", "notas": [(50, 0, 1, 100)]}, "vacia": {"instrumento": "tuba", "notas": []}}
        with mock.patch.object(orquesta, "rooms", side_effect=AssertionError("ha seguido")), self.assertRaises(SystemExit) as stop:
            orquesta.play(base, base, voices, [("gong", 100, 0, 0, 0)], RATE)
        said = str(stop.exception)
        self.assertRegex(said, "«chelos trémolo», hay 2 de 25: .*Cello Section/trem")
        self.assertRegex(said, "falta «gong»: .*gong_hit_fff.wav")
        self.assertNotIn("tuba", said)


class Written(unittest.TestCase):
    def test_bad_music_is_refused_with_the_reason(self):
        good = {"instrumento": "trompas", "notas": [(50, 0, 1, 100)]}
        orquesta.check({"a": good}, [("gong", 100, 0, 0, 0)], RATE)
        for change, why in (({"instrumento": "flauta"}, "desconocido"), ({"notas": [(80, 0, 1, 100)]}, "va de"), ({"notas": [(50, 2, 1, 100)]}, "no valen"),
                            ({"notas": [(50, 0, 1, 0)]}, "no valen"), ({"posicion": 2}, "posición"), ({"niveles": [(1, 0), (0, 0)]}, "orden")):
            with self.assertRaisesRegex(ValueError, why):
                orquesta.check({"a": {**good, **change}}, [], RATE)
        for hit, why in ((("pandero", 100, 0, 0, 0), "desconocido"), (("gong", 100, 0, 0, 2), "margen"), (("gong", 100, 1, 0, 0), "margen")):
            with self.assertRaisesRegex(ValueError, why):
                orquesta.check({}, [hit], RATE)

    def test_the_demo_is_well_written_and_uses_everything(self):
        voices, hits = orquesta.demo_score()
        orquesta.check(voices, hits, round(orquesta.DEMO_S * RATE))
        self.assertEqual({v["instrumento"] for v in voices.values()}, set(orquesta.INSTRUMENTS))
        self.assertLessEqual(set(orquesta.METAL), {h[0] for h in hits})

    def test_the_demo_stays_out_of_the_repo(self):
        with mock.patch.object(orquesta, "problems", side_effect=AssertionError("ha seguido")), self.assertRaises(SystemExit) as stop:
            orquesta.make_demo("/nada", Path(orquesta.__file__).parent / "demo")
        self.assertIn("repo", str(stop.exception))


@unittest.skipUnless(numpy, "sin numpy: estas pruebas se corren dentro de la imagen (motor/muestreado.md)")
class Sound(unittest.TestCase):
    def folder(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        return Path(root.name)

    def test_the_big_hall(self):
        ir = orquesta.rooms()["grande"]
        left = numpy.cumsum((ir ** 2).sum(1)[::-1])[::-1]
        db = 10 * numpy.log10(left / left[0] + 1e-15)
        rt = 2 * (numpy.argmax(db < -35) - numpy.argmax(db < -5)) / RATE
        self.assertTrue(2.2 <= rt <= 2.8, rt)
        self.assertLess(numpy.abs(ir[:int(0.03 * RATE)]).max(), 0.01 * numpy.abs(ir).max())         # prerretardo
        spectrum = numpy.abs(numpy.fft.rfft(ir, axis=0)) ** 2
        self.assertLess(spectrum[:int(150 * len(ir) / RATE)].sum() / spectrum.sum(), 1e-3)          # los graves, secos
        numpy.testing.assert_allclose((ir ** 2).sum(0), 1)

    def test_measures_the_pitch_of_a_low_note_without_fundamental(self):
        t, f = numpy.arange(RATE) / RATE, 440 * 2 ** ((34 - 69 + 0.23) / 12)
        tone = sum(numpy.sin(2 * numpy.pi * f * h * t) * a for h, a in ((2, 0.1), (3, 0.2), (4, 0.2), (5, 0.1)))
        sound = numpy.concatenate([numpy.zeros(4800), tone * numpy.exp(-t)])
        sound += numpy.random.default_rng(1).standard_normal(len(sound)) * 0.002                    # el ruido de la sala tapa la fundamental que falta
        path = self.folder() / "a.wav"
        write_wav(path, numpy.stack([sound, sound], 1))
        fact = orquesta.measure(path, 34)
        self.assertAlmostEqual(fact["cents"], 23, delta=2)
        self.assertAlmostEqual(fact["offset"] / RATE, 0.1, delta=0.01)
        self.assertEqual(orquesta.measure(path, 34, 0)["cents"], 0)

    def crescendo(self, base):
        place = base / "bancos" / orquesta.METAL["platos en crescendo"][0]
        place.mkdir(parents=True)
        t = numpy.arange(4 * RATE) / RATE
        shape = numpy.where(t < 3, (t / 3) ** 2, numpy.exp(-(t - 3) * 3))
        tone = numpy.stack([numpy.sin(2 * numpy.pi * 3000 * t)] * 2, 1) * 0.5
        for layer in orquesta.METAL["platos en crescendo"][1]:
            for name in layer:
                write_wav(place / f"{name}.wav", tone * shape[:, None])

    def test_a_crescendo_arrives_when_written(self):
        base = self.folder()
        self.crescendo(base)
        used = {}
        dry, _ = orquesta.hits_bus(base, [("platos en crescendo", 100, 5.0, 0, 0)], 8 * RATE, used)
        level = numpy.sqrt(numpy.convolve((dry ** 2).mean(1), numpy.ones(2400) / 2400, "same"))
        self.assertAlmostEqual(int(numpy.argmax(level)) / RATE, 5.0, delta=0.12)
        self.assertEqual(numpy.abs(dry[:int(1.9 * RATE)]).max(), 0)
        early, _ = orquesta.hits_bus(base, [("platos en crescendo", 100, 1.0, 0, 0)], 8 * RATE, {})
        level = numpy.sqrt(numpy.convolve((early ** 2).mean(1), numpy.ones(2400) / 2400, "same"))
        self.assertAlmostEqual(int(numpy.argmax(level)) / RATE, 1.0, delta=0.12)
        self.assertLess(numpy.abs(early[:3]).max(), 0.002 * numpy.abs(early).max())                 # cortado por delante, sin clic
        self.assertEqual({p.split("/")[0] for p in used["platos en crescendo"]}, {"vsco2"})         # como en `eco.py`: así se juntan en una ficha

    def test_a_voice_names_its_takes_like_the_rest(self):
        base = self.folder()
        take = base / "bancos/vsco2/Brass/a.wav"

        def sfizz(order, **_):
            write_wav(order[order.index("--wav") + 1], numpy.full((RATE, 2), 0.1))
        fact, used = {"cents": 0.0, "rms": -20.0, "offset": 0, "dura": 5.0, "golpe": 0.0, "rate": RATE}, {}
        with mock.patch.object(orquesta, "takes", return_value=[(50, 0, take)]), mock.patch.object(orquesta.subprocess, "run", sfizz):
            orquesta.voice(base, base, "t", "tuba", [(50, 0, 1, 100)], RATE, {str(take): fact}, used)
        self.assertEqual(used, {"tuba": {"vsco2/Brass/a.wav"}})

    def test_measures_how_long_a_take_needs_to_strike(self):
        t = numpy.arange(RATE) / RATE
        shape = numpy.interp(t, (0.1, 0.2, 0.3, 0.6), (0, 1, 1, 0)) * numpy.sin(2 * numpy.pi * 500 * t)
        path = self.folder() / "a.wav"
        write_wav(path, numpy.stack([shape, shape], 1))
        fact = orquesta.measure(path, 71, 0, orquesta.INSTRUMENTS["trompas cortas"])
        self.assertAlmostEqual(fact["offset"] / RATE + fact["golpe"], 0.15, delta=0.004)

    def test_far_hits_are_softer_and_wetter(self):
        base = self.folder()
        self.crescendo(base)
        near, far = ([10 * math.log10((x ** 2).mean()) for x in orquesta.hits_bus(base, [("platos en crescendo", 100, 5.0, 0, d)], 8 * RATE, {})] for d in (0, 1))
        self.assertLess(far[0], near[0] - 14)
        self.assertAlmostEqual((far[1] - far[0]) - (near[1] - near[0]), 12, delta=0.1)

    def test_play_mixes_levels_position_and_rooms_without_limiting(self):
        def flat(base, folder, tag, name, notes, frames, facts, used, position, seed):
            used[name] = {"vsco2/a.wav"}
            return numpy.full((frames, 2), 1.0)
        voices = {"a": {"instrumento": "violines", "notas": [(60, 0, 1, 100)], "db": 6, "niveles": [(0, -20), (1, 0)]}, "vacia": {"instrumento": "tuba", "notas": []}}
        with mock.patch.object(orquesta, "voice", flat), mock.patch.object(orquesta, "lacking", return_value=[]):
            out, used = orquesta.play("/b", "/t", voices, [], 2 * RATE)
        self.assertEqual((out.shape, out.dtype), ((2 * RATE, 2), numpy.float64))
        self.assertAlmostEqual(out[0, 0], 10 ** (-14 / 20), delta=0.01)
        self.assertGreater(numpy.abs(out[-RATE // 2:]).mean(), 1.9)
        self.assertEqual(used, {"violines": ["vsco2/a.wav"]})


if __name__ == "__main__":
    unittest.main()
