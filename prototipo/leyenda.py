#!/usr/bin/env python3
"""«La leyenda»: la música B de la apertura de Tarkor, P-hfva98 (GVMG-94). Orquesta sin voces; manda el tema.

  python3 leyenda.py comprobar [--base <carpeta>]
  python3 leyenda.py hacer --salida <carpeta> [--base <carpeta>] [--tomas <json>] [--rehacer]

La partitura son cuatro tablas: `THEME` (el tema), `APPEARANCES` (dónde vuelve, y con cuánto de él), `HARMONY` (los acordes y su energía) y `STROKES` (los golpes).
De ellas, `score` saca las voces y los golpes de `orquesta.play`, y `check_score` los revisa antes de tocar nada. La mezcla va aparte: `MIX`.
Escribe `leyenda.wav`, `fuentes.json` y `medidas.json`; el contrato, en `docs/tasks/P-hfva98.md`. `--tomas`: un JSON donde guardar lo medido de cada muestra de los
bancos, para no volver a medirlo la próxima vez.

La rejilla: los pulsos se cuentan desde el golpe de las rodillas (`BLOW_AT`, el 0) en la primera parte y desde `frases.SECOND_AT` en la segunda, que va a 110 clavado
porque desemboca en la escena 5. La primera va a 108,5, y no a 110, para que un pulso caiga en el golpe y otros justo después de callar la voz: en el 2,47 (calla en
el 2,45), en el 5,23 (en el 5,11; ahí el re del tema se adelanta y entra al callar) y en el 13,52 (la voz acaba 7 ms después, y el tema la espera). A 110, contando desde el
golpe, los dos primeros caerían en 2,64 y 5,36, y el tema respondería tarde. El cambio de pulso cae en el silencio del grito, donde no hay con qué compararlo.
"""
import argparse
import json
import random
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))     # dentro de la imagen se corre con -I
import apertura  # noqa: E402
import arreglos  # noqa: E402
import defectos  # noqa: E402
import eco  # noqa: E402
import frases  # noqa: E402
import orquesta  # noqa: E402
import procedencia  # noqa: E402
import sonido  # noqa: E402
import tribu  # noqa: E402
from apertura_tiempos import ECHO_END, IMAGES, PHRASES, SCREAM, SECONDS, VOICE  # noqa: E402

RATE, FRAMES = apertura.RATE, apertura.FRAMES
BLOW_AT = frases.second_of(frases.BLOW, frases.FIRST_AT)     # 15,18 s
FIRST_BEAT = 0.5528                                 # s: 108,5 pulsos por minuto
OPENING = -BLOW_AT / FIRST_BEAT                     # el pulso del segundo 0
LAST = frases.BARS * 4                              # el pulso de la segunda parte en el que entra la escena 5
CUT = frases.SILENCE[0]                             # nada se escribe entre aquí y `IMAGES["hoy"]`

# --- El tema -------------------------------------------------------------------------------------------------------------------------------------
# (semitonos sobre el re, pulso, duración): re fa mi LA, si bemol sol DO. Larga, corta-corta, LARGA: el mismo galope que lleva la cuerda por debajo.
# Sube una tercera, cede un paso y salta una cuarta; la respuesta hace lo mismo desde más arriba. Acaba en el do, abierto: el re lo pone lo que viene.
THEME = ((0, 0.0, 0.5), (3, 0.5, 0.25), (2, 0.75, 0.25), (7, 1.0, 0.75), (8, 1.75, 0.25), (5, 2.0, 0.5), (10, 2.5, 0.5))
HEAD, CALL = slice(0, 4), slice(1, 4)               # la cabeza, y su final: fa mi LA
THEME_D = 50                                        # el re de las trompas

# Dónde vuelve: parte, pulso en el que empezaría el tema entero, qué trozo, sus notas si no son las del tema, quién lo toca y fuerza de la nota larga.
# `primera`: la primera nota entra en ese pulso, si no es el del tema. `ultima`: una nota más, la que resuelve.
APPEARANCES = {
    "salida": {"parte": 1, "pulso": -27, "trozo": HEAD, "toca": "grande", "fuerza": 110, "primera": OPENING},
    "pausa 1": {"parte": 1, "pulso": -23, "trozo": HEAD, "toca": "medio", "fuerza": 104},
    "entero": {"parte": 1, "pulso": -18, "trozo": slice(0, 7), "toca": "grande", "fuerza": 112, "primera": -18.2},
    "pausa 3": {"parte": 1, "pulso": -10, "trozo": CALL, "toca": "medio", "fuerza": 104},
    "pausa 4": {"parte": 1, "pulso": -6.5, "trozo": slice(2, 4), "notas": (3, 8), "toca": "medio", "fuerza": 106},
    "caída": {"parte": 1, "pulso": -3, "trozo": slice(0, 7), "toca": "grande", "fuerza": 116, "ultima": (12, 3.0)},
    "hoy": {"parte": 2, "pulso": 2.5, "trozo": HEAD, "toca": "oscuro", "fuerza": 106, "primera": 2.75},
    "eco": {"parte": 2, "pulso": 6.75, "trozo": slice(3, 4), "notas": (12,), "toca": "oscuro", "fuerza": 104},
    "mayor": {"parte": 2, "pulso": 12, "trozo": HEAD, "notas": (0, 4, 2, 7), "toca": "metal", "fuerza": 112, "primera": 12.25},
    "promesa": {"parte": 2, "pulso": 18, "trozo": HEAD, "toca": "grande", "fuerza": 116},
    "final": {"parte": 2, "pulso": 25, "trozo": slice(0, 7), "toca": "todos", "fuerza": 124},
}
CLEAR = 0.4                                         # pulsos que el metal calla antes de que vuelva la voz
BREATH_S = 0.2                                      # lo que el tema calla, como poco, antes de la frase siguiente

# Quién lleva el tema en cada caso: (voz, octavas sobre las trompas, dB de fuerza, qué notas: todas, solo las largas o solo las cortas y la llegada).
HORNS = (("tema trompas", 0, 0, "todas"), ("tema trompas cortas", 0, 0, "todas"))
CELLOS = (("tema chelos", 0, -4, "largas"), ("tema chelos spiccato", 0, 0, "todas"))
PLAYERS = {
    "oscuro": (*HORNS, *CELLOS, ("tema trombones", 0, -14, "largas")),
    "medio": (*HORNS, *CELLOS, ("tema violas", 1, -4, "largas"), ("tema violas spiccato", 1, 0, "todas"), ("tema trompetas", 1, -20, "largas")),
    "metal": (*HORNS, *CELLOS, ("tema trompetas", 1, -2, "todas"), ("tema trompetas cortas", 1, 0, "todas"), ("tema violines", 2, -6, "largas")),
}
PLAYERS["grande"] = (*PLAYERS["metal"], ("tema violines spiccato", 2, 0, "todas"), ("tema violas", 1, -4, "largas"), ("tema violas spiccato", 1, 0, "todas"))
PLAYERS["todos"] = (*PLAYERS["grande"], ("tema trombones cortos", 0, 0, "todas"))

# --- La armonía ----------------------------------------------------------------------------------------------------------------------------------
# contrabajos, tuba, timbal, los tres trombones, las violas, los violines y la quinta del galope.
CHORDS = {
    "Dm": (38, 38, 38, (45, 50, 53), (57, 62, 65), (81, 86), 7), "D": (38, 38, 38, (45, 50, 54), (57, 62, 66), (81, 86), 7),
    "F": (29, 41, 41, (48, 53, 57), (60, 65, 69), (81, 84), 7), "Gm": (31, 43, 43, (46, 50, 55), (58, 62, 67), (82, 86), 7),
    "C": (36, 48, 48, (48, 52, 55), (60, 64, 67), (79, 84), 7), "Bb": (34, 46, 46, (46, 50, 53), (58, 62, 65), (82, 86), 7),
    "A": (33, 45, 45, (45, 49, 52), (57, 61, 64), (81, 85), 7), "Edim": (28, 40, 40, (46, 52, 55), (58, 64, 67), (79, 82), 6),
}
# (pulso, hasta, acorde, energía), por partes. Con la energía de la hoja: hasta 5, bajo la voz; 5,5 es la promesa, también bajo la voz; de 6 en adelante, sin ella.
HARMONY = {
    1: ((OPENING, -26, "Dm", 6), (-26, -24.8, "F", 6), (-24.7, -23, "Bb", 4), (-23, -22, "Dm", 6), (-22, -21.2, "F", 6), (-21, -20, "Gm", 4), (-20, -18.2, "A", 4),
        (-18.2, -17, "Dm", 7), (-17, -16.25, "F", 7), (-16.25, -15.5, "Gm", 7), (-15.5, -14.8, "C", 7), (-14.5, -12, "Dm", 4), (-12, -10, "Bb", 5),
        (-9.5, -9, "Dm", 6), (-9, -8.35, "F", 6), (-8, -5.8, "Gm", 4), (-5.75, -4.75, "Edim", 6), (-4.5, -3, "A", 5),
        (-3, -2, "Dm", 8), (-2, -1.25, "F", 8), (-1.25, -0.5, "Gm", 8), (-0.5, 0, "C", 8), (0, 1.3, "Bb", 9)),
    2: ((0.4, 2.7, "Dm", 5), (2.75, 3.5, "Dm", 6), (3.5, 4.5, "F", 6), (4.75, 7.7, "Bb", 5), (7.75, 8.5, "Gm", 6), (8.75, 10, "Gm", 5), (10, 12.2, "A", 5), (12.25, 13.9, "D", 7),
        (14, 16, "Bb", 5.5), (16, 18, "C", 5.5), (18, 19, "Dm", 8), (19, 19.65, "F", 8), (20, 22, "Gm", 5.5), (22, 23, "Bb", 5.5), (23, 24, "C", 5.5), (24, 25, "A", 5.5),
        (25, 26, "Dm", 10), (26, 26.75, "F", 10), (26.75, 27.5, "Gm", 10), (27.5, LAST, "C", 10)),
}
FORCE = {4: 70, 5: 76, 5.5: 88, 6: 100, 7: 106, 8: 112, 9: 118, 10: 122}
# El galope de cada pulso, por la vuelta de cuatro: (sitio, grado, fuerza de más). r, fundamental; q, quinta; o, octava.
GALLOP = (((0, "r", 10), (0.5, "r", 0), (0.75, "r", 2)), ((0, "o", 4), (0.5, "q", 0), (0.75, "r", 2)),
          ((0, "r", 7), (0.5, "r", 0), (0.75, "q", 2)), ((0, "o", 4), (0.25, "q", -2), (0.5, "r", 0), (0.75, "q", 3)))

# --- Los golpes ----------------------------------------------------------------------------------------------------------------------------------
# (tambor, fuerza, pulso, posición, distancia); el pulso de «en crescendo» es el de la llegada.
STROKES = {
    1: [("maza", 106, OPENING, 0, 0), ("bombo", 108, OPENING, 0, 0), ("platos cortos", 112, OPENING, -0.2, 0), ("bombo", 104, -26, 0, 0), ("platos cortos", 112, -26, 0.2, 0), ("bombo", 98, -22, 0, 0),
        ("platos en crescendo", 78, -17, 0.3, 0.1), ("bombo", 104, -18, 0, 0), ("bombo", 108, -17, 0, 0), ("bombo", 100, -16, 0, 0), ("platos", 98, -17, -0.2, 0.1), ("bombo", 104, -15.5, 0, 0),
        ("bombo", 96, -9, 0, 0), ("bombo", 98, -5, 0, 0), ("bombo", 104, -3, 0, 0), ("bombo", 106, -2, 0, 0), ("bombo", 108, -1, 0, 0),
        ("platos en crescendo", 96, 0, 0.3, 0), ("platos", 104, 0, -0.2, 0), ("maza", 108, 0, 0, 0), ("gong", 104, 0, 0, 0)],
    2: [("bombo", 96, 4, 0, 0), ("bombo", 92, 8, 0, 0), ("bombo", 104, 13, 0, 0), ("platos", 110, 13, -0.2, 0.1),
        ("bombo", 106, 18, 0, 0), ("bombo", 110, 19, 0, 0), ("platos", 112, 19, -0.2, 0), ("platos en crescendo", 80, 25, 0.3, 0.2),
        ("bombo", 114, 25, 0, 0), ("maza", 114, 26, 0, 0), ("bombo", 112, 27, 0, 0), ("bombo", 116, 27.5, 0, 0), ("platos", 106, 25, -0.2, 0), ("platos", 110, 26, 0.2, 0),
        ("gong", 96, 26, 0, 0.2), ("maza", 118, 27.5, 0, 0), ("platos", 114, 27.5, 0, 0), ("platos en crescendo", 104, 27.9, -0.3, 0)],
}
# Los tenores hacen el galope en los tramos sin voz con peso: (parte, desde, hasta, fuerza al empezar y al acabar).
TENORS = ((1, -18, -15, 80, 98), (1, -3, 0, 86, 112), (2, 12.5, 14, 84, 96), (2, 18, 19.5, 92, 104), (2, 24, 25, 60, 84), (2, 25, LAST, 94, 108))
ROLLS = ((1, -19, -18, "A", 78, (-14, -4)), (1, -1, 0, "Gm", 104, (-12, 0)), (2, 24, 25, "A", 84, (-14, -3)), (2, 27.5, LAST, "C", 108, (-4, 0)))

# --- La mezcla: voz → (instrumento, dB, posición) -------------------------------------------------------------------------------------------------
MIX = {
    "tema trompas": ("trompas", 3, -0.3), "tema trompas cortas": ("trompas cortas", 0, -0.3), "tema trompetas": ("trompetas", -2, 0.2),
    "tema trompetas cortas": ("trompetas cortas", -4, 0.2), "tema trombones": ("trombones", -2, 0.3), "tema trombones cortos": ("trombones cortos", -2, 0.3),
    "tema violines": ("violines", 0, -0.35), "tema violines spiccato": ("violines spiccato", -2, -0.35), "tema violas": ("violas", -2, 0.15),
    "tema violas spiccato": ("violas spiccato", -3, 0.15), "tema chelos": ("chelos", -1, 0.3), "tema chelos spiccato": ("chelos spiccato", -2, 0.3),
    "bajo contrabajos": ("contrabajos", -2, 0.1), "bajo tuba": ("tuba", -3, 0.05), "acorde trombones": ("trombones", -5.5, 0.35), "acorde trompas": ("trompas", -8, -0.35),
    "acorde violas": ("violas trémolo", -9, 0.2), "aire violines": ("violines trémolo", -8, -0.35),
    "galope chelos": ("chelos spiccato", -3, 0.25), "galope contrabajos": ("contrabajos spiccato", -4, 0.1), "galope violas": ("violas spiccato", -6, -0.1),
    "suave contrabajos": ("contrabajos", 1, 0.1), "suave tuba": ("tuba", -8, 0.05), "suave aire": ("violines trémolo", -8, -0.35),
    "suave galope chelos": ("chelos spiccato", -10, 0.25), "suave galope contrabajos": ("contrabajos spiccato", 2.5, 0.1), "suave galope violas": ("violas spiccato", -14, -0.1),
    "timbales": ("timbales", -4, 0.1), "redoble": ("redoble de timbales", -5, 0.1),
}
# Lo que crece dentro de un tramo: voz → [(parte, pulso, dB)].
LEVELS = {
    "aire violines": ((1, -5, -4), (1, 0, 1), (2, 24.9, 0), (2, 25, 1)),
    "suave aire": ((1, -25, -12), (1, -20, -6), (1, -18, 0), (1, -14, -7), (1, -5, -4), (2, 0.4, -6), (2, 12, -3), (2, 14, -6), (2, 20, -6), (2, 24.5, -2)),
    "tema trompas": ((2, 24.9, 0), (2, 25, 2.5), (2, 27.4, 2.5), (2, 27.5, 4)), "tema trompetas": ((2, 24.9, 0), (2, 25, 3), (2, 27.4, 3), (2, 27.5, 4)),
    "acorde trompas": ((2, 24.9, 0), (2, 25, -3)), "tema violines": ((2, 27.4, 0), (2, 27.5, 3)), "acorde trombones": ((2, 24.9, 0), (2, 25, -4), (2, 27.4, -4), (2, 27.5, -1)), "bajo tuba": ((2, 27.4, 0), (2, 27.5, 3)),
    "galope chelos": ((1, -3, 1), (1, 0, 2), (2, 0.4, 0), (2, 24.9, 0), (2, 25, 3)),
    "suave galope chelos": ((1, -14, -2), (1, -3, 1), (2, 0.4, 0), (2, 14, -1), (2, 16, 2), (2, 18, 3), (2, 20, 0), (2, 25, 3)),
    "suave galope contrabajos": ((1, -22, -2), (1, -21, 1.5), (1, -18.5, 1.5), (1, -14, -2), (1, -3, 0), (2, 0.4, 0), (2, 14, -1), (2, 16, 1), (2, 18, 2), (2, 20, 0), (2, 25, 2)),
    "suave galope violas": ((2, 14, -3), (2, 16, 0), (2, 18, 2), (2, 20, -1), (2, 25, 1)),
    "suave contrabajos": ((1, -22, -2), (1, -21, 1), (1, -18.5, 1), (1, -14, -2), (1, -3, 0), (2, 0.4, 0), (2, 14, -1), (2, 16, 2), (2, 18, 3), (2, 20, 0), (2, 25, 1)),
}
STROKES_DB = -3.5
THEME_DB = 2.0                                      # el tema, sobre lo demás
OPEN_S = 0.03                                       # el corte a la escena 5, sin clic
CUT_S = (CUT, CUT + 0.07)                           # la cola de la caída, cortada antes del grito
PEAK, PEAK_AT = apertura.MIX_PEAK, -2.0             # dBTP: el tope del contrato y donde se deja
FILES = ("leyenda.wav", "fuentes.json", "medidas.json")
GAPS = frases.gaps()                                # los tramos sin voz: el de después de cada frase
TUTTI = {"salida": (0.0, PHRASES[0][0]), "entero": GAPS[1], "caída": (GAPS[4][0], CUT), "mayor": GAPS[7], "promesa": GAPS[8], "final": (VOICE[4][1], SECONDS)}
UNDER = {"grave": (30, 200), "cuerpo": (200, 1000), "presencia": (1000, 4000), "aire": (4000, 16000)}      # Hz; en el cuerpo vive la voz de Gorhorn
THIRDS = {"grave": (30, 200), "medio": (200, 2000), "brillo": (2000, 16000)}


# --- De las tablas a las voces -------------------------------------------------------------------------------------------------------------------

def second(part, beat):
    return max(0.0, BLOW_AT + beat * FIRST_BEAT) if part == 1 else frases.second_of(beat, frases.SECOND_AT)


def next_phrase(at):
    """Cuándo vuelve la voz tras ese segundo, o dónde se corta la música si es antes."""
    return next((start for start, _ in PHRASES if start > at), SECONDS) if not PHRASES[4][1] - 0.02 < at < CUT else CUT


def silent_by(at):
    """Hasta cuándo puede sonar el tema que empieza en ese segundo."""
    stop = next_phrase(at)
    return stop if stop in (CUT, SECONDS) else stop - BREATH_S


def melody(spec):
    """Las notas de una aparición, en pulsos de su parte: [(semitonos sobre el re, pulso, duración)]. La última dura hasta que vuelve la voz."""
    notes = [[n, spec["pulso"] + at, length] for n, at, length in THEME[spec["trozo"]]]
    for note, pitch in zip(notes, spec.get("notas", ())):
        note[0] = pitch
    if "primera" in spec:
        notes[0][1:] = [spec["primera"], notes[1][1] - spec["primera"]]
    if "ultima" in spec:
        pitch, at = spec["ultima"]
        notes.append([pitch, spec["pulso"] + at, 0])
    beat = FIRST_BEAT if spec["parte"] == 1 else frases.BEAT
    last = notes[-1][1]
    notes[-1][2] = (silent_by(second(spec["parte"], last)) - second(spec["parte"], last)) / beat
    return [tuple(n) for n in notes]


def theme_voices(spec):
    """{voz: [(nota, pulso, duración, fuerza)]} de una aparición."""
    out, notes = {}, melody(spec)
    arrival = max(n[2] for n in notes)
    for voice, octaves, less, which in PLAYERS[spec["toca"]]:
        for pitch, at, length in notes:
            if which == "largas" and length < 0.45:
                continue
            force = spec["fuerza"] + less - (0 if length > 0.45 or length == arrival else 1)
            out.setdefault(voice, []).append((THEME_D + 12 * octaves + pitch, at, length * (0.96 if length > 0.3 else 0.8), force))
    return out


def chord_voices(row, closing=()):
    """{voz: notas} del acorde: bajo la voz, solo lo más grave y el aire; sin ella, además el metal y el trémolo del medio, que callan `CLEAR` pulsos antes si
    detrás (`closing`) vuelve la voz: su cola no le pisa el arranque."""
    start, end, name, energy = row
    bass, tuba, _, trombones, violas, violins, _ = CHORDS[name]
    long, force = end - start, FORCE[energy]
    if energy < 6:
        return {"suave contrabajos": [(bass, start, long, force)], "suave tuba": [(tuba, start, long, force - 8)], "suave aire": [(n, start, long, force - 16) for n in violins]}
    short = max(long - CLEAR, 0.3) if end in closing else long
    out = {"bajo contrabajos": [(bass, start, long, force)], "bajo tuba": [(tuba, start, long, force)], "aire violines": [(n, start, long, force) for n in violins],
           "acorde trombones": [(n, start, short, force) for n in trombones], "acorde violas": [(n, start, short, force) for n in violas]}
    if energy >= 8:
        out["acorde trompas"] = [(n, start, short, force) for n in trombones[1:]]
    return out


def gallop_voices(row):
    """{voz: notas} de la cuerda que no para. Sin voz lo llevan los chelos, con los contrabajos al pulso; bajo ella, al revés, y en la promesa se suman las violas."""
    start, end, name, energy = row
    bass, tuba, _, _, _, _, fifth = CHORDS[name]
    grade, soft = {"r": tuba, "q": tuba + fifth, "o": tuba + 12}, energy < 6
    lead, pulse = ("suave galope chelos", "suave galope contrabajos") if soft else ("galope chelos", "galope contrabajos")
    out = {}
    for beat in range(int(start // 1), int(-(-end // 1))):
        for at, step, more in GALLOP[beat % 4]:
            if not start <= beat + at < end - 0.05:
                continue
            force = min(FORCE[energy] - 6 + more, 124)
            out.setdefault(lead, []).append((grade[step], beat + at, 0.22, force))
            if soft or at == 0 or (at == 0.5 and energy >= 7):
                out.setdefault(pulse, []).append((bass if soft else tuba, beat + at, 0.22 if soft else 0.4, force))
            if energy >= 5.5:
                out.setdefault("suave galope violas" if soft else "galope violas", []).append((grade[step] + 12, beat + at, 0.22, force - 4))
    return out


def timpani(row):
    """Los timbales: bajo la voz marcan uno de cada dos pulsos, con aire; en la promesa, todos; sin voz, el pulso y su mitad."""
    start, end, name, energy = row
    step, note = {4: 2, 5: 2}.get(energy, 1), CHORDS[name][2]
    beats = [b for b in range(int(-(-start // 1)), int(-(-end // 1))) if b % step == 0]
    if start == OPENING:
        beats.insert(0, OPENING)
    out = [(note, b, 1, FORCE[energy] - (0 if energy >= 6 else 4)) for b in beats]
    return out + [(note, b + 0.5, 0.5, FORCE[energy] - 14) for b in beats if energy >= 7 and b + 0.5 < end]


def written():
    """La partitura en pulsos, sin el pulso humano: {parte: ({voz: notas}, golpes)}."""
    out = {}
    for part, rows in HARMONY.items():
        voices = {tag: [] for tag in MIX}
        closing = {row[1] for row, after in zip(rows, rows[1:]) if row[3] >= 6 > after[3]}
        groups = [group for row in rows for group in (chord_voices(row, closing), gallop_voices(row))]
        groups += [theme_voices(spec) for spec in APPEARANCES.values() if spec["parte"] == part]
        for group in groups:
            for tag, notes in group.items():
                voices[tag] += notes
        voices["timbales"] = [note for row in rows for note in timpani(row)]
        voices["redoble"] = [(CHORDS[name][2], start, end - start, force) for where, start, end, name, force, _ in ROLLS if where == part]
        hits = list(STROKES[part])
        for where, start, end, low, high in TENORS:
            if where == part:
                beats = [b + at for b in range(int(start // 1), int(-(-end // 1))) for at in (0, 0.5, 0.75) if b + at >= start and b + at < end]
                hits += [("tenor agudo" if b % 1 else "tenor grave", round(low + (high - low) * i / max(1, len(beats) - 1)), b, 0.35 if b % 1 else -0.35, 0.0)
                         for i, b in enumerate(beats)]
        out[part] = voices, hits
    return out


def score(seed=sonido.SEED):
    """(voces, golpes) para `orquesta.play`, en segundos y con lo que varía una persona: el tema nunca se adelanta, que pisaría la voz."""
    voices, hits = {tag: {"instrumento": name, "notas": [], "db": db, "posicion": pan} for tag, (name, db, pan) in MIX.items()}, []
    for part, (parts, strokes) in written().items():
        for tag, notes in parts.items():
            rng = random.Random(f"{seed}-{part}-{tag}")
            early = 0 if tag.startswith("tema") else -0.007
            for note, beat, length, force in notes:
                start, end = second(part, beat), second(part, beat + length)
                moved = max(start + rng.uniform(early, 0.007), 0)
                if tag.startswith("tema"):
                    moved = max([moved, *(over + 0.005 for _, over in PHRASES if 0 <= over - start < 0.02)])       # el 13,53: la voz acaba 7 ms después del pulso
                end = min(end, SECONDS) if part == 2 else min(end, CUT)
                voices[tag]["notas"].append((note, round(moved, 4), round(max(end - moved, 0.05), 4), min(127, max(1, force + rng.randint(-4, 3)))))
        rng = random.Random(f"{seed}-{part}-golpes")
        hits += [(name, min(127, force + rng.randint(-3, 2)), round(max(second(part, beat) + rng.uniform(-0.005, 0.005), 0), 4), pan, far)
                 for name, force, beat, pan, far in strokes]
    voices["redoble"]["niveles"] = [(second(p, beat), db) for p, start, end, _, _, (low, high) in ROLLS for beat, db in ((start, low), (end, high))]
    for tag, levels in LEVELS.items():
        voices[tag]["niveles"] = [(second(p, beat), db) for p, beat, db in levels]
    return voices, hits


# --- Lo que se comprueba de lo escrito -------------------------------------------------------------------------------------------------------------

def theme_in(notes, start, end):
    """Cuántas notas seguidas del tema se reconocen, como mucho, en lo que esa voz ataca entre dos segundos: el mismo dibujo (paso o salto, arriba o abajo) y el mismo ritmo.

    El ritmo se mira en la distancia entre ataques, a un cuarto de pulso; el primer hueco puede ser otro (el tema puede entrar antes o más justo)."""
    def move(a, b):
        return (b > a) - (b < a), abs(b - a) > 2
    mine = [n for n in sorted(notes, key=lambda n: n[1]) if start - 1e-6 <= n[1] < end]
    best = 0
    for i in range(len(mine)):
        for j in range(len(THEME)):
            count = 1
            while i + count < len(mine) and j + count < len(THEME):
                (a, at, *_), (b, to, *_) = mine[i + count - 1], mine[i + count]
                (c, was, _), (d, now, _) = THEME[j + count - 1], THEME[j + count]
                if move(a, b)[0] != move(c, d)[0] or abs(abs(b - a) - abs(d - c)) > 2 or (count > 1 and abs((to - at) / frases.BEAT - (now - was)) > 0.12):
                    break
                count += 1
            best = max(best, count)
    return best


def bars_of(voices, hits):
    """Los compases de una parte tal como los ve `frases.shapes`: lo escrito, llevado a su pulso, y desde el primero entero."""
    zero = -28
    entry = {"golpes": [(name, force, frases.second_of(beat - zero, 0)) for name, force, beat, *_ in hits],
             "notas": {tag: [(n[0], frases.second_of(n[1] - zero, 0)) for n in notes] for tag, notes in voices.items()}}
    return frases.shapes(entry, 0)


def check_score(voices, hits, parts=None):
    """Para con un mensaje claro si lo escrito rompe una regla. `parts`: lo de `written`, para los compases."""
    tunes = {tag: v["notas"] for tag, v in voices.items() if tag.startswith("tema")}
    for tag, notes in tunes.items():
        under = frases.melody_under_voice(notes)
        if under:
            raise SystemExit(f"«{tag}» toca melodía bajo la voz en el {under[0][1]:.2f} s")
        for _, start, length, _ in notes:
            if start + length > silent_by(start) + 1e-3:
                raise SystemExit(f"«{tag}» calla a {next_phrase(start) - start - length:.2f} s de la frase siguiente, en el {start + length:.2f}, y tienen que ser {BREATH_S:g} o más")
    for tag, voice in voices.items():
        for note, start, length, _ in voice["notas"]:
            if start < IMAGES["hoy"] and start + length > CUT + 1e-3:
                raise SystemExit(f"«{tag}» suena en el sitio del grito: {start:.2f}-{start + length:.2f} s")
    for name, _, at, *_ in hits:
        if CUT <= at < IMAGES["hoy"]:
            raise SystemExit(f"«{name}» suena en el sitio del grito: {at:.2f} s")
    if frases.has_motif(hits, voices["timbales"]["notas"]):
        raise SystemExit("los golpes graves hacen el motivo de tres golpes (Q-54)")
    for part, (tables, strokes) in (parts or written()).items():
        repeat = frases.longest_repeat(bars_of(tables, strokes))
        if repeat > 2:
            raise SystemExit(f"parte {part}: {repeat} compases iguales seguidos, y como mucho dos")
    for name, spec in APPEARANCES.items():
        start = second(spec["parte"], melody(spec)[0][1])
        wanted = len(THEME[spec["trozo"]])
        got = theme_in(tunes["tema trompas"], start, next_phrase(start))
        if got < wanted:
            raise SystemExit(f"en «{name}» ({start:.2f} s) no se reconoce el tema: {got} notas seguidas de {wanted}")
    try:
        orquesta.check(voices, hits, FRAMES)
    except ValueError as error:
        raise SystemExit(f"la partitura no se puede tocar: {error}") from None


# --- Dentro de la imagen -------------------------------------------------------------------------------------------------------------------------

def shaped(x):
    """El corte antes del grito, a cero exacto hasta el eco, y el del final."""
    import numpy as np
    first, last = (round(at * RATE) for at in CUT_S)
    x = x.copy()
    x[first:last] *= (0.5 + 0.5 * np.cos(np.pi * np.arange(last - first) / (last - first)))[:, None]
    back, full = round((ECHO_END + 0.2) * RATE), round((ECHO_END + 0.3) * RATE)
    x[last:back] = 0
    x[back:full] *= np.linspace(0, 1, full - back)[:, None]
    return eco.faded(x, (SECONDS - OPEN_S, SECONDS))


def balance(x, bands=THIRDS):
    """dB de cada banda respecto al total del tramo."""
    import numpy as np
    power, freqs = (np.abs(np.fft.rfft(x, axis=0)) ** 2).sum(1), np.fft.rfftfreq(len(x), 1 / RATE)
    return {name: round(float(10 * np.log10(power[(freqs >= a) & (freqs < b)].sum() / power.sum() + 1e-12)), 1) for name, (a, b) in bands.items()}


def lost_in_mono(x):
    import numpy as np
    return round(float(10 * np.log10(np.mean(x ** 2) / max(np.mean(x.mean(1) ** 2), 1e-12))), 1)


def measured(x):
    """Lo que se mide de la pista: cada tramo del montaje y, en los tutti, los tercios, el pico sobre la sonoridad y lo que pierde en mono."""
    blocks = apertura.powers(apertura.weighted(x))
    stretches = {p["nombre"]: round(apertura.level(blocks, p["mide"]), 1) for p in apertura.stretches() if p["clase"] != "grito"}
    big = {}
    for name, (start, end) in TUTTI.items():
        part = x[round(start * RATE):round(end * RATE)]
        big[name] = {**balance(part), "pico_sobre_sonoridad_db": round(apertura.true_peak(part) - apertura.level(blocks, (start, end)), 1), "pierde_en_mono_db": lost_in_mono(part)}
    under = {f"frase {i}": balance(x[round(start * RATE):round(end * RATE)], UNDER) for i, (start, end) in enumerate(PHRASES, 1)}
    return {"lufs_por_tramo": stretches, "tutti": big, "bajo_la_voz": under, "pierde_en_mono_db": lost_in_mono(x)}


def theme_over(theme, rest):
    """Cuántos dB queda el tema por encima de lo demás, de 200 Hz a 4 kHz, en cada sitio en el que vuelve: si va por debajo, no se le oye mandar."""
    import numpy as np
    theme, rest = (apertura.banded(x, (180, 220), (3800, 4200)) for x in (theme, rest))
    out = {}
    for name, spec in APPEARANCES.items():
        first = second(spec["parte"], melody(spec)[0][1])
        span = slice(round(first * RATE), round(next_phrase(first) * RATE))
        out[name] = round(float(10 * np.log10(np.mean(theme[span] ** 2) / np.mean(rest[span] ** 2))), 1)
    return out


def inside(base, work):
    import numpy as np
    from scipy.io import wavfile
    base, work = Path(base), Path(work)
    cache = work / "tomas.json"
    facts = json.loads(cache.read_text()) if cache.is_file() else {}
    voices, hits = score()
    check_score(voices, hits)
    used, stems = {}, []
    for some, strokes, db in (({t: v for t, v in voices.items() if t.startswith("tema")}, [], THEME_DB), ({t: v for t, v in voices.items() if not t.startswith("tema")}, [], 0),
                              ({}, hits, STROKES_DB)):
        stem, more = orquesta.play(base, work, some, strokes, FRAMES, facts)
        stems.append(stem * 10 ** (db / 20))
        for name, paths in more.items():
            used[name] = sorted({*used.get(name, []), *paths})
    over = theme_over(stems[0], stems[1] + stems[2])
    x = shaped(sum(stems))
    gain = PEAK_AT - apertura.true_peak(x)
    x *= 10 ** (gain / 20)
    wavfile.write(work / "leyenda.f64.wav", RATE, x)
    (work / "medidas.json").write_text(json.dumps({"ganancia_db": round(gain, 2), **measured(x), "tema_sobre_el_resto_db": over, "muestras_de_banco": used}, ensure_ascii=False))
    cache.write_text(json.dumps(facts, default=float))


# --- En el anfitrión -----------------------------------------------------------------------------------------------------------------------------

def problems(base):
    return orquesta.problems(base, [*{name for name, *_ in MIX.values()}, *{h[0] for h in score()[1]}])


def check_folder(out, redo=False):
    """`--salida` se sustituye entera: fuera del repo y solo con lo de esta orden."""
    sonido.check_outside_repo(out)
    if Path(out).is_symlink():
        raise SystemExit(f"{out} es un enlace: da la carpeta de verdad en --salida")
    out = Path(out).resolve()
    old = tribu.old_copy(out)
    if old.exists():
        raise SystemExit(f"quedó una copia de un intento anterior en {old}: mírala antes de seguir")
    if not out.exists():
        return
    if not out.is_dir():
        raise SystemExit(f"{out} existe y no es una carpeta")
    there = list(out.iterdir())
    foreign = sorted(p.name for p in there if p.name not in FILES or not p.is_file())
    if foreign:
        raise SystemExit(f"en {out} hay cosas que no son de leyenda.py ({', '.join(foreign)}): no se toca, elige otra en --salida")
    if there and not redo:
        raise SystemExit(f"en {out} ya hay una música: para sustituirla, --rehacer")


def provenance(stamp, used, catalogue):
    """La ficha de la pieza: sus fuentes son los bancos de las muestras que de verdad han sonado."""
    banks = {path.split("/")[0] for paths in used.values() for path in paths}
    unknown = sorted(banks - set(catalogue["fuentes"]))
    if unknown:
        raise SystemExit(f"han sonado bancos que no están en el catálogo: {', '.join(unknown)}")
    sources = [s for s in catalogue["fuentes"] if s in banks]
    delivery = {"piezas": {"leyenda": {"sha256": stamp, "fuentes": sources, "composicion": procedencia.OWN}}, "creditos": procedencia.credits(banks, catalogue)}
    found, _ = procedencia.delivery_problems(delivery, catalogue)
    if found:
        raise SystemExit("procedencia:\n- " + "\n- ".join(found))
    delivery["licencias"] = {s: {k: catalogue["fuentes"][s][k] for k in ("nombre", "autor", "licencia", "url")} for s in sources}
    return delivery


def check_takes(path):
    """`--tomas` se escribe al acabar: que su sitio exista y que lo que haya sea nuestro se mira antes de renderizar."""
    path = Path(path)
    if not path.parent.is_dir():
        raise SystemExit(f"--tomas: no existe la carpeta {path.parent}")
    if not path.exists():
        return
    try:
        facts = json.loads(path.read_text())
        ours = isinstance(facts, dict) and all({"cents", "rms", "offset", "dura", "golpe", "rate"} == set(fact) for fact in facts.values())
    except (OSError, ValueError, TypeError):
        ours = False
    if not ours:
        raise SystemExit(f"--tomas: {path} no es un archivo de medidas de tomas: no se pisa, da otro")


def fill(work, new):
    """Escribe en `new` la pista y sus fichas; falla si no cumple el contrato."""
    wav, report = new / "leyenda.wav", json.loads((work / "medidas.json").read_text())
    arreglos.ffmpeg("-i", work / "leyenda.f64.wav", "-ar", RATE, "-c:a", "pcm_s24le", wav)
    apertura.check_track(wav, "la leyenda")
    apertura.check_scream(wav, "la leyenda")
    final = sonido.loudness(wav)
    if final["pico"] > PEAK:
        raise SystemExit(f"el pico, {final['pico']} dBTP, pasa de {PEAK}")
    found, _ = defectos.defect_problems(wav, {"silencios": [{"desde_s": SCREAM[0], "hasta_s": ECHO_END, "tipo": "cero"}], "final": "cola"}, eco.read_pcm(wav), None)
    if found:
        raise SystemExit("la leyenda: " + "; ".join(found))
    card = {"que_es": "Música B de la apertura de Tarkor. Las cifras son hechos, no calidad.", "limitador": "no hay", "muestras": FRAMES, **final, **report,
            "bancos": {k: sonido.BANKS[k] for k in sorted({p.split("/")[0] for ps in report["muestras_de_banco"].values() for p in ps})}, "semilla": sonido.SEED}
    delivery = provenance(procedencia.file_hash(wav), report["muestras_de_banco"], procedencia.load())
    for name, content in (("medidas.json", card), ("fuentes.json", delivery)):
        (new / name).write_text(json.dumps(content, ensure_ascii=False, indent=1) + "\n")
    return card


def make(base, out, takes=None, redo=False):
    apertura.check_gate("apertura-4-leyenda")
    check_score(*score())
    check_folder(out, redo)
    if takes:
        check_takes(takes)
    orquesta.refuse(problems(base))
    base, out = Path(base).resolve(), Path(out).resolve()
    (base / "trabajo").mkdir(parents=True, exist_ok=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    with eco.temporary(base / "trabajo", "leyenda-") as work, eco.temporary(out.parent, ".nueva-") as new:
        if takes and Path(takes).is_file():
            shutil.copyfile(takes, work / "tomas.json")
        subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{base}:{base}:ro", "-v", f"{work}:{work}", "-v", f"{Path(__file__).resolve().parent}:/p:ro",
                        sonido.IMAGE, "python3", "-I", "/p/leyenda.py", "dentro", "--base", str(base), "--trabajo", str(work)], check=True)
        if takes:
            shutil.copyfile(work / "tomas.json", takes)
        card = fill(work, new)
        new.chmod(0o755)
        check_folder(out, redo)        # otra vez: en lo que dura el render puede haber llegado algo ajeno
        tribu.swap(new, out)
    return card


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("orden", choices=("comprobar", "hacer", "dentro"))
    parser.add_argument("--base", default=str(sonido.BASE))
    parser.add_argument("--salida")
    parser.add_argument("--tomas", help="JSON donde guardar lo medido de las muestras de los bancos")
    parser.add_argument("--trabajo")
    parser.add_argument("--rehacer", action="store_true", help="sustituye lo que ya haya en --salida")
    args = parser.parse_args(argv)
    if args.orden == "dentro":
        inside(args.base, args.trabajo)
        return 0
    if args.orden == "comprobar":
        check_score(*score())
        found = problems(args.base)
        print("\n".join(found) or "Está todo: la partitura y las muestras de los bancos.")
        return 1 if found else 0
    if not args.salida:
        parser.error("hacer necesita --salida")
    card = make(args.base, args.salida, args.tomas, args.rehacer)
    print(json.dumps({k: v for k, v in card.items() if k not in ("muestras_de_banco", "bancos")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
