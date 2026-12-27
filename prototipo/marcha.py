#!/usr/bin/env python3
"""La marcha de guerra de P-nqezbg (GVMG-83): el trozo de 15 s que aprobó la persona (`marcha`) y las muestras de las escenas 7 y 8 hechas con él.

  python3 marcha.py comprobar [--obra marcha-B2] [--texto <json>] [--base <carpeta>] [--voces <carpeta>]
  python3 marcha.py hacer --salida <carpeta> [--obra marcha-A] [--texto <json>] [--lufs -22.5] [--base <carpeta>] [--voces <carpeta>] [--rehacer]

No son entregas ni una elección: decide la persona tras la Escucha. Tambores, bajos, trombones y gritos de tomas que aprobó la persona, que van también en
pista aparte. No hay limitador. La música es propia del taller. Voces, texto de las escenas y `--salida` van fuera del repo. Instrumentos: `sonido.py`;
tambores: `tribu.py`; sala, corte y texto en pantalla: `eco.py`; plan: `docs/tasks/P-nqezbg.md`.
"""
import argparse
import hashlib
import json
import random
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))     # dentro de la imagen se corre con -I
import arreglos  # noqa: E402
import eco  # noqa: E402
import sonido  # noqa: E402
import tribu  # noqa: E402

RATE = sonido.RATE
VOICES = Path.home() / ".local/share/galivelop-audio/trabajo/gritos/elegidas"
STEMS = ("", "-musica", "-gritos")
DRUMS_DB, ROOM_DB, SHOUTS_DB = 2.0, -16, 1.0        # tambores y gritos, respecto al nivel de las notas y al de la música
DRUM_GAIN = {"bombo": 5, "maza": 1, "mano": 0, "palos": -1}
WEIGHT = {"canto": 6, "coro": -4, "ronco": 2, "suelo": 0}
PARTS = [("canto", "trombones", 1, 0.2), ("coro", "trombones", -5, -0.3), ("ronco", "tuba", -3, 0.0), ("suelo", "contrabajo con arco", -5, 0.0)]

# Grito: segundo en el que rompe la sílaba acentuada, medido en su archivo; ahí cae el golpe. Con otra toma hay que medirlo otra vez.
# Las cuatro primeras y las `rokthar` dicen la misma palabra; en `tugh`, de una sílaba, es donde rompe la vocal. Las de `WORDS` son las del INFORME de sus tomas.
ONE_SYLLABLE = {"tugh-m-01": 0.04, "tugh-m-02": 0.04, "tugh-m-03": 0.07, "tugh-m-04": 0.04, "tugh-f-01": 0.04, "tugh-f-02": 0.05, "tugh-f-03": 0.08, "tugh-f-04": 0.13}
AT_ONSET = {"veku-f-01": 0.04, "veku-m-05": 0.04, "veku-f-04": 0.04, "veku-m-04": 0.07, "veku-f-05": 0.04}       # la fuerte es la primera sílaba
WHOLE = {**ONE_SYLLABLE, **AT_ONSET}                # sin nada antes del acento que igualar: se nivelan enteras
WORDS = {"kortikar-m-05": 0.44, "sektar-m-01": 0.43, "sektar-f-02": 0.50, "sektar-m-02": 0.59, "sektar-f-06": 0.41, "enmarcha-f-05": 0.23,
         "colmillo-m-04": 0.34, **AT_ONSET}
SHOUTS = {"orco-1": 0.60, "orco-2": 0.36, "orca-1": 0.54, "orca-2": 0.44,
          "rokthar-m-01": 0.52, "rokthar-m-02": 0.53, "rokthar-m-03": 0.42, "rokthar-m-04": 0.40,
          "rokthar-f-01": 0.42, "rokthar-f-02": 0.41, "rokthar-f-03": 0.35, "rokthar-f-04": 0.35, **ONE_SYLLABLE, **WORDS}
SHOUTS_LICENCE = ("Las cuatro voces base (orco-1, orco-2, orca-1, orca-2): modelo Qwen3-TTS 1.7B VoiceDesign (https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign) "
                  "y pesos Serveurperso/Qwen3-TTS-GGUF, Apache-2.0 (comprobado el 2026-12-25). Las demás tomas: qwen-talker-1.7b-base-Q8_0.gguf, Apache-2.0, pesos "
                  "comprobados iguales a los de Serveurperso/Qwen3-TTS-GGUF el 2026-12-27, modelo de origen https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-Base. "
                  "Motor qwentts.cpp, MIT. Según voice-generator, voces de una descripción escrita, sin clonar a nadie")
GROUP = (("orco-1", -0.2), ("orca-1", 0.5), ("orco-2", -0.55), ("orca-2", 0.25))


def together(beat, db):
    return [(voice, beat, db, pan) for voice, pan in GROUP]


# acorde: (bajo, quinta de los trombones)
CHORDS = {"D": (38, (45, 50)), "Bb": (34, (46, 53)), "C": (36, (43, 48)), "F": (41, (45, 53)), "A": (33, (45, 52)),
          "Eb": (39, (46, 51)), "D mayor": (38, (54, 57))}


def root(harmony, beat):
    return CHORDS[[c for at, c in harmony if at <= beat][-1]]


def basses(harmony, bars, end):
    """(ronco, suelo) de los compases `bars`, con su nota final en `end`: el ronco empuja y el suelo va a pulso."""
    growl = [(root(harmony, bar + b)[0], bar + b, d) for bar in bars for b, d in ((0, .9), (1.5, .45), (2, .9), (3, .45), (3.5, .45)) if bar + b < end]
    ground = [(root(harmony, bar + b)[0], bar + b, .9) for bar in bars for b in range(4) if bar + b < end]
    return growl, ground


def choir(harmony, notes):
    return [(n, at, d) for _, at, d in notes for n in root(harmony, at)[1]]


def bar_of_drums(bar, level, kind="paso", sticks=False, far=0.0):
    """Un compás: [(tambor, fuerza, pulso, posición, distancia)]. Bombo y maza llevan el paso y las manos galopan entre medias. `kind`: «entrada», «paso» o
    «redoble», el que empuja al golpe siguiente."""
    last = kind == "redoble"
    hits = [("bombo", v, b, 0.0) for v, b in ((108, bar), (90, bar + 1.5), (102, bar + 2))] + [("maza", v, b, 0.0) for v, b in ((100, bar), (96, bar + 2))]
    if kind == "entrada":
        hits += [("maza", 82, bar + 3, 0.0), ("maza", 88, bar + 3.5, 0.0), ("mano", 76, bar + 1, -0.4), ("mano", 76, bar + 1, 0.4)]
        hits += [("mano", 80, bar + 3, -0.4), ("mano", 80, bar + 3, 0.4), ("mano", 72, bar + 3.75, 0.4)]
    else:
        beats = ((.5, 64), (.75, 58), (1, 86), (1.5, 66), (1.75, 60)) + (() if last else ((2.5, 64), (2.75, 58), (3, 88), (3.5, 72), (3.75, 66)))
        hits += [("mano", v, bar + b, side) for b, v in beats for side in ((-0.4, 0.4) if b in (1, 3) else (-0.4,) if b % 1 == .5 else (0.4,))]
        hits += [] if last else [("maza", 84, bar + 3.5, 0.0)]
    if sticks:
        hits += [("palos", 92, bar + 1, -0.3)] + ([] if last else [("palos", 94, bar + 3, 0.3)])
    if last:
        hits += [(d, 78 + round(17 * (b - 2.5)), bar + b, p) for b in (2.5, 2.75, 3, 3.25, 3.5, 3.75) for d, p in (("maza", 0.0), ("mano", -0.4), ("mano", 0.4))]
    return [(d, v + level, b, p, far) for d, v, b, p in hits]


def blow(beat, less=0):
    """El golpe de todos a la vez."""
    return [(d, v - less, beat, p, 0.0) for d, v, p in (("bombo", 112, 0.0), ("maza", 108, 0.0), ("palos", 92, -0.3), ("palos", 92, 0.3))]


# --- Las obras -------------------------------------------------------------------------------------------------------------------------------
# anclas: (pulso, segundo). silencio y huecos, en pulsos: en el silencio todo es cero; en un hueco (los dados) no empieza nada. nivel: pulsos con los que se
# igualan tambores, notas y gritos. gritos: (voz, pulso en el que rompe, dB, posición); patron: gritos de otra obra para fijar el volumen de los propios.

def excerpt():
    """Seis compases que crecen y se cortan. El metal contesta a cada grito."""
    harmony = ((0, "D"), (18, "Bb"), (19, "F"), (20, "D"), (21.5, "Bb"), (22, "C"), (23, "A"), (24, "D"))
    riff = [(50, 9, .5), (50, 9.5, .5), (53, 10, 1), (51, 11, .5), (50, 11.5, .5), (50, 13, .5), (53, 14.5, .5), (55, 15, .9),
            (57, 17, .5), (57, 17.5, .5), (58, 18, 1), (57, 19, .5), (55, 19.5, .5), (57, 20, 1.5), (58, 21.5, .5), (60, 22, 1), (61, 23, 1), (62, 24, 1)]
    growl, ground = basses(harmony, range(4, 24, 4), 24)
    hits = [h for bar in range(0, 24, 4) for h in bar_of_drums(bar, -4 + bar // 4, "redoble" if bar == 20 else "paso" if bar else "entrada", bar >= 8)]
    return {"segundos": 15.0, "anclas": ((0, 0.0), (110, 60.0)), "silencio": (25, 27.5), "huecos": (), "fundido_s": None, "nivel": ((8, 25),),
            "fuerza": ((0, 78), (8, 88), (16, 98), (24, 112)),
            "voces": {"canto": riff, "coro": choir(harmony, [n for n in riff if n[1] >= 16]), "ronco": growl + [(38, 24, 1)], "suelo": ground + [(38, 24, 1)]},
            "golpes": hits + blow(24),
            "gritos": [("orco-1", 8, 0, -0.15), ("orca-1", 12, 0, 0.3), ("orco-2", 14, 0, -0.35), ("orca-2", 16, 0, 0.2)] + together(20, -4) + together(24, -2)}


SCENES = {"segundos": 44.6, "anclas": ((0, 0.0), (29, 29 * 6 / 11), (32, 21.0), (56, 34.6), (64, 38.6), (75, 44.6)), "silencio": (29, 32),
          "huecos": ((54, 56), (62, 64)), "fundido_s": (43.8, 44.5), "nivel": ((20, 29), (64, 73))}


def march_a():
    """La marcha sube y se corta con el grito de todos; la frase cae en el silencio. Vuelve la misma marcha desde lejos, se echa encima, da el golpe en el
    fallo y acaba en triunfo, en mayor. Bajo la narración no hay gritos y el metal se aparta."""
    harmony = ((0, "D"), (12, "Bb"), (14, "C"), (16, "D"), (21, "Bb"), (23, "F"), (24, "D"), (25.5, "Bb"), (26, "C"), (27, "A"), (28, "D"), (48, "Bb"), (52, "C"),
               (56, "Eb"), (57, "D"), (60, "C"), (64, "D"), (66, "F"), (67, "C"), (68, "Bb"), (69.5, "F"), (70, "C"), (71, "A"), (72, "D mayor"))
    first = [(50, 5, .5), (53, 5.5, .5), (50, 6, .9), (50, 9, .5), (50, 9.5, .5), (53, 10, 1), (51, 11, .5), (50, 11.5, .5), (50, 17, .5), (50, 17.5, .5), (53, 18, 1),
             (51, 19, .5), (50, 19.5, .5)]
    climb = [(57, 20.5, .5), (58, 21, .9), (57, 23, .5), (55, 23.5, .5), (57, 24, 1.5), (58, 25.5, .5), (60, 26, 1), (61, 27, 1), (62, 28, 1)]
    triumph = [(62, 64, 1.5), (60, 65.5, .5), (57, 66, 1), (60, 67, 1), (62, 68, 1.5), (65, 69.5, .5), (64, 70, 1), (61, 71, 1), (62, 72, 2.5)]
    parts = [basses(harmony, bars, end) for bars, end in ((range(4, 28, 4), 28), (range(44, 54, 4), 54), (range(64, 72, 4), 72))]
    growl, ground = ([n for part in parts for n in part[i]] for i in (0, 1))
    ground += [(root(harmony, b)[0], b, .9) for b in (*range(40, 44), *range(58, 62))]
    hits = bar_of_drums(0, -3, "entrada") + bar_of_drums(4, -3) + [h for bar in (8, 12, 16) for h in bar_of_drums(bar, -6)]
    hits += bar_of_drums(20, -2, sticks=True) + bar_of_drums(24, 1, "redoble", True) + blow(28, 8)
    for bar, far in zip(range(32, 56, 4), (0.5, 0.4, 0.3, 0.2, 0.1, 0.0)):        # la misma marcha, cada vez más cerca
        hits += [h for h in bar_of_drums(bar, -4, sticks=bar >= 48, far=far) if h[2] < 54]
    hits += [("maza", 80 + 6 * i, 53 + i / 4, 0.0, 0.0) for i in range(4)] + blow(56, 4)
    hits += [("maza", 74 + 5 * i, 58 + i, 0.0, 0.0) for i in range(4)] + [("mano", 62 + 2 * i, 58 + i / 4, -0.4 if i % 2 else 0.4, 0.0) for i in range(16)]
    hits += bar_of_drums(64, 1, sticks=True) + bar_of_drums(68, 1, "redoble", True) + blow(72, 4)
    last = [(38, 72, 2.5)]
    return {**SCENES,
            "fuerza": ((0, 80), (6, 88), (7, 62), (19, 68), (20.5, 94), (28, 112), (32, 50), (44, 56), (54, 78), (56, 106), (58, 70), (62, 90), (64, 98), (66, 84), (70, 92), (72, 112)),
            "voces": {"canto": first + climb + [(51, 56, 1)] + triumph, "coro": choir(harmony, climb + [(51, 56, 1)] + triumph),
                      "ronco": growl + [(38, 28, 1), (39, 56, 1)] + last, "suelo": ground + [(38, 28, 1), (39, 56, 1)] + last},
            "golpes": hits, "gritos": [("orco-1", 4, 0, -0.15), ("orca-1", 22, 0, 0.3)] + together(28, -4) + together(72, -3)}


def gallop(bar, level, sticks=False, push=False):
    """Un compás a galope de tresillos: bombo y maza cojean (largo, corto) y las manos corren. `push`: acaba en redoble."""
    third = 1 / 3
    hits = [("bombo", v, bar + b, 0.0) for b, v in ((0, 108), (2 * third, 92), (2, 104), (2 + 2 * third, 92))]
    hits += [("maza", v, bar + b, 0.0) for b, v in ((0, 100), (2, 96), (3 + 2 * third, 86))]
    hits += [("mano", v, bar + b + i * third, side) for b in range(4) for i, v, side in ((0, 86 if b % 2 else 70, -0.4), (1, 60, 0.4), (2, 72, -0.4))]
    hits += [("palos", 92, bar + b, p) for b, p in ((1, -0.3), (3, 0.3))] if sticks else []
    hits += [("maza", 78 + 5 * i, bar + 2 + (i + 3) * third, 0.0) for i in range(2)] if push else []
    return [(d, v + level, b, p, 0.0) for d, v, b, p in hits]


def march_b():
    """La horda al galope: tresillos, bajos que cojean con el bombo y casi sin melodía; mandan los tambores y los gritos. Tras el silencio no vuelve la marcha:
    son pasos sueltos, cada vez más juntos y más cerca. Golpe en el fallo y salida al galope, con el metal arriba y en menor."""
    harmony = ((0, "D"), (18, "C"), (20, "D"), (24, "F"), (26, "C"), (28, "D"), (48, "Eb"), (56, "Eb"), (57, "D"), (64, "D"), (66, "Bb"), (68, "F"), (70, "C"), (72, "D"))
    third = 1 / 3
    lope = ((0, .6), (2 * third, .3), (2, .6), (2 + 2 * third, .3), (3 + third, .3), (3 + 2 * third, .3))
    bars = (4, 8, 12, 16, 20, 24, 64, 68)
    growl = [(root(harmony, bar + b)[0], bar + b, d) for bar in bars for b, d in lope]
    ground = [(root(harmony, bar + b)[0], bar + b, .9) for bar in bars for b in range(4)] + [(root(harmony, b)[0], b, .9) for b in (*range(46, 54), *range(58, 62))]
    ends = [(38, 28, 1), (39, 56, 1), (38, 72, 2.5)]
    stabs = [(57, 23, .6), (57, 23 + 2 * third, .3), (60, 24, 1.5), (57, 25 + 2 * third, .3), (55, 26, 1), (60, 27, .6), (61, 27 + 2 * third, .3), (62, 28, 1)]
    ride = [(57, 64, .6), (62, 64 + 2 * third, 1), (60, 65 + 2 * third, .3), (62, 66, 1.6), (58, 67 + 2 * third, .3), (60, 68, .6), (65, 68 + 2 * third, 1),
            (64, 69 + 2 * third, .3), (64, 70, 1), (60, 71, .6), (61, 71 + 2 * third, .3), (62, 72, 2.5)]
    hits = gallop(0, -3) + gallop(4, -3) + [h for bar in (8, 12, 16) for h in gallop(bar, -6)] + gallop(20, -2, True) + gallop(24, 1, True, True) + blow(28, 8)
    steps, beat, gap = [], 32.0, 2.0
    while beat < 53.9:
        steps, beat, gap = [*steps, beat], beat + gap, max(gap * .9, .5)
    for i, at in enumerate(steps):                                                     # pasos: un pie a cada lado
        near = i / (len(steps) - 1)
        hits += [(d, round(v + 4 * near), at, (-.35 if i % 2 else .35) * (1 - near), .5 * (1 - near)) for d, v in (("bombo", 90), ("maza", 84))]
    hits += blow(56, 4) + [("bombo", 86 + 3 * i, 58 + i * 2 * third, -.2 if i % 2 else .2, 0.0) for i in range(6)]
    hits += gallop(64, 1, True) + gallop(68, 1, True, True) + blow(72, 4)
    return {**SCENES, "fuerza": ((0, 82), (6, 88), (7, 66), (19, 70), (20.5, 94), (28, 112), (46, 50), (54, 78), (56, 106), (58, 70), (62, 90), (64, 98), (72, 112)),
            "voces": {"canto": stabs + [(51, 56, 1)] + ride, "coro": choir(harmony, stabs + [(51, 56, 1)] + ride), "ronco": growl + ends, "suelo": ground + ends},
            "golpes": hits, "gritos": [("orco-1", 2, 0, -0.15), ("orca-1", 4, 0, 0.3), ("orca-2", 21, -5, 0.2), ("orco-2", 22, 0, -0.35)]
            + together(28, -4) + together(72, -3)}


def march_b_two_words():
    """La música de marcha-B, igual, con dos palabras en vez de una: llaman uno y una con la larga y contestan todos con la corta, a golpe de bombo. La larga,
    entre todos, queda para el corte y para el final."""
    third = 1 / 3
    answer = [("tugh-m-01", 5, -8, -.2), ("tugh-f-01", 5, -8, .5), ("tugh-m-03", 5, -8, -.55), ("tugh-f-04", 5, -8, .25)]
    limp = [("tugh-f-02", 22, -3, .45), ("tugh-f-03", 22, -3, .15), ("tugh-m-04", 22 + 2 * third, -6, -.45), ("tugh-m-03", 22 + 2 * third, -6, -.15)]
    cut = [("rokthar-m-02", 28, -4, -.2), ("rokthar-f-02", 28, -4, .5), ("rokthar-m-04", 28, -4, -.55), ("rokthar-f-04", 28, -4, .25)]
    return {**march_b(), "gritos": [("rokthar-m-01", 2, 0, -.15), ("rokthar-f-01", 4, 0, .3), *answer, ("rokthar-f-03", 21, -5, .2), *limp, *cut, *together(72, -3)]}


def march_b_seven_words():
    """La música de marcha-B, igual, con la llamada y respuesta de marcha-B2 y cinco palabras más: uno llama con Kort'ikar y todos contestan Sek'tar, una llama
    ¡En marcha! y contestan con Tugh; uno llama ¡Colmillo! y contestan Veku, que vuelve suelto antes del corte. Rokthar queda para el corte y para el final."""
    third = 1 / 3
    two = march_b_two_words()["gritos"]
    sektar = [("sektar-m-01", 2 + 2 * third, -8, -.2), ("sektar-f-02", 2 + 2 * third, -8, .5), ("sektar-m-02", 2 + 2 * third, -8, -.55), ("sektar-f-06", 2 + 2 * third, -8, .25)]
    tugh = [c for c in two if c[0] in ONE_SYLLABLE and c[1] == 5]
    veku = [("veku-f-01", 22, -3, .45), ("veku-m-05", 22, -3, -.45), ("veku-f-04", 22 + third, -6, .15), ("veku-m-04", 22 + third, -6, -.15)]
    short = [("veku-m-05", 26 + 2 * third, -4, -.3), ("veku-f-05", 26 + 2 * third, -4, .3)]
    end = [c for c in two if c[1] in (28, 72)]
    reference = [c for c in two if c[2] == 0]          # el volumen de los gritos se fija como en marcha-B2: así lo común suena igual en las dos
    return {**march_b(), "patron": reference, "gritos": [("kortikar-m-05", 1, -4, -.15), *sektar, ("enmarcha-f-05", 4, 1.5, .3), *tugh, ("colmillo-m-04", 21, -3, -.35), *veku, *short, *end]}


WORKS = {"marcha": excerpt, "marcha-A": march_a, "marcha-B": march_b, "marcha-B2": march_b_two_words, "marcha-B3": march_b_seven_words}


def clock_of(work):
    """Pulso -> segundo, recto entre anclas."""
    anchors = work["anclas"]

    def clock(beat):
        (a, ta), (b, tb) = next((p for p in zip(anchors, anchors[1:]) if beat <= p[1][0]), anchors[-2:])
        return ta + (beat - a) * (tb - ta) / (b - a)
    return clock


def calls(work):
    """[(voz, segundo en el que empieza su archivo, dB, posición)]: adelantado para que la sílaba fuerte caiga en su golpe."""
    clock = clock_of(work)
    return [(voice, clock(beat) - SHOUTS[voice], db, pan) for voice, beat, db, pan in work["gritos"]]


def perform(work, seed=sonido.SEED):
    """({voz: [(nota, fuerza, inicio, fin)]}, [(tambor, fuerza, inicio, posición, distancia)]) en segundos. Los primeros tiempos caen exactos."""
    clock = clock_of(work)

    def start(rng, beat):
        return clock(beat) + (0 if beat % 4 == 0 else rng.gauss(0, 0.005))
    played = {}
    for i, (voice, notes) in enumerate(work["voces"].items()):
        rng = random.Random(seed * 31 + i)
        played[voice] = sonido.damped([(n, int(min(max(sonido.curve(work["fuerza"], at) + WEIGHT[voice] + rng.uniform(-3, 3), 25), 120)), start(rng, at), clock(at + d) + 0.02)
                                       for n, at, d in sorted(notes, key=lambda x: (x[1], x[0]))])
    rng = random.Random(seed * 37)
    return played, [(d, v, start(rng, b), p, far) for d, v, b, p, far in sorted(work["golpes"], key=lambda h: h[2])]


def check_music(work):
    clock, (cut, back) = clock_of(work), work["silencio"]
    closed = [(cut, back), *work["huecos"]]
    for voice, notes in work["voces"].items():
        starts = sorted({at for _, at, _ in notes})
        for note, at, length in notes:
            if any(at < other < at + length - 1e-6 for other in starts):
                raise ValueError(f"{voice}: la nota {(note, at, length)} pisa la siguiente")
            if any(at < b and at + length > a for a, b in closed):
                raise ValueError(f"{voice}: la nota {(note, at, length)} suena en el silencio o en un hueco")
    for hit in work["golpes"]:
        if not (1 <= hit[1] <= 127 and hit[2] >= 0 and 0 <= hit[4] <= 1) or any(a <= hit[2] < b for a, b in closed):
            raise ValueError(f"golpe fuera de margen: {hit}")
    for (voice, beat, *_), (_, start, *_) in zip(work["gritos"], calls(work)):       # ni empieza ni rompe en el silencio o en un hueco
        if start < 0 or any(clock(a) <= start < clock(b) or a <= beat < b for a, b in closed):
            raise ValueError(f"{voice}: el grito empezaría en {start:.2f} s: antes de la música, o empieza o rompe en el silencio o en un hueco")
    if work["segundos"] > sonido.MAX_S:
        raise ValueError(f"dura más de {sonido.MAX_S} s")


def check_text(work, lines, shouts):
    """Ningún grito pisa la narración: cada uno cabe en una pausa del texto, entero, lo que dura su archivo de `shouts`."""
    for voice, start, *_ in calls(work):
        with wave.open(str(Path(shouts) / f"{voice}-grave.wav")) as f:
            length = f.getnframes() / f.getframerate()
        for a, b, _ in lines:
            if start < b and start + length > a:
                raise ValueError(f"{voice}: el grito de {start:.2f} s pisa el texto de {a} a {b} s")


def shout_files(work, shouts):
    """{voz: archivo} de los gritos que usa la obra: los que suenan y los de su `patron`."""
    return {v: Path(shouts) / f"{v}-grave.wav" for v in sorted({v for v, *_ in (*work["gritos"], *work.get("patron", ()))})}


def problems(work, base, shouts):
    reach, written = {}, work["voces"]
    for voice, instrument, *_ in PARTS:
        reach.setdefault(instrument, set()).update(n for n, _, _ in written[voice])
    with tribu.own_instruments():
        found = sonido.missing(base, works=[], reach=reach, any_layer=True)
    found += [f"faltan golpes de «{d}»" for d in DRUM_GAIN if not all(tribu.takes(base, d))]
    return found + [f"falta el grito {p}" for p in shout_files(work, shouts).values() if not p.is_file()]


# --- Dentro de la imagen ---------------------------------------------------------------------------------------------------------------------

def even(x):
    """La toma entera, a nivel 1 en sus 0,15 s más fuertes: la misma vara que `level_syllables`."""
    import numpy as np
    step = RATE // 100
    level = np.array([np.sqrt(np.mean(x[i:i + step] ** 2)) for i in range(0, len(x) - step, step)])
    return x / np.sqrt(np.mean(np.sort(level)[-15:] ** 2))


def level_syllables(x, hit):
    """Las dos sílabas al mismo nivel (sin esto, la primera tapa a la que cae en el golpe) y la segunda, a nivel 1. Cambia de una a otra en el hueco
    que las separa: es una ganancia por sílaba, no un compresor."""
    import numpy as np
    step = RATE // 100
    level = np.array([np.sqrt(np.mean(x[i:i + step] ** 2)) for i in range(0, len(x) - step, step)])
    loud = lambda part: np.sqrt(np.mean(np.sort(part)[-15:] ** 2))         # sus 0,15 s más fuertes
    gap = hit // step - 20 + int(np.argmin(level[hit // step - 20:hit // step]))
    first, second = 1 / loud(level[:gap]), 1 / loud(level[gap:])
    return x * np.interp(np.arange(len(x)), [gap * step, (gap + 1) * step], [first, second])


def shout_bus(work, folder, size, hall):
    """Los gritos con su sala, cada uno al mismo nivel."""
    import numpy as np
    bus = np.zeros((size, 2))
    for voice, start, db, pan in calls(work):
        rate, x = sonido.load(Path(folder) / f"{voice}-grave.wav")
        if rate != RATE:
            raise SystemExit(f"{voice}: el grito no está a {RATE} Hz")
        x, hit, at = x[:, 0], round(SHOUTS[voice] * RATE), round(start * RATE)
        x = (even(x) if voice in WHOLE else level_syllables(x, hit)) * 10 ** (db / 20)
        n, angle = min(len(x), size - at), (pan + 1) * np.pi / 4
        bus[at:at + n] += x[:n, None] * np.array([np.cos(angle), np.sin(angle)]) * 2 ** 0.5
    return bus + eco.wet(bus, hall) * 10 ** (ROOM_DB / 20)


def inside(name, base, folder, shout_folder):
    import numpy as np
    from scipy.io import wavfile
    work, base, folder = WORKS[name](), Path(base), Path(folder)
    clock, size, hall, facts, used = clock_of(work), round(work["segundos"] * RATE), sonido.room(), {}, {}
    silence = tuple(clock(b) for b in work["silencio"])
    played, hits = perform(work)
    room, level = 10 ** (ROOM_DB / 20), tribu.middle_level

    def span(x, a, b):
        return x[round(clock(a) * RATE):round(clock(b) * RATE)]

    def loud(x):
        return level(np.concatenate([span(x, a, b) for a, b in work["nivel"]]))

    notes, beaten = ([np.zeros((size, 2)), np.zeros((size, 2))] for _ in range(2))           # antes y después del silencio
    for i, (part, mine) in enumerate(zip(PARTS, sonido.without_unisons(PARTS, played))):
        for side in (0, 1):
            half = [n for n in mine if (n[2] >= silence[1] - 0.001) == side]
            if half:
                notes[side] += eco.voice_bus(base, folder, f"{name}-{i}-{side}", part, half, facts, used, size)
    for i, (drum, gain) in enumerate(DRUM_GAIN.items()):
        for side, (dry, send) in enumerate(eco.hit_buses(base, [h for h in hits if h[0] == drum], size, silence[1] - 0.001, used, sonido.SEED + i)):
            beaten[side] += (dry + eco.wet(send, hall) * room) * 10 ** (gain / 20)
    notes = eco.join(*(x + eco.wet(x, hall) * room for x in notes), silence)
    beaten = eco.join(*beaten, silence)
    beaten *= 10 ** ((loud(notes) + DRUMS_DB - loud(beaten)) / 20)
    music, halves = notes + beaten, []
    for side in (0, 1):
        mine = {**work, "gritos": [c for c in work["gritos"] if (c[1] >= work["silencio"][1]) == side]}
        halves.append(shout_bus(mine, shout_folder, size, hall))
    shouts = eco.join(*halves, silence)
    reference = work.get("patron")                                  # los gritos a 0 dB con los que se fija el volumen; sin `patron`, los de la obra
    measured = shout_bus({**work, "gritos": reference}, shout_folder, size, hall) if reference else shouts
    alone = np.concatenate([measured[round(clock(b) * RATE):round((clock(b) + .245) * RATE)] for _, b, db, _ in reference or work["gritos"] if db == 0])
    shouts *= 10 ** ((loud(music) + SHOUTS_DB - level(alone)) / 20)
    if work["fundido_s"]:
        music, shouts = (eco.faded(x, work["fundido_s"]) for x in (music, shouts))
    top = 0.5 / max(np.abs(x).max() for x in (music + shouts, music, shouts))
    for stem, x in zip(STEMS, (music + shouts, music, shouts)):
        wavfile.write(folder / f"{name}{stem}.f64.wav", RATE, (x * top).astype(np.float64))
    mix, bars = music + shouts, range(0, int(max(h[2] for h in work["golpes"])) + 1, 4)
    report = {"nivel_por_compas_db": {round(clock(b), 1): round(level(span(mix, b, b + 4)) - loud(mix), 1) for b in bars},
              "grito_sobre_musica_db": {f"{v}@{b}": round(level(span(shouts, b, b + .45)) - level(span(music, b, b + .45)), 1) for v, b, *_ in work["gritos"]},
              "tambores_sobre_notas_db": round(loud(beaten) - loud(notes), 1), "bandas": sonido.shares(mix, RATE),
              "perdida_en_mono_db": round(float(10 * np.log10(np.mean(mix ** 2) / np.mean(mix.mean(1) ** 2))), 1),
              "dudosas": sorted(str(Path(p).relative_to(base / "bancos")) for p, f in facts.items() if f["dudosa"]),
              "muestras_de_banco": {k: sorted(v) for k, v in used.items()}}
    (folder / "medidas.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))


# --- En el anfitrión -------------------------------------------------------------------------------------------------------------------------

def files_of(name):
    return {"fuentes.json", f"{name}.mp3", f"{name}.mp4"} | {f"{name}{s}.wav" for s in STEMS}


def check_folder(out, name, redo=False):
    files = files_of(name)
    if Path(out).exists() and not Path(out).is_dir():
        raise SystemExit(f"{out} no es una carpeta: elige otra en --salida")
    there = {p.name for p in Path(out).iterdir()} if Path(out).is_dir() else set()
    if tribu.old_copy(Path(out).resolve()).exists():
        raise SystemExit(f"quedó una copia de un intento anterior junto a {out}: mírala antes de seguir")
    if there - files:
        raise SystemExit(f"en {out} hay cosas que no son de marcha.py ({', '.join(sorted(there - files))}): elige otra carpeta en --salida")
    if there and not redo:
        raise SystemExit(f"en {out} ya hay audio: para sustituirlo, --rehacer")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def make(name, base, out, shouts=VOICES, text=None, redo=False, top=arreglos.LUFS):
    work = WORKS[name]()
    clock, seconds = clock_of(work), work["segundos"]
    check_music(work)
    sonido.check_outside_repo(out)
    check_folder(out, name, redo)
    lines = eco.read_text(text, seconds) if text else []
    if lines and not eco.FONT.is_file():
        raise SystemExit(f"falta la letra para el vídeo: {eco.FONT}")
    found = problems(work, base, shouts)
    if found:
        raise SystemExit("No se puede tocar:\n- " + "\n- ".join(found))
    check_text(work, lines, shouts)
    base, out, shouts = Path(base).resolve(), Path(out).resolve(), Path(shouts).resolve()
    (base / "trabajo").mkdir(exist_ok=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    with eco.temporary(base / "trabajo", "marcha-") as folder, eco.temporary(out.parent, ".nuevas-") as new:
        here = Path(__file__).resolve().parent
        mounts = [x for f in ("sonido.py", "arreglos.py", "tribu.py", "tarkor.py", "voz.py", "eco.py", "marcha.py") for x in ("-v", f"{here / f}:/{f}:ro")]
        subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{base}:{base}:ro", "-v", f"{folder}:{folder}", "-v", f"{shouts}:/voces:ro", *mounts,
                        sonido.IMAGE, "python3", "-I", "/marcha.py", "dentro", "--obra", name, "--base", str(base), "--trabajo", str(folder), "--voces", "/voces"],
                       check=True)
        levels = [sonido.loudness(folder / f"{name}{s}.f64.wav") for s in STEMS]
        asked = min(top, arreglos.LUFS)
        target, gains = sonido.shared_gain({name: {"lufs": levels[0]["lufs"], "pico": max(f["pico"] for f in levels)}}, asked)
        if asked - target > 0.05:
            print(f"aviso: {name} sale a {target:.1f} LUFS y no a {asked:.1f}: más alto no le caben los picos", file=sys.stderr)
        for stem in STEMS:
            arreglos.ffmpeg("-i", folder / f"{name}{stem}.f64.wav", "-af", f"volume={gains[name]:.3f}dB:precision=double", "-ar", RATE, "-c:a", "pcm_s24le",
                            new / f"{name}{stem}.wav")
        arreglos.ffmpeg("-i", new / f"{name}.wav", "-c:a", "libmp3lame", "-b:a", "320k", new / f"{name}.mp3")
        silence = [round(min(clock(b), seconds) * RATE) * 6 for b in work["silencio"]]
        for stem in STEMS:
            data = eco.read_pcm(new / f"{name}{stem}.wav")
            if len(data) != round(seconds * RATE) * 6 or any(data[slice(*silence)]):
                raise SystemExit(f"{name}{stem}.wav: no dura {seconds} s o el silencio no está a cero")
        finals = {f"{name}{s}.wav": sonido.loudness(new / f"{name}{s}.wav") for s in STEMS}
        if abs(finals[f"{name}.wav"]["lufs"] - target) > 0.3:
            raise SystemExit(f"{name}.wav: {finals[f'{name}.wav']} fuera de {target:.1f} LUFS ±0,3")
        high = [w for w, f in finals.items() if f["pico"] > sonido.PEAK]
        if high:
            raise SystemExit(f"{', '.join(high)}: el pico pasa de {sonido.PEAK} dBTP")
        if lines:
            with tempfile.TemporaryDirectory(prefix="marcha-texto-") as words:        # fuera de `base`, que puede estar en el repo
                arreglos.ffmpeg("-f", "lavfi", "-i", f"color=c=0x111318:s={eco.SIZE[0]}x{eco.SIZE[1]}:r=25:d={seconds}", "-i", new / f"{name}.wav",
                                "-vf", eco.text_filter(lines, words), "-c:v", "libx264", "-preset", "veryfast", "-crf", 18, "-pix_fmt", "yuv420p",
                                "-c:a", "aac", "-b:a", "256k", "-t", seconds, "-movflags", "+faststart", new / f"{name}.mp4")
        card = {"que_es": "Para decidir de oído. No es una entrega: las cifras son hechos, no calidad.", "obra": " ".join(WORKS[name].__doc__.split()),
                "musica": "propia del taller", "bancos": {k: sonido.BANKS[k] for k in ("vsco2", "vcsl")}, "semilla": sonido.SEED, "limitador": "no hay",
                "segundos": seconds, "silencio_s": [round(clock(b), 3) for b in work["silencio"]],
                "huecos_s": [[round(clock(b), 3) for b in hole] for hole in work["huecos"]], "objetivo_lufs": round(target, 1),
                "medidas": finals,
                "gritos": {"licencia": SHOUTS_LICENCE, "sha256": {v: sha(p) for v, p in shout_files(work, shouts).items()}},
                "sha256": {f"{name}{s}.wav": sha(new / f"{name}{s}.wav") for s in STEMS}, **json.loads((folder / "medidas.json").read_text())}
        (new / "fuentes.json").write_text(json.dumps(card, ensure_ascii=False, indent=1) + "\n")
        new.chmod(0o755)
        check_folder(out, name, redo)
        tribu.swap(new, out)
    return card


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("orden", choices=("comprobar", "hacer", "dentro"))
    parser.add_argument("--obra", choices=tuple(WORKS), default="marcha")
    parser.add_argument("--texto", help="JSON [[desde, hasta, texto]] de fuera del repo: añade un vídeo con el texto en pantalla")
    parser.add_argument("--lufs", type=float, default=arreglos.LUFS, help="volumen máximo: el mismo en las muestras que se comparan")
    parser.add_argument("--base", default=str(sonido.BASE))
    parser.add_argument("--voces", default=str(VOICES))
    parser.add_argument("--salida")
    parser.add_argument("--trabajo")
    parser.add_argument("--rehacer", action="store_true", help="sustituye lo que ya haya en --salida")
    args = parser.parse_args(argv)
    if args.orden == "dentro":
        with tribu.own_instruments():
            inside(args.obra, args.base, args.trabajo, args.voces)
        return 0
    if args.orden == "comprobar":
        work = WORKS[args.obra]()
        check_music(work)
        found = problems(work, args.base, args.voces)
        if args.texto and not found:
            check_text(work, eco.read_text(args.texto, work["segundos"]), args.voces)
        print("\n".join(found) or "Está todo: la música, los bancos y los gritos.")
        return 1 if found else 0
    if not args.salida:
        parser.error("hacer necesita --salida")
    print(json.dumps({k: v for k, v in make(args.obra, args.base, args.salida, args.voces, args.texto, args.rehacer, args.lufs).items() if k not in ("muestras_de_banco", "bancos", "sha256")},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
