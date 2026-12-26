"""Pruebas del comprobador (comprobador.py) con audio sintético que escribe el propio test."""
import array
import contextlib
import copy
import hashlib
import io
import json
import math
import sys
import tempfile
import types
import unittest
import wave
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import comprobador  # noqa: E402
import encargo  # noqa: E402

RATE = 48000
FOLDER = None


def setUpModule():
    global FOLDER
    FOLDER = tempfile.TemporaryDirectory()


def tearDownModule():
    FOLDER.cleanup()


def tone(start, end, freq, amp, tau=None, rise=None, fall=None):
    """Un seno de `start` a `end`; `tau` lo apaga como un golpe, `rise`/`fall` son (desde, hasta, ganancia final) de un cambio de volumen."""
    return start, end, freq, amp, tau, rise, fall


def change(values, first, last, gain):
    """Multiplica por una rampa de 1 a `gain` entre las muestras `first` y `last`; después se queda en `gain`."""
    low, high = max(first, 0), max(min(last, len(values)), 0)
    values[low:high] = [v * (1 + (gain - 1) * (k - first) / (last - first)) for k, v in enumerate(values[low:high], low)]
    values[high:] = [v * gain for v in values[high:]]


def samples(seconds, parts):
    """Muestras de 24 bits de la suma de los tonos. Las frecuencias son enteras: se calcula un periodo y se repite."""
    mono = [0.0] * round(seconds * RATE)
    for start, end, freq, amp, tau, *changes in parts:
        first = round(start * RATE)
        count = min(round(end * RATE), len(mono)) - first
        period = RATE // math.gcd(freq, RATE)
        values = ([amp * math.sin(2 * math.pi * freq * k / RATE) for k in range(period)] * (count // period + 1))[:count]
        if tau:
            values = [v * math.exp(-k / RATE / tau) for k, v in enumerate(values)]
        for begin, stop, gain in filter(None, changes):
            change(values, round(begin * RATE) - first, round(stop * RATE) - first, gain)
        mono[first:first + count] = [a + b for a, b in zip(mono[first:first + count], values)]
    return [round(v * 8388607) if -1 < v < 1 else 8388607 * (1 if v > 0 else -1) for v in mono]


def write(name, mono, width=3, channels=2, rate=RATE):
    path = Path(FOLDER.name) / name
    wide = array.array("i", [value << 8 for value in mono]).tobytes()          # en little-endian, los tres bytes altos son los 24 bits
    data = bytearray(len(mono) * width * channels)
    for channel in range(channels):
        for k in range(width):
            data[channel * width + k::width * channels] = wide[4 - width + k::4]
    with wave.open(str(path), "wb") as out:
        out.setnchannels(channels)
        out.setsampwidth(width)
        out.setframerate(rate)
        out.writeframes(bytes(data))
    return path


BED = tone(1, 5, 220, 0.1, fall=(5 - 0.3, 5, 0))
HITS = [tone(1, 1.4, 880, 0.4, tau=0.05), tone(2.5, 2.9, 880, 0.4, tau=0.05)]
MORE = tone(4, 5, 1760, 0.06, fall=(4.7, 5, 0))
HEALTHY = [BED, *HITS, MORE]           # silencio hasta 1; entra; golpe en 2,5; en 4 se suma un agudo; se apaga y desde 5 cola


def mark(second, asks, margin=0.2):
    return {"s": second, "margen_s": margin, "pide": asks}


PIECE = {
    "familia": "lo-fi", "uso": "solo", "segundos": 6, "margen_s": 0, "final": "cola",
    "volumen": {"lufs": None, "pico_dbtp": -1},
    "marcas": {"entra": mark(1, "ataque"), "golpe": mark(2.5, "ataque"), "igual": mark(2.2, "sigue"), "gira": mark(4, "cambio"),
               "calla": mark(5, "cambio")},
    "silencios": [{"desde_s": 0, "hasta_s": 1, "tipo": "cero"}, {"desde_s": 5, "hasta_s": 6, "tipo": "cola"}],
    "aceptado": {},
}


def piece(**changes):
    made = copy.deepcopy(PIECE)
    made.update(changes)
    return made


def bare(**changes):
    """Una pieza sin marcas ni silencios, con `final` corte: para probar una sola cosa."""
    return piece(**{"final": "corte", "marcas": {}, "silencios": [], **changes})


class Audio(unittest.TestCase):
    cache = {}

    def wav(self, name, parts, seconds=6, **format):
        if name not in self.cache or not self.cache[name].is_file():
            self.cache[name] = write(f"{name}.wav", samples(seconds, parts), **format)
        return self.cache[name]

    def healthy(self):
        return self.wav("sano", HEALTHY)

    def assertPasses(self, path, asked):
        found, measures = comprobador.audio_problems(path, asked)
        self.assertEqual(found, [])
        return measures

    def assertFails(self, path, asked, *expected):
        """Un solo fallo, por ese motivo y en ese segundo."""
        found, _ = comprobador.audio_problems(path, asked)
        self.assertEqual(len(found), 1, found)
        for part in expected:
            self.assertIn(part, found[0])


class Healthy(Audio):
    def test_passes_and_is_measured(self):
        measures = self.assertPasses(self.healthy(), piece())
        self.assertEqual((measures["segundos"], measures["formato"]["codec"]), (6, "pcm_s24le"))
        self.assertAlmostEqual(measures["marcas"]["golpe"]["s"], 2.5, delta=0.02)
        self.assertEqual(measures["marcas"]["calla"], {"silencio_desde_s": 5})


class Format(Audio):
    def test_16_bits_mono_and_44100_are_refused(self):
        for name, options, said in (("bits", {"width": 2}, "pcm_s16le"), ("mono", {"channels": 1}, "1 canales"), ("hz", {"rate": 44100}, "44100 Hz")):
            path = write(f"{name}.wav", samples(1, [tone(0, 1, 440, 0.1)]), **options)
            found, _ = comprobador.audio_problems(path, bare(segundos=1, margen_s=1))
            self.assertEqual(len(found), 1, found)
            self.assertIn("formato", found[0])
            self.assertIn(said, found[0])


class Length(Audio):
    def test_margin_zero_is_exact_to_the_sample(self):
        mono = samples(1, [tone(0, 1, 440, 0.1)])
        for name, data, count in (("de_mas", mono + [mono[-1]], 48001), ("de_menos", mono[:-1], 47999)):
            self.assertFails(write(f"{name}.wav", data), bare(segundos=1), "duración", f"{count} muestras")

    def test_margin(self):
        path = self.wav("tono", [tone(0, 2, 440, 0.1)], 2)
        self.assertPasses(path, bare(segundos=2.3, margen_s=0.3))
        self.assertFails(path, bare(segundos=2.4, margen_s=0.3), "duración", "2.4 ±0.3")


class Volume(Audio):
    def volume(self, lufs, peak=-1):
        return {"lufs": lufs, "tolerancia_lu": 1, "pico_dbtp": peak}

    def measured(self):
        path = self.wav("tono", [tone(0, 2, 440, 0.1)], 2)
        return path, self.assertPasses(path, bare(segundos=2))["lufs"]

    def test_loudness(self):
        path, loud = self.measured()
        self.assertPasses(path, bare(segundos=2, volumen=self.volume(loud + 0.9)))
        self.assertFails(path, bare(segundos=2, volumen=self.volume(loud + 2)), "volumen", f"{loud:.1f} LUFS")

    def test_accepted_exception_covers_only_what_lies_between(self):
        path, loud = self.measured()
        ok = bare(segundos=2, volumen=self.volume(loud + 2), aceptado={"lufs": {"valor": loud + 0.2, "fuente": "Q-1"}})
        self.assertPasses(path, ok)
        short = bare(segundos=2, volumen=self.volume(loud + 2), aceptado={"lufs": {"valor": loud + 0.5, "fuente": "Q-1"}})
        self.assertFails(path, short, "volumen", "lo aceptado")

    def test_true_peak_says_the_first_second(self):
        path = self.wav("pico", [tone(0, 3, 440, 0.1), tone(2, 2.2, 997, 0.95)], 3)
        self.assertFails(path, bare(segundos=3), "pico", "en 2 s")


class Gaps(Audio):
    def test_half_a_second_of_nothing(self):
        path = self.wav("hueco", [tone(0, 2, 440, 0.1), tone(2.6, 4, 440, 0.1)], 4)
        self.assertFails(path, bare(segundos=4), "hueco", "0.60 s", "en 2 s")

    def test_shorter_or_declared_is_not_a_gap(self):
        self.assertPasses(self.wav("corto", [tone(0, 2, 440, 0.1), tone(2.4, 3, 440, 0.1)], 3), bare(segundos=3))
        path = self.wav("hueco", [tone(0, 2, 440, 0.1), tone(2.6, 4, 440, 0.1)], 4)
        self.assertPasses(path, bare(segundos=4, silencios=[{"desde_s": 2, "hasta_s": 2.6, "tipo": "cero"}]))

    def test_at_the_end_of_a_tail_up_to_one_second(self):
        self.assertPasses(self.wav("fin_corto", [tone(0, 2, 440, 0.1)], 2.9), bare(segundos=2.9, final="cola"))
        self.assertFails(self.wav("fin_largo", [tone(0, 2, 440, 0.1)], 3.2), bare(segundos=3.2, final="cola"), "hueco: al final", "1.20 s", "en 2 s")

    def test_dying_into_a_declared_tail_counts_only_deeper(self):
        """Lo medido en P-ghffwg: antes de la pausa lo anterior lleva 0,86 s por debajo de L − 36."""
        dying = [tone(0, 1, 440, 0.2), tone(1, 1.8, 440, 0.0008), tone(3, 4, 440, 0.2)]        # a −48 dB del resto
        quiet = [{"desde_s": 1.8, "hasta_s": 3, "tipo": "cola"}]
        path = self.wav("muere", dying, 4)
        found, _ = comprobador.audio_problems(path, bare(segundos=4, silencios=quiet))
        self.assertEqual([line for line in found if "hueco" in line], [], found)
        hole = self.wav("hueco_antes", [tone(0, 1, 440, 0.2), tone(3, 4, 440, 0.2)], 4)
        self.assertFails(hole, bare(segundos=4, silencios=quiet), "hueco", "en 1.01 s")


class Silences(Audio):
    def test_zero_silence_has_an_edge_slack_and_no_more(self):
        mono = samples(6, HEALTHY)
        for second in (0.01, 0.99):
            mono[round(second * RATE)] = 1
        self.assertPasses(write("borde.wav", mono), piece())
        mono[RATE // 2] = 1
        self.assertFails(write("sucio.wav", mono), piece(), "silencios[0]", "silencio digital", "en 0.5 s")

    def test_nothing_starts_inside_a_tail(self):
        path = self.wav("entra_en_cola", [*HEALTHY, tone(5.5, 5.7, 880, 0.3, tau=0.03)])
        self.assertFails(path, piece(), "silencios[1]", "empieza algo", "en 5.5 s")

    def test_the_last_blow_at_the_start_of_a_tail_is_allowed_in_its_window(self):
        path = self.wav("ultimo", [*HEALTHY, tone(5.1, 5.3, 880, 0.3, tau=0.03)])
        asked = piece(marcas={**PIECE["marcas"], "ultimo": mark(5, "ataque")})
        self.assertPasses(path, asked)
        self.assertFails(path, piece(), "empieza algo", "en 5.1 s")

    def test_a_tail_that_does_not_die(self):
        path = self.wav("no_muere", [tone(0, 6, 440, 0.1)])
        asked = bare(segundos=6, silencios=[{"desde_s": 3, "hasta_s": 4, "tipo": "cola"}])
        self.assertFails(path, asked, "silencios[0]", "no se ha apagado", "en 3.89 s")


class Marks(Audio):
    def test_attack_says_where_the_nearest_is(self):
        asked = piece(marcas={"golpe": mark(3.2, "ataque")})
        self.assertFails(self.healthy(), asked, "marcas.golpe", "no hay un ataque", "el más cercano está en 2.5 s", "en 3.2 s")

    def test_attack_at_zero_and_at_the_end_of_a_silence(self):
        path = self.wav("desde_cero", [tone(0, 2, 440, 0.2)], 2)
        self.assertPasses(path, bare(segundos=2, marcas={"entra": mark(0, "ataque")}))
        self.assertPasses(self.healthy(), piece(marcas={"entra": mark(1, "ataque", 0.5)}))

    def test_a_window_inside_a_silence_has_nothing_left(self):
        asked = piece(marcas={"tarde": mark(5.5, "ataque")}, silencios=[PIECE["silencios"][0], {"desde_s": 5, "hasta_s": 6, "tipo": "cero"}])
        found, _ = comprobador.audio_problems(self.healthy(), asked)
        self.assertIn("marcas.tarde: su ventana queda entera dentro de un silencio", "\n".join(found))

    def test_change_without_change(self):
        asked = piece(marcas={"gira": mark(3.4, "cambio")})
        self.assertFails(self.healthy(), asked, "marcas.gira", "ni cambio de nivel o de timbre", "en 3.4 s")

    def slow(self, name, parts):
        path = self.wav(name, parts, 4)
        asked = bare(segundos=4, marcas={"gira": mark(2, "cambio")})
        self.assertPasses(path, asked)
        self.assertFails(path, bare(segundos=4, marcas={"gira": mark(2, "ataque")}), "no hay un ataque", "en 2 s")

    def test_a_slow_change_of_level_is_a_change(self):
        self.slow("baja", [tone(0, 4, 440, 0.2, fall=(1.7, 2.3, 0.4))])

    def test_a_slow_change_of_timbre_is_a_change(self):
        self.slow("timbre", [tone(0, 4, 440, 0.1, fall=(1.75, 2.25, 0.2)), tone(0, 4, 1760, 0.02, rise=(1.75, 2.25, 5))])

    def test_stays_the_same(self):
        path = self.wav("sube", [tone(0, 3, 440, 0.1), tone(3, 6, 440, 0.13)])
        asked = bare(marcas={"igual": mark(3, "sigue")})
        self.assertFails(path, asked, "marcas.igual", "+2.3 dB", "en 3 s")
        same = self.wav("igual", [tone(0, 6, 440, 0.1)])
        self.assertPasses(same, asked)

    def test_stays_the_same_needs_something_to_compare_with(self):
        self.assertFails(self.healthy(), piece(marcas={"igual": mark(1, "sigue")}), "marcas.igual", "con que comparar", "en 1 s")


class Ending(Audio):
    def test_a_tail_that_is_cut(self):
        path = self.wav("cortado", [tone(0, 2, 440, 0.1)], 2)
        self.assertFails(path, bare(segundos=2, final="cola"), "final: pide cola y acaba sonando", "en 2 s")
        faded = self.wav("fundido", [tone(0, 2, 440, 0.1, tau=0.2)], 2)
        self.assertPasses(faded, bare(segundos=2, final="cola"))

    def test_cut_and_loop_must_sound_at_the_end_and_at_the_start(self):
        late = self.wav("tarde", [tone(0.3, 2, 440, 0.1)], 2)
        self.assertPasses(late, bare(segundos=2, final="corte"))
        self.assertFails(late, bare(segundos=2, final="bucle"), "el principio no suena", "en 0 s")
        early = self.wav("pronto", [tone(0, 1.7, 440, 0.1)], 2)
        self.assertFails(early, bare(segundos=2, final="corte"), "el final no suena", "en 1.9 s")


class Broken(Audio):
    def only(self, path, *expected):
        self.assertFails(path, bare(segundos=2), "audio", *expected)

    def test_missing_empty_and_not_audio(self):
        self.only(Path(FOLDER.name) / "no.wav", "no existe")
        empty, text = Path(FOLDER.name) / "vacio.wav", Path(FOLDER.name) / "texto.wav"
        empty.write_bytes(b"")
        text.write_text("esto no es un audio\n" * 20)
        self.only(empty, "vacío")
        self.only(text, "no es un audio")

    def test_truncated(self):
        whole = self.wav("tono", [tone(0, 2, 440, 0.1)], 2).read_bytes()
        for name, size in (("medio", len(whole) // 2), ("cabecera", 30)):
            path = Path(FOLDER.name) / f"{name}.wav"
            path.write_bytes(whole[:size])
            self.only(path, "truncado")

    def test_all_zeros(self):
        self.assertFails(self.wav("nada", [], 2), bare(segundos=2), "todas las muestras son 0")

    def test_too_short_to_measure(self):
        self.assertFails(self.wav("chispa", [tone(0, 0.2, 440, 0.1)], 0.2), bare(segundos=0.2), "no se puede medir")


class Order(Audio):
    """La orden: huellas, lo que no se ha podido mirar y lo que se le pide a montaje.py. El audio, ya mirado arriba, es un doble salvo en la prueba de humo."""

    def setUp(self):
        self.looked = mock.patch.object(comprobador, "audio_problems", side_effect=lambda *_: ([], {"lufs": -20}))
        self.looked.start()
        self.addCleanup(mock.patch.stopall)

    def brief(self, **changes):
        data = {"esquema": encargo.SCHEMA, "id": "P-prueba1", "piezas": {"una": piece(**changes)}}
        self.assertEqual(encargo.problems(data), [])
        path = Path(FOLDER.name) / "P-prueba1.encargo.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return str(path)

    def run_main(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = comprobador.main([str(a) for a in args])
        return code, out.getvalue()

    def fails(self, args, *expected):
        code, said = self.run_main(*args)
        self.assertEqual(code, 1, said)
        for part in expected:
            self.assertIn(part, said)
        return said

    def test_good_piece_gives_its_stamp_and_measures(self):
        self.looked.stop()
        audio = self.healthy()
        sha = hashlib.sha256(audio.read_bytes()).hexdigest()
        code, said = self.run_main(self.brief(), "una", audio, "--huella-audio", sha)
        self.assertEqual(code, 0, said)
        for part in ("vale", sha, '"lufs"'):
            self.assertIn(part, said)

    def test_by_id(self):
        with mock.patch.object(encargo, "FOLDER", Path(FOLDER.name)):
            self.brief()
            self.assertEqual(self.run_main("P-prueba1", "una", self.healthy())[0], 0)

    def test_wrong_stamps(self):
        order = self.brief(huella_marcas="0123abcd")
        audio = self.healthy()
        self.fails([order, "una", audio], "falta dar --huella-marcas")
        self.fails([order, "una", audio, "--huella-marcas", "ffffffff"], "las vigentes son ffffffff")
        code, said = self.run_main(order, "una", audio, "--huella-marcas", "0123abcd")
        self.assertEqual(code, 0, said)
        self.fails([order, "una", audio, "--huella-marcas", "0123abcd", "--huella-audio", "0" * 64], "huella del audio")
        self.fails([self.brief(), "una", audio, "--huella-marcas", "0123abcd"], "no lleva `huella_marcas`")

    def test_bad_brief_unknown_piece_and_bad_audio(self):
        bad = Path(FOLDER.name) / "P-mal.encargo.json"
        bad.write_text("{", encoding="utf-8")
        self.fails([bad, "una", self.healthy()], "el Encargo no vale", "no es JSON")
        self.fails([self.brief(), "otra", self.healthy()], "no tiene la pieza «otra»")
        self.looked.stop()
        self.fails([self.brief(), "una", Path(FOLDER.name) / "no.wav"], "no existe")

    def test_what_is_half_given_is_a_failure(self):
        order, audio = self.brief(), self.healthy()
        for options, said in ((["--voz", "v"], "no es `bajo-voz`"), (["--video", "v"], "--video sin --borrador"),
                              (["--borrador", "b"], "no se ha mirado nada"), (["--huella-borrador", "x"], "--huella-borrador sin --borrador"),
                              (["--borrador-desde", "1"], "--borrador-desde sin --video"), (["--voz-desde", "1"], "--voz-desde sin --voz")):
            self.fails([order, "una", audio, *options], said)
        spoken = self.brief(uso="bajo-voz", lu_bajo_la_voz=18)
        self.fails([spoken, "una", audio], "faltan --voz y --con-voz")
        self.fails([spoken, "una", audio, "--voz", "v"], "faltan --voz y --con-voz")

    def test_montaje_is_asked_and_heard(self):
        calls = []

        def answer(name):
            return lambda *values: calls.append((name, values)) or ([f"{name}: falla en 1 s"], {"n": 1})
        double = types.SimpleNamespace(voice_problems=answer("voz"), image_problems=answer("imagen"), draft_problems=answer("borrador"))
        order = self.brief(uso="bajo-voz", lu_bajo_la_voz=18, aceptado={"lu_bajo_la_voz": {"valor": 15, "fuente": "Q-1"}})
        audio = self.healthy()
        with mock.patch.dict(sys.modules, {"montaje": double}):
            self.fails([order, "una", audio, "--voz", "v", "--con-voz", "c", "--video", "i", "--borrador", "b", "--borrador-desde", "2",
                        "--huella-borrador", "h"], "voz: falla en 1 s", "imagen: falla en 1 s", "borrador: falla en 1 s")
        self.assertEqual(calls, [("voz", (audio, Path("v"), Path("c"), 18, 15, 0.0)), ("imagen", (Path("i"), Path("b"), 2.0)),
                                 ("borrador", (Path("b"), "h"))])

    def test_without_montaje_it_fails(self):
        with mock.patch.dict(sys.modules, {"montaje": None}):
            self.fails([self.brief(), "una", self.healthy(), "--video", "i", "--borrador", "b"], "imagen: no se ha podido mirar")


if __name__ == "__main__":
    unittest.main()
