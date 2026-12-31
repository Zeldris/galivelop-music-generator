#!/usr/bin/env python3
"""Tests de `hueste.py`, sin renderizar: cada regla de la partitura para por su motivo, y el contrato de `fuentes.json`."""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import apertura
import entera
import frases
import hueste
import marcha
import procedencia

RUN = subprocess.run
LENGTHS = {take: marcha.SHOUTS[take] + 0.3 for take, *_ in hueste.SHOUTS}


def wav24(path):
    """Un WAV corto con algo de sonido: para la huella basta."""
    import wave
    with wave.open(str(path), "wb") as out:
        out.setnchannels(2)
        out.setsampwidth(3)
        out.setframerate(hueste.RATE)
        out.writeframes(b"\x01\x02\x03" * 200)


class ScoreTest(unittest.TestCase):
    def setUp(self):
        self.piece = copy.deepcopy(hueste.score())

    def stops(self, reason):
        with self.assertRaisesRegex(SystemExit, reason):
            hueste.check_score(self.piece, LENGTHS)

    def test_the_score_as_written_passes(self):
        hueste.check_score(self.piece, LENGTHS)

    def test_a_melody_attack_under_the_voice(self):
        self.piece["notas"]["llamada trompas"].append((50, 8.0, 0.1, 100))
        self.stops("un ataque de melodía bajo la voz, en 8.00 s")

    def test_a_melody_note_held_into_the_next_phrase(self):
        self.piece["notas"]["llamada trompas"].append((50, 10.2, 0.8, 100))
        self.stops("la nota de 10.20 s no calla 0.2 s antes de la voz")

    def test_a_melody_note_leaves_the_voice_its_breath(self):
        start = apertura.PHRASES[3][0]
        self.piece["notas"]["llamada trompas"].append((50, 10.2, start - 10.2 - hueste.BREATH_S, 100))
        hueste.check_score(self.piece, LENGTHS)
        self.piece["notas"]["llamada trompas"][-1] = (50, 10.2, start - 10.2 - hueste.BREATH_S + 0.05, 100)
        self.stops("la nota de 10.20 s no calla 0.2 s antes de la voz")

    def test_no_pedal_rubs_the_bass_of_the_wall(self):
        low = [n for voice in ("pedal", "suelo tuba", "muro tuba", "muro contrabajos") for n in self.piece["notas"][voice]]
        rubs = [(a, b) for a in self.piece["notas"]["pedal"] for b in low if abs(a[0] - b[0]) == 1 and min(a[1] + a[2], b[1] + b[2]) - max(a[1], b[1]) > 0.05]
        self.assertEqual(rubs, [])

    def test_the_floor_stays_low_under_the_voice(self):
        self.piece["notas"]["suelo contrabajos"].append((53, 8.0, 0.5, 90))
        self.stops("bajo la voz, la nota 53 pasa de 50")

    def test_the_reserved_motif(self):
        self.piece["golpes"] = [("bombo", 110, 24.0 + i * entera.MOTIF_GAP, 0.0, 0.0) for i in range(3)]
        self.piece["notas"]["timbales"] = []
        self.stops("tres golpes del motivo")

    def test_nothing_sounds_in_the_place_of_the_scream(self):
        for add in (lambda p: p["golpes"].append(("mano", 60, 18.0, 0.0, 0.0)), lambda p: p["notas"]["pedal"].append((38, 15.5, 0.6, 80))):
            self.piece = copy.deepcopy(hueste.score())
            add(self.piece)
            self.stops("suena en el sitio del grito")

    def test_no_more_than_two_equal_bars_in_a_row(self):
        bar = [("bombo", 100, 0.0, 0.0, 0.0), ("mano", 70, 0.7, 0.0, 0.0), ("bombo", 90, 1.1, 0.0, 0.0)]
        self.piece["notas"] = {voice: [] for voice in hueste.VOICES}

        def bars(count):
            return [(n, f, frases.second_of(4 * i, hueste.B) + at, p, d) for i in range(1, count + 1) for n, f, at, p, d in bar]
        self.piece["golpes"], self.piece["gritos"] = bars(2), []
        hueste.check_score(self.piece)
        self.piece["golpes"] = bars(3)
        self.stops("3 compases iguales seguidos en la segunda rejilla")

    def test_a_note_out_of_its_register(self):
        self.piece["notas"]["muro tuba"].append((20, 5.4, 0.3, 100))
        self.stops("la nota 20 se sale del registro de tuba")

    def test_a_note_past_the_end(self):
        self.piece["notas"]["muro tuba"].append((38, 36.4, 0.5, 100))
        self.stops("se sale de la apertura")

    def test_shouts_only_in_their_pauses(self):
        for at in (18.0, 24.5, 28.9, 33.0, 3.0):
            self.piece["gritos"] = [("tugh-m-01", at, 0, 0.0)]
            self.stops("el grito tugh-m-01 .* no cabe")

    def test_a_shout_fits_with_its_delay(self):
        at, end = 31.5, apertura.PHRASES[9][0]
        self.piece["gritos"] = [("tugh-m-01", at, 0, 0.0)]
        fits = end - at + marcha.SHOUTS["tugh-m-01"] - hueste.SPREAD_S
        hueste.check_score(self.piece, {"tugh-m-01": fits - 0.001})
        with self.assertRaisesRegex(SystemExit, "el grito tugh-m-01 .* no cabe"):
            hueste.check_score(self.piece, {"tugh-m-01": fits + 0.01})

    def test_the_final_is_the_strongest(self):
        calls = [n for n in self.piece["notas"]["llamada trompetas"]]
        self.assertGreater(min(n[3] for n in calls if n[1] > 34.9), max(n[3] for n in calls if n[1] < 34.9))
        self.assertGreater(min(w[4] for w in hueste.WALL if w[0] == hueste.B and w[1] >= 25), max(w[4] for w in hueste.WALL if w[1] < 25))


class PlayedTest(unittest.TestCase):
    def test_the_played_score_passes_and_its_early_notes_have_a_limit(self):
        played = hueste.performed(hueste.score())
        hueste.check_score(played, LENGTHS, hueste.EARLY_S)
        end = apertura.PHRASES[2][1]
        played["notas"]["muro trompas"].append((57, end - hueste.EARLY_S - 0.01, 0.2, 90))
        with self.assertRaisesRegex(SystemExit, "un ataque de melodía bajo la voz, en 9.77 s"):
            hueste.check_score(played, LENGTHS, hueste.EARLY_S)

    def test_no_note_is_advanced_into_the_silence(self):
        back = frases.SILENCE[1]
        piece = {"notas": {"suelo contrabajos": [(38, back, 0.5, 90)] * 20, "muro violas": [(57, back + 0.02, 0.5, 90)] * 20}, "golpes": [], "gritos": []}
        self.assertEqual({n[1] for mine in hueste.performed(piece)["notas"].values() for n in mine if n[1] < back}, set())
        self.assertIn(back, [n[1] for n in hueste.performed(piece)["notas"]["suelo contrabajos"]])

    def test_played_notes_keep_off_the_silence_and_the_blow_is_exact(self):
        piece = hueste.performed(hueste.score())
        quiet, back = frases.SILENCE
        spans = [(n[1], n[1] + n[2]) for mine in piece["notas"].values() for n in mine] + [(h[2], h[2]) for h in piece["golpes"]]
        self.assertFalse([s for s in spans if s[0] < back and s[1] > quiet + 0.02])
        self.assertTrue(all(0 <= a and b <= apertura.SECONDS + 1e-6 for a, b in spans))
        blow = frases.second_of(frases.BLOW, hueste.A)
        self.assertIn(blow, [h[2] for h in piece["golpes"] if h[0] == "bombo"])

    def test_two_plays_are_the_same_and_no_two_blows_are_cloned(self):
        one, two = (hueste.performed(hueste.score()) for _ in range(2))
        self.assertEqual(one, two)
        written = [h[1] for h in hueste.score()["golpes"]]
        self.assertNotEqual(written, [h[1] for h in one["golpes"]])


class DeliveryTest(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.catalogue = procedencia.load()
        self.used = {"trompas": ["vsco2/a.wav"], "bombo": ["vcsl/b.wav", "vsco2/c.wav"], "gritos": ["tugh-m-01-grave.wav"]}

    def test_the_sources_come_from_what_sounded(self):
        self.assertEqual(set(hueste.sources_of(self.used, self.catalogue)), {"vsco2", "vcsl", "qwen3-tts"})
        self.assertEqual(hueste.sources_of({"trompas": ["vsco2/a.wav"]}, self.catalogue), ["vsco2"])

    def test_an_unknown_bank_or_nothing_at_all_stops(self):
        with self.assertRaisesRegex(SystemExit, "no están en el catálogo: otro"):
            hueste.sources_of({"trompas": ["otro/a.wav"]}, self.catalogue)
        with self.assertRaisesRegex(SystemExit, "no consta ninguna muestra"):
            hueste.sources_of({}, self.catalogue)

    def test_the_card_is_the_one_the_montage_reads(self):
        wav = self.folder / "hueste.wav"
        wav24(wav)
        card = hueste.provenance(wav, self.used, self.catalogue)
        piece = card["piezas"]["hueste"]
        self.assertEqual((piece["sha256"], piece["composicion"]), (procedencia.file_hash(wav), "propia"))
        (self.folder / "fuentes.json").write_text(json.dumps(card))
        self.assertEqual(set(apertura.track_sources(wav, "hueste", self.catalogue)), {"vsco2", "vcsl", "qwen3-tts"})

    def test_a_folder_with_foreign_things_is_not_touched(self):
        out = self.folder / "salida"
        out.mkdir()
        (out / "hueste.wav").touch()
        with self.assertRaisesRegex(SystemExit, "ya hay una música"):
            hueste.check_folder(out)
        hueste.check_folder(out, redo=True)
        (out / "notas.txt").touch()
        with self.assertRaisesRegex(SystemExit, "no son de hueste.py .notas.txt"):
            hueste.check_folder(out, redo=True)

    def test_the_repo_is_not_a_place_for_the_audio(self):
        with self.assertRaisesRegex(SystemExit, "está dentro del repo"):
            hueste.check_folder(Path(hueste.__file__).parent / "salida-de-prueba")

    def make(self, **mocks):
        """`make` sin bancos, gritos ni podman: lo que se pasa, sustituido."""
        self.ran = False
        base = self.folder / "base"
        base.mkdir()
        parts = {"shout_lengths": lambda folder: LENGTHS, **mocks}
        with mock.patch.object(apertura, "check_materials"), mock.patch.multiple(hueste, **parts), mock.patch.object(hueste.orquesta, "problems", return_value=[]), \
                mock.patch.object(hueste.subprocess, "run", side_effect=self.podman):
            hueste.make(base, self.folder / "salida")

    def podman(self, order, **options):
        if order[0] != "podman":
            return RUN(order, **options)
        self.ran = True
        work = Path(order[order.index("--trabajo") + 1])
        (work / "medidas.json").write_text(json.dumps({"tramos": {}, "muestras": {"trompas": ["vsco2/a.wav"]}}))
        return None

    def test_make_checks_the_written_score_before_playing(self):
        piece = hueste.score()
        piece["notas"]["llamada trompas"].append((50, 8.0, 0.1, 100))
        with self.assertRaisesRegex(SystemExit, "un ataque de melodía bajo la voz, en 8.00 s"):
            self.make(score=lambda: piece)
        self.assertFalse(self.ran)

    def test_make_checks_the_played_score_too(self):
        played = hueste.performed(hueste.score())
        played["notas"]["llamada trompas"].append((50, 8.0, 0.1, 100))
        with self.assertRaisesRegex(SystemExit, "un ataque de melodía bajo la voz, en 8.00 s"):
            self.make(performed=lambda piece: played)
        self.assertFalse(self.ran)

    def test_make_stops_if_the_shouts_are_not_among_what_sounded(self):
        with self.assertRaisesRegex(SystemExit, "no constan entre lo que ha sonado los gritos rokthar-f-02-grave.wav"):
            self.make()
        self.assertTrue(self.ran)

    def test_only_the_approved_shouts(self):
        with self.assertRaisesRegex(SystemExit, "no es la carpeta de los gritos aprobados"):
            hueste.ready(self.folder, self.folder)

    def test_a_missing_shout_is_named(self):
        with self.assertRaisesRegex(SystemExit, "faltan gritos: .*rokthar-m-03-grave.wav"):
            hueste.shout_lengths(self.folder)


if __name__ == "__main__":
    unittest.main()
