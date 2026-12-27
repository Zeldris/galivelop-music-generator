import contextlib
import io
import json
import os
import shutil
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
import marcha  # noqa: E402
import sonido  # noqa: E402

try:
    import numpy as np
    import scipy  # noqa: F401
except ImportError:
    np = None


def pcm(path, seconds, samples=None, channels=2):
    """Un WAV de 48 kHz y 24 bits a cero salvo `samples`: {segundo: valor}."""
    size = 3 * channels
    data = bytearray(round(seconds * marcha.RATE) * size)
    for second, value in (samples or {}).items():
        at = round(second * marcha.RATE) * size
        data[at:at + 3] = value.to_bytes(3, "little", signed=True)
    with wave.open(str(path), "wb") as f:
        f.setnchannels(channels)
        f.setsampwidth(3)
        f.setframerate(marcha.RATE)
        f.writeframes(bytes(data))


class Music(unittest.TestCase):
    def test_what_is_written_is_valid(self):
        for name, build in marcha.WORKS.items():
            with self.subTest(name):
                marcha.check_music(build())

    def refused(self, reason, **changes):
        with self.assertRaisesRegex(ValueError, reason):
            marcha.check_music({**marcha.march_a(), **changes})

    def test_a_note_in_the_silence_or_in_a_gap_is_refused(self):
        for note in ((62, 28, 2), (62, 30, 1), (62, 53, 2)):
            self.refused("suena en el silencio o en un hueco", voces={"canto": [note]})

    def test_a_note_over_the_next_is_refused(self):
        self.refused("canto: la nota .* pisa la siguiente", voces={"canto": [(50, 9, 1), (50, 9.5, .5)]})

    def test_a_hit_in_the_silence_or_in_a_gap_is_refused(self):
        for beat in (29, 31.5, 54, 63):
            self.refused("golpe fuera de margen", golpes=[("maza", 90, beat, 0.0, 0.0)])

    def test_a_shout_that_would_start_before_the_music_or_in_the_silence_is_refused(self):
        for beat in (1, 32):
            self.refused("el grito empezaría", gritos=[("orco-1", beat, 0, 0)])

    def test_a_shout_that_would_start_or_break_in_the_silence_or_in_a_gap_is_refused(self):
        # 64 empieza dentro del hueco; 55 y 63 rompen en uno; 29.2 empieza antes del corte y rompe en el silencio
        for beat in (64, 55, 63, 29.2):
            with self.subTest(beat):
                self.refused(r"orco-1: el grito empezaría en \d+\.\d\d s: .* silencio o en un hueco", gritos=[("orco-1", beat, 0, 0)])

    def test_a_shout_over_the_narration_is_refused(self):
        work = {**marcha.march_a(), "gritos": [("orco-1", 4, 0, 0)]}        # rompe en 2,18 s
        with tempfile.TemporaryDirectory() as shouts:        # empieza en 1,58 s y su archivo dura 1,1 s
            pcm(Path(shouts) / "orco-1-grave.wav", 1.1, channels=1)
            marcha.check_text(work, [(0.0, 1.5, "antes"), (2.7, 4.0, "después")], shouts)
            for line in ((0.0, 1.7, "x"), (2.6, 4.0, "x")):
                with self.assertRaisesRegex(ValueError, "pisa el texto"):
                    marcha.check_text(work, [line], shouts)

    def test_each_shout_breaks_on_a_bass_drum_or_a_hand(self):
        for name, build in marcha.WORKS.items():
            work = build()
            clock, drums = marcha.clock_of(work), {h[2] for h in work["golpes"] if h[0] in ("bombo", "mano")}
            for (voice, beat, *_), (_, start, *_) in zip(work["gritos"], marcha.calls(work)):
                self.assertIn(beat, drums, (name, voice))
                self.assertAlmostEqual(start + marcha.SHOUTS[voice], clock(beat))

    def test_the_brass_leaves_room_to_each_single_shout(self):
        for name, build in marcha.WORKS.items():
            work = build()
            for voice, beat, db, _ in work["gritos"]:
                if db == 0:
                    self.assertFalse([n for n in work["voces"]["canto"] if beat <= n[1] < beat + .5], (name, voice))

    def test_two_words_change_the_shouts_and_not_the_music(self):
        chosen, words = marcha.march_b(), marcha.march_b_two_words()
        self.assertEqual({k: v for k, v in chosen.items() if k != "gritos"}, {k: v for k, v in words.items() if k != "gritos"})
        self.assertTrue(set(marcha.ONE_SYLLABLE) & {v for v, *_ in words["gritos"]})

    def test_seven_words_change_the_shouts_and_not_the_music(self):
        chosen, words = marcha.march_b(), marcha.march_b_seven_words()
        self.assertEqual({k: v for k, v in chosen.items() if k != "gritos"}, {k: v for k, v in words.items() if k not in ("gritos", "patron")})
        self.assertEqual(words["patron"], [c for c in marcha.march_b_two_words()["gritos"] if c[2] == 0])     # el mismo volumen que en B2

    def test_seven_words_are_all_said_by_male_and_female_voices_and_rokthar_keeps_the_cut(self):
        shouts = marcha.march_b_seven_words()["gritos"]
        said = [voice.split("-")[0] for voice, *_ in sorted(shouts, key=lambda c: c[1])]
        turns = [word for i, word in enumerate(said) if not i or word != said[i - 1]]
        self.assertEqual(turns, ["kortikar", "sektar", "enmarcha", "tugh", "colmillo", "veku", "rokthar", "orco", "orca", "orco", "orca"])
        self.assertEqual({voice.split("-")[1] for voice, *_ in shouts if voice.count("-") == 2}, {"m", "f"})
        self.assertEqual({beat for voice, beat, *_ in shouts if voice.startswith("rokthar")}, {28})
        self.assertLessEqual({c for c in marcha.march_b_two_words()["gritos"] if c[1] in (28, 72)}, set(shouts))

    def test_only_the_shouts_that_sound_are_needed(self):
        with tempfile.TemporaryDirectory() as shouts, mock.patch.object(sonido, "missing", return_value=[]), \
                mock.patch.object(marcha.tribu, "takes", return_value=[1]):
            for voice in ("orco-1", "orco-2", "orca-1", "orca-2"):
                (Path(shouts) / f"{voice}-grave.wav").write_text("x")
            self.assertEqual(marcha.problems(marcha.march_b(), shouts, shouts), [])
            self.assertIn(f"falta el grito {Path(shouts) / 'rokthar-m-01-grave.wav'}", marcha.problems(marcha.march_b_two_words(), shouts, shouts))
            self.assertIn(f"falta el grito {Path(shouts) / 'kortikar-m-05-grave.wav'}", marcha.problems(marcha.march_b_seven_words(), shouts, shouts))
            self.assertIn(f"falta el grito {Path(shouts) / 'rokthar-m-01-grave.wav'}", marcha.problems(marcha.march_b_seven_words(), shouts, shouts))

    def test_nothing_played_starts_in_the_silence_or_in_a_gap(self):
        for name, build in marcha.WORKS.items():
            work = build()
            clock = marcha.clock_of(work)
            notes, hits = marcha.perform(work)
            starts = [n[2] for line in notes.values() for n in line] + [h[2] for h in hits]
            self.assertGreaterEqual(min(starts), 0)
            self.assertLess(max(starts), work["segundos"])
            for hole in (work["silencio"], *work["huecos"]):
                a, b = (clock(beat) for beat in hole)
                self.assertFalse([s for s in starts if a <= s < b - .001], (name, hole))

    def test_the_clock_passes_through_its_anchors(self):
        clock = marcha.clock_of(marcha.march_a())
        for beat, second in marcha.SCENES["anclas"]:
            self.assertAlmostEqual(clock(beat), second)


class Folder(unittest.TestCase):
    def test_a_folder_with_other_things_is_never_replaced(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "ajeno.txt").write_text("x")
            with self.assertRaisesRegex(SystemExit, "no son de marcha.py"):
                marcha.check_folder(folder, "marcha", redo=True)

    def test_a_previous_render_needs_redo(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "marcha.mp3").write_text("x")
            with self.assertRaisesRegex(SystemExit, "--rehacer"):
                marcha.check_folder(folder, "marcha")
            marcha.check_folder(folder, "marcha", redo=True)

    def test_an_output_that_is_a_file_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in ("salida", "marcha.mp3"):        # tampoco si se llama como algo que hace marcha.py
                (Path(folder) / name).write_text("x")
                for redo in (False, True):
                    with self.subTest((name, redo)), self.assertRaisesRegex(SystemExit, "no es una carpeta"):
                        marcha.check_folder(Path(folder) / name, "marcha", redo)


@unittest.skipIf(shutil.which("git") is None, "hace falta git (la imagen no lo trae)")
class Make(unittest.TestCase):
    """`make` de verdad, con podman, ffmpeg y los medidores simulados. La obra es `marcha`: 15 s, con silencio de 13,6 s al final."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.out = self.root / "salida"
        self.shouts = self.root / "voces"
        (self.root / "base").mkdir()
        self.shouts.mkdir()
        for voice in marcha.SHOUTS:
            pcm(self.shouts / f"{voice}-grave.wav", 1.0, channels=1)
        self.text = self.root / "texto.json"
        self.text.write_text(json.dumps([[0.5, 2, "texto inventado"]]))

    @contextlib.contextmanager
    def doubles(self, sound=None, level=None, font=None):
        self.renders = []

        def podman(order, **_):
            self.renders.append(order)
            (Path(order[order.index("--trabajo") + 1]) / "medidas.json").write_text("{}")

        def ffmpeg(*args):
            out = Path(args[-1])
            if out.suffix == ".wav":
                pcm(out, 15.0, (sound or {}).get(out.name))
            else:
                out.write_text("x")
        real = subprocess.run

        def run(order, **kw):
            return podman(order, **kw) if order[0] == "podman" else real(order, **kw)
        with mock.patch.object(marcha, "problems", return_value=[]), mock.patch.object(marcha.subprocess, "run", run), \
                mock.patch.object(arreglos, "ffmpeg", ffmpeg), mock.patch.object(eco, "check_text_outside_repo"), \
                mock.patch.object(eco, "FONT", font or self.text), \
                mock.patch.object(sonido, "loudness", side_effect=level or (lambda p: {"lufs": -20.0, "pico": -6.0, "lra": 1.0})):
            yield

    def run_make(self, out=None, text=None, redo=False, top=arreglos.LUFS, **kw):
        with self.doubles(**kw):
            return marcha.make("marcha", self.root / "base", out or self.out, self.shouts, text, redo, top)

    def test_it_leaves_the_samples_and_their_card_without_the_text(self):
        self.run_make(text=self.text)
        self.assertEqual({p.name for p in self.out.iterdir()}, marcha.files_of("marcha"))
        self.assertNotIn("inventado", (self.out / "fuentes.json").read_text())
        self.assertIn("--network none", " ".join(self.renders[0][:self.renders[0].index(sonido.IMAGE)]))
        self.assertEqual(list((self.root / "base" / "trabajo").iterdir()), [])

    def test_a_noisy_silence_leaves_the_old_folder_as_it_was(self):
        self.out.mkdir()
        for name in marcha.files_of("marcha"):
            (self.out / name).write_text("viejo")
        with self.assertRaisesRegex(SystemExit, "marcha-gritos.wav: .* el silencio no está a cero"):
            self.run_make(redo=True, sound={"marcha-gritos.wav": {14.0: 5}})
        self.assertEqual({p.name: p.read_bytes() for p in self.out.iterdir()}, dict.fromkeys(marcha.files_of("marcha"), b"viejo"))

    def test_a_level_off_the_target_or_a_peak_over_the_top_leave_nothing(self):
        def off(path):
            return {"lufs": -20.0 if ".f64" in path.name else -20.4, "pico": -6.0, "lra": 1.0}

        def high(path):
            return {"lufs": -20.0, "pico": -1.0 if path.name == "marcha-gritos.wav" else -6.0, "lra": 1.0}
        for level, why in ((off, r"marcha\.wav: .* LUFS ±0,3"), (high, "marcha-gritos.wav: el pico")):
            with self.subTest(why), self.assertRaisesRegex(SystemExit, why):
                self.run_make(level=level)
            self.assertFalse(self.out.exists())

    def test_a_target_lowered_by_the_peaks_is_only_a_warning(self):
        def level(path):
            return {"lufs": -20.0, "pico": -6.0, "lra": 1.0} if ".f64" in path.name else {"lufs": -22.7, "pico": -6.0, "lra": 1.0}

        def peaky(path):
            return {**level(path), "pico": -0.5} if ".f64" in path.name else level(path)
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(self.run_make(level=peaky, top=-22.5)["objetivo_lufs"], -22.7)
        self.assertRegex(err.getvalue(), r"sale a -22\.7 LUFS y no a -22\.5")

    def test_a_shout_over_the_text_is_refused_before_rendering(self):
        self.text.write_text(json.dumps([[4, 5, "texto inventado"]]))
        with self.assertRaisesRegex(ValueError, "pisa el texto"):
            self.run_make(text=self.text)
        self.assertEqual(self.renders, [])
        with self.doubles(), self.assertRaisesRegex(ValueError, "pisa el texto"):
            marcha.main(["comprobar", "--texto", str(self.text), "--voces", str(self.shouts)])

    def test_a_text_without_the_font_is_refused_before_rendering(self):
        with self.assertRaisesRegex(SystemExit, "falta la letra"):
            self.run_make(text=self.text, font=self.root / "no-hay.ttf")
        self.assertEqual(self.renders, [])

    def test_an_output_inside_the_repo_is_refused(self):
        repo = self.root / "repo"        # uno de mentira: si la guarda faltara, no se escribe en el de verdad
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        subprocess.run(["git", "init", "-q", str(repo)], check=True, env=env)
        with mock.patch.object(sonido, "REPO", repo), self.assertRaisesRegex(SystemExit, "--salida está dentro del repo"):
            self.run_make(out=repo / "salida")
        self.assertEqual(self.renders, [])
        self.assertFalse((repo / "salida").exists())


@unittest.skipIf(np is None, "hacen falta numpy y scipy")
class Syllables(unittest.TestCase):
    def test_both_syllables_end_at_the_same_level(self):
        rate = marcha.RATE
        tone = np.sin(np.arange(rate // 4) * 0.1)
        x = np.concatenate([tone * 0.8, np.zeros(rate // 20), tone * 0.2])
        out = marcha.level_syllables(x, round(0.30 * rate))
        first, second = out[:rate // 4], out[-(rate // 4):]
        self.assertAlmostEqual(float(np.sqrt(np.mean(first ** 2))), 1, delta=0.05)
        self.assertAlmostEqual(float(np.sqrt(np.mean(second ** 2))), 1, delta=0.05)

    def test_a_one_syllable_shout_keeps_its_shape_and_falls_on_its_hit(self):
        from scipy.io import wavfile
        rate, voice = marcha.RATE, "tugh-m-01"
        hit = round(marcha.SHOUTS[voice] * rate)
        x = np.concatenate([np.zeros(hit), np.sin(np.arange(rate // 4) * 0.1) * 0.2])
        work = {**marcha.march_b(), "gritos": [(voice, 4, 0, 0)]}
        at = round(marcha.clock_of(work)(4) * rate)
        with tempfile.TemporaryDirectory() as folder:
            wavfile.write(Path(folder) / f"{voice}-grave.wav", rate, x.astype(np.float32))
            bus = marcha.shout_bus(work, folder, at + rate, np.zeros((1, 2)))
        self.assertEqual(float(np.abs(bus[:at - 1]).max()), 0)
        self.assertAlmostEqual(float(np.sqrt(np.mean(bus[at:at + rate // 4] ** 2))), 1, delta=0.05)

    def test_a_shout_stressed_at_its_onset_is_levelled_whole(self):
        from scipy.io import wavfile
        rate, voice = marcha.RATE, "veku-f-01"
        hit = round(marcha.SHOUTS[voice] * rate)
        x = np.concatenate([np.zeros(hit), np.sin(np.arange(rate // 4) * 0.1) * 0.2])
        work = {**marcha.march_b_seven_words(), "gritos": [(voice, 4, 0, 0)]}
        at = round(marcha.clock_of(work)(4) * rate)
        with tempfile.TemporaryDirectory() as folder:
            wavfile.write(Path(folder) / f"{voice}-grave.wav", rate, x.astype(np.float32))
            bus = marcha.shout_bus(work, folder, at + rate, np.zeros((1, 2)))
        self.assertAlmostEqual(float(np.sqrt(np.mean(bus[at:at + rate // 4] ** 2))), 1, delta=0.05)

    def test_the_strong_syllable_falls_on_its_hit(self):
        from scipy.io import wavfile
        rate, hit = marcha.RATE, round(marcha.SHOUTS["orco-1"] * marcha.RATE)
        tone = np.sin(np.arange(rate // 4) * 0.1)
        x = np.concatenate([np.zeros(hit - rate // 4 - rate // 20), tone * 0.8, np.zeros(rate // 20), tone * 0.2])
        work = {**marcha.march_a(), "gritos": [("orco-1", 4, 0, 0)]}
        at = round(marcha.clock_of(work)(4) * rate)
        with tempfile.TemporaryDirectory() as folder:
            wavfile.write(Path(folder) / "orco-1-grave.wav", rate, x.astype(np.float32))
            bus = marcha.shout_bus(work, folder, at + rate, np.zeros((1, 2)))        # sin sala: solo se mira dónde cae
        self.assertEqual(float(np.abs(bus[at - rate // 25:at - 1]).max()), 0)        # el hueco entre sílabas
        self.assertAlmostEqual(float(np.sqrt(np.mean(bus[at:at + rate // 4] ** 2))), 1, delta=0.05)


if __name__ == "__main__":
    unittest.main()
