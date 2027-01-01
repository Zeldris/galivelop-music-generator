import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))     # para correrlo también desde la raíz
import base_tribu as base  # noqa: E402
import sonido  # noqa: E402

NUMPY = importlib.util.find_spec("numpy") and importlib.util.find_spec("scipy")
WOOD, HANDS = base.BASES


class Score(unittest.TestCase):
    def drum(self, steps):
        sound = base.BASES[WOOD][0]
        return mock.patch.dict(base.BASES, {WOOD: ((*sound[:3], {"maza": steps}, {"maza": steps}), base.BASES[WOOD][1])})

    def test_the_bases_are_valid_and_short_enough_for_a_sample(self):
        base.check_score()
        self.assertLessEqual(base.SECONDS, 36.6 / 2)

    def test_a_third_instrument_is_refused(self):
        with mock.patch.dict(base.BASES, {WOOD: (*base.BASES[WOOD], base.BASES[HANDS][1])}), self.assertRaisesRegex(ValueError, "lleva dos instrumentos y tiene 3"):
            base.check_score()

    def test_a_phrase_of_another_length_is_refused(self):
        with self.drum("X..." * 7), self.assertRaisesRegex(ValueError, "no mide 8 pulsos"):
            base.check_score()

    def test_a_bar_without_its_strong_first_hit_is_refused(self):
        with self.drum("X" + "." * 31), self.assertRaisesRegex(ValueError, "no abre fuerte todos los compases"):
            base.check_score()

    def test_the_second_instrument_waits_for_the_drum(self):
        for name in base.BASES:
            first, second = base.hits_of(name).values()
            self.assertEqual(first[0][1], 0)
            self.assertEqual(second[0][1] // base.PHRASE, base.ALONE)

    def test_it_refuses_the_repo_and_folders_with_other_things(self):
        with self.assertRaisesRegex(SystemExit, "dentro del repo"):
            base.make(sonido.REPO / "salida-de-prueba")
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "ajeno.txt").write_text("x")
            with self.assertRaisesRegex(SystemExit, "cosas que no son de esta prueba"):
                base.check_folder(folder, True)

    def test_it_looks_inside_the_folders(self):
        with tempfile.TemporaryDirectory() as folder:
            tracks = Path(folder) / "pistas"
            tracks.mkdir()
            (tracks / f"{WOOD}.wav").write_text("x")
            base.check_folder(folder, True)
            (tracks / "tema-de-otro.wav").write_text("x")
            with self.assertRaisesRegex(SystemExit, "tema-de-otro"):
                base.check_folder(folder, True)

    def test_a_piece_longer_than_a_sample_is_not_made(self):
        with mock.patch.object(base, "SECONDS", 20.0), tempfile.TemporaryDirectory() as folder, mock.patch.object(base.subprocess, "run") as run:
            with self.assertRaisesRegex(SystemExit, "como mucho la mitad"):
                base.make(Path(folder) / "salida", Path(folder) / "base")
            run.assert_not_called()


class Publishing(unittest.TestCase):
    def test_a_defect_stops_before_the_folder_is_published(self):
        real = subprocess.run

        def run(args, **kwargs):
            if args[0] != "podman":                              # `check_outside_repo` pregunta a git
                return real(args, **kwargs)
            work = Path(args[args.index("--trabajo") + 1])
            (work / "medidas.json").write_text(json.dumps({WOOD: {"sonidos": {}, "pistas": [WOOD]}}))

        with tempfile.TemporaryDirectory() as folder, mock.patch.object(base.subprocess, "run", run), \
                mock.patch.object(base.arreglos, "ffmpeg", lambda *args: Path(args[-1]).write_bytes(b"x")), mock.patch.object(base.tribe, "picture"), \
                mock.patch.object(base.sonido, "loudness", return_value={"lufs": -16.0, "pico": -3.0}), mock.patch.object(base.eco, "read_pcm", return_value=b""), \
                mock.patch.object(base.defectos, "defect_problems", return_value=(["clic en 1,2 s"], {})):
            (Path(folder) / "base" / "trabajo").mkdir(parents=True)
            out = Path(folder) / "salida"
            with self.assertRaisesRegex(SystemExit, "clic en 1,2 s"):
                base.produce(out, Path(folder) / "base", False, base.__file__, {WOOD: []}, base.SECONDS)
            self.assertFalse(out.exists())


@unittest.skipUnless(NUMPY, "hacen falta numpy y scipy")
class Timing(unittest.TestCase):
    def played(self, attack_s, soft_late_s=0.0):
        """Golpes en los pulsos 0, 1 (flojo, `soft_late_s` después) y 2, que tardan `attack_s` en llegar a su fuerza."""
        import numpy as np
        x = np.zeros((round(3 * base.RATE), 2))
        rise, tail = round(attack_s * base.RATE), round(0.15 * base.RATE)
        shape = np.concatenate([np.linspace(0, 1, rise), np.exp(-np.arange(tail) / (0.05 * base.RATE))])
        shape *= np.sin(2 * np.pi * 200 * np.arange(len(shape)) / base.RATE)
        for beat, late, gain in ((0, 0, 1), (1, soft_late_s, 0.4), (2, 0, 1)):
            at = round((base.second(beat) + late) * base.RATE)
            x[at:at + len(shape)] += gain * shape[:, None]
        return base.lateness(x, [("maza", 0, 0, 0), ("maza", 2, 0, 0), ("mano", 1, base.FORCE["o"], 0)])

    def test_a_dry_hit_is_on_its_beat(self):
        late = self.played(0.002)
        self.assertEqual([beat for beat, _ in late], [0, 1, 2])
        self.assertLess(max(abs(ms) for _, ms in late), base.LATE_MS)

    def test_a_slow_sound_is_late(self):
        """Lo que pasaba con la respiración: escrita en su pulso, sonaba una décima después."""
        self.assertGreater(min(ms for _, ms in self.played(0.09)), base.LATE_MS)

    def test_a_soft_hit_off_its_beat_is_seen(self):
        self.assertGreater(dict(self.played(0.002, 0.06))[1], base.LATE_MS)

    def test_a_hit_that_cannot_be_measured_is_not_given_a_number(self):
        import numpy as np
        x = np.sin(2 * np.pi * 200 * np.arange(3 * base.RATE) / base.RATE)[:, None] * [1.0, 1.0]
        self.assertEqual(base.lateness(x, [("mano", 1, base.FORCE["o"], 0)]), [(1, None)])


if __name__ == "__main__":
    unittest.main()
