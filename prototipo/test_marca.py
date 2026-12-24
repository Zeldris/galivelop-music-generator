import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import arreglos
import marca
import sonido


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
                            ({"antes": (("grave", 42, 2.82),)}, r"fuera de do mayor: \[42\]")):
            with self.subTest(change), self.assertRaisesRegex(SystemExit, why):
                marca.check_motifs(self.changed("cierre-6", **change))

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


class Make(unittest.TestCase):
    """`make` de verdad, con podman, ffmpeg y los medidores simulados."""

    def run_make(self, out, level=None, seconds=None, video=None, kind="entrada", over=()):
        self.orders = []
        dura = {name: marca.FORMS[spec["forma"]] for name, spec in marca.MOTIFS.items()}

        def form_of(path):
            return next((f for n, f in dura.items() if Path(path).name.startswith(n)), {"dura": 76.2, "lufs": -14.0})

        def podman(order, **_):
            (Path(order[order.index("--trabajo") + 1]) / "medidas.json").write_text(json.dumps({"piezas": {n: {} for n in marca.family(kind)}}))
        self.gains = []

        def ffmpeg(*args):
            Path(args[-1]).write_text("audio")
            self.orders.append([str(a) for a in args])
            self.gains += [a for a in args if str(a).startswith("volume=")]
        with mock.patch.object(marca, "problems", return_value=[]), mock.patch.object(marca.subprocess, "run", podman), \
                mock.patch.object(arreglos, "ffmpeg", ffmpeg), mock.patch.object(sonido, "check_outside_repo"), \
                mock.patch.object(sonido, "seconds_of", lambda p: seconds or form_of(p)["dura"]), \
                mock.patch.object(sonido, "loudness", lambda p: level or {"lufs": form_of(p)["lufs"], "pico": -4.0, "lra": 1.0}):
            return marca.make(kind, out.parent / "base", "ambiente", out, video, over)

    def folder(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        return Path(folder.name) / "sale"

    def test_each_one_leaves_mix_motif_and_background_with_the_same_gain(self):
        out = self.folder()
        card = self.run_make(out)
        self.assertEqual(sorted(p.name for p in out.iterdir()),
                         sorted(["fuentes.json", *(f"{n}{k}.wav" for n in marca.family("entrada") for k in ("", "-motivo", "-fondo"))]))
        self.assertEqual(len(self.gains), 9)
        self.assertEqual(len(set(self.gains)), 1)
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

    def test_a_missing_video_stops_before_anything(self):
        out = self.folder()
        with self.assertRaisesRegex(SystemExit, "falta el vídeo"):
            self.run_make(out, video=out / "no.mp4")
        self.assertFalse(out.exists())

    def test_it_does_not_write_inside_the_repo(self):
        with self.assertRaisesRegex(SystemExit, "está dentro del repo"):
            marca.make("entrada", "base", "ambiente", Path(marca.__file__).resolve().parent / "salida-que-no-debe-existir")


if __name__ == "__main__":
    unittest.main()
