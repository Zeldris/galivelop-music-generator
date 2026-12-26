"""Pruebas de lo que se mira del montaje (montaje.py): voz, imagen y borrador, con audios y vídeos sintéticos que hacen ellas mismas."""
import hashlib
import math
import random
import subprocess
import sys
import tempfile
import unittest
import wave
from array import array
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import montaje  # noqa: E402

HZ, SECONDS = 16000, 6
BURSTS = ((0.5, 1.9), (2.8, 4.4))          # cuándo «habla» la voz
SPOKEN = [(0.5, 4.4)]                      # la pausa es corta: cuenta como habla seguida
FOLDER = None


def setUpModule():
    global FOLDER
    FOLDER = tempfile.TemporaryDirectory()


def tearDownModule():
    FOLDER.cleanup()


def path(name):
    return Path(FOLDER.name) / name


def write(name, signal):
    with wave.open(str(path(name)), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(HZ)
        file.writeframes(array("h", (max(-32767, min(32767, int(v * 32767))) for v in signal)).tobytes())
    return path(name)


def voice_signal():
    """Ráfagas de ruido con subidas y bajadas, como sílabas."""
    dice = random.Random(3)
    out = [0.0] * (SECONDS * HZ)
    for a, b in BURSTS:
        level = 0.0
        for i in range(int(a * HZ), int(b * HZ)):
            if i % 1600 == 0:
                level = dice.uniform(0.05, 0.3)
            out[i] = dice.uniform(-level, level)
    return out


def music_signal():
    """Notas de distinta altura y fuerza que se apagan: no se repiten, así que solo encajan en su sitio."""
    dice = random.Random(5)
    out, i = [], 0
    while i < SECONDS * HZ:
        pitch, level, size = dice.uniform(200, 900), dice.uniform(0.1, 0.3), dice.choice((2400, 3200, 4800))
        out += [level * math.exp(-k / 3000) * min(1, k / 30) * math.sin(2 * math.pi * pitch * k / HZ) for k in range(size)]
        i += size
    return out[:SECONDS * HZ]


def late(signal, seconds):
    return [0.0] * int(seconds * HZ) + signal[:len(signal) - int(seconds * HZ)]


def ffmpeg(*arguments):
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", *map(str, arguments)], check=True)


class Voice(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.said, cls.played = voice_signal(), music_signal()
        cls.voice, cls.music = write("voz.wav", cls.said), write("musica.wav", cls.played)
        cls.apart = montaje.loudness(cls.voice, SPOKEN) - montaje.loudness(cls.music, SPOKEN)

    def mix(self, name, lu=15, voice_late=0.0, music_late=0.0, extra=None):
        """La mezcla con la música `lu` LU por debajo de la voz mientras se habla, y más alta entre frases, como la del vídeo."""
        said, played = late(self.said, voice_late), late(self.played, music_late)
        gain = 10 ** ((self.apart - lu) / 20)
        talking = [any(a - 0.2 <= i / HZ < b + 0.2 for a, b in SPOKEN) for i in range(len(said))]
        out = [v + (gain if t else 2 * gain) * m for v, m, t in zip(said, played, talking)]
        if extra:
            a, b = extra
            for i in range(int(a * HZ), int(b * HZ)):
                out[i] += 0.1 * math.sin(2 * math.pi * 1234 * i / HZ)
        return write(name, out)

    def check(self, mixed, asked=15, accepted=None, voice=None, voice_from=0.0):
        return montaje.voice_problems(self.music, voice or self.voice, mixed, asked, accepted, voice_from)

    def assertProblem(self, found, *expected):
        self.assertEqual(len(found), 1, found)
        for part in expected:
            self.assertIn(part, found[0])

    def test_a_good_mix_passes(self):
        found, measures = self.check(self.mix("bien.wav"))
        self.assertEqual(found, [])
        self.assertAlmostEqual(measures["distancia_lu"], 15, delta=0.3)
        self.assertEqual((measures["voz_desfase_s"], measures["musica_desfase_s"]), (0, 0))

    def test_aac_in_an_mp4_passes_and_the_voice_file_can_start_later(self):
        ffmpeg("-i", self.mix("para-aac.wav"), "-c:a", "aac", "-b:a", "192k", path("mezcla.mp4"))
        lead = write("voz-con-entrada.wav", [0.0] * HZ + self.said)
        found, measures = self.check(path("mezcla.mp4"), voice=lead, voice_from=1.0)
        self.assertEqual(found, [], measures)
        self.assertAlmostEqual(measures["distancia_lu"], 15, delta=0.5)

    def test_music_too_close_to_the_voice(self):
        self.assertProblem(self.check(self.mix("cerca.wav", lu=10))[0], "la distancia con la voz", "10.0 LU", "de 14 a 17", "en 0.50 s")

    def test_music_too_far_from_the_voice(self):
        self.assertProblem(self.check(self.mix("lejos.wav", lu=20))[0], "la distancia con la voz", "20.0 LU", "en 0.50 s")

    def test_the_accepted_value_widens_what_is_asked(self):
        mixed = self.mix("aceptado.wav", lu=15)
        self.assertEqual(self.check(mixed, asked=18, accepted=15)[0], [])
        self.assertProblem(self.check(mixed, asked=18)[0], "se pedían 18", "de 17 a 20")

    def test_late_voice(self):
        self.assertProblem(self.check(self.mix("voz-tarde.wav", voice_late=0.1))[0], "la voz suena 0.100 s tarde", "en 0.60 s")

    def test_late_music(self):
        self.assertProblem(self.check(self.mix("musica-tarde.wav", music_late=0.1))[0], "la música suena 0.100 s tarde", "en 0.10 s")

    def test_a_foreign_sound(self):
        self.assertProblem(self.check(self.mix("ajeno.wav", extra=(5.0, 5.9)))[0], "no es ni la voz ni la música", "en 5.00 s")

    def test_silent_voice(self):
        quiet = write("muda.wav", [0.0] * (SECONDS * HZ))
        self.assertProblem(self.check(self.music, voice=quiet)[0], "la voz: está en silencio", "en 0.00 s")

    def test_missing_files_and_streams(self):
        ffmpeg("-f", "lavfi", "-i", "color=s=64x64:d=1", "-c:v", "libx264", path("sin-audio.mp4"))
        found, _ = montaje.voice_problems(path("no-esta.wav"), path("sin-audio.mp4"), self.music, 15)
        self.assertEqual(len(found), 2, found)
        self.assertIn("la música: no existe el archivo no-esta.wav", found[0])
        self.assertIn("la voz: sin-audio.mp4 no tiene pista de audio", found[1])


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

    def test_another_frame_rate_and_missing_stream(self):
        slow = video("lenta.mp4", "-i", self.draft, "-vf", "fps=25")
        self.assertProblem(montaje.image_problems(slow, self.draft)[0], "25 fotogramas por segundo", "en 0.00 s")
        sound = write("solo-audio.wav", [0.0] * HZ)
        self.assertProblem(montaje.image_problems(sound, self.draft)[0], "el vídeo: solo-audio.wav no tiene pista de vídeo")
        self.assertProblem(montaje.image_problems(self.draft, path("no-esta.mp4"))[0], "el borrador: no existe el archivo")


class Draft(unittest.TestCase):
    def test_current_draft(self):
        draft = write("vigente.wav", [0.1] * 100)
        stamp = hashlib.sha256(draft.read_bytes()).hexdigest()
        self.assertEqual(montaje.draft_problems(draft, stamp)[0], [])
        write("vigente.wav", [0.2] * 100)
        found, _ = montaje.draft_problems(draft, stamp)
        self.assertEqual(len(found), 1)
        self.assertIn("ha cambiado desde que se hizo la pieza", found[0])
        self.assertIn(stamp[:12], found[0])
        self.assertIn("no existe", montaje.draft_problems(path("no-esta.mp4"), stamp)[0][0])


if __name__ == "__main__":
    unittest.main()
