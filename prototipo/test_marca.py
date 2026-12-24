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

    def test_every_part_has_notes_and_every_note_a_part(self):
        for name, spec in marca.MOTIFS.items():
            with self.subTest(name):
                self.assertEqual(set(marca.perform(name)), {voice for voice, *_ in spec["partes"]})

    def test_nothing_under_the_motif_before_the_last_note_and_all_rings_to_the_end(self):
        for name in marca.MOTIFS:
            played = marca.perform(name)
            with self.subTest(name):
                self.assertEqual([(n, at) for n, _, at, _ in played["motivo"]], list(marca.MOTIFS[name]["motivo"]))
                under = [n for voice, notes in played.items() if voice != "motivo" for n in notes]
                self.assertTrue(all(marca.LAND <= at <= marca.LAND + 0.08 for _, _, at, _ in under))
                self.assertTrue(all(stop > marca.LENGTH for notes in played.values() for *_, stop in notes))


class Sources(unittest.TestCase):
    def test_a_missing_or_changed_recording_is_told(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(sonido, "missing", return_value=[]):
            (Path(folder) / marca.SOURCES["olas"]["archivo"]).write_bytes(b"otra")
            found = marca.problems("base", folder)
        self.assertEqual(len(found), 2)
        self.assertRegex(found[0], "«olas» no es la apuntada")
        self.assertRegex(found[1], "falta la grabación «gaviota».*archive.org")

    def test_the_wave_breaks_where_it_is_said(self):
        with mock.patch.object(arreglos, "ffmpeg") as ffmpeg:
            marca.cut_sources("ambiente", Path("trabajo"))
        sea = list(ffmpeg.call_args_list[0].args)
        start = float(sea[sea.index("-ss") + 1])
        self.assertAlmostEqual(marca.SOURCES["olas"]["cresta"] - (start + 1), marca.CREST)      # el segundo de más se quita al filtrar
        self.assertAlmostEqual(float(sea[sea.index("-t") + 1]), marca.LENGTH + 1)


class Make(unittest.TestCase):
    """`make` de verdad, con podman, ffmpeg y los medidores simulados."""

    def run_make(self, out, level=None, seconds=3.2, video=None):
        def podman(order, **_):
            (Path(order[order.index("--trabajo") + 1]) / "medidas.json").write_text(json.dumps({"candidatas": {n: {} for n in marca.MOTIFS}}))
        self.gains = []

        def ffmpeg(*args):
            Path(args[-1]).write_text("audio")
            self.gains += [a for a in args if str(a).startswith("volume=")]
        with mock.patch.object(marca, "problems", return_value=[]), mock.patch.object(marca.subprocess, "run", podman), \
                mock.patch.object(arreglos, "ffmpeg", ffmpeg), mock.patch.object(sonido, "check_outside_repo"), \
                mock.patch.object(sonido, "seconds_of", return_value=seconds), \
                mock.patch.object(sonido, "loudness", return_value=level or {"lufs": -18.0, "pico": -4.0, "lra": 1.0}):
            return marca.make(out.parent / "base", "ambiente", out, video)

    def folder(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        return Path(folder.name) / "sale"

    def test_each_one_leaves_mix_motif_and_background_with_the_same_gain(self):
        out = self.folder()
        card = self.run_make(out)
        self.assertEqual(sorted(p.name for p in out.iterdir()),
                         sorted(["fuentes.json", *(f"{n}{k}.wav" for n in marca.MOTIFS for k in ("", "-motivo", "-fondo"))]))
        self.assertEqual(len(self.gains), 9)
        self.assertEqual(len(set(self.gains)), 1)
        self.assertEqual(json.loads((out / "fuentes.json").read_text()), json.loads(json.dumps(card)))
        self.assertIn("Alexander Holm", card["creditos"])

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
        with self.assertRaisesRegex(SystemExit, "no es una ficha de marca.py"):
            self.run_make(out)
        self.assertEqual((out / "fuentes.json").read_text(), '{"muestras": {}}')

    def test_a_missing_video_stops_before_anything(self):
        out = self.folder()
        with self.assertRaisesRegex(SystemExit, "falta el vídeo"):
            self.run_make(out, video=out / "no.mp4")
        self.assertFalse(out.exists())

    def test_it_does_not_write_inside_the_repo(self):
        with self.assertRaisesRegex(SystemExit, "está dentro del repo"):
            marca.make("base", "ambiente", Path(marca.__file__).resolve().parent / "salida-que-no-debe-existir")


if __name__ == "__main__":
    unittest.main()
