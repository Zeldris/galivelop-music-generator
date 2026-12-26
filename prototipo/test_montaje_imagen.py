"""Pruebas de lo que se mira de la imagen y del borrador (montaje.py), con vídeos sintéticos que hacen ellas mismas."""
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import montaje  # noqa: E402

FOLDER = None


def setUpModule():
    global FOLDER
    FOLDER = tempfile.TemporaryDirectory()


def tearDownModule():
    FOLDER.cleanup()


def path(name):
    return Path(FOLDER.name) / name


def ffmpeg(*arguments):
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", *map(str, arguments)], check=True)


def video(name, *arguments, crf=18):
    ffmpeg(*arguments, "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", crf, "-pix_fmt", "yuv420p", path(name))
    return path(name)


class Picture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.draft = video("borrador.mp4", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=4")

    def assertProblem(self, found, *expected):
        self.assertEqual(len(found), 1, found)
        for part in expected:
            self.assertIn(part, found[0])

    def test_the_same_packets_are_intact(self):
        ffmpeg("-i", self.draft, "-c", "copy", path("copia.mp4"))
        found, measures = montaje.image_problems(path("copia.mp4"), self.draft)
        self.assertEqual((found, measures["intacta"]), ([], True))

    def test_a_normal_reencode_passes(self):
        found, measures = montaje.image_problems(video("otra-vez.mp4", "-i", self.draft, crf=20), self.draft)
        self.assertEqual((found, measures["intacta"]), ([], False))

    def test_from_a_later_second(self):
        cut = video("desde.mp4", "-i", self.draft, "-vf", "trim=start_frame=30,setpts=PTS-STARTPTS")
        self.assertEqual(montaje.image_problems(cut, self.draft, 1.0)[0], [])
        whole = montaje.image_problems(cut, self.draft)[0]          # sin decir desde dónde: se dicen los dos fallos
        self.assertIn("tiene 90 fotogramas y el borrador desde 0 s tiene 120, en 3.00 s", whole[0])
        self.assertIn("no es la del borrador", whole[1])

    def test_another_image(self):
        other = video("barras.mp4", "-f", "lavfi", "-i", "smptebars=s=320x180:r=30:d=4")
        self.assertProblem(montaje.image_problems(other, self.draft)[0], "no es la del borrador", "en 0.00 s")

    def test_one_small_change_in_one_stretch(self):
        changed = video("tramo.mp4", "-i", self.draft, "-vf", "drawbox=x=150:y=80:w=20:h=12:color=white:t=fill:enable='between(n,60,89)'")
        found, measures = montaje.image_problems(changed, self.draft)
        self.assertProblem(found, "30 fotogramas distintos", "en 2.00 s")

    def test_shifted_one_frame(self):
        shifted = video("corrida.mp4", "-i", self.draft, "-vf", "tpad=start=1:start_mode=clone,trim=end_frame=120")
        self.assertProblem(montaje.image_problems(shifted, self.draft)[0], "no es la del borrador", "en 0.03 s")

    def test_fewer_frames(self):
        short = video("corta.mp4", "-i", self.draft, "-frames:v", "105")
        self.assertProblem(montaje.image_problems(short, self.draft)[0], "105 fotogramas", "tiene 120", "en 3.50 s")

    def test_another_frame_rate(self):
        slow = video("lenta.mp4", "-i", self.draft, "-vf", "fps=25")
        self.assertProblem(montaje.image_problems(slow, self.draft)[0], "25 fotogramas por segundo", "en 0.00 s")

    def test_missing_files_and_streams(self):
        ffmpeg("-f", "lavfi", "-i", "sine=d=1", path("solo-audio.wav"))
        found, _ = montaje.image_problems(path("solo-audio.wav"), path("no-esta.mp4"))
        self.assertEqual(found, ["el vídeo: solo-audio.wav no tiene pista de vídeo que se pueda leer, en 0.00 s",
                                 "el borrador: no existe el archivo no-esta.mp4, en 0.00 s"])

    def test_another_size(self):
        small = video("menor.mp4", "-i", self.draft, "-vf", "scale=160:90")
        self.assertProblem(montaje.image_problems(small, self.draft)[0], "se ve a 160x90 y el borrador a 320x180", "en 0.00 s")

    def test_the_picture_starts_late(self):
        ffmpeg("-itsoffset", "0.5", "-i", self.draft, "-c", "copy", path("tarde.mp4"))
        self.assertProblem(montaje.image_problems(path("tarde.mp4"), self.draft)[0], "se ve 0.500 s tarde", "en 0.00 s")

    def test_the_picture_starts_late_under_its_sound(self):
        ffmpeg("-itsoffset", "0.1", "-i", self.draft, "-f", "lavfi", "-i", "sine=d=4", "-c:v", "copy", path("tarde-con-sonido.mp4"))
        self.assertProblem(montaje.image_problems(path("tarde-con-sonido.mp4"), self.draft)[0], "se ve 0.100 s tarde", "en 0.00 s")

    def test_the_same_frames_last_longer(self):
        slow = video("estirada.mp4", "-i", self.draft, "-vf", "setpts=PTS+gte(N\\,60)*0.2/TB", "-fps_mode", "passthrough")
        self.assertProblem(montaje.image_problems(slow, self.draft)[0], "se ve 0.200 s tarde", "en 2.00 s")

    def test_turned_by_metadata(self):
        for turn in (90, 180):
            ffmpeg("-display_rotation", turn, "-i", self.draft, "-c", "copy", path(f"girada-{turn}.mp4"))
        self.assertProblem(montaje.image_problems(path("girada-90.mp4"), self.draft)[0], "se ve a 180x320 y el borrador a 320x180", "en 0.00 s")
        self.assertProblem(montaje.image_problems(path("girada-180.mp4"), self.draft)[0], "no es la del borrador (120", "en 0.00 s")

    def test_a_turned_draft_encoded_upright_passes(self):
        ffmpeg("-display_rotation", 90, "-i", self.draft, "-c", "copy", path("de-lado.mp4"))
        self.assertEqual(montaje.image_problems(video("derecha.mp4", "-i", path("de-lado.mp4")), path("de-lado.mp4"))[0], [])

    def test_stretched_by_metadata(self):
        ffmpeg("-i", self.draft, "-c", "copy", "-aspect", "4:3", path("ancha.mp4"))
        self.assertProblem(montaje.image_problems(path("ancha.mp4"), self.draft)[0], "se ve a 240x180", "en 0.00 s")

    def test_frames_that_cannot_be_decoded(self):
        whole = video("clave-por-segundo.mp4", "-i", self.draft, "-g", "30", "-sc_threshold", "0", "-bf", "0")
        listed = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "packet=pos,size", "-of", "json", whole], capture_output=True, check=True)
        data = bytearray(whole.read_bytes())
        for packet in json.loads(listed.stdout)["packets"][90:]:
            at, size = int(packet["pos"]), int(packet["size"])
            data[at:at + size] = bytes(size)
        path("rota.mp4").write_bytes(data)
        self.assertProblem(montaje.image_problems(path("rota.mp4"), whole)[0], "90 fotogramas de 120", "no se descodifican", "en 3.00 s")

    def test_a_draft_cut_between_two_frames(self):
        for second in (1.0, 1.01, 1.02, 1.03):
            with self.subTest(second):
                cut = video("corte.mp4", "-ss", second, "-i", self.draft)
                self.assertEqual(montaje.image_problems(cut, self.draft, second)[0], [])

    def test_a_second_out_of_the_draft(self):
        self.assertProblem(montaje.image_problems(self.draft, self.draft, 9)[0], "el borrador: se pide desde 9 s, y va de 0 a 4.00 s", "en 4.00 s")
        self.assertProblem(montaje.image_problems(self.draft, self.draft, -1)[0], "el borrador: se pide desde -1 s", "en 0.00 s")

    def test_a_longer_sound_in_an_mkv_does_not_count(self):
        ffmpeg("-i", self.draft, "-f", "lavfi", "-i", "sine=d=5", "-c:v", "copy", path("sonido-largo.mkv"))
        self.assertEqual(montaje.image_problems(path("sonido-largo.mkv"), self.draft)[0], [])


class Draft(unittest.TestCase):
    def test_current_draft(self):
        draft = path("vigente.mp4")
        draft.write_bytes(b"uno")
        stamp = hashlib.sha256(draft.read_bytes()).hexdigest()
        self.assertEqual(montaje.draft_problems(draft, stamp)[0], [])
        draft.write_bytes(b"otro")
        found, _ = montaje.draft_problems(draft, stamp)
        self.assertEqual(len(found), 1)
        self.assertIn("ha cambiado desde que se hizo la pieza", found[0])
        self.assertIn(f"entonces {stamp[:12]}), en 0.00 s", found[0])
        self.assertEqual(montaje.draft_problems(path("no-esta.mp4"), stamp)[0], ["el borrador: no existe el archivo no-esta.mp4, en 0.00 s"])


if __name__ == "__main__":
    unittest.main()
