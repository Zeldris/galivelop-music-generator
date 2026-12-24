"""Pruebas de las muestras que van debajo de una voz (voz.py); sin muestras, sin podman y casi sin audio."""
import argparse
import json
import math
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

PRESENT = {name: (sonido.BASE / w["archivo"]).is_file() for name, w in voz.WORKS.items() if "archivo" in w}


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
    def phrases(self, name):
        return [[sonido.note_number(n.upper()) for n in s.split()] for s in voz.CODAX[name].split("·")]

    def test_other_notes_are_refused(self):
        other = {k: "G4 · A4 G4" for k in ("verso1", "verso2", "refran")}
        with self.assertRaisesRegex(ValueError, "han cambiado las notas"):
            voz.codax_voices(other)

    def test_the_refrain_is_whole_and_only_changes_octave(self):
        voices, _ = voz.codax_voices()
        self.assertEqual([n + 12 for n, _, _ in voices["refran"]], [n for s in self.phrases("refran") for n in s])
        self.assertEqual(voices["refran"][0][1], voz.VERSES_END)
        self.assertAlmostEqual(sum(voices["refran"][-1][1:]), voz.CODAX_END)

    def test_under_the_voice_every_note_comes_from_the_verses(self):
        one, two = self.phrases("verso1"), self.phrases("verso2")
        heard = [n + 12 for n, _, _ in voz.codax_voices()[0]["eco"]]
        self.assertEqual(heard, [s[0] for s in one] + [one[-1][-1]] + [s[0] for s in two] + [two[-1][-1]])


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
        self.assertEqual(sorted(voices["agua"] + voices["tenida"] + voices["bajo"] + voices["final"]), sorted(both[0] + both[1]))
        self.assertEqual([a for _, a, _ in voices["contrabajo"]], list(range(0, 44, 4)))
        self.assertTrue(set(voices["contrabajo"]) <= set(voices["bajo"]))

    @unittest.skipUnless(PRESENT["voz-3"], "falta la obra")
    def test_satie_has_no_melody_before_the_mark(self):
        voices, _ = voz.satie_voices((sonido.BASE / voz.WORKS["voz-3"]["archivo"]).read_bytes())
        self.assertEqual(min(a for _, a, _ in voices["melodia"]), 30)
        self.assertEqual({n - 12 for n, _, _ in voices["bajo_arpa"]}, {n for n, _, _ in voices["contrabajo"]})
        self.assertLessEqual(max(a + d for notes in voices.values() for _, a, d in notes), 48)


class Bright(unittest.TestCase):
    """Con una «obra» inventada: en cada compás, un bajo, una tenida y el arpegio, y la nota dice de qué compás sale."""

    def voices(self):
        low, high = [], []
        for bar in range(35):
            start = bar * 4
            low += [(48 + bar, start, 2), (100, start + 0.25, 1.75)]
            high.append((bar + 1, start + 0.5, 0.25))
        with mock.patch.object(arreglos, "quarters", return_value=[low, high]), mock.patch.object(sonido, "read_midi"):
            return voz.bright_voices(b"")[0]

    def test_the_chosen_bars_in_their_order(self):
        voices = self.voices()
        bars = [*range(7, 12), *range(15, 20), *range(1, 5)]
        self.assertEqual([n for n, _, _ in voices["agua"]], bars)
        self.assertEqual([n for n, a, _ in voices["final"] if a == 56.5], [35])
        self.assertEqual(max(a for _, a, _ in voices["agua"]), 52.5)

    def test_the_double_bass_takes_the_lowest_note_down_to_d3(self):
        bass = self.voices()["contrabajo"]
        self.assertEqual([a for _, a, _ in bass], list(range(0, 56, 4)))
        for (note, at, _), bar in zip(bass, [*range(7, 12), *range(15, 20), *range(1, 5)]):
            written = 48 + bar - 1
            self.assertEqual((note % 12, note <= 50, note > 38 or note == written), (written % 12, True, True), at)


class Perform(unittest.TestCase):
    def played(self, **changes):
        # La forma de voz-3 con notas inventadas.
        voices = {"melodia": [(64, 30, 3), (64, 33, 3)], "acordes": [(60, 1, 2)], "final": [(57, 42, 6), (69, 42, 6)], "bajo": [(45, 0, 3), (45, 39, 3)],
                  "bajo_arpa": [], "contrabajo": []}
        with mock.patch.dict(voz.PIECES["voz-3"], changes):
            return voz.perform("voz-3", voices)

    def test_the_marks_have_no_drift(self):
        played = self.played()
        self.assertAlmostEqual(played["melodia"][0][2], voz.OPEN, places=3)
        self.assertAlmostEqual(played["bajo"][1][2], voz.FREE, places=3)

    def test_the_last_notes_are_released_after_the_fade(self):
        played = self.played()
        self.assertEqual(len(played["final"]), 2)
        self.assertTrue(all(stop > voz.LENGTH for *_, stop in played["final"]))

    def test_the_last_chord_rolls_upwards(self):
        low, high = self.played(rueda=0.1)["final"]
        self.assertAlmostEqual(high[2] - low[2], 0.1, places=2)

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
        good = {"s_previsto": 28.32, "s_en_los_eventos": 28.32, "s_medido_en_el_audio": 28.36, "subida_db": 3.1}
        voz.check_marks("voz-1", {"se_abre": good})
        for bad, why in (({"s_medido_en_el_audio": 28.4}, "s_medido_en_el_audio da 28.4"), ({"s_en_los_eventos": None}, "s_en_los_eventos da None"),
                         ({"s_en_los_eventos": 28.6}, "s_en_los_eventos da 28.6"), ({"subida_db": 0.8}, "no tiene un ataque claro")):
            with self.assertRaisesRegex(SystemExit, f"voz-1: .*«se_abre».*{why}"):
                voz.check_marks("voz-1", {"se_abre": {**good, **bad}})

    def marked(self, mono):
        """La marca en el segundo 0,5 de `mono`, comprobada como en una muestra."""
        at, rise = voz.onset(mono, 0.5)
        voz.check_marks("voz-1", {"se_abre": {"s_previsto": 0.5, "s_en_los_eventos": 0.5, "s_medido_en_el_audio": at, "subida_db": rise}})

    def tone(self, start):
        """Un segundo: silencio y, desde `start`, un tono."""
        return [math.sin(2 * math.pi * 1000 * i / sonido.RATE) if i >= start * sonido.RATE else 0.0 for i in range(sonido.RATE)]

    def test_the_attack_of_the_mark_is_found_in_the_audio(self):
        self.assertAlmostEqual(voz.onset(self.tone(0.5), 0.5)[0], 0.5, delta=0.011)
        self.marked(self.tone(0.5))

    def test_audio_shifted_or_without_an_attack_is_refused(self):
        for mono in (self.tone(0.8), self.tone(0.2), self.tone(0.0), [0.0] * sonido.RATE):
            with self.assertRaisesRegex(SystemExit, "la marca «se_abre» no tiene un ataque claro"):
                self.marked(mono)

    def test_a_mix_out_of_bounds_is_refused(self):
        voz.check_mix("voz-1", {"lu_de_la_voz_a_la_musica": 11.0}, {"lufs": -15.0, "pico": -1.0}, 12)
        voz.check_mix("voz-1", {"lu_de_la_voz_a_la_musica": 14.0}, {"lufs": -14.0, "pico": -1.5}, 12)
        with self.assertRaisesRegex(SystemExit, "a 14.1 LU de la voz"):
            voz.check_mix("voz-1", {"lu_de_la_voz_a_la_musica": 14.1}, {"lufs": -14.0, "pico": -1.5}, 12)
        for distance, lufs, peak, why in ((12, -15.1, -1.5, "LUFS"), (12, -12.9, -1.5, "LUFS"), (12, -14, -0.9, "el pico"), (10.9, -14, -1.5, "LU de la voz")):
            with self.assertRaisesRegex(SystemExit, why):
                voz.check_mix("voz-1", {"lu_de_la_voz_a_la_musica": distance}, {"lufs": lufs, "pico": peak}, 12)

    def test_the_margin_has_limits(self):
        self.assertEqual((voz.margin_of("6"), voz.margin_of("12.5"), voz.margin_of("40")), (6, 12.5, 40))
        for bad in ("5.9", "41", "nan", "mucho"):
            with self.assertRaisesRegex(argparse.ArgumentTypeError, "el margen va de 6 a 40"):
                voz.margin_of(bad)

    def test_the_distance_is_measured_only_where_there_is_voice(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            # «Voz»: un tono hasta FREE y silencio después. «Música»: otro tono, seguido.
            arreglos.ffmpeg("-f", "lavfi", "-i", f"sine=f=1000:d={voz.FREE}:r=48000", "-af", f"apad=whole_dur={voz.LENGTH}", "-ac", 2, "-c:a", "pcm_f32le", folder / "voz.wav")
            arreglos.ffmpeg("-f", "lavfi", "-i", f"sine=f=1000:d={voz.LENGTH}:r=48000", "-ac", 2, "-c:a", "pcm_f32le", folder / "musica.wav")
            found = voz.mix_with_voice(folder / "voz.wav", folder / "musica.wav", folder, folder / "sale.wav")
            self.assertAlmostEqual(found["lu_de_la_voz_a_la_musica"], voz.MARGIN, delta=0.3)
            self.assertAlmostEqual(sonido.loudness(folder / "sale.wav")["lufs"], voz.MASTER, delta=0.3)
            found = voz.mix_with_voice(folder / "voz.wav", folder / "musica.wav", folder, folder / "sale.wav", 12)
            self.assertEqual(found["margen_lu"], 12)
            self.assertAlmostEqual(found["lu_de_la_voz_a_la_musica"], 12, delta=0.3)


class Takes(unittest.TestCase):
    def test_the_layers_split_the_force_as_sonido_does(self):
        for layers in range(1, 1 + max(len(i["capas"]) for i in sonido.INSTRUMENTS.values())):
            with self.subTest(layers), mock.patch.dict(sonido.INSTRUMENTS["arpa"], {"capas": [str(k) for k in range(layers)]}):
                found = [(60, k, Path(f"/banco/{k}.wav")) for k in range(layers)]
                facts = {str(path): {"cents": 0, "rms": -20, "cresta": 13, "offset": 0} for *_, path in found}
                text = sonido.sfz("arpa", found, facts, {60}, "/banco")
                bounds = [(int(a), int(b) + 1) for a, b in re.findall(r"lovel=(\d+) hivel=(\d+)", text)]
                edges = voz.edges_of(layers)
                self.assertEqual(bounds, list(zip(edges, edges[1:])))

    def test_every_take_ends_at_the_level_of_the_notes_around_it(self):
        facts = {p: {"rms": -20.0} for p in "abc"}
        # a y b se alternan en dos notas; c está lejos y no cuenta para ellas.
        voz.even_takes(facts, [(66, "a", -44.0), (66, "b", -49.0), (67, "a", -44.0), (67, "b", -49.0), (80, "c", -60.0)])
        # `sfz` resta `rms`: subirlo 2,5 baja la toma 2,5 dB.
        self.assertEqual([facts[p]["rms"] for p in "abc"], [-17.5, -22.5, -20.0])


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

    def run_make(self, out, names, gaps=(), margin=voz.MARGIN):
        """`make` de verdad con podman, ffmpeg y los medidores simulados."""
        root = out.parent
        film = root / "borrador.mp4"
        film.write_bytes(b"video")
        mark = {"s_previsto": 1.0, "s_en_los_eventos": 1.0, "s_medido_en_el_audio": 1.0, "subida_db": 9.0}
        sample = {"marcas": {"se_abre": mark}, "muestras": {}}

        def podman(order, **_):
            work = Path(order[order.index("--trabajo") + 1])
            (work / "medidas.json").write_text(json.dumps({"muestras": {n: sample for n in names}, "dudosas": []}))

        def loudness(path):
            mixed = str(path).endswith("con-voz.mp4")
            return {"lufs": voz.MASTER if mixed else voz.LUFS, "pico": -2.0, "lra": 1.0}

        def silences(path, *_):
            return [(voz.FREE, voz.LENGTH)] if Path(path).name == "voz.wav" else list(gaps)

        def ffmpeg(*args):
            Path(args[-1]).write_text(f"nuevo {margin}")

        with mock.patch.dict(sonido.INSTRUMENTS, voz.VARIANTS), mock.patch.object(sonido, "seconds_of", side_effect=lambda p: voz.VIDEO_S if str(p).endswith("borrador.mp4") else voz.LENGTH), \
                mock.patch.object(sonido, "loudness", loudness), mock.patch.object(arreglos, "ffmpeg", ffmpeg), mock.patch.object(voz, "silences", silences), \
                mock.patch.object(voz, "problems", return_value=[]), mock.patch.object(sonido, "check_outside_repo"), mock.patch.object(voz.subprocess, "run", side_effect=podman) as podman_run, \
                mock.patch.object(voz, "mix_with_voice", return_value={"margen_lu": margin, "lu_de_la_voz_a_la_musica": margin}):
            self.podman = podman_run
            return voz.make(root / "base", out, film, names, margin)

    def test_the_card_is_removed_before_the_first_audio_and_written_last(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "sale"
            self.run_make(out, ["voz-1"])
            moves, replace = [], Path.replace

            def spy(path, target):
                moves.append((path.name, (out / "fuentes.json").exists(), path.parent.parent == out))
                return replace(path, target)
            with mock.patch.object(Path, "replace", spy):
                self.run_make(out, ["voz-1"])
            self.assertEqual(moves[-1], ("fuentes.json", False, True))
            self.assertEqual(len(moves), 5)
            self.assertTrue(all(not card and inside for _, card, inside in moves))
            self.assertFalse(list(out.glob(".nuevas-*")))

    def test_a_failed_move_leaves_no_old_card(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "sale"
            self.run_make(out, ["voz-1"])
            with mock.patch.object(Path, "replace", side_effect=OSError("disco lleno")), self.assertRaisesRegex(OSError, "disco lleno"):
                self.run_make(out, ["voz-1"])
            self.assertFalse((out / "fuentes.json").exists())

    def test_redoing_one_keeps_the_others_and_each_one_its_margin(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "sale"
            self.run_make(out, ["voz-1", "voz-2"])
            self.run_make(out, ["voz-2"], margin=12)
            card = json.loads((out / "fuentes.json").read_text())["muestras"]
            self.assertEqual({n: d["con_voz"]["margen_lu"] for n, d in card.items()}, {"voz-1": voz.MARGIN, "voz-2": 12})
            self.assertEqual((out / "voz-1.wav").read_text(), f"nuevo {voz.MARGIN}")
            self.assertEqual((out / "voz-2.wav").read_text(), "nuevo 12")

    def test_a_gap_is_refused_and_nothing_changes(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "sale"
            self.run_make(out, ["voz-1"])
            before = {p.name: p.read_bytes() for p in out.iterdir()}
            with self.assertRaisesRegex(SystemExit, "voz-1: huecos de"):
                self.run_make(out, ["voz-1"], gaps=[(3.0, 4.0)], margin=12)
            self.assertEqual({p.name: p.read_bytes() for p in out.iterdir()}, before)

    def test_the_card_of_another_script_is_refused_before_rendering(self):
        for other in ('{"muestras": {"muestra-5": {}}}', '{"extractos": {}}', '{"muestras": {"voz-9": {}}}', "no es JSON"):
            with self.subTest(other), tempfile.TemporaryDirectory() as folder:
                out = Path(folder) / "sale"
                out.mkdir()
                (out / "fuentes.json").write_text(other)
                with self.assertRaisesRegex(SystemExit, "no es una ficha de voz.py"):
                    self.run_make(out, ["voz-1"])
                self.podman.assert_not_called()
                self.assertEqual((out / "fuentes.json").read_text(), other)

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
