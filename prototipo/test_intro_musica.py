import copy
import importlib.util
import json
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))     # para correrlo también desde la raíz
import intro_musica as intro  # noqa: E402
import marca  # noqa: E402
import sonido  # noqa: E402

ORCHESTRA, PIANO = "1-orquesta", "2-piano"


def changed(name, voice, notes=None, **more):
    """La candidata con esa voz cambiada: `notes` es una función sobre sus notas."""
    music = copy.deepcopy(intro.CANDIDATES[name])
    part = music["voces"][voice]
    if notes:
        part["notas"] = notes(part["notas"])
    part.update(more)
    return music


class Music(unittest.TestCase):
    def refused(self, why, name, music):
        with self.subTest(why), self.assertRaisesRegex(ValueError, why):
            intro.check_music(name, music)

    def test_both_candidates_are_playable_as_written(self):
        self.assertEqual(sorted(intro.CANDIDATES), [ORCHESTRA, PIANO])
        for name, music in intro.CANDIDATES.items():
            with self.subTest(name):
                intro.check_music(name, music)
                self.assertEqual({p["grupo"] for p in music["voces"].values()}, set(intro.GROUPS[name]), "un grupo sin voz")

    def test_the_length_is_that_of_the_video_to_the_sample(self):
        self.assertEqual(intro.SIZE, 1078000)
        self.assertEqual(intro.SIZE * intro.FPS, intro.FRAMES * 48000)

    def test_one_rising_note_per_letter_on_its_mark(self):
        self.assertEqual([at for _, at in intro.LETTERS], [7.81, 8.37, 8.93, 9.68, 10.03, 10.57, 11.11, 11.63, 12.13])
        self.assertEqual("".join(k for k, _ in intro.LETTERS), "GALIVELOP")
        self.refused(r"la letra I \(9.68 s\)", ORCHESTRA, changed(ORCHESTRA, "arpa", lambda ns: [n for n in ns if n[1] != 9.68]))
        self.refused("la línea de las letras tiene que subir", PIANO, changed(PIANO, "piano", lambda ns: [(60, *n[1:]) if n[1] == 12.13 else n for n in ns]))

    def test_the_motif_is_the_one_of_the_brand_and_lands_with_the_light(self):
        self.assertEqual([n for n, _ in intro.MOTIF], [67, 72, 71, 76])
        self.assertEqual([n for n, _ in intro.MOTIF], [n for n, _ in marca.MOTIFS["entrada-1"]["motivo"]])
        self.assertEqual(intro.MOTIF[-1][1], intro.LIGHT)
        self.assertTrue(12.5 <= intro.MOTIF[0][1] and 14.17 <= intro.LIGHT <= 14.5)
        for name, voice in intro.LETTER_VOICE.items():
            self.refused("el motivo", name, changed(name, voice, lambda ns: [(77, *n[1:]) if n[1] == intro.LIGHT else n for n in ns]))
            self.refused("el motivo", name, changed(name, voice, lambda ns: ns + [(74, 13.4, .3, 60)]))

    def test_the_key_the_gap_and_the_end(self):
        self.refused("se sale de do mayor", ORCHESTRA, changed(ORCHESTRA, "arpa acordes", lambda ns: ns + [(63, 2.0, .5, 50)]))
        self.refused("se sale de do mayor", PIANO, changed(PIANO, "piano izquierda", lambda ns: ns + [(66, 17.0, .5, 50)]))
        self.refused("cae en el hueco", PIANO, changed(PIANO, "piano", lambda ns: ns + [(64, 6.9, .4, 40)]))
        self.refused("fuera de margen", PIANO, changed(PIANO, "piano lejano", lambda ns: [(76, 20.95, 3.0, 58)]))
        self.refused("una sola nota, lejana", PIANO, changed(PIANO, "piano lejano", lambda ns: ns + [(64, 21.2, .5, 50)]))
        self.refused("una sola nota, lejana", ORCHESTRA, changed(ORCHESTRA, "trompa lejana", lejos=0.0))
        self.refused("una sola nota, lejana", ORCHESTRA, changed(ORCHESTRA, "trompa lejana", lambda ns: []))

    def test_every_instrument_stays_in_its_register_and_bows_play_one_line(self):
        self.refused("registro de «chelos llenos»", ORCHESTRA, changed(ORCHESTRA, "chelos melodía", lambda ns: ns + [(79, 14.9, .1, 60)]))
        self.refused("registro de «piano»", PIANO, changed(PIANO, "piano", lambda ns: ns + [(96, 2.0, .5, 60)]))
        self.refused("pisa a la de", ORCHESTRA, changed(ORCHESTRA, "trompa 1", lambda ns: ns + [(60, 16.0, .5, 60)]))

    def test_only_recorded_strings_horns_harp_and_piano(self):
        with intro.instruments():
            for instrument in intro.PLAYS:
                spec = sonido.INSTRUMENTS[instrument]
                self.assertRegex(f"{spec['banco']}/{spec['carpeta']}", "^(vsco2/(Strings|Brass/F Horn)/|vcsl/Chordophones/|salamander/)")
        self.assertNotIn("trompas", sonido.INSTRUMENTS, "los instrumentos de aquí no se quedan en la tabla de `sonido.py`")
        self.refused("ni percusión", PIANO, changed(PIANO, "arpa", instrumento="marimba"))

    def test_the_candidates_are_not_the_same_music(self):
        def tune(name):
            music = intro.CANDIDATES[name]
            lead = {at: n for n, at, *_ in music["voces"][intro.LETTER_VOICE[name]]["notas"]}
            low = {}
            for part in music["voces"].values():
                for n, at, *_ in part["notas"]:
                    low[at] = min(n, low.get(at, 127))
            return [lead[at] for _, at in intro.LETTERS], [low[at] % 12 for at in (*intro.AT, *intro.M)]
        (line_a, bass_a), (line_b, bass_b) = tune(ORCHESTRA), tune(PIANO)
        self.assertNotEqual(line_a, line_b)
        self.assertGreaterEqual(sum(a != b for a, b in zip(bass_a, bass_b)), 6)

    def test_the_marks_are_played_exactly_and_the_rest_by_hand(self):
        for name, music in intro.CANDIDATES.items():
            part = music["voces"][intro.LETTER_VOICE[name]]
            begins = [b for _, _, b, _ in intro.perform("x", part)]
            for at in (*intro.AT, *intro.M):
                self.assertIn(at, begins)
        written = intro.CANDIDATES[PIANO]["voces"]["piano izquierda"]
        moved = [abs(b - n[1]) for (_, _, b, _), n in zip(intro.perform("x", written), sorted(written["notas"], key=lambda n: (n[1], n[0])), strict=True)]
        self.assertTrue(0 < max(moved) <= 0.0141, max(moved))

    def test_measures_out_of_the_request_are_refused(self):
        good = {"muestras": intro.SIZE, "desvio_ms": {"G 7.81": 14, "A 8.37": -15}, "subida_db": {"G 7.81": intro.MIN_RISE_DB}, "hueco_bajo_letras_db": 20.0}
        intro.check_measured("x", good)
        for change, why in (({"muestras": intro.SIZE - 1}, "muestras"), ({"desvio_ms": {"G 7.81": 16}}, "fuera de su marca"),
                            ({"subida_db": {"G 7.81": intro.MIN_RISE_DB - 0.1}}, "sin un ataque claro"), ({"hueco_bajo_letras_db": 10.0}, "hueco")):
            with self.subTest(why), self.assertRaisesRegex(SystemExit, why):
                intro.check_measured("x", {**good, **change})


class Folder(unittest.TestCase):
    def podman(self, render):
        """Un `subprocess.run` que en vez de la imagen llama a `render(carpeta de trabajo)`; lo demás (git) corre de verdad."""
        run = intro.subprocess.run
        return lambda order, **more: render(Path(order[order.index("--trabajo") + 1])) if order[0] == "podman" else run(order, **more)

    def test_a_folder_with_other_things_is_never_replaced(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "musica"
            self.assertEqual(intro.check_folder(out), out.resolve())
            (out / "pistas").mkdir(parents=True)
            (out / f"{PIANO}.wav").write_bytes(b"x")
            with self.assertRaisesRegex(SystemExit, "con --rehacer"):
                intro.check_folder(out)
            intro.check_folder(out, redo=True)
            for strange in (out / "agua.wav", out / "pistas" / "agua.wav"):
                strange.write_bytes(b"x")
                with self.subTest(strange), self.assertRaisesRegex(SystemExit, "no son de intro_musica.py: (pistas/)?agua.wav"):
                    intro.check_folder(out, redo=True)
                strange.unlink()

    def test_the_right_names_with_other_contents_are_not_ours(self):
        def folder_wav(out):
            (out / f"{ORCHESTRA}.wav").mkdir()
            (out / f"{ORCHESTRA}.wav" / "ajeno.txt").write_text("x")

        def folder_stem(out):
            (out / "pistas" / f"{PIANO}-arpa.wav").mkdir(parents=True)
        cases = {"pistas": lambda out: (out / "pistas").write_text("x"), f"{ORCHESTRA}.wav": folder_wav, f"pistas/{PIANO}-arpa.wav": folder_stem}
        for i, text in enumerate(('{"candidatas": {"otra": {}}}', '{"notas": 1}', "[1]", "no es json")):
            cases[f"medidas.json#{i}"] = lambda out, text=text: (out / "medidas.json").write_text(text)
        for name, put in cases.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                put(Path(folder))
                with self.assertRaisesRegex(SystemExit, f"no son de intro_musica.py: {name.split('#')[0]}$"):
                    intro.check_folder(folder, redo=True)
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "medidas.json").write_text(json.dumps({"candidatas": {ORCHESTRA: {}, PIANO: {}}}))
            intro.check_folder(folder, redo=True)

    def test_the_copy_of_a_swap_cut_short_stops_it_before_the_render(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "musica"
            old = Path(folder) / ".musica-vieja"
            old.mkdir()
            with mock.patch.object(intro, "problems", return_value=[]), mock.patch.object(intro.subprocess, "run", self.podman(lambda work: self.fail("ha renderizado"))), \
                    self.assertRaisesRegex(SystemExit, "copia de un intento anterior en .*musica-vieja"):
                intro.make(folder, out)
            self.assertTrue(old.is_dir())

    def test_what_arrives_during_the_render_is_not_deleted(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "musica"
            out.mkdir()
            (out / f"{PIANO}.wav").write_bytes(b"x")

            def render(work):
                (work / "medidas.json").write_text(json.dumps({"dudosas": [], ORCHESTRA: {}, PIANO: {}}))
                (out / "ajeno.wav").write_text("de otra persona")
            with mock.patch.object(intro, "problems", return_value=[]), mock.patch.object(intro.subprocess, "run", self.podman(render)), \
                    mock.patch.object(intro, "check_measured"), mock.patch.object(intro.sonido, "loudness", return_value={"lufs": intro.LUFS, "pico": -6.0}), \
                    mock.patch.object(intro.gorhorn, "write24", lambda source, wav, gain: wav.write_bytes(b"x")), \
                    mock.patch.object(intro, "frames_of", return_value=(intro.SIZE, intro.RATE, 2, 24)), \
                    self.assertRaisesRegex(SystemExit, "no son de intro_musica.py: ajeno.wav"):
                intro.make(folder, out, redo=True)
            self.assertEqual((out / "ajeno.wav").read_text(), "de otra persona")
            self.assertEqual((out / f"{PIANO}.wav").read_bytes(), b"x")

    def test_the_audio_never_goes_inside_the_repo(self):
        with self.assertRaisesRegex(SystemExit, "dentro del repo"):
            intro.check_folder(Path(__file__).resolve().parent / "salida")

    def test_the_format_is_read_from_the_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "a.wav"
            with wave.open(str(path), "wb") as f:
                f.setnchannels(2)
                f.setsampwidth(3)
                f.setframerate(48000)
                f.writeframes(bytes(6 * 100))
            self.assertEqual(intro.frames_of(path), (100, 48000, 2, 24))


@unittest.skipUnless(importlib.util.find_spec("numpy") and importlib.util.find_spec("scipy"), "sin numpy y scipy")
class Signal(unittest.TestCase):
    """Con señales inventadas: los bancos no están en el CI."""

    def tone(self, hz, db=-20.0):
        import numpy as np
        wave_ = 10 ** (db / 20) * np.sin(2 * np.pi * hz * np.arange(intro.SIZE) / intro.RATE)
        return np.tile(wave_[:, None], 2)

    def test_the_veil_closes_after_the_white_opens_by_six_and_touches_nothing_else(self):
        import numpy as np
        x = self.tone(3000)
        got = intro.veiled(x)
        self.assertGreater(intro.level(x, 4.1, 4.4) - intro.level(got, 4.1, 4.4), 12)
        self.assertLess(intro.level(got, 4.2, 4.4), intro.level(got, 5.2, 5.4))
        self.assertAlmostEqual(intro.level(got, 5.98, 6.2), intro.level(x, 5.98, 6.2), delta=0.5)
        for a, b in ((0, 3.8), (6.1, intro.SECONDS)):
            np.testing.assert_allclose(got[round(a * intro.RATE):round(b * intro.RATE)], x[round(a * intro.RATE):round(b * intro.RATE)])
        low = self.tone(110)
        self.assertAlmostEqual(intro.level(intro.veiled(low), 4.1, 4.4), intro.level(low, 4.1, 4.4), delta=1.0)

    def test_the_stems_have_the_exact_length_and_die_with_the_video(self):
        import numpy as np
        dry = {"a": self.tone(220), "b": self.tone(3000)}
        silent = {k: np.zeros_like(x) for k, x in dry.items()}
        stems = intro.assemble(dry, silent, intro.hall(0.5), -10)
        mix = sum(stems.values())
        self.assertEqual(mix.shape, (intro.SIZE, 2))
        self.assertLess(np.abs(mix[-1]).max(), 1e-6)
        self.assertLess(intro.level(mix, intro.SECONDS - 0.02, intro.SECONDS), intro.level(mix, 21, 21.4) - 40)

    def struck(self, floor, without=(), late=()):
        """Un golpe de ruido en cada marca, sobre `floor`: los de `without` no suenan y los de `late` llegan 30 ms tarde."""
        import numpy as np
        rng = np.random.default_rng(1)
        burst = rng.standard_normal((intro.RATE // 3, 2)) * np.exp(-np.arange(intro.RATE // 3) / intro.RATE * 12)[:, None] * 0.2
        out = floor.copy()
        for at in (*intro.AT, *intro.M):
            if at not in without:
                begin = round((at + (0.03 if at in late else 0)) * intro.RATE)
                out[begin:begin + len(burst)] += burst
        return out

    def test_the_attacks_are_measured_where_they_sound(self):
        mix = self.struck(self.tone(147, -50), late=(9.68,))
        got = intro.measure(mix, mix.mean(1))
        self.assertEqual({k for k, ms in got["desvio_ms"].items() if abs(ms) > 15}, {"I 9.68"})
        self.assertAlmostEqual(got["desvio_ms"]["I 9.68"], 30, delta=3)
        with self.assertRaisesRegex(SystemExit, "fuera de su marca.*I 9.68"):
            intro.check_measured("x", got)

    def test_a_missing_attack_is_refused_for_that_even_if_noise_or_other_voices_cover_it(self):
        import numpy as np
        for seed in range(12):
            noise = np.random.default_rng(seed + 10).standard_normal((intro.SIZE, 2)) * 0.02
            whole, lead = self.struck(noise), self.struck(noise, without=(9.68,))
            with self.subTest(seed):
                with self.assertRaisesRegex(SystemExit, "sin un ataque claro en su marca; [^{]*{'I 9.68': [0-9.]+}"):
                    intro.check_measured("x", intro.measure(whole, lead.mean(1)))
        self.assertGreater(min(intro.measure(whole, whole.mean(1))["subida_db"].values()), intro.MIN_RISE_DB)

    def test_the_measures_show_the_whole_gap(self):
        x = self.tone(220)
        self.assertLess({"6.0-6.6", "6.6-7.7"}, set(intro.measure(x, x.mean(1))["tramos_db"]))


if __name__ == "__main__":
    unittest.main()
