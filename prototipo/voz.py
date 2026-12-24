#!/usr/bin/env python3
"""Muestras de dirección de P-h7jkhy (GVMG-5, Q-17 y Q-21): música para ir debajo de una voz. `voz-4` es `voz-2` por compases más claros.

  python3 voz.py comprobar [--muestra voz-1] [--base <carpeta>]
  python3 voz.py hacer --salida <carpeta> --video <mp4> [--muestra voz-1] [--margen 18] [--base <carpeta>]

No es una entrega ni una elección: la Dirección la elige la persona tras la Escucha. `--video` es el borrador con la voz; se usan sus últimos
`LENGTH` segundos. `--margen` son los LU que la música queda bajo la voz mientras hay voz. No se añaden ni se cambian notas de las obras, salvo doblar u octavar el bajo: lo que se deja sin tocar y lo que cambia de octava
lo cuenta `fuentes.json`. Los instrumentos, la sala y la mezcla son los de `sonido.py`; el plan, `docs/tasks/P-h7jkhy.md`.
"""
import argparse
import hashlib
import itertools
import json
import math
import random
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))     # dentro de la imagen se corre con -I
import arreglos  # noqa: E402
import sonido  # noqa: E402

FROM, LENGTH = 31.2, 45.0             # segundo del encargo en que empieza la muestra, y lo que dura
LEAD = 3.2                            # s que el archivo del borrador lleva delante del segundo 0 del encargo
VIDEO_S = 79.4                        # lo que dura ese archivo: si cambia, LEAD puede ser otro y hay que mirarlo
OPEN, FREE = 28.32, 36.94             # en segundos de la muestra: se abre un poco; la voz ha acabado
FADE_S = 2.0                          # el fundido del final, sobre la última nota sonando
LUFS, PEAK = -20.0, -1.0              # fijos: hecha sola o con las otras, una muestra sale al mismo volumen
SLACK = 0.2                           # s: margen de cada marca en los eventos, y del final de la voz
NEAR = 0.1                            # s a cada lado en que se busca el ataque de una marca: menos de medio paso del arpegio de Bach
AUDIO_SLACK = 0.06                    # s: margen de la marca en el audio; tiene que ser menor que NEAR (en voz-1..3 se aparta 0,041 como mucho)
MIN_RISE = 1.0                        # dB que sube la energía en un ataque: de 1,4 (voz-4) a 12,3 en las muestras. No prueba qué nota es: un acorde sostenido, sin ataque nuevo, llega a 11,5
GAP_S, GAP_DB = 0.5, 36               # hueco: medio segundo a 36 dB por debajo del volumen de la pista (lo que mira el montaje del vídeo)
BAND = (300, 3000)                    # Hz: la zona de la voz
SEED = sonido.SEED

# --- La mezcla con la voz, como la hace el vídeo (gw-media-video, sound.mjs): ganancias fijas y un limitador al final --------------------------
VOICE = -16                           # LUFS de la voz antes de la ganancia final
PAUSE, MARGIN = 6, 18                 # LU de la música bajo la voz cuando nadie habla, y mientras se habla
BRIDGE = 1.5                          # s: una pausa más corta no trae la música de vuelta
MARGINS = (PAUSE, 40)                 # entre qué valores se puede pedir otro margen que `MARGIN`
MARGIN_OVER = 2                       # LU de más que puede quedar la música bajo la voz; lo medido, de 0,3 de menos a 0 (voz-1..4 y las piezas)
DOWN, HOLD, UP = 0.3, 0.5, 0.5        # s: baja antes de la voz; espera y vuelve a subir después
MASTER, CEILING = -14, -1.5           # LUFS del vídeo y techo del limitador

# Los mismos instrumentos, con la zona de la voz rebajada en toda la muestra. Se añaden a los de `sonido.py` solo al correr este script.
VEILED = [("campana", 900, -5.0, 0.5), ("agudos", 3500, -4.0, 0.7)]
VARIANTS = {
    "arpa velada": {**sonido.INSTRUMENTS["arpa"], "corte": 55, "eq": [("bajos", 160, -1.5, 0.7), *VEILED]},
    "piano velado": {**sonido.INSTRUMENTS["piano"], "corte": 50, "eq": [("bajos", 180, -1.5, 0.7), *VEILED]},
}
SPAN = {"arpa velada": arreglos.SPAN["arpa"], "piano velado": arreglos.SPAN["piano"], "contrabajo pizz.": arreglos.SPAN["contrabajo pizz."]}

WORKS = {
    "voz-1": {"obra": "Ondas do mar de Vigo, cantiga I", "autor": "Martin Codax (s. XIII)", "tonalidad": "modo de sol (final sol, sin alteraciones)",
              "edicion": "alturas medievales leídas en dos ediciones modernas, la de Ferreira y la de Anglès, que tienen derechos: no se usan ni su "
                         "ritmo ni sus imágenes. El ritmo es nuestro. Sin contrastar con el manuscrito",
              "url": "https://cantigas.fcsh.unl.pt/", "licencia": "obra en dominio público"},
    "voz-2": {"obra": "Preludio en do mayor, BWV 846, compases 24-35", "autor": "Johann Sebastian Bach (1685-1750)", "tonalidad": "do mayor",
              "edicion": "Mutopia-2011/09/12-5, edición de origen sin declarar", "licencia": "dominio público",
              "url": "https://www.mutopiaproject.org/ftp/BachJS/BWV846/wtk1-prelude1/", "archivo": "obra/BachBWV846Preludio.mid",
              "sha256": "874e07d0479542971bfceaf420d6117da8d602d89d26eea4610e7dd1ef58bf26"},
    "voz-3": {"obra": "Gymnopédie n.º 3, compases 39-52 y 59", "autor": "Erik Satie (1866-1925)", "tonalidad": "la menor",
              "edicion": "Mutopia-2012/12/23-39, sobre Dover", "licencia": "dominio público",
              "url": "https://www.mutopiaproject.org/ftp/SatieE/gymnopedie_3/", "archivo": "obra/Gymnopedie3.mid",
              "sha256": "fd1dceff4da08e997b083acc5b571bebe980bc89421b75b052dbb93ecf06ca23"},
    "voz-4": {"obra": "Preludio en do mayor, BWV 846, compases 7-11, 15-19, 1-4 y 35", "autor": "Johann Sebastian Bach (1685-1750)", "tonalidad": "do mayor",
              "edicion": "Mutopia-2011/09/12-5, edición de origen sin declarar", "licencia": "dominio público",
              "url": "https://www.mutopiaproject.org/ftp/BachJS/BWV846/wtk1-prelude1/", "archivo": "obra/BachBWV846Preludio.mid",
              "sha256": "874e07d0479542971bfceaf420d6117da8d602d89d26eea4610e7dd1ef58bf26"},
}


# --- Las obras: {voz: [(nota, inicio, duración)]} y lo que hay que contar de ellas ---------------------------------------------------------------

# Codax, en unidades de ritmo nuestro: acaban los versos, empieza la penúltima sílaba del refrán, la última nota, el final.
VERSES_END, CEDO, LAST_G, CODAX_END = 38.5, 56.5, 64.5, 70.5


# Las notas de la cantiga por sílabas («·» las separa; en minúscula, la nota de adorno). Solo las alturas: el ritmo lo pone `codax_voices`.
CODAX = {
    "verso1": "G4 A4 · C5 · B4 C5 D5 C5 · C5 B4 A4 · C5 · B4 C5 D5 C5 B4 A4 B4 a4 · A4 G4",
    "verso2": "A4 · C5 · B4 C5 D5 C5 · C5 B4 A4 · C5 · B4 C5 D5 C5 · D5 C5 B4 A4 B4 a4 · A4 G4",
    "refran": "G4 A4 · B4 A4 A4 g4 · G4 F4 · G4 A4 · C5 · B4 C5 D5 C5 · D5 C5 C5 B4 A4 B4 a4 · A4 G4",
}


def codax_voices(text=CODAX):
    """Bajo la voz, una nota por sílaba (la primera), dos octavas por debajo de lo escrito; desde la marca, el refrán entero, una por debajo.

    El ritmo sale de una regla propia: en los versos, la sílaba dura más cuantas más notas llevaba; en el refrán todas las notas son iguales, algo más
    larga la última de cada sílaba, mucho más la que cierra la primera mitad, y la mitad la nota de adorno."""
    written_as = {i: [s.split() for s in text[i].split("·")] for i in ("verso1", "verso2", "refran")}
    pitch = {i: [[sonido.note_number(n[0].upper() + n[1:]) for n in s] for s in phrase] for i, phrase in written_as.items()}
    low, at = [], 0.0
    for verse in ("verso1", "verso2"):
        for syllable in pitch[verse][:-1]:
            length = 1 + 0.5 * min(len(syllable), 4)
            low.append((syllable[0], at, length))
            at += length
        first, last = pitch[verse][-1]
        low += [(first, at, 1.5), (last, at + 1.5, 3.0)]
        at += 4.5
    quiet, song, last_syllable = len(low), [], len(pitch["refran"]) - 1
    verses_end = at
    for k, syllable in enumerate(pitch["refran"]):
        ornaments, start = [i for i, n in enumerate(written_as["refran"][k]) if n[0].islower()], at
        for i, note in enumerate(syllable):
            final = i == len(syllable) - 1
            length = 0.5 if i in ornaments else 2.5 if final and k == 2 else 1.5 if final or k == last_syllable else 1.0
            if final and k == last_syllable:
                length = CODAX_END - at
            song.append((note, at, length))
            at += length
        # La última sílaba se apoya en su nota final, no en la primera.
        low.append((syllable[-1], song[-1][1], song[-1][2]) if k == last_syllable else (syllable[0], start, at - start))
    found = [verses_end, low[-2][1], low[-1][1]]
    if max(abs(a - b) for a, b in zip(found, (VERSES_END, CEDO, LAST_G))) > 1e-6:
        raise ValueError(f"las partes de la cantiga caen en {found} y tenían que caer en {[VERSES_END, CEDO, LAST_G]}: han cambiado las notas de la obra")
    voices = {"refran": [(n - 12, a, d) for n, a, d in song], "apoyo": [(n - 12, a, d) for n, a, d in song],
              "eco": [(n - 12, a, d) for n, a, d in low[:quiet]], "grave": [(n - 24, a, d) for n, a, d in low],
              "contrabajo": [(n - 24, a, d) for n, a, d in low if d >= 2.5]}
    written = sum(len(s) for verse in ("verso1", "verso2") for s in pitch[verse])
    return voices, {"notas_que_no_suenan": f"{written - quiet} de las {written} de los dos versos: bajo la voz queda una por sílaba. El refrán va entero",
                    "cambios_de_octava": "refrán, apoyo y eco, una octava por debajo de lo escrito en clave de sol; grave y contrabajo, dos"}


def cut(tracks, bars, beats):
    """Los compases pedidos de cada pista, en negras y seguidos; lo que pasa del salto o del final se corta ahí."""
    hands = arreglos.quarters(tracks, bars[-1][1] * beats)
    out, at = [[] for _ in hands], 0
    for first, last in bars:
        start, end = (first - 1) * beats, last * beats
        for mine, notes in zip(out, hands):
            mine += [(n, a - start + at, min(d, end - a)) for n, a, d in notes if start - 1e-6 <= a < end - 1e-6]
        at += end - start
    return out


def bach_voices(data):
    left, right = cut(sonido.read_midi(data), [(24, 35)], 4)
    bass = [x for x in left if abs(x[1] % 2) < 1e-6]
    held = [x for x in left if abs(x[1] % 2 - 0.25) < 1e-6]
    if len(bass) + len(held) != len(left):
        raise ValueError("la mano izquierda de Bach no es un bajo y una voz tenida")
    # El contrabajo solo dobla la nota más grave de cada compás, no cada blanca: así no se oye un pulso.
    double = [min(x for x in bass if abs(x[1] - bar) < 1e-6) for bar in range(0, 44, 4)]
    # El acorde final va aparte, más bajo y sin doblar: el final se apaga, no remata.
    before = lambda notes: [x for x in notes if x[1] < 44 - 1e-6]  # noqa: E731
    final = [x for x in right + held + bass if x[1] >= 44 - 1e-6]
    return {"agua": before(right), "tenida": before(held), "bajo": before(bass), "contrabajo": double, "final": final}, {
        "notas_que_no_suenan": "ninguna", "cambios_de_octava": "ninguno; el contrabajo dobla a su altura la nota más grave al empezar cada compás, salvo en el último"}


BRIGHT_BARS = ((7, 11), (15, 19), (1, 4), (35, 35))       # el último es el acorde final


def bright_voices(data, bars=BRIGHT_BARS):
    left, right = cut(sonido.read_midi(data), bars, 4)
    end = 4 * sum(last - first + 1 for first, last in bars[:-1])          # la negra del acorde final
    bass = [x for x in left if abs(x[1] % 2) < 1e-6]
    held = [x for x in left if abs(x[1] % 2 - 0.25) < 1e-6]
    if len(bass) + len(held) != len(left):
        raise ValueError("la mano izquierda de Bach no es un bajo y una voz tenida")
    double = []
    for bar in range(0, end, 4):
        n, at, d = min(x for x in bass if abs(x[1] - bar) < 1e-6)
        while n > 50:
            n -= 12
        double.append((n, at, d))
    before = lambda notes: [x for x in notes if x[1] < end - 1e-6]  # noqa: E731
    final = [x for x in right + held + bass if x[1] >= end - 1e-6]
    return {"agua": before(right), "tenida": before(held), "bajo": before(bass), "contrabajo": double, "final": final}, {
        "notas_que_no_suenan": "ninguna de los compases elegidos; se salta del 11 al 15, del 19 al 1 y del 4 al 35",
        "cambios_de_octava": "el contrabajo dobla la nota más grave de cada compás, bajada a re3 o menos"}


def satie_voices(data):
    top, low = cut(sonido.read_midi(data), [(39, 52), (59, 60)], 3)
    last, mark = 14 * 3 - 1e-6, 10 * 3 - 1e-6
    chords = [x for hand in (top, low) for x in hand if abs(x[1] % 3 - 1) < 1e-6 and abs(x[2] - 2) < 0.01] + [x for x in top if x[1] >= last]
    bass = [x for x in low if x not in chords]
    tune = [x for x in top if x not in chords]
    if any(abs(a % 3) > 1e-6 for _, a, _ in bass):
        raise ValueError("el bajo de Satie no cae al principio del compás")
    sung = [x for x in tune if x[1] >= mark]
    deep = [min(x for x in bass if x[1] == at) for at in sorted({a for _, a, _ in bass})]
    final = [x for notes in (sung, chords, bass) for x in notes if x[1] >= last]      # aparte, más bajo y sin doblar: se apaga, no remata
    sung, chords, bass, deep = ([x for x in notes if x[1] < last] for notes in (sung, chords, bass, deep))
    return {"melodia": sung, "acordes": sorted(chords, key=lambda x: (x[1], x[0])), "bajo": bass, "final": final,
            "bajo_arpa": [(n + 12, a, d) for n, a, d in deep], "contrabajo": deep}, {
        "notas_que_no_suenan": f"la melodía hasta la marca ({len(tune) - len(sung)} notas, compases 39-47): entra en el compás 49. Los compases 53-58, saltados",
        "notas_acortadas": "el mi ligado del compás 51 acaba en el acorde final",
        "cambios_de_octava": "el arpa dobla el bajo una octava por encima; el contrabajo, a su altura. El acorde final va sin doblar"}


# --- Cómo se toca ------------------------------------------------------------------------------------------------------------------------------

# Como en `arreglos.PIECES`, con la posición en unidades de cada pieza. `partes`: (voz, instrumento, dB, posición). `suelta`: s que sigue sonando
# cada nota tras su valor. `rueda`: s entre las notas del último acorde, del grave al agudo. `final`: dónde empieza lo que suena hasta el final.
PIECES = {
    "voz-1": {
        "que": "La canción del mar de aquí: bajo la voz, notas sueltas y graves de arpa y contrabajo; desde la marca, el refrán de la cantiga",
        "voces": codax_voices, "compas": None, "sala": -14, "rueda": 0, "final": LAST_G,
        "anclas": ((0, 0.0), (VERSES_END, OPEN), (CEDO, FREE), (LAST_G, 41.3), (CODAX_END, LENGTH)),
        "forma": ((0, 1.0), (15, 1.0), (18, 0.88), (20, 1.0), (35.5, 1.0), (38.5, 0.92), (41, 1.0), (55, 1.0), (CEDO, 0.95), (62, 1.0), (LAST_G, 0.75), (CODAX_END, 0.75)),
        "fuerza": ((0, 54), (9, 58), (18, 52), (27, 58), (38, 52), (38.5, 52), (48, 55), (CEDO, 58), (62, 56), (LAST_G, 54), (CODAX_END, 54)),
        "partes": (("refran", "arpa velada", -3, -0.1), ("apoyo", "piano velado", -10, 0.1), ("eco", "piano velado", -8, 0.15),
                   ("grave", "arpa velada", 1, -0.05), ("contrabajo", "contrabajo pizz.", -5, 0.05)),
        "peso": {"refran": 4, "apoyo": -6, "eco": -6, "grave": 0, "contrabajo": -4},
        "suelta": {"refran": 0.35, "apoyo": 0.1, "eco": 0.3, "grave": 0.35, "contrabajo": 0.2},
    },
    "voz-2": {
        "que": "Agua que no para: el arpa lleva el movimiento, el piano la voz tenida y el contrabajo el bajo de cada compás",
        "voces": bach_voices, "compas": 4, "sala": -15, "rueda": 0.09, "final": 44,
        # La marca es el paso a do (compás 32); la voz acaba en la nota más aguda del compás 34.
        "anclas": ((0, 0.0), (32, OPEN), (41.25, FREE), (44, 39.9), (48, LENGTH)),
        "forma": ((0, 1.0), (31, 1.0), (32, 0.94), (33, 1.0), (40, 0.97), (42, 0.95), (44, 0.75), (48, 0.75)),
        "fuerza": ((0, 44), (12, 47), (16, 50), (20, 50), (28, 45), (31.5, 45), (32, 60), (36, 60), (41.25, 62), (43, 48), (44, 36), (48, 36)),
        "partes": (("agua", "arpa velada", 0, -0.15), ("tenida", "piano velado", -5, 0.15), ("bajo", "arpa velada", -1, 0.05),
                   ("contrabajo", "contrabajo pizz.", -7, 0.05), ("final", "arpa velada", -2, -0.05)),
        "peso": {"agua": -4, "tenida": 0, "bajo": 4, "contrabajo": -2, "final": 0},
        "suelta": {"agua": 0.45, "tenida": 0.15, "bajo": 0.3, "contrabajo": 0.2, "final": 0.3},
    },
    "voz-3": {
        "que": "Aire quieto: acordes sueltos de piano, con el bajo en piano, arpa y contrabajo; desde la marca, la melodía, muy baja",
        "voces": satie_voices, "compas": 3, "sala": -14, "rueda": 0, "final": 42,
        "anclas": ((0, 0.0), (30, OPEN), (39, FREE), (42, 40.0), (48, LENGTH)),
        "forma": ((0, 1.0), (28, 1.0), (30, 0.95), (32, 1.0), (39, 0.98), (42, 0.8), (48, 0.8)),
        "fuerza": ((0, 48), (12, 54), (21, 50), (29.9, 46), (30, 56), (34, 60), (39, 54), (41.9, 52), (42, 32), (48, 32)),
        "partes": (("melodia", "piano velado", -3, 0.05), ("acordes", "piano velado", -2, 0.0), ("bajo", "piano velado", 0, -0.05),
                   ("bajo_arpa", "arpa velada", -5, -0.2), ("contrabajo", "contrabajo pizz.", -6, 0.1), ("final", "piano velado", -5, 0.0)),
        "peso": {"melodia": 2, "acordes": -4, "bajo": 4, "bajo_arpa": -2, "contrabajo": -2, "final": 0},
        "suelta": {"melodia": 0.15, "acordes": 0.25, "bajo": 0.25, "bajo_arpa": 0.3, "contrabajo": 0.2, "final": 0.3},
    },
    "voz-4": {
        "que": "Agua que no para, luminosa: el mismo preludio por sus compases más claros, algo más ligero",
        "voces": bright_voices, "compas": 4, "sala": -15, "rueda": 0.09, "final": 56,
        "anclas": ((0, 0.0), (40, OPEN), (52, FREE), (56, 40.1), (60, LENGTH)),
        "forma": ((0, 1.0), (39, 1.0), (40, 0.96), (41, 1.0), (51, 0.98), (54, 0.95), (56, 0.75), (60, 0.75)),
        "fuerza": ((0, 46), (16, 50), (20, 48), (32, 50), (39.5, 48), (40, 72), (48, 74), (52, 74), (55, 58), (56, 44), (60, 44)),
        "partes": (("agua", "arpa velada", 0, -0.15), ("tenida", "piano velado", -5, 0.15), ("bajo", "arpa velada", -1, 0.05),
                   ("contrabajo", "contrabajo pizz.", -7, 0.05), ("final", "arpa velada", -2, -0.05)),
        "peso": {"agua": -4, "tenida": 0, "bajo": 4, "contrabajo": -2, "final": 0},
        "suelta": {"agua": 0.45, "tenida": 0.15, "bajo": 0.3, "contrabajo": 0.2, "final": 0.3},
    },
}


def clock_of(name):
    return arreglos.tempo_clock(PIECES[name]["anclas"], PIECES[name]["forma"])


def perform(name, voices, seed=SEED, piece=None, seconds=LENGTH):
    """{voz: [(nota, fuerza, inicio, fin)]} en segundos: casi sin acentos, con una deriva lenta que es la misma para todas las voces."""
    piece = piece or PIECES[name]
    clock = arreglos.tempo_clock(piece["anclas"], piece["forma"])
    fixed, final = [a for a, _ in piece["anclas"]], piece["final"] - 1e-6
    rng, drift, shared = random.Random(seed), 0.0, {}
    for position in sorted({round(a, 3) for notes in voices.values() for _, a, _ in notes}):
        drift = 0.7 * drift + rng.gauss(0, 0.006)
        shared[position] = 0.0 if any(abs(position - a) < 0.01 for a in fixed) else drift
    chord = sorted({n for notes in voices.values() for n, a, _ in notes if a >= final})
    played = {}
    for index, (voice, notes) in enumerate(voices.items()):
        rng, out = random.Random(seed * 31 + index), []
        for note, start, length in sorted(notes, key=lambda x: (x[1], x[0])):
            velocity = sonido.curve(piece["fuerza"], start) + piece["peso"][voice] + rng.uniform(-2, 2)
            velocity += 2 if piece["compas"] and start % piece["compas"] < 1e-6 else 0
            jitter = shared[round(start, 3)]
            begin = max(clock(start) + jitter + (rng.gauss(0, 0.002) if jitter else 0), 0.0)
            if start >= final:
                begin += chord.index(note) * piece["rueda"]
                stop = seconds + 0.5                       # suena hasta el final: lo apagan su propia caída y el fundido
            else:
                stop = clock(start + length) + piece["suelta"][voice]
            out.append((note, int(min(max(velocity, 22), 100)), begin, max(stop, begin + 0.12)))
        played[voice] = sonido.damped(out)
    return played


def load_pieces(base, names):
    pieces = {}
    for name in names:
        work, voices = WORKS[name], PIECES[name]["voces"]
        pieces[name] = voices((Path(base) / work["archivo"]).read_bytes()) if "archivo" in work else voices()
    return pieces


def problems(base, names):
    works = [WORKS[name] for name in names if "archivo" in WORKS[name]]      # las notas de la cantiga van escritas aquí
    found = sonido.missing(base, works=works, reach={})
    if found:
        return found
    reach = {}
    for name, (voices, _) in load_pieces(base, names).items():
        for voice, instrument, *_ in PIECES[name]["partes"]:
            reach.setdefault(instrument, set()).update(n for n, _, _ in voices[voice])
    return sonido.missing(base, works=works, reach=reach, any_layer=True)


def tempo_of(name):
    """Negras por minuto de cada compás; en `voz-1`, que no tiene compás, los segundos por unidad de cada tramo."""
    clock, piece = clock_of(name), PIECES[name]
    if not piece["compas"]:
        return [{"desde_s": ta, "hasta_s": tb, "s_por_unidad": round((tb - ta) / (b - a), 3)} for (a, ta), (b, tb) in zip(piece["anclas"], piece["anclas"][1:])]
    bar = piece["compas"]
    return [{"s": round(clock(at), 2), "negras_por_minuto": round(60 * bar / (clock(at + bar) - clock(at)), 1)} for at in range(0, piece["final"], bar)]


# --- Dentro de la imagen -----------------------------------------------------------------------------------------------------------------------

def band_share(x, a, b, band=BAND):
    """Parte de la energía de `x` entre los segundos a y b que cae en `band`, en % y en dB."""
    import numpy as np
    part = x[int(a * sonido.RATE):int(b * sonido.RATE)]
    power = (np.abs(np.fft.rfft(part, axis=0)) ** 2).sum(1)
    freqs = np.fft.rfftfreq(len(part), 1 / sonido.RATE)
    share = power[(freqs >= band[0]) & (freqs < band[1])].sum() / power.sum()
    return {"%": round(float(100 * share), 1), "db": round(float(10 * np.log10(share + 1e-12)), 1)}


def ending(path):
    """dB, bajo el pico de la parte, de sus últimos 20 ms antes de la sala: si no es casi nada, sfizz la ha cortado y se oiría un salto."""
    import numpy as np
    _, x = sonido.load(path)
    return round(float(20 * np.log10((np.abs(x[-int(0.02 * sonido.RATE):]).max() + 1e-9) / np.abs(x).max())), 1)


def level(x, a, b):
    import numpy as np
    return round(float(10 * np.log10(np.mean(x[int(a * sonido.RATE):int(b * sonido.RATE)] ** 2) + 1e-12)), 1)


def onset(mono, at, window=NEAR):
    """(segundo, dB) del ataque más fuerte cerca de `at`: donde más sube la energía de las diferencias (10 ms a cada lado), y cuánto sube.

    Como `arreglos.onset_near`, que solo dice dónde: ahí siempre hay un máximo, aunque no haya ningún ataque."""
    size, hop = int(0.01 * sonido.RATE), int(0.001 * sonido.RATE)
    first, end = max(int((at - window) * sonido.RATE), size), int((at + window) * sonido.RATE)
    x = [float(v) for v in mono[first - size:end + size + 1]]
    power = [0.0, *itertools.accumulate((b - a) ** 2 for a, b in zip(x, x[1:]))]

    def rise(i):
        return (power[i + size] - power[i] + 1e-12) / (power[i] - power[i - size] + 1e-12)
    best = max(range(size, min(end - first + size, len(power) - size), hop), key=rise)
    return (first - size + best) / sonido.RATE, 10 * math.log10(rise(best))


def edges_of(layers):
    """Los límites de fuerza de cada capa, como en `sonido.sfz`."""
    return [0] + [round(40 + 60 * i / layers) for i in range(1, layers)] + [128]


def even_takes(facts, heard, near=4):
    """Corrige `facts` para que ninguna toma salte: `sfz` nivela por la muestra entera sin filtrar, y tras el filtro dos tomas de la misma nota se separan
    hasta 5 dB, que en un arpegio seguido se oye. `heard`: [(nota, archivo, dB)]. Cada archivo queda en la media de las notas a `near` semitonos."""
    levels = {}
    for note, path, db in heard:
        around = [d for n, _, d in heard if abs(n - note) <= near]
        levels.setdefault(path, []).append(db - sum(around) / len(around))
    for path, off in levels.items():
        facts[path]["rms"] += sum(off) / len(off)


def probe(base, work, facts, instrument, notes):
    """[(nota, archivo, dB)]: cada nota sola con cada toma de la capa que toca, tal como sale de sfizz con su filtro. `notes`: {(nota, fuerza)}."""
    import numpy as np
    from scipy.signal import sosfilt
    text = sonido.sfz(instrument, sonido.samples(base, instrument), facts, {n for n, _ in notes}, work)
    regions = [{**dict(re.findall(r"(\w+)=(\S+)", line)), "sample": line.split(" sample=")[1]} for line in text.splitlines() if line.startswith("<region>")]
    plan = []
    for note, velocity in sorted(notes):
        mine = [g for g in regions if int(g["key"]) == note and int(g["lovel"]) <= velocity <= int(g["hivel"])]
        plan += [(note, velocity, str((work / g["sample"]).resolve())) for g in sorted(mine, key=lambda g: int(g["seq_position"]))]
    stem, step = work / f"prueba-{instrument.split()[0]}", 1.5
    stem.with_suffix(".sfz").write_text(text)
    stem.with_suffix(".mid").write_bytes(sonido.write_midi([(n, v, i * step + 0.5, i * step + 1.4) for i, (n, v, _) in enumerate(plan)]))
    subprocess.run(["sfizz_render", "--sfz", f"{stem}.sfz", "--midi", f"{stem}.mid", "--wav", f"{stem}.wav", "-s", str(sonido.RATE), "-q", "10", "-p", "128",
                    "--use-eot"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    _, x = sonido.load(f"{stem}.wav")
    for eq in sonido.INSTRUMENTS[instrument]["eq"]:
        x = sosfilt(sonido.biquad(*eq), x, axis=0)
    middle, side = x.mean(1), (x[:, 0] - x[:, 1]) / 2 * sonido.WIDTH          # tan estrecha como en la mezcla
    power = middle ** 2 + side ** 2
    at = [int((i * step + 0.5) * sonido.RATE) for i in range(len(plan))]
    return [(n, path, float(10 * np.log10(np.mean(power[a:a + int(0.4 * sonido.RATE)]) + 1e-12))) for a, (n, _, path) in zip(at, plan)]


def level_takes(base, work, facts, instrument, played):
    """Mide las muestras que van a sonar, las iguala y las vuelve a probar. `facts` es de esta muestra: `mix_parts` ya no las mide otra vez.

    Devuelve {nota: [dB de cada toma, antes y después]}."""
    spec, found = sonido.INSTRUMENTS[instrument], sonido.samples(base, instrument)
    for root, _, path in {s for n, *_ in played for layer in range(len(spec["capas"])) for s in sonido.choose(found, n, layer, spec["lejos"])}:
        if str(path) not in facts:
            facts[str(path)] = {**sonido.measure_sample(path, root, sonido.WIDTH), "width": sonido.WIDTH}
    # Una fuerza por capa y nota: la media de las que se tocan. Todas a la misma, para comparar notas y no matices.
    edges = edges_of(len(spec["capas"]))
    out = {}
    for low, high in zip(edges, edges[1:]):
        mine = [(n, v) for n, v, *_ in played if low <= v < high]
        if not mine:
            continue
        velocity = round(sum(v for _, v in mine) / len(mine))
        notes = {(n, velocity) for n, _ in mine}
        before = probe(base, work, facts, instrument, notes)
        even_takes(facts, before)
        after = probe(base, work, facts, instrument, notes)
        for key, heard in (("antes", before), ("despues", after)):
            for note, _, db in heard:
                out.setdefault(f"{sonido.note_name(note)} (fuerza {velocity})", {}).setdefault(key, []).append(round(db, 1))
    return out


def inside(base, work, names):
    import numpy as np
    from scipy.io import wavfile
    base, work = Path(base), Path(work)
    dubious, report, hall = set(), {"muestras": {}, "partes_sueltas": {}}, sonido.room()
    for name, (voices, about) in load_pieces(base, names).items():
        piece, used, facts = PIECES[name], {}, {}
        played = perform(name, voices)
        heard = sonido.without_unisons(piece["partes"], played)
        played_by = {}
        for (_, instrument, *_), notes in zip(piece["partes"], heard):
            played_by.setdefault(instrument, []).extend(notes)
        takes = {}
        for instrument, notes in played_by.items():
            takes[instrument] = level_takes(base, work, facts, instrument, notes)
        mix = sonido.mix_parts(base, work, name, piece["partes"], heard, hall, piece["sala"], LENGTH, facts, used, report["partes_sueltas"],
                               low=("grave", "bajo", "contrabajo"), tail_s=FADE_S, measure_width=sonido.WIDTH, pad=True)
        # La que sigue sonando al acabar la muestra la apaga el fundido, no su propia caída.
        ends = {p[0]: ending(work / f"{name}-{n}.wav") for n, p in enumerate(piece["partes"])}
        if max(ends.values()) > -40:
            raise SystemExit(f"{name}: hay partes cortadas en seco (dB bajo su pico): {ends}")
        wavfile.write(work / f"{name}.f32.wav", sonido.RATE, mix.astype(np.float32))
        dubious |= {str(Path(p).relative_to(base / "bancos")) for p, f in facts.items() if f["dudosa"]}
        marks = {}
        for mark, at in (("se_abre", OPEN), ("voz_acabada", FREE)):
            near = [begin for notes in heard for _, _, begin, _ in notes if abs(begin - at) < 0.03]
            heard_at, rise = onset(mix.mean(1), at)
            marks[mark] = {"s_previsto": at, "s_en_el_encargo": round(FROM + at, 2), "s_en_los_eventos": round(min(near), 3) if near else None,
                           "s_medido_en_el_audio": round(heard_at, 3), "subida_db": round(rise, 1)}
        report["muestras"][name] = {
            **about, "marcas": marks, "bandas": sonido.shares(mix, sonido.RATE),
            "zona_de_la_voz_300_3000_hz": {"mientras_hay_voz": band_share(mix, 0, FREE), "antes_de_la_marca": band_share(mix, 0, OPEN),
                                           "sin_voz": band_share(mix, FREE, LENGTH)},
            "nivel_db": {"8_s_antes_de_la_marca": level(mix, OPEN - 8, OPEN), "de_la_marca_al_fin_de_la_voz": level(mix, OPEN, FREE),
                         "cada_segundo_sin_voz": [level(mix, FREE + s, FREE + s + 1) for s in range(8)]},
            "nivel_de_cada_nota_db": takes, "final_de_cada_parte_db": ends,
            "rms_de_cada_parte_db": {p[0]: report["partes_sueltas"][f"{name} {p[0]} {p[1]}"]["rms"] for p in piece["partes"]},
            "notas": {f"{p[0]} ({p[1]})": len(n) for p, n in zip(piece["partes"], heard)}, "muestras": {k: sorted(v) for k, v in used.items()}}
    report["dudosas"] = sorted(dubious)
    (work / "medidas.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))


# --- En el anfitrión: la mezcla con la voz -------------------------------------------------------------------------------------------------------

def silences(path, below, shortest, length=LENGTH):
    """[(desde, hasta)] de los tramos por debajo de `below` dB."""
    log = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", f"silencedetect=noise={below:.1f}dB:d={shortest}", "-f", "null", "-"],
                         capture_output=True, text=True, check=True).stderr
    starts, ends = ([max(0.0, float(v)) for v in re.findall(rf"silence_{k}: (-?[\d.]+)", log)] for k in ("start", "end"))
    return [(a, min(length, ends[i] if i < len(ends) else length)) for i, a in enumerate(starts)]


def speech(quiet, length=LENGTH):
    """Los tramos con voz: lo que queda entre silencios, juntando los que separa menos de `BRIDGE`."""
    out, start = [], 0.0
    for a, b in [*quiet, (length, length)]:
        if a - start > 0.02:
            if out and start - out[-1][1] < BRIDGE:
                out[-1][1] = a
            else:
                out.append([start, a])
        start = b
    return [tuple(s) for s in out]


def envelope(spans, depth=MARGIN - PAUSE):
    """Expresión de ffmpeg: la música baja `depth` dB mientras hay voz."""
    ramps = [f"clip(min((t-({a - DOWN:.3f}))/{DOWN},({b + HOLD + UP:.3f}-t)/{UP}),0,1)" for a, b in spans]
    return f"pow(10,-{depth}*min(1,{'+'.join(ramps) or '0'})/20)"


def check_voice_end(spans, free=FREE):
    end = spans[-1][1] if spans else None
    if end is None or abs(end - free) > SLACK:
        raise SystemExit(f"la voz del borrador acaba en {end} s de la muestra y se esperaba en {free}: ¿ha cambiado el montaje, o ya lleva música?")


def mix_with_voice(voice, music, folder, out, margin=MARGIN, length=LENGTH, free=FREE):
    """Deja en `out` la voz con la música `margin` LU por debajo y devuelve lo medido."""
    said = sonido.loudness(voice)["lufs"]
    spans = speech(silences(voice, said - 25, 0.25, length), length)
    check_voice_end(spans, free)
    voice_gain, music_gain = VOICE - said, VOICE - PAUSE - sonido.loudness(music)["lufs"]
    under, talk, pre = folder / "debajo.wav", folder / "habla.wav", folder / "suma.wav"
    arreglos.ffmpeg("-i", music, "-af", f"asetnsamples=n=480,volume={music_gain:.2f}dB:precision=float,volume='{envelope(spans, margin - PAUSE)}':eval=frame:precision=float",
                    "-c:a", "pcm_f32le", under)
    arreglos.ffmpeg("-i", voice, "-af", f"volume={voice_gain:.2f}dB:precision=float", "-c:a", "pcm_f32le", talk)
    arreglos.ffmpeg("-i", talk, "-i", under, "-filter_complex", "amix=inputs=2:duration=longest:normalize=0", "-t", length, "-c:a", "pcm_f32le", pre)
    # La distancia se mide solo donde hay voz, como en el vídeo. No con aselect: en ffmpeg 8.0.1 lo deja pasar todo sin avisar.
    count = len(spans)
    only = ";".join([f"[0:a]asplit={count}" + "".join(f"[a{i}]" for i in range(count)),
                     *(f"[a{i}]atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS[p{i}]" for i, (a, b) in enumerate(spans)),
                     "".join(f"[p{i}]" for i in range(count)) + f"concat=n={count}:v=0:a=1"])
    levels = []
    for path in (talk, under):
        arreglos.ffmpeg("-i", path, "-filter_complex", only, "-c:a", "pcm_f32le", folder / "tramo.wav")
        levels.append(sonido.loudness(folder / "tramo.wav")["lufs"])
    gain = MASTER - sonido.loudness(pre)["lufs"]
    for _ in range(4):
        arreglos.ffmpeg("-i", pre, "-af", f"volume={gain:.2f}dB:precision=float,aresample=192000,alimiter=limit={CEILING}dB:attack=5:release=50:level=false:"
                        f"latency=true,aresample={sonido.RATE},apad=whole_dur={length}", "-t", length, "-c:a", "pcm_s24le", out)
        off = MASTER - sonido.loudness(out)["lufs"]
        if abs(off) < 0.2:
            break
        gain += off
    return {"margen_lu": margin, "lu_de_la_voz_a_la_musica": round(levels[0] - levels[1], 1), "tramos_con_voz_s": [[round(a, 2), round(b, 2)] for a, b in spans]}


def check_marks(name, marks):
    for mark, found in marks.items():
        def wrong(key, slack):
            if found[key] is None or abs(found[key] - found["s_previsto"]) > slack:
                raise SystemExit(f"{name}: la marca «{mark}» se pide en {found['s_previsto']} s y {key} da {found[key]}")
        wrong("s_en_los_eventos", SLACK)
        if found["subida_db"] < MIN_RISE:
            raise SystemExit(f"{name}: la marca «{mark}» no tiene un ataque claro cerca: la energía sube {found['subida_db']} dB y hacen falta {MIN_RISE}")
        wrong("s_medido_en_el_audio", AUDIO_SLACK)


def check_mix(name, mixed, together, margin):
    """`mixed`: lo que da `mix_with_voice`; `together`: el volumen y el pico del archivo ya codificado."""
    if abs(together["lufs"] - MASTER) > 1:
        raise SystemExit(f"{name}: con la voz sale a {together['lufs']} LUFS y tenían que ser {MASTER} ±1")
    if together["pico"] > PEAK:
        raise SystemExit(f"{name}: con la voz el pico es {together['pico']} dBTP y el máximo son {PEAK}")
    if not margin - 1 <= mixed["lu_de_la_voz_a_la_musica"] <= margin + MARGIN_OVER:
        raise SystemExit(f"{name}: la música queda a {mixed['lu_de_la_voz_a_la_musica']} LU de la voz y se pedían {margin}")


def margin_of(value):
    """El `--margen` pedido."""
    low, high = MARGINS
    try:
        number = float(value)
    except ValueError:
        number = math.nan
    if not low <= number <= high:
        raise argparse.ArgumentTypeError(f"el margen va de {low} a {high} LU y se pide {value}")
    return int(number) if number == int(number) else number


def noted_samples(out):
    """Las muestras ya apuntadas en la ficha de `out`; se niega si la ficha no es de este script, para no pisarla."""
    path = Path(out) / "fuentes.json"
    if not path.exists():
        return {}
    try:
        samples = json.loads(path.read_text())["muestras"]
    except (ValueError, KeyError, TypeError):
        samples = None
    if not (isinstance(samples, dict) and samples and set(samples) <= set(PIECES)):
        raise SystemExit(f"{path} no es una ficha de voz.py (la de otro script, o no se puede leer): elige otra carpeta en --salida")
    return samples


def check_video(video, expected=VIDEO_S):
    video = Path(video).resolve()
    if not video.is_file():
        raise SystemExit(f"falta el vídeo: {video}")
    seconds = sonido.seconds_of(video)
    if abs(seconds - expected) > 0.05:
        raise SystemExit(f"el borrador dura {seconds:.2f} s y se esperaban {expected}: ha cambiado. Mira cuánto lleva delante y corrige LEAD y VIDEO_S: {video}")
    return video


def make(base, out, video, names, margin=MARGIN):
    video = check_video(video)
    sonido.check_length(LENGTH, "la muestra")
    sonido.check_outside_repo(out)
    noted = noted_samples(out)
    found = problems(base, names)
    if found:
        raise SystemExit("No se puede tocar; instálalo como dice motor/muestreado.md:\n- " + "\n- ".join(found))
    base, out = Path(base).resolve(), Path(out).resolve()
    (base / "trabajo/voz").mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(dir=base / "trabajo/voz"))
    here = Path(__file__).resolve().parent
    mounts = [x for f in ("sonido.py", "arreglos.py", "voz.py") for x in ("-v", f"{here / f}:/{f}:ro")]
    out.mkdir(parents=True, exist_ok=True)
    try:
        # Copia propia: el borrador puede sobrescribirse mientras se trabaja.
        film = Path(shutil.copy(video, work / "borrador.mp4"))
        check_video(film)
        picture, voice = work / "imagen.mp4", work / "voz.wav"
        arreglos.ffmpeg("-ss", FROM + LEAD, "-i", film, "-map", "0:a:0", "-t", LENGTH, "-ar", sonido.RATE, "-ac", 2, "-c:a", "pcm_f32le", voice)
        check_voice_end(speech(silences(voice, sonido.loudness(voice)["lufs"] - 25, 0.25)))
        subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{base}:{base}:ro", "-v", f"{work}:{work}", *mounts, sonido.IMAGE, "python3", "-I",
                        "/voz.py", "dentro", "--base", str(base), "--trabajo", str(work), "--muestra", *names], check=True)
        report = json.loads((work / "medidas.json").read_text())
        arreglos.ffmpeg("-ss", FROM + LEAD, "-i", film, "-map", "0:v:0", "-t", LENGTH, "-c:v", "libx264", "-preset", "fast", "-crf", 20, "-pix_fmt", "yuv420p", picture)
        card_path = out / "fuentes.json"
        card = {"creditos": arreglos.CREDIT,
                "que_es": "Muestras de dirección. No son entregas y nadie las ha oído todavía: las cifras son hechos, no calidad.",
                "cadena": {"interprete": "sfizz_render 1.2.3", "semilla": SEED, "limitador_de_la_musica": "no hay", "objetivo_lufs": LUFS, "fundido_s": [LENGTH - FADE_S, LENGTH],
                           "por_instrumento": {n: {k: sonido.INSTRUMENTS[n][k] for k in ("banco", "corte", "eq", "ataque", "caida")} for n in SPAN},
                           "con_voz": f"como la mezcla el vídeo: voz a {VOICE} LUFS, música por debajo los LU de `con_voz.margen_lu` de cada muestra ({MARGIN} por defecto) "
                                      f"mientras hay voz y {PAUSE} cuando calla, y todo a {MASTER} LUFS con un limitador a {CEILING} dB"},
                "bancos": sonido.BANKS, "muestras": noted}                  # al rehacer una sola, las otras siguen apuntadas
        source = {"archivo": video.name, "segundos": VIDEO_S, "delante_s": LEAD, "desde_s": round(FROM + LEAD, 2), "hasta_s": round(FROM + LEAD + LENGTH, 2),
                  "sha256": hashlib.sha256(film.read_bytes()).hexdigest()}
        # Se prepara aparte, dentro de `out` para que el traslado sea un cambio de nombre.
        with tempfile.TemporaryDirectory(dir=out, prefix=".nuevas-") as folder:
            new = Path(folder)
            for name in names:
                raw, wav, mp3 = work / f"{name}.f32.wav", new / f"{name}.wav", new / f"{name}.mp3"
                arreglos.ffmpeg("-i", raw, "-af", f"volume={LUFS - sonido.loudness(raw)['lufs']:.3f}dB:precision=double", "-ar", sonido.RATE, "-c:a", "pcm_s24le", wav)
                arreglos.ffmpeg("-i", wav, "-c:a", "libmp3lame", "-b:a", "320k", mp3)
                final, seconds, data = sonido.loudness(wav), sonido.seconds_of(wav), report["muestras"][name]
                if abs(seconds - LENGTH) > 0.001 or final["pico"] > PEAK or abs(final["lufs"] - LUFS) > 0.3:
                    raise SystemExit(f"{name}: {seconds} s, {final}; tenían que ser {LENGTH} s, {LUFS} LUFS ±0,3 y {PEAK} dBTP como mucho")
                check_marks(name, data["marcas"])
                gaps = silences(wav, final["lufs"] - GAP_DB, GAP_S)
                if gaps:
                    raise SystemExit(f"{name}: huecos de {GAP_S} s o más: {gaps}")
                mixed = mix_with_voice(voice, wav, work, work / "mezcla.wav", margin)
                for sound, kind in ((work / "mezcla.wav", "con-voz"), (wav, "sola")):
                    arreglos.ffmpeg("-i", picture, "-i", sound, "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "384k", "-t", LENGTH,
                                    "-movflags", "+faststart", new / f"{name}-{kind}.mp4")
                together = sonido.loudness(new / f"{name}-con-voz.mp4")
                check_mix(name, mixed, together, margin)
                card["muestras"][name] = {
                    "que": PIECES[name]["que"], "fuente": WORKS[name], "partes": [dict(zip(("voz", "instrumento", "db", "posicion"), p)) for p in PIECES[name]["partes"]],
                    "tempo": tempo_of(name), "segundos": seconds, **final, "huecos": gaps, "borrador": source,
                    "con_voz": {**mixed, "lufs": together["lufs"], "pico": together["pico"]}, **data,
                    "afinacion_corregida_solo_25_cents": [p for p in report["dudosas"] if any(p in v for v in data["muestras"].values())],
                    "sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(new.glob(f"{name}[.-]*"))}}
            card["muestras"] = dict(sorted(card["muestras"].items()))
            (new / "fuentes.json").write_text(json.dumps(card, ensure_ascii=False, indent=1) + "\n")
            # La ficha vieja se retira antes y la nueva va la última: si el traslado falla, no quedan audios nuevos con la ficha vieja.
            card_path.unlink(missing_ok=True)
            for path in sorted(new.iterdir(), key=lambda p: p.name == "fuentes.json"):
                path.replace(out / path.name)
        return {name: card["muestras"][name] for name in names}
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("orden", choices=("comprobar", "hacer", "dentro"))
    parser.add_argument("--muestra", nargs="+", choices=tuple(PIECES), default=list(PIECES), help="solo estas; sin ella, todas")
    parser.add_argument("--base", default=str(sonido.BASE))
    parser.add_argument("--salida")
    parser.add_argument("--video")
    parser.add_argument("--margen", type=margin_of, default=MARGIN, help="LU de la música bajo la voz mientras hay voz")
    parser.add_argument("--trabajo")
    args = parser.parse_args(argv)
    sonido.INSTRUMENTS.update(VARIANTS)
    if args.orden == "dentro":
        inside(args.base, args.trabajo, args.muestra)
        return 0
    if args.orden == "comprobar":
        found = problems(args.base, args.muestra)
        print("\n".join(found) or "Está todo: las obras, los bancos y sus muestras.")
        return 1 if found else 0
    if not args.salida or not args.video:
        parser.error("hacer necesita --salida y --video")
    for name, data in make(args.base, args.salida, args.video, args.muestra, args.margen).items():
        marks = {k: v["s_medido_en_el_audio"] for k, v in data["marcas"].items()}
        print(f"{name}: {data['lufs']} LUFS, {data['pico']} dBTP, {data['lra']} LU; marcas {marks}; 300-3000 Hz {data['zona_de_la_voz_300_3000_hz']}; "
              f"voz a música {data['con_voz']['lu_de_la_voz_a_la_musica']} LU; {data['nivel_db']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
