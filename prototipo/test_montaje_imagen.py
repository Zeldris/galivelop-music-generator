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

    def test_frames_without_times(self):
        ffmpeg("-i", self.draft, "-c", "copy", path("sin-tiempos.h264"))          # el flujo suelto no lleva tiempos
        found, _ = montaje.image_problems(path("sin-tiempos.h264"), self.draft)
        self.assertEqual(found, ["el vídeo: sin-tiempos.h264 no dice cuándo se ve cada fotograma, en 0.00 s"])

    def test_no_frame_starts_from_the_cut(self):
        found, _ = montaje.image_problems(self.draft, self.draft, 3.99)          # el último empieza en 3,967 s y acaba en 4
        self.assertEqual(found, ["el borrador: no empieza ningún fotograma desde 3.99 s, en 3.99 s"])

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

    def test_a_narrow_pixel_of_ten_elevenths_is_not_square(self):
        ffmpeg("-i", self.draft, "-c", "copy", "-aspect", "3200:1980", path("sar.mp4"))
        self.assertProblem(montaje.image_problems(path("sar.mp4"), self.draft)[0], "se ve a 291x180 y el borrador a 320x180", "en 0.00 s")

    def test_the_same_packets_with_another_codec_header(self):
        data = bytearray(self.draft.read_bytes())
        at = data.index(b"avcC")
        pps = at + 12 + int.from_bytes(data[at + 10:at + 12], "big") + 3
        data[pps + 1:pps + 4] = bytes(3)
        path("pps.mp4").write_bytes(data)
        found, measures = montaje.image_problems(path("pps.mp4"), self.draft)
        self.assertNotIn("intacta", {k for k, v in measures.items() if v is True})
        self.assertTrue(found and ("no ha podido leer" in found[-1] or "no se descodifican" in found[-1]), found)
        self.assertIn(" s", found[-1])

    def test_the_same_packets_with_another_range(self):
        ffmpeg("-i", self.draft, "-c", "copy", "-bsf:v", "h264_metadata=video_full_range_flag=1", path("rango.mp4"))
        found, _ = montaje.image_problems(path("rango.mp4"), self.draft)
        self.assertProblem(found, "cambia de rango sin convertir los píxeles (el vídeo dice completo y el borrador limitado)", "en 0.00 s")

    def test_a_converted_range_passes(self):
        full = path("completo.mp4")
        ffmpeg("-i", self.draft, "-vf", "scale=out_range=pc,format=yuvj420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", 18, full)
        self.assertEqual(montaje.header(full)["color_range"], "pc")
        self.assertEqual(montaje.image_problems(full, self.draft)[0], [])

    def test_a_small_change_in_any_shape(self):
        for wide, high, y in ((270, 480, 400), (360, 360, 300)):
            with self.subTest(f"{wide}x{high}"):
                grey = video("gris.mp4", "-f", "lavfi", "-i", f"color=c=0x606060:s={wide}x{high}:r=30:d=0.5")
                side = 8 * wide / 480
                spot = f"drawbox=x={round(wide / 2)}:y={round(y * wide / 480)}:w={round(side)}:h={round(side)}:color=0xb0b0b0:t=fill"
                self.assertProblem(montaje.image_problems(video("punto.mp4", "-i", grey, "-vf", spot), grey)[0],
                                   "15 fotogramas distintos", "en 0.00 s")

    def test_an_anamorphic_draft_delivered_in_square_pixels(self):
        wide = video("anamorfico.mp4", "-f", "lavfi", "-i", "testsrc2=s=240x180:r=30:d=1", "-vf", "setsar=4/3", crf=14)
        square = video("cuadrado.mp4", "-i", wide, "-vf", "scale=320:180,setsar=1", crf=14)
        found, measures = montaje.image_problems(square, wide)
        self.assertNotIn("no ha podido leer", " ".join(found))
        self.assertEqual(measures["fotogramas"], 30)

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
        self.assertEqual(montaje.draft_problems(draft, f" {stamp.upper()}\n")[0], [])
        draft.write_bytes(b"otro")
        found, _ = montaje.draft_problems(draft, stamp)
        self.assertEqual(len(found), 1)
        self.assertIn("ha cambiado desde que se hizo la pieza", found[0])
        self.assertIn(f"entonces {stamp[:12]}), en 0.00 s", found[0])
        self.assertEqual(montaje.draft_problems(path("no-esta.mp4"), stamp)[0], ["el borrador: no existe el archivo no-esta.mp4, en 0.00 s"])


if __name__ == "__main__":
    unittest.main()
