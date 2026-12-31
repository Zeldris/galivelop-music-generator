"""La partitura de «La leyenda» (GVMG-94) y el contrato de sus fichas. Sin renderizar: ni imagen, ni bancos, ni numpy."""
import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))     # para correrlo también desde la raíz
import entera  # noqa: E402
import frases  # noqa: E402
import leyenda  # noqa: E402
import procedencia  # noqa: E402
from apertura_tiempos import PHRASES, SECONDS  # noqa: E402


class Rules(unittest.TestCase):
    """Cada regla de la partitura, rota a propósito, para con su motivo."""

    def setUp(self):
        self.voices, self.hits = leyenda.score()

    def refused(self, why, parts=None):
        with self.assertRaisesRegex(SystemExit, why):
            leyenda.check_score(self.voices, self.hits, parts)

    def test_the_score_as_written_passes_and_is_the_same_every_time(self):
        leyenda.check_score(self.voices, self.hits)
        self.assertEqual((self.voices, self.hits), leyenda.score())

    def test_melody_under_the_voice(self):
        self.voices["tema trompas"]["notas"].append((57, 8.0, 0.4, 100))
        self.refused("«tema trompas» toca melodía bajo la voz en el 8.00 s")

    def test_a_theme_note_held_into_the_next_phrase(self):
        notes = self.voices["tema chelos"]["notas"]
        at = next(i for i, n in enumerate(notes) if PHRASES[0][1] < n[1] < PHRASES[1][0])
        notes[at] = (*notes[at][:2], 1.5, notes[at][3])
        self.refused("«tema chelos» toca melodía bajo la voz")

    def test_a_theme_note_that_does_not_leave_the_voice_its_breath(self):
        notes = self.voices["tema trompas"]["notas"]
        at = max(i for i, n in enumerate(notes) if PHRASES[0][1] < n[1] < PHRASES[1][0])
        pitch, start, _, force = notes[at]
        notes[at] = (pitch, start, PHRASES[1][0] - 0.1 - start, force)
        self.refused("«tema trompas» calla a 0.10 s de la frase siguiente, en el 3.40, y tienen que ser 0.2 o más")
        notes[at] = (pitch, start, PHRASES[1][0] - 0.21 - start, force)
        leyenda.check_score(self.voices, self.hits)

    def test_the_three_blow_motif_in_drums_or_in_timpani(self):
        blows = [22.0 + i * entera.MOTIF_GAP for i in range(3)]
        hits = self.hits
        self.hits = [*hits, *(("maza", 127, at, 0, 0) for at in blows)]
        self.hits = [h for h in self.hits if h[0] != "maza" or h[2] in blows]
        self.refused(r"motivo de tres golpes \(Q-54\)")
        self.hits = [h for h in hits if h[2] > 30]
        self.voices["timbales"]["notas"] = [(38, at, 0.5, 110) for at in blows]
        self.refused(r"motivo de tres golpes \(Q-54\)")

    def test_a_note_or_a_blow_in_the_place_of_the_scream(self):
        voices = copy.deepcopy(self.voices)
        self.voices["bajo tuba"]["notas"].append((38, 15.0, 1.5, 100))
        self.refused("«bajo tuba» suena en el sitio del grito: 15.00-16.50 s")
        self.voices = voices
        self.hits.append(("gong", 100, 18.0, 0, 0))
        self.refused("«gong» suena en el sitio del grito: 18.00 s")

    def test_the_same_bar_three_times_in_a_row(self):
        parts = leyenda.written()
        bar = [("bombo", 90, beat, 0, 0) for beat in (0, 1, 2, 3)]
        same = [(name, force, beat + 4 * i, pan, far) for i in range(3) for name, force, beat, pan, far in bar]
        self.refused("parte 2: 3 compases iguales seguidos", {**parts, 2: ({}, same)})
        leyenda.check_score(self.voices, self.hits, {**parts, 2: ({}, same[:8])})

    def test_a_note_out_of_its_range(self):
        self.voices["acorde trombones"]["notas"].append((80, 1.0, 0.3, 100))
        self.refused("no se puede tocar: voz «acorde trombones».*trombones va de")

    def test_an_appearance_in_which_the_theme_is_not_recognised(self):
        notes = self.voices["tema trompas"]["notas"]
        at = next(i for i, n in enumerate(notes) if n[1] > 31.1 and n[0] == 57)
        notes[at] = (45, *notes[at][1:])               # la cabeza de la promesa acaba bajando en vez de saltar
        self.refused("en «promesa».*no se reconoce el tema: 3 notas seguidas de 4")


class Theme(unittest.TestCase):
    def test_another_rhythm_or_another_drawing_is_not_the_theme(self):
        said = [(50 + n, at * frases.BEAT, length * frases.BEAT, 100) for n, at, length in leyenda.THEME]
        self.assertEqual(leyenda.theme_in(said, 0, 9), 7)
        self.assertEqual(leyenda.theme_in([(n + 5, *rest) for n, *rest in said], 0, 9), 7)         # en otro tono sigue siendo él
        self.assertLess(leyenda.theme_in([(n, i * 0.5, 0.4, 100) for i, (n, *_) in enumerate(said)], 0, 9), 4)
        self.assertLess(leyenda.theme_in([(100 - n, *rest) for n, *rest in said], 0, 9), 4)

    def test_it_sounds_in_every_gap_of_the_voice_from_its_start_and_whole_three_times(self):
        starts = {name: leyenda.second(s["parte"], leyenda.melody(s)[0][1]) for name, s in leyenda.APPEARANCES.items()}
        for end, start in [*frases.gaps(), (PHRASES[-1][1], SECONDS)]:
            inside = [name for name, at in starts.items() if end - 0.01 <= at < end + 0.25 and at < start]
            self.assertEqual(len(inside), 1, (end, start))
        whole = [name for name, s in leyenda.APPEARANCES.items() if len(leyenda.THEME[s["trozo"]]) == 7]
        self.assertEqual(whole, ["entero", "caída", "final"])

    def test_the_fall_lands_on_the_blow_and_the_end_stays_open(self):
        fall, end = (leyenda.melody(leyenda.APPEARANCES[name])[-1] for name in ("caída", "final"))
        self.assertEqual((fall[0], round(leyenda.second(1, fall[1]), 2)), (12, 15.18))
        self.assertEqual(end[0], 10)                    # el do: el re lo pone la escena 5
        self.assertAlmostEqual(leyenda.second(2, end[1] + end[2]), SECONDS, places=2)


class Band(unittest.TestCase):
    def test_the_tenors_play_the_last_beat_of_a_stretch_that_ends_in_half_a_beat(self):
        with mock.patch.object(leyenda, "TENORS", ((2, 18, 19.5, 92, 104),)):
            beats = {round(beat, 2) for name, _, beat, *_ in leyenda.written()[2][1] if name.startswith("tenor") and 18 <= beat < 20}
        self.assertEqual(beats, {18, 18.5, 18.75, 19})

    def test_under_the_voice_the_low_strings_lead_and_the_middle_ones_stay_out(self):
        voices, _ = leyenda.score()
        loud = {tag for tag, part in voices.items() for _, start, *_ in part["notas"] if any(a + 0.1 < start < b - 0.1 for a, b in PHRASES)}
        self.assertLessEqual({tag for tag in loud if not tag.startswith("suave ")}, {"timbales", "redoble"})
        self.assertGreater(leyenda.MIX["suave galope contrabajos"][1], leyenda.MIX["suave galope chelos"][1])


class Card(unittest.TestCase):
    USED = {"trompas": ["vsco2/Brass/a.wav", "vsco2/Brass/b.wav"], "freno": ["vcsl/Idiophones/c.wav"]}

    def test_the_sources_are_the_banks_that_sounded(self):
        catalogue = procedencia.load()
        both = leyenda.provenance("0" * 64, self.USED, catalogue)
        self.assertEqual(set(both["piezas"]["leyenda"]["fuentes"]), {"vsco2", "vcsl"})
        self.assertEqual(both["piezas"]["leyenda"]["composicion"], procedencia.OWN)
        one = leyenda.provenance("0" * 64, {"trompas": self.USED["trompas"]}, catalogue)
        self.assertEqual(one["piezas"]["leyenda"]["fuentes"], ["vsco2"])
        with self.assertRaisesRegex(SystemExit, "bancos que no están en el catálogo: otro"):
            leyenda.provenance("0" * 64, {"x": ["otro/a.wav"]}, catalogue)

    def test_the_assembly_reads_the_card(self):
        with tempfile.TemporaryDirectory() as folder:
            wav = Path(folder) / "leyenda.wav"
            wav.write_bytes(b"cualquier cosa")
            card = leyenda.provenance(procedencia.file_hash(wav), self.USED, procedencia.load())
            (Path(folder) / "fuentes.json").write_text(json.dumps(card))
            self.assertEqual(set(leyenda.apertura.track_sources(wav, "la música", procedencia.load())), {"vsco2", "vcsl"})


class Folder(unittest.TestCase):
    def test_a_foreign_folder_is_not_touched_and_its_own_only_with_rehacer(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "salida"
            out.mkdir()
            (out / "leyenda.wav").write_bytes(b"")
            with self.assertRaisesRegex(SystemExit, "ya hay una música"):
                leyenda.check_folder(out)
            leyenda.check_folder(out, redo=True)
            (out / "ajeno.txt").write_text("")
            with self.assertRaisesRegex(SystemExit, r"no son de leyenda.py \(ajeno.txt\)"):
                leyenda.check_folder(out, redo=True)

    def setUp(self):
        self.enterContext(mock.patch.object(leyenda.apertura, "check_materials"))        # lo mira `Materials`, en test_apertura.py

    def test_the_takes_file_is_looked_at_before_rendering(self):
        with tempfile.TemporaryDirectory() as folder:
            takes = Path(folder) / "tomas.json"
            leyenda.check_takes(takes)
            takes.write_text(json.dumps({"a.wav": dict.fromkeys(("cents", "rms", "offset", "dura", "golpe", "rate"), 1)}))
            leyenda.check_takes(takes)
            with self.assertRaisesRegex(SystemExit, "no existe la carpeta"):
                leyenda.check_takes(Path(folder) / "otra" / "tomas.json")
            for foreign in ('{"piezas": {"x": 1}}', "[1]", "no es json"):
                takes.write_text(foreign)
                with mock.patch.object(leyenda, "problems", side_effect=AssertionError("ha pasado de largo")), self.assertRaisesRegex(SystemExit, "no se pisa"):
                    leyenda.main(["hacer", "--salida", f"{folder}/x", "--tomas", str(takes)])
                self.assertEqual(takes.read_text(), foreign)

    def test_the_audio_does_not_go_into_the_repo(self):
        with self.assertRaisesRegex(SystemExit, "dentro del repo"):
            leyenda.check_folder(Path(leyenda.__file__).parent / "salida")

    def test_a_broken_score_stops_before_touching_the_folder_or_the_image(self):
        broken = {**leyenda.APPEARANCES["pausa 1"], "pulso": -22}
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict(leyenda.APPEARANCES, {"pausa 1": broken}), \
                mock.patch.object(leyenda.subprocess, "run", side_effect=AssertionError("ha llegado a la imagen")), \
                contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(SystemExit, "no se reconoce el tema|bajo la voz"):
            leyenda.main(["hacer", "--salida", f"{folder}/x"])


if __name__ == "__main__":
    unittest.main()
