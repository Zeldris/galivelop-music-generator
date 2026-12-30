"""Pruebas del sitio que la música deja a la voz, de 1 a 4 kHz (montaje.py, GVMG-31), con los audios sintéticos de test_montaje_voz.py."""
import math
import random
import sys
import types
import unittest
import wave
from array import array
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import comprobador  # noqa: E402
import montaje  # noqa: E402
import test_montaje_voz  # noqa: E402
from test_montaje_voz import BURSTS, HZ, SECONDS, SPOKEN, ffmpeg, path, write  # noqa: E402

setUpModule, tearDownModule = test_montaje_voz.setUpModule, test_montaje_voz.tearDownModule


class Room(test_montaje_voz.Audio):
    """La música de siempre no pasa de 900 Hz."""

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


if __name__ == "__main__":
    unittest.main()
