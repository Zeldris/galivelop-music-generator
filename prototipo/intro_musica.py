#!/usr/bin/env python3
"""La música de la intro de cine del faro (P-nza5wd, GVMG-92), en dos candidatas con instrumentos grabados y sin efectos de agua.

  python3 intro_musica.py comprobar [--base <carpeta>]
  python3 intro_musica.py hacer --salida <carpeta> [--base <carpeta>] [--rehacer]

No es una entrega: elige la persona tras la Escucha, con el agua ya puesta (`intro_faro.py`). Todo va en segundos del vídeo. De cada candidata salen la
mezcla y sus pistas por grupo, que sumadas dan la mezcla. Sin limitador, percusión ni voces. `--salida` va fuera del repo.
Dirección: `docs/tasks/P-nza5wd.md`.

En disco no hay violines ni violas con arco, ni un chelo solo (bancos de `sonido.BANKS`, mirado el 2026-12-29): la cuerda con arco es la sección de chelos (llega al fa5) y el contrabajo de VSCO 2 CE.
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
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))     # dentro de la imagen se corre con -I
import eco  # noqa: E402
import faro_trailer as faro  # noqa: E402
import gorhorn  # noqa: E402
import marca  # noqa: E402
import procedencia  # noqa: E402
import sonido  # noqa: E402
import tribu  # noqa: E402
import voz  # noqa: E402

RATE = sonido.RATE
FRAMES, FPS = 539, 24
SIZE = FRAMES * RATE // FPS                     # 1.078.000 muestras
SECONDS = SIZE / RATE
LUFS, PEAK = -20.0, -3.0                        # la mezcla con el agua sube luego a -18
TOLERANCE = 0.015                               # lo que puede separarse un ataque medido de su marca
# Un ataque se busca por encima de `ATTACK_HZ`: con todo el espectro, el batido de las notas del arpa que siguen sonando sube hasta 4,8 dB y pasa por ataque.
# Medido quitando cada nota (2026-12-30): las que están suben 4,7 dB o más; donde falta la nota, 1,6 como mucho.
ATTACK_HZ, MIN_RISE_DB = 3000, 3.0

LETTERS = (("G", 7.81), ("A", 8.37), ("L", 8.93), ("I", 9.68), ("V", 10.03), ("E", 10.57), ("L", 11.11), ("O", 11.63), ("P", 12.13))
# El GV empieza a teñirse en 14,17 y llega a su azul más vivo en 14,54 (color del disco, fotograma a fotograma, el 2026-12-29): en 14,25 ya se ve encenderse.
LIGHT = 14.25
MOTIF = tuple(zip((n for n, _ in marca.MOTIFS[marca.CHOSEN]["motivo"]), (12.70, 13.20, 13.70, LIGHT)))
MOTIF_SPAN = (12.5, 14.5)
WHITE = (3.3, 4.0)                              # sube hasta el blanco
VEIL = (4.0, 6.0)                               # suena velada y se abre
GAP = (6.0, 7.8)                                # hueco: aquí no empieza ninguna nota
GAP_QUIET = (6.6, 7.7)                          # donde se mide el hueco
GAP_UNDER_DB = 18.0                             # cuánto queda, como poco, por debajo de las letras
DARK = 15.0                                     # desde aquí puede haber notas prestadas
WAVE = 20.5                                     # la ola lo tapa todo
FAR = (WAVE, 21.5)                              # donde empieza la nota lejana
FADE = (21.5, SECONDS)
BORROWED = {3, 8, 10}                           # mi, la y si bemoles
VEIL_HZ = ((0, 16000), (3.85, 16000), (4.08, 480), (4.7, 650), (5.4, 1700), (6.0, 16000), (SECONDS, 16000))
VEIL_BANK = (480, 800, 1300, 2200, 3700, 6500, 16000)       # paso bajo, en Hz; entre dos vecinos se funde

# Los instrumentos con arco y de viento que no están en la tabla de `sonido.py`. «chelos llenos» usa solo la toma fuerte: habla antes y no cambia de
# afinación a mitad de frase; lo suave lo pone la dinámica escrita. Al pizzicato se le quitan tres tomas
# (las dos de la1 y una de sol#1) desafinadas de origen más de lo que se corrige: esas notas salen de las vecinas.
SOFT_BOW = [("campana", 3200, -3.0, 0.8), ("agudos", 6000, -3.0, 0.7)]
OWN = {"trompas": faro.WINDS["trompas"], "contrabajo con arco": tribu.INSTRUMENTS["contrabajo con arco"],
       "chelos": {**tribu.INSTRUMENTS["chelos"], "eq": SOFT_BOW},
       "contrabajo pizz.": {**sonido.INSTRUMENTS["contrabajo pizz."], "patron": r"_(?P<nota>(?!A1|G#1_v1_rr1)[A-G]#?\d)_v(?P<capa>1)_rr\d\.wav$"},
       "chelos llenos": {**tribu.INSTRUMENTS["chelos"], "capas": ["3"], "ataque": 25, "caida": 0.45, "eq": SOFT_BOW}}
# Notas que toca cada uno (MIDI) y segundos que tarda en hablar: se adelanta eso para que el ataque caiga donde está escrito.
PLAYS = {
    "arpa": ((41, 84), 0.0), "piano": ((40, 81), 0.0), "contrabajo pizz.": ((36, 55), 0.012),
    "contrabajo con arco": ((35, 55), 0.08), "chelos": ((36, 76), 0.15), "chelos llenos": ((36, 76), 0.05), "trompas": ((41, 77), 0.06),
}
SUSTAINED = ("contrabajo con arco", "chelos", "chelos llenos", "trompas")       # una línea por voz: no se pisa a sí misma
LEGATO = 0.07                                   # segundos que un arco o una trompa se queda en la nota cuando ya entra la siguiente


def voice(group, instrument, db, pan, notes, shape=(), **more):
    """`notes`: (MIDI, segundo, duración, fuerza). `shape`: la dinámica, (segundo, dB) en línea recta. `lejos`: 0 aquí, 1 lejos (más sala, menos agudos)."""
    return {"grupo": group, "instrumento": instrument, "db": db, "posicion": pan, "notas": notes, "dinamica": shape, "lejos": 0.0, **more}


def line(times, pitches, force, end):
    """Una voz ligada: cada nota dura hasta la siguiente y la última, hasta `end`."""
    return [(n, t, round(b - t, 3), force) for n, t, b in zip(pitches, times, [*times[1:], end], strict=True)]


def run(pitches, start, end, forces, ring, bend=1.0):
    """Notas de `start` a `end` (la última cae ahí), con la fuerza en línea recta; `bend` menor que 1 las aprieta hacia el final."""
    last = len(pitches) - 1
    return [(n, round(start + (end - start) * (i / last) ** bend, 3), ring, round(forces[0] + (forces[1] - forces[0]) * i / last)) for i, n in enumerate(pitches)]


def rolling(chords, end, steps, forces, order, ring=0.9):
    """Figuras sobre acordes [(segundo, notas)]: `order` dice qué nota del acorde toca cada paso; el paso va de `steps[0]` a `steps[1]` segundos."""
    out, start = [], chords[0][0]
    for (at, notes), until in zip(chords, [t for t, _ in chords[1:]] + [end], strict=True):
        i, now = 0, at
        while now < until - 0.06:
            part = (now - start) / (end - start)
            force = forces[0] + (forces[1] - forces[0]) * part + (7 if order[i % len(order)] == 0 else 0)
            out.append((notes[order[i % len(order)]], round(now, 3), ring, round(force)))
            now += steps[0] + (steps[1] - steps[0]) * part
            i += 1
    return out


def letters(pitches, forces, ring=1.3):
    return [(n, at, ring, force) for n, (_, at), force in zip(pitches, LETTERS, forces, strict=True)]


AT = [at for _, at in LETTERS]
M = [at for _, at in MOTIF]
RISING = (50, 53, 57, 66, 64, 68, 72, 76, 82)   # fuerza de cada letra: crece, con peso en la G y en la I


def orchestra():
    """Do mayor de himno: I, IV y V con el bajo que camina; en lo oscuro, el motivo en menor en las trompas y la bemol, si bemol hacia la ola."""
    waves = [(15.4, (48, 55, 60, 63, 67, 72)), (16.75, (53, 56, 60, 65, 68, 72)), (17.85, (55, 59, 62, 67, 71, 74)), (18.8, (56, 60, 63, 68, 72, 75)),
             (19.7, (58, 62, 65, 70, 74, 77))]
    dark = [t for t, _ in waves]
    under = ((7.79, -45), (7.88, -9), (9.6, -6), (9.8, -4), (12.1, -2), (12.55, -2), (12.64, -9), (12.72, -7), (12.85, -1), (14.2, 1), (14.7, 0), (15.3, -5), (17.5, -4), (19.0, -1), (20.35, 2), (20.75, -14), (21.1, -45))
    opening = ((0, -14), (0.9, -7), (2.8, -8), (3.3, -7), (3.95, 0), (4.15, -5), (5.4, -9), (6.1, -22), (6.6, -45))
    # Las notas largas crecen: cada una empieza algo por debajo y llega.
    lead = ((7.79, -45), (7.88, -10), (9.6, -6), (9.8, -4), (11.0, -3), (12.1, -1), (12.55, -2), (12.64, -9), (12.72, -7), (12.85, -1), (13.15, 0), (13.65, 0), (14.2, -1), (14.7, 3), (15.35, -6), (16.6, -2),
            (17.8, -1), (18.75, 1), (19.7, 2), (20.35, 4), (20.75, -14), (21.1, -45))
    return {"que": "De cine y ancha: chelos con arco, contrabajo, trompas y arpa en do mayor de himno, con el motivo en menor en las trompas cuando llega la ola",
            "sala": (2.3, -9.0), "voces": {
        "bajo": voice("cuerda", "contrabajo con arco", -3, 0.0,
                      [(36, 0.1, 3.0, 66), (43, 3.12, 1.78, 66), (36, 4.95, 1.3, 60)]
                      + line([7.81, 8.93, 9.68, 10.57, 11.11, 11.63, *M], [36, 35, 41, 40, 41, 43, 40, 41, 43, 36], 78, 15.38)
                      + line(dark, [36, 41, 43, 44, 46], 80, 20.7), [*opening, *under]),
        "chelos abajo": voice("cuerda", "chelos", -4, 0.18, [(48, 0.25, 2.85, 62), (50, 3.12, 1.78, 64), (48, 4.95, 1.3, 60)], opening),
        "chelos en medio": voice("cuerda", "chelos", -6, -0.12, [(60, 3.12, 3.1, 62)], opening),
        "chelos arriba": voice("cuerda", "chelos", -6, -0.35, [(65, 3.12, 1.78, 62), (64, 4.95, 1.3, 58)], opening),
        "chelos graves": voice("cuerda", "chelos llenos", -5, 0.2,
                               line([7.81, 8.93, 9.68, 10.57, 11.11, 11.63, *M], [48, 47, 53, 52, 53, 55, 52, 53, 55, 48], 80, 15.38)
                               + line(dark, [48, 53, 55, 56, 58], 82, 20.7), under),
        "chelos tenor": voice("cuerda", "chelos llenos", -7, -0.1,
                              line([7.81, 8.93, 9.68, 10.57, 11.11, 11.63, 12.40, *M], [55, 55, 57, 55, 57, 62, 59, 60, 57, 62, 64], 78, 15.38)
                              + line(dark, [55, 56, 62, 60, 65], 80, 20.7), under),
        "chelos melodía": voice("cuerda", "chelos llenos", -2, -0.35,
                                line([*AT, *M], [55, 60, 62, 64, 65, 67, 69, 71, 74, *(n for n, _ in MOTIF)], 84, 15.38)
                                + line(dark, [63, 68, 71, 72, 74], 80, 20.7), lead),
        "trompa 1": voice("trompas", "trompas", -4, 0.35,
                          line([9.68, 10.57, 11.11, 11.63, 12.40, *M], [60, 60, 60, 62, 62, 55, 60, 59, 60], 74, 15.3)
                          + line([15.9, 16.75, 17.85, 18.8, 19.7], [55, 60, 59, 63, 62], 76, 20.7),
                          ((9.6, -9), (12.1, -4), (12.55, -4), (12.64, -11), (12.72, -9), (12.85, -3), (14.2, 0), (14.7, 1), (15.3, -9), (15.85, -5), (17.3, -2), (18.75, 0), (19.2, 2), (20.35, 3), (20.75, -14), (21.1, -45))),
        "trompa 2": voice("trompas", "trompas", -7, 0.15,
                          line([9.68, 10.57, 11.11, 11.63, *M], [53, 55, 57, 55, 55, 57, 55, 55], 72, 15.3) + line(dark[1:], [53, 50, 56, 58], 74, 20.7), under),
        "trompa lejana": voice("trompas", "trompas", -9, -0.2, [(60, 20.95, 1.5, 58)], ((20.9, -5), (21.4, 0), (22.3, -4)), lejos=0.55),
        "arpa": voice("arpa", "arpa", -1, -0.15, letters((55, 60, 62, 64, 65, 67, 69, 71, 74), RISING) + [(n, t, 1.4, f) for (n, t), f in zip(MOTIF, (86, 84, 84, 92))],
                      ((0, 0), (15, 0))),
        "arpa acordes": voice("arpa", "arpa", -6, 0.1,
                              [(67, 0.75, 2.4, 56), (74, 1.62, 2.4, 50), (71, 2.45, 2.0, 54)]
                              + run((55, 60, 62, 65, 67, 69, 72, 74, 77, 79), 2.98, 3.9, (44, 80), 1.6, 0.85)
                              + [(67, 4.42, 1.6, 54), (72, 5.0, 1.5, 50), (76, 5.62, 1.0, 44)]
                              + [(43, 7.81, 1.3, 50), (53, 9.68, 1.2, 58), (55, 10.57, 1.0, 58), (57, 11.11, 1.0, 60), (59, 11.63, 1.0, 62), (55, 12.13, 1.0, 64)]
                              + [(n, round(M[c] + 0.125 * (i + 1), 3), 0.9, 58 + 5 * c + 2 * i) for c, chord in enumerate(((52, 60, 64), (53, 60, 65), (55, 62, 67))) for i, n in enumerate(chord)]
                              + run((48, 55, 60, 64, 67, 72, 74, 79), 14.34, 14.98, (62, 74), 1.6)
                              + rolling(waves, 20.45, (0.25, 0.125), (46, 86), (0, 1, 2, 3, 4, 5, 4, 3, 2, 1)),
                              ((0, 0), (15.3, -4), (19.0, -2), (20.3, 0), (20.8, -12), (21.2, -45))),
    }}


def piano():
    """Do mayor por el lado de la menor: el motivo se armoniza en menor y el mi cae flotando sobre fa; en lo oscuro canta el chelo, que lo lleva a la menor."""
    waves = [(15.6, (45, 52, 57, 60, 64)), (16.55, (41, 53, 57, 60, 65)), (17.5, (40, 52, 56, 59, 64)), (18.45, (41, 53, 57, 60, 64)), (19.4, (40, 52, 56, 62, 64))]
    dark = [t for t, _ in waves]
    bow = ((0, -12), (1.0, -5), (2.9, -6), (3.95, 1), (4.15, -5), (5.4, -9), (6.1, -24), (6.6, -45), (15.3, -45), (15.6, -8), (17.5, -5), (19.4, -1), (20.35, 1),
           (20.75, -14), (21.1, -45))
    left = [(45, 7.81, 1.1, 50), (52, 7.81, 1.1, 46), (43, 8.93, .75, 50), (55, 8.93, .75, 46), (41, 9.68, .9, 60), (53, 9.68, .9, 52), (60, 9.68, .9, 50), (57, 10.03, .5, 48),
            (40, 10.57, .55, 58), (55, 10.57, .55, 50), (59, 10.57, .55, 50), (50, 11.11, .52, 60), (57, 11.11, .52, 52), (65, 11.11, .52, 52),
            (43, 11.63, .5, 62), (59, 11.63, .5, 54), (62, 11.63, .5, 54), (43, 12.13, .55, 60), (60, 12.13, .55, 56), (65, 12.13, .55, 56)]
    flowing = [(n, round(M[c] + dt, 3), ring, 56 + 4 * c) for c, (chord, ring) in enumerate((((40, 55, 59), .5), ((45, 57, 64), .5), ((47, 55, 62), .54)))
               for n, dt in zip(chord, (0, .17, .33))]
    landing = [(41, 14.25, .75, 72), (53, 14.42, .6, 60), (57, 14.57, .6, 60), (60, 14.72, .5, 60), (48, 14.9, .7, 66), (55, 15.05, .55, 56), (60, 15.2, .45, 54), (64, 15.35, .4, 50)]
    return {"que": "Íntima y con aire: piano de cola en registro medio, arpa, contrabajo y chelo; se mueve por la menor y el chelo canta el motivo a oscuras",
            "sala": (1.7, -12.0), "voces": {
        "bajo con arco": voice("contrabajo", "contrabajo con arco", -5, 0.05,
                               [(45, 0.1, 2.95, 66), (41, 3.1, 1.7, 66), (43, 4.85, 1.3, 60)] + line(dark, [45, 41, 40, 41, 40], 78, 20.7), bow),
        "bajo": voice("contrabajo", "contrabajo pizz.", -4, 0.05,
                      [(45, 7.81, 1.0, 62), (43, 8.93, .7, 62), (41, 9.68, .85, 72), (40, 10.57, .5, 68), (38, 11.11, .5, 70), (43, 11.63, .5, 72), (43, 12.13, .5, 68),
                       (40, 12.70, .45, 74), (45, 13.20, .45, 76), (47, 13.70, .5, 78), (41, 14.25, .6, 84), (36, 14.9, .7, 74)]
                      + [(n, t, .7, f) for n, t, f in zip((45, 41, 40, 41, 40), dark, (66, 70, 74, 80, 86))]),
        "chelo suave": voice("chelo", "chelos", -6, -0.25, [(60, 3.1, 1.7, 62), (59, 4.85, 1.3, 58)], bow),
        "chelo": voice("chelo", "chelos llenos", -1, -0.25,
                       line([9.68, 10.57, 11.11, 11.63, 12.13, *M, 14.9], [60, 59, 57, 62, 60, 59, 60, 62, 57, 60], 76, 15.5)
                       + [(64, 15.75, .8, 78), (69, 16.55, .95, 80), (68, 17.5, .95, 82), (72, 18.45, .95, 86), (71, 19.4, 1.3, 86)],
                       ((9.6, -12), (10.4, -7), (12.6, -6), (14.2, -4), (14.8, -2), (15.4, -10), (15.7, -5), (16.3, -1), (17.4, -1), (18.4, 1), (19.0, 3), (20.3, 3), (20.75, -14),
                        (21.1, -45))),
        "piano": voice("piano", "piano", 0, 0.05,
                       [(64, 0.65, 2.3, 50), (71, 1.38, 2.0, 46), (67, 2.28, 1.4, 50)]
                       + run((57, 60, 64, 67, 69, 72, 74, 76), 2.98, 3.86, (40, 62), 1.5, 0.85) + [(67, 4.4, 1.4, 56), (64, 5.05, 1.2, 50), (71, 5.6, .9, 44)]
                       + letters((57, 60, 64, 67, 69, 71, 72, 74, 79), RISING, 0.95) + [(n, t, d, f) for (n, t), d, f in zip(MOTIF, (.52, .52, .57, 1.5), (80, 86, 84, 96))],
                       ((0, 0), (2.9, 0), (3.8, -3), (4.3, 0))),
        "piano izquierda": voice("piano", "piano", -5, -0.05, [(57, 4.4, 1.4, 48), (60, 4.4, 1.4, 48), (55, 5.05, 1.4, 44), (59, 5.05, 1.4, 44)] + left + flowing + landing
                                 + rolling(waves, 20.45, (0.24, 0.17), (48, 92), (0, 2, 4, 1, 3, 4, 2, 3), .6),
                                 ((0, 0), (15.0, 0), (15.6, -2), (20.3, -1), (20.8, -12), (21.2, -45))),
        "piano lejano": voice("piano", "piano", -5, 0.1, [(76, 20.95, 1.5, 58)], lejos=0.4),
        "arpa": voice("arpa", "arpa", -9, -0.3,
                      run((60, 65, 69, 72, 76, 79), 3.34, 3.95, (46, 72), 1.4, 0.9) + letters((57, 60, 64, 67, 69, 71, 72, 74, 79), RISING)
                      + run((60, 64, 67, 69, 72, 76, 79), 14.40, 15.05, (66, 58), 1.4)
                      + [e for i, (t, chord) in enumerate((t, c) for t, c in waves[2:]) for e in run((*chord[1:], *(n + 12 for n in chord[2:4])), t + .12, t + .84, (52 + 8 * i, 70 + 8 * i), .8)],
                      ((0, 0), (20.3, 0), (20.8, -12), (21.2, -45))),
    }}


CANDIDATES = {"1-orquesta": orchestra(), "2-piano": piano()}
LETTER_VOICE = {"1-orquesta": "arpa", "2-piano": "piano"}      # la voz que lleva la nota de cada letra y el motivo
GROUPS = {"1-orquesta": ("cuerda", "trompas", "arpa"), "2-piano": ("piano", "arpa", "contrabajo", "chelo")}


@contextlib.contextmanager
def instruments():
    before = dict(sonido.INSTRUMENTS)
    sonido.INSTRUMENTS.update(OWN)
    try:
        yield
    finally:
        sonido.INSTRUMENTS.clear()
        sonido.INSTRUMENTS.update(before)


def check_music(name, music):
    """Lo que se puede comprobar de lo escrito."""
    def stop(why):
        raise ValueError(f"{name}: {why}")
    voices = music["voces"]
    lead = {}
    for note, at, *_ in voices[LETTER_VOICE[name]]["notas"]:
        lead.setdefault(at, []).append(note)
    sung = []
    for letter, at in LETTERS:
        if len(lead.get(at, [])) != 1:
            stop(f"la letra {letter} ({at} s) necesita una nota, y solo una, en su marca")
        sung += lead[at]
    if any(b <= a for a, b in zip(sung, sung[1:])):
        stop(f"la línea de las letras tiene que subir: {sung}")
    if [(n, at) for at, notes in sorted(lead.items()) if MOTIF_SPAN[0] <= at <= MOTIF_SPAN[1] for n in notes] != list(MOTIF):
        stop("el motivo no está entero y en su sitio")
    last = []
    for label, part in voices.items():
        instrument, notes = part["instrumento"], sorted(part["notas"], key=lambda n: (n[1], n[0]))
        if instrument not in PLAYS:
            stop(f"{label}: «{instrument}» no es de esta música (ni percusión ni voces)")
        if part["grupo"] not in GROUPS[name]:
            stop(f"{label}: grupo desconocido, {part['grupo']}")
        (low, high), _ = PLAYS[instrument]
        for note, at, length, force in notes:
            where = f"{label}: la nota {sonido.note_name(note)} en {at} s"
            if not low <= note <= high:
                stop(f"{where} se sale del registro de «{instrument}»")
            if note % 12 not in (marca.SCALE | BORROWED if at >= DARK else marca.SCALE):
                stop(f"{where} se sale de do mayor")
            if GAP[0] <= at < GAP[1]:
                stop(f"{where} cae en el hueco de antes de la primera letra")
            if not (0 <= at and at + length <= SECONDS + 0.05 and length > 0 and 20 <= force <= 110):
                stop(f"{where}: segundo, duración o fuerza fuera de margen")
            if at >= WAVE:
                last.append((label, at))
        if instrument in SUSTAINED:
            for (_, a, length, _), (_, b, *_) in zip(notes, notes[1:]):
                if a + length > b + 0.002:
                    stop(f"{label}: la nota de {a} s pisa a la de {b} s")
    if len(last) != 1 or not FAR[0] <= last[0][1] <= FAR[1] or not voices[last[0][0]]["lejos"]:
        stop(f"desde la ola tiene que empezar una sola nota, lejana, entre {FAR[0]} y {FAR[1]} s: {last}")


def marked(at):
    return any(abs(at - m) < 0.001 for m in (*AT, *M))


def perform(label, part, seed=sonido.SEED):
    """[(nota, fuerza, inicio, fin)] de una voz. Lo que cae en una marca va exacto; lo demás se mueve unos milisegundos, como una mano."""
    rng = random.Random(f"{seed}-{label}")
    out = []
    for note, at, length, force in sorted(part["notas"], key=lambda n: (n[1], n[0])):
        begin = at if marked(at) else max(at + max(min(rng.gauss(0, 0.006), 0.014), -0.014), 0.0)
        out.append((note, min(max(round(force + rng.uniform(-2.5, 2.5)), 20), 110), begin, at + length + (LEGATO if part["instrumento"] in SUSTAINED else 0.03)))
    return sonido.damped(out)


def problems(base):
    reach = {}
    for music in CANDIDATES.values():
        for part in music["voces"].values():
            reach.setdefault(part["instrumento"], set()).update(n[0] for n in part["notas"])
    with instruments():
        return sonido.missing(base, works=[], reach=reach, any_layer=True)


# --- Señal (numpy y scipy, dentro de la imagen) ----------------------------------------------------------------------------------------------

def hall(tail):
    """Una sala grande: como `sonido.room`, con la cola de `tail` segundos y los reflejos más tarde. Siempre la misma."""
    import numpy as np
    from scipy.signal import butter, sosfilt
    rng, n = np.random.default_rng(sonido.SEED), int(tail * 1.3 * RATE)
    t, out = np.arange(n) / RATE, np.zeros((n, 2))
    for low, high, share in ((200, 800, 1.0), (800, 2500, 0.85), (2500, 5500, 0.5)):
        out += sosfilt(butter(2, [low, high], "band", fs=RATE, output="sos"), rng.standard_normal((n, 2)), axis=0) * (10 ** (-3 * t / (tail * share)))[:, None]
    out *= np.clip((t - 0.025) / 0.05, 0, 1)[:, None]
    out *= (np.cos(np.linspace(0, np.pi / 2, n)) ** 0.5)[:, None]
    out /= np.sqrt((out ** 2).sum(0))
    return sosfilt(butter(2, [200, 6000], "band", fs=RATE, output="sos"), out, axis=0)


def shaped(x, points):
    """La dinámica escrita: dB en línea recta entre puntos."""
    import numpy as np
    if not points:
        return x
    at, db = zip(*points)
    return x * 10 ** (np.interp(np.arange(len(x)) / RATE, at, db) / 20)[:, None]


def veiled(x, curve=VEIL_HZ, bank=VEIL_BANK):
    """Un paso bajo que se mueve por `curve`: funde filtros vecinos de fase cero, así que la suma de las pistas sigue siendo la mezcla. El último es sin filtro."""
    import numpy as np
    from scipy.signal import butter, sosfiltfilt
    moving = [t for (t, hz), (_, other) in zip(curve, curve[1:]) if hz < bank[-1] or other < bank[-1]]
    lo, hi = round(moving[0] * RATE), round(next(t for t, hz in curve if t > moving[-1]) * RATE)
    at, hz = zip(*curve)
    place = np.interp(np.interp(np.arange(lo, hi) / RATE, at, np.log(hz)), np.log(bank), np.arange(len(bank)))
    margin = RATE // 4
    piece, wet = x[max(lo - margin, 0):hi + margin], np.zeros((hi - lo, x.shape[1]))
    skip = lo - max(lo - margin, 0)
    for i, cutoff in enumerate(bank):
        got = piece if i == len(bank) - 1 else sosfiltfilt(butter(1, cutoff, "low", fs=RATE, output="sos"), piece, axis=0)
        wet += got[skip:skip + hi - lo] * np.clip(1 - np.abs(place - i), 0, 1)[:, None]
    out = x.copy()
    out[lo:hi] = wet
    return out


def level(x, a, b):
    import numpy as np
    return float(10 * np.log10(np.mean(x[round(a * RATE):round(b * RATE)] ** 2) + 1e-20))


def assemble(dry, send, room, room_db):
    """{grupo: señal} con la sala, el velo y el fundido. La sala va a `room_db` de lo seco, igual para todos los grupos."""
    import numpy as np
    wet = {k: eco.wet(dry[k] + send[k], room) for k in dry}
    whole = sum(dry.values())
    scale = 10 ** (room_db / 20) * np.sqrt(np.mean(whole ** 2) / np.mean(sum(wet.values()) ** 2))
    return {k: gorhorn.narrow_below(eco.faded(veiled(dry[k] + wet[k] * scale), FADE), 120) for k in dry}


def measure(mix, lead):
    """Las medidas de la mezcla. Los ataques, en `lead`: la voz de `LETTER_VOICE` sola y en mono. En la mezcla, los de otras voces taparían que falta uno."""
    marks = {**{f"{k} {at}": at for k, at in LETTERS}, **{f"motivo {n} {at}": at for n, at in MOTIF}}
    from scipy.signal import butter, sosfilt
    lead = sosfilt(butter(4, ATTACK_HZ, "high", fs=RATE, output="sos"), lead)
    heard = {k: voz.onset(lead, at, 0.06) for k, at in marks.items()}
    found = {k: round(at, 3) for k, (at, _) in heard.items()}
    loud = level(mix, LETTERS[0][1], M[0])
    return {"muestras": len(mix), "ataques_s": found, "desvio_ms": {k: round((found[k] - at) * 1000) for k, at in marks.items()},
            "subida_db": {k: round(db, 1) for k, (_, db) in heard.items()},
            "hueco_bajo_letras_db": round(loud - level(mix, *GAP_QUIET), 1),
            "tramos_db": {f"{a}-{b}": round(level(mix, a, b), 1) for a, b in ((0, 3), (3.3, 4), (4.1, 6), (GAP[0], GAP_QUIET[0]), GAP_QUIET, (7.8, 9.6), (9.6, 12.5), (12.7, 14.2), (14.2, 15),
                                                                              (15.4, 17.5), (17.5, 19), (19, 20.5), (20.5, 21), (21, 22))},
            "ultimos_20_ms_db": round(level(mix, SECONDS - 0.02, SECONDS), 1), **gorhorn.measure(mix)}


def check_measured(name, got):
    if got["muestras"] != SIZE:
        raise SystemExit(f"{name}: {got['muestras']} muestras y tienen que ser {SIZE}")
    weak = {k: db for k, db in got["subida_db"].items() if db < MIN_RISE_DB}
    if weak:
        raise SystemExit(f"{name}: sin un ataque claro en su marca; la energía sube, en dB, {weak} y hacen falta {MIN_RISE_DB}")
    late = {k: ms for k, ms in got["desvio_ms"].items() if abs(ms) > TOLERANCE * 1000}
    if late:
        raise SystemExit(f"{name}: ataques fuera de su marca, en ms: {late}")
    if got["hueco_bajo_letras_db"] < GAP_UNDER_DB:
        raise SystemExit(f"{name}: el hueco de antes de las letras queda a {got['hueco_bajo_letras_db']} dB y tiene que quedar a {GAP_UNDER_DB}")


def render(base, work, name, facts, used, loose):
    """({grupo: señal}, la voz de las letras sola, en mono y sin sala)."""
    import numpy as np
    music = CANDIDATES[name]
    dry, send = ({g: np.zeros((SIZE, 2)) for g in GROUPS[name]} for _ in range(2))
    for i, (label, part) in enumerate(music["voces"].items()):
        instrument, far = part["instrumento"], part["lejos"]
        # «bajo», para `eco.voice_bus`, es una voz grave: casi en el centro.
        row = ("bajo" if instrument.startswith("contrabajo") else label, instrument, part["db"], part["posicion"])
        x = eco.voice_bus(base, work, f"{name}-{i}", row, perform(label, part), facts, used, SIZE)
        speak = PLAYS[instrument][1]
        x = shaped(faro.ahead(x, speak) if speak else x, part["dinamica"])
        if far:
            from scipy.signal import butter, sosfilt
            x = sosfilt(butter(2, eco.cutoff(far), "low", fs=RATE, output="sos"), x, axis=0)
            send[part["grupo"]] += x * 10 ** (eco.SPLIT_DB * 2 * far / 20)
        dry[part["grupo"]] += x
        if label == LETTER_VOICE[name]:
            lead = x.mean(1)
        loose[label] = {f"{a}-{b}": round(level(x, a, b), 1) for a, b in ((0, 3), (3.3, 6), (7.8, 12.5), (12.7, 15), (15.4, 20.5), (20.9, 22))}
    tail, room_db = music["sala"]
    return assemble(dry, send, hall(tail), room_db), lead


def inside(base, work, names):
    import numpy as np
    from scipy.io import wavfile
    base, work, facts, report = Path(base), Path(work), {}, {}
    with instruments():
        for name in names:
            used, loose = {}, {}
            stems, lead = render(base, work, name, facts, used, loose)
            mix = sum(stems.values())
            scale = 0.5 / np.abs(mix).max()
            wavfile.write(work / f"{name}.f64.wav", RATE, mix * scale)
            for group, x in stems.items():
                wavfile.write(work / f"{name}-{group}.f64.wav", RATE, x * scale)
            report[name] = {**measure(mix * scale, lead * scale), "grupos_db": {g: round(level(x * scale, 0, SECONDS), 1) for g, x in stems.items()}, "voces_db": loose,
                            "tomas": {k: sorted(v) for k, v in used.items()}}
    report["dudosas"] = sorted(str(Path(p).relative_to(base / "bancos")) for p, f in facts.items() if f["dudosa"])
    (work / "medidas.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))


# --- En el anfitrión -------------------------------------------------------------------------------------------------------------------------

def outputs():
    return {*(f"{name}.wav" for name in CANDIDATES), "medidas.json", "pistas"}


def own_card(path):
    """Si ese `medidas.json` es de aquí: tiene estas candidatas."""
    try:
        return set(json.loads(path.read_text())["candidatas"]) == set(CANDIDATES)
    except (ValueError, KeyError, TypeError):
        return False


def check_folder(out, redo=False):
    """La carpeta de salida: fuera del repo y, si ya tiene algo, solo lo de aquí y con `--rehacer`."""
    sonido.check_outside_repo(out)
    out = Path(out).resolve()
    old = tribu.old_copy(out)
    if old.exists():
        raise SystemExit(f"quedó una copia de un intento anterior en {old}: mírala antes de seguir")
    there = {p.name for p in out.iterdir()} if out.is_dir() else set()
    stems = {f"{name}-{g}.wav" for name, groups in GROUPS.items() for g in groups}
    strange = {n for n in there if n not in outputs() or not ((out / n).is_dir() if n == "pistas" else (out / n).is_file())}
    if (out / "pistas").is_dir():
        strange |= {f"pistas/{p.name}" for p in (out / "pistas").iterdir() if p.name not in stems or not p.is_file()}
    if (out / "medidas.json").is_file() and not own_card(out / "medidas.json"):
        strange.add("medidas.json")
    if out.exists() and not out.is_dir() or strange:
        raise SystemExit(f"{out} tiene cosas que no son de intro_musica.py: {', '.join(sorted(strange)) or 'es un archivo'}")
    if there and not redo:
        raise SystemExit(f"{out} ya tiene la música: con --rehacer se sustituye")
    return out


def frames_of(wav):
    with wave.open(str(wav), "rb") as f:
        return f.getnframes(), f.getframerate(), f.getnchannels(), 8 * f.getsampwidth()


def make(base, out, redo=False):
    for name, music in CANDIDATES.items():
        check_music(name, music)
    out = check_folder(out, redo)
    found = problems(base)
    if found:
        raise SystemExit("No se puede tocar; instálalo como dice motor/muestreado.md:\n- " + "\n- ".join(found))
    base = Path(base).resolve()
    (base / "trabajo").mkdir(exist_ok=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    work, new = Path(tempfile.mkdtemp(dir=base / "trabajo", prefix="intro-")), Path(tempfile.mkdtemp(dir=out.parent, prefix=".nuevas-"))
    try:
        subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{base}:{base}:ro", "-v", f"{work}:{work}", "-v",
                        f"{Path(__file__).resolve().parent}:/p:ro", sonido.IMAGE, "python3", "-I", "/p/intro_musica.py", "dentro", "--base", str(base),
                        "--trabajo", str(work)], check=True)
        report = json.loads((work / "medidas.json").read_text())
        (new / "pistas").mkdir()
        catalogue = procedencia.load()
        card = {"limitador": "no hay", "escucha": "sin juzgar de oído", "luz_del_gv_s": LIGHT, "dudosas": report["dudosas"], "candidatas": {}}
        for name, music in CANDIDATES.items():
            got = report[name]
            check_measured(name, got)
            gain = LUFS - sonido.loudness(work / f"{name}.f64.wav")["lufs"]
            wav = new / f"{name}.wav"
            gorhorn.write24(work / f"{name}.f64.wav", wav, gain)
            for group in GROUPS[name]:
                gorhorn.write24(work / f"{name}-{group}.f64.wav", new / "pistas" / f"{name}-{group}.wav", gain)
            for made in (wav, *(new / "pistas").glob(f"{name}-*.wav")):
                if frames_of(made) != (SIZE, RATE, 2, 24):
                    raise SystemExit(f"{made.name}: {frames_of(made)} y tiene que ser {(SIZE, RATE, 2, 24)}")
            final = sonido.loudness(wav)
            if final["pico"] > PEAK or abs(final["lufs"] - LUFS) > 0.2:
                raise SystemExit(f"{name}: {final} fuera de {LUFS} LUFS y {PEAK} dBTP")
            with instruments():
                sources = sorted({sonido.INSTRUMENTS[p["instrumento"]]["banco"] for p in music["voces"].values()})
            card["candidatas"][name] = {"que": music["que"], "sha256": hashlib.sha256(wav.read_bytes()).hexdigest(), **final, **got, "fuentes": sources,
                                        "composicion": procedencia.OWN, "creditos": procedencia.credits(sources, catalogue)}
        (new / "medidas.json").write_text(json.dumps(card, ensure_ascii=False, indent=1) + "\n")
        new.chmod(0o755)
        check_folder(out, redo)                 # otra vez: durante el render pudo llegar algo, y `swap` borra la carpeta de antes
        tribu.swap(new, out)
        return card
    finally:
        shutil.rmtree(work, ignore_errors=True)
        shutil.rmtree(new, ignore_errors=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("orden", choices=("comprobar", "hacer", "dentro"))
    parser.add_argument("--base", default=str(sonido.BASE))
    parser.add_argument("--salida")
    parser.add_argument("--trabajo")
    parser.add_argument("--solo", choices=tuple(CANDIDATES), help=argparse.SUPPRESS)
    parser.add_argument("--rehacer", action="store_true", help="sustituye lo que ya haya en --salida")
    args = parser.parse_args(argv)
    if args.orden == "dentro":
        inside(args.base, args.trabajo, [args.solo] if args.solo else list(CANDIDATES))
        return 0
    if args.orden == "comprobar":
        for name, music in CANDIDATES.items():
            check_music(name, music)
        found = problems(args.base)
        print("\n".join(found) or "Está todo: la música y los bancos.")
        return 1 if found else 0
    if not args.salida:
        parser.error("hacer necesita --salida")
    card = make(args.base, args.salida, args.rehacer)
    for name, got in card["candidatas"].items():
        print(name, json.dumps({k: got[k] for k in ("lufs", "pico", "desvio_ms", "hueco_bajo_letras_db", "bandas", "perdida_en_mono_db")}, ensure_ascii=False))
    print("dudosas:", card["dudosas"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
