import importlib.util
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))     # para correrlo también desde la raíz
import base_tribu as base  # noqa: E402
import eco_grito as grito  # noqa: E402

NUMPY = importlib.util.find_spec("numpy") and importlib.util.find_spec("scipy")


def write(path, left, frames=grito.FRAMES):
    """Un WAV de 24 bits y dos canales: `left` {muestra: valor de 24 bits} sobre silencio."""
    data = bytearray(frames * 6)
    for at, value in left.items():
        data[at * 6:at * 6 + 3] = value.to_bytes(3, "little", signed=True)
    with wave.open(str(path), "wb") as out:
        out.setnchannels(2)
        out.setsampwidth(3)
        out.setframerate(grito.RATE)
        out.writeframes(bytes(data))
    return path


class Score(unittest.TestCase):
    def refused(self, why, name="1-canon", **change):
        spec = {**grito.VERSIONS[name], **change}
        with mock.patch.dict(grito.VERSIONS, {name: spec}), self.assertRaisesRegex(ValueError, why):
            grito.check_score()

    def hits(self, at, field, value):
        hits = [list(hit) for hit in grito.VERSIONS["1-canon"]["rebotes"]]
        hits[at][field] = value
        return {"rebotes": [tuple(h) for h in hits]}

    def test_the_two_versions_are_valid(self):
        grito.check_score()
        self.assertEqual(len(grito.VERSIONS), 2)

    def test_a_repetition_that_does_not_fade_or_darken_is_refused(self):
        self.refused("más floja", **self.hits(1, 1, -8.0))
        self.refused("más floja", **self.hits(2, 2, 2000))

    def test_the_gaps_widen_the_sides_alternate_and_the_first_is_audible(self):
        self.refused("abriendo", **self.hits(2, 0, 2.9))
        self.refused("alternan", **self.hits(1, 5, -0.5))
        self.refused("primer rebote", **self.hits(0, 1, -3.0))
        self.refused("extremos", **self.hits(1, 5, 1.0))

    def test_the_count_of_bounces(self):
        self.refused("3 o 4", rebotes=grito.VERSIONS["1-canon"]["rebotes"][:2])
        self.refused("un solo rebote", "2-lejania", rebotes=grito.VERSIONS["1-canon"]["rebotes"])


class Files(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)

    def three(self, mix, dry, echo, frames=grito.FRAMES):
        return [write(self.dir / f"{i}.wav", v, frames) for i, v in enumerate((mix, dry, echo))]

    def test_the_stems_must_add_up_last_five_seconds_and_end_in_silence(self):
        self.assertEqual(grito.check_sum(*self.three({10: 5000}, {10: 3000}, {10: 2000})), 0)
        with self.assertRaisesRegex(SystemExit, "no suman"):
            grito.check_sum(*self.three({10: 5000}, {10: 3000}, {10: 1000}))
        with self.assertRaisesRegex(SystemExit, "no son silencio"):
            end = grito.FRAMES - 100
            grito.check_sum(*self.three({end: 5000}, {}, {end: 5000}))
        with self.assertRaisesRegex(SystemExit, "tienen que ser"):
            grito.check_sum(*self.three({}, {}, {}, grito.FRAMES - 1))

    def test_a_voice_that_already_screams_there_is_refused(self):
        grito.check_voice(write(self.dir / "v.wav", {grito.RATE * 41: 2_000_000}, grito.RATE * 51))
        with self.assertRaisesRegex(SystemExit, "la voz suena"):
            grito.check_voice(write(self.dir / "g.wav", {grito.RATE * 45: 2_000_000}, grito.RATE * 51))

    def test_another_recording_is_refused(self):
        path = write(self.dir / "r.wav", {}, 10)
        with self.assertRaisesRegex(SystemExit, "no es la grabación"):
            grito.check_file(path, "0" * 64, "la grabación")

    def test_foreign_things_or_a_folder_in_the_repo_stop_it(self):
        (self.dir / "ajeno.txt").write_text("x")
        with self.assertRaisesRegex(SystemExit, "no son de esta prueba"):
            grito.make(self.dir)
        with self.assertRaisesRegex(SystemExit, "dentro del repo"):
            grito.make(Path(__file__).resolve().parent / "salida")


@unittest.skipUnless(NUMPY, "hacen falta numpy y scipy")
class Sound(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import numpy as np
        t = np.arange(round(1.45 * grito.RATE)) / grito.RATE
        voice = sum(np.sin(2 * np.pi * hz * t) for hz in (310, 620, 930)) / 3
        cls.scream = 0.3 * voice * np.minimum(t / 0.05, 1) * np.exp(-2 * t)
        cls.done = {name: grito.render(cls.scream, name) for name in grito.VERSIONS}

    def test_both_versions_last_five_seconds_keep_the_scream_and_end_in_silence(self):
        import numpy as np
        for name, (dry, hits, room) in self.done.items():
            self.assertTrue(np.array_equal(dry[:len(self.scream), 0], self.scream), name)
            self.assertFalse(dry[len(self.scream):].any(), name)
            report = grito.measure(name, dry, hits, room)
            whole = dry + sum(hits) + room
            self.assertEqual(whole.shape, (240000, 2))
            self.assertEqual(report["ultimos_10_ms_pico"], 0.0)
            self.assertEqual(report["rebotes_db"], sorted(report["rebotes_db"], reverse=True))
            self.assertTrue(-14 <= report["rebotes_db"][0] <= -6)

    def refused(self, why, dry=None, hits=None, room=None, name="1-canon"):
        mine = self.done[name]
        with self.assertRaisesRegex(SystemExit, why):
            grito.measure(name, mine[0] if dry is None else dry, mine[1] if hits is None else hits, mine[2] if room is None else room)

    def test_what_the_measures_refuse(self):
        import numpy as np
        dry, hits, room = self.done["1-canon"]
        self.refused("el primer rebote queda", hits=[hits[0] * 3, *hits[1:]])
        self.refused("no bajan en orden", hits=[hits[0], hits[2], hits[1]])
        late = room.copy()
        late[-10:] = 0.01
        self.refused("no acaba en silencio", room=late)
        self.refused("sumar a mono", room=room + np.stack([dry[:, 0], -dry[:, 0]], 1))
        self.refused("rebote lejano se pierde", room=self.done["2-lejania"][2] * 40, name="2-lejania")

    def test_a_tail_of_gull_tones_is_refused(self):
        with mock.patch.object(grito, "sliding", side_effect=[[{"dura_s": 1.2, "hz": [1500, 1600]}], [{"dura_s": 0.5, "hz": [930, 1000]}]]):
            self.refused("no está en el grito")

    def test_a_version_that_does_not_fit_in_five_seconds_is_refused(self):
        with self.assertRaisesRegex(SystemExit, "se sale de los 5 s"):
            grito.bounce(self.scream, (3.8, -10, 1000, 0.5, 0.1, 0.3), 0)


if __name__ == "__main__":
    unittest.main()
