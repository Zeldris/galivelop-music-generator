"""Pruebas de las muestras que van debajo de una voz (voz.py); sin muestras, sin podman y casi sin audio."""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import arreglos  # noqa: E402
import sonido  # noqa: E402
import voz  # noqa: E402

PRESENT = {name: (sonido.BASE / w["archivo"]).is_file() for name, w in voz.WORKS.items()}


def grave(*pitches):
    """Una frase inventada, una sílaba por elemento."""
    return [{"silaba": "x", "notas": list(p)} for p in pitches]


class Anchors(unittest.TestCase):
    def test_every_piece_opens_and_ends_the_voice_where_it_was_asked(self):
        for name, piece in voz.PIECES.items():
            with self.subTest(name):
                times = [t for _, t in piece["anclas"]]
                self.assertEqual((times[0], times[-1]), (0.0, voz.LENGTH))
                self.assertIn(voz.OPEN, times)
                self.assertIn(voz.FREE, times)
                clock = voz.clock_of(name)
                for position, second in piece["anclas"]:
                    self.assertAlmostEqual(clock(position), second, places=3)

    def test_the_marks_are_the_ones_of_the_request(self):
        self.assertAlmostEqual(voz.FROM + voz.OPEN, 59.52)
        self.assertAlmostEqual(voz.FROM + voz.FREE, 68.14)
        self.assertAlmostEqual(voz.FROM + voz.LENGTH, 76.2)
        self.assertAlmostEqual(voz.FROM + voz.LEAD + voz.LENGTH, voz.VIDEO_S)

    def test_the_tempo_never_jumps(self):
        for name, piece in voz.PIECES.items():
            clock, end = voz.clock_of(name), piece["anclas"][-1][0]
            times = [clock(i * end / 200) for i in range(201)]
            self.assertTrue(all(b > a for a, b in zip(times, times[1:])), name)


class Codax(unittest.TestCase):
    def test_other_notes_are_refused(self):
        data = {"frases": {k: grave(["G4"], ["A4", "G4"]) for k in ("verso1", "verso2", "refran")}}
        with self.assertRaisesRegex(ValueError, "han cambiado las notas"):
            voz.codax_voices(json.dumps(data))

    @unittest.skipUnless(PRESENT["voz-1"], "falta la obra")
    def test_the_refrain_is_whole_and_only_changes_octave(self):
        data = (sonido.BASE / voz.WORKS["voz-1"]["archivo"]).read_bytes()
        voices, _ = voz.codax_voices(data)
        written = [sonido.note_number(n) for s in json.loads(data)["frases"]["refran"] for n in s["notas"]]
        self.assertEqual([n + 12 for n, _, _ in voices["refran"]], written)
        self.assertEqual(voices["refran"][0][1], voz.VERSES_END)
        self.assertAlmostEqual(sum(voices["refran"][-1][1:]), voz.CODAX_END)

    @unittest.skipUnless(PRESENT["voz-1"], "falta la obra")
    def test_under_the_voice_every_note_comes_from_the_verses(self):
        data = (sonido.BASE / voz.WORKS["voz-1"]["archivo"]).read_bytes()
        phrases = json.loads(data)["frases"]
        first = [sonido.note_number(s["notas"][0]) for v in ("verso1", "verso2") for s in phrases[v]]
        heard = [n + 12 for n, _, _ in voz.codax_voices(data)[0]["eco"]]
        self.assertEqual(heard, first[:7] + [sonido.note_number(phrases["verso1"][-1]["notas"][-1])] + first[7:]
                         + [sonido.note_number(phrases["verso2"][-1]["notas"][-1])])


class Cut(unittest.TestCase):
    def test_bars_are_joined_and_notes_stop_at_the_jump(self):
        hand = [[(60, 0, 1), (62, 3, 9), (64, 6, 2), (65, 9, 3)]]
        with mock.patch.object(arreglos, "quarters", return_value=hand):
            self.assertEqual(voz.cut(None, [(2, 2), (4, 4)], 3), [[(62, 0, 3), (65, 3, 3)]])

    @unittest.skipUnless(PRESENT["voz-2"], "falta la obra")
    def test_bach_keeps_every_note(self):
        data = (sonido.BASE / voz.WORKS["voz-2"]["archivo"]).read_bytes()
        voices, _ = voz.bach_voices(data)
        both = voz.cut(sonido.read_midi(data), [(24, 35)], 4)
        self.assertEqual(sorted(voices["agua"] + voices["tenida"] + voices["bajo"]), sorted(both[0] + both[1]))
        self.assertEqual([a for _, a, _ in voices["contrabajo"]], list(range(0, 48, 4)))
        self.assertTrue(set(voices["contrabajo"]) <= set(voices["bajo"]))

    @unittest.skipUnless(PRESENT["voz-3"], "falta la obra")
    def test_satie_has_no_melody_before_the_mark(self):
        voices, _ = voz.satie_voices((sonido.BASE / voz.WORKS["voz-3"]["archivo"]).read_bytes())
        self.assertEqual(min(a for _, a, _ in voices["melodia"]), 30)
        self.assertEqual({n - 12 for n, _, _ in voices["bajo_arpa"]}, {n for n, _, _ in voices["contrabajo"]})
        self.assertLessEqual(max(a + d for notes in voices.values() for _, a, d in notes), 48)


class Perform(unittest.TestCase):
    def played(self, **changes):
        # La forma de voz-3 con notas inventadas.
        voices = {"melodia": [(64, 30, 3), (64, 33, 3), (69, 42, 6)], "acordes": [(60, 1, 2), (57, 42, 6)], "bajo": [(45, 0, 3), (45, 39, 3)],
                  "bajo_arpa": [], "contrabajo": []}
        with mock.patch.dict(voz.PIECES["voz-3"], changes):
            return voz.perform("voz-3", voices)

    def test_the_marks_have_no_drift(self):
        played = self.played()
        self.assertAlmostEqual(played["melodia"][0][2], voz.OPEN, places=3)
        self.assertAlmostEqual(played["bajo"][1][2], voz.FREE, places=3)

    def test_the_last_notes_are_released_after_the_fade(self):
        played = self.played()
        self.assertGreater(played["melodia"][-1][3], voz.LENGTH)
        self.assertGreater(played["acordes"][-1][3], voz.LENGTH)

    def test_the_last_chord_rolls_upwards(self):
        played = self.played(rueda=0.1)
        self.assertAlmostEqual(played["melodia"][-1][2] - played["acordes"][-1][2], 0.1, places=2)

    def test_a_repeated_string_does_not_overlap_itself(self):
        first, second = self.played()["melodia"][:2]
        self.assertLess(first[3], second[2])


class Mix(unittest.TestCase):
    def test_short_pauses_do_not_bring_the_music_back(self):
        self.assertEqual(voz.speech([(5, 6), (10, 12), (36.9, 45)]), [(0.0, 10), (12, 36.9)])
        self.assertEqual(voz.speech([(0, 45)]), [])

    def test_the_music_is_down_while_there_is_voice_and_up_after(self):
        text = voz.envelope([(0.0, 36.9)])

        def gain(t):
            clip = lambda x, a, b: min(max(x, a), b)  # noqa: E731
            return eval(text, {"min": min, "clip": clip, "pow": pow, "t": t})      # la expresión es nuestra y vale también en Python
        self.assertAlmostEqual(gain(20), 10 ** (-12 / 20))
        self.assertAlmostEqual(gain(37.3), 10 ** (-12 / 20))
        self.assertAlmostEqual(gain(38), 1)

    def test_a_voice_that_ends_elsewhere_is_refused_on_both_sides(self):
        voz.check_voice_end([(0, voz.FREE - 0.1)])
        for spans in ([(0, voz.FREE - 0.3)], [(0, voz.FREE + 0.3)], []):
            with self.assertRaisesRegex(SystemExit, "la voz del borrador acaba en"):
                voz.check_voice_end(spans)

    def test_a_mark_out_of_place_is_refused(self):
        good = {"s_previsto": 28.32, "s_en_los_eventos": 28.32, "s_medido_en_el_audio": 28.4}
        voz.check_marks("voz-1", {"se_abre": good})
        for bad in ({"s_medido_en_el_audio": 28.6}, {"s_en_los_eventos": None}):
            with self.assertRaisesRegex(SystemExit, "voz-1: la marca «se_abre»"):
                voz.check_marks("voz-1", {"se_abre": {**good, **bad}})

    def test_the_distance_is_measured_only_where_there_is_voice(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            # «Voz»: un tono hasta FREE y silencio después. «Música»: otro tono, seguido.
            arreglos.ffmpeg("-f", "lavfi", "-i", f"sine=f=1000:d={voz.FREE}:r=48000", "-af", f"apad=whole_dur={voz.LENGTH}", "-ac", 2, "-c:a", "pcm_f32le", folder / "voz.wav")
            arreglos.ffmpeg("-f", "lavfi", "-i", f"sine=f=1000:d={voz.LENGTH}:r=48000", "-ac", 2, "-c:a", "pcm_f32le", folder / "musica.wav")
            found = voz.mix_with_voice(folder / "voz.wav", folder / "musica.wav", folder, folder / "sale.wav")
            self.assertAlmostEqual(found["lu_de_la_voz_a_la_musica"], voz.MARGIN, delta=0.3)
            self.assertAlmostEqual(sonido.loudness(folder / "sale.wav")["lufs"], voz.MASTER, delta=0.3)


class Takes(unittest.TestCase):
    def test_alternating_takes_end_at_the_same_level(self):
        facts = {"a": {"cents": 0, "rms": -20, "cresta": 10, "offset": 0}, "b": {"cents": 0, "rms": -26, "cresta": 18, "offset": 0},
                 "c": {"cents": 0, "rms": -22, "cresta": 15, "offset": 0}}
        found = [(66, 0, Path("a")), (66, 0, Path("b")), (69, 0, Path("c"))]
        voz.even_takes(facts, found)
        with mock.patch.dict(sonido.INSTRUMENTS, {"x": {"capas": ("p",), "lejos": 1, "ataque": 0, "caida": 1}}):
            text = sonido.sfz("x", found, facts, {66}, Path("."))
        gains = [float(v) for v in re.findall(r"volume=(-?[\d.]+)", text)]
        self.assertAlmostEqual(gains[0] - 20, gains[1] - 26, places=1)
        self.assertEqual(facts["c"]["cresta"], 15)


class Make(unittest.TestCase):
    def test_a_draft_of_another_length_is_refused(self):
        with tempfile.NamedTemporaryFile(suffix=".mp4") as film, mock.patch.object(sonido, "seconds_of", return_value=76.2):
            with self.assertRaisesRegex(SystemExit, "ha cambiado"):
                voz.make("/nada", "/nada", film.name, ["voz-1"])

    def test_the_output_never_goes_inside_the_repo(self):
        with tempfile.NamedTemporaryFile(suffix=".mp4") as film, mock.patch.object(sonido, "seconds_of", return_value=voz.VIDEO_S):
            with self.assertRaises(SystemExit) as caught:
                voz.make("/nada", HERE / "salida", film.name, ["voz-1"])
        self.assertIn("repo", str(caught.exception))
        self.assertFalse((HERE / "salida").exists())

    def test_it_fits_what_the_gate_allows(self):
        import direccion
        self.assertLessEqual(voz.LENGTH, direccion.MAX_SAMPLE_S)

    def test_the_new_sounds_do_not_reach_the_other_scripts(self):
        # En otro proceso: aquí otra prueba podría haberlos añadido.
        code = "import sys; sys.path.insert(0, sys.argv[1]); import voz, sonido; print(set(voz.VARIANTS) & set(sonido.INSTRUMENTS))"
        out = subprocess.run([sys.executable, "-c", code, str(HERE)], capture_output=True, text=True, check=True).stdout
        self.assertEqual(out.strip(), "set()")


if __name__ == "__main__":
    unittest.main()
