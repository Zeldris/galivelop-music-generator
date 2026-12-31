"""La apertura de Tarkor: la música escrita, lo que llega de fuera, el montaje y la carpeta que se sustituye.

Sin bancos, voz ni podman, salvo la prueba de humo, que se salta a la vista si faltan."""
import contextlib
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))     # para correrlo también desde la raíz
import apertura  # noqa: E402
import apertura_tiempos as tiempos  # noqa: E402
import arreglos  # noqa: E402
import defectos  # noqa: E402
import eco  # noqa: E402
import entera  # noqa: E402
import procedencia  # noqa: E402
import sonido  # noqa: E402
from test_marcha import pcm  # noqa: E402

BAR = 4 * entera.BEAT


def events(name):
    """[(qué, segundo en que empieza, segundo en que acaba lo escrito)] de los dos tramos."""
    return [e for entry in apertura.entries(name) for e in
            [*((v, n[1], n[1] + n[2]) for v, ns in entry["notas"].items() for n in ns), *((h[0], h[2], h[2]) for h in entry["golpes"])]]


class Music(unittest.TestCase):
    def test_what_is_written_is_valid(self):
        for name in apertura.SAMPLES:
            with self.subTest(name):
                apertura.check_music(name)

    def test_nothing_written_sounds_in_the_place_of_the_scream(self):
        for name in apertura.SAMPLES:
            for what, start, end in events(name):
                with self.subTest(name, que=what, en=start):
                    self.assertFalse(start < tiempos.IMAGES["hoy"] - 1e-6 and end > tiempos.SCREAM[0])
        self.assertLessEqual(apertura.FADE[1], tiempos.SCREAM[0])

    def test_the_last_thing_before_the_silence_is_the_blow_of_the_knees(self):
        for name in apertura.SAMPLES:
            last = max(start for _, start, _ in events(name) if start < tiempos.SCREAM[0])
            self.assertAlmostEqual(last, 15.2, delta=0.05)
            self.assertTrue(tiempos.FALL[0] < last < tiempos.FALL[1])

    def test_in_the_fall_only_the_blow_starts(self):
        fall = apertura.second_of(apertura.BLOW, apertura.FIRST_AT)
        for name in apertura.SAMPLES:
            with self.subTest(name):
                self.assertEqual([what for what, start, _ in events(name) if tiempos.FALL[0] <= start < fall - 0.01], [])
        first, second = apertura.entries("anda")
        early = {**first, "golpes": [*first["golpes"], ("mano", 60, 14.09, 0.3, 0.0)]}
        with self.assertRaisesRegex(ValueError, "en la caída solo suena el golpe"):
            apertura.check_music("anda", (early, second))

    def test_before_the_boy_there_is_at_most_a_far_heartbeat(self):
        early = {name: [h for entry in apertura.entries(name) for h in entry["golpes"] if h[2] < tiempos.VOICE[2][0] - 1e-6] for name in apertura.SAMPLES}
        self.assertEqual(early["anda"], [])
        self.assertTrue(early["hoguera"])
        self.assertTrue(all(h[0] == "bombo" and h[4] >= apertura.FAR for h in early["hoguera"]))
        self.assertFalse(any(tiempos.CALM[0] <= h[2] <= tiempos.CALM[1] for h in early["hoguera"]))
        self.assertTrue(all(n[1] >= 7 - 1e-6 for name in apertura.SAMPLES for e in apertura.entries(name) for ns in e["notas"].values() for n in ns))

    def test_scene_5_enters_at_the_beginning_of_a_bar(self):
        bars = (tiempos.SECONDS - apertura.SECOND_AT) / BAR
        self.assertAlmostEqual(bars, round(bars), places=9)
        for name in apertura.SAMPLES:       # y la música va en esa rejilla: el último compás empieza justo un compás antes
            self.assertTrue(any(abs(start - (tiempos.SECONDS - BAR)) < 1e-6 for what, start, _ in events(name) if what == "bombo"), name)

    def test_the_two_are_different_music(self):
        steps, fire = ({(what, round(start, 2)) for what, start, _ in events(name)} for name in ("anda", "hoguera"))
        self.assertLess(len(steps & fire) / min(len(steps), len(fire)), 0.5)
        self.assertIn("suelo", {what for what, _ in steps})
        self.assertNotIn("suelo", {what for what, _ in fire})
        self.assertGreater(min(start for what, start in fire if what in ("ronco", "canto")), tiempos.VOICE[4][0])     # el metal, solo al final

    def test_no_bar_more_than_four_times_in_a_row(self):
        for name in apertura.SAMPLES:
            for entry, start in zip(apertura.entries(name), (apertura.FIRST_AT, apertura.SECOND_AT)):
                self.assertLessEqual(apertura.longest_repeat(apertura.shapes(entry, start)), 4)
        same = {"x": 1}
        self.assertEqual(apertura.longest_repeat({0: same, 1: same, 2: same, 3: {}, 4: same}), 3)
        self.assertEqual(apertura.longest_repeat({0: same, 2: same}), 1)

    def test_the_motif_of_scene_10_does_not_sound(self):
        self.assertTrue(apertura.has_motif(entera.echo()["golpes"]))
        soft = [("bombo", 60, 9.0 + i * entera.BEAT, 0.0, 0.0) for i in range(7)]          # escondido entre golpes flojos, también
        self.assertTrue(apertura.has_motif(entera.echo()["golpes"] + soft))
        for name in apertura.SAMPLES:
            self.assertFalse(apertura.has_motif([h for entry in apertura.entries(name) for h in entry["golpes"]]))

    def test_what_is_ruled_out_is_refused(self):
        first, second = apertura.entries("anda")
        fall = apertura.second_of(apertura.BLOW, apertura.FIRST_AT)

        def hit(entry, *more):
            return {**entry, "golpes": [*entry["golpes"], *more]}

        def note(entry, voice, *n):
            return {**entry, "notas": {**entry["notas"], voice: [*entry["notas"].get(voice, []), n]}}
        same = {**second, "golpes": [("mano", 70, apertura.SECOND_AT + (b + 1) * BAR, 0.0, 0.0) for b in range(5)], "notas": {}}
        motif = [("bombo", 110, 22 + i * entera.MOTIF_GAP, 0.0, 0.0) for i in range(3)]
        cases = (
            ((first, hit(second, ("mano", 70, 18.0, 0.0, 0.0))), "sitio del grito"),
            ((note(first, "suelo", 38, 15.4, 0.8, 80), second), "sitio del grito"),
            ((note(first, "suelo", 38, 7.0, 9.5, 80), second), "sitio del grito"),
            ((hit(first, ("mano", 60, 3.0, 0.0, 0.9)), second), "solo cabe un latido"),
            ((hit(first, ("bombo", 60, 3.0, 0.0, 0.0)), second), "solo cabe un latido"),
            ((note(first, "suelo", 38, 5.0, 0.5, 80), second), "se sale de la música"),
            ((first, note(second, "suelo", 38, 36.4, 0.5, 80)), "se sale de la música"),
            ((first, note(second, "canto", 69, 30.0, 0.5, 80)), "demasiado aguda"),
            ((first, note(second, "flauta", 50, 30.0, 0.5, 80)), "sin instrumento"),
            ((first, hit(second, ("tronco", 70, 30.0, 0.0, 0.0))), "tambor sin ganancia"),
            ((first, hit(second, ("mano", 130, 30.0, 0.0, 0.0))), "fuerza"),
            (({**first, "golpes": [h for h in first["golpes"] if abs(h[2] - fall) > 0.1]}, second), "falta el golpe"),
            ((first, same), "más de cuatro veces"),
            ((first, {**second, "golpes": motif}), "motivo"))
        for parts, why in cases:
            with self.subTest(why), self.assertRaisesRegex(ValueError, why):
                apertura.check_music("anda", parts)

    def test_the_music_only_rises_where_the_voice_is_silent_or_in_paragraph_3(self):
        at, amounts = zip(*apertura.RIDE)
        self.assertEqual(list(at), sorted(at))
        for second, db in apertura.RIDE:
            if tiempos.VOICE[2][0] <= second < tiempos.VOICE_STOPS or tiempos.VOICE[4][0] <= second <= tiempos.VOICE[4][1]:
                self.assertEqual(db, 0)
        self.assertEqual(at[-1], tiempos.SECONDS)


class Outside(unittest.TestCase):
    """La voz, la tormenta y los dibujos."""
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder)

    def voice(self, seconds=1.0, mark=None):
        for number in tiempos.VOICE:
            pcm(self.folder / f"{number:02d}.wav", seconds, {0: mark} if mark else None)
        (self.folder / "SHA256SUMS").write_text("".join(f"{procedencia.file_hash(p)}  {p.name}\n" for p in sorted(self.folder.glob("0*.wav"))))
        return self.folder

    def test_each_paragraph_enters_at_its_second(self):
        layers = apertura.voice_layers(self.voice())
        self.assertEqual([(p.name, at) for p, at in layers], [("01.wav", 1.5), ("02.wav", 7.0), ("03.wav", 21.5), ("04.wav", 29.0)])

    @unittest.skipUnless(shutil.which("ffmpeg"), "sin ffmpeg")
    def test_the_mix_puts_each_paragraph_there_and_lasts_the_exact_samples(self):
        out, final = self.folder / "suma.wav", self.folder / "final.wav"
        apertura.join([(p, 0.0, at) for p, at in apertura.voice_layers(self.voice(mark=4_000_000))], out)
        apertura.write24(out, final, 0.0)
        raw = eco.read_pcm(final)
        self.assertEqual(len(raw) // 6, 1756800)
        left = eco.samples_of(raw)[::2]
        self.assertEqual([i for i, v in enumerate(left) if abs(v) > 2 ** 28], [round(start * 48000) for start, _ in tiempos.VOICE.values()])

    @unittest.skipUnless(shutil.which("ffmpeg"), "sin ffmpeg")
    def test_a_storm_that_is_loud_from_end_to_end_does_not_click_at_the_edges(self):
        storm, out, final = (self.folder / f"{n}.wav" for n in ("tormenta", "suma", "final"))
        pcm(storm, tiempos.SECONDS, {0: 4_000_000, 20.0: 4_000_000, tiempos.SECONDS - 1 / 48000: 4_000_000})
        apertura.join([(storm, 0.0, 0.0)], out)
        apertura.write24(out, final, 0.0)
        left = eco.samples_of(eco.read_pcm(final))[::2]
        self.assertLess(max(abs(left[0]), abs(left[-1])), 2 ** 24)
        self.assertGreater(left[20 * 48000], 2 ** 28)

    def test_another_voice_or_one_that_does_not_fit_is_refused(self):
        with self.assertRaisesRegex(SystemExit, "SHA256SUMS"):
            apertura.voice_layers(self.folder)
        self.voice()
        pcm(self.folder / "03.wav", 1.1)
        with self.assertRaisesRegex(SystemExit, "03.wav no coincide"):
            apertura.voice_layers(self.folder)
        (self.folder / "03.wav").unlink()
        with self.assertRaisesRegex(SystemExit, "falta la voz"):
            apertura.voice_layers(self.folder)
        with self.assertRaisesRegex(SystemExit, "01.wav acaba en 7.50 s"):
            apertura.voice_layers(self.voice(6.0))

    def test_a_paragraph_ends_where_its_own_ends_not_where_the_next_enters(self):
        self.voice()
        start, end = tiempos.VOICE[2]
        for seconds, why in ((end - start + 0.04, None), (end - start + 0.06, "02.wav acaba en 13.76 s y su párrafo acaba en 13.7"),
                             (14.0, "02.wav acaba en 21.00 s")):
            pcm(self.folder / "02.wav", seconds)
            (self.folder / "SHA256SUMS").write_text("".join(f"{procedencia.file_hash(p)}  {p.name}\n" for p in sorted(self.folder.glob("0*.wav"))))
            with self.subTest(seconds):
                if why is None:
                    apertura.voice_layers(self.folder)
                else:
                    with self.assertRaisesRegex(SystemExit, why):
                        apertura.voice_layers(self.folder)

    def test_the_storm_has_to_keep_its_contract(self):
        storm = self.folder / "tormenta.wav"
        with self.assertRaisesRegex(SystemExit, "falta la tormenta"):
            apertura.check_storm(storm)
        storm.write_bytes(b"no es audio")
        with self.assertRaisesRegex(SystemExit, "no es un WAV"):
            apertura.check_storm(storm)
        for seconds in (tiempos.SECONDS - 0.001, tiempos.SECONDS + 0.001):
            pcm(storm, seconds)
            with self.assertRaisesRegex(SystemExit, "tienen que ser 1756800"):
                apertura.check_storm(storm)
        pcm(storm, tiempos.SECONDS, channels=1)
        with self.assertRaisesRegex(SystemExit, "estéreo de 48 kHz y 24 bits"):
            apertura.check_storm(storm)
        pcm(storm, tiempos.SECONDS)
        apertura.check_storm(storm)

    def test_a_missing_picture_is_named(self):
        with self.assertRaisesRegex(SystemExit, "tarkor-1-hondonada.png"):
            apertura.picture_files(self.folder)
        for name in apertura.PICTURE.values():
            (self.folder / name).touch()
        self.assertEqual([at for _, at in apertura.picture_files(self.folder)], list(tiempos.IMAGES.values()))


class Folder(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.out = self.root / "salida"

    def test_only_what_is_ours_is_replaced_and_only_when_asked(self):
        apertura.check_folder(self.out)
        (self.out / "pistas").mkdir(parents=True)
        (self.out / "1-anda.mp4").touch()
        with self.assertRaisesRegex(SystemExit, "--rehacer"):
            apertura.check_folder(self.out)
        apertura.check_folder(self.out, redo=True)
        (self.out / "pistas/mio.wav").touch()
        with self.assertRaisesRegex(SystemExit, "pistas/mio.wav"):
            apertura.check_folder(self.out, redo=True)

    def test_the_repo_a_file_a_link_and_an_old_copy_are_refused(self):
        with self.assertRaisesRegex(SystemExit, "dentro del repo"):
            apertura.check_folder(Path(apertura.__file__).parent / "salida")
        self.out.touch()
        with self.assertRaisesRegex(SystemExit, "no es una carpeta"):
            apertura.check_folder(self.out, redo=True)
        link = self.root / "enlace"
        link.symlink_to(self.root)
        with self.assertRaisesRegex(SystemExit, "es un enlace"):
            apertura.check_folder(link, redo=True)
        (self.root / ".otra-vieja").mkdir()
        with self.assertRaisesRegex(SystemExit, "intento anterior"):
            apertura.check_folder(self.root / "otra")

    def test_a_refused_folder_stops_before_anything_is_rendered(self):
        self.out.mkdir()
        (self.out / "ajeno.txt").touch()
        with mock.patch.object(apertura.subprocess, "run") as run, mock.patch.object(sonido, "check_outside_repo"), \
                self.assertRaisesRegex(SystemExit, "ajeno.txt"):
            apertura.make(self.root, self.out, redo=True)
        run.assert_not_called()

    def test_doing_it_needs_a_folder(self):
        said = io.StringIO()
        with contextlib.redirect_stderr(said), self.assertRaises(SystemExit):
            apertura.main(["hacer"])
        self.assertIn("necesita --salida", said.getvalue())


try:
    import numpy as np
    import scipy  # noqa: F401
except ImportError:
    np = None


@unittest.skipUnless(np, "sin numpy y scipy")
class Render(unittest.TestCase):
    def test_what_rings_after_the_blow_is_gone_before_the_scream(self):
        """Con instrumentos de mentira que no se apagan nunca: el silencio lo hace el montaje, no la suerte."""
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(eco, "voice_bus", side_effect=lambda *a: np.full((apertura.FRAMES, 2), 0.1)), \
                mock.patch.object(eco, "hit_buses", side_effect=lambda *a: ([np.full((apertura.FRAMES, 2), 0.1)] * 2, None)), \
                mock.patch.object(eco, "wet", side_effect=lambda x, hall: x):
            apertura.render(Path(folder), Path(folder), "anda", None)
            _, x = sonido.load(Path(folder) / "anda.f64.wav")
        self.assertEqual(len(x), 1756800)
        quiet = x[round(16.0 * 48000):round(21.5 * 48000)]
        self.assertEqual(float(np.abs(quiet).max()), 0.0)
        self.assertGreater(float(np.abs(x[round(15.2 * 48000)]).max()), 0.01)
        self.assertGreater(float(np.abs(x[round(21.6 * 48000)]).max()), 0.01)


FONTS = [p for p in (eco.FONT, Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")) if p.is_file()]
BANK_PATHS = {"bombo": ["vcsl/b.wav"], "maza": ["vsco2/m.wav"]}


GENUINE = (arreglos.ffmpeg, sonido.loudness)        # solo lo de verdad se recuerda: lo que un test ha doblado se llama siempre


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, args)], check=True)


def noise_of(rng, size):
    """Ruido estéreo con los dos canales parecidos: al sumar a mono no se pierde nada."""
    x = rng.standard_normal((size, 2))
    x[:, 1] = 0.9 * x[:, 0] + 0.1 * x[:, 1]
    return x


def fake_render(folder, hole=()):
    """La música de mentira que deja el contenedor: ruido, a cero donde tiene que estarlo y con sus entradas suaves."""
    from scipy.io import wavfile
    t = np.arange(apertura.FRAMES) / apertura.RATE
    gate = np.interp(t, [apertura.FIRST_AT - 1e-3, apertura.FIRST_AT + 0.02, 15.5, 15.92, 21.5, 21.52, 36.3, 36.55], [0, 1, 1, 0, 0, 1, 1, 0])
    if hole:
        gate[(t >= hole[0]) & (t < hole[1])] = 0
    for i, name in enumerate(apertura.SAMPLES):
        noise = noise_of(np.random.default_rng(i), apertura.FRAMES)
        wavfile.write(folder / f"{name}.f64.wav", apertura.RATE, 0.05 * noise * gate[:, None])


@unittest.skipUnless(np and shutil.which("ffmpeg") and FONTS, "sin numpy, scipy, ffmpeg o letra")
class Make(unittest.TestCase):
    """`make` de punta a punta: ffmpeg de verdad, vídeo pequeño y, en lugar del contenedor, una música de ruido."""

    @classmethod
    def setUpClass(cls):
        from scipy.io import wavfile
        cls.root = Path(tempfile.mkdtemp())
        cls.addClassCleanup(shutil.rmtree, cls.root)
        voice, storm, pictures, cls.music = (cls.root / n for n in ("voz", "tormenta", "dibujos", "musica"))
        for folder in (voice, storm, pictures, cls.music, cls.root / "base"):
            folder.mkdir()
        rng = np.random.default_rng(7)
        for number, (start, end) in tiempos.VOICE.items():
            noise = noise_of(rng, round((end - start - 0.1) * apertura.RATE))
            noise *= np.clip(np.minimum(np.arange(len(noise)), np.arange(len(noise))[::-1]) / 2400, 0, 1)[:, None]
            wavfile.write(cls.root / "v.wav", apertura.RATE, 0.1 * noise)
            ffmpeg("-i", cls.root / "v.wav", "-c:a", "pcm_s24le", voice / f"{number:02d}.wav")
        (voice / "SHA256SUMS").write_text("".join(f"{procedencia.file_hash(p)}  {p.name}\n" for p in sorted(voice.glob("0*.wav"))))
        ffmpeg("-f", "lavfi", "-i", f"anoisesrc=r=48000:a=0.004:d={tiempos.SECONDS}:s=3", "-af", f"atrim=end_sample={apertura.FRAMES}",
               "-ac", 2, "-c:a", "pcm_s24le", storm / "tormenta.wav")
        cls.storm, cls.voice, cls.pictures = storm / "tormenta.wav", voice, pictures
        cls.card_of_storm()
        for name in apertura.PICTURE.values():
            ffmpeg("-f", "lavfi", "-i", "color=c=gray:s=64x36", "-frames:v", 1, pictures / name)
        fake_render(cls.music)
        cls.out, cls.image, cls.memo = cls.root / "salida", cls.root / "imagen.mp4", {}
        real_picture = apertura.picture

        def keep(paths, folder, out):
            real_picture(paths, folder, out)
            shutil.copy(out, cls.image)
        cls.out.mkdir()
        (cls.out / "1-anda.mp4").write_text("viejo")
        with cls.doubles(picture=keep):
            cls.card = apertura.make(cls.root / "base", cls.out, voice, cls.storm, pictures, redo=True)
        cls.first_render = cls.renders[0][:cls.renders[0].index(sonido.IMAGE)]

    @classmethod
    def card_of_storm(cls, stamp=None, sources=("viento-ulula", "soplido-grave")):
        piece = {"sha256": stamp or procedencia.file_hash(cls.storm), "fuentes": list(sources), "composicion": "propia"}
        (cls.storm.parent / "fuentes.json").write_text(json.dumps({"piezas": {"tormenta": piece}}))

    @classmethod
    def once(cls, key, work, out=None):
        """Lo ya calculado con las mismas entradas no se repite: casi todos los tests montan lo mismo hasta el paso que prueban."""
        if key not in cls.memo:
            result = work()
            if out:
                cls.memo[key] = cls.root / f"memo-{len(cls.memo)}-{threading.get_ident()}"
                shutil.copy(out, cls.memo[key])
            else:
                cls.memo[key] = result
        elif out:
            shutil.copy(cls.memo[key], out)
        return None if out else cls.memo[key]

    @classmethod
    @contextlib.contextmanager
    def doubles(cls, during=None, render=None, used=BANK_PATHS, picture=None, found=()):
        """El contenedor deja la música de mentira; `during()` es lo que pasa fuera mientras dura.

        ffmpeg, los medidores y la búsqueda de defectos son los de verdad, recordados por lo que les entra."""
        cls.renders = []
        real, ffmpeg_of, loudness_of, defects_of = subprocess.run, arreglos.ffmpeg, sonido.loudness, defectos.defect_problems

        def run(order, *args, **kw):
            if order[0] != "podman":
                return real(order, *args, **kw)
            cls.renders.append(order)
            work = Path(order[order.index("--trabajo") + 1])
            for name in apertura.SAMPLES:
                shutil.copy((render or cls.music) / f"{name}.f64.wav", work)
            (work / "medidas.json").write_text(json.dumps({name: {"muestras_de_banco": used} for name in apertura.SAMPLES}))
            if during:
                during()

        def mixed(*args):
            words = [str(a) for a in args]
            key = tuple(procedencia.file_hash(a) if i and words[i - 1] == "-i" else a for i, a in enumerate(words[:-1]))
            if ffmpeg_of is not GENUINE[0]:
                return ffmpeg_of(*args)
            cls.once((*key, Path(words[-1]).name), lambda: ffmpeg_of(*args), out=words[-1])

        def loud(path):
            if loudness_of is not GENUINE[1]:
                return loudness_of(path)
            return dict(cls.once(("lufs", procedencia.file_hash(path)), lambda: loudness_of(path)))

        def defects(path, piece, raw, levels):
            return cls.once(("defectos", hashlib.sha256(raw).hexdigest(), json.dumps(piece)), lambda: defects_of(path, piece, raw, levels))
        with mock.patch.object(apertura.subprocess, "run", run), mock.patch.object(apertura, "problems", return_value=list(found)), \
                mock.patch.object(apertura, "picture", picture or (lambda paths, folder, out: shutil.copy(cls.image, out))), \
                mock.patch.object(arreglos, "ffmpeg", mixed), mock.patch.object(sonido, "loudness", loud), \
                mock.patch.object(defectos, "defect_problems", defects), mock.patch.object(apertura, "VIDEO_SIZE", (320, 180)), \
                mock.patch.object(apertura, "FPS", 5), mock.patch.object(eco, "FONT", FONTS[0]):
            yield

    def setUp(self):
        self.there = self.root / "otra"
        self.addCleanup(shutil.rmtree, self.there, True)

    def make(self, out=None, storm=True, base=None, redo=False, **kw):
        with self.doubles(**kw):
            return apertura.make(base or self.root / "base", out or self.there, self.voice, self.storm if storm else None, self.pictures, redo)

    def refused(self, why, **kw):
        with self.assertRaisesRegex(SystemExit, why):
            self.make(**kw)
        self.assertFalse(self.there.exists())

    def test_it_leaves_the_two_videos_and_their_tracks_with_redo_over_what_was_there(self):
        self.assertEqual({str(p.relative_to(self.out)) for p in self.out.rglob("*")}, apertura.outputs())
        self.assertNotEqual((self.out / "1-anda.mp4").read_bytes(), b"viejo")
        self.assertEqual(list((self.root / "base" / "trabajo").iterdir()), [])
        self.assertIn("--network none", " ".join(self.first_render))
        for name, sample in self.card["candidatas"].items():
            self.assertEqual(sorted(sample["parrafos"]), [1, 2, 3, 4])
            self.assertLessEqual(max(sample["mezcla"]["pico"], sample["mezcla"]["pico_mp4"]), apertura.MIX_PEAK)
            for number, got in sample["parrafos"].items():
                self.assertGreaterEqual(got["debajo_lu"], apertura.VOICE_OVER_LU, (name, number))
                self.assertGreaterEqual(got["debajo_1_4khz_lu"], apertura.VOICE_OVER_PRESENCE_LU, (name, number))
            self.assertGreater(sample["parrafos"][1]["fondo_lufs"], sample["parrafos"][1]["musica_lufs"] + 10)      # el fondo lleva la tormenta
        under = [s["parrafos"][n]["voz_lufs"] - s["parrafos"][n]["musica_lufs"] for s in self.card["candidatas"].values() for n in apertura.SCORED]
        self.assertAlmostEqual(sum(under) / len(under), 15, delta=1)

    def test_the_card_names_what_each_wav_carries(self):
        card = json.loads((self.out / "pistas/fuentes.json").read_text())
        for name in apertura.SAMPLES:
            self.assertEqual(card["piezas"][f"musica-{name}"]["fuentes"], ["vcsl", "vsco2"])
            self.assertEqual(card["piezas"][f"mezcla-{name}"]["fuentes"], ["vcsl", "vsco2", "viento-ulula", "soplido-grave"])
        self.assertEqual(sorted(card["licencias"]), sorted(["vcsl", "vsco2", "viento-ulula", "soplido-grave"]))
        self.assertEqual(card["creditos"], procedencia.credits(card["licencias"], procedencia.load()))

    def test_without_a_storm_only_the_banks_are_named_and_the_old_one_needs_redo(self):
        with contextlib.redirect_stderr(io.StringIO()) as said:
            self.make(storm=False)
        self.assertIn("sin --tormenta", said.getvalue())
        card = json.loads((self.there / "pistas/fuentes.json").read_text())
        self.assertEqual(sorted(card["licencias"]), ["vcsl", "vsco2"])
        with self.assertRaisesRegex(SystemExit, "--rehacer"):
            self.make(storm=False)
        self.assertEqual(self.renders, [])

    def test_a_loud_storm_covers_paragraph_1_and_leaves_nothing(self):
        with mock.patch.object(apertura, "STORM_DB", 30.0):
            self.refused("párrafo 1: la voz queda .* en todo y tienen que ser 10 o más")

    def test_each_floor_under_the_voice_is_its_own(self):
        for bed, why in (((-30.0, -24.0), "párrafo 1: la voz queda 4 LU .*de 1 a 4 kHz y tienen que ser 8"),
                         ((-25.0, -40.0), "la voz queda 9 LU .*en todo y tienen que ser 10")):
            def fake(wav, spans, work, band="", bed=bed, real=apertura.level):
                if len(spans) > 1:          # lo que fija el nivel de la música se mide de verdad
                    return real(wav, spans, work, band)
                return bed[bool(band)] if wav.name.startswith("fondo") else -20.0 if band else -16.0
            with self.subTest(why), mock.patch.object(apertura, "level", fake):
                self.refused(why)

    def test_a_foreign_file_that_arrives_during_the_render_survives(self):
        self.there.mkdir()
        with self.assertRaisesRegex(SystemExit, r"no son de apertura.py \(ajeno.txt\)"):
            self.make(redo=True, during=lambda: (self.there / "ajeno.txt").write_bytes(b"ajeno"))
        self.assertEqual({p.name: p.read_bytes() for p in self.there.iterdir()}, {"ajeno.txt": b"ajeno"})

    def test_a_peak_over_the_top_leaves_nothing(self):
        real = sonido.loudness

        def high(path):
            return {**real(path), "pico": -1.0} if path.suffix == ".mp4" else real(path)
        with mock.patch.object(sonido, "loudness", high):
            self.refused("mezcla-anda.wav: el pico, .* pasa de -2.0")

    def test_noise_where_the_scream_goes_leaves_nothing(self):
        def top(wav, start, end):
            return 1
        with mock.patch.object(apertura, "top_between", top):
            self.refused("musica-anda.wav: el sitio del grito no está a cero")

    def test_a_hole_in_the_music_is_found_by_the_defect_check(self):
        folder = self.root / "hueco"
        folder.mkdir(exist_ok=True)
        fake_render(folder, hole=(25.0, 25.5))
        self.refused("musica-anda.wav: .*la onda se queda quieta", render=folder)

    def test_a_wav_of_another_length_leaves_nothing(self):
        real = arreglos.ffmpeg

        def short(*args):
            if Path(args[-1]).name == "musica-anda.wav":
                pcm(Path(args[-1]), 1.0)
            else:
                real(*args)
        with mock.patch.object(arreglos, "ffmpeg", short):
            self.refused("musica-anda.wav: 48000 muestras y tienen que ser 1756800")

    def test_what_is_missing_stops_before_rendering(self):
        for why, kw, patches in (("No se puede tocar.*\n- faltan golpes de «bombo»", {"found": ["faltan golpes de «bombo»"]}, {}),
                                 ("falta la letra", {}, {"FONT": self.root / "no-hay.ttf"})):
            with self.subTest(why), self.doubles(**kw), mock.patch.object(eco, "FONT", patches.get("FONT", FONTS[0])), \
                    self.assertRaisesRegex(SystemExit, why):
                apertura.make(self.root / "base", self.there, self.voice, self.storm, self.pictures)
            self.assertEqual(self.renders, [])
            self.assertFalse(self.there.exists())

    def test_a_storm_of_another_length_or_without_its_own_card_stops_before_rendering(self):
        card = self.storm.parent / "fuentes.json"
        self.addCleanup(self.card_of_storm)
        short = self.root / "corta"
        short.mkdir(exist_ok=True)
        pcm(short / "tormenta.wav", 1.0)
        with self.doubles(), self.assertRaisesRegex(SystemExit, "tienen que ser 1756800"):
            apertura.make(self.root / "base", self.there, self.voice, short / "tormenta.wav", self.pictures)
        for why, spoil in (("la huella de .* no es la de tormenta.wav", lambda: self.card_of_storm("0" * 64)),
                           ("no están en el catálogo: inventada", lambda: self.card_of_storm(sources=("inventada",))),
                           ("no dice qué grabaciones", lambda: self.card_of_storm(sources=())),
                           ("no se puede leer como ficha", lambda: card.write_text("[]")),
                           ("falta .*fuentes.json: sin él no se sabe", card.unlink)):
            spoil()
            with self.subTest(why):
                self.refused(why)
                self.assertEqual(self.renders, [])

    def test_a_bank_out_of_the_catalogue_or_none_at_all_leaves_nothing(self):
        for used, why in (({"bombo": ["otro/b.wav"]}, "procedencia:\n- «otro» no está en el catálogo"), ({}, "no se sabe qué muestras de banco")):
            with self.subTest(why):
                self.refused(why, used=used)

    def test_a_card_that_does_not_pass_the_provenance_check_leaves_nothing(self):
        with mock.patch.object(procedencia, "delivery_problems", return_value=(["ficha rota"], [])):
            self.refused("procedencia:\n- ficha rota")

    def test_a_base_inside_the_repo_is_refused(self):
        repo = self.root / "repo"       # uno de mentira: si la guarda faltara, no se escribe en el de verdad
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        subprocess.run(["git", "init", "-q", str(repo)], check=True, env=env)
        (repo / "base").mkdir(exist_ok=True)
        with mock.patch.object(sonido, "REPO", repo):
            self.refused("--base está dentro del repo", base=repo / "base")
        self.assertEqual((self.renders, list((repo / "base").iterdir())), ([], []))


def missing_for_the_smoke_test():
    """Por qué no se puede tocar de verdad aquí, o None."""
    if not np:
        return "sin numpy y scipy"
    if not shutil.which("podman") or subprocess.run(["podman", "image", "exists", sonido.IMAGE]).returncode:
        return f"sin podman o sin la imagen {sonido.IMAGE}"
    if not (sonido.BASE / "bancos").is_dir() or apertura.problems(sonido.BASE):
        return "sin los bancos"
    return None


class Smoke(unittest.TestCase):
    def test_the_real_instruments_play_both(self):
        why = missing_for_the_smoke_test()
        if why:
            self.skipTest(why)
        here = Path(apertura.__file__).resolve().parent
        with tempfile.TemporaryDirectory() as folder:
            subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{sonido.BASE}:{sonido.BASE}:ro", "-v", f"{folder}:{folder}", "-v",
                            f"{here}:/p:ro", sonido.IMAGE, "python3", "-I", "/p/apertura.py", "dentro", "--base", str(sonido.BASE), "--trabajo", folder],
                           check=True)
            report = json.loads((Path(folder) / "medidas.json").read_text())
            for name in apertura.SAMPLES:
                with self.subTest(name):
                    _, x = sonido.load(Path(folder) / f"{name}.f64.wav")
                    self.assertEqual(len(x), apertura.FRAMES)
                    self.assertEqual(float(np.abs(x[round(16.0 * 48000):round(21.5 * 48000)]).max()), 0.0)
                    for second in (15.2, 25.0, 34.0):
                        self.assertGreater(float(np.abs(x[round(second * 48000):round((second + 1) * 48000)]).max()), 0.01, second)
                    wanted = {what for entry in apertura.entries(name)
                              for what in [apertura.PARTS[v][0] for v in entry["notas"]] + [h[0] for h in entry["golpes"]]}
                    self.assertEqual(set(report[name]["muestras_de_banco"]), wanted)
                    self.assertEqual({p.split("/")[0] for played in report[name]["muestras_de_banco"].values() for p in played}, {"vcsl", "vsco2"})


if __name__ == "__main__":
    unittest.main()
