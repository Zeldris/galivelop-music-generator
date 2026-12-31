"""La apertura de Tarkor, sin bancos, voz ni podman: la música escrita, lo que llega de fuera, el montaje y la carpeta que se sustituye."""
import contextlib
import io
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))     # para correrlo también desde la raíz
import apertura  # noqa: E402
import apertura_tiempos as tiempos  # noqa: E402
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


if __name__ == "__main__":
    unittest.main()
