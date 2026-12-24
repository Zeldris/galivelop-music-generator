import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import arreglos
import direccion
import presentacion
import sonido
import voz


class Order(unittest.TestCase):
    def test_the_real_order_passes_the_gate_and_asks_for_what_is_played(self):
        self.assertEqual(presentacion.read_order()["muestra"], "voz-4")

    def changed(self, **change):
        order = {**json.loads(presentacion.ENCARGO.read_text()), **change}
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "P-h7jkhy.json"
        path.write_text(json.dumps(order))
        sheet = presentacion.ENCARGO.with_name("P-h7jkhy.direccion.json")
        (Path(folder.name) / sheet.name).write_text(sheet.read_text())
        return path

    def test_the_gate_refuses_another_sample(self):
        with self.assertRaisesRegex(SystemExit, "la elegida es «voz-4»"):
            presentacion.read_order(self.changed(muestra="voz-2"))

    def test_an_order_with_other_marks_stops(self):
        with self.assertRaisesRegex(SystemExit, "este script toca"):
            presentacion.read_order(self.changed(margen_lu=18))

    def test_make_asks_the_gate_before_anything_else(self):
        with mock.patch.object(direccion, "refusal", return_value="la puerta dice no"), mock.patch.object(voz, "check_video") as video, \
             mock.patch.object(Path, "mkdir") as mkdir:
            with self.assertRaisesRegex(SystemExit, "la puerta dice no"):
                presentacion.make("base", "salida", "video.mp4")
        video.assert_not_called()
        mkdir.assert_not_called()


class Music(unittest.TestCase):
    def voices(self):
        """Con una «obra» inventada: la nota dice de qué compás sale."""
        low, high = [], []
        for bar in range(35):
            low += [(48 + bar, bar * 4, 2), (100, bar * 4 + 0.25, 1.75)]
            high.append((bar + 1, bar * 4 + 0.5, 0.25))
        with mock.patch.object(arreglos, "quarters", return_value=[low, high]), mock.patch.object(sonido, "read_midi"):
            return presentacion.voices(b"")[0]

    def test_the_bars_of_the_plan_in_their_order(self):
        found = self.voices()
        self.assertEqual([n for n, _, _ in found["agua"]], [1, 2, 3, *range(1, 12), *range(15, 20), 1, 2, 3, 4])
        self.assertEqual({n for n, a, _ in found["final"] if a % 4 == 0.5}, {35})
        self.assertEqual([a for _, a, _ in found["contrabajo"]], list(range(0, 92, 4)))
        self.assertTrue(all(n <= 50 for n, _, _ in found["contrabajo"]))

    def test_the_notes_fall_on_the_marks_and_the_last_chord_keeps_ringing(self):
        played = presentacion.perform(self.voices())
        begins = [b for notes in played.values() for _, _, b, _ in notes]
        for at in [presentacion.LANGUAGES["es"][k] for k in ("entry", "open", "free")]:
            self.assertLess(min(abs(b - at) for b in begins), 0.001)
        self.assertEqual(min(begins), 4.72)
        self.assertEqual({stop for *_, stop in played["final"]}, {76.2 + 0.5})

    def test_steady_tempo_of_about_83(self):
        beats = [t["negras_por_minuto"] for t in presentacion.tempo()[:-1]]
        self.assertTrue(all(80 <= b <= 86 for b in beats), beats)

    def test_it_grows_at_the_start_and_is_flat_where_it_must_not_rise(self):
        piece = presentacion.piece_of("es")
        clock = arreglos.tempo_clock(piece["anclas"], piece["forma"])
        level = [(clock(b), sonido.curve(piece["fuerza"], b)) for b in range(0, 30)]
        self.assertLess(level[0][1], level[8][1])
        self.assertLessEqual(max(abs(x - y) for (_, x), (_, y) in zip(level, level[1:])), 1.3)          # sin escalón
        around = [v for t, v in level if -1 < t - presentacion.LANGUAGES["es"]["flat"] < 4]
        self.assertLessEqual(max(around) - min(around), 2)


class English(unittest.TestCase):
    changed = Order.changed

    def test_its_times(self):
        piece = presentacion.piece_of("en")
        self.assertEqual(piece["anclas"], ((0, 5.34), (76, 60.18), (88, 69.05), (92, 72.21), (96, 77.1)))
        self.assertEqual(presentacion.piece_of("es")["anclas"], ((0, 4.72), (76, 59.52), (88, 68.14), (92, 71.3), (96, 76.2)))
        self.assertEqual({k: v for k, v in piece.items() if k != "anclas"}, {k: v for k, v in presentacion.piece_of("es").items() if k != "anclas"})
        self.assertEqual((presentacion.video_seconds("es"), presentacion.video_seconds("en")), (79.4, 80.3))

    def test_the_real_order_passes_the_gate(self):
        self.assertEqual(presentacion.read_order(lang="en")["muestra"], "voz-4")

    def test_the_gate_refuses_it_too(self):
        with self.assertRaisesRegex(SystemExit, "la elegida es «voz-4»"):
            presentacion.read_order(self.changed(muestra="voz-2"), "en")

    def test_the_gate_is_asked_with_its_length(self):
        with mock.patch.object(direccion, "refusal", return_value="la puerta dice no") as gate:
            with self.assertRaisesRegex(SystemExit, "la puerta dice no"):
                presentacion.make("base", "salida", "video.mp4", lang="en")
        self.assertEqual(gate.call_args.args[2], 77.1)

    def test_other_marks_in_its_data_stop(self):
        other = json.loads(presentacion.ENCARGO.read_text())["otros_idiomas"]
        other["en"]["marcas"]["se_abre"] = 59.52
        with self.assertRaisesRegex(SystemExit, "este script toca"):
            presentacion.read_order(self.changed(otros_idiomas=other), "en")

    def test_the_spanish_video_is_not_the_english_one(self):
        with tempfile.NamedTemporaryFile(suffix=".mp4") as film, mock.patch.object(sonido, "seconds_of", return_value=79.4):
            with self.assertRaisesRegex(SystemExit, "dura 79.40 s y se esperaban 80.3"):
                presentacion.make("base", "salida", film.name, lang="en")


class Audio(unittest.TestCase):
    def good(self):
        mark = {"s_previsto": 0, "s_en_los_eventos": 0, "s_medido_en_el_audio": 0, "subida_db": 3.0}
        return {"segundos": 76.2, "formato": {"codec": "pcm_s24le", "hz": 48000, "canales": 2}, "lufs": -20.1, "pico": -3.0,
                "silencio_inicial_s": (0.0, 4.72), "escalon_en_la_marca_que_no_sube_db": 0.1, "huecos": [], "subida_en_la_marca_lu": 1.0,
                "marcas": {"entra": {"s_en_los_eventos": 4.72, "s_medido_en_el_audio": 4.73}, "se_abre": dict(mark), "voz_acabada": dict(mark)}}

    def test_good_audio_passes(self):
        presentacion.check_audio(self.good())

    def test_each_failure_stops_with_its_reason(self):
        for change, why in (({"segundos": 76.1}, "dura 76.1"), ({"formato": {"codec": "pcm_s16le", "hz": 48000, "canales": 2}}, "24 bits"),
                            ({"lufs": -19.0}, "LUFS"), ({"pico": -0.5}, "dBTP"), ({"silencio_inicial_s": (0.0, 3.0)}, "no hay silencio antes"),
                            ({"silencio_inicial_s": None}, "no hay silencio antes"), ({"escalon_en_la_marca_que_no_sube_db": 3.0}, "escalón"),
                            ({"huecos": [(20.0, 21.0)]}, "huecos"), ({"subida_en_la_marca_lu": -0.6}, "en la marca sube"),
                            ({"subida_en_la_marca_lu": 1.8}, "en la marca sube")):
            with self.subTest(why), self.assertRaisesRegex(SystemExit, why):
                presentacion.check_audio({**self.good(), **change})
        late = self.good()
        late["marcas"]["entra"]["s_medido_en_el_audio"] = 5.0
        with self.assertRaisesRegex(SystemExit, "la música entra en 5.0"):
            presentacion.check_audio(late)
        weak = self.good()
        weak["marcas"]["se_abre"]["subida_db"] = 0.2
        with self.assertRaisesRegex(SystemExit, "ataque claro"):
            presentacion.check_audio(weak)

    def test_only_the_silence_before_the_entry_is_forgiven(self):
        self.assertEqual(presentacion.gaps_after_entry([(0, 4.72), (30, 31)]), [(30, 31)])
        self.assertEqual(presentacion.gaps_after_entry([(0, 6.0)]), [(0, 6.0)])

    def test_the_gain_rises_until_the_mark_does_and_no_more(self):
        heard = []

        def rise(path, work, lang):
            heard.append(path)
            return -0.7 if len(heard) == 1 else 1.0
        with mock.patch.object(presentacion, "rise_at_mark", rise), mock.patch.object(arreglos, "ffmpeg") as ffmpeg:
            out, gain, before = presentacion.raise_mark(Path("cruda.wav"), "trabajo")
        self.assertEqual((out.name, gain, before), ("subida.f32.wav", 1.7, -0.7))
        self.assertIn("clip((t-58.020)/3.0,0,1)", ffmpeg.call_args.args[3])

    def test_another_card_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as folder:
            presentacion.check_folder(folder)
            (Path(folder) / "fuentes.json").write_text('{"muestras": {}}')
            with self.assertRaisesRegex(SystemExit, "no es la ficha de esta pieza"):
                presentacion.check_folder(folder)


if __name__ == "__main__":
    unittest.main()
