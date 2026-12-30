"""Pruebas del comprobador (comprobador.py) con audio sintético que escribe el propio test.

Los huecos, los silencios, las marcas y el final están en `test_comprobador_audio.py`, que usa el audio de aquí."""
import array
import contextlib
import copy
import hashlib
import io
import json
import math
import subprocess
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
FADE = [math.sin(math.pi / 2 * k / 720) ** 2 for k in range(720)]          # 15 ms: sin él, cada tono entraría y saldría con un clic o un microcorte
FOLDER = None


def once(function):
    """La misma función, sin repetirla con un archivo que no ha cambiado: casi todo el tiempo de estas pruebas es de ffmpeg."""
    known = {}

    def wrapper(path, *args):
        if not path.is_file():
            return function(path, *args)
        stat = path.stat()
        key = (str(path), stat.st_mtime_ns, stat.st_size, repr(args))
        if key not in known:
            known[key] = function(path, *args)
        return known[key]
    return wrapper


def setUpModule():
    global FOLDER
    FOLDER = tempfile.TemporaryDirectory()
    for name in ("open_audio", "loudness", "envelope"):
        patch = mock.patch.object(comprobador, name, once(getattr(comprobador, name)))
        patch.start()
        unittest.addModuleCleanup(patch.stop)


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
        for k, gain in enumerate(FADE[:len(values) // 2]):
            values[k] *= gain
            values[-1 - k] *= gain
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


BED = tone(1, 5, 220, 0.1, rise=(4.4, 4.7, 0.1), fall=(4.7, 5, 0))
HITS = [tone(1, 1.4, 880, 0.4, tau=0.05), tone(2.5, 2.9, 880, 0.4, tau=0.05)]
MORE = tone(4, 5, 1760, 0.06, rise=(4.4, 4.7, 0.1), fall=(4.7, 5, 0))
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


    def test_another_container_is_refused(self):
        path = Path(FOLDER.name) / "otro.mka"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(self.wav("tono", [tone(0, 2, 440, 0.1)], 2)), "-c", "copy", str(path)], check=True)
        self.assertFails(path, bare(segundos=2), "formato", "es matroska,webm pcm_s24le")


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
        path = self.wav("pico", [tone(0, 3, 440, 0.1), tone(2, 2.2, 997, 0.89)], 3)
        self.assertFails(path, bare(segundos=3), "pico", "en 2 s")

    def test_true_peak_in_the_last_unfinished_tenth(self):
        """ebur128 solo escribe cada 0,1 s entero: el golpe final de un audio de 3,25 s se quedaba sin mirar."""
        path = self.wav("pico_final", [tone(0, 3.25, 500, 0.1), tone(3.21, 3.25, 500, 0.89)], 3.25)
        self.assertFails(path, bare(segundos=3.25), "pico", "-0.1 dBTP", "en 3.2 s")

    def test_peak_slack(self):
        path = self.wav("tono", [tone(0, 2, 440, 0.1)], 2)
        self.assertPasses(path, bare(segundos=2, volumen=self.volume(None, -20.04)))
        self.assertFails(path, bare(segundos=2, volumen=self.volume(None, -20.06)), "pico", "en 0 s")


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

    def test_written_through_a_pipe(self):
        """Está entero, pero la cabecera no lo dice: el motivo no es «truncado»."""
        whole = self.wav("tono", [tone(0, 2, 440, 0.1)], 2).read_bytes()
        path = Path(FOLDER.name) / "tuberia.wav"
        path.write_bytes(whole[:40] + b"\xff" * 4 + whole[44:])
        self.only(path, "la cabecera no lleva el tamaño")

    def test_no_samples(self):
        path = write("sin_muestras.wav", [])
        self.assertEqual(comprobador.audio_problems(path, bare(segundos=2))[0], ["audio: no tiene ninguna muestra"])

    def test_a_pass_that_cannot_be_run(self):
        for name in ("loudness", "envelope"):
            with self.subTest(name), mock.patch.object(comprobador, name, side_effect=OSError("sin ffmpeg")):
                self.assertEqual(comprobador.audio_problems(self.healthy(), piece())[0], ["audio: no se ha podido mirar: sin ffmpeg"])

    def test_a_coherence_that_cannot_be_run(self):
        with mock.patch.object(comprobador.coherencia, "coherence_problems", side_effect=OSError("sin ffmpeg")):
            self.assertEqual(comprobador.audio_problems(self.healthy(), piece())[0], ["coherencia: no se ha podido mirar: sin ffmpeg"])

    def test_all_zeros(self):
        self.assertFails(self.wav("nada", [], 2), bare(segundos=2), "todas las muestras son 0")

    def test_too_short_to_measure(self):
        """Si se piden LUFS, no hay con qué medirlos; sin pedirlos, una pieza casi muda tampoco pasa."""
        asked = bare(segundos=0.2, volumen={"lufs": -20, "tolerancia_lu": 1, "pico_dbtp": -1})
        self.assertFails(self.wav("chispa", [tone(0, 0.2, 440, 0.1)], 0.2), asked, "no se puede medir")
        self.assertFails(self.wav("casi_nada", [tone(0, 0.2, 440, 0.0001)], 0.2), bare(segundos=0.2), "no se puede medir")

    def test_short_piece_without_lufs_is_measured_by_its_loudest_50_ms(self):
        measures = self.assertPasses(self.wav("chispa", [tone(0, 0.2, 440, 0.1)], 0.2), bare(segundos=0.2))
        self.assertIsNone(measures["lufs"])
        self.assertAlmostEqual(measures["nivel_50ms_dbfs"], -23.0, delta=0.3)          # un seno de 0,1: su media es 0,005


class Order(Audio):
    """La orden: huellas, lo que no se ha podido mirar y lo que se le pide a montaje.py. El audio, ya mirado arriba, es un doble salvo en la prueba de humo."""

    def setUp(self):
        self.looked = mock.patch.object(comprobador, "audio_problems", side_effect=lambda *_: ([], {"lufs": -20}))
        self.looked.start()
        self.addCleanup(self.stop_looking)

    def stop_looking(self):
        self.looked.stop()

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

    def test_stamps_ignore_case_and_spaces(self):
        audio = self.healthy()
        sha = hashlib.sha256(audio.read_bytes()).hexdigest()
        code, said = self.run_main(self.brief(huella_marcas="0123abcd"), "una", audio, "--huella-marcas", " 0123ABCD ", "--huella-audio", sha.upper())
        self.assertEqual(code, 0, said)

    def test_seconds_have_to_be_finite(self):
        for option in ("--voz-desde", "--borrador-desde"):
            for value in ("nan", "inf", "-inf"):
                with self.subTest(option, value=value):
                    err = io.StringIO()
                    with contextlib.redirect_stderr(err), self.assertRaises(SystemExit):
                        comprobador.parse(["e", "p", "a.wav", f"{option}={value}"])
                    self.assertIn(f"{option}: tiene que ser un número finito", err.getvalue())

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
        order_silences = encargo.load(order)["piezas"]["una"]["silencios"]
        self.assertEqual(calls, [("voz", (audio, Path("v"), Path("c"), 18, 15, 0.0, order_silences)), ("imagen", (Path("i"), Path("b"), 2.0)),
                                 ("borrador", (Path("b"), "h"))])

    def test_what_cannot_be_seen_in_the_mix_is_said_and_it_still_passes(self):
        order, audio = self.brief(uso="bajo-voz", lu_bajo_la_voz=18), self.healthy()
        blind = {"defectos": ["clics", "recortes"], "motivo": "va en aac"}
        for seen, said_it in (({"sin_mirar": blind}, True), ({}, False)):
            double = types.SimpleNamespace(voice_problems=lambda *_, seen=seen: ([], {"defectos_mezcla": seen}))
            with self.subTest(said_it), mock.patch.dict(sys.modules, {"montaje": double}):
                code, said = self.run_main(order, "una", audio, "--voz", "v", "--con-voz", "c")
                self.assertEqual(code, 0, said)
                self.assertIn("vale", said)
                self.assertEqual("aviso: la mezcla: no se puede asegurar que no tenga clics, recortes: va en aac" in said, said_it, said)

    def provenance(self, sources=("vsco2",), stamp=None):
        audio = self.healthy()
        sha = stamp or hashlib.sha256(audio.read_bytes()).hexdigest()
        delivery, card = (Path(FOLDER.name) / name for name in ("P-prueba1.entrega.json", "ficha.json"))
        delivery.write_text(json.dumps({"creditos": None, "piezas": {"una": {"sha256": sha, "fuentes": list(sources), "composicion": "propia"}}}),
                            encoding="utf-8")
        card.write_text(json.dumps({"sha256": sha, "muestras": ["vsco2/a.wav"]}), encoding="utf-8")
        return [self.brief(), "una", audio], delivery, card

    def test_without_delivery_the_verdict_stays_and_it_is_said(self):
        args, _, _ = self.provenance()
        code, said = self.run_main(*args)
        self.assertEqual(code, 0, said)
        self.assertIn("vale", said)
        self.assertIn("  procedencia: sin mirar: falta --entrega\n", said)

    def test_card_without_delivery(self):
        args, _, card = self.provenance()
        self.fails([*args, "--ficha", card], "procedencia: --ficha sin --entrega", "falta --entrega")

    def test_provenance_counts_in_the_verdict(self):
        args, delivery, card = self.provenance()
        code, said = self.run_main(*args, "--entrega", delivery, "--ficha", card)
        self.assertEqual(code, 0, said)
        self.assertIn('"procedencia"', said)
        self.assertNotIn("sin mirar: falta", said)
        args, delivery, _ = self.provenance(("vsco2", "stable-audio-3"))
        self.fails([*args, "--entrega", delivery], "procedencia: piezas.una.fuentes: «stable-audio-3» no está en el catálogo")
        args, delivery, _ = self.provenance(stamp="0" * 64)
        self.fails([*args, "--entrega", delivery], "tienen la huella del audio")
        args, delivery, card = self.provenance(("vcsl",))
        self.fails([*args, "--entrega", delivery, "--ficha", card], "procedencia: ficha: usa el banco «vsco2»")

    def test_provenance_files_that_cannot_be_read(self):
        args, delivery, card = self.provenance()
        card.write_text("{", encoding="utf-8")
        self.fails([*args, "--entrega", delivery, "--ficha", card], "procedencia: ficha: no es JSON")
        delivery.write_text("[]", encoding="utf-8")
        self.fails([*args, "--entrega", delivery], "procedencia: entrega: no es un objeto")
        self.fails([*args, "--entrega", delivery.parent / "no.json"], "procedencia: entrega: no se puede leer")
        with mock.patch.object(comprobador.procedencia, "load", side_effect=ValueError("catálogo: roto")):
            self.fails([*args, "--entrega", delivery], "procedencia: catálogo: roto")

    def test_without_montaje_it_fails(self):
        with mock.patch.dict(sys.modules, {"montaje": None}):
            self.fails([self.brief(), "una", self.healthy(), "--video", "i", "--borrador", "b"], "imagen: no se ha podido mirar")

    def test_a_missing_or_failing_montaje_says_which_and_why(self):
        args = [self.brief(uso="bajo-voz", lu_bajo_la_voz=18), "una", self.healthy(), "--voz", "v", "--con-voz", "c", "--video", "i",
                "--borrador", "b", "--huella-borrador", "h"]

        def unreadable(*_):
            raise ValueError("ilegible")
        double = types.SimpleNamespace(voice_problems=unreadable, image_problems=unreadable, draft_problems=unreadable)
        for module, why in ((None, "import of montaje halted; None in sys.modules"), (double, "ilegible")):
            with self.subTest(why), mock.patch.dict(sys.modules, {"montaje": module}):
                said = self.fails(args)
                self.assertEqual([line for line in said.splitlines() if "no se ha podido mirar" in line],
                                 [f"  {name}: no se ha podido mirar: {why}" for name in ("voz", "imagen", "borrador")])


if __name__ == "__main__":
    unittest.main()
