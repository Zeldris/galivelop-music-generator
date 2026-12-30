"""Pruebas de los defectos de sonido (defectos.py, GVMG-30): cada uno con un audio que lo tiene y otro sano parecido."""
import json
import math
import random
import subprocess
import sys
import unittest
import wave
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import comprobador  # noqa: E402
import defectos  # noqa: E402
import test_comprobador as shared  # noqa: E402

RATE = 48000
setUpModule, tearDownModule = shared.setUpModule, shared.tearDownModule


def tone(seconds, freq=220, amp=0.3, fade=0.01):
    """Un seno que entra y sale con un fundido de `fade` segundos."""
    count, ramp = round(seconds * RATE), round(fade * RATE)
    return [amp * math.sin(2 * math.pi * freq * k / RATE) * (min(1, k / ramp, (count - 1 - k) / ramp) if ramp else 1) for k in range(count)]


def add(*signals):
    return [sum(values) for values in zip(*signals)]


def pack(left, right=None):
    right = left if right is None else right
    return b"".join(max(-8388608, min(8388607, round(v * 8388607))).to_bytes(3, "little", signed=True)
                    for pair in zip(left, right) for v in pair)


def said(measure, raw):
    return measure(defectos.Sound(raw))[0]


def at(second):
    return round(second * RATE)


class Case(unittest.TestCase):
    def one(self, found, *expected):
        self.assertEqual(len(found), 1, found)
        for part in expected:
            self.assertIn(part, found[0])


class Clicks(Case):
    def clicked(self, *seconds, channel=None):
        sides = [tone(3), tone(3)]
        for second in seconds:
            for c in (0, 1) if channel is None else (channel,):
                sides[c][at(second)] += 0.2
        return said(defectos.clicks, pack(*sides))

    def test_healthy(self):
        self.assertEqual(said(defectos.clicks, pack(tone(3))), [])

    def test_in_the_middle_and_at_both_ends(self):
        for second, shown in ((1.5, "en 1.5 s"), (0.0005, "en 0 s"), (2.9995, "en 3 s")):
            with self.subTest(second):
                self.one(self.clicked(second), "clics: un clic", shown)
                self.assertNotIn("canal", self.clicked(second)[0])

    def test_one_channel_says_which(self):
        self.one(self.clicked(1.5, channel=1), "en el canal derecho", "en 1.5 s")

    def test_several(self):
        self.one(self.clicked(0.7, 1.5, 2.2), "3 clics", "el primero en 0.7 s")

    def test_clicks_that_hide_each_other(self):
        for count in (2, 20):
            with self.subTest(count):
                self.one(self.clicked(*(1.5 + k / 1000 for k in range(count))), "clics: un clic", "en 1.5 s")

    def test_a_burst_of_noise(self):
        dice = random.Random(1)
        for seconds in (0.002, 0.005):
            with self.subTest(seconds):
                wave = tone(3)
                for k in range(at(1), at(1 + seconds)):
                    wave[k] += dice.uniform(-0.2, 0.2)
                self.one(said(defectos.clicks, pack(wave)), "clics: un clic", "en 1 s")

    def test_a_hole_too_short_for_a_microcut(self):
        for samples in (20, 40, 47):
            with self.subTest(samples):
                wave = tone(3)
                wave[at(1.001):at(1.001) + samples] = [0.0] * samples
                self.one(said(defectos.clicks, pack(wave)), "clics: un clic", "en 1 s")

    def test_a_square_wave_is_a_timbre(self):
        square = [0.0] * at(2)
        for n in range(1, 16000 // 55, 2):
            square = [v + 0.3 / n * math.sin(2 * math.pi * 55 * n * k / RATE) for k, v in enumerate(square)]
        self.assertEqual(said(defectos.clicks, pack([v * min(1, k / 480, (at(2) - 1 - k) / 480) for k, v in enumerate(square)])), [])

    def saw(self, freq, seconds):
        """Una sierra con armónicos hasta 12 kHz: un solo flanco por periodo."""
        return add(*(tone(seconds, freq * n, 0.2 / n, 0.002) for n in range(1, int(12000 / freq) + 1)))

    def test_a_low_sawtooth_is_a_timbre(self):
        for freq in (31, 41.2):
            with self.subTest(freq):
                self.assertEqual(said(defectos.clicks, pack(self.saw(freq, 1))), [])

    def test_short_notes_of_a_sawtooth(self):
        for freq, seconds in ((41.2, 0.09), (55, 0.06), (82.4, 0.06)):
            with self.subTest(freq):
                self.assertEqual(said(defectos.clicks, pack((self.saw(freq, seconds) + [0.0] * at(0.14)) * 4)), [])

    def test_clicks_that_repeat_are_not_a_timbre(self):
        for count, gap in ((60, 0.001), (30, 0.002)):
            with self.subTest(count):
                self.one(self.clicked(*(1.5 + k * gap for k in range(count))), "clics: un clic", "en 1.5")
        self.one(self.clicked(*(1 + k * 0.05 + d for k in range(3) for d in (0, 0.001))), "3 clics", "el primero en 1 s")

    def kick(self, attack, bed, cut=False):
        """Bombos de 150 a 50 Hz en fase cero, con `attack` muestras de rampa, sobre un acorde de fuerza `bed`; `cut`, uno se corta a pelo por dentro."""
        wave = [bed * v for v in music(3)]
        for start in (0.5, 1.3, 2.1):
            turn = 0.0
            for k in range(at(0.4)):
                value = 0.6 * math.sin(turn) * math.exp(-k / 5000) * min(1, k / attack if attack else 1, (at(0.4) - k) / 480)
                turn += 2 * math.pi * (50 + 100 * math.exp(-k / 1500)) / RATE
                if not (cut and start == 1.3 and k >= 4500):
                    wave[at(start) + k] += value
        return pack([v * min(1, k / 480, (len(wave) - 1 - k) / 480) for k, v in enumerate(wave)])

    def test_a_kick_without_attack_is_not_a_click(self):
        for attack in (0, 24, 48, 96):
            for bed in (0, 0.2):
                with self.subTest(attack=attack, bed=bed):
                    raw = self.kick(attack, bed)
                    self.assertEqual(said(defectos.clicks, raw) + said(defectos.stillness, raw), [])

    def test_a_kick_cut_inside_is(self):
        for bed in (0, 0.2):
            with self.subTest(bed):
                self.one(said(defectos.clicks, self.kick(48, bed, cut=True)), "clics: un clic", "en 1.39 s")


class Stillness(Case):
    def clipped(self, limit, volume):
        wave = tone(3, 440, 0.5)
        wave[at(1):] = [max(-limit, min(limit, v)) for v in wave[at(1):]]
        return said(defectos.stillness, pack([v * volume for v in wave]))

    def test_clipping_survives_a_volume_change(self):
        self.one(self.clipped(0.45, 0.4), "recorte", "veces, la primera en 1 s")
        self.assertEqual(self.clipped(0.5, 0.4), [])

    def test_clipping_in_one_channel(self):
        flat = tone(3, 440, 0.5)
        flat[at(2):at(2) + 6] = [0.49] * 6
        self.one(said(defectos.stillness, pack(tone(3, 440, 0.5), flat)), "recorte", "en el canal derecho", "6 muestras", "en 2 s")

    def test_low_pure_tones_are_not_flat(self):
        for freq in (30, 40, 50):
            for amp in (0.05, 0.5):
                with self.subTest(freq=freq, amp=amp):
                    self.assertEqual(said(defectos.stillness, pack(tone(2, freq, amp))), [])

    def dropout(self, samples):
        wave = tone(3)
        wave[at(1):at(1) + samples] = [0.0] * samples
        return said(defectos.stillness, pack(wave))

    def test_dropout(self):
        self.one(self.dropout(96), "microcorte", "2.0 ms", "en 1 s")
        self.assertEqual(self.dropout(40), [])           # más corto, lo ve `clicks`
        self.one(self.dropout(49), "microcorte", "en 1 s")

    def staccato(self, enter, leave, freq=220):
        """Notas de 0,15 s con 100 ms a cero entre una y otra."""
        note = [0.3 * math.sin(2 * math.pi * freq * k / RATE + 1) * min(1, k / enter if enter else 1, (at(0.15) - k) / leave if leave else 1)
                for k in range(at(0.15))]
        return said(defectos.stillness, pack((note + [0.0] * at(0.1)) * 6))

    def test_notes_with_a_fade_are_not_microcuts(self):
        for freq in (50, 220, 1000):
            for ms in (2, 5, 20):
                with self.subTest(freq=freq, ms=ms):
                    self.assertEqual(self.staccato(ms * 48, ms * 48, freq), [])

    def test_only_cut_at_both_sides_is_a_microcut(self):
        self.assertEqual(self.staccato(0, 96), [])
        self.assertEqual(self.staccato(96, 0), [])
        for freq in (50, 220, 1000):
            with self.subTest(freq):
                self.one(self.staccato(0, 0, freq), "microcorte: la onda se queda quieta 100", "5 veces, la primera en 0.15 s")

    def test_a_microcut_that_went_through_another_rate(self):
        wave = add(*(tone(3, freq, 0.12) for freq in (217.3, 331.7, 1013.9)))
        wave[at(1):at(1.02)] = [0.0] * at(0.02)
        raw = subprocess.run(["ffmpeg", "-v", "error", "-f", "s24le", "-ar", "48000", "-ac", "2", "-i", "-", "-af", "aresample=44100,aresample=48000",
                              "-f", "s24le", "-"], input=pack(wave), capture_output=True, check=True).stdout
        self.one(said(defectos.stillness, raw), "microcorte", "en 1 s")

    def test_digital_silence_next_to_an_entry(self):
        for fade in (0.01, 0):
            with self.subTest(fade=fade):
                self.assertEqual(said(defectos.stillness, pack([0.0] * at(1) + tone(1, fade=fade) + [0.0] * at(1))), [])

    def test_a_silence_the_brief_asks_for_is_not_a_microcut(self):
        raw = pack(tone(1, fade=0) + [0.0] * at(0.5) + tone(1, fade=0))
        asked = [{"desde_s": 1, "hasta_s": 1.5, "tipo": "cero"}]
        self.assertEqual(defectos.stillness(defectos.Sound(raw), asked)[0], [])
        for other in ([], [asked[0] | {"tipo": "cola"}], [asked[0] | {"desde_s": 1.6, "hasta_s": 2}]):
            with self.subTest(other):
                self.one(defectos.stillness(defectos.Sound(raw), other)[0], "microcorte: la onda se queda quieta 500", "en 1 s")

    def test_a_hole_inside_a_longer_silence_is_a_microcut(self):
        wave = tone(3)                                   # la voz, que sigue sonando mientras la música calla
        wave[at(1):at(1.02)] = [0.0] * at(0.02)
        asked = [{"desde_s": 0, "hasta_s": 2.5, "tipo": "cero"}]
        self.one(defectos.stillness(defectos.Sound(pack(wave)), asked)[0], "microcorte: la onda se queda quieta 20.0 ms", "en 1 s")


class Edges(Case):
    def edges(self, wave, final="corte", right=None):
        return defectos.edges(defectos.Sound(pack(wave, right)), final)[0]

    def test_a_short_fade_is_enough(self):
        self.assertEqual(self.edges(tone(1, fade=0.005)), [])

    def test_starts_and_ends_with_a_snap(self):
        crest = [0.3 * math.cos(2 * math.pi * 220 * k / RATE) for k in range(RATE)]
        fade = [a * min(1, (RATE - 1 - k) / 480) for k, a in enumerate(crest)]
        self.one(self.edges(fade), "borde: empieza", "en 0 s")
        end = [a * min(1, k / 480) for k, a in enumerate(crest)]
        self.one(self.edges(end), "borde: acaba", "en 1 s")
        self.one(self.edges(tone(1), right=end), "en el canal derecho")

    def test_a_loop_with_only_one_faded_end(self):
        crest = [0.3 * math.cos(2 * math.pi * 220 * k / RATE) for k in range(RATE)]
        self.assertEqual(self.edges(crest, "bucle"), [])                 # se une en la cresta
        for fade in (0.02, 0.1):
            with self.subTest(fade):
                begins = [v * min(1, (RATE - 1 - k) / at(fade)) for k, v in enumerate(crest)]
                self.one(self.edges(begins, "bucle"), "borde: empieza", "en 0 s")
                self.one(self.edges(begins[::-1], "bucle"), "borde: acaba", "en 1 s")
                self.one(self.edges(crest, "bucle", begins), "borde: empieza", "en el canal derecho")


class Phase(Case):
    def test_total_antiphase(self):
        wave = tone(3)
        self.one(said(defectos.phase, pack(wave, [-v for v in wave])), "fase", "en todo el audio", "en 0 s")
        self.assertEqual(said(defectos.phase, pack(wave, [0.7 * v for v in wave])), [])

    def test_one_second_of_antiphase(self):
        wave = tone(12)
        right = list(wave)
        right[at(5):at(6)] = [-v for v in wave[at(5):at(6)]]
        self.one(said(defectos.phase, pack(wave, right)), "fase", "en 1 s (máximo 6)", "en 5 s")

    def test_one_second_of_antiphase_in_the_bass(self):
        high, low = tone(12, 440, 0.2), tone(12, 50, 0.2)
        right = [-v if at(5) <= k < at(6) else v for k, v in enumerate(low)]
        self.one(said(defectos.bass, pack(add(high, low), add(high, right))), "graves", "en 1 s (máximo 3)", "en 5")

    def test_no_minus_zero(self):
        wave = tone(3, 50)
        _, measures = defectos.common_problems(pack(wave))
        self.assertNotIn("-0.0", json.dumps([measures, defectos.bass(defectos.Sound(pack(wave)))[1]]))

    def test_bass_only(self):
        low, high = tone(3, 50, 0.1), tone(3, 440, 0.3)
        raw = pack(add(high, low), add(high, [-v for v in low]))
        self.assertEqual(said(defectos.phase, raw), [])
        self.one(said(defectos.bass, raw), "graves", "por debajo de 120 Hz", "en 0 s")
        self.assertEqual(said(defectos.bass, pack(add(high, low))), [])


class Mute(Case):
    def silenced(self, first, end, channel=1):
        sides = [tone(3), tone(3)]
        sides[channel][at(first):at(end)] = [0.0] * (at(end) - at(first))
        return said(defectos.mute, pack(*sides))

    def test_a_hole_in_one_channel(self):
        self.one(self.silenced(2, 2.5), "canal mudo: el canal derecho", "0.50 s", "en 2 s")
        self.assertEqual(self.silenced(2, 2.1), [])

    def test_a_whole_channel_at_zero(self):
        found, measures = defectos.common_problems(pack([0.0] * at(3), tone(3)))
        self.assertTrue(any("canal mudo: el canal izquierdo" in line for line in found), found)
        self.assertEqual(measures["canal_mudo_s"], 3.0)


class Short(Case):
    def test_shorter_than_the_windows(self):
        for seconds in (0.005, 0.4, 1):
            with self.subTest(seconds):
                self.assertEqual(defectos.common_problems(pack(tone(seconds, fade=0.001)))[0], [])
        wave = tone(0.4)
        self.one(said(defectos.phase, pack(wave, [-v for v in wave])), "fase")

    def test_nothing_but_zeros(self):
        self.one(defectos.common_problems(pack([0.0] * 100))[0], "todas las muestras son 0")


def music(seconds):
    """Tres tonos que no dan vueltas enteras: pegar el final al principio a pelo rompe la onda."""
    return add(*(tone(seconds, freq, 0.12, fade=0) for freq in (217.3, 331.7, 1013.9)))


class Seam(Case):
    def seam(self, wave, **changes):
        """(todos los fallos de defectos, medidas); lo demás que diga el comprobador no viene a cuento."""
        name = f"bucle-{self.id()}-{len(list(Path(shared.FOLDER.name).iterdir()))}.wav"
        path = shared.write(name, [max(-8388608, min(8388607, round(v * 8388607))) for v in wave])
        piece = shared.bare(final="bucle", segundos=len(wave) / RATE, **changes)
        with mock.patch.object(defectos, "defect_problems", side_effect=defectos.defect_problems) as asked:
            _, measures = comprobador.audio_problems(path, piece)
        return defectos.defect_problems(*asked.call_args.args)[0], measures["defectos"]

    def crossfaded(self):
        source, fade = music(4.3), at(0.3)
        wave = source[:at(4)]
        wave[:fade] = [source[at(4) + k] * math.cos(math.pi / 2 * k / fade) + source[k] * math.sin(math.pi / 2 * k / fade) for k in range(fade)]
        return wave

    def test_crossfaded_loop_passes(self):
        found, measures = self.seam(self.crossfaded())
        self.assertEqual(found, [])
        self.assertLess(measures["costura"]["caida_db"], 12)

    def test_a_loop_that_joins_at_a_crest_passes(self):
        wave = [0.3 * math.cos(2 * math.pi * 220 * k / RATE) for k in range(at(4))]
        self.assertEqual(self.seam(wave)[0], [])

    def test_cut_raw_has_a_click(self):
        self.one(self.seam(music(4))[0], "un clic en la unión", "en 4 s")

    def test_faded_to_zero_at_both_ends(self):
        wave = tone(4, 220, 0.3, fade=0.3)
        self.one(self.seam(wave)[0], "hay un hueco", "en 4 s")

    def test_a_band_that_drops(self):
        wave = self.crossfaded()
        wave[:at(0.2)] = [v * min(1, 0.05 + max(k - at(0.15), 0) / at(0.05)) for k, v in enumerate(wave[:at(0.2)])]
        found = self.seam(wave)[0]
        self.assertTrue(any("cae" in line and "en 4 s" in line for line in found), found)

    def test_a_declared_silence_on_an_edge_is_not_looked_at(self):
        for first, end in ((0, 0.5), (3.5, 4)):
            with self.subTest(first):
                asked = [{"desde_s": first, "hasta_s": end, "tipo": "cola"}]
                found, measures = self.seam(tone(4, 220, 0.3, fade=0.3), silencios=asked)       # sin declararlo es un hueco
                self.assertEqual(found, [])
                self.assertNotIn("costura", measures)
                self.one(self.seam(music(4), silencios=asked)[0], "costura: hay un clic en la unión", "en 4 s")

    def test_too_short_to_look(self):
        piece = {"final": "bucle", "segundos": 0.3, "silencios": []}
        self.one(defectos.seam(defectos.Sound(pack(tone(0.3))), piece, None)[0], "muy poco para mirar", "en 0.3 s")


class Joined(Case):
    def test_the_checker_says_them_and_measures_them(self):
        wave = shared.samples(6, shared.HEALTHY)
        wave[at(2)] += 2_000_000
        found, measures = comprobador.audio_problems(shared.write("con-clic.wav", wave), shared.piece())
        self.assertTrue(any("clics: un clic, en 2 s" in line for line in found), found)
        self.assertGreater(measures["defectos"]["clic_db"], 32)


class Files(Case):
    """Cada defecto en un WAV que pasa por el comprobador entero, con todo lo que este dice de él."""

    def checked(self, left, right=None, **changes):
        path = Path(shared.FOLDER.name) / f"archivo-{self._testMethodName}.wav"
        with wave.open(str(path), "wb") as out:
            out.setnchannels(2)
            out.setsampwidth(3)
            out.setframerate(RATE)
            out.writeframes(pack(left, right))
        return comprobador.audio_problems(path, shared.bare(segundos=len(left) / RATE, **changes))[0]

    def test_clipping(self):
        wave_ = tone(3, 440, 0.5)
        wave_[at(1):] = [max(-0.45, min(0.45, v)) for v in wave_[at(1):]]
        self.assertEqual(self.checked(wave_), ["recorte: la onda está plana (16 muestras iguales), 1752 veces, la primera en 1 s"])

    def test_dropout(self):
        wave_ = tone(3)
        wave_[at(1):at(1) + 96] = [0.0] * 96
        self.assertEqual(self.checked(wave_), ["clics: un clic, en 1 s",             # el hueco, además, rompe la onda al volver
                                               "microcorte: la onda se queda quieta 2.0 ms en medio del sonido, en 1 s"])

    def test_antiphase(self):
        wave_ = tone(3)
        self.assertEqual(self.checked(wave_, [-v for v in wave_]), ["fase: al sumar a mono se pierden 99.0 dB en todo el audio (máximo 2.5), en 0 s"])

    def test_antiphase_in_the_bass(self):
        high, low = tone(3, 440, 0.3), tone(3, 50, 0.1)
        self.assertEqual(self.checked(add(high, low), add(high, [-v for v in low])),
                         ["graves: al sumar a mono se pierden 67.5 dB por debajo de 120 Hz en todo el audio (máximo 1), en 0 s"])

    def test_mute_channel(self):
        right = tone(3)
        right[at(2):at(2.5)] = [0.0] * (at(2.5) - at(2))
        self.assertEqual(self.checked(tone(3), right),
                         ["clics: un clic en el canal derecho, en 2 s",
                          "microcorte: la onda se queda quieta 500.0 ms en el canal derecho en medio del sonido, en 2 s",
                          "canal mudo: el canal derecho no suena durante 0.50 s y el otro sí, en 2 s"])

    def test_edge_with_a_snap(self):
        crest = [0.3 * math.cos(2 * math.pi * 220 * k / RATE) for k in range(RATE)]
        for name, wave_, second in (("empieza", [v * min(1, (RATE - 1 - k) / 480) for k, v in enumerate(crest)], "0"),
                                    ("acaba", [v * min(1, k / 480) for k, v in enumerate(crest)], "1")):
            with self.subTest(name):
                self.assertEqual(self.checked(wave_), [f"borde: {name} con un chasquido, la muestra está a 3 dB de T (máximo −20), en {second} s"])


class Broken(Case):
    """Lo que no se puede mirar es un fallo con su motivo, y no calla los demás."""

    def test_one_look_that_fails_does_not_hide_the_others(self):
        wave = tone(3)
        wave[at(1)] += 0.2
        for error, shown in ((ValueError("x"), "x"), (MemoryError(), "no hay memoria"), (IndexError("y"), "y"), (OSError("z"), "z"),
                             (subprocess.CalledProcessError(1, ["ffmpeg", "orden larga"], stderr=b"una\notra: el motivo\n"), "otra: el motivo")):
            with self.subTest(shown), mock.patch.object(defectos, "stillness", side_effect=error):
                found, measures = defectos.common_problems(pack(wave))
                self.assertEqual(found, ["clics: un clic, en 1 s", f"defectos: no se han podido mirar: {shown}"])
                self.assertIn("fase_db", measures)

    def test_the_checker_keeps_what_it_had_found(self):
        path = shared.write("no-se-mira.wav", shared.samples(6, shared.HEALTHY))
        piece = shared.piece(segundos=7)
        before = comprobador.audio_problems(path, piece)[0]
        self.assertTrue(before)
        for error in (MemoryError(), ValueError("x"), subprocess.CalledProcessError(1, ["ffmpeg"], stderr=b"No such filter\n")):
            with self.subTest(error), mock.patch.object(defectos, "Sound", side_effect=error):
                self.assertEqual(comprobador.audio_problems(path, piece)[0], before + [defectos.failed(error)])

    def test_a_failing_ffmpeg_says_its_reason(self):
        path = shared.write("sin-graves.wav", shared.samples(6, shared.HEALTHY))
        real = defectos.ffmpeg

        def broken(raw, graph):
            if "acrossover" in graph:
                raise subprocess.CalledProcessError(1, ["ffmpeg"], stderr=b"aviso\nNo such filter: 'acrossover'\n")
            return real(raw, graph)
        with mock.patch.object(defectos, "ffmpeg", broken):
            found = comprobador.audio_problems(path, shared.piece())[0]
        self.assertEqual(found, ["defectos: no se han podido mirar: No such filter: 'acrossover'"])

    def test_without_sumprod(self):
        with mock.patch.object(defectos, "math", mock.Mock(spec=["log10"])):
            self.assertEqual(defectos.dot([1.0, 2.0], [3.0, 4.0]), 11.0)


if __name__ == "__main__":
    unittest.main()
