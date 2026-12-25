import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))     # para correrlo también desde la raíz
import relevo  # noqa: E402
import sonido  # noqa: E402


def flat(path, value, seconds=relevo.SECONDS, change=None):
    """Un WAV de 24 bits con todas las muestras iguales, y otra distinta en el segundo `change`."""
    data = bytearray(value.to_bytes(3, "little", signed=True) * (2 * round(seconds * relevo.RATE)))
    if change is not None:
        at = round(change * relevo.RATE) * 6
        data[at:at + 600] = (value + 50).to_bytes(3, "little", signed=True) * 200
    with wave.open(str(path), "wb") as f:
        f.setnchannels(2)
        f.setsampwidth(3)
        f.setframerate(relevo.RATE)
        f.writeframes(bytes(data))
    return Path(path)


class Music(unittest.TestCase):
    def test_what_is_written_is_valid(self):
        for name, spec in relevo.WORKS.items():
            with self.subTest(name):
                relevo.check_music(spec)

    def test_the_times_are_the_ones_of_the_brief_for_any_number_of_voices(self):
        for name, spec in relevo.WORKS.items():
            for count in relevo.SHARE:
                with self.subTest(name, voces=count):
                    t = relevo.times(spec, count)
                    self.assertLess(t["pulso"], t["tropiezo"])
                    for key, brief in {"se-para": 5, "nota-sola": 5, "voz-1": 12, "cierre": 20}.items():
                        self.assertLessEqual(abs(t[key] - brief), 1, key)
                    entries = [t[f"voz-{n}"] for n in range(1, count + 1)]
                    self.assertEqual(entries, sorted(set(entries)))
                    self.assertEqual({k: v for k, v in t.items() if not k.startswith("voz-")},
                                     {k: v for k, v in relevo.times(spec, 4).items() if not k.startswith("voz-")})

    def test_any_number_of_voices_sings_the_whole_melody(self):
        for name, spec in relevo.WORKS.items():
            played = relevo.score(spec)
            close = relevo.TURNS + relevo.seconds(relevo.CLOSE) - 1e-6
            melody = {count: [n for v in range(1, count + 1) for n in played[relevo.voice(v, count)] if n[1] < close] for count in relevo.SHARE}
            with self.subTest(name):
                self.assertEqual(len(melody[4]), sum(map(len, spec["frases"])))
                self.assertEqual(melody[4], melody[3])
                self.assertEqual(melody[4], melody[2])

    def test_only_the_dying_note_sounds_in_the_empty_stretch(self):
        for name, spec in relevo.WORKS.items():
            for track, notes in relevo.score(spec).items():
                with self.subTest(name, pista=track):
                    inside = [n for n in notes if n[1] < 11 and n[1] + n[2] > 5]
                    self.assertEqual(len(inside), 1 if track == "brasa" else 0)

    def test_what_the_brief_or_the_person_ruled_out_is_refused(self):
        good = relevo.CELLO_FIRST
        first, *others = good["frases"]
        top, *rest = good["cierre"]
        for change, why in (({"frases": (((72, 0, .95), *first[1:]), *others)}, "demasiado agudo"),
                            ({"frases": (((50, 0, 1.5), *first[1:]), *others)}, "pisa la siguiente"),
                            ({"frases": (first[:-1], *others)}, "no entra justo cuando acaba la 1"),
                            ({"frases": ((*first[:-1], (54, 3, 1.5)), *others)}, "pisa la siguiente"),
                            ({"cierre": ((*top[:-1], (62, 4, 6)), *rest)}, "sobre el fundido"),
                            ({"cierre": (top, (*rest[0][:-1], (53, 4, 3.2)), *rest[1:])}, "no acaba en mayor")):
            with self.subTest(why), self.assertRaisesRegex(ValueError, why):
                relevo.check_music({**good, **change})

    def test_it_is_played_where_it_is_written_and_always_the_same(self):
        for name, spec in relevo.WORKS.items():
            for track, notes in relevo.score(spec).items():
                with self.subTest(name, pista=track):
                    played, early = relevo.perform(spec, track, notes), relevo.EARLY.get(relevo.parts(spec, track)[0][1], 0)
                    self.assertEqual(played, relevo.perform(spec, track, notes))
                    written = sorted((n[1], n[0]) for n in notes)
                    for (at, _), (_, force, begin, end) in zip(written, sorted(played, key=lambda n: (round(n[2], 1), n[0])) if track == "contrapulso" else played, strict=True):
                        self.assertLess(abs(begin + early - at), 0.03)
                        self.assertGreater(end, begin)
                        self.assertTrue(25 <= force <= 110)

    def test_bow_and_brass_stay_in_the_soft_layer(self):
        for name, spec in relevo.WORKS.items():
            for track, notes in relevo.score(spec).items():
                if track not in relevo.SHARED and relevo.parts(spec, track)[0][1] in ("chelos", "trombones"):
                    with self.subTest(name, pista=track):
                        self.assertLess(max(n[1] for n in relevo.perform(spec, track, notes)), 70)


class Audio(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def test_the_stems_must_add_up_to_the_mix(self):
        mix, a = flat(self.folder / "mezcla.wav", 3000), flat(self.folder / "a.wav", 1000)
        relevo.check_sum(mix, [a, flat(self.folder / "b.wav", 2001)])
        with self.assertRaisesRegex(SystemExit, "no suman la mezcla en 0.00"):
            relevo.check_sum(mix, [a, flat(self.folder / "c.wav", 2100)])
        with self.assertRaisesRegex(SystemExit, "no suman la mezcla en 13.0"):
            relevo.check_sum(mix, [a, flat(self.folder / "d.wav", 2000, change=13)])
        with self.assertRaisesRegex(SystemExit, "no duran"):
            relevo.check_sum(mix, [a, flat(self.folder / "e.wav", 2000, seconds=25)])

    def refused(self, why, missing=(), **options):
        with mock.patch.object(relevo, "subprocess") as tools, mock.patch.object(sonido, "missing", return_value=list(missing)):
            with self.assertRaisesRegex(SystemExit, why):
                relevo.make(self.folder / "base", options.pop("out", self.folder / "salida"), **options)
        tools.run.assert_not_called()

    def test_it_stops_before_playing_when_it_should_not_write(self):
        self.refused("dentro del repo", out=sonido.REPO / "salida-que-no-debe-crearse")
        with mock.patch.object(sonido, "check_outside_repo"):
            self.refused("falta el banco", missing=["falta el banco"])
            out = self.folder / "salida"
            out.mkdir()
            (out / relevo.files()[0]).touch()
            self.refused("--rehacer")
            (out / "otra.txt").write_text("ajeno")
            self.refused("no son de esta orden .*otra.txt", redo=True)
            self.assertEqual((out / "otra.txt").read_text(), "ajeno")


if __name__ == "__main__":
    unittest.main()
