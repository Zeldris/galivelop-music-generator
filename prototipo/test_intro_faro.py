import contextlib
import functools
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
import intro_faro  # noqa: E402

NUMPY = bool(importlib.util.find_spec("numpy") and importlib.util.find_spec("scipy"))
FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
GIT = bool(shutil.which("git"))     # la puerta de «fuera del repo» lo usa; la imagen del taller no lo trae
RATE, SIZE = intro_faro.RATE, intro_faro.SIZE


def write(path, x=None):
    """Un WAV de 24 bits y 48 kHz; sin `x`, silencio del largo del vídeo."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if x is None:
        data = bytes(SIZE * 6)
    else:
        import numpy as np
        data = (np.clip(x, -1, 1) * (2 ** 31 - 256)).astype("<i4").reshape(-1, 1).view(np.uint8)[:, 1:].tobytes()
    with wave.open(str(path), "wb") as f:
        f.setnchannels(2)
        f.setsampwidth(3)
        f.setframerate(RATE)
        f.writeframes(data)


@functools.lru_cache(maxsize=None)
def signals():
    """(pistas del agua, músicas) inventadas: mar flojo, un golpe de ruido en cada letra, una ola que crece; un tono por nota."""
    import numpy as np
    rng, t = np.random.default_rng(1), np.arange(SIZE) / RATE
    noise = lambda level: rng.standard_normal((SIZE, 2)) * level          # noqa: E731
    span = lambda a, b: ((t >= a) & (t < b))[:, None]                     # noqa: E731
    water = {"mar": noise(0.004), "letras": sum(noise(0.05) * span(at, at + 0.3) for _, at in intro_faro.LETTERS),
             "ola": noise(0.02) * np.interp(t, (0, 15, 19, 20.5, SIZE / RATE), (0, 0, 1, 1, 0.3))[:, None]}
    water["agua"] = water["mar"] + water["letras"] + water["ola"]
    musics = {}
    for name in intro_faro.NAMES:
        x = 0.03 * np.sin(2 * np.pi * 110 * t)[:, None] * span(0, 6)
        x = x + tones(name)[:, :1]
        x = x + 0.12 * np.sin(2 * np.pi * 523 * t)[:, None] * span(12.7, 19) + 0.02 * np.sin(2 * np.pi * 392 * t)[:, None] * span(19, 22)
        musics[name] = np.repeat(x, 2, 1)
    return water, musics


def stems(name, music=None):
    """Las pistas por grupo de una música inventada: en la de la voz solista, las notas de las letras; en otra, el resto. Suman la música."""
    groups, lead = intro_faro.intro_musica.GROUPS[name], intro_faro.intro_musica.LETTER_VOICE[name]
    if music is None:
        return dict.fromkeys(groups)
    import numpy as np
    solo = tones(name)
    rest = next(g for g in groups if g != lead)
    return {g: solo if g == lead else music - solo if g == rest else np.zeros_like(music) for g in groups}


@functools.lru_cache(maxsize=None)
def tones(name):
    """Un tono por letra, en su marca."""
    import numpy as np
    t = np.arange(SIZE) / RATE
    x = sum(0.07 * np.sin(2 * np.pi * 440 * 2 ** ((pitch - 69) / 12) * t) * ((t >= at) & (t < at + 0.7))
            for (_, at), pitch in zip(intro_faro.LETTERS, intro_faro.pitches(name)))
    return np.repeat(x[:, None], 2, 1)


def inputs(folder, made=None):
    """Las carpetas del agua y de la música con sus fichas, como las dejan sus módulos."""
    water, musics = made or ({}, {})
    agua, musica = Path(folder) / "agua" / "pistas", Path(folder) / "musica"
    for stem in (*intro_faro.STEMS, "agua"):
        write(agua / f"{stem}.wav", water.get(stem))
    for name in intro_faro.NAMES:
        write(musica / f"{name}.wav", musics.get(name))
        for group, x in stems(name, musics.get(name)).items():
            write(musica / "pistas" / f"{name}-{group}.wav", x)
    stamp = intro_faro.procedencia.file_hash
    (agua / "medidas.json").write_text(json.dumps({"que": intro_faro.intro_agua.WHAT,
                                                  "roturas": [{"letra": n, "marca": m} for n, m in intro_faro.LETTERS]}))
    (agua / "fuentes.json").write_text(json.dumps({"piezas": {s: {"sha256": stamp(agua / f"{s}.wav"), "fuentes": ["mar-rocas"]}
                                                              for s in (*intro_faro.STEMS, "agua")}}))
    (musica / "medidas.json").write_text(json.dumps({"candidatas": {n: {"sha256": stamp(musica / f"{n}.wav"), "fuentes": [bank]}
                                                                    for n, bank in zip(intro_faro.NAMES, ("vsco2", "salamander"))}}))
    return Path(folder) / "agua", musica


class Inputs(unittest.TestCase):
    @unittest.skipUnless(GIT, "sin git")
    def test_a_stamp_that_does_not_match_stops_with_the_file_and_the_reason(self):
        with tempfile.TemporaryDirectory() as folder:
            agua, musica = inputs(folder)
            self.assertEqual(intro_faro.inputs(agua, musica)[2], [])
            for path in (musica / "2-piano.wav", agua / "pistas" / "letras.wav"):
                before = path.read_bytes()
                path.write_bytes(before[:-1] + b"\x01")
                self.assertEqual(intro_faro.inputs(agua, musica)[2], [f"{path}: la huella no es la de su ficha"])
                with mock.patch.object(intro_faro, "video_problems", return_value=[]), self.assertRaisesRegex(SystemExit, "la huella no es"):
                    intro_faro.make(Path(folder) / "salida", water=agua, music=musica, video=path)
                path.write_bytes(before)

    def test_water_of_another_module_or_with_other_marks_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            agua, musica = inputs(folder)
            (agua / "pistas" / "medidas.json").write_text(json.dumps({"que": "otra", "roturas": []}))
            said = "; ".join(intro_faro.inputs(agua, musica)[2])
            self.assertRegex(said, "no es la ficha del agua")
            self.assertRegex(said, "no caen en las marcas")


@unittest.skipUnless(GIT, "sin git")
class Folder(unittest.TestCase):
    def test_only_an_own_folder_is_replaced_and_only_with_redo(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "mezcla"
            intro_faro.check_folder(out)
            (out / "pistas").mkdir(parents=True)
            (out / "1-orquesta.mp4").write_bytes(b"x")
            with self.assertRaisesRegex(SystemExit, "no son de intro_faro.py: pistas/medidas.json"):
                intro_faro.check_folder(out, redo=True)          # sin su ficha no es suya
            (out / "pistas" / "medidas.json").write_text(json.dumps({"que": intro_faro.WHAT}))
            intro_faro.check_folder(out, redo=True)
            with self.assertRaisesRegex(SystemExit, "--rehacer"):
                intro_faro.check_folder(out)
            (out / "foto.jpg").write_bytes(b"ajeno")
            with self.assertRaisesRegex(SystemExit, "no son de intro_faro.py: foto.jpg"):
                intro_faro.make(out, redo=True)
            self.assertEqual((out / "foto.jpg").read_bytes(), b"ajeno")


def good():
    """Lo medido de una mezcla que cumple, justo en los límites donde el límite cumple."""
    return {"roturas": [{"letra": n, "marca": m, "agua_sobre_musica_db": 0.1, "nota_sobre_agua_db": intro_faro.NOTE_DB,
                         "nota_sube_db": intro_faro.NOTE_RISE_DB} for n, m in intro_faro.LETTERS],
            "tramos_agua_sobre_musica_db": {"12.7-15": -0.1, "19-20.5": 0.1}, "hueco_bajo_letras_db": intro_faro.intro_musica.GAP_UNDER_DB}


class Rules(unittest.TestCase):
    def test_a_report_on_the_limits_has_no_problems(self):
        self.assertEqual(intro_faro.problems("x", good()), [])

    def test_each_rule_says_what_is_wrong(self):
        hit = lambda key, value: lambda got: got["roturas"][3].update({key: value})                    # noqa: E731
        span = lambda key, value: lambda got: got["tramos_agua_sobre_musica_db"].update({key: value})  # noqa: E731
        cases = {"x, I (9.68 s): la rotura queda a 0.0 dB": hit("agua_sobre_musica_db", 0.0),
                 "x, I (9.68 s): la nota no está en su grupo solista: sube 2.9 dB": hit("nota_sube_db", 2.9),
                 "x, I (9.68 s): la nota no se nota después: -0.1 dB": hit("nota_sobre_agua_db", -0.1),
                 "x: de 12,7 a 15 s no manda la música": span("12.7-15", 0.0),
                 "x: desde 19 s no manda la ola": span("19-20.5", 0.0),
                 "x: de 6 a 7,8 s la música queda solo 17.9 dB": lambda got: got.update(hueco_bajo_letras_db=17.9)}
        for said, break_it in cases.items():
            with self.subTest(said):
                got = good()
                break_it(got)
                found = intro_faro.problems("x", got)
                self.assertEqual(len(found), 1, found)
                self.assertIn(said, found[0])


@unittest.skipUnless(NUMPY, "sin numpy y scipy")
class Measured(unittest.TestCase):
    """Lo que mide `measures`, con señales inventadas."""

    @classmethod
    def setUpClass(cls):
        import numpy as np
        water, musics = signals()
        cls.water, cls.music = water["agua"], musics["2-piano"]
        cls.lead, cls.notes = tones("2-piano"), intro_faro.pitches("2-piano")
        cls.t = np.arange(SIZE) / RATE

    def said(self, water, music, lead, plain=None):
        return intro_faro.problems("x", intro_faro.measures(water, music, lead, self.notes, music if plain is None else plain))

    def test_without_the_solo_voice_every_letter_lacks_its_note_even_if_others_sound_there(self):
        others = self.music - self.lead
        self.assertFalse([x for x in self.said(self.water, self.music, self.lead) if "la nota" in x])
        # Otra voz sostiene las mismas frecuencias: en la mezcla la nota «se nota», y aun así falta.
        import numpy as np
        drone = sum(np.sin(2 * np.pi * 440 * 2 ** ((p - 69) / 12) * self.t) for p in self.notes)[:, None] * 0.03
        said = self.said(self.water, others + drone, self.lead * 0)
        self.assertEqual(len([x for x in said if "la nota no está en su grupo solista: sube 0.0 dB" in x]), len(intro_faro.LETTERS), said)
        self.assertFalse([x for x in said if "no se nota después" in x])

    def test_a_note_under_the_water_is_not_noticed(self):
        said = self.said(self.water + 20 * self.lead, self.music, self.lead)
        self.assertEqual(len([x for x in said if "no se nota después" in x]), len(intro_faro.LETTERS), said)

    def test_music_that_does_not_stop_before_the_letters_is_said_even_if_the_mix_has_its_gap(self):
        gap, letters = (((self.t >= a) & (self.t < b))[:, None] for a, b in ((7.4, 7.8), (7.8, 12.5)))
        loud = self.water + letters * ((self.t * 997) % 1 - 0.5)[:, None]       # en la mezcla, el agua de las letras hace el «hueco»
        said = self.said(loud, self.music + 0.04 * gap, self.lead)
        self.assertEqual(len([x for x in said if "de 6 a 7,8 s la música queda solo" in x]), 1, said)

    def test_ducking_the_letters_does_not_shrink_the_gap(self):
        plain = self.music + 0.003 * ((self.t >= 6) & (self.t < 7.8))[:, None]
        ducked = plain * intro_faro.ducking(10.0)[:, None]
        self.assertTrue([x for x in self.said(self.water, ducked, self.lead) if "la música queda solo" in x])
        self.assertFalse([x for x in self.said(self.water, ducked, self.lead, plain) if "la música queda solo" in x])

    def test_the_peak_that_rules_is_said_with_its_mix_and_second_only_if_it_hits_the_ceiling(self):
        import numpy as np
        quiet = np.zeros((RATE, 2))
        loud = quiet.copy()
        loud[RATE // 4] = 10 ** (intro_faro.CEILING / 20)
        said = intro_faro.ruling_peak({"a": quiet, "b": loud})
        self.assertEqual((said["candidata"], said["s"]), ("b", 0.25))
        self.assertIsNone(intro_faro.ruling_peak({"a": quiet, "b": loud * 0.9}))

    def test_the_letter_that_rules_the_volume_is_the_one_most_covered(self):
        import numpy as np
        flat = np.random.default_rng(2).standard_normal((SIZE, 2)) * 0.01
        music = flat.copy()
        music[round(11.11 * RATE):round(11.36 * RATE)] *= 4
        over, letter = intro_faro.loudest(flat, music)
        self.assertEqual(intro_faro.LETTERS[letter], ("L", 11.11))
        self.assertAlmostEqual(over, 12, delta=0.3)

@unittest.skipUnless(NUMPY, "sin numpy y scipy")
class SameTime(unittest.TestCase):
    def test_tracks_that_do_not_add_up_to_their_mix_stop_the_mix(self):
        names = [f"agua-{s}" for s in (*intro_faro.STEMS, "agua")]
        names += [f"musica-{n}" for n in intro_faro.NAMES]
        names += [f"pista-{n}-{g}" for n in intro_faro.NAMES for g in intro_faro.intro_musica.GROUPS[n]]
        import numpy as np
        for wrong, said in (("agua-agua", "`agua.wav` no es la suma"), ("pista-2-piano-chelo", "2-piano: las pistas por grupo no suman")):
            with self.subTest(wrong), tempfile.TemporaryDirectory() as folder:
                for name in names:
                    write(Path(folder) / f"{name}.wav")
                write(Path(folder) / f"{wrong}.wav", np.full((SIZE, 2), 0.01))
                with self.assertRaisesRegex(SystemExit, said):
                    intro_faro.inside(folder)

    def test_a_mute_solo_group_is_noticed_even_if_another_group_plays_its_notes(self):
        water, musics = signals()
        with tempfile.TemporaryDirectory() as folder:
            for stem, x in water.items():
                write(Path(folder) / f"agua-{stem}.wav", x)
            for name, music in musics.items():
                write(Path(folder) / f"musica-{name}.wav", music)
                lead = intro_faro.intro_musica.LETTER_VOICE[name]
                rest = next(g for g in intro_faro.intro_musica.GROUPS[name] if g != lead)
                for group in intro_faro.intro_musica.GROUPS[name]:
                    write(Path(folder) / f"pista-{name}-{group}.wav", music if group == rest else None)
            with mock.patch.object(intro_faro, "solve", return_value=(0.0, {name: (0.0, 0.0) for name in musics})):    # aquí no se prueba la ganancia
                intro_faro.inside(folder)
            report = json.loads((Path(folder) / "medidas.json").read_text())
        for name, got in report["candidatas"].items():
            with self.subTest(name):
                said = [x for x in intro_faro.problems(name, got) if "la nota no está en su grupo solista" in x]
                self.assertEqual(len(said), len(intro_faro.LETTERS), said)


class Filled(unittest.TestCase):
    """Las puertas de `fill`, con el taller y ffmpeg sustituidos."""

    def fill(self, peak=(-2.0, -2.0), lufs=-18.0, same=True, frames=(SIZE, RATE, 2, 24), got=None):
        report = {"ganancia_agua_db": 1.0, "pico_que_manda": None, "candidatas": {n: {**(got or good()), "lufs_calculado": lufs} for n in intro_faro.NAMES}}
        with tempfile.TemporaryDirectory() as folder:
            work, new = Path(folder) / "work", Path(folder) / "new"
            work.mkdir()
            new.mkdir()
            (work / "medidas.json").write_text(json.dumps(report))
            loud = lambda p: {"lufs": lufs, "pico": peak[Path(p).suffix == ".mp4"], "lra": 1.0}                       # noqa: E731
            md5 = lambda p: "a" if same or Path(p).parent != new else "b"                                             # noqa: E731
            with mock.patch.object(intro_faro.gorhorn, "write24", lambda source, wav, gain: wav.write_bytes(b"x")), \
                    mock.patch.object(intro_faro.intro_musica, "frames_of", return_value=frames), \
                    mock.patch.object(intro_faro.arreglos, "ffmpeg"), mock.patch.object(intro_faro.sonido, "loudness", loud), \
                    mock.patch.object(intro_faro, "video_md5", md5):
                used = {"agua": ["mar-rocas"], **dict.fromkeys(intro_faro.NAMES, ["vsco2"])}
                return intro_faro.fill(work, new, used, intro_faro.procedencia.load(), Path(folder) / "intro.mp4")

    def test_the_card_says_how_much_volume_gave_way(self):
        for lufs, given in ((-18.0, 0.0), (-20.2, 2.2)):
            with self.subTest(lufs):
                self.assertEqual({c["cedido_db"] for c in self.fill(lufs=lufs)["candidatas"].values()}, {given})

    def test_each_gate_stops_with_its_reason(self):
        silent = good()
        silent["roturas"][0]["nota_sube_db"] = 0.0
        cases = {"no cumple la ficha:(.|\n)*la nota no está en su grupo solista": {"got": silent},
                 "tiene que ser \\(1078000": {"frames": (10, RATE, 2, 24)},
                 "pico -0.5 dBTP": {"peak": (-0.5, -2.0)},
                 "en el mp4 -0.5": {"peak": (-2.0, -0.5)},
                 "-17.0 LUFS": {"lufs": -17.0},
                 "1-orquesta.mp4: el vídeo no es el mismo": {"same": False}}
        for said, case in cases.items():
            with self.subTest(said), self.assertRaisesRegex(SystemExit, said):
                self.fill(**case)


@unittest.skipUnless(GIT, "sin git")
class Changed(unittest.TestCase):
    """Lo que `make` protege mientras mezcla."""

    def make(self, folder, during=lambda *a: None, copy=shutil.copyfile):
        agua, musica = inputs(folder)
        video = Path(folder) / "intro.mp4"
        video.write_bytes(b"v")
        with mock.patch.object(intro_faro, "video_problems", return_value=[]), mock.patch.object(intro_faro.shutil, "copyfile", copy), \
                mock.patch.object(intro_faro, "run_inside", lambda work: during(Path(folder))), \
                mock.patch.object(intro_faro, "fill", return_value={}):
            return intro_faro.make(Path(folder) / "mezcla", water=agua, music=musica, video=video)

    def test_a_copy_or_an_input_that_changes_stops_the_mix(self):
        bad_copy = lambda source, target: Path(target).write_bytes(b"otro")                            # noqa: E731
        touch = lambda name: lambda folder: (folder / name).write_bytes(b"otro")                       # noqa: E731
        for case, said in (({"copy": bad_copy}, "mar.wav ha cambiado durante la mezcla"),
                           ({"during": touch("intro.mp4")}, "han cambiado durante la mezcla: .*intro.mp4"),
                           ({"during": touch("musica/pistas/2-piano-piano.wav")}, "han cambiado durante la mezcla: .*2-piano-piano.wav")):
            with self.subTest(said), tempfile.TemporaryDirectory() as folder:
                with self.assertRaisesRegex(SystemExit, said):
                    self.make(folder, **case)
                self.assertFalse((Path(folder) / "mezcla").exists())

    def test_something_foreign_that_arrives_while_mixing_is_not_replaced(self):
        def arrive(folder):
            (folder / "mezcla").mkdir()
            (folder / "mezcla" / "foto.jpg").write_bytes(b"ajeno")

        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(SystemExit, "no son de intro_faro.py: foto.jpg"):
                self.make(folder, during=arrive)
            self.assertEqual((Path(folder) / "mezcla" / "foto.jpg").read_bytes(), b"ajeno")


@unittest.skipUnless(FFMPEG, "sin ffmpeg")
class Video(unittest.TestCase):
    def test_fps_frames_and_picture_are_read_from_the_video(self):
        with tempfile.TemporaryDirectory() as folder:
            made = {}
            for key, rate, frames, source in (("bien", 24, 539, "testsrc"), ("fps", 30, 539, "testsrc"), ("corto", 24, 538, "testsrc"),
                                              ("otro", 24, 539, "testsrc2")):
                made[key] = Path(folder) / f"{key}.mp4"
                subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"{source}=s=32x32:r={rate}", "-frames:v", str(frames),
                                "-pix_fmt", "yuv420p", made[key]], check=True)
            self.assertEqual(intro_faro.video_problems(made["bien"]), [])
            for key, said in (("fps", "30/1,539 y tiene que ser"), ("corto", "24/1,538 y tiene que ser")):
                with self.subTest(key):
                    self.assertIn(said, "; ".join(intro_faro.video_problems(made[key])))
            self.assertNotEqual(intro_faro.video_md5(made["bien"]), intro_faro.video_md5(made["otro"]))


@unittest.skipUnless(NUMPY, "sin numpy y scipy")
class Signal(unittest.TestCase):
    def test_the_duck_has_no_steps(self):
        import numpy as np
        curve = 20 * np.log10(intro_faro.ducking(4.0))
        self.assertLess(np.abs(np.diff(curve)).max(), 1e-3)
        for second, down in ((6.9, 0), (7.375, -2), (7.75, -4), (12.4, -4), (12.8, -2), (13.3, 0)):
            with self.subTest(second):
                self.assertAlmostEqual(curve[round(second * RATE)], down, places=2)

    def test_water_that_peaks_gives_way_in_volume_and_the_duck_stays_in_its_limit(self):
        water, musics = signals()
        W = water["agua"].copy()
        W[round(7.82 * RATE)] = 0.9
        gw, gains = intro_faro.solve(W, musics)
        for name, (gm, depth) in gains.items():
            mix = W * 10 ** (gw / 20) + musics[name] * intro_faro.ducking(depth)[:, None] * 10 ** (gm / 20)
            self.assertLessEqual(depth, intro_faro.DUCK_MAX_DB)
            self.assertLessEqual(intro_faro.true_peak(mix), intro_faro.CEILING + 0.01)
            self.assertLess(intro_faro.loudness(mix), intro_faro.LUFS - 1)


@unittest.skipUnless(NUMPY and FFMPEG and GIT, "sin numpy, scipy, ffmpeg y git")
class Made(unittest.TestCase):
    """`make` de punta a punta, con la señal que iría en la imagen corriendo aquí."""

    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        folder = Path(cls.folder.name)
        cls.water, cls.musics = signals()
        agua, musica = inputs(folder, (cls.water, cls.musics))
        cls.video, cls.out = folder / "intro.mp4", folder / "mezcla"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=64x36:r=24", "-frames:v", "539", "-pix_fmt", "yuv420p", cls.video],
                       check=True)
        with mock.patch.object(intro_faro, "run_inside", intro_faro.inside), contextlib.redirect_stdout(None):
            cls.card = intro_faro.make(cls.out, water=agua, music=musica, video=cls.video)
        cls.got = {t: intro_faro.read(cls.out / "pistas" / f"{t}.wav") for t in intro_faro.TRACKS}

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_the_root_has_only_the_two_videos_with_the_same_picture_and_audio(self):
        self.assertEqual(sorted(p.name for p in self.out.iterdir()), ["1-orquesta.mp4", "2-piano.mp4", "pistas"])
        for name in intro_faro.NAMES:
            mp4 = self.out / f"{name}.mp4"
            self.assertEqual(intro_faro.video_md5(mp4), intro_faro.video_md5(self.video))
            self.assertEqual(intro_faro.stream(mp4, "nb_frames"), "539")
            self.assertLessEqual(intro_faro.sonido.loudness(mp4)["pico"], intro_faro.PEAK)

    def test_every_track_has_the_samples_of_the_video_and_starts_and_ends_at_zero(self):
        for track, x in self.got.items():
            with self.subTest(track):
                self.assertEqual(intro_faro.intro_musica.frames_of(self.out / "pistas" / f"{track}.wav"), (1078000, 48000, 2, 24))
                self.assertLess(abs(x[[0, -1]]).max(), 1e-5)

    def test_the_loudness_reaches_the_target_when_the_peak_fits(self):
        for name, got in self.card["candidatas"].items():
            with self.subTest(name):
                self.assertEqual(got["cedido_db"], 0.0)
                self.assertAlmostEqual(intro_faro.sonido.loudness(self.out / "pistas" / f"{name}.wav")["lufs"], -18, delta=0.3)

    def test_the_water_is_the_same_in_both(self):
        for name in intro_faro.NAMES:
            with self.subTest(name):
                self.assertLess(abs(self.got[name] - self.got[f"{name}-musica"] - self.got["agua"]).max(), 4 / 2 ** 23)

    def test_without_a_limiter_water_and_music_only_change_by_the_written_gains(self):
        def same(made, source):
            faded = intro_faro.gorhorn.faded(source, intro_faro.RISE_S, intro_faro.FALL_S)
            self.assertLess(abs(made - faded).max(), 1e-5)

        water_gain = 10 ** (self.card["ganancia_agua_db"] / 20)
        same(self.got["agua"] / water_gain, self.water["agua"])
        for name in intro_faro.NAMES:
            got = self.card["candidatas"][name]
            gain = intro_faro.ducking(got["agachado_db"])[:, None] * 10 ** (got["ganancia_musica_db"] / 20)
            same(self.got[f"{name}-musica"] / gain, self.musics[name])

    def test_the_card_says_which_letter_rules_the_volume(self):
        for name, got in self.card["candidatas"].items():
            with self.subTest(name):
                over = {r["marca"]: r["agua_sobre_musica_db"] for r in got["roturas"]}
                self.assertEqual(over[got["letra_que_manda"]["marca"]], min(over.values()))
        self.assertIn("pico_que_manda", self.card)

    def test_each_break_is_over_the_ducked_music_and_the_card_says_so(self):
        for name in intro_faro.NAMES:
            got = self.card["candidatas"][name]
            self.assertGreater(got["agachado_db"], 0)
            water, music = intro_faro.banded(self.got["agua"]), intro_faro.banded(self.got[f"{name}-musica"])
            for (letter, at), said in zip(intro_faro.LETTERS, got["roturas"]):
                with self.subTest(name=name, letter=letter, at=at):
                    over = intro_faro.db(intro_faro.part(water, at, at + 0.25)) - intro_faro.db(intro_faro.part(music, at, at + 0.25))
                    self.assertGreater(over, 0)
                    self.assertAlmostEqual(over, said["agua_sobre_musica_db"], delta=0.2)
            for key in ("lufs", "pico", "lra", "perdida_en_mono_db", "bandas", "bajo_150_hz", "cedido_db"):
                self.assertIn(key, got)
        self.assertRegex(self.card["creditos"], "Salamander")
        self.assertRegex((self.out / "pistas" / "licencia.txt").read_text(), "Crédito obligatorio: Salamander")


if __name__ == "__main__":
    unittest.main()
