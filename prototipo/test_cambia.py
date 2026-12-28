import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))     # para correrlo también desde la raíz
import cambia  # noqa: E402
import procedencia  # noqa: E402
import sonido  # noqa: E402

SCRIPT = {"rotulos": {"traviesa": "rótulo uno", "inquietante": "rótulo dos", "triste": "rótulo tres"}, "frase": "frase de prueba"}


def every():
    for name, number, mood in cambia.names():
        yield name, cambia.CANDIDATES[number][mood]


class Music(unittest.TestCase):
    def test_what_is_written_is_valid(self):
        for number, candidate in cambia.CANDIDATES.items():
            with self.subTest(number):
                cambia.check_music(candidate)

    def test_one_tune_for_the_three_and_a_different_one_for_each_candidate(self):
        first, second = (c["motivo"] for c in cambia.CANDIDATES.values())
        self.assertNotEqual(first[:3], second[:3])
        for name, spec in every():
            with self.subTest(name):
                motif = cambia.CANDIDATES[name[-1]]["motivo"]
                self.assertEqual([n[0] for n in cambia.score(spec)[spec["canta"]]][:3], list(motif[:3]))

    def test_what_the_brief_ruled_out_is_refused(self):
        good = cambia.CANDIDATES["1"]
        sad = good["triste"]
        first, second, *rest = sad["notas"]["melodia"]
        for changed, why in (([first, second, *rest, (72, 4, .2, 50)], "agudo"), ([first, (64, 1, .98, 66), *rest], "melodía común"),
                             ([first, second, *rest, (50, 6.5, 1, 50)], "apagarse"), ([(57, 1.2, .5, 60), (62, 1.6, .3, 60), *rest], "tarda"),
                             ([first, second, *rest, *((50, 3.1 + i / 10, .05, 40) for i in range(12))], "sitio a la frase")):
            with self.subTest(why), self.assertRaisesRegex(ValueError, why):
                cambia.check_music({**good, "triste": {**sad, "notas": {**sad["notas"], "melodia": changed}}})

    def test_the_bass_fills_the_rest_under_the_line_in_the_first_playful_one(self):
        """Con la nota corta, el comprobador oía un hueco de 0,55 s en el 5,06."""
        played = [n for notes in cambia.score(cambia.CANDIDATES["1"]["traviesa"]).values() for n in notes]
        held = max(at + length for _, at, length, _ in played if at < 5)
        self.assertLess(min(at for _, at, _, _ in played if at >= 5) - held, .4)

    def test_it_is_played_where_it_is_written_and_always_the_same(self):
        for name, spec in every():
            mood = name[:-2]
            played = cambia.perform(mood, spec)
            self.assertEqual(played, cambia.perform(mood, spec))
            instruments = {voice: instrument for voice, instrument, *_ in spec["partes"]}
            for voice, notes in cambia.score(spec).items():
                early = .05 if instruments[voice] in cambia.BOWED else 0
                for written, (_, force, begin, end) in zip(notes, played[voice], strict=True):
                    with self.subTest(name, voz=voice):
                        self.assertLess(abs(begin - max(written[1] - early, 0)), .02)
                        self.assertGreater(end, begin)
                        self.assertTrue(25 <= force <= 110)

    def test_the_note_list_comes_from_the_score_and_the_measured_tail(self):
        spec = cambia.CANDIDATES["1"]["inquietante"]
        played = cambia.perform("inquietante", spec)
        plain = cambia.note_list(spec, played, {})
        notes = cambia.note_list(spec, played, {("bajo", 0): 7.71})
        self.assertEqual(len(notes), sum(map(len, spec["notas"].values())))
        self.assertEqual([n["inicio_s"] for n in notes], sorted(n["inicio_s"] for n in notes))
        drone = next(n for n in notes if n["voz"] == "bajo")
        self.assertEqual((drone["inicio_s"], drone["duracion_s"], drone["altura_midi"], drone["altura"]), (cambia.START, round(7.71 - cambia.START, 3), 38, "D2"))
        self.assertEqual((drone["larga"], drone["nota_que_no_termina"], drone["duracion_escrita_s"]), (True, True, 7.3))
        self.assertEqual(next(n for n in plain if n["voz"] == "bajo")["duracion_s"], 7.3)


class Outputs(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def test_a_cut_or_late_music_is_refused(self):
        cambia.check_ending("x", {"final_db": -60, "primer_sonido_s": .1})
        with self.assertRaisesRegex(SystemExit, "se cortaría"):
            cambia.check_ending("x", {"final_db": -12, "primer_sonido_s": .1})
        with self.assertRaisesRegex(SystemExit, "empieza tarde"):
            cambia.check_ending("x", {"final_db": -60, "primer_sonido_s": .9})

    def test_a_music_that_covers_the_line_or_a_bow_that_dies_early_is_refused(self):
        spec = cambia.CANDIDATES["2"]["inquietante"]
        cambia.check_room("x", spec, {"bajo_la_frase_db": -4.5})
        with self.assertRaisesRegex(SystemExit, "bajo la frase"):
            cambia.check_room("x", spec, {"bajo_la_frase_db": -1.6})
        cambia.check_held("x", spec, [("chelo", 0, 7.4)])
        with self.assertRaisesRegex(SystemExit, "está escrita hasta 7.35"):
            cambia.check_held("x", spec, [("chelo", 0, 6.7)])
        treated = cambia.treatment(spec)
        self.assertEqual(sorted(treated["levels"]), ["chelo", "piano", "roce"])
        self.assertIn("loop_mode=loop_sustain", treated["regions"]["chelo"])
        self.assertEqual(cambia.treatment(cambia.CANDIDATES["2"]["triste"]), {"regions": {}, "levels": {}})

    def test_the_guide_shows_each_label_in_its_turn_and_where_the_line_falls(self):
        texts = self.folder / "textos"
        texts.mkdir()
        graph = cambia.video_filter("2", "fuente.ttf", texts, SCRIPT)
        written = [p.read_text() for p in texts.iterdir()]
        for wanted in (*SCRIPT["rotulos"].values(), SCRIPT["frase"], "Candidata 2"):
            self.assertIn(wanted, written)
        self.assertIn("between(mod(t,8.0),3.4,6.2)", graph)
        for turn in ("between(t,0.0,7.999)", "between(t,8.0,15.999)", "between(t,16.0,23.999)"):
            self.assertIn(turn, graph)

    def script(self, content=SCRIPT):
        path = self.folder / "texto.json"
        path.write_text(json.dumps(content), encoding="utf-8")
        return path

    def test_the_guide_text_comes_from_a_file_outside_the_repo(self):
        self.assertEqual(cambia.read_text(self.script()), SCRIPT)
        with self.assertRaisesRegex(SystemExit, "dentro del repo"):
            cambia.read_text(Path(__file__))
        with self.assertRaisesRegex(SystemExit, "falta el texto"):
            cambia.read_text(self.folder / "no-esta.json")
        with self.assertRaisesRegex(SystemExit, "tiene que ser") as raised:
            cambia.read_text(self.script({**SCRIPT, "rotulos": {"traviesa": "secreto"}}))
        self.assertNotIn("secreto", str(raised.exception))

    def test_something_else_among_the_videos_is_not_replaced(self):
        out, _ = self.made()
        listening = out / "escucha"
        (listening / "candidatas-1.mp4").write_bytes(b"x")
        cambia.check_listening(out)
        (listening / "notas.txt").write_text("de la persona")
        with self.assertRaisesRegex(SystemExit, "notas.txt"):
            self.made(redo=True)
        self.assertEqual((listening / "notas.txt").read_text(), "de la persona")

    def test_sources_follow_the_catalogue_and_an_unknown_bank_is_refused(self):
        catalogue = procedencia.load()
        with cambia.own_instruments():
            self.assertEqual(cambia.sources_of("1", "triste", catalogue), ["salamander"])
            self.assertEqual(cambia.sources_of("1", "inquietante", catalogue), ["vsco2", "salamander"])
            short = {**catalogue, "fuentes": {k: v for k, v in catalogue["fuentes"].items() if k != "salamander"}}
            with self.assertRaisesRegex(ValueError, "salamander"):
                cambia.sources_of("1", "triste", short)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe") and shutil.which("fc-match"), "sin ffmpeg o fc-match")
    def test_the_video_really_lasts_the_three_musics(self):
        (self.folder / "escucha").mkdir()
        for mood in cambia.MOODS:
            with wave.open(str(self.folder / f"{mood}-1.wav"), "wb") as f:
                f.setnchannels(2)
                f.setsampwidth(3)
                f.setframerate(cambia.RATE)
                f.writeframes(bytes(6 * round(cambia.SECONDS * cambia.RATE)))
        out = cambia.video("1", self.folder, self.folder, SCRIPT)
        probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type", "-of", "json", out], capture_output=True,
                               text=True, check=True)
        got = json.loads(probe.stdout)
        self.assertAlmostEqual(float(got["format"]["duration"]), 24, delta=.1)
        self.assertEqual(sorted(s["codec_type"] for s in got["streams"]), ["audio", "video"])

    def made(self, peak=-5.0, out=None, redo=False):
        """`make` sin podman ni ffmpeg: la imagen solo deja sus medidas."""
        def play(order, check):
            got = {"bandas": {}, "final_db": -60, "primer_sonido_s": .1, "perdida_en_mono_db": 0, "bajo_la_frase_db": -8, "muestras_de_banco": {}}
            muestras = {name: {**got, "colas": [["bajo", 0, 7.71]] if mood == "inquietante" else []} for name, _, mood in cambia.names()}
            Path(order[-1], "medidas.json").write_text(json.dumps({"dudosas": [], "muestras": muestras}))

        def fake_ffmpeg(*args):
            path = Path(args[-1])
            if path.suffix != ".wav":
                path.write_bytes(b"x")
                return
            with wave.open(str(path), "wb") as f:
                f.setnchannels(2)
                f.setsampwidth(3)
                f.setframerate(cambia.RATE)
                f.writeframes(path.stem.encode().ljust(6 * round(cambia.SECONDS * cambia.RATE), b"\0"))
        base, out = self.folder / "base", out or self.folder / "hecho"
        base.mkdir(exist_ok=True)
        with (mock.patch.object(cambia, "subprocess") as tools, mock.patch.object(sonido, "missing", return_value=[]), mock.patch.object(sonido, "check_outside_repo"),
              mock.patch.object(cambia.arreglos, "ffmpeg", side_effect=fake_ffmpeg), mock.patch.object(cambia, "video") as videos,
              mock.patch.object(sonido, "loudness", side_effect=lambda p: {"lufs": -30.0, "pico": -16.0} if ".f64" in Path(p).name else {"lufs": -18.0, "pico": peak}),
              mock.patch.object(sonido, "shared_gain", return_value=(-18.0, dict.fromkeys([n for n, *_ in cambia.names()], 12.0)))):
            tools.run.side_effect = play
            cambia.make(base, out, self.script(), redo)
        return out, videos

    def test_it_writes_every_file_with_its_licence_and_two_videos(self):
        out, videos = self.made()
        self.assertEqual({p.name for p in out.iterdir()}, {*cambia.files(), "fuentes.json"})
        self.assertEqual([c.args[0] for c in videos.call_args_list], ["1", "2"])
        delivery = json.loads((out / "fuentes.json").read_text())
        self.assertEqual(procedencia.delivery_problems(delivery, procedencia.load())[0], [])
        self.assertIn("Salamander", delivery["creditos"])
        self.assertIsNone(json.loads((out / "medidas.json").read_text())["muestras"]["traviesa-1"]["creditos"])
        for name, spec in every():
            notes = json.loads((out / f"{name}.json").read_text())
            self.assertEqual((notes["archivo"], notes["segundos"]), (f"{name}.wav", 8.0))
            self.assertEqual(len(notes["notas"]), sum(map(len, spec["notas"].values())))
        drone = next(n for n in json.loads((out / "inquietante-1.json").read_text())["notas"] if n["voz"] == "bajo")
        self.assertEqual((drone["larga"], drone["duracion_s"]), (True, round(7.71 - cambia.START, 3)))
        licence = (out / "licencia.txt").read_text()
        self.assertIn("Salamander Grand Piano (CC BY 3.0, con crédito)", licence)
        self.assertIn("VSCO 2 Community Edition (CC0-1.0, sin crédito obligatorio)", licence)

    def test_too_loud_a_peak_leaves_nothing(self):
        with self.assertRaisesRegex(SystemExit, "dBTP"):
            self.made(peak=-2.0)
        self.assertFalse((self.folder / "hecho").exists())


@unittest.skipUnless(importlib.util.find_spec("numpy") and importlib.util.find_spec("scipy"), "sin numpy y scipy")
class Signal(unittest.TestCase):
    def test_the_tail_ends_where_the_sound_falls_below_the_threshold(self):
        import numpy as np
        x = np.zeros((2 * cambia.RATE, 2))
        x[:cambia.RATE // 2] = .5                      # medio segundo fuerte
        x[cambia.RATE // 2:cambia.RATE] = .05          # otro medio a -20 dB
        x[cambia.RATE:] = .0005                        # y el resto a -60 dB
        self.assertAlmostEqual(cambia.last_sound(x, -40), 1.0, places=2)
        self.assertAlmostEqual(cambia.last_sound(x, -10), .5, places=2)

    def test_what_is_heard_under_the_line_is_above_500_hz(self):
        import numpy as np
        t = np.arange(2 * cambia.RATE) / cambia.RATE
        low, high = (np.repeat(.5 * np.sin(2 * np.pi * f * t)[:, None], 2, 1) for f in (100, 2000))
        self.assertAlmostEqual(cambia.heard(high, .5, 1.5), -9.03, delta=.2)
        self.assertLess(cambia.heard(low, .5, 1.5), -55)


if __name__ == "__main__":
    unittest.main()
