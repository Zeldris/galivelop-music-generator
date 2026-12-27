"""Pruebas de lo que se mira de la voz sobre la música (montaje.py), con audios sintéticos que hacen ellas mismas."""
import math
import random
import subprocess
import sys
import tempfile
import types
import unittest
import wave
from array import array
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import comprobador  # noqa: E402
import defectos  # noqa: E402
import montaje  # noqa: E402
from test_comprobador import once  # noqa: E402

HZ, SECONDS = 16000, 6
BURSTS = ((0.5, 1.9), (2.8, 4.4))          # cuándo «habla» la voz
SPOKEN = [(0.5, 4.4)]                      # la pausa es corta: cuenta como habla seguida
FOLDER = None


def setUpModule():
    global FOLDER
    FOLDER = tempfile.TemporaryDirectory()
    for name in ("probed", "samples", "loudness", "speech"):         # la voz y la música son las mismas en casi todas
        patch = mock.patch.object(montaje, name, once(getattr(montaje, name)))
        patch.start()
        unittest.addModuleCleanup(patch.stop)


def tearDownModule():
    FOLDER.cleanup()


def path(name):
    return Path(FOLDER.name) / name


def write(name, signal):
    with wave.open(str(path(name)), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(HZ)
        file.writeframes(array("h", [int(v * 32767) if -1 < v < 1 else 32767 if v > 0 else -32767 for v in signal]).tobytes())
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
    """Notas de distinta altura y fuerza que se apagan: no se repiten, así que solo encajan en su sitio. Acaban con un fundido: a pelo es un clic."""
    dice = random.Random(5)
    out, i = [], 0
    while i < SECONDS * HZ:
        pitch, level, size = dice.uniform(200, 900), dice.uniform(0.1, 0.3), dice.choice((2400, 3200, 4800))
        out += [level * math.exp(-k / 3000) * min(1, k / 30, (size - k) / 160) * math.sin(2 * math.pi * pitch * k / HZ) for k in range(size)]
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

    def mix(self, name, lu=15, voice_late=0.0, music_late=0.0, extra=None, said=None, level=None):
        """La mezcla con la música `lu` LU por debajo de la voz mientras se habla, y más alta entre frases, como la del vídeo. `extra` es un pitido
        (desde, hasta, Hz, fuerza); `level(segundo)`, lo que se multiplica además la música."""
        said, played = late(said or self.said, voice_late), late(self.played, music_late)
        gain = 10 ** ((self.apart - lu) / 20)
        first, last = int((SPOKEN[0][0] - 0.2) * HZ), int((SPOKEN[0][1] + 0.2) * HZ)
        out = [v + (gain if first <= i < last else 2 * gain) * m for i, (v, m) in enumerate(zip(said, played))]
        if level:
            out = [v + (x - v) * level(i / HZ) for i, (x, v) in enumerate(zip(out, said))]
        if extra:
            a, b, pitch, force = extra
            for i in range(int(a * HZ), int(b * HZ)):
                out[i] += force * math.sin(2 * math.pi * pitch * i / HZ)
        return write(name, out)

    def without(self, a, b):
        return [0.0 if a <= i / HZ < b else v for i, v in enumerate(self.said)]

    def check(self, mixed, asked=15, accepted=None, voice=None, voice_from=0.0):
        return montaje.voice_problems(self.music, voice or self.voice, mixed, asked, accepted, voice_from)

    def assertProblem(self, found, *expected, also=()):
        """Un solo fallo, el que se espera; `also`, los defectos de sonido que además tiene esa mezcla, en su orden."""
        self.assertEqual(len(found), 1 + len(also), found)
        for line, part in zip(found[1:], also):
            self.assertIn(part, line)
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
        self.assertProblem(self.check(mixed, asked=18)[0], "se pedían 18", "de 17 a 20", "en 0.50 s")

    def test_late_voice(self):
        self.assertProblem(self.check(self.mix("voz-tarde.wav", voice_late=0.1))[0], "la voz suena 0.1 s tarde", "en 0.60 s")

    def test_late_music(self):
        self.assertProblem(self.check(self.mix("musica-tarde.wav", music_late=0.1))[0], "la música suena 0.1 s tarde", "en 0.10 s")

    def test_a_foreign_sound(self):
        self.assertProblem(self.check(self.mix("ajeno.wav", extra=(5.0, 5.9, 1234, 0.1)))[0], "no es ni la voz ni la música", "en 5.00 s")

    def test_silent_voice(self):
        quiet = write("muda.wav", [0.0] * (SECONDS * HZ))
        self.assertProblem(self.check(self.music, voice=quiet)[0], "la voz: está en silencio", "en 0.00 s")

    def test_under_a_tenth_of_a_second_there_is_nothing_to_measure(self):
        short = write("corta.wav", self.said[HZ:HZ + HZ // 20])            # 0,05 s
        found, _ = montaje.voice_problems(short, short, short, 15, None, 0.0)
        self.assertEqual(found, ["la mezcla: ni ella ni la música llegan a 0,1 s, y no se puede medir, en 0.00 s"])

    def test_missing_files_and_streams(self):
        ffmpeg("-f", "lavfi", "-i", "color=s=64x64:d=1", "-c:v", "libx264", path("sin-audio.mp4"))
        found, _ = montaje.voice_problems(path("no-esta.wav"), path("sin-audio.mp4"), self.music, 15)
        self.assertEqual(len(found), 2, found)
        self.assertIn("la música: no existe el archivo no-esta.wav, en 0.00 s", found[0])
        self.assertIn("la voz: sin-audio.mp4 no tiene pista de audio que se pueda leer, en 0.00 s", found[1])

    def test_the_offset_limit(self):
        self.assertEqual(self.check(self.mix("justa.wav", voice_late=0.02))[0], [])
        self.assertProblem(self.check(self.mix("pasada.wav", voice_late=0.021))[0], "la voz suena 0.021 s tarde (se admiten 0.02 s)", "en 0.52 s")

    def test_early_music_is_never_before_the_start(self):
        gain = 10 ** ((self.apart - 15) / 20)
        mixed = write("pronto.wav", [v + gain * m for v, m in zip(self.said, self.played[HZ // 10:] + [0.0] * (HZ // 10))])
        self.assertProblem(self.check(mixed)[0], "la música suena 0.1 s pronto", "en 0.00 s")

    def test_out_of_reach_or_absent(self):
        away = "la mezcla: la voz no está en su sitio ni a 0.5 s de él"
        self.assertProblem(self.check(self.mix("voz-lejos.wav", voice_late=0.7))[0], away, "en 0.50 s")
        self.assertProblem(self.check(self.music)[0], away, "en 0.50 s")
        self.assertProblem(self.check(self.mix("musica-lejos.wav", music_late=0.7))[0], "la mezcla: la música no está en su sitio", "en 0.00 s")

    def test_the_mix_ends_before_or_after_the_music(self):
        whole = self.mix("entera.wav")
        ffmpeg("-i", whole, "-t", 5, path("corta.wav"))
        self.assertProblem(self.check(path("corta.wav"))[0], "acaba 1.00 s antes que la música", "en 5.00 s")
        ffmpeg("-i", whole, "-f", "lavfi", "-i", "sine=d=3", "-filter_complex", "concat=v=0:a=1", path("larga.wav"))
        self.assertProblem(self.check(path("larga.wav"))[0], "acaba 3.00 s después que la música", "en 6.00 s")

    def test_a_stretch_without_music(self):
        for a, b, also in ((4.7, 6, ()), (1.5, 2.8, ("la mezcla: microcorte: la onda se queda quieta 89",))):     # entre las frases no queda nada
            with self.subTest(a):
                mixed = self.mix("sin-musica.wav", level=lambda s: 0 if a <= s < b else 1)
                self.assertProblem(self.check(mixed)[0], "la música falta", "1.3 s en total", f"en {a:.2f} s", also=also)

    def test_a_missing_piece_of_voice(self):
        for a, b in ((3.0, 3.25), (3.05, 3.3)):
            with self.subTest(a):
                found, _ = self.check(self.mix("sin-palabra.wav", said=self.without(a, b)))
                self.assertProblem(found, "la voz falta", f"en {math.ceil(a * 10) / 10:.2f} s")

    def test_a_missing_phrase(self):
        self.assertProblem(self.check(self.mix("sin-frase.wav", said=self.without(2.5, 6)))[0], "la voz falta", "1.6 s en total", "en 2.80 s")

    def test_a_phrase_mixed_differently(self):
        mixed = self.mix("frase.wav", lu=15, level=lambda s: 10 ** (6 / 20) if 2.4 <= s < 4.6 else 1)
        found, _ = self.check(mixed)
        self.assertIn("la mezcla: la música suena 6.0 dB más", found[0])
        self.assertRegex(found[0], r"en (0\.[3-9]|2\.[4-8])0 s$")

    def test_foreign_sounds_that_hid(self):
        cases = {"agudo": (4.7, 5.9, 5000, 0.5), "a caballo de dos ventanas": (4.8, 5.2, 1234, 0.1), "bajo la voz": (1.8, 2.2, 1234, 0.2),
                 "corto": (5.0, 5.2, 1234, 0.5), "clic": (5.1, 5.12, 1234, 0.9), "muy fuerte": (5.0, 5.9, 1234, 0.5)}
        for name, extra in cases.items():
            with self.subTest(name):
                found, _ = self.check(self.mix("escondido.wav", extra=extra))
                self.assertEqual(len(found), 1, found)
                self.assertIn("lleva algo que no es ni la voz ni la música", found[0])
                self.assertAlmostEqual(float(found[0].split(" en ")[-1].split()[0]), extra[0], delta=0.11)

    def test_foreign_sounds_in_one_channel(self):
        beep = write("pitido.wav", [0.3 * math.sin(i / 2) if HZ <= i < 5 * HZ else 0.0 for i in range(SECONDS * HZ)])
        good = self.mix("centro.wav")
        ffmpeg("-i", good, "-i", beep, "-filter_complex", "[0][1]amerge,pan=stereo|c0=c0+c1|c1=c0-c1", path("contrafase.wav"))
        self.assertProblem(self.check(path("contrafase.wav"))[0], "no es ni la voz ni la música", "4.0 s en total", "en 1.00 s",
                           also=("la mezcla: fase: ",))
        ffmpeg("-i", good, "-af", "pan=stereo|c0=c0|c1=0*c0", path("un-canal.wav"))
        self.assertProblem(self.check(path("un-canal.wav"))[0], "no es ni la voz ni la música", "en 0.00 s",
                           also=("la mezcla: fase: ", "la mezcla: canal mudo: el canal derecho"))

    def test_the_defects_of_the_mix(self):
        ffmpeg("-i", self.mix("para-romper.wav"), "-ar", defectos.RATE, "-f", "s16le", path("para-romper.raw"))
        whole, spot = array("h", path("para-romper.raw").read_bytes()), int(5.2 * defectos.RATE)

        def broken(name, change):
            signal = whole[:]
            change(signal)
            path("roto.raw").write_bytes(signal.tobytes())
            ffmpeg("-f", "s16le", "-ar", defectos.RATE, "-ac", 1, "-i", path("roto.raw"), path(name))
            return path(name)

        def click(signal):
            signal[spot] += 9000

        def flat(signal):
            signal[spot:spot + 480] = array("h", [signal[spot]] * 480)
        self.assertProblem(self.check(broken("con-clic.wav", click))[0], "la mezcla: clics: un clic, en 5.2 s")
        found, measures = self.check(broken("parada.wav", flat))
        self.assertIn("la mezcla: microcorte: la onda se queda quieta 10.0 ms en medio del sonido, en 5.2 s", found)
        self.assertEqual(measures["defectos_mezcla"]["quieto"], 480)

    def test_the_defects_are_said_even_without_a_voice_to_look_at(self):
        mixed = self.mix("sin-voz-que-mirar.wav", level=lambda s: 0 if 1.5 <= s < 2.8 else 1)
        found, _ = montaje.voice_problems(self.music, path("no-esta.wav"), mixed, 15)
        self.assertProblem(found, "la voz: no existe", also=("la mezcla: microcorte: ",))

    def test_a_silence_the_brief_asks_for_is_not_a_defect(self):
        mixed = self.mix("silencio-pedido.wav", level=lambda s: 0 if 1.5 <= s < 2.8 else 1)
        self.assertEqual(montaje.mix_defects(mixed, [{"desde_s": 1.5, "hasta_s": 2.8, "tipo": "cero"}])[0], [])

    def test_a_hole_in_the_voice_under_a_silence_of_the_music(self):
        def hole(second):
            return 0 if 1.5 <= second < 1.52 else 1
        said = [v * hole(i / HZ) for i, v in enumerate(self.said)]
        mixed = self.mix("hueco-en-la-voz.wav", said=said, level=lambda s: 0 if s < 2.8 else 1)
        found, _ = montaje.mix_defects(mixed, [{"desde_s": 0, "hasta_s": 2.8, "tipo": "cero"}])
        self.assertTrue(any("la mezcla: microcorte: " in line and "en 1.5 s" in line for line in found), found)

    def test_what_cannot_be_seen_in_a_compressed_mix_is_said(self):
        good = self.mix("guardada.wav")
        for name, options, reason in (("guardada.m4a", ("-ar", 48000, "-c:a", "aac", "-b:a", "192k"), "va en aac"),
                                      ("a-44100.wav", ("-ar", 44100, "-c:a", "pcm_s24le"), "está a 44100 Hz"),
                                      ("a-48000.wav", ("-ar", 48000, "-c:a", "pcm_s24le"), None),
                                      ("a-48000.flac", ("-ar", 48000,), None)):
            with self.subTest(name):
                ffmpeg("-i", good, "-af", "afade=t=out:st=5.9:d=0.1", *options, path(name))       # a pelo, el final del AAC es un clic
                found, measures = self.check(path(name))
                self.assertEqual(found, [])
                blind = measures["defectos_mezcla"].get("sin_mirar")
                if reason:
                    self.assertEqual(blind["defectos"], ["clics", "recortes", "microcortes"])
                    self.assertIn(reason, blind["motivo"])
                else:
                    self.assertIsNone(blind)

    def test_defects_that_cannot_be_looked_at(self):
        mixed = self.mix("no-se-mira.wav")
        for error, shown in ((MemoryError(), "no hay memoria"), (ValueError("x"), "x"),
                             (subprocess.CalledProcessError(1, ["ffmpeg"], stderr=b"No such filter\n"), "No such filter")):
            with self.subTest(shown), mock.patch.object(defectos, "Sound", side_effect=error):
                found, _ = montaje.voice_problems(self.music, path("no-esta.wav"), mixed, 15)
                self.assertProblem(found, "la voz: no existe", also=(f"la mezcla: defectos: no se han podido mirar: {shown}",))

    def test_peaks_over_full_scale_after_aac_are_not_clipping(self):
        loud = write("fuerte.wav", [0.98 * math.sin(2 * math.pi * 200 * k / HZ) * min(1, k / 400) for k in range(SECONDS * HZ)])
        ffmpeg("-i", loud, "-af", f"aresample={defectos.RATE},aformat=sample_fmts=flt,volume=1.5", "-c:a", "aac", "-b:a", "192k", path("fuerte.mp4"))
        ffmpeg("-i", path("fuerte.mp4"), "-c:a", "pcm_s24le", path("recortada.wav"))
        self.assertEqual([line for line in montaje.mix_defects(path("fuerte.mp4"), ())[0] if "recorte" in line], [])
        self.assertIn("la mezcla: recorte: ", " ".join(montaje.mix_defects(path("recortada.wav"), ())[0]))

    def test_a_fraction_of_a_sample_is_not_a_foreign_sound(self):
        for name, delay in (("media", 1 / HZ), ("cuarto", 0.5 / HZ)):
            with self.subTest(name):
                # A 96 kHz un retraso de tres muestras es un cuarto de las de 8 kHz.
                ffmpeg("-i", self.voice, "-af", f"aresample=96000,adelay={round(delay * 96000)}S,aresample={HZ}", "-t", SECONDS, path("fina.wav"))
                with wave.open(str(path("fina.wav"))) as file:
                    said = [v / 32767 for v in array("h", file.readframes(SECONDS * HZ))]
                found, measures = self.check(self.mix("fraccion.wav", said=said + [0.0] * (SECONDS * HZ - len(said))))
                self.assertEqual(found, [], measures)

    def test_the_highs_are_lost(self):
        ffmpeg("-i", self.mix("con-agudos.wav"), "-ar", "8000", path("sin-agudos.wav"))
        self.assertProblem(self.check(path("sin-agudos.wav"))[0], "la mezcla: le faltan agudos", "se admiten 5", "en 0.50 s")

    def test_too_little_voice_to_measure(self):
        said = [v if i / HZ < 0.8 else 0.0 for i, v in enumerate(self.said)]
        self.assertProblem(self.check(self.mix("breve.wav", said=said), voice=write("breve-voz.wav", said))[0],
                           "solo se habla 0.30 s", "no se puede medir", "en 0.50 s")

    # --- El sitio para la voz, de 1 a 4 kHz (GVMG-31). La música de siempre no pasa de 900 Hz.

    def spoken(self, name="voz-con-cuerpo.wav", until=SECONDS, lead=0.0):
        """Una voz como la grabada, con casi todo abajo: de 1 a 4 kHz tiene unos 20 dB menos que en total. Devuelve (archivo, señal sin `lead`)."""
        said = [0.25 * v + (0.3 * math.sin(2 * math.pi * 250 * i / HZ) if any(a <= i / HZ < b for a, b in BURSTS) else 0.0) if i / HZ < until else 0.0
                for i, v in enumerate(self.said)]
        return write(name, [0.0] * int(lead * HZ) + said), said

    def loaded(self, name, force, a=0.0, b=SECONDS, played=None, until=SECONDS):
        """La música con un pitido de 2000 Hz de fuerza `force` de `a` a `b`, y su mezcla a 15 LU bajo la voz: (música, mezcla, voz)."""
        voice, said = self.spoken(f"voz-{name}", until)
        played = [v + (force * math.sin(2 * math.pi * 2000 * i / HZ) if a <= i / HZ < b else 0.0) for i, v in enumerate(played or self.played)]
        music = write(name, played)
        heard = BURSTS[:1] if until < SECONDS else SPOKEN
        gain = 10 ** ((montaje.loudness(voice, heard) - montaje.loudness(music, heard) - 15) / 20)
        return music, write("mezcla-" + name, [v + gain * m for v, m in zip(said, played)]), voice

    def room(self, music, mixed, voice, accepted=None, voice_from=0.0):
        return montaje.voice_problems(music, voice, mixed, 15, None, voice_from, (), accepted)

    def test_room_for_the_voice(self):
        found, measures = self.room(*self.loaded("sitio.wav", 0.0))
        self.assertEqual(found, [], measures)
        self.assertGreater(measures["voz_1a4k_db"], montaje.ROOM_DB + 5)

    def test_music_loaded_from_1_to_4_khz(self):
        found, measures = self.room(*self.loaded("cargada.wav", 0.5))
        worst, whole = measures["voz_1a4k_db"], measures["voz_1a4k_global_db"]
        self.assertLess(worst, montaje.ROOM_DB)
        self.assertProblem(found, f"de 1 a 4 kHz la voz saca {worst:.1f} dB a la música en el peor tramo", "y hacen falta 3;",
                           f"en todo lo hablado, {whole:.1f} dB", f"entre {measures['voz_1a4k_peor_s']:.2f} y ", "s de la mezcla")

    def test_one_loaded_stretch_fails_although_the_whole_passes(self):
        mixed = self.loaded("un-tramo.wav", 0.2, 2.8, 4.4)
        _, measures = self.room(*mixed)
        worst, whole = measures["voz_1a4k_db"], measures["voz_1a4k_global_db"]
        self.assertGreater(whole, worst + 0.5)
        self.assertProblem(self.room(*mixed, accepted=round((worst + whole) / 2, 1))[0], "el sitio para la voz",
                           f"entre {measures['voz_1a4k_peor_s']:.2f} y ")
        self.assertGreater(measures["voz_1a4k_peor_s"], 1.0)

    def test_the_accepted_room(self):
        mixed = self.loaded("aceptada.wav", 0.5)
        worst = self.room(*mixed)[1]["voz_1a4k_db"]
        self.assertEqual(self.room(*mixed, accepted=worst)[0], [])
        self.assertProblem(self.room(*mixed, accepted=worst + 1)[0], f"saca {worst:.1f} dB",
                           f"hacen falta {worst + 1:g}, lo aceptado (sin la excepción, 3)")
        self.assertProblem(self.room(*mixed, accepted=6)[0], "y hacen falta 3;")     # una excepción no endurece el límite

    def test_a_voice_with_nothing_from_1_to_4_khz(self):
        low = path("voz-grave.wav")
        ffmpeg("-i", self.voice, "-af", ",".join(["lowpass=f=200"] * 6) + ",volume=4", low)
        with wave.open(str(low)) as file:
            said = [v / 32767 for v in array("h", file.readframes(SECONDS * HZ))]
        gain = 10 ** ((montaje.loudness(low, SPOKEN) - montaje.loudness(self.music, SPOKEN) - 15) / 20)
        found, measures = self.room(self.music, write("mezcla-grave.wav", [v + gain * m for v, m in zip(said, self.played)]), low)
        said_so = [line for line in found if "la voz no tiene casi nada de 1 a 4 kHz, y no se puede medir, en 0." in line]
        self.assertEqual(len(said_so), 1, found)
        self.assertNotIn("voz_1a4k_db", measures)
        self.assertIn("distancia_lu", measures)

    def test_music_mute_while_it_is_spoken(self):
        played = [0.0 if 2.5 <= i / HZ < 4.6 else v for i, v in enumerate(self.played)]
        found, measures = self.room(*self.loaded("muda-un-rato.wav", 0.5, 0, 2.5, played), accepted=-40)
        self.assertEqual([line for line in found if "el sitio para la voz" in line], [], found)
        self.assertLess(measures["voz_1a4k_db"], montaje.ROOM_CAP)
        nothing = self.loaded("muda-mientras-se-habla.wav", 0.0, played=[0.0] * (5 * HZ) + self.played[:HZ])
        self.assertIn("no se puede separar la voz de la música", " ".join(self.room(*nothing)[0]))

    def test_the_room_with_a_voice_that_starts_later_in_its_file(self):
        music, mixed, voice = self.loaded("entrada.wav", 0.5)
        lead = self.spoken("voz-con-entrada-1a4k.wav", lead=1.0)[0]
        found, measures = self.room(music, mixed, lead, voice_from=1.0)
        self.assertProblem(found, "el sitio para la voz", f"entre {measures['voz_1a4k_peor_s']:.2f} y ")
        self.assertAlmostEqual(measures["voz_1a4k_db"], self.room(music, mixed, voice)[1]["voz_1a4k_db"], delta=0.3)

    def test_speech_shorter_than_the_window(self):
        found, measures = self.room(*self.loaded("habla-corta.wav", 0.5, until=1.9))
        self.assertProblem(found, "el sitio para la voz", "entre 0.50 y 1.90 s de la mezcla")
        self.assertEqual(measures["voz_1a4k_db"], measures["voz_1a4k_global_db"])

    # Palabras sueltas: habla seguida hasta los 3,5 s; dos palabras con pausas que no cortan el tramo; una sola y un «mm» grave, con pausas que sí.
    WORDS = ((0.5, 3.5), (4.9, 5.3), (6.7, 7.1), (8.7, 9.1))
    HUM = (10.8, 11.3)

    def words(self, name, force=0.02, tone=None, boost=None, hum=False, soft=None):
        """La voz de `WORDS` (y de `HUM`, con `hum`) y una música con un pitido de 2000 Hz de fuerza `force`, o `tone` (desde, hasta, fuerza) además. `boost`
        (desde, hasta, veces) es lo que sube la música en la mezcla, a 15 LU bajo la voz, y `soft` (desde, hasta, dB) lo que baja ahí la voz en ella.
        Devuelve (música, mezcla, voz)."""
        dice, size = random.Random(7), 2 * SECONDS * HZ
        said = [0.0] * size
        for a, b in self.WORDS:
            for i in range(round(a * HZ), round(b * HZ)):
                said[i] = 0.06 * dice.uniform(-1, 1) + 0.3 * math.sin(2 * math.pi * 250 * i / HZ)
        first, last = (round(t * HZ) for t in self.HUM) if hum else (0, 0)
        for i in range(first, last):
            said[i] = 0.3 * min(1, (i - first) / 800, (last - i) / 800) * math.sin(2 * math.pi * 250 * i / HZ)
        a, b, more = tone or (0, 0, 0)
        played = [v + (force + (more if a <= i / HZ < b else 0)) * math.sin(2 * math.pi * 2000 * i / HZ) for i, v in enumerate(self.played * 2)]
        voice, music = write("palabras-voz.wav", said), write(name, played)
        heard = [*self.WORDS, *([self.HUM] if hum else [])]
        gain = 10 ** ((montaje.loudness(voice, heard) - montaje.loudness(music, heard) - 15) / 20)
        a, b, times = boost or (0, 0, 1)
        c, d, down = soft or (0, 0, 0)
        mixed = [v * 10 ** (-(down if c <= i / HZ < d else 0) / 20) + gain * (times if a <= i / HZ < b else 1) * m
                 for i, (v, m) in enumerate(zip(said, played))]
        return music, write("mezcla-" + name, mixed), voice

    def test_a_short_word_between_pauses_is_judged(self):
        found, measures = self.room(*self.words("palabra-tapada.wav", tone=(6.2, 7.6, 0.6)))
        self.assertLess(measures["voz_1a4k_db"], montaje.ROOM_DB, found)
        said_so = [line for line in found if "el sitio para la voz" in line]
        self.assertEqual(len(said_so), 1, found)
        start, end = map(float, said_so[0].split("entre ")[1].split(" s de la mezcla")[0].split(" y "))
        self.assertTrue(start < 6.7 < end, said_so)

    def test_a_hum_with_nothing_in_the_band_is_not_judged_alone(self):
        found, measures = self.room(*self.words("mm.wav", tone=(10.3, 11.8, 0.3), hum=True))
        self.assertEqual([line for line in found if "el sitio para la voz" in line], [], found)
        self.assertGreater(measures["voz_1a4k_db"], montaje.ROOM_DB)
        self.assertAlmostEqual(measures["voz_1a4k_sin_juzgar_s"], self.HUM[1] - self.HUM[0], delta=0.11)

    def test_the_music_counts_with_the_gain_it_has_in_each_part(self):
        plain = self.room(*self.words("igual.wav"))[1]["voz_1a4k_db"]
        found, measures = self.room(*self.words("subida.wav", boost=(8.2, 9.6, 4)))
        self.assertGreater(plain, measures["voz_1a4k_db"] + 3, found)
        self.assertIn("el sitio para la voz", " ".join(found))

    def test_the_voice_counts_with_the_gain_it_has_in_each_part(self):
        for more, fails in ((0.018, True), (0.005, False)):
            with self.subTest(more):
                loud = {"tone": (1.5, 3.5, more)}
                plain = self.room(*self.words("frase-igual.wav", **loud))[1]["voz_1a4k_db"]
                found, measures = self.room(*self.words("frase-floja.wav", soft=(1.5, 3.5, 2.5), **loud))
                self.assertGreater(plain, montaje.ROOM_DB)
                self.assertAlmostEqual(measures["voz_1a4k_db"], plain - 2.5, delta=0.3)
                self.assertEqual([line.split(":")[0] for line in found], ["el sitio para la voz"] if fails else [], measures)

    def test_the_checker_passes_the_accepted_room(self):
        args = types.SimpleNamespace(voz="v", con_voz="c", audio="a", voz_desde=None, video=None, borrador=None, huella_borrador=None)
        for accepted, last in (({"voz_1a4k_db": {"valor": 2}}, [(), 2]), ({}, [()])):
            piece = {"uso": "bajo-voz", "lu_bajo_la_voz": 18, "silencios": (), "aceptado": accepted}
            with self.subTest(accepted), mock.patch.object(montaje, "voice_problems", return_value=([], {})) as asked:
                comprobador.montage_problems(args, piece)
                self.assertEqual(list(asked.call_args.args[6:]), last)

    def test_the_room_that_cannot_be_looked_at_keeps_the_rest(self):
        with mock.patch.object(montaje, "band_parts", side_effect=montaje.Unreadable("ffmpeg: no ha podido leer, en 0.00 s")):
            found, measures = self.check(self.mix("cerca-sin-banda.wav", lu=10))
        self.assertEqual(len(found), 2, found)
        self.assertIn("la distancia con la voz", found[0])
        self.assertIn("ffmpeg: no ha podido leer", found[1])
        self.assertIn("distancia_lu", measures)

    def test_a_title_in_another_encoding(self):
        ffmpeg("-i", self.voice, "-metadata", "title=x", path("titulo.wav"))
        data = bytearray(path("titulo.wav").read_bytes())
        data[data.index(b"INAM") + 8] = 0xF3
        path("titulo.wav").write_bytes(data)
        self.assertEqual(self.check(self.mix("con-titulo.wav"), voice=path("titulo.wav"))[0], [])

    def test_a_voice_track_that_starts_late_in_its_file(self):
        ffmpeg("-f", "lavfi", "-i", "color=s=64x64:d=6", "-itsoffset", "0.5", "-i", self.voice, "-map", "0:v", "-map", "1:a", "-c:a", "pcm_s16le",
               path("voz.mov"))
        found, measures = self.check(self.mix("con-hueco.wav", voice_late=0.5), voice=path("voz.mov"))
        self.assertEqual(found, [])
        shifted = [(a + 0.5, b + 0.5) for a, b in SPOKEN]
        expected = 15 + montaje.loudness(self.music, SPOKEN) - montaje.loudness(self.music, shifted)
        self.assertEqual(measures["tramos_con_voz_s"], [[1.0, 4.9]])
        self.assertAlmostEqual(measures["distancia_lu"], expected, delta=0.1)

    def test_a_second_out_of_the_voice(self):
        mixed = self.mix("fuera.wav")
        self.assertProblem(self.check(mixed, voice_from=-1)[0], "la voz: se pide desde -1 s", "en 0.00 s")
        self.assertProblem(self.check(mixed, voice_from=50)[0], "la voz: su archivo acaba antes del segundo 50", "en 0.00 s")


if __name__ == "__main__":
    unittest.main()
