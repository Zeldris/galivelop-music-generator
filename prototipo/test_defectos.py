"""Pruebas de los defectos de sonido (defectos.py, GVMG-30): cada uno con un audio que lo tiene y otro sano parecido."""
import math
import sys
import unittest
from pathlib import Path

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
        self.assertEqual(self.dropout(40), [])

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
        self.assertEqual(self.edges(end, "bucle"), [])
        self.one(self.edges(tone(1), right=end), "en el canal derecho")


class Phase(Case):
    def test_total_antiphase(self):
        wave = tone(3)
        self.one(said(defectos.phase, pack(wave, [-v for v in wave])), "fase", "en todo el audio", "en 0 s")
        self.assertEqual(said(defectos.phase, pack(wave, [0.7 * v for v in wave])), [])

    def test_one_second_of_antiphase(self):
        wave = tone(12)
        right = list(wave)
        right[at(5):at(6)] = [-v for v in wave[at(5):at(6)]]
        self.one(said(defectos.phase, pack(wave, right)), "fase", "en 1 s (máximo 6)", "en 4.")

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
        name = f"bucle-{self.id()}-{len(list(Path(shared.FOLDER.name).iterdir()))}.wav"
        path = shared.write(name, [max(-8388608, min(8388607, round(v * 8388607))) for v in wave])
        piece = shared.bare(final="bucle", segundos=len(wave) / RATE, **changes)
        found, measures = comprobador.audio_problems(path, piece)
        return [line for line in found if line.startswith("costura")], measures["defectos"]

    def crossfaded(self):
        source, fade = music(4.3), at(0.3)
        wave = source[:at(4)]
        wave[:fade] = [source[at(4) + k] * math.cos(math.pi / 2 * k / fade) + source[k] * math.sin(math.pi / 2 * k / fade) for k in range(fade)]
        return wave

    def test_crossfaded_loop_passes(self):
        found, measures = self.seam(self.crossfaded())
        self.assertEqual(found, [])
        self.assertLess(measures["costura"]["caida_db"], 12)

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
                found, measures = self.seam(music(4), silencios=[{"desde_s": first, "hasta_s": end, "tipo": "cola"}])
                self.assertEqual(found, [])
                self.assertNotIn("costura", measures)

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


if __name__ == "__main__":
    unittest.main()
