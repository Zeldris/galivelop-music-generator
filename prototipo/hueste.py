#!/usr/bin/env python3
"""«La hueste», la música A de la apertura de Tarkor, P-hfva98 (GVMG-94): manda el tambor, y el metal grave contesta en las pausas de la voz.

  python3 hueste.py comprobar [--base <carpeta>] [--voces <carpeta>]
  python3 hueste.py hacer --salida <carpeta> [--base <carpeta>] [--voces <carpeta>] [--tomas <json>] [--rehacer]

Escribe `hueste.wav` (48 kHz, 24 bits, estéreo, las muestras exactas de la apertura, a cero en el sitio del grito y sin limitador), su `fuentes.json` y
`medidas.json`. La monta con la voz `apertura.py`, que es quien la baja bajo cada frase: aquí se escribe a su fuerza.

Lo que se recuerda es la **llamada**, corta-corta-larga con una caída de medio tono al final (re, re, si bemol-la): entra al callar la voz y cambia
de altura con el acorde. Bajo la voz calla y sigue el tambor; su sitio más agudo y más fuerte es el final. Arriba, la partitura: todo
en pulsos de una de las dos rejillas de `frases.py`; `score()` la da en segundos. Abajo, la mezcla. `--tomas`: un JSON donde guardar lo que se mide de cada
toma, para no medirlo otra vez.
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
import eco  # noqa: E402
import frases  # noqa: E402
import marcha  # noqa: E402
import orquesta  # noqa: E402
import procedencia  # noqa: E402
import sonido  # noqa: E402
import tribu  # noqa: E402
from apertura_tiempos import PHRASES, SECONDS  # noqa: E402

RATE, FRAMES, NAME = apertura.RATE, apertura.FRAMES, "hueste"
FILES = (f"{NAME}.wav", "fuentes.json", "medidas.json")
A, B = frases.FIRST_AT, frases.SECOND_AT            # las dos rejillas: la primera cuenta desde el 7,0 (antes, en negativo); la segunda, desde el 21,33
ZERO = -A / frases.BEAT                             # el pulso del segundo 0
END = 4 * frases.BARS                               # el pulso, en la segunda, en que entra la escena 5

# --- La partitura --------------------------------------------------------------------------------------------------------------------------------

# Voz: (instrumento, dB, posición, papel). «hueco»: solo en las pausas de la voz; «suelo»: también debajo de ella, y entonces no pasa de `FLOOR_TOP`.
VOICES = {
    "llamada trompas": ("trompas", 0, -0.3, "hueco"), "llamada trompas cortas": ("trompas cortas", 0, -0.3, "hueco"),
    "llamada trombones": ("trombones", -1, 0.3, "hueco"), "llamada trombones cortos": ("trombones cortos", -1, 0.3, "hueco"),
    "llamada trompetas": ("trompetas", -3, 0.15, "hueco"), "llamada trompetas cortas": ("trompetas cortas", -3, 0.15, "hueco"),
    "llamada tuba corta": ("tuba corta", 1, 0.0, "hueco"),
    "muro tuba": ("tuba", 3, 0.0, "hueco"), "muro contrabajos": ("contrabajos", 5, 0.1, "hueco"), "muro trombones": ("trombones", -3, 0.35, "hueco"),
    "muro chelos": ("chelos", -2, 0.25, "hueco"), "muro trompas": ("trompas", -3, -0.35, "hueco"), "muro violas": ("violas trémolo", -3, 0.1, "hueco"),
    "muro violines": ("violines trémolo", -2, -0.3, "hueco"),
    "timbales": ("timbales", 3, 0.1, "suelo"), "redoble": ("redoble de timbales", 2, 0.1, "hueco"),
    "pedal": ("didyeridú", -3, 0.0, "suelo"), "suelo tuba": ("tuba", -3, 0.0, "suelo"), "suelo contrabajos": ("contrabajos", 1, 0.1, "suelo"),
    "galope contrabajos": ("contrabajos spiccato", -1, 0.1, "suelo"), "galope chelos": ("chelos spiccato", -4, 0.25, "suelo"),
}
BREATH_S = 0.2                                      # lo que calla una nota de las pausas antes de la frase siguiente, para que su cola no ensucie la voz
FLOOR_TOP = 50                                      # la nota más aguda que se toca bajo la voz: un re de 147 Hz

# La llamada: (pulso, largo en pulsos) de sus cuatro notas; la última dura lo que quepa.
CALL = ((0, 0.2), (0.25, 0.4), (0.75, 0.25), (1, None))
# rejilla, pulso, notas (las de las trompas), largo de la última, fuerza, si se suman las trompetas
CALLS = (
    (A, -8.25, (50, 50, 58, 57), 0.65, 102, False),                         # 2,50: contesta el corro
    (A, -3.25, (50, 50, 58, 57), 0.7, 106, True), (A, -1.5, (55, 55, 62), 0.45, 110, True),         # 5,23: y sube hacia el corte
    (A, 5.25, (46, 46, 53), 0.4, 100, False),                               # 9,86: más oscura, sobre si bemol, y sin caer
    (A, 9.25, (43, 51), 0.4, 104, False),                                   # 12,05: solo dos golpes
    (A, 12.05, (50, 50, 58, 57), 0.4, 106, True), (A, 13.5, (57, 57, 65, 64), 0.45, 114, True),     # 13,57: la subida
    (B, 2.75, (50, 50, 58, 57), 0.65, 106, True),                          # 22,83: vuelve, firme
    (B, 7.75, (46, 53), 0.4, 108, True),                                    # 25,55: solo dos golpes
    (B, 12.25, (52, 52, 57), 0.7, 112, True),                               # 28,01: con el redoble y el grito
    (B, 18, (53, 53, 62, 60), 0.6, 112, True),                              # 31,15: el corro
    (B, 25, (62, 62, 65, 64), 0.75, 120, True), (B, 26.75, (62, 62, 64), 0.5, 122, True),           # 34,96: toda la hueste
)
# El golpe del 0, en corto: peso sin cola que se meta en la frase 1. Fuerza y {voz: notas}; los tambores que lo doblan, en `drums`.
OPENING = (126, {"llamada tuba corta": (38, 50), "llamada trombones cortos": (38, 50), "llamada trompas cortas": (38, 50), "llamada trompetas cortas": (62,),
                 "galope contrabajos": (38, 50), "galope chelos": (38, 50), "timbales": (50,)})
# acorde: (bajo, trombones y chelos, trompas y violas, violines)
CHORDS = {"Dm": (38, (45, 50), (57, 62), (74, 81)), "Bb": (34, (46, 53), (58, 62), (74, 82)), "F": (41, (45, 53), (57, 60), (77, 84)),
          "C": (36, (43, 48), (55, 60), (76, 84)), "Gm": (31, (43, 50), (58, 62), (74, 79)), "Eb": (39, (46, 51), (55, 58), (75, 82)),
          "A": (33, (45, 52), (57, 61), (76, 81))}
# rejilla, pulso, largo, acorde, fuerza: el muro de la orquesta, solo donde calla la voz
WALL = (
    (A, ZERO, 2.5, "Dm", 118),
    (A, -8.25, 1.6, "Dm", 92),
    (A, -3.25, 1.75, "Dm", 100), (A, -1.5, 0.75, "Gm", 106), (A, -0.75, 0.55, "A", 112),
    (A, 5.25, 1.3, "Bb", 88), (A, 9.25, 0.9, "Eb", 92),
    (A, 12.05, 1.2, "Gm", 104), (A, 13.25, 1, "F", 108), (A, 14.25, 0.75, "A", 114), (A, 15, 1.3, "Dm", 118),
    (B, 2.75, 1.65, "Dm", 98), (B, 7.75, 0.7, "Bb", 102),
    (B, 12.25, 0.75, "C", 106), (B, 13, 0.95, "A", 112),
    (B, 18, 1, "F", 108), (B, 19, 0.65, "C", 112),
    (B, 25, 0.75, "Dm", 120), (B, 25.75, 0.75, "Bb", 120), (B, 26.5, 0.5, "C", 122), (B, 27, 1, "A", 124),
)
# rejilla, pulso, largo, nota del suelo, fuerza: lo que se tiene bajo la voz
GROUND = (
    (A, ZERO + 2.4, 2.1, 38, 108), (A, -6.6, 3.3, 38, 82),
    (A, 0, 4, 38, 84), (A, 4, 4, 34, 88), (A, 8, 1.25, 31, 92), (A, 9.25, 0.75, 39, 92), (A, 10, 2, 33, 96),
    (B, 0.5, 3.5, 38, 92), (B, 4, 4, 34, 94), (B, 8, 2, 36, 96), (B, 10, 2.2, 33, 98),
    (B, 14, 2, 38, 100), (B, 16, 2, 41, 102), (B, 19.7, 2.3, 34, 104), (B, 22, 2, 31, 106), (B, 24, 1, 33, 108),
)
PEDAL = {38: 38, 34: 38, 31: 38, 39: 39, 36: 36, 33: 33, 41: 33}         # la nota del didyeridú sobre cada suelo: del acorde, sin medio tono con él
# El galope de los arcos, compás a compás: (pulso del compás, fuerza de menos). Cada compás, sus sitios.
GALLOPS = {"tres y tres": ((0, 0), (0.5, 14), (1, 14), (1.5, 2), (2, 14), (2.5, 14), (3, 4), (3.5, 12)),
           "corre": ((0, 0), (0.5, 14), (0.75, 12), (1, 6), (1.5, 14), (2, 2), (2.5, 14), (2.75, 12), (3, 6), (3.5, 8)),
           "empuja": ((0, 0), (0.75, 10), (1.5, 2), (2, 12), (2.25, 12), (2.5, 6), (3, 8), (3.25, 8), (3.5, 4), (3.75, 4))}
RIDES = ((A, 0, "tres y tres", 78), (A, 4, "corre", 86), (A, 8, "empuja", 92),
         (B, 0, "tres y tres", 94), (B, 4, "corre", 96), (B, 8, "empuja", 98), (B, 16, "corre", 102), (B, 20, "tres y tres", 104), (B, 14, "mitad", 100), (B, 24, "pulso", 108))
GALLOPS["mitad"], GALLOPS["pulso"] = ((0, 0), (0.5, 12), (0.75, 10), (1, 4), (1.5, 8)), ((0, 0), (0.25, 10), (0.5, 8), (0.75, 4))
BLOW = (("bombo", 0, 0.0), ("maza", -2, 0.0), ("palos", -12, -0.35), ("palos", -14, 0.35), ("tenor grave", -8, -0.25))        # el corro entero: tambor, fuerza de menos, posición


def drums():
    """[(rejilla, [(tambor, fuerza, pulso, posición, distancia)])]: los tambores, tramo a tramo."""
    drum, roll, hands = frases.drum, frases.roll, frases.hands

    def blow(beat, force):
        return [(name, force + less, beat, pan, 0.0) for name, less, pan in BLOW]

    def tenors(start, end, low, high, each=0.25):
        """Redoble a dos tambores, que se abre a los lados."""
        return [("tenor agudo" if i % 2 else "tenor grave", force, beat, 0.4 if i % 2 else -0.4, 0.0) for i, (beat, force) in enumerate(roll(start, end, each, low, high))]

    def talk(at, beats, force):
        """Las manos bajo la voz: corcheas y semicorcheas flojas, con los acentos donde los deja cada compás."""
        return hands([(at + beat, force + more) for beat, more in beats])

    def swell(beat, force, pan=0.3):
        return [("platos en crescendo", force, beat, pan, 0.0)]
    opening = [("gong", 72, ZERO, 0.0, 0.0), ("platos cortos", 104, ZERO, 0.25, 0.0), ("freno", 96, ZERO, -0.4, 0.0)] + blow(ZERO, 124)
    opening += [("bombo", 124, ZERO, -0.2, 0.0), ("bombo", 120, ZERO, 0.2, 0.0), ("maza", 122, ZERO, 0.15, 0.0), ("tenor grave", 118, ZERO, 0.25, 0.0)]
    opening += blow(-11, 100) + tenors(-11.75, -11, 76, 92) + tenors(-10.75, -10.25, 80, 88)                      # 1,00: contesta el tambor, y entra la voz
    opening += drum("maza", [(-10, 88), (-9, 80)]) + talk(-10, ((0.5, 0), (0.75, -4), (1, 8), (1.5, 2)), 64)
    opening += swell(-8.25, 80) + blow(-8.25, 108) + blow(-7.5, 114) + drum("maza", [(-6.5, 84)])
    opening += drum("maza", [(-6, 84), (-5.25, 76), (-4.5, 78)]) + talk(-6, ((0.5, 0), (1, 6), (1.75, 0), (2, 4)), 62)
    opening += blow(-3.25, 108) + blow(-2.5, 112) + tenors(-2.25, -0.75, 78, 112) + blow(-1.5, 110) + blow(-0.75, 118)
    opening += swell(-0.75, 104) + [("platos cortos", 100, -0.75, -0.3, 0.0), ("freno", 96, -2.5, -0.4, 0.0)]
    boy = drum("bombo", [(0, 90), (1.5, 78), (3, 84)]) + drum("maza", [(0, 84), (2.5, 72)]) + talk(0, ((0.5, 0), (1, 6), (2, 4), (3.5, 6)), 60)
    boy += drum("bombo", [(4, 94), (4.75, 78), (6.75, 86), (7.5, 86)]) + blow(5.25, 98) + blow(6, 104) + talk(4, ((0.5, 0), (3, 8), (3.25, 2), (3.75, 6)), 66)
    boy += drum("bombo", [(8, 98), (8.5, 84), (10.5, 92), (11.25, 90)]) + drum("maza", [(8, 92), (10.5, 90), (11.25, 88), (11.5, 90), (11.75, 92)]) + blow(9.25, 104) + blow(10, 108)
    boy += talk(8, ((0.75, 0), (1, 6), (2.75, 4), (3, 8)), 72) + tenors(11, 12, 68, 84) + swell(9.25, 76, -0.3)
    fall = blow(12.05, 108) + blow(12.8, 104) + tenors(12.25, 15, 86, 114) + blow(13.5, 110) + blow(14.25, 112) + drum("bombo", [(14.75, 94)])
    fall += swell(15, 108) + [("gong en crescendo", 100, 15, 0.0, 0.0)] + blow(15, 114) + [("platos cortos", 104, 15, -0.25, 0.0), ("gong", 104, 15, 0.0, 0.0)]
    fall += tenors(15.25, 16.25, 104, 92)
    now = drum("bombo", [(1, 100), (2.25, 90)]) + drum("maza", [(0.75, 84), (1, 96), (2.25, 88)]) + talk(0, ((1.5, 0), (1.75, 2), (2, 6)), 74)
    now += blow(2.75, 106) + blow(3.5, 112) + tenors(4, 4.5, 88, 98)
    now += [("platos cortos", 96, 3.5, 0.3, 0.0)]
    now += drum("bombo", [(4.75, 98), (5.5, 88), (6.5, 96), (7.25, 90)]) + drum("maza", [(4.75, 94), (6.5, 92), (7.25, 88)]) + talk(4, ((1, 8), (1.25, 0), (2, 8), (3, 8), (3.5, 6)), 72)
    now += swell(7.75, 90) + blow(7.75, 110) + blow(8, 114) + [("freno", 100, 8, -0.4, 0.0)]
    now += drum("bombo", [(9, 100), (9.75, 90), (11, 98), (11.75, 94)]) + drum("maza", [(9, 96), (9.75, 88), (10.5, 94), (11, 96), (11.75, 94)])
    now += talk(8, ((1.25, 0), (1.5, 6), (2, 8), (2.25, 2), (3.25, 6), (3.5, 8)), 76) + tenors(9, 12.25, 70, 90, 0.5)
    now += blow(12.25, 108) + blow(13, 116) + tenors(12.5, 14, 92, 116) + swell(13.75, 106) + [("platos cortos", 100, 13, 0.3, 0.0)]
    ring = blow(14, 106) + drum("bombo", [(15, 102), (15.5, 94)]) + drum("maza", [(14.75, 96), (15, 100), (15.5, 94)]) + talk(14, ((0.5, 0), (0.75, 2), (1.25, 4), (1.75, 6)), 82)
    ring += drum("bombo", [(16, 106), (16.75, 94), (17.25, 100)]) + drum("maza", [(16, 102), (16.75, 94), (17.25, 98), (17.75, 96)]) + tenors(14, 18, 78, 96, 0.5)
    ring += talk(16, ((0.5, 0), (1, 8), (1.5, 4)), 84) + swell(18, 100, -0.3) + blow(18, 114) + blow(18.75, 118) + tenors(19, 19.75, 100, 110)
    ring += [("platos cortos", 102, 18, 0.3, 0.0), ("freno", 106, 18.75, -0.4, 0.0)]
    ring += drum("bombo", [(20, 106), (21, 98), (21.5, 104), (22.25, 98), (23, 106), (23.75, 100)]) + drum("maza", [(20, 104), (20.5, 92), (21.5, 102), (22.25, 96), (23, 104), (23.75, 100)])
    ring += tenors(20, 24, 82, 98, 0.5) + talk(20, ((0.25, 0), (1.25, 4), (2.5, 4), (2.75, 6), (3.25, 6)), 84)
    ring += drum("bombo", [(24, 108), (24.5, 104)]) + drum("maza", [(24, 104), (24.5, 104), (24.75, 106)]) + tenors(24, 25, 92, 110)
    end = blow(25, 120) + blow(25.75, 110) + blow(26, 110) + drum("bombo", [(26.5, 104)]) + blow(27, 124) + tenors(25.25, END, 106, 120)
    end += swell(25, 112) + [("platos", 114, 25, 0.25, 0.0), ("gong", 112, 25, 0.0, 0.0), ("platos cortos", 112, 26, -0.3, 0.0), ("platos", 118, 27, -0.25, 0.0),
                             ("freno", 110, 25.75, -0.4, 0.0), ("freno", 112, 27, 0.4, 0.0), ("bombo", 114, 27.5, 0.0, 0.0), ("maza", 116, 27.75, 0.0, 0.0)]
    return [(A, opening + boy + fall), (B, now + ring + end)]


# Los gritos aprobados (`marcha.SHOUTS`): (toma, rejilla, pulso en que rompe, dB, posición). Uno que avisa, el corro que contesta y, al final, la tribu.
SHOUTS = (("rokthar-m-03", B, 13, 0, -0.15),
          ("tugh-m-02", B, 18.25, -2, -0.35), ("tugh-f-03", B, 18.25, -3, 0.35),
          ("tugh-m-04", B, 18.75, -2, -0.2), ("tugh-f-02", B, 18.75, -3, 0.45), ("tugh-m-03", B, 18.75, -3, -0.55), ("tugh-f-04", B, 18.75, -4, 0.2),
          ("rokthar-m-02", B, 26, -1, -0.2), ("rokthar-f-02", B, 26, -2, 0.5), ("rokthar-m-04", B, 26, -2, -0.55), ("rokthar-f-04", B, 26, -3, 0.25),
          ("tugh-m-04", B, 26.75, -1, -0.3), ("tugh-f-01", B, 26.75, -2, 0.4), ("tugh-m-01", B, 26.75, -2, 0.1), ("tugh-f-03", B, 26.75, -3, -0.5))
SHOUT_SPANS = ((PHRASES[7][1], PHRASES[8][0]), (PHRASES[8][1], PHRASES[9][0]), (PHRASES[9][1], SECONDS))      # antes de la promesa, en su pausa y al final


def score():
    """La partitura entera, en segundos: {"notas": {voz: [(nota, segundo, duración, fuerza)]}, "golpes": […], "gritos": [(toma, segundo en que rompe, dB, posición)]}."""
    notes = {voice: [] for voice in VOICES}

    def add(voice, grid, note, beat, length, force):
        at, length = frases.second_of(beat, grid), length * frases.BEAT
        if VOICES[voice][3] == "hueco":                         # calla antes de que vuelva la voz
            length = min([length, *(start - BREATH_S - at for start, _ in PHRASES if start > at)])
        notes[voice].append((note, at, length, min(force, 127)))
    for voice, tones in OPENING[1].items():
        for note in tones:
            add(voice, A, note, ZERO, 0.4, OPENING[0])
    for grid, at, tones, last, force, bright in CALLS:
        for i, (note, (beat, length)) in enumerate(zip(tones, CALL)):
            final = i == len(tones) - 1
            length = last if final else length
            for voice, up, on in (("trompas", 0, True), ("trombones", -12 if min(tones) >= 48 else 0, True), ("trompetas", 12, bright)):
                fits = note + up <= orquesta.INSTRUMENTS[VOICES[f"llamada {voice}"][0].replace("trompas", "trompas cortas")]["registro"][1]
                if on and (length >= 0.35 or not fits):         # la larga: el sostenido y, encima, su ataque corto
                    add(f"llamada {voice}", grid, note + up, at + beat, length, force)
                if on and fits:
                    add(f"llamada {voice} {'cortos' if voice == 'trombones' else 'cortas'}", grid, note + up, at + beat, min(length, 0.3), force + 2 * i - 4)
            add("llamada tuba corta", grid, note - 12, at + beat, min(length, 0.3), force)
    for grid, at, length, chord, force in WALL:
        low, middle, high, top = CHORDS[chord]
        add("muro tuba", grid, low if low >= 33 else low + 12, at, length, force)
        for voice, tones in (("contrabajos", (low, low + 12)), ("trombones", middle), ("chelos", middle), ("trompas", high), ("violas", high), ("violines", top)):
            for note in tones:
                add(f"muro {voice}", grid, note, at, length, force)
        add("redoble", grid, low if low >= 38 else low + 12, at, length, force - 6)
        add("timbales", grid, low if low >= 38 else low + 12, at, 1, min(force + 4, 124))
    for grid, at, length, note, force in GROUND:
        add("suelo contrabajos", grid, note, at, length, force)
        add("suelo tuba", grid, note if note >= 33 else note + 12, at, length, force - 6)
        add("pedal", grid, PEDAL[note], at, length, force)
    for grid, at, kind, force in RIDES:
        root = [g for g in GROUND if g[0] == grid]
        for beat, less in GALLOPS[kind]:
            note = [g[3] for g in root if g[1] <= max(at + beat, root[0][1])][-1]
            if frases.second_of(at + beat, grid) >= frases.SILENCE[1] or grid == A:
                add("galope contrabajos", grid, note, at + beat, 0.22, force - less)
                add("galope chelos", grid, note + 12 if note < 39 else note, at + beat, 0.22, force - less)
    hits = [(name, force, frases.second_of(beat, grid), pan, far) for grid, strokes in drums() for name, force, beat, pan, far in strokes]
    return {"notas": notes, "golpes": sorted(hits, key=lambda h: h[2]), "gritos": [(take, frases.second_of(beat, grid), db, pan) for take, grid, beat, db, pan in SHOUTS]}


# --- Lo que se comprueba de lo escrito -------------------------------------------------------------------------------------------------------------

EARLY_S = 0.03                                      # lo que una sostenida, al tocarla, puede adelantarse dentro de la frase que acaba: aún no ha llegado a su nivel
REPEATS = 2                                         # compases iguales seguidos, como mucho


def check_score(piece, lengths=None, early=0.0):
    """Falla si la partitura rompe una regla del encargo. `lengths`, si se da: los segundos que dura cada grito; `early`: `EARLY_S` si es la tocada."""
    def stop(why):
        raise SystemExit(f"la partitura: {why}")
    notes, hits, shouts = piece["notas"], piece["golpes"], piece["gritos"]
    for voice, mine in notes.items():
        instrument, _, _, role = VOICES[voice]
        low, high = orquesta.INSTRUMENTS[instrument]["registro"]
        for note in mine:
            if not low <= note[0] <= high:
                stop(f"{voice}, {note[1]:.2f} s: la nota {note[0]} se sale del registro de {instrument} ({low}-{high})")
            if not (note[1] >= 0 and note[2] > 0 and note[1] + note[2] <= SECONDS + 1e-6):
                stop(f"{voice}, {note[1]:.2f} s: la nota se sale de la apertura")
        if role == "hueco":
            for note in mine:
                if any(start <= note[1] < end - early - 1e-6 for start, end in PHRASES):
                    stop(f"{voice}: un ataque de melodía bajo la voz, en {note[1]:.2f} s")
                if any(note[1] < start < note[1] + note[2] + BREATH_S - 1e-6 for start, _ in PHRASES):
                    stop(f"{voice}: la nota de {note[1]:.2f} s no calla {BREATH_S} s antes de la voz")
        else:
            for note in frases.melody_under_voice(mine):
                if note[0] > FLOOR_TOP:
                    stop(f"{voice}, {note[1]:.2f} s: bajo la voz, la nota {note[0]} pasa de {FLOOR_TOP}")
    if frases.has_motif(hits, notes["timbales"]):
        stop("suenan los tres golpes del motivo reservado (Q-54)")
    quiet, back = frases.SILENCE
    sounding = [(voice, n[1], n[1] + n[2]) for voice, mine in notes.items() for n in mine] + [(h[0], h[2], h[2]) for h in hits]
    for what, start, end in sounding:
        if start < back and end > quiet:
            stop(f"{what}, {start:.2f} s: suena en el sitio del grito, de {quiet} a {back} s")
    for name, grid in (("primera", A), ("segunda", B)):
        near = (lambda at: at < quiet) if grid == A else (lambda at: at >= quiet)
        entry = {"golpes": [h for h in hits if near(h[2])], "notas": {v: [n for n in mine if near(n[1])] for v, mine in notes.items()}}
        count = frases.longest_repeat(frases.shapes(entry, grid))
        if count > REPEATS:
            stop(f"{count} compases iguales seguidos en la {name} rejilla: como mucho, {REPEATS}")
    for take, at, *_ in shouts:
        start = at - marcha.SHOUTS[take]
        end = start + (lengths[take] + SPREAD_S if lengths else marcha.SHOUTS[take])
        if not any(a <= start and end <= b for a, b in SHOUT_SPANS):
            stop(f"el grito {take} ({start:.2f}-{end:.2f} s) no cabe en una pausa de la promesa ni en el final")


# --- La mezcla ------------------------------------------------------------------------------------------------------------------------------------

# Lo que tarda una sostenida en llegar a la mitad de su nivel (`orquesta.py`): se adelanta eso, y como mucho `EARLY_S` dentro de la frase de antes.
LEAD = {"trompas": 0.04, "trombones": 0.04, "trompetas": 0.03, "tuba": 0.04, "chelos": 0.05, "contrabajos": 0.05, "violas trémolo": 0.1, "violines trémolo": 0.1}
MARKS = (0.0, frases.second_of(frases.BLOW, A), frases.second_of(25, B))       # los golpes que van con la imagen o con el final: exactos
HUMAN_S, HUMAN_FORCE = 0.006, 3
SHOUTS_DB = -2.0                                    # los gritos, respecto a la música que suena con ellos (Q-56: a su nivel); por encima, su pico baja el final
SPREAD_S = 0.035                                    # una tribu no rompe a la vez: lo que se retrasa, como mucho, cada voz tras la primera
SHOUT_S = 0.45                                      # lo que se mira de cada uno desde que rompe
TAIL_S = 0.1
SHOUTS_FROM = "qwen3-tts"                           # el modelo de voz con que se hicieron, en el catálogo
LUFS, PEAK = -14.0, -1.7                            # sonoridad a la que se deja si el pico cabe, y pico: el contrato pide -1,5 dBTP


def performed(piece, seed=sonido.SEED):
    """La partitura con lo que pone quien toca: unos milisegundos, algo de fuerza y las sostenidas adelantadas."""
    quiet, back = frases.SILENCE

    def moved(at, rng):
        return at if any(abs(at - mark) < 0.01 for mark in MARKS) else max(at + min(max(rng.gauss(0, HUMAN_S), -0.012), 0.012), 0)

    def struck(force, rng):
        return int(min(max(force + rng.uniform(-HUMAN_FORCE, HUMAN_FORCE), 1), 127))
    out = {}
    for voice, mine in piece["notas"].items():
        rng, lead, out[voice] = random.Random(f"{seed}-{voice}"), LEAD.get(VOICES[voice][0], 0), []
        for note, at, length, force in mine:
            before = max([0.0, *(end - EARLY_S for _, end in PHRASES if end <= at + 1e-6)])
            start = max(moved(at, rng) - lead, min(before, at), back if at >= back else 0)
            out[voice].append((note, start, max(at + length - start, 0.05), struck(force, rng)))
    rng = random.Random(f"{seed}-golpes")
    hits = [(name, struck(force, rng), max(moved(at, rng), back if at >= back else 0), pan, far) for name, force, at, pan, far in piece["golpes"]]
    return {**piece, "notas": out, "golpes": [h for h in hits if h[2] < SECONDS]}


def shout_bus(shouts, folder, music, hall, used):
    """Los gritos con su sala; los que rompen juntos, igualados juntos a la música de ese momento."""
    import numpy as np
    out = np.zeros_like(music)
    for at in sorted({s[1] for s in shouts}):
        bus = np.zeros_like(music)
        for i, (take, _, db, pan) in enumerate(s for s in shouts if s[1] == at):
            late = random.Random(f"{take}-{at:.2f}").uniform(0.3, 1) * SPREAD_S if i else 0
            path = Path(folder) / f"{take}-grave.wav"
            x, hit = sonido.load(path)[1][:, 0], marcha.SHOUTS[take]
            x = (marcha.even(x) if take in marcha.WHOLE else marcha.level_syllables(x, round(hit * RATE))) * 10 ** (db / 20)
            start, angle = round((at + late - hit) * RATE), (pan + 1) * np.pi / 4
            x = x[:len(bus) - start]
            bus[start:start + len(x)] += x[:, None] * np.array([np.cos(angle), np.sin(angle)]) * 2 ** 0.5
            used.setdefault("gritos", set()).add(path.name)
        window = slice(round(at * RATE), round((at + SHOUT_S) * RATE))
        gain = tribu.middle_level(music[window]) + SHOUTS_DB - tribu.middle_level(bus[window])
        out += (bus + eco.wet(bus, hall) * 10 ** (marcha.ROOM_DB / 20)) * 10 ** (gain / 20)
    return out


def render(base, folder, shouts, facts):
    """(música a cero en el sitio del grito, {nombre: [muestras]}): los dos lados del silencio se tocan aparte, y ninguna cola pasa de uno a otro."""
    piece, used, halves = performed(score()), {}, []
    middle = sum(frases.SILENCE) / 2
    for side in (False, True):
        voices = {voice: {"instrumento": VOICES[voice][0], "db": VOICES[voice][1], "posicion": VOICES[voice][2],
                          "notas": [n for n in mine if (n[1] >= middle) == side]} for voice, mine in piece["notas"].items()}
        x, mine = orquesta.play(base, folder, voices, [h for h in piece["golpes"] if (h[2] >= middle) == side], FRAMES, facts)
        halves.append(x)
        for name, paths in mine.items():
            used.setdefault(name, set()).update(paths)
    music = eco.join(*halves, frases.SILENCE)
    music = music + shout_bus(piece["gritos"], shouts, music, sonido.room(), used)
    return eco.faded(music, (SECONDS - TAIL_S, SECONDS)), {name: sorted(paths) for name, paths in used.items()}


def measured(x):
    """Lo que se mira de la música sola: sonoridad, pico sobre ella y bandas de cada tramo del montaje."""
    import numpy as np
    blocks, out = apertura.powers(apertura.weighted(x)), {}
    for part in apertura.stretches():
        if part["clase"] == "grito":
            continue
        span = x[round(part["mide"][0] * RATE):round(part["mide"][1] * RATE)]
        loud = apertura.level(blocks, part["mide"])
        out[part["nombre"]] = {"lufs": round(loud, 1), "pico_sobre_sonoridad_db": round(20 * float(np.log10(np.abs(span).max())) - loud, 1), "bandas": sonido.shares(span, RATE)}
    return out


def inside(base, folder, shouts):
    import numpy as np
    from scipy.io import wavfile
    folder = Path(folder)
    cache = folder / "tomas.json"
    facts = json.loads(cache.read_text()) if cache.is_file() else {}
    x, used = render(Path(base), folder, shouts, facts)
    x *= 0.5 / np.abs(x).max()
    wavfile.write(folder / f"{NAME}.f64.wav", RATE, x)
    cache.write_text(json.dumps(facts))
    report = {"tramos": measured(x), "pierde_en_mono_db": round(float(10 * np.log10(np.mean(x ** 2) / np.mean(x.mean(1) ** 2))), 1), "muestras": used}
    (folder / "medidas.json").write_text(json.dumps(report, ensure_ascii=False))


# --- En el anfitrión ------------------------------------------------------------------------------------------------------------------------------

def sources_of(used, catalogue):
    """Las fuentes del catálogo de lo que ha sonado de verdad: el banco de cada muestra, y el modelo de voz de los gritos."""
    found = {SHOUTS_FROM if name == "gritos" else path.split("/")[0] for name, paths in used.items() for path in paths}
    lost = sorted(found - set(catalogue["fuentes"]))
    if lost or not found:
        raise SystemExit("procedencia: " + (f"no están en el catálogo: {', '.join(lost)}" if lost else "no consta ninguna muestra"))
    return [source for source in catalogue["fuentes"] if source in found]


def provenance(wav, used, catalogue):
    sources = sources_of(used, catalogue)
    card = {"piezas": {NAME: {"sha256": procedencia.file_hash(wav), "fuentes": sources, "composicion": procedencia.OWN}}, "creditos": procedencia.credits(set(sources), catalogue),
            "licencias": {s: {k: catalogue["fuentes"][s][k] for k in ("nombre", "autor", "licencia", "url")} for s in sources}}
    found, _ = procedencia.delivery_problems(card, catalogue)
    if found:
        raise SystemExit("procedencia:\n- " + "\n- ".join(found))
    return card


def check_folder(out, redo=False):
    sonido.check_outside_repo(out)
    if Path(out).is_symlink():
        raise SystemExit(f"{out} es un enlace: da la carpeta de verdad en --salida")
    out = Path(out).resolve()
    if tribu.old_copy(out).exists():
        raise SystemExit(f"quedó una copia de un intento anterior en {tribu.old_copy(out)}: mírala antes de seguir")
    if not out.exists():
        return
    if not out.is_dir():
        raise SystemExit(f"{out} existe y no es una carpeta: elige otra en --salida")
    there = {p.name for p in out.iterdir()}
    if there - set(FILES):
        raise SystemExit(f"en {out} hay cosas que no son de hueste.py ({', '.join(sorted(there - set(FILES)))}): elige otra carpeta en --salida")
    if there and not redo:
        raise SystemExit(f"en {out} ya hay una música: para sustituirla, --rehacer")


def shout_lengths(folder):
    """{toma: segundos} de los gritos que se usan; falla si falta alguno."""
    paths = {take: Path(folder) / f"{take}-grave.wav" for take, *_ in SHOUTS}
    lost = [str(p) for p in paths.values() if not p.is_file()]
    if lost:
        raise SystemExit("faltan gritos: " + ", ".join(lost))
    return {take: sonido.seconds_of(path) for take, path in paths.items()}


def check_shouts(used):
    """Los gritos escritos constan entre las muestras que han sonado: si no, la ficha se callaría de dónde salen."""
    lost = {f"{take}-grave.wav" for take, *_ in score()["gritos"]} - set(used.get("gritos", ()))
    if lost:
        raise SystemExit("procedencia: no constan entre lo que ha sonado los gritos " + ", ".join(sorted(lost)))


def ready(base, shouts):
    """La partitura cumple sus reglas y está todo lo que hace falta para tocarla."""
    if Path(shouts).resolve() != marcha.VOICES.resolve():
        raise SystemExit(f"--voces: {shouts} no es la carpeta de los gritos aprobados ({marcha.VOICES}), y la ficha dice que salen de {SHOUTS_FROM}")
    piece, lengths = score(), shout_lengths(shouts)
    check_score(piece, lengths)
    check_score(performed(piece), lengths, EARLY_S)
    orquesta.refuse(orquesta.problems(base, dict.fromkeys([*(v[0] for v in VOICES.values()), *(h[0] for h in piece["golpes"])])))


def make(base, out, shouts=marcha.VOICES, cache=None, redo=False):
    apertura.check_gate("apertura-3-hueste")
    ready(base, shouts)
    check_folder(out, redo)
    base, out, shouts = Path(base).resolve(), Path(out).resolve(), Path(shouts).resolve()
    (base / "trabajo").mkdir(exist_ok=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    with eco.temporary(base / "trabajo", f"{NAME}-") as work, eco.temporary(out.parent, ".nueva-") as new:
        if cache and Path(cache).is_file():
            shutil.copyfile(cache, work / "tomas.json")
        subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{base}:{base}:ro", "-v", f"{work}:{work}", "-v", f"{shouts}:/voces:ro",
                        "-v", f"{Path(__file__).resolve().parent}:/p:ro", sonido.IMAGE, "python3", "-I", f"/p/{NAME}.py", "dentro", "--base", str(base),
                        "--trabajo", str(work), "--voces", "/voces"], check=True)
        if cache:
            shutil.copyfile(work / "tomas.json", cache)
        report = json.loads((work / "medidas.json").read_text())
        check_shouts(report["muestras"])
        raw, wav, catalogue = sonido.loudness(work / f"{NAME}.f64.wav"), new / f"{NAME}.wav", procedencia.load()
        gain = min(LUFS - raw["lufs"], PEAK - raw["pico"])
        arreglos.ffmpeg("-i", work / f"{NAME}.f64.wav", "-af", f"volume={gain:.4f}dB:precision=double", "-ar", RATE, "-c:a", "pcm_s24le", wav)
        (new / "fuentes.json").write_text(json.dumps(provenance(wav, report["muestras"], catalogue), ensure_ascii=False, indent=1) + "\n")
        apertura.check_track(wav, NAME)
        apertura.check_scream(wav, NAME)
        final = sonido.loudness(wav)
        if final["pico"] > apertura.MIX_PEAK:
            raise SystemExit(f"{NAME}: el pico, {final['pico']} dBTP, pasa de {apertura.MIX_PEAK}")
        for part in report["tramos"].values():
            part["lufs"] = round(part["lufs"] + gain, 1)
        card = {"que_es": "Para decidir de oído: las cifras son hechos, no calidad.", "limitador": "no hay", "muestras_de_audio": FRAMES, "ganancia_db": round(gain, 2), **final, **report}
        (new / "medidas.json").write_text(json.dumps(card, ensure_ascii=False, indent=1) + "\n")
        new.chmod(0o755)
        check_folder(out, redo)        # otra vez: en lo que dura el render puede haber llegado algo ajeno
        tribu.swap(new, out)
    return card


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("orden", choices=("comprobar", "hacer", "dentro"))
    parser.add_argument("--base", default=str(sonido.BASE))
    parser.add_argument("--voces", default=str(marcha.VOICES), help="carpeta de los gritos aprobados")
    parser.add_argument("--salida")
    parser.add_argument("--tomas", help="JSON donde guardar lo medido de cada toma, para no repetirlo")
    parser.add_argument("--trabajo")
    parser.add_argument("--rehacer", action="store_true", help="sustituye lo que ya haya en --salida")
    args = parser.parse_args(argv)
    if args.orden == "dentro":
        inside(args.base, args.trabajo, args.voces)
        return 0
    if args.orden == "comprobar":
        ready(args.base, args.voces)
        print("Está todo: la partitura, los bancos y los gritos.")
        return 0
    if not args.salida:
        parser.error("hacer necesita --salida")
    card = make(args.base, args.salida, args.voces, args.tomas, args.rehacer)
    print(json.dumps({k: v for k, v in card.items() if k not in ("tramos", "muestras")}, ensure_ascii=False))
    for name, part in card["tramos"].items():
        print(f"  {name:<16} {part['lufs']:6.1f} LUFS  pico +{part['pico_sobre_sonoridad_db']:4.1f}  " + " ".join(f"{v:6.1f}" for v in part["bandas"].values()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
