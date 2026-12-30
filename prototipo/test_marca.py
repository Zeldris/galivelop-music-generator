import array
import copy
import json
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

import arreglos
import marca
import sonido


def write_wav(path, values, rate=sonido.RATE):
    """WAV mono de 24 bits con esas muestras (en LSB)."""
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(3)
        wav.setframerate(rate)
        wav.writeframes(b"".join(v.to_bytes(3, "little", signed=True) for v in values))


class Motifs(unittest.TestCase):
    def changed(self, name="entrada-1", **change):
        motifs = copy.deepcopy(marca.MOTIFS)
        motifs[name].update(change)
        return motifs

    def test_the_real_ones_pass(self):
        marca.check_motifs()

    def test_each_failure_stops_with_its_reason(self):
        real = marca.MOTIFS["entrada-1"]["motivo"]
        for change, why in (({"motivo": real[-2:]}, "se piden tres o cuatro"),
                            ({"motivo": ((60, 0.3), *real)}, "se piden tres o cuatro"),
                            ({"motivo": (*real[:3], (76, 1.9))}, "la de apoyo"),
                            ({"motivo": (real[1], real[0], *real[2:])}, "en orden"),
                            ({"motivo": (*real[:2], (70, 1.42), real[3])}, r"fuera de do mayor: \[70\]"),
                            ({"debajo": (("grave", 37),)}, r"fuera de do mayor: \[37\]")):
            with self.subTest(change), self.assertRaisesRegex(SystemExit, why):
                marca.check_motifs(self.changed(**change))

    def test_the_same_motif_at_another_height_is_not_another(self):
        lower = tuple((n - 12, at) for n, at in marca.MOTIFS["entrada-1"]["motivo"])
        with self.assertRaisesRegex(SystemExit, "entrada-2 es el mismo motivo que entrada-1"):
            marca.check_motifs(self.changed("entrada-2", motivo=lower))

    def test_a_closing_is_the_chosen_motif_resolved_in_c(self):
        real = marca.MOTIFS["cierre-6"]["motivo"]
        for change, why in (({"motivo": (real[1], *real[1:])}, "en orden|motivo de entrada-1"),
                            ({"motivo": ((69, real[0][1]), *real[1:])}, "empezar con el motivo de entrada-1"),
                            ({"motivo": (*real[:-1], (76, 3.9))}, "resolver en do"),
                            ({"debajo": (("grave", 43), ("acorde", 60))}, "resolver en do"),
                            ({"motivo": (*real[:-1], (72, 4.1))}, "la de apoyo, en 3.9 s"),
                            ({"antes": (("grave", 42, 2.8),)}, r"fuera de do mayor: \[42\]")):
            with self.subTest(change), self.assertRaisesRegex(SystemExit, why):
                marca.check_motifs(self.changed("cierre-6", **change))

    def test_a_closing_goes_on_from_the_entrance(self):
        """Su frase a su mismo pulso, sin nada debajo, entrando más flojo que ella; luego re y do, más anchos y parejos."""
        entrance = [at for _, at in marca.MOTIFS[marca.CHOSEN]["motivo"]]
        steps = [round(b - a, 2) for a, b in zip(entrance, entrance[1:])]
        for name in marca.family("cierre"):
            times = [at for _, at in marca.MOTIFS[name]["motivo"]]
            gaps = [round(b - a, 2) for a, b in zip(times, times[1:])]
            forces = marca.MOTIFS[name]["fuerzas"]
            with self.subTest(name):
                self.assertEqual(gaps[:3], steps)
                self.assertEqual(gaps[3], gaps[4])
                self.assertGreater(gaps[3], steps[-1])
                self.assertEqual(set(marca.perform(name)), {"motivo", "acorde", "grave"})
                land = marca.FORMS[name]["apoyo"]
                self.assertTrue(all(at >= land for voice, notes in marca.perform(name).items() if voice != "motivo" for _, _, at, _ in notes))
                self.assertLess(forces[0], marca.FORCE)
                self.assertLess(forces[0], min(forces[1:]))

    def test_a_closing_silences_at_the_end_what_rubs_against_c(self):
        for name in marca.family("cierre"):
            land = marca.FORMS[name]["apoyo"]
            ringing = {n % 12 for notes in marca.perform(name).values() for n, _, _, stop in notes if stop > land + 0.1}
            with self.subTest(name):
                self.assertEqual(ringing, marca.HOME)

    def test_every_part_has_notes_and_every_note_a_part(self):
        for name, spec in marca.MOTIFS.items():
            with self.subTest(name):
                self.assertEqual(set(marca.perform(name)), {voice for voice, *_ in spec["partes"]})

    def test_the_motif_is_played_as_written(self):
        for name, spec in marca.MOTIFS.items():
            with self.subTest(name):
                self.assertEqual([(n, at) for n, _, at, _ in marca.perform(name)["motivo"]], list(spec["motivo"]))

    def test_in_an_entrance_nothing_sounds_under_the_motif_before_the_last_note_and_all_rings_to_the_end(self):
        form = marca.FORMS["entrada"]
        for name in marca.family("entrada"):
            played = marca.perform(name)
            with self.subTest(name):
                under = [n for voice, notes in played.items() if voice != "motivo" for n in notes]
                self.assertTrue(all(form["apoyo"] <= at <= form["apoyo"] + 0.08 for _, _, at, _ in under))
                self.assertTrue(all(stop > form["dura"] for notes in played.values() for *_, stop in notes))


class Sources(unittest.TestCase):
    def test_a_missing_or_changed_recording_is_told(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(sonido, "missing", return_value=[]):
            (Path(folder) / marca.SOURCES["olas"]["archivo"]).write_bytes(b"otra")
            found = marca.problems("base", folder)
        self.assertEqual(len(found), 2)
        self.assertRegex(found[0], "«olas» no es la apuntada")
        self.assertRegex(found[1], "falta la grabación «gaviota».*archive.org")

    def cuts(self, kind):
        with mock.patch.object(arreglos, "ffmpeg") as ffmpeg:
            marca.cut_sources("ambiente", Path("trabajo"), [kind])
        orders = [list(c.args) for c in ffmpeg.call_args_list]
        return {o[-1].stem: (float(o[o.index("-ss") + 1]), float(o[o.index("-t") + 1])) for o in orders}

    def test_the_wave_of_the_entrance_is_the_one_that_falls_in_the_closing(self):
        crests = []
        for kind in ("entrada", "cierre-6"):
            start, seconds = self.cuts(kind)[f"{kind}-olas"]
            self.assertAlmostEqual(seconds, marca.FORMS[kind]["dura"] + 1)
            crests.append(start + 1 + marca.FORMS[kind]["ola"])                 # el segundo de más se quita al filtrar
        self.assertAlmostEqual(*crests)

    def test_each_gull_has_its_cut_and_fits(self):
        for kind, form in marca.FORMS.items():
            with self.subTest(kind):
                self.assertEqual(len(self.cuts(kind)), 1 + len(form["gaviotas"]))
                self.assertTrue(all(at + b - a < form["dura"] for a, b, at, *_ in form["gaviotas"]))


class Lighthouse(unittest.TestCase):
    """La entrada de 5 s de P-tdb30k: el sonido de la elegida, con los tiempos de la imagen nueva."""

    def test_it_is_the_chosen_entrance_moved_to_the_new_picture(self):
        old, new = marca.MOTIFS[marca.CHOSEN], marca.MOTIFS["faro-5"]
        self.assertEqual((new["partes"], new["debajo"]), (old["partes"], old["debajo"]))
        self.assertEqual([n for n, _ in new["motivo"]], [n for n, _ in old["motivo"]])
        for (_, a), (_, b) in zip(old["motivo"], new["motivo"]):
            self.assertAlmostEqual(b - a, 1.18)
        before, after = marca.FORMS["entrada"], marca.FORMS["faro"]
        self.assertEqual((after["dura"], after["lufs"]), (5.0, before["lufs"]))
        self.assertTrue(2.83 <= after["apoyo"] <= 3.8)          # con el nombre quieto
        self.assertTrue(3.8 <= after["ola"] <= 5.0)             # y la ola, cuando sube
        # La misma ola de la grabación, y el nivel del mar medido sobre el mismo trozo.
        self.assertAlmostEqual(after["mar"]["desde"] + after["ola"], before["mar"]["desde"] + before["ola"])
        for a, b in zip(before["mar"]["medido"], after["mar"]["medido"]):
            self.assertAlmostEqual(after["mar"]["desde"] + b, before["mar"]["desde"] + a)

    def test_it_is_played_as_the_entrance_and_must_keep_its_notes(self):
        self.assertEqual({v: [n[:2] for n in notes] for v, notes in marca.perform("faro-5").items()},
                         {v: [n[:2] for n in notes] for v, notes in marca.perform(marca.CHOSEN).items()})
        self.assertEqual({end for notes in marca.perform("faro-5").values() for *_, end in notes}, {5.5})
        motifs = copy.deepcopy(marca.MOTIFS)
        motifs["faro-5"]["motivo"] = motifs["faro-5"]["motivo"][1:]
        with self.assertRaisesRegex(SystemExit, "faro-5.*las notas de entrada-1"):
            marca.check_motifs(motifs)


class Make(unittest.TestCase):
    """`make` de verdad, con podman, ffmpeg y los medidores simulados."""

    def run_make(self, out, level=None, seconds=None, video=None, kind="entrada", over=(), redo=False, off=0, raw=None, text="audio"):
        self.orders = []
        dura = {name: marca.FORMS[spec["forma"]] for name, spec in marca.MOTIFS.items()}

        def form_of(path):
            return next((f for n, f in dura.items() if Path(path).name.startswith(n)), {"dura": 76.2, "lufs": -14.0})

        def podman(order, **_):
            (Path(order[order.index("--trabajo") + 1]) / "medidas.json").write_text(json.dumps({"piezas": {n: {} for n in marca.family(kind)}}))

        def ffmpeg(*args):
            path = Path(args[-1])
            if path.suffix == ".wav" and path.parent.name.startswith(".nuevas-"):     # motivo 1 + fondo 2 = mezcla 3, salvo `off`
                value = 1 if path.stem.endswith("-motivo") else 2 + off if path.stem.endswith("-fondo") else 3
                write_wav(path, [value, -value, 100 * value])
            else:
                path.write_text(text)
            self.orders.append([str(a) for a in args])
        with mock.patch.object(marca, "problems", return_value=[]), mock.patch.object(marca.subprocess, "run", podman), \
                mock.patch.object(arreglos, "ffmpeg", ffmpeg), mock.patch.object(sonido, "check_outside_repo"), \
                mock.patch.object(sonido, "seconds_of", lambda p: seconds or form_of(p)["dura"]), \
                mock.patch.object(sonido, "loudness", lambda p: level or {"lufs": (raw or {}).get(Path(p).name, form_of(p)["lufs"]), "pico": -4.0, "lra": 1.0}):
            return marca.make(kind, out.parent / "base", "ambiente", out, video, over, redo)

    def folder(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        return Path(folder.name) / "sale"

    def test_each_one_leaves_mix_motif_and_background_with_the_same_gain(self):
        out = self.folder()
        names = list(marca.family("entrada"))
        # Sin normalizar, cada archivo suena a lo suyo: la ganancia de los tres sale solo de la mezcla.
        raw = {f"{n}-{part}.f32.wav": -25.0 + 2 * i - 5 * j for i, n in enumerate(names) for j, part in enumerate(("mezcla", "motivo", "fondo"))}
        card = self.run_make(out, raw=raw)
        gains = {Path(o[-1]).name: [a for a in o if a.startswith("volume=")] for o in self.orders}
        for name, gain in zip(names, ("7.000", "5.000", "3.000"), strict=True):
            for end in ("", "-motivo", "-fondo"):
                with self.subTest(name + end):
                    self.assertEqual(gains[f"{name}{end}.wav"], [f"volume={gain}dB:precision=double"])
        self.assertEqual(sorted(p.name for p in out.iterdir()),
                         sorted(["fuentes.json", *(f"{n}{k}.wav" for n in marca.family("entrada") for k in ("", "-motivo", "-fondo"))]))
        self.assertEqual(json.loads((out / "fuentes.json").read_text()), json.loads(json.dumps(card)))
        self.assertIn("Alexander Holm", card["creditos"])

    def test_the_closing_goes_on_its_piece_of_picture_and_on_the_end_of_each_film(self):
        out = self.folder()
        films = [out.parent / f"{n}.mp4" for n in ("muestra", "es", "en")]
        for film in films:
            film.write_text("vídeo")
        card = self.run_make(out, kind="cierre", video=films[0], over=films[1:])
        made = {Path(o[-1]).name: o for o in self.orders if o[-1].endswith(".mp4")}
        self.assertEqual(sorted(made), ["cierre-6.mp4", "cierre-8-sobre-en.mp4", "cierre-8-sobre-es.mp4"])
        self.assertEqual(made["cierre-6.mp4"][:2], ["-ss", "3.2"])
        self.assertEqual(made["cierre-8-sobre-es.mp4"][:2], ["-ss", "60.200"])         # los 16 s últimos de 76,2
        self.assertIn("adelay=8000:all=1", " ".join(made["cierre-8-sobre-es.mp4"]))    # y el cierre, los 8 últimos
        self.assertEqual(sorted(card["cierres"]["cierre-8"]["sobre"]), ["en.mp4", "es.mp4"])
        self.assertIsNone(card["creditos"])                                            # sin piano no hay a quien acreditar

    def test_the_card_of_the_entrance_is_not_overwritten_by_the_closing(self):
        out = self.folder()
        self.run_make(out)
        with self.assertRaisesRegex(SystemExit, "no es una ficha de «marca.py hacer cierre»"):
            self.run_make(out, kind="cierre")

    def test_bad_audio_leaves_nothing_new(self):
        for bad, why in (({"level": {"lufs": -18.0, "pico": -0.5, "lra": 1.0}}, "'pico': -0.5"), ({"level": {"lufs": -20.0, "pico": -4.0, "lra": 1.0}}, "'lufs': -20.0"),
                         ({"seconds": 3.25}, "3.25 s")):
            out = self.folder()
            with self.subTest(why), self.assertRaisesRegex(SystemExit, why):
                self.run_make(out, **bad)
            self.assertEqual(list(out.iterdir()), [])

    def test_another_card_is_not_overwritten(self):
        out = self.folder()
        out.mkdir()
        (out / "fuentes.json").write_text('{"muestras": {}}')
        with self.assertRaisesRegex(SystemExit, "no es una ficha de «marca.py hacer entrada»"):
            self.run_make(out)
        self.assertEqual((out / "fuentes.json").read_text(), '{"muestras": {}}')

    def contents(self, folder):
        return {p.name: p.read_bytes() for p in folder.iterdir()}

    def films(self, out):
        films = [out.parent / f"{n}.mp4" for n in ("muestra", "es")]
        for film in films:
            film.write_text("vídeo")
        return {"kind": "cierre", "video": films[0], "over": films[1:]}

    def test_what_is_made_is_not_overwritten_without_redo(self):
        out = self.folder()
        self.run_make(out)
        before = self.contents(out)
        with self.assertRaisesRegex(SystemExit, "ya hay salidas.*--rehacer"):
            self.run_make(out)
        self.assertEqual(self.contents(out), before)
        (out / "fuentes.json").unlink()
        for only in ("entrada-2.wav", "entrada-3-motivo.wav", "entrada-1.mp4"):      # sin ficha, basta una salida
            with self.subTest(only):
                alone = self.folder()
                alone.mkdir()
                (alone / only).write_text("aprobado")
                with self.assertRaisesRegex(SystemExit, "ya hay salidas.*--rehacer"):
                    self.run_make(alone)
                self.assertEqual(self.contents(alone), {only: b"aprobado"})
                self.assertFalse((alone.parent / "base").exists())

    def test_redo_does_not_allow_another_or_unreadable_card(self):
        for text in ('{"muestras": {}}', "esto no es json", '"candidatas_de_entrada"'):
            out = self.folder()
            out.mkdir()
            (out / "fuentes.json").write_text(text)
            for redo in (False, True):
                with self.subTest(text, redo=redo), self.assertRaisesRegex(SystemExit, "no es una ficha de «marca.py hacer entrada»"):
                    self.run_make(out, redo=redo)
            self.assertEqual(self.contents(out), {"fuentes.json": text.encode()})

    def test_redo_leaves_nothing_old_of_the_family_and_touches_nothing_else(self):
        out = self.folder()
        self.run_make(out, **self.films(out))
        self.assertTrue((out / "cierre-6.mp4").exists() and (out / "cierre-8-sobre-es.mp4").exists())
        for other in ("notas.txt", "entrada-1.wav", "cierre-60.wav"):
            (out / other).write_text("ajeno")
        replace, moved = Path.replace, []
        with mock.patch.object(Path, "replace", lambda path, target: moved.append(Path(target)) or replace(path, target)):
            self.run_make(out, kind="cierre", redo=True)
        self.assertEqual(moved[-1], out / "fuentes.json")                              # la ficha, la última
        made = [f"{n}{end}.wav" for n in marca.family("cierre") for end in ("", "-motivo", "-fondo")]
        self.assertEqual(sorted(self.contents(out)), sorted([*made, "fuentes.json", "notas.txt", "entrada-1.wav", "cierre-60.wav"]))
        for other in ("notas.txt", "entrada-1.wav", "cierre-60.wav"):
            self.assertEqual((out / other).read_text(), "ajeno")

    def test_a_failure_while_swapping_leaves_the_old_ones_whole(self):
        replace = Path.replace
        for failing in (3, 11):                                  # apartando las viejas y, ya apartadas las 10, metiendo las nuevas
            out = self.folder()
            self.run_make(out, **self.films(out))
            (out / "notas.txt").write_text("ajeno")
            before, calls = self.contents(out), []

            def broken(path, target):
                calls.append(path)
                if len(calls) == (failing if failing < len(before) else len(before) + 2):
                    raise OSError("disco lleno")
                return replace(path, target)
            with self.subTest(failing), mock.patch.object(Path, "replace", broken), self.assertRaisesRegex(OSError, "disco lleno"):
                self.run_make(out, kind="cierre", redo=True, text="nuevo")
            self.assertEqual(self.contents(out), before)

    def test_the_command_line_passes_redo(self):
        for extra, redo in ((), False), (("--rehacer",), True):
            with self.subTest(redo=redo), mock.patch.object(marca, "make", return_value={"cierres": {}}) as make:
                marca.main(["hacer", "cierre", "--salida", "s", *extra])
            self.assertIs(make.call_args.kwargs["redo"], redo)

    def test_parts_that_do_not_add_up_leave_nothing_new(self):
        out = self.folder()
        with self.assertRaisesRegex(SystemExit, "motivo \\+ fondo no suman la mezcla: se separan 400 LSB"):
            self.run_make(out, off=4)
        self.assertEqual(list(out.iterdir()), [])

    def test_a_missing_video_stops_before_anything(self):
        out = self.folder()
        with self.assertRaisesRegex(SystemExit, "falta el vídeo"):
            self.run_make(out, video=out / "no.mp4")
        self.assertFalse(out.exists())

    def test_it_does_not_write_inside_the_repo(self):
        with self.assertRaisesRegex(SystemExit, "está dentro del repo"):
            marca.make("entrada", "base", "ambiente", Path(marca.__file__).resolve().parent / "salida-que-no-debe-existir")


class Sum(unittest.TestCase):
    def folder(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        return Path(folder.name)

    def parts(self, mix, motif, behind):
        folder = self.folder()
        for end, values in (("", mix), ("-motivo", motif), ("-fondo", behind)):
            write_wav(folder / f"p{end}.wav", values)
        return folder

    def test_three_lsb_are_rounding_and_four_are_not(self):
        marca.check_sum(self.parts([0, 5000, -8388608], [0, 2000, -4000000], [3, 2997, -4388608]), "p")
        for off in (4, -4):
            with self.subTest(off), self.assertRaisesRegex(SystemExit, "se separan 4 LSB"):
                marca.check_sum(self.parts([0, -5000], [0, -2000], [0, -3000 + off]), "p")

    def test_a_part_of_another_length_is_told(self):
        with self.assertRaisesRegex(SystemExit, "no duran lo mismo"):
            marca.check_sum(self.parts([1, 2], [1, 2], [0]), "p")

    def test_it_reads_the_wavs_that_ffmpeg_writes(self):
        folder = self.folder()
        for end, value in (("", "0.5"), ("-motivo", "0.2"), ("-fondo", "0.3")):
            arreglos.ffmpeg("-f", "lavfi", "-i", f"aevalsrc={value}*sin(440*2*PI*t)|-{value}:s=48000:d=0.2", "-c:a", "pcm_s24le", folder / f"p{end}.wav")
        read = marca.samples(folder / "p.wav")
        self.assertEqual((len(read), read[1] // 256), (19200, -4194304))
        marca.check_sum(folder, "p")
        arreglos.ffmpeg("-f", "lavfi", "-i", "aevalsrc=0.1|0.1:s=48000:d=0.2", "-c:a", "pcm_s24le", folder / "p-fondo.wav")
        with self.assertRaisesRegex(SystemExit, "no suman la mezcla"):
            marca.check_sum(folder, "p")


class OnTheEnd(unittest.TestCase):
    """Con ffmpeg de verdad."""

    def test_the_piece_sounds_to_the_end_when_the_audio_of_the_film_is_shorter_than_its_picture(self):
        with tempfile.TemporaryDirectory() as folder:
            film, piece, out = (Path(folder) / n for n in ("film.mp4", "pieza.wav", "sale.mp4"))
            arreglos.ffmpeg("-f", "lavfi", "-i", "color=c=black:s=64x36:r=5:d=20", "-f", "lavfi", "-i", "sine=frequency=220:sample_rate=48000:duration=12",
                            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", film)
            arreglos.ffmpeg("-f", "lavfi", "-i", "sine=frequency=880:sample_rate=48000:duration=8", "-ac", 2, "-c:a", "pcm_s24le", piece)
            marca.on_the_end(film, piece, out)
            self.assertAlmostEqual(sonido.seconds_of(out), 16, delta=0.1)
            heard = subprocess.run(["ffmpeg", "-v", "error", "-ss", "13", "-i", str(out), "-map", "0:a:0", "-ac", "1", "-f", "s16le", "-"],
                                   capture_output=True, check=True).stdout
        tail = array.array("h", heard)
        self.assertGreater(len(tail), 2.9 * sonido.RATE)
        self.assertGreater(max(tail), 1000)


if __name__ == "__main__":
    unittest.main()
