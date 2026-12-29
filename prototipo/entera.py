#!/usr/bin/env python3
"""La pieza entera de P-nqezbg (GVMG-8): las 11 escenas del vídeo, con tiempos estimados, para oírla con el texto en pantalla.

  python3 entera.py comprobar [--texto <json>] [--base <carpeta>] [--voces <carpeta>]
  python3 entera.py hacer --salida <carpeta> [--texto <json>] [--lufs -22.5] [--base <carpeta>] [--voces <carpeta>] [--rehacer]

No es una entrega ni una elección: decide la persona tras la Escucha. Las escenas 7 y 8 son `marcha-B2` (`marcha.py`), que no cambia, con la 8 alargada a su
texto nuevo; el resto sigue la tabla de dirección de `docs/tasks/P-nqezbg.md`. Instrumentos grabados y tambores de `sonido.py` y `tribu.py`; el viento y las
teclas se sintetizan aquí. Voces, texto de las escenas y `--salida` van fuera del repo, que es público: aquí no hay ni una frase del guion. No hay limitador.
"""
import argparse
import hashlib
import json
import random
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))     # dentro de la imagen se corre con -I
import arreglos  # noqa: E402
import eco  # noqa: E402
import marcha  # noqa: E402
import sonido  # noqa: E402
import tribu  # noqa: E402

RATE = sonido.RATE
NAME, MARCH = "entera", "entera-78"
STEMS = marcha.STEMS                                # entera, sin gritos y solo gritos
TEXT = Path.home() / ".local/share/galivelop-audio/textos/P-nqezbg-entera.json"
LUFS = -22.5                                        # el de las muestras de la marcha que oyó la persona
BEAT = 6 / 11                                       # 110 golpes por minuto, los de la marcha

# Duración de cada escena. Las 3 a 5 caben su locución (P-y9gw47, entrega del 2026-12-28); el resto, a unas 2,5 palabras por segundo más las pausas.
VOICE_S = {3: 15.43, 4: 19.09, 5: 8.16}
SCENES = {1: 8.0, 2: 16.0, 3: 16.6, 4: 20.0, 5: 9.2, 6: 18.5, 7: 21.0, 8: 30.4, 9: 25.6, 10: 26.0, 11: 20.0}
FADE_S = 2.2                                        # fundido del final

# voz: (instrumento, dB, posición)
PARTS = {"suelo": ("contrabajo pizz.", 0, 0.05), "chelos": ("chelos pizz.", -5, 0.3), "ronco": ("tuba", -4, 0.0), "arco": ("contrabajo con arco", -5, -0.05),
         "canto": ("trombones", 1, 0.2), "coro": ("trombones", -5, -0.3)}
MOTIF_AT = {2: 9.0, 10: 19.4}                       # segundo de la escena en el que cae el primero de los tres golpes
MOTIF_GAP = 3 * BEAT                                # la misma separación las dos veces: es lo que lo hace reconocible
EXTRA = 12                                          # pulsos que se le añaden a la escena 8: tres compases
STEPS_END, HOLE_ADDED = 56, (60, 62)                # hasta dónde llegan los pasos y el hueco seco de la broma, en pulsos de la marcha alargada


def starts():
    """{escena: segundo en el que empieza}."""
    out, at = {}, 0.0
    for scene, length in SCENES.items():
        out[scene], at = round(at, 3), at + length
    return out


def total():
    return round(sum(SCENES.values()), 3)


# --- Escenas 7 y 8: marcha-B2 alargada ---------------------------------------------------------------------------------------------------------

def march_78():
    """marcha-B2 con la escena 8 alargada a su texto nuevo: más pasos, la carga, un hueco seco, y desde ahí la de siempre, doce pulsos más tarde."""
    old = marcha.march_b_two_words()

    def later(beat):
        return beat + EXTRA if beat >= 46 else beat

    def open_note(at, length):
        return not (at < HOLE_ADDED[1] and at + length > HOLE_ADDED[0])

    voices = {voice: [(n, later(at), d) for n, at, d in notes if open_note(later(at), d)] for voice, notes in old["voces"].items()}
    hits = [(d, v, b + EXTRA if b >= 54 else b, p, far) for d, v, b, p, far in old["golpes"] if not 32 <= b < 54]
    steps, beat, gap = [], 32.0, 2.0
    while beat < STEPS_END - 0.1:
        steps, beat, gap = [*steps, beat], beat + gap, max(gap * .9, .5)
    for i, at in enumerate(steps):                                                     # pasos: un pie a cada lado, como en marcha-B
        near = i / (len(steps) - 1)
        hits += [(d, round(v + 4 * near), at, (-.35 if i % 2 else .35) * (1 - near), .5 * (1 - near)) for d, v in (("bombo", 90), ("maza", 84))]
    hits += marcha.gallop(STEPS_END, -2, True)
    hits += [("maza", 74 + 5 * i, 62 + i, 0.0, 0.0) for i in range(4)] + [("mano", 62 + 2 * i, 62 + i / 4, -0.4 if i % 2 else 0.4, 0.0) for i in range(16)]
    huecos = (HOLE_ADDED, *((a + EXTRA, b + EXTRA) for a, b in old["huecos"]))
    return {**old, "segundos": SCENES[7] + SCENES[8], "golpes": hits, "voces": voices, "huecos": huecos,
            "anclas": ((0, 0.0), (29, 29 * BEAT), (32, 21.0), (56 + EXTRA, 41.4), (64 + EXTRA, 45.4), (75 + EXTRA, 51.4)),
            "fundido_s": (50.6, 51.35), "nivel": ((20, 29), (64 + EXTRA, 73 + EXTRA)),
            "fuerza": tuple((later(at), v) for at, v in old["fuerza"]),
            "gritos": [(v, later(b), db, p) for v, b, db, p in old["gritos"]]}


def march_silence():
    """(desde, hasta) en segundos de la pieza del silencio de la escena 7."""
    work = march_78()
    clock = marcha.clock_of(work)
    return tuple(starts()[7] + clock(b) for b in work["silencio"])


# --- El resto de escenas -----------------------------------------------------------------------------------------------------------------------
# Un bloque: notas {voz: [(nota, segundo, duración en s, fuerza)]} y golpes [(tambor, fuerza, segundo, posición, distancia)], en segundos de su escena.
# `nivel`: dB respecto a la parte fuerte de la marcha, medidos en `ventana`.

def grid(beat, origin=0.0):
    return origin + beat * BEAT


def block(name, scene, level, window, notes=None, hits=(), holes=()):
    """`holes`: tramos de la escena en los que no empieza nada ni se sostiene una nota; lo que caería en ellos, fuera."""
    free = lambda at, end: not any(at < b and end > a for a, b in holes)
    return {"nombre": name, "escena": scene, "nivel": level, "ventana": window, "huecos": tuple(holes),
            "notas": {v: [n for n in ns if free(n[1], n[1] + n[2])] for v, ns in (notes or {}).items()},
            "golpes": [h for h in hits if free(h[2], h[2] + 0.01)]}


def echo():
    """El motivo sin melodía: tres golpes de bombo, cada uno más lejos."""
    hits = [(d, v, MOTIF_AT[2] + i * MOTIF_GAP, 0.0, far) for i, far in enumerate((0.0, 0.45, 0.9)) for d, v in (("bombo", 108), ("maza", 96))]
    return block("eco", 2, -4, (MOTIF_AT[2], MOTIF_AT[2] + 0.6), hits=hits)


# Compases de cuatro notas: re, do, si bemol, la. Anda por grados, sin quedarse colgada.
WALK = ((38, 41, 43, 45), (36, 40, 43, 45), (34, 38, 41, 43), (33, 37, 40, 37))


def walking(scene, origin, end, beats_in_bar, level, holes=()):
    """Contrabajo que anda y mano que contesta. `beats_in_bar`: en qué pulsos del compás pisa el contrabajo."""
    notes, hits, beat = [], [], 0
    while grid(beat, origin) < end - 0.3:
        at, place = grid(beat, origin), beat % 4
        if place in beats_in_bar:
            notes.append((WALK[beat // 4 % len(WALK)][place], at, BEAT * 0.9, 82 if place == 0 else 70))
        if place in (1, 3):
            hits.append(("mano", 70 if place == 1 else 64, at, -0.3 if place == 1 else 0.3, 0.0))
        if place == 3 and beat % 8 == 7:
            hits.append(("mano", 56, at + BEAT / 2, 0.3, 0.0))
        beat += 1
    return block(f"base-{scene}", scene, level, (origin, end), {"suelo": notes}, hits, holes)


def story():
    """Escenas 3 y 4. La 3, con el contrabajo más suelto; la 4 anda a cada pulso, se calla antes del remate y lo subraya al acabar."""
    third = walking(3, 0.6, SCENES[3], (0, 2, 3), -10)
    fourth = walking(4, 0.0, 19.6, (0, 1, 2, 3), -9, holes=((17.0, 19.7),))
    fourth["notas"]["suelo"].append((38, 19.75, 0.25, 96))
    fourth["golpes"] += [("mano", 92, 19.75, -0.3, 0.0), ("mano", 92, 19.75, 0.3, 0.0)]
    return [third, fourth]


# Acorde de cada compás del ritmo ligero: (bajo, quinta, acorde de los chelos)
LIGHT = ((38, 45, (53, 57)), (38, 45, (53, 57)), (34, 41, (53, 58)), (36, 43, (52, 55)))


def groove(bars_from, bars_to, origin=0.0, intro=False):
    """El ritmo que arranca: bombo y palos, manos que cojean, el contrabajo botando y los chelos a contratiempo."""
    third = 1 / 3
    notes, hits = {"suelo": [], "chelos": []}, []
    for bar in range(bars_from, bars_to):
        low, fifth, chord = LIGHT[bar % len(LIGHT)]
        first = bar * 4
        hits += [("bombo", v, grid(first + b, origin), 0.0, 0.0) for b, v in ((0, 92), (2, 84))]
        hits += [("mano", v, grid(first + b + i * third, origin), side, 0.0) for b in range(4) for i, v, side in ((0, 72, -0.4), (2, 58, 0.4))]
        if intro and bar == bars_from:
            notes["suelo"].append((low, grid(first, origin), BEAT * 0.9, 88))
            continue
        hits += [("palos", 76, grid(first + b, origin), p, 0.0) for b, p in ((1, -0.3), (3, 0.3))]
        notes["suelo"] += [(n, grid(first + b, origin), BEAT * d, v) for n, b, d, v in
                           ((low, 0, .8, 88), (fifth, 1 + 2 * third, .3, 66), (fifth, 2, .8, 76), (low + 12, 3 + 2 * third, .3, 68))]
        notes["chelos"] += [(n, grid(first + b, origin), BEAT * 0.4, 72) for b in (1, 3) for n in chord]
    return notes, hits


def rhythm():
    """Escenas 5 y 6: arranca el ritmo, ligero y con humor. En la 6, un hueco para los dados y un remate de dos notas."""
    notes, hits = groove(0, int(SCENES[5] / (4 * BEAT)) + 1, intro=True)
    fifth = block("ritmo-5", 5, -7, (2.2, SCENES[5]), {v: [n for n in ns if n[1] < SCENES[5] - 0.05] for v, ns in notes.items()},
                  [h for h in hits if h[2] < SCENES[5] - 0.05])
    notes, hits = groove(0, 8)
    end = 16.6                                                      # ahí para el ritmo y entra el remate
    notes = {v: [n for n in ns if n[1] < end] for v, ns in notes.items()}
    notes["ronco"] = [(45, 17.0, 0.22, 92), (38, 17.0 + BEAT * 2 / 3, 0.4, 104)]
    hits = [h for h in hits if h[2] < end] + [("palos", 92, 17.0, -0.3, 0.0), ("bombo", 100, 17.0 + BEAT * 2 / 3, 0.0, 0.0),
                                              ("palos", 94, 17.0 + BEAT * 2 / 3, 0.3, 0.0)]
    sixth = block("ritmo-6", 6, -7, (0.0, 7.8), notes, hits, holes=((8.0, 9.5),))
    return [fifth, sixth]


def aftermath():
    """Escena 9: los tambores se apartan; queda el contrabajo, a una nota por compás y su paso al siguiente, y un solo golpe del motivo."""
    notes, bar = [], 0
    while grid(bar * 4) < SCENES[9] - 1.0:
        low = WALK[bar % len(WALK)]
        notes += [(low[0], grid(bar * 4), BEAT * 1.5, 76), (low[2], grid(bar * 4 + 2), BEAT * 0.9, 60), (low[3], grid(bar * 4 + 3), BEAT * 0.9, 64)]
        bar += 1
    notes = [n for n in notes if n[1] + n[2] <= SCENES[9]]
    one = [("bombo", 112, 13.2, 0.0, 0.0), ("maza", 104, 13.2, 0.0, 0.0)]
    return [block("resto-9", 9, -10, (0.0, 12.0), {"suelo": notes}, holes=((12.7, 14.4),)), block("golpe-9", 9, -4, (13.2, 13.8), hits=one)]


def promise():
    """Escena 10: bajo la voz, el paso vuelve y crece; al acabar la frase, el motivo entero por primera vez, con los trombones."""
    at = MOTIF_AT[10]
    hits, pedal = [], []
    beat = 0
    while grid(beat) < at - 1.2:
        near = grid(beat) / at
        hits += [("mano", round(56 + 26 * near), grid(beat), -0.3 if beat % 2 else 0.3, 0.0)]
        if beat % 4 in (0, 2) and near > 0.25:
            hits += [("bombo", round(70 + 24 * near), grid(beat), 0.0, 0.0)]
        if beat % 4 == 0:
            pedal.append((38 if beat % 8 == 0 else 34, grid(beat), BEAT * 3.8, round(48 + 34 * near)))
        beat += 1
    under = block("paso-10", 10, -9, (8.0, 17.0), {"arco": pedal}, hits)
    roll = [(d, 62 + 7 * i, at - (8 - i) * BEAT / 4, p, 0.0) for i in range(8) for d, p in (("maza", 0.0), ("mano", -0.4 if i % 2 else 0.4))]
    blows, notes = [], {"canto": [], "coro": [], "ronco": [], "arco": []}
    for i, (low, chord, top, length) in enumerate(((34, (46, 53), 58, 2.2), (36, (48, 55), 60, 2.2), (38, (54, 57), 62, 7.0))):
        when = at + i * MOTIF_GAP
        blows += [(d, v, when, p, 0.0) for d, v, p in (("bombo", 116, 0.0), ("maza", 112, 0.0), ("palos", 96, -0.3), ("palos", 96, 0.3))]
        notes["canto"].append((top, when, BEAT * length, 104 + 6 * i))
        notes["coro"] += [(n, when, BEAT * length, 96 + 6 * i) for n in chord]
        notes["ronco"].append((low, when, BEAT * length, 100 + 6 * i))
        notes["arco"].append((low, when, BEAT * length, 96 + 6 * i))
    return [under, block("motivo-10", 10, 0.5, (at, at + 3 * MOTIF_GAP), notes, roll + blows)]


def farewell():
    """Escena 11: un último eco del golpe, lejos."""
    return [block("eco-11", 11, -10, (17.0, 17.6), hits=[("bombo", 104, 17.0, 0.0, 0.75), ("maza", 92, 17.0, 0.0, 0.75)])]


def blocks():
    return [echo(), *story(), *rhythm(), *aftermath(), *promise(), *farewell()]


# Viento: (segundo de la pieza, cuánto suena de 0 a 1). Teclas: (escena, segundo, peso).
def wind_points():
    at = starts()
    return ((0.0, 0.0), (0.8, 1.0), (at[2] + 12.6, 0.8), (at[2] + 13.8, 0.35), (at[3], 0.3), (at[3] + 3.0, 0.0),
            (at[10] + 13.5, 0.0), (at[10] + 15.0, 0.55), (at[10] + 18.6, 0.45), (at[10] + 19.4, 0.0),
            (at[10] + 24.0, 0.0), (at[11] + 1.0, 0.9), (at[11] + 16.0, 0.8), (total(), 0.0))


def keys():
    """[(segundo de la pieza, peso)]: escribir en la 1, la tecla de actuar y el cursor de la 11. Siempre las mismas."""
    rng, out, at = random.Random(sonido.SEED), [], 1.0
    while at < 4.5:
        out.append((round(at, 3), rng.uniform(0.6, 1.0)))
        at += rng.uniform(0.07, 0.16) + (0.12 if rng.random() < 0.12 else 0)
    out.append((7.35, 1.8))
    last = starts()[11]
    return out + [(round(last + s, 3), w) for s, w in ((16.0, 0.7), (16.14, 0.8), (16.36, 0.6), (16.5, 0.9))]


def humanized(entry, seed):
    """El bloque con las entradas movidas unos milisegundos; las que caen con otra escena u otro golpe de tres se mueven igual (misma semilla por segundo)."""
    def moved(at):
        return max(at + random.Random(seed * 1000003 + round(at * 1000)).gauss(0, 0.004), 0)

    def safe(at, end):
        to = moved(at)
        return at if any(to < b and to + (end - at) > a for a, b in entry["huecos"]) else to
    notes = {v: [(n, safe(at, at + d), d, vel) for n, at, d, vel in ns] for v, ns in entry["notas"].items()}
    return {**entry, "notas": notes, "golpes": [(d, v, safe(at, at + 0.01), p, far) for d, v, at, p, far in entry["golpes"]]}


def check_music():
    """Lo que se puede comprobar sin bancos ni imagen."""
    work = march_78()
    marcha.check_music({**work, "segundos": sonido.MAX_S})      # ese tope es de los extractos: aquí la pieza va entera
    silent = march_silence()
    for entry in blocks():
        start = starts()[entry["escena"]]
        events = [(at, at + d) for ns in entry["notas"].values() for _, at, d, _ in ns] + [(h[2], h[2]) for h in entry["golpes"]]
        for at, end in events:
            if not 0 <= at <= SCENES[entry["escena"]]:
                raise ValueError(f"{entry['nombre']}: algo empieza en {at:.2f} s, fuera de su escena")
            if start + at < silent[1] and start + end > silent[0]:
                raise ValueError(f"{entry['nombre']}: algo suena en el silencio de la escena 7")
            if any(at < b and end > a for a, b in entry["huecos"]):
                raise ValueError(f"{entry['nombre']}: algo suena en un hueco, en {at:.2f} s")
        unknown = sorted({h[0] for h in entry["golpes"]} - set(marcha.DRUM_GAIN))
        if unknown:                                             # sin ganancia no llegaría a la mezcla, y sin avisar
            raise ValueError(f"{entry['nombre']}: tambor sin ganancia: {', '.join(unknown)}")
        for voice, notes in entry["notas"].items():
            if voice not in PARTS:
                raise ValueError(f"{entry['nombre']}: voz sin instrumento: {voice}")
            if not all(1 <= vel <= 127 and d > 0 for _, _, d, vel in notes):
                raise ValueError(f"{entry['nombre']}, {voice}: fuerza o duración fuera de margen")


def check_lines(lines, shouts):
    """Cada línea cae entera en una escena y ningún grito de las escenas 7 y 8 pisa la narración."""
    at = starts()
    for i, (start, end, _) in enumerate(lines, 1):
        if not any(at[s] <= start and end <= at[s] + SCENES[s] for s in SCENES):
            raise ValueError(f"línea {i}: {start}-{end} s no cabe en una sola escena")
    mine = [(a - at[7], b - at[7], t) for a, b, t in lines if at[7] <= a < at[9]]
    marcha.check_text(march_78(), mine, shouts)


def problems(base, shouts):
    reach = {}
    for entry in blocks():
        for voice, notes in entry["notas"].items():
            reach.setdefault(PARTS[voice][0], set()).update(n for n, *_ in notes)
    with tribu.own_instruments():
        found = sonido.missing(base, works=[], reach=reach, any_layer=True)
    drums = sorted({h[0] for entry in blocks() for h in entry["golpes"]})
    found += [f"faltan golpes de «{d}»" for d in drums if not all(tribu.takes(base, d))]
    return found + marcha.problems(march_78(), base, shouts)


# --- Viento y teclas ---------------------------------------------------------------------------------------------------------------------------

def wind(size, points, seed=sonido.SEED):
    """Ráfagas graves: ruido entre 150 y 900 Hz y sin nada arriba, que sería soplo. Dos bandas que se turnan para que silbe poco a poco."""
    import numpy as np
    from scipy.signal import butter, sosfilt
    rng = np.random.default_rng(seed)
    common = rng.standard_normal((size, 1))
    noise = 0.8 * common + 0.6 * rng.standard_normal((size, 2))
    t = np.arange(size) / RATE

    def band(low, high):
        return sosfilt(butter(3, [low, high], "band", fs=RATE, output="sos"), noise, axis=0)

    def slow(every):
        knots = rng.random(int(t[-1] / every) + 3)
        return np.interp(t, np.arange(len(knots)) * every, knots)
    turn = slow(2.7)[:, None]
    x = band(150, 420) * (1 - turn) + band(380, 800) * turn
    x = sosfilt(butter(4, 1100, "low", fs=RATE, output="sos"), x, axis=0)
    gusts = 0.35 + 0.65 * slow(1.6) ** 2
    seconds, amounts = zip(*points)
    return x * (gusts * np.interp(t, seconds, amounts))[:, None]


def typing(size, strokes, seed=sonido.SEED):
    """Cada tecla: un chasquido corto y el golpe sordo del fondo del recorrido. A nivel 1 la más fuerte de peso 1."""
    import numpy as np
    from scipy.signal import butter, sosfilt
    rng = np.random.default_rng(seed)
    out = np.zeros((size, 2))
    length = int(0.07 * RATE)
    t = np.arange(length) / RATE
    click = butter(2, [900, 3600], "band", fs=RATE, output="sos")
    for second, weight in strokes:
        x = sosfilt(click, rng.standard_normal(length) * np.exp(-t / 0.003))
        x += 0.5 * np.sin(2 * np.pi * rng.uniform(150, 210) / max(weight, 1) * t) * np.exp(-t / 0.012)
        x *= weight * np.minimum(t / 0.001, 1) / np.abs(x).max()
        pan = rng.uniform(-0.2, 0.2)
        at = round(second * RATE)
        n = max(min(length, size - at), 0)
        out[at:at + n] += x[:n, None] * np.array([1 - pan, 1 + pan])
    return out


# --- Dentro de la imagen ---------------------------------------------------------------------------------------------------------------------

def inside(base, folder, shout_folder):
    import numpy as np
    from scipy.io import wavfile
    base, folder = Path(base), Path(folder)
    (folder / "marcha").mkdir(exist_ok=True)
    marcha.WORKS[MARCH] = march_78
    marcha.inside(MARCH, base, folder / "marcha", shout_folder)        # la marcha se mezcla como siempre: aquí no se toca su equilibrio
    at, size, level = starts(), round(total() * RATE), tribu.middle_level
    work = march_78()
    clock = marcha.clock_of(work)
    march = {stem: sonido.load(folder / "marcha" / f"{MARCH}{stem}.f64.wav")[1] for stem in STEMS[1:]}
    reference = level(np.concatenate([march["-musica"][round(clock(a) * RATE):round(clock(b) * RATE)] for a, b in work["nivel"]]))
    hall, facts, used = sonido.room(), {}, {}
    room = 10 ** (marcha.ROOM_DB / 20)

    def played(entry):
        """(notas, tambores) de un bloque, cada uno con su sala, en segundos de su escena."""
        length = round((SCENES[entry["escena"]] + 3.5) * RATE)      # cola para lo que se apaga en la escena siguiente
        notes = np.zeros((length, 2))
        for voice, mine in entry["notas"].items():
            if mine:
                instrument, gain, pan = PARTS[voice]
                events = sonido.damped([(n, vel, s, s + d + 0.02) for n, s, d, vel in sorted(mine, key=lambda x: (x[1], x[0]))])
                notes += eco.voice_bus(base, folder, f"{entry['nombre']}-{voice}", (voice, instrument, gain, pan), events, facts, used, length)
        drums = np.zeros((length, 2))
        for i, (drum, gain) in enumerate(marcha.DRUM_GAIN.items()):
            mine = [h for h in entry["golpes"] if h[0] == drum]
            if mine:
                (dry, send), _ = eco.hit_buses(base, mine, length, length / RATE, used, sonido.SEED + i)
                drums += (dry + eco.wet(send, hall) * room) * 10 ** (gain / 20)
        return notes + eco.wet(notes, hall) * room, drums

    heard = {entry["nombre"]: (entry, *played(humanized(entry, sonido.SEED))) for entry in blocks()}
    _, notes, drums = heard["ritmo-5"]                              # tambores sobre notas, como en la marcha: se mide donde suenan los dos
    balance = 10 ** ((level(notes) + marcha.DRUMS_DB - level(drums)) / 20)
    music = np.zeros((size, 2))

    def place(x, second):
        start = round(second * RATE)
        n = max(min(len(x), size - start), 0)
        music[start:start + n] += x[:n]

    for entry, notes, drums in heard.values():
        mix = notes + drums * balance
        a, b = (round(s * RATE) for s in entry["ventana"])
        place(mix * 10 ** ((reference + entry["nivel"] - level(mix[a:b])) / 20), at[entry["escena"]])
    air = wind(size, wind_points())
    music += air * 10 ** ((reference - 12 - level(air[round(2 * RATE):round(6 * RATE)])) / 20)
    clicks = typing(size, keys())
    music += clicks * 10 ** ((reference + 1) / 20)
    place(march["-musica"], at[7])
    shouts = np.zeros((size, 2))
    start = round(at[7] * RATE)
    shouts[start:start + len(march["-gritos"])] = march["-gritos"]
    end = (total() - FADE_S, total() - 0.05)
    music = eco.faded(music, end)
    top = 0.5 / max(np.abs(x).max() for x in (music + shouts, music, shouts))
    for stem, x in zip(STEMS, (music + shouts, music, shouts)):
        wavfile.write(folder / f"{NAME}{stem}.f64.wav", RATE, (x * top).astype(np.float64))
    mix = music + shouts
    report = {"nivel_por_escena_db": {s: round(level(mix[round(at[s] * RATE):round((at[s] + SCENES[s]) * RATE)]) - reference, 1) for s in SCENES},
              "bandas": sonido.shares(mix, RATE),
              "perdida_en_mono_db": round(float(10 * np.log10(np.mean(mix ** 2) / np.mean(mix.mean(1) ** 2))), 1),
              "marcha": json.loads((folder / "marcha" / "medidas.json").read_text()),
              "muestras_de_banco": {k: sorted(v) for k, v in used.items()}}
    (folder / "medidas.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))


# --- En el anfitrión -------------------------------------------------------------------------------------------------------------------------

def check_sound(paths, seconds, silence):
    """Sobre los tres WAV acabados: la duración exacta, el silencio a cero, los gritos solo en 7 y 8 y que música más gritos sea la entera."""
    data = [eco.read_pcm(p) for p in paths]
    lo, hi = (round(s * RATE) * 6 for s in silence)
    for path, x in zip(paths, data):
        if len(x) != round(seconds * RATE) * 6:
            raise SystemExit(f"{path.name} dura {len(x) / 6 / RATE:.3f} s y tiene que durar {seconds}")
        if any(x[lo:hi]):
            raise SystemExit(f"{path.name}: el silencio de la escena 7 no está a cero")
    shouts, a, b = data[2], round(starts()[7] * RATE) * 6, round(starts()[9] * RATE) * 6
    if any(shouts[:a]) or any(shouts[b:]):
        raise SystemExit(f"{paths[2].name}: hay gritos fuera de las escenas 7 y 8")
    mix, music, only = (eco.samples_of(x) for x in data)
    worst = max(map(lambda m, n, s: abs(m - n - s), mix, music, only)) // 256
    if worst > 2:
        raise SystemExit(f"{paths[0].name}: música y gritos no suman la entera (hasta {worst} pasos de 24 bits)")


def scene_filter(folder):
    """El número de escena, arriba a la izquierda, durante su tramo."""
    out = []
    for scene, start in starts().items():
        path = Path(folder) / f"escena-{scene}.txt"
        path.write_text(f"Escena {scene}", encoding="utf-8")
        out.append(f"drawtext=fontfile={eco.FONT}:textfile={path}:expansion=none:fontsize=34:fontcolor=0x9A978F:x=40:y=32:"
                   f"enable='gte(t,{start})*lt(t,{round(start + SCENES[scene], 3)})'")
    return ",".join(out)


def make(base, out, shouts=marcha.VOICES, text=TEXT, redo=False, top=LUFS):
    check_music()
    seconds = total()
    sonido.check_outside_repo(out)
    marcha.check_folder(out, NAME, redo)
    lines = eco.read_text(text, seconds)
    if not eco.FONT.is_file():
        raise SystemExit(f"falta la letra para el vídeo: {eco.FONT}")
    found = problems(base, shouts)
    if found:
        raise SystemExit("No se puede tocar:\n- " + "\n- ".join(found))
    check_lines(lines, shouts)
    base, out, shouts = Path(base).resolve(), Path(out).resolve(), Path(shouts).resolve()
    (base / "trabajo").mkdir(exist_ok=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    with eco.temporary(base / "trabajo", "entera-") as folder, eco.temporary(out.parent, ".nuevas-") as new:
        here = Path(__file__).resolve().parent
        mounts = [x for f in ("sonido.py", "arreglos.py", "tribu.py", "tarkor.py", "voz.py", "eco.py", "marcha.py", "entera.py")
                  for x in ("-v", f"{here / f}:/{f}:ro")]
        subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{base}:{base}:ro", "-v", f"{folder}:{folder}", "-v", f"{shouts}:/voces:ro", *mounts,
                        sonido.IMAGE, "python3", "-I", "/entera.py", "dentro", "--base", str(base), "--trabajo", str(folder), "--voces", "/voces"], check=True)
        levels = [sonido.loudness(folder / f"{NAME}{s}.f64.wav") for s in STEMS]
        asked = min(top, arreglos.LUFS)
        target, gains = sonido.shared_gain({NAME: {"lufs": levels[0]["lufs"], "pico": max(f["pico"] for f in levels)}}, asked)
        if asked - target > 0.05:
            print(f"aviso: sale a {target:.1f} LUFS y no a {asked:.1f}: más alto no le caben los picos", file=sys.stderr)
        wavs = [new / f"{NAME}{s}.wav" for s in STEMS]
        for stem, wav in zip(STEMS, wavs):
            arreglos.ffmpeg("-i", folder / f"{NAME}{stem}.f64.wav", "-af", f"volume={gains[NAME]:.3f}dB:precision=double", "-ar", RATE, "-c:a", "pcm_s24le", wav)
        arreglos.ffmpeg("-i", wavs[0], "-c:a", "libmp3lame", "-b:a", "320k", new / f"{NAME}.mp3")
        silence = [round(s, 3) for s in march_silence()]
        check_sound(wavs, seconds, march_silence())
        finals = {w.name: sonido.loudness(w) for w in wavs}
        if abs(finals[wavs[0].name]["lufs"] - target) > 0.3:
            raise SystemExit(f"{wavs[0].name}: {finals[wavs[0].name]} fuera de {target:.1f} LUFS ±0,3")
        high = [w for w, f in finals.items() if f["pico"] > sonido.PEAK]
        if high:
            raise SystemExit(f"{', '.join(high)}: el pico pasa de {sonido.PEAK} dBTP")
        with tempfile.TemporaryDirectory(prefix="entera-texto-") as words:        # fuera de `base`, que puede estar en el repo
            arreglos.ffmpeg("-f", "lavfi", "-i", f"color=c=0x111318:s={eco.SIZE[0]}x{eco.SIZE[1]}:r=25:d={seconds}", "-i", wavs[0],
                            "-vf", f"{eco.text_filter(lines, words)},{scene_filter(words)}", "-c:v", "libx264", "-preset", "veryfast", "-crf", 18,
                            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", "-t", seconds, "-movflags", "+faststart", new / f"{NAME}.mp4")
        card = {"que_es": "Para decidir de oído, con tiempos estimados. No es una entrega: las cifras son hechos, no calidad.",
                "obra": " ".join(march_78.__doc__.split()), "musica": "propia del taller; el viento y las teclas, sintetizados",
                "bancos": {k: sonido.BANKS[k] for k in ("vsco2", "vcsl")}, "semilla": sonido.SEED, "limitador": "no hay", "segundos": seconds,
                "escenas_s": {s: [a, round(a + SCENES[s], 3)] for s, a in starts().items()}, "voz_medida_s": VOICE_S, "silencio_s": silence,
                "objetivo_lufs": round(target, 1), "medidas": finals,
                "gritos": {"licencia": marcha.SHOUTS_LICENCE, "sha256": {v: marcha.sha(p) for v, p in marcha.shout_files(march_78(), shouts).items()}},
                "sha256": {w.name: hashlib.sha256(w.read_bytes()).hexdigest() for w in wavs}, **json.loads((folder / "medidas.json").read_text())}
        (new / "fuentes.json").write_text(json.dumps(card, ensure_ascii=False, indent=1) + "\n")
        new.chmod(0o755)
        marcha.check_folder(out, NAME, redo)
        tribu.swap(new, out)
    return card


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("orden", choices=("comprobar", "hacer", "dentro"))
    parser.add_argument("--texto", default=str(TEXT), help="JSON [[desde, hasta, texto]] de fuera del repo")
    parser.add_argument("--lufs", type=float, default=LUFS, help="volumen máximo")
    parser.add_argument("--base", default=str(sonido.BASE))
    parser.add_argument("--voces", default=str(marcha.VOICES))
    parser.add_argument("--salida")
    parser.add_argument("--trabajo")
    parser.add_argument("--rehacer", action="store_true", help="sustituye lo que ya haya en --salida")
    args = parser.parse_args(argv)
    if args.orden == "dentro":
        with tribu.own_instruments():
            inside(args.base, args.trabajo, args.voces)
        return 0
    if args.orden == "comprobar":
        check_music()
        found = problems(args.base, args.voces)
        if not found:
            check_lines(eco.read_text(args.texto, total()), args.voces)
        print("\n".join(found) or "Está todo: la música, los bancos, los gritos y el texto.")
        return 1 if found else 0
    if not args.salida:
        parser.error("hacer necesita --salida")
    card = make(args.base, args.salida, args.voces, args.texto, args.rehacer, args.lufs)
    print(json.dumps({k: card[k] for k in ("segundos", "escenas_s", "silencio_s", "objetivo_lufs", "medidas", "nivel_por_escena_db", "bandas",
                                          "perdida_en_mono_db")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
