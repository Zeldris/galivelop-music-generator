#!/usr/bin/env python3
"""Dos muestras de dirección con tambores graves, para el vídeo de la balanza (GVMG-5, Q-27): la tribu, y la tribu en espejo.

  python3 tribu.py comprobar [--base <carpeta>]
  python3 tribu.py hacer --salida <carpeta> --video <mp4> [--base <carpeta>] [--rehacer]

No es una entrega ni una elección: la Dirección la elige la persona tras la Escucha. La música es propia del taller. El compás sigue al vídeo: lo recto va
en 4 y las dos primeras balanzas torcidas, en 5 (la tercera, en el pulso 31, va en 4 a propósito). `--salida` va fuera del repo. Instrumentos, sala y mezcla de las notas: `sonido.py`; plan: `docs/tasks/P-ghffwg.md`.
"""
import argparse
import contextlib
import hashlib
import json
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))     # dentro de la imagen se corre con -I
import arreglos  # noqa: E402
import sonido  # noqa: E402

LENGTH, FADE, HOLD, LUFS = arreglos.LENGTH, arreglos.FADE, arreglos.HOLD, arreglos.LUFS
# (pulso, segundo del vídeo): empieza, 1.ª balanza torcida, 2.ª, 3.ª, las tres juntas, se rehace el pedido, la moneda de oro, «DETRÁS.»
ANCHORS = ((0, 0.0), (16, 9.9), (26, 15.8), (31, 18.7), (35, 21.2), (47, 28.2), (63, 37.8), (71, 42.4))
END = 71
BARS = [(b, 4) for b in range(0, 16, 4)] + [(16, 5), (21, 5), (26, 5), (31, 4)] + [(b, 4) for b in range(35, END, 4)]

INSTRUMENTS = {
    "tuba": {"banco": "vsco2", "carpeta": "Brass/Tuba/sus", "patron": r"_(?P<nota>[A-G]#?\d)_v(?P<capa>\d)_rr1_Mid\.wav$", "lejos": 3, "capas": ["2", "3"],
             "octava": 12, "ataque": 40, "caida": 0.35, "corte": 45, "eq": [("campana", 220, -2.0, 0.8)]},
    "trombones": {"banco": "vsco2", "carpeta": "Brass/Tenor Trombone/sus", "patron": r"_(?P<nota>[A-G]#?\d)_v(?P<capa>\d)_1\.wav$", "lejos": 4,
                  "capas": ["2", "3"], "octava": 12, "ataque": 40, "caida": 0.4, "corte": 80, "eq": [("campana", 2800, -3.0, 0.8), ("agudos", 6000, -4.0, 0.7)]},
    "chelos": {"banco": "vsco2", "carpeta": "Strings/Cello Section/susvib", "patron": r"_(?P<nota>[A-G]#?\d)_v(?P<capa>\d)_1\.wav$", "lejos": 2,
               "capas": ["1", "3"], "octava": 12, "ataque": 35, "caida": 0.5, "corte": 70, "eq": [("campana", 3200, -2.5, 0.8)]},
    "contrabajo con arco": {"banco": "vsco2", "carpeta": "Strings/Solo Contrabass/SusVib", "patron": r"_(?P<nota>[A-G]#?\d)_v(?P<capa>\d)_rr1\.wav$",
                            "lejos": 2, "capas": ["1", "3"], "octava": 12, "ataque": 40, "caida": 0.5, "corte": 40, "eq": [("bajos", 90, -2.0, 0.7)]},
}


@contextlib.contextmanager
def own_instruments():
    """Los de aquí, en la tabla de `sonido.py` solo mientras se usan: dejarlos puestos cambia lo que ese módulo comprueba para sus extractos."""
    before = dict(sonido.INSTRUMENTS)
    sonido.INSTRUMENTS.update(INSTRUMENTS)
    try:
        yield
    finally:
        sonido.INSTRUMENTS.clear()
        sonido.INSTRUMENTS.update(before)


GIANT = "vsco2/VSCO 1 Percussion/drums/other/ethnic/giant"
# Tambor: carpeta, principio del nombre, capas de suave a fuerte (cada una, sus tomas), dB y paso bajo en Hz (quita el chasquido, no el golpe).
DRUMS = {
    "maza": (GIANT, "EthnicLargeMallet_hit_", (("pp",), ("mf",), ("f", "ff")), 0, 4500),
    "mano": (GIANT, "EthnicLargeHand_hit_", (("ppp", "pp"), ("p", "mp"), ("f", "ff")), -3, 4500),
    "palos": (GIANT, "EthnicLargeSticks_hit_", (("pp", "p"), ("mp", "mf"), ("f", "fff")), -4, 4000),
    "bombo": ("vcsl/Membranophones/Struck Membranophones/Bass Drum 2", "bassdrum_hit_", (("pp",), ("mp",), ("mf",), ("f",)), -9, 2000),
    "marco": ("vcsl/Membranophones/Struck Membranophones/Frame Drum", "HDrumL_Hit_", (("v2",), ("v3",)), -6, 4000),
    "tronco": ("vsco2/VSCO 1 Percussion/varWood/log_drum", "slitdrum3_", (("p", "mp"), ("ff",)), -10, 3500),
}

ROUND = 1.25              # techo de cada golpe, en veces su nivel medio de los primeros 0,15 s: menos es más redondo

# acorde: (bajo, voces de los trombones). Quintas y octavas abajo, que es lo que suena a grupo cantando ronco.
CHORDS = {"Dm": (38, (45, 50, 53)), "F": (41, (45, 48, 53)), "C": (36, (43, 48, 52)), "Bb": (34, (46, 50, 53)), "Gm": (31, (46, 50, 55)),
          "A5": (33, (45, 52)), "D5": (38, (45, 50, 57))}
CALL = [(50, 0, 2), (53, 2, 1), (55, 3, 1), (57, 4, 3), (60, 7, 1)]                      # la llamada de la muestra en espejo
ANSWER = [(n, a + 8, d) for n, a, d in arreglos.mirrored(CALL, 8)]                       # y su respuesta: la misma, del final al principio


def shift(notes, by, up=0):
    return [(n + up, a + by, d) for n, a, d in notes]


# --- Las dos muestras ------------------------------------------------------------------------------------------------------------------------
# Notas: (nota, pulso, duración en pulsos). `golpes(pulso, tiempos)`: los del compás, como (tambor, fuerza, pulso, posición).

def tribe_drums(at, beats):
    """La hoguera: maza en el primer tiempo y la mano contestando. En el compás de 5 la maza cae dos veces, 3 + 2: cojea."""
    level = -14 if at < 4 else -8 if at < 16 else 0
    if 35 <= at < 47:                                   # las tres balanzas a la vista: golpe y hueco
        rest = {35: [("maza", 104, 0), ("bombo", 104, 0)], 39: [("mano", 66, 0), ("mano", 56, 1.5)], 43: [("maza", 72, 0), ("mano", 60, 3), ("mano", 72, 3.5)]}
        return [(d, v, at + b, 0.0 if d != "mano" else 0.2) for d, v, b in rest[at]]
    hits = [("maza", 96, 0, 0), ("mano", 62, 1.5, 0.25), ("mano", 78, 2, 0.25)]
    hits += [("maza", 88, 3, 0), ("mano", 70, 4, 0.25), ("mano", 56, 4.5, 0.25)] if beats == 5 else [("mano", 72, 3, 0.25), ("mano", 54, 3.5, 0.25)]
    if at >= 16:
        hits += [("bombo", 90, 0, 0)]
    if at >= 47:
        hits += [("palos", 80, 1, -0.3), ("palos", 86, 3, -0.3), ("marco", 66, 2.5, -0.15)]
    return [(d, v + level, at + b, p) for d, v, b, p in hits]


def mirror_drums(at, beats):
    """El compás se lee igual del derecho que del revés, y lo que suena a un lado lo contesta el otro. En el de 5 sobra un golpe a la derecha."""
    level = -10 if at < 8 else 0
    if 35 <= at < 47:
        rest = {35: [("maza", 104, 0, 0), ("bombo", 104, 0, 0)], 39: [("tronco", 64, 1, -0.6), ("tronco", 64, 3, 0.6)], 43: [("mano", 64, 0, 0), ("tronco", 60, 1, -0.6), ("tronco", 60, 3, 0.6)]}
        return [(d, v, at + b, p) for d, v, b, p in rest[at]]
    if at == 63:                                        # la moneda enorme: todo el peso se va a un lado
        return [(d, v, at + b, p) for d, v, b, p in (("maza", 100, 0, 0.5), ("bombo", 90, 0, 0), ("palos", 84, 1, 0.55), ("maza", 90, 2, 0.5), ("palos", 88, 3, 0.55))]
    hits = [("maza", 94, 0, 0), ("tronco", 66, 1, -0.6), ("mano", 82, 1.5, -0.5), ("palos", 82, 2.5, 0.5), ("tronco", 66, 3, 0.6)]
    if beats == 5:
        hits += [("maza", 96, 4, 0.55)]
    if at >= 47:
        hits += [("bombo", 90, 0, 0), ("marco", 70, 2, 0)]
    return [(d, v + level, at + b, p) for d, v, b, p in hits]


PIECES = {
    "muestra-8": {
        "que": "La tribu: tambores de mano y maza como alrededor de una hoguera, bajos roncos de tuba y contrabajo, trombones en coro y chelos que cantan",
        "acordes": ((0, "Dm"), (12, "C"), (16, "Dm"), (21, "Bb"), (26, "Gm"), (31, "C"), (35, "Bb"), (39, "C"), (43, "A5"), (47, "Dm"), (51, "F"), (55, "C"), (59, "Bb"),
                    (63, "Gm"), (67, "C"), (END, "D5")),
        "canto": [(57, 4, 1.5), (55, 5.5, 0.5), (53, 6, 1), (55, 7, 1), (57, 8, 3), (60, 12, 1.5), (57, 13.5, 0.5), (55, 14, 1), (52, 15, 1),
                  (50, 16, 1), (53, 17, 1), (55, 18, 1), (57, 19, 2), (58, 21, 1), (57, 22, 1), (55, 23, 1), (53, 24, 2), (55, 26, 1), (57, 27, 1), (58, 28, 1), (62, 29, 2),
                  (60, 31, 1), (62, 32, 1), (64, 33, 2), (65, 35, 3), (62, 38, 1), (60, 39, 2), (55, 41, 2), (57, 43, 3),
                  (57, 47, 1.5), (55, 48.5, 0.5), (53, 49, 1), (55, 50, 1), (57, 51, 3), (55, 54, 1), (60, 55, 1.5), (57, 56.5, 0.5), (55, 57, 1), (57, 58, 1), (62, 59, 3), (60, 62, 1),
                  (58, 63, 1), (60, 64, 1), (62, 65, 2), (60, 67, 1), (57, 68, 1), (55, 69, 1), (52, 70, 1), (62, END, 2)],
        "respuesta": [], "coro_desde": 8, "golpes": tribe_drums, "tambores_db": -4.0, "sala": -14,
        "partes": (("canto", "chelos", 0, -0.15), ("coro", "trombones", -7, 0.2), ("ronco", "tuba", -5, 0.05), ("suelo", "contrabajo con arco", -3, -0.05)),
    },
    "muestra-9": {
        "que": "La tribu en espejo: dos bandos, chelos a la izquierda y trombones a la derecha; cada respuesta es la llamada leída al revés y, con las dos "
               "primeras balanzas, un golpe se sale de sitio",
        "acordes": ((0, "Dm"), (4, "F"), (12, "Dm"), (25, "A5"), (26, "Gm"), (31, "C"), (35, "Bb"), (39, "C"), (43, "A5"), (47, "Dm"), (51, "F"), (59, "Dm"), (63, "Gm"),
                    (67, "C"), (END, "D5")),
        "canto": CALL + [(50, 16, 1), (53, 17, 1), (57, 18, 3), (55, 26, 1), (58, 27, 1), (62, 28, 3), (60, 31, 1), (62, 32, 1), (64, 33, 2), (65, 35, 3), (62, 38, 1), (60, 39, 2),
                         (55, 41, 2), (57, 43, 3)] + shift(CALL + ANSWER, 47, 12) + [(60, 67, 1), (57, 68, 1), (55, 69, 1), (52, 70, 1), (62, END, 2)],
        "respuesta": ANSWER + [(57, 21, 3), (53, 24, 1), (52, 25, 1), (58, 29.5, 1.5)] + shift(CALL + ANSWER, 47)
        + [(58, 63, 1), (60, 64, 1), (62, 65, 2), (60, 67, 1), (57, 68, 1), (55, 69, 1), (52, 70, 1), (50, END, 2)],
        "coro_desde": 26, "golpes": mirror_drums, "tambores_db": -4.5, "sala": -14,
        "partes": (("canto", "chelos", 0, -0.45), ("respuesta", "trombones", -2, 0.45), ("coro", "trombones", -10, 0.0), ("ronco", "tuba", -6, 0.0),
                   ("suelo", "contrabajo con arco", -3, 0.0)),
    },
}
# La frase: crece hasta las tres balanzas, se queda en el aire, vuelve entera y remata.
FORCE = ((0, 56), (12, 66), (16, 68), (31, 84), (35, 96), (39, 70), (46, 58), (47, 82), (59, 94), (63, 88), (71, 100), (73, 100))
WEIGHT = {"canto": 4, "respuesta": 4, "coro": -8, "ronco": 0, "suelo": -4}
CLOCK = arreglos.tempo_clock(ANCHORS, ((0, 1.0), (END + 2, 1.0)))


def chord_at(piece, beat):
    return [name for at, name in piece["acordes"] if at <= beat + 1e-6][-1]


def voices_of(piece):
    """{voz: [(nota, pulso, duración)]}: el canto está escrito; el bajo y el coro salen de los acordes, compás a compás."""
    ground, growl, choir = [], [], []
    for at, beats in BARS + [(END, 2)]:
        cuts = [at] + [c for c, _ in piece["acordes"] if at < c < at + beats] + [at + beats]
        for a, b in zip(cuts, cuts[1:]):
            root, tones = CHORDS[chord_at(piece, a)]
            ground.append((root, a, b - a))
            if a >= piece["coro_desde"]:
                choir += [(n, a, b - a) for n in tones]
        root = CHORDS[chord_at(piece, at)][0]
        if at == END or 35 <= at < 47:
            growl.append((root, at, beats))
        elif at >= 4:                                   # el gruñido: largo, y dos cortos que empujan al compás siguiente
            last = CHORDS[chord_at(piece, at + beats - 1)][0]
            growl += [(root, at, 1.75), (last, at + beats - 1.5, 0.5), (last, at + beats - 1, 0.9)]
    return {"canto": piece["canto"], "respuesta": piece["respuesta"], "coro": choir, "ronco": growl, "suelo": ground}


def drums_of(piece):
    hits = [h for at, beats in BARS for h in piece["golpes"](at, beats)]
    return sorted(hits + [("maza", 102, END, 0.0), ("bombo", 102, END, 0.0)], key=lambda h: h[2])


def on_mark(beat, anchors=ANCHORS):
    return any(abs(beat - a) < 0.01 for a, _ in anchors)


def perform(piece, seed=sonido.SEED, clock=CLOCK, anchors=ANCHORS, end=END, hold=HOLD, force=FORCE, voices=None):
    """{voz: [(nota, fuerza, inicio, fin)]} en segundos. Lo que empieza en el pulso `end` o después se suelta en `hold`.

    Sin más argumentos, la muestra; `tarkor.py` trae su reloj, sus marcas y sus voces ya escritas."""
    played = {}
    for index, (voice, notes) in enumerate((voices_of(piece) if voices is None else voices).items()):
        rng, out = random.Random(seed * 31 + index), []
        for note, at, length in sorted(notes, key=lambda x: (x[1], x[0])):
            begin = max(clock(at) + (0 if on_mark(at, anchors) else rng.gauss(0, 0.006)), 0)
            stop = hold if at >= end else clock(at + length) + 0.04
            velocity = sonido.curve(force, at) + WEIGHT[voice] + rng.uniform(-3, 3)
            out.append((note, int(min(max(velocity, 25), 115)), begin, max(stop, begin + 0.15)))
        played[voice] = sonido.damped(out)
    return played


def check_music():
    """Lo que se puede comprobar de lo escrito: los compases llenan la pieza, cada voz es una línea y las notas largas son del acorde."""
    if [a for a, _ in BARS] + [END] != [0] + [a + b for a, b in BARS]:
        raise ValueError("los compases no encajan uno tras otro hasta el final")
    starts = {a for a, _ in BARS} | {END}
    if any(a not in starts for a, _ in ANCHORS):
        raise ValueError("una marca del vídeo no cae en el primer tiempo de un compás")
    for name, piece in PIECES.items():
        for voice in ("canto", "respuesta"):
            line = sorted(piece[voice], key=lambda x: x[1])
            for (note, at, length), after in zip(line, line[1:] + [None]):
                if after and at + length > after[1] + 1e-6:
                    raise ValueError(f"{name}, {voice}: la nota del pulso {at} pisa la siguiente")
                root, tones = CHORDS[chord_at(piece, at)]
                if length >= 1.5 and note % 12 not in {n % 12 for n in (root, *tones)}:
                    raise ValueError(f"{name}, {voice}: {sonido.note_name(note)}, larga, no es del acorde en el pulso {at}")


def takes(base, drum):
    folder, prefix, layers, *_ = DRUMS[drum]
    files = sorted((Path(base) / "bancos" / folder).rglob(prefix + "*.wav"))
    return [[f for f in files if f.name[len(prefix):-4].split("_")[0].rstrip("0123456789" if drum == "bombo" else "") in layer] for layer in layers]


def problems(base):
    reach = {}
    for piece in PIECES.values():
        voices = voices_of(piece)
        for voice, instrument, *_ in piece["partes"]:
            reach.setdefault(instrument, set()).update(n for n, _, _ in voices[voice])
    with own_instruments():
        found = sonido.missing(base, works=[], reach=reach, any_layer=True)
    return found + [f"faltan golpes de «{d}», capa {'/'.join(DRUMS[d][2][i])}: {Path(base) / 'bancos' / DRUMS[d][0]}"
                    for d in DRUMS for i, layer in enumerate(takes(base, d)) if not layer]


# --- Dentro de la imagen ---------------------------------------------------------------------------------------------------------------------

def one_hit(path, top, fade_out=0.0):
    """El golpe a 48 kHz, estrechado como las demás tomas, desde su ataque y con 0,15 s de cuerpo a nivel 1.

    `fade_out`: segundos de fundido al final. Con 0, el corte a los 3 s es en seco, y así están hechas las muestras elegidas."""
    import numpy as np
    from scipy.signal import butter, resample_poly, sosfilt
    rate, x = sonido.load(path)
    x = x if x.shape[1] == 2 else np.repeat(x[:, :1], 2, 1)
    x = resample_poly(x, sonido.RATE // 100, rate // 100, axis=0) if rate != sonido.RATE else x
    middle, side = x.mean(1), (x[:, 0] - x[:, 1]) / 2 * sonido.WIDTH
    x = sosfilt(butter(2, [30, top], "band", fs=sonido.RATE, output="sos"), np.stack([middle + side, middle - side], 1), axis=0)
    level = np.abs(x).max(1)
    start = max(int(np.argmax(level > 0.1 * level.max())) - int(0.003 * sonido.RATE), 0)
    x = x[start:start + int(3 * sonido.RATE)].copy()
    ramp = int(0.002 * sonido.RATE)
    x[:ramp] *= np.linspace(0, 1, ramp)[:, None]
    x /= np.sqrt(np.mean(x[:int(0.15 * sonido.RATE)] ** 2))
    if fade_out:
        tail = min(int(fade_out * sonido.RATE), len(x))
        x[-tail:] *= np.linspace(1, 0, tail)[:, None]
    # Se redondea el pico: sin esto, el golpe obliga a bajar todo lo demás; y sus armónicos son lo que se oye de un tambor grave en la tele.
    return ROUND * np.tanh(x / ROUND)


def drum_bus(base, hits, hall, room_db, used, seed=sonido.SEED, clock=CLOCK, anchors=ANCHORS, seconds=FADE[1], fade_out=0.0):
    """Los tambores con su sala, durante `seconds`. Nunca suena dos veces seguidas la misma toma si hay otra. `fade_out`, como en `one_hit`.

    `room_db` no es lo mismo que en `sonido.mix_parts`: allí se iguala antes el nivel de la sala al de lo seco, y aquí no, así que la sala queda unos
    4 dB por encima de lo que se pide (con -12 salen unos -8). Se deja así porque es el sonido de la muestra elegida."""
    import numpy as np
    from scipy.signal import fftconvolve
    rng, last, cache = random.Random(seed), {}, {}
    size = int(seconds * sonido.RATE)
    bus = np.zeros((size, 2))
    for drum, velocity, beat, pan in hits:
        layers = takes(base, drum)
        layer = layers[min(int(max(velocity - 40, 0) / 60 * len(layers)), len(layers) - 1)]
        path = rng.choice([p for p in layer if p != last.get(drum)] or layer)
        last[drum] = path
        used.setdefault(drum, set()).add(str(path.relative_to(base / "bancos")))
        x = cache[path] if path in cache else cache.setdefault(path, one_hit(path, DRUMS[drum][4], fade_out))
        at = int(max(clock(beat) + (0 if on_mark(beat, anchors) else rng.gauss(0, 0.005)), 0) * sonido.RATE)
        n = min(len(x), size - at)
        gain = 10 ** ((DRUMS[drum][3] + (velocity - 100) * 0.25 + rng.uniform(-0.7, 0.7)) / 20)
        bus[at:at + n] += x[:n] * gain * np.array([min(1, 1 - pan), min(1, 1 + pan)])
    wet = np.stack([fftconvolve(bus[:, c], hall[:, c])[:size] for c in (0, 1)], 1)
    return bus + wet * 10 ** (room_db / 20)


def middle_level(x):
    """Nivel (dB) entre 80 Hz y 5 kHz, lo que da un altavoz de tele: con eso se equilibran tambores y notas."""
    import numpy as np
    from scipy.signal import butter, sosfilt
    return float(10 * np.log10(np.mean(sosfilt(butter(2, [80, 5000], "band", fs=sonido.RATE, output="sos"), x, axis=0) ** 2) + 1e-12))


def inside(base, work, pieces=None):
    """Toca `pieces` (sin decir nada, todas las muestras) y deja en `work` cada mezcla y las medidas."""
    import numpy as np
    from scipy.io import wavfile
    base, work = Path(base), Path(work)
    facts, report, hall = {}, {"muestras": {}, "partes_sueltas": {}}, sonido.room()
    for name, piece in (PIECES if pieces is None else pieces).items():
        used, played = {}, perform(piece)
        heard = sonido.without_unisons(piece["partes"], played)
        notes = sonido.mix_parts(base, work, name, piece["partes"], heard, hall, piece["sala"], FADE[1], facts, used, report["partes_sueltas"],
                                 low=("ronco", "suelo"), tail_s=FADE[1] - FADE[0], measure_width=sonido.WIDTH, pad=True)
        drums = drum_bus(base, drums_of(piece), hall, piece["sala"] + 2, used)
        fade = np.clip((FADE[1] - np.arange(len(drums)) / sonido.RATE) / (FADE[1] - FADE[0]), 0, 1)
        drums *= (0.5 - 0.5 * np.cos(np.pi * fade))[:, None]
        drums *= 10 ** ((middle_level(notes) + piece["tambores_db"] - middle_level(drums)) / 20)
        size = int(LENGTH * sonido.RATE)
        notes, drums = (np.pad(x[:size], ((0, size - len(x[:size])), (0, 0))) for x in (notes, drums))
        mix = notes + drums
        mix *= 0.5 / np.abs(mix).max()
        wavfile.write(work / f"{name}.f32.wav", sonido.RATE, mix.astype(np.float32))
        mono = mix.mean(1)
        report["muestras"][name] = {
            "pico_sobre_medio_db": {k: round(float(20 * np.log10(np.abs(x).max() / np.sqrt(np.mean(x ** 2)))), 1)
                                    for k, x in (("mezcla", mix), ("notas", notes), ("tambores", drums))},
            "bandas": sonido.shares(mix, sonido.RATE), "bandas_tambores": sonido.shares(drums, sonido.RATE),
            "perdida_en_mono_db": round(float(10 * np.log10(np.mean(mix ** 2) / np.mean(mono ** 2))), 1),
            "marcas": {str(s): round(arreglos.onset_near(mix, s), 3) for _, s in ANCHORS[1:]},
            "cola_desde_44_1_db": round(float(20 * np.log10(np.abs(mix[int(44.1 * sonido.RATE):]).max() + 1e-9)), 1),
            "nivel_por_tramo_db": [round(middle_level(mix[int(a * sonido.RATE):int(b * sonido.RATE)]) - middle_level(mix), 1)
                                   for (_, a), (_, b) in zip(ANCHORS, ANCHORS[1:])],
            "notas": {p[0] + " (" + p[1] + ")": len(n) for p, n in zip(piece["partes"], heard)}, "golpes": len(drums_of(piece)),
            "muestras": {k: sorted(v) for k, v in used.items()}}
    report["dudosas"] = sorted(str(Path(p).relative_to(base / "bancos")) for p, f in facts.items() if f["dudosa"])
    (work / "medidas.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))


# --- En el anfitrión -------------------------------------------------------------------------------------------------------------------------

def check_folder(out, redo=False):
    """La carpeta se sustituye entera: solo puede tener lo que hace este script, y con algo dentro hace falta `redo`."""
    out = Path(out)
    old = old_copy(out.resolve())
    if old.exists():
        raise SystemExit(f"quedó una copia de un intento anterior en {old}: mírala antes de seguir")
    if not out.exists():
        return
    ours = {"fuentes.json"} | {f"{name}.{kind}" for name in PIECES for kind in ("wav", "mp3", "mp4")}
    there = {p.name for p in out.iterdir()} if out.is_dir() else {out.name}
    if there - ours:
        raise SystemExit(f"en {out} hay cosas que no son de tribu.py ({', '.join(sorted(there - ours))}): elige otra carpeta en --salida")
    if there and not redo:
        raise SystemExit(f"en {out} ya hay muestras: para sustituirlas, --rehacer")


def old_copy(out):
    """Donde `swap` aparta la carpeta de antes."""
    return out.with_name(f".{out.name}-vieja")


def swap(new, out):
    """Pone la carpeta `new` en el sitio de `out`; si falla, vuelve la de antes."""
    old = old_copy(out)
    if old.exists():
        raise SystemExit(f"quedó una copia de un intento anterior en {old}: mírala antes de seguir")
    if out.exists():
        out.replace(old)
    try:
        new.replace(out)
    except BaseException:
        if old.exists():
            old.replace(out)
        raise
    shutil.rmtree(old, ignore_errors=True)


def on_picture(video, wav, mp4):
    """La muestra sobre el vídeo. La imagen se codifica una vez y se copia: es la misma en todas."""
    image = mp4.with_name(".imagen.mp4")
    if not image.exists():
        arreglos.ffmpeg("-i", video, "-map", "0:v:0", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", 17, "-pix_fmt", "yuv420p", "-t", LENGTH, image)
    arreglos.ffmpeg("-i", image, "-i", wav, "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-t", LENGTH, "-movflags", "+faststart", mp4)


def make(base, out, video, redo=False):
    check_music()
    video = arreglos.check_video(video)
    sonido.check_length(LENGTH, "la muestra")
    sonido.check_outside_repo(out)
    check_folder(out, redo)
    found = problems(base)
    if found:
        raise SystemExit("No se puede tocar; instálalo como dice motor/muestreado.md:\n- " + "\n- ".join(found))
    base, out = Path(base).resolve(), Path(out).resolve()
    (base / "trabajo").mkdir(exist_ok=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    work, new = Path(tempfile.mkdtemp(dir=base / "trabajo", prefix="tribu-")), Path(tempfile.mkdtemp(dir=out.parent, prefix=".nuevas-"))
    here = Path(__file__).resolve().parent
    mounts = [x for f in ("sonido.py", "arreglos.py", "tribu.py") for x in ("-v", f"{here / f}:/{f}:ro")]
    try:
        subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{base}:{base}:ro", "-v", f"{work}:{work}", *mounts, sonido.IMAGE, "python3", "-I",
                        "/tribu.py", "dentro", "--base", str(base), "--trabajo", str(work)], check=True)
        report = json.loads((work / "medidas.json").read_text())
        target, gains = sonido.shared_gain({name: sonido.loudness(work / f"{name}.f32.wav") for name in PIECES}, LUFS)
        card = {"que_es": "Dos muestras de dirección. No son entregas y nadie las ha oído todavía: las cifras son hechos, no calidad.",
                "musica": "propia del taller", "video": {"archivo": video.name, "segundos_usados": LENGTH, "sonido_del_video": "quitado"},
                "limitador": "no hay", "golpes_redondeados": f"cada golpe, con tanh a {ROUND} veces su nivel medio", "semilla": sonido.SEED, "objetivo_lufs": round(target, 1), "fundido_s": FADE, "marcas_pulso_s": ANCHORS,
                "bancos": {k: sonido.BANKS[k] for k in ("vsco2", "vcsl")}, "afinacion_corregida_solo_25_cents": report["dudosas"], "muestras": {}}
        for name, piece in PIECES.items():
            wav, mp3, mp4 = (new / f"{name}.{kind}" for kind in ("wav", "mp3", "mp4"))
            arreglos.ffmpeg("-i", work / f"{name}.f32.wav", "-af", f"volume={gains[name]:.3f}dB:precision=double", "-ar", sonido.RATE, "-c:a", "pcm_s24le", wav)
            arreglos.ffmpeg("-i", wav, "-c:a", "libmp3lame", "-b:a", "320k", mp3)
            on_picture(video, wav, mp4)
            seconds, final = sonido.seconds_of(wav), sonido.loudness(wav)
            if abs(seconds - LENGTH) > 0.01:
                raise SystemExit(f"{name} dura {seconds:.2f} s y tiene que durar {LENGTH}")
            if final["pico"] > sonido.PEAK or abs(final["lufs"] - target) > 0.3:
                raise SystemExit(f"{name}: {final} fuera de {target:.1f} LUFS ±0,3 y {sonido.PEAK} dBTP")
            card["muestras"][name] = {"que": piece["que"], "partes": [dict(zip(("voz", "instrumento", "db", "posicion"), p)) for p in piece["partes"]],
                                      "segundos": round(seconds, 3), **final, **report["muestras"][name], "sha256": hashlib.sha256(wav.read_bytes()).hexdigest()}
        (new / "fuentes.json").write_text(json.dumps(card, ensure_ascii=False, indent=1) + "\n")
        (new / ".imagen.mp4").unlink()
        new.chmod(0o755)
        check_folder(out, redo)        # otra vez: en lo que dura el render puede haber llegado algo ajeno
        swap(new, out)
        return card
    finally:
        shutil.rmtree(work, ignore_errors=True)
        shutil.rmtree(new, ignore_errors=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("orden", choices=("comprobar", "hacer", "dentro"))
    parser.add_argument("--base", default=str(sonido.BASE))
    parser.add_argument("--salida")
    parser.add_argument("--video")
    parser.add_argument("--trabajo")
    parser.add_argument("--rehacer", action="store_true", help="sustituye las muestras que ya haya en --salida")
    args = parser.parse_args(argv)
    if args.orden == "dentro":
        with own_instruments():
            inside(args.base, args.trabajo)
        return 0
    if args.orden == "comprobar":
        check_music()
        found = problems(args.base)
        print("\n".join(found) or "Está todo: la música escrita, los bancos y sus muestras.")
        return 1 if found else 0
    if not args.salida or not args.video:
        parser.error("hacer necesita --salida y --video")
    for name, data in make(args.base, args.salida, args.video, args.rehacer)["muestras"].items():
        print(name, json.dumps({k: v for k, v in data.items() if k not in ("que", "partes", "muestras")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
