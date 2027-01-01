#!/usr/bin/env python3
"""Prueba de sonido con instrumentos grabados (GVMG-5): cuatro extractos de la misma obra.

  python3 sonido.py comprobar [--base <carpeta>]
  python3 sonido.py hacer --salida <carpeta> [--referencias <audio>...] [--extractos <nombre>...] [--base <carpeta>]

No es una entrega ni una elección de Dirección. Las notas son de John Dowland y salen de un MIDI de dominio público; aquí se decide cómo se tocan
y con qué se mezclan, no qué se toca. Entre extractos cambian los instrumentos y la sala y, donde el piano lleva la melodía, también cómo se toca:
sin desplegar los acordes y con la cola de cada nota más corta (`fuentes.json` lo apunta por extracto). `--salida` va fuera del repo. Lo instalado y sus licencias: `motor/muestreado.md`.

Las referencias son audios en cualquier formato que lea ffmpeg. Los resultados pasan a `--salida` solo si salen todos los extractos pedidos.

En el anfitrión solo hacen falta podman y ffmpeg. El análisis de las muestras, `sfizz_render` y la mezcla corren en la imagen, sin red.
Las medidas no dicen si suena bien: eso es la Escucha de la persona.
"""
import argparse
import bisect
import contextlib
import hashlib
import json
import os
import random
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

BASE = Path.home() / ".local/share/galivelop-audio/muestreado"
IMAGE = "localhost/galivelop-muestreado:1"
RATE = 48000
MAX_S = 45            # por encima es una pieza y manda la puerta de direccion.py; repite `direccion.MAX_SAMPLE_S` (aquí no se importa) y un test los compara
LUFS, PEAK = -18.0, -3.0
SEED = 1597
WIDTH = 0.6           # cuánto se conserva de la anchura estéreo de una toma al mezclar (las voces graves, menos)

BANKS = {
    "vsco2": {"nombre": "VSCO 2 Community Edition", "url": "https://github.com/sgossner/VSCO-2-CE",
              "commit": "440300901dfe9275fd84e0b7763af1f8443ae62e", "licencia": "CC0 1.0"},
    "vcsl": {"nombre": "Versilian Community Sample Library", "url": "https://github.com/sgossner/VCSL",
             "commit": "c1ea7bcc3c7309650ab0da9d15c9cd1fbc4a4c7e", "licencia": "CC0 1.0"},
    "salamander": {"nombre": "Salamander Grand Piano V3, de Alexander Holm", "url": "https://github.com/sfzinstruments/SalamanderGrandPiano",
                   "commit": "3382bf9496bba2486f5ab0de55a264d1dfc38404", "licencia": "CC BY 3.0 (hay que acreditar)"},
}
WORK = {
    "obra": "Come Again, sweet love doth now invite", "autor": "John Dowland (1563-1626)", "publicada": 1597,
    "url": "https://www.mutopiaproject.org/cgibin/piece-info.cgi?id=1691",
    "midi": "https://www.mutopiaproject.org/ftp/DowlandJ/ALS17/ComeAgain/ComeAgain.mid",
    "licencia": "dominio público, también la edición (Peter Chubb, Mutopia-2009/08/05-1691)",
    "sha256": "4cc353989108ac40a7b74a40b170d331f783d7c6e4dfc9ed12f1e33e4dee59a8", "archivo": "obra/ComeAgain.mid",
}
# El extracto es el estribillo entero («to see, to hear, to touch…»), en mínimas desde el principio de la obra. Acaba en su cadencia.
FIRST, LAST = 28, 52
RING = 2.4            # segundos que se deja sonar el último acorde
VOICES = ("cantus", "altus", "tenor", "bassus")
# Nota más grave y más aguda de cada voz en el extracto (`excerpt` lo comprueba): lo que las muestras tienen que cubrir.
RANGES = {"cantus": (62, 74), "altus": (59, 71), "tenor": (55, 64), "bassus": (43, 55)}
REPO = Path(__file__).resolve().parent         # el repo es público y los MP3 no se ignoran: ahí no se escribe

# octava: cuánto hay que sumar a la nota del nombre del archivo (medido: casi todos llaman C3 al do central).
# ataque: % del nivel con que empieza la nota; llega al 100 en 80 ms y redondea el golpe del dedo o la baqueta (envolvente por nota, no limitador).
# lejos: semitonos, como mucho, de una nota a su muestra más cercana con el banco completo (medido el 2026-12-23); más es que faltan muestras.
# capas: de suave a fuerte. caida: segundos que tarda en apagarse al soltar. corte: paso alto en Hz. eq: (tipo, Hz, dB, Q).
INSTRUMENTS = {
    "arpa": {"banco": "vcsl", "carpeta": "Chordophones/Composite Chordophones/Concert Harp", "patron": r"_(?P<nota>[A-G]#?\d)_(?P<capa>mf|f)\d\.wav$",
             "lejos": 2, "capas": ["mf", "f"], "octava": 0, "ataque": 55, "caida": 0.7, "corte": 75, "eq": [("bajos", 160, -2.5, 0.7)]},
    "arpa celta": {"banco": "vcsl", "carpeta": "Chordophones/Composite Chordophones/Folk Harp", "patron": r"_(?P<nota>[A-G]#?\d)_v(?P<capa>\d)_RR\d\.wav$",
                   "lejos": 1, "capas": ["2", "3"], "octava": 12, "ataque": 55, "caida": 0.7, "corte": 120, "eq": []},
    "strumstick": {"banco": "vcsl", "carpeta": "Chordophones/Composite Chordophones/Strumstick/Finger",
                   "patron": r"_(?P<nota>[A-G]#?\d)_vl(?P<capa>\d)_rr\d\.wav$",
                   "lejos": 1, "capas": ["1", "2", "3"], "octava": 12, "ataque": 50, "caida": 0.35, "corte": 120, "eq": [("campana", 3200, -3.0, 0.8), ("agudos", 7000, -3.0, 0.7)]},
    "marimba": {"banco": "vcsl", "carpeta": "Idiophones/Struck Idiophones/Marimba", "patron": r"_(?P<nota>[A-G]#?\d)_(?P<capa>soft|med|loud)_\d+\.wav$",
                "lejos": 3, "capas": ["soft", "med", "loud"], "octava": 12, "ataque": 65, "caida": 1.2, "corte": 110, "eq": [("campana", 3000, -3.0, 0.8)]},
    "piano": {"banco": "salamander", "carpeta": "Samples", "patron": r"^(?P<nota>[A-G]#?\d)v(?P<capa>\d+)\.flac$",
              "lejos": 1, "capas": [str(n) for n in range(2, 13)], "octava": 0, "ataque": 65, "caida": 0.3, "corte": 85, "eq": [("bajos", 180, -2.0, 0.7)]},
    "contrabajo pizz.": {"banco": "vsco2", "carpeta": "Strings/Solo Contrabass/Pizz", "patron": r"_(?P<nota>[A-G]#?\d)_v(?P<capa>1)_rr\d\.wav$",
                         "lejos": 2, "capas": ["1"], "octava": 12, "ataque": 65, "caida": 0.45, "corte": 60, "eq": [("bajos", 130, -3.0, 0.7)]},
    "violas pizz.": {"banco": "vsco2", "carpeta": "Strings/Viola Section/pizz", "patron": r"_(?P<nota>[A-G]#?\d)_v(?P<capa>\d)_rr\d\.wav$",
                     "lejos": 2, "capas": ["1", "2"], "octava": 12, "ataque": 60, "caida": 0.6, "corte": 120, "eq": []},
    "chelos pizz.": {"banco": "vsco2", "carpeta": "Strings/Cello Section/pizzT", "patron": r"_(?P<nota>[A-G]#?\d)_v(?P<capa>\d)_RR\d\.wav$",
                     "lejos": 2, "capas": ["1", "2"], "octava": 12, "ataque": 60, "caida": 0.6, "corte": 65, "eq": [("bajos", 140, -3.0, 0.7)]},
}
# (voz, instrumento, dB, posición de -1 a 1)
EXCERPTS = {
    "sonido-1": {"que": "Solo cuerda pulsada", "sala": -15, "partes": [
        ("cantus", "arpa celta", -1, -0.15), ("altus", "strumstick", -5, 0.35), ("tenor", "arpa", -3, -0.35), ("bassus", "arpa", -1, 0.05)]},
    "sonido-2": {"que": "Piano con contrabajo en pizzicato", "sala": -17, "partes": [
        ("cantus", "piano", 0, 0.05), ("altus", "piano", -4.5, 0.0), ("tenor", "piano", -4, -0.05), ("bassus", "piano", -8, -0.1),
        ("bassus", "contrabajo pizz.", -1, 0.1)]},
    "sonido-3": {"que": "Marimba y arpa con cuerdas en pizzicato", "sala": -16, "partes": [
        ("cantus", "marimba", 0, -0.1), ("cantus", "arpa", -5, -0.2), ("altus", "violas pizz.", -5, 0.35), ("tenor", "marimba", -5, -0.3),
        ("bassus", "chelos pizz.", -2, 0.15)]},
    "sonido-4": {"que": "Mezcla de las tres: piano y arpa en la melodía (sostienen más que la marimba), arpa y contrabajo debajo", "sala": -16, "partes": [
        ("cantus", "piano", 0, 0.0), ("cantus", "arpa", -7, -0.2), ("altus", "piano", -5, 0.05), ("tenor", "arpa", -3, -0.3),
        ("bassus", "arpa", -3, 0.1), ("bassus", "contrabajo pizz.", -3, 0.1)]},
}
BANDS = ((0, 60), (60, 150), (150, 500), (500, 2000), (2000, 5000), (5000, 10000), (10000, 20000))


# --- La obra ---------------------------------------------------------------------------------------------------------------------------------

def note_number(name):
    """«F#3» -> 54, con el do central en C4."""
    m = re.fullmatch(r"([A-G])(#?)(-?\d)", name)
    if not m:
        raise ValueError(f"nota ilegible: {name!r}")
    return {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}[m[1]] + bool(m[2]) + 12 * (int(m[3]) + 1)


def read_midi(data):
    """[(nota, inicio, fin)] por pista con notas, en mínimas."""
    if data[:4] != b"MThd":
        raise ValueError("no es un MIDI")
    division, pos, tracks = struct.unpack(">H", data[12:14])[0], 14, []

    while pos < len(data):
        size = struct.unpack(">I", data[pos + 4:pos + 8])[0]
        body, i, tick, status, on, notes = data[pos + 8:pos + 8 + size], 0, 0, 0, {}, []
        pos += 8 + size

        def number(i):
            value = 0
            while True:
                byte = body[i]
                value, i = value << 7 | byte & 127, i + 1
                if byte < 128:
                    return value, i
        while i < len(body):
            delta, i = number(i)
            tick += delta
            if body[i] >= 128:
                status, i = body[i], i + 1
            if status in (0xFF, 0xF0, 0xF7):
                size_, i = number(i + (status == 0xFF))
                i += size_
                continue
            kind, first = status >> 4, body[i]
            i += 1 if kind in (12, 13) else 2
            if kind == 9 and body[i - 1]:
                on[first] = tick
            elif kind in (8, 9) and first in on:
                notes.append((first, on.pop(first) / division / 2, tick / division / 2))
        if notes:
            tracks.append(sorted(notes, key=lambda n: n[1]))
    return tracks


def write_midi(events):
    """MIDI de una pista con (nota, fuerza, inicio, fin) en segundos; un paso es un milisegundo."""
    raw = []
    for note, velocity, start, end in events:
        raw += [(round(start * 1000), 1, note, velocity), (max(round(end * 1000), round(start * 1000) + 1), 0, note, 0)]
    raw.sort()
    out, now = bytearray(b"\x00\xff\x51\x03" + (500000).to_bytes(3, "big")), 0

    def delta(value):
        parts = [value & 127]
        while value := value >> 7:
            parts.append(value & 127 | 128)
        return bytes(reversed(parts))
    for tick, is_on, note, velocity in raw:
        out += delta(tick - now) + bytes((0x90 if is_on else 0x80, note, velocity))
        now = tick
    out += delta(5000) + b"\xff\x2f\x00"
    return b"MThd" + struct.pack(">IHHH", 6, 0, 1, 500) + b"MTrk" + struct.pack(">I", len(out)) + bytes(out)


def excerpt(tracks):
    """Las cuatro voces del estribillo, contadas desde su primer compás."""
    if len(tracks) != len(VOICES):
        raise ValueError(f"la obra tiene {len(VOICES)} voces y el MIDI trae {len(tracks)}")
    voices = {v: [(n, a - FIRST, b - FIRST) for n, a, b in t if FIRST - 1e-6 <= a < LAST] for v, t in zip(VOICES, tracks)}
    for voice, notes in voices.items():
        low, high = RANGES[voice]
        if any(not low <= n <= high for n, _, _ in notes):
            raise ValueError(f"la voz {voice} se sale de su ámbito ({low}-{high}): las muestras no están comprobadas ahí")
    return voices


# --- Cómo se toca ----------------------------------------------------------------------------------------------------------------------------

# Por mínimas del extracto. Sube con la secuencia (ver, oír, tocar, besar), llega a «die» y se recoge en la cadencia.
DYNAMICS = ((0, 56), (4, 64), (8, 76), (10, 88), (13, 74), (16, 78), (19, 80), (22, 66), (24, 54))
TEMPO = ((0, 70), (3, 74), (8, 77), (10, 71), (14, 74), (19, 74), (21.5, 69), (23, 58), (24, 54))
WEIGHT = {"cantus": 6, "altus": -7, "tenor": -4, "bassus": 0}
TAIL = {True: 0.12, False: 0.05}      # segundos que dura cada nota de más, según los acordes vayan desplegados o no


def curve(points, x):
    i = min(max(bisect.bisect_right([p[0] for p in points], x), 1), len(points) - 1)
    (x0, y0), (x1, y1) = points[i - 1], points[i]
    return y0 + (y1 - y0) * min(max((x - x0) / (x1 - x0), 0), 1)


def clock(half, step=1 / 64):
    """Segundos hasta una mínima, siguiendo la curva de tempo."""
    whole = int(half / step)
    seconds = sum(60 / curve(TEMPO, (i + 0.5) * step) * step for i in range(whole))
    return seconds + 60 / curve(TEMPO, half) * (half - whole * step)


def perform(voices, rolled=True, seed=SEED):
    """{voz: [(nota, fuerza, inicio, fin)]} en segundos. `rolled`: acordes desplegados del grave al agudo, como se hace con los dedos."""
    rng, played = random.Random(seed), {}
    together = {}
    for notes in voices.values():
        for _, start, _ in notes:
            together[round(start, 4)] = together.get(round(start, 4), 0) + 1
    for order, voice in enumerate(reversed(VOICES)):      # del bajo al cantus
        drift, last, out, repeats = 0.0, None, [], 0
        for note, start, end in voices[voice]:
            length = end - start
            velocity = curve(DYNAMICS, start) + WEIGHT[voice] + rng.uniform(-2, 2)
            velocity += 5 if length >= 1 and start % 1 < 1e-3 else -5 if length < 0.45 else -2 if start % 1 > 1e-3 else 0
            velocity += (note - last) * 0.6 if last is not None and abs(note - last) <= 7 else 0
            repeats = repeats + 1 if note == last else 0
            velocity -= 4 * (repeats % 2)                 # la nota repetida nunca sale igual
            drift = 0.7 * drift + rng.gauss(0, 0.003)     # deriva lenta: no es un sorteo por nota
            spread = 0.0
            if together[round(start, 4)] >= 3:
                spread = order * 0.016 if rolled else (0 if voice == "cantus" else 0.009)
            begin = clock(start) + 0.15 + spread + drift
            stop = clock(end) + 0.15 + TAIL[rolled] + (RING if end >= LAST - FIRST - 1e-3 else 0)
            out.append((note, int(min(max(velocity, 25), 112)), max(begin, 0.0), max(stop, begin + 0.12)))
            last = note
        played[voice] = damped(out)
    return played


def damped(notes):
    """Una cuerda se apaga al volver a tocarla: la misma nota no se pisa a sí misma. `notes`, en orden de ataque."""
    out = list(notes)
    for i, (note, velocity, begin, stop) in enumerate(out):
        again = next((b for n, _, b, _ in out[i + 1:] if n == note), None)
        out[i] = (note, velocity, begin, min(stop, again - 0.012) if again else stop)
    return out


def playing(spec):
    """Cómo se toca un extracto. Con el piano en la melodía, los acordes no se despliegan."""
    rolled = not any(i == "piano" and v == "cantus" for v, i, *_ in spec["partes"])
    return {"acordes_desplegados": rolled, "cola_de_nota_s": TAIL[rolled]}


def without_unisons(parts, played):
    """Notas por parte. Si dos voces del mismo instrumento tocan a la vez la misma nota, suena una sola vez (no hay dos cuerdas iguales)."""
    taken, result = {}, []
    for voice, instrument, *_ in parts:
        mine = [n for n in played[voice] if not any(n[0] == k and abs(n[2] - b) < 0.08 for k, b in taken.get(instrument, []))]
        taken.setdefault(instrument, []).extend((n[0], n[2]) for n in mine)
        result.append(mine)
    return result


# --- Instrumentos ----------------------------------------------------------------------------------------------------------------------------

def samples(base, name):
    """[(nota real, capa, archivo)] del instrumento."""
    spec = INSTRUMENTS[name]
    folder = Path(base) / "bancos" / spec["banco"] / spec["carpeta"]
    found = []
    for path in sorted(folder.glob("*")) if folder.is_dir() else []:
        m = re.search(spec["patron"], path.name)
        if m and m["capa"] in spec["capas"]:
            found.append((note_number(m["nota"]) + spec["octava"], spec["capas"].index(m["capa"]), path))
    return found


def note_name(number):
    return ("C C# D D# E F F# G G# A A# B".split())[number % 12] + str(number // 12 - 1)


def reach_of_excerpts():
    """{instrumento: notas} que pueden tocarse en los extractos."""
    return {name: {n for e in EXCERPTS.values() for v, i, *_ in e["partes"] if i == name for n in range(RANGES[v][0], RANGES[v][1] + 1)}
            for name in INSTRUMENTS}


def missing(base, head=None, works=None, reach=None, any_layer=False):
    """Lo que falta para poder tocar, en frases. `head(carpeta)` da el commit de un banco.

    `works` (obras con `archivo` y `sha256`) y `reach` ({instrumento: notas}) son, si no se dan, los de los extractos. Con `any_layer` basta
    con que una capa llegue a cada nota (`choose` la toma de ahí)."""
    base, out = Path(base), []
    head = head or (lambda folder: subprocess.run(["git", "-C", folder, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip())
    for work in [WORK] if works is None else works:
        midi = base / work["archivo"]
        if not midi.is_file():
            out.append(f"falta la obra: {midi}")
        elif hashlib.sha256(midi.read_bytes()).hexdigest() != work["sha256"]:
            out.append(f"la obra no es la esperada (cambia su huella): {midi}")
    for key, bank in BANKS.items():
        folder = base / "bancos" / key
        if not folder.is_dir():
            out.append(f"falta el banco {bank['nombre']}: {folder}")
        elif head(str(folder)) != bank["commit"]:
            out.append(f"el banco {bank['nombre']} no está en el commit {bank['commit'][:12]}: {folder}")
    for name, played in (reach_of_excerpts() if reach is None else reach).items():
        spec = INSTRUMENTS[name]
        found = samples(base, name)
        folder = base / "bancos" / spec["banco"] / spec["carpeta"]
        for i, layer in enumerate(spec["capas"]):
            roots = {root for root, at, _ in found if at == i}
            near = {root for root, _, _ in found} if any_layer else roots
            far = [n for n in sorted(played) if not any(abs(root - n) <= spec["lejos"] for root in near)]
            if not roots:
                out.append(f"faltan muestras de «{name}», capa {layer}: {folder}")
            elif far:
                out.append(f"faltan muestras de «{name}», capa {layer}: ninguna a {spec['lejos']} semitono(s) o menos de "
                           f"{', '.join(map(note_name, far))}: {folder}")
    return out


def choose(found, note, layer, reach=None):
    """Dos muestras que se alternan: tomas distintas de la nota más cercana o, si solo hay una, también la nota vecina.

    Con `reach` (semitonos), si la capa pedida no llega a la nota y otra sí, se usa la capa más cercana que llega."""
    if reach is not None:
        near = {at for root, at, _ in found if abs(root - note) <= reach}
        if near:
            layer = min(near, key=lambda at: (abs(at - layer), at))
    pool = sorted((s for s in found if s[1] == layer), key=lambda s: (abs(s[0] - note), s[0], str(s[2])))
    if not pool:
        raise ValueError(f"sin muestras en la capa {layer}")
    same = [s for s in pool if s[0] == pool[0][0]]
    if len(same) >= 2:
        return same[:2]
    return pool[:1] + [s for s in pool[1:2] if abs(s[0] - note) <= 5]


def sfz(name, found, facts, notes, folder, extra="", even=False):
    """SFZ con lo justo para las notas que se tocan. `facts`: {archivo: {cents, rms, cresta, offset}} medido en cada muestra.

    `extra`: opcodes que se añaden a cada región.

    `even`: las tomas que se alternan en una nota y capa salen al mismo nivel rms, la media en dB de lo que daría cada una sin él (con picos muy
    distintos se separan hasta 5 dB). Apagado si no se pide: las piezas aprobadas tienen que seguir sonando igual."""
    spec = INSTRUMENTS[name]
    layers = len(spec["capas"])
    edges = [0] + [round(40 + 60 * i / layers) for i in range(1, layers)] + [128]
    out = [f"<global> amp_veltrack=70 ampeg_start={spec['ataque']} ampeg_attack=0.08 ampeg_release={spec['caida']}"]
    for note in sorted(set(notes)):
        for layer in range(layers):
            picks = choose(found, note, layer, spec["lejos"])
            takes = [facts[str(path)] for _, _, path in picks]
            # Iguala el nivel entre muestras; la fuerza la pone la interpretación.
            volumes = [min(max(-24 - f["rms"] - 0.6 * (f["cresta"] - 13), -20), 45) for f in takes]
            if even:
                mean = sum(f["rms"] + v for f, v in zip(takes, volumes)) / len(takes)
                volumes = [min(max(mean - f["rms"], -20), 45) for f in takes]
            for turn, ((root, _, path), f, level) in enumerate(zip(picks, takes, volumes), 1):
                out.append(f"<region> key={note} pitch_keycenter={root} tune={-round(f['cents'])} volume={level:.1f} offset={f['offset']} "
                           f"lovel={edges[layer]} hivel={edges[layer + 1] - 1} seq_length={len(picks)} seq_position={turn} "
                           f"{extra}sample={os.path.relpath(path, folder)}")
    return "\n".join(out) + "\n"


# --- Dentro de la imagen: numpy, scipy y sfizz_render ----------------------------------------------------------------------------------------

def load(path):
    import numpy as np
    import warnings
    from scipy.io import wavfile
    warnings.simplefilter("ignore", wavfile.WavFileWarning)      # trozos que no son audio
    if str(path).endswith(".flac"):
        raw = Path(os.environ.get("TMPDIR", "/tmp")) / "una.wav"
        # En entero: con -float32 normaliza el pico y se pierde la diferencia entre capas.
        subprocess.run(["sndfile-convert", "-pcm24", str(path), str(raw)], check=True, stdout=subprocess.DEVNULL)
        path = raw
    rate, x = wavfile.read(path)
    x = x / float(2 ** (8 * x.dtype.itemsize - 1)) if x.dtype.kind == "i" else x.astype(float)
    return rate, np.atleast_2d(x.T).T if x.ndim == 1 else x


def measure_sample(path, root, width=None):
    """Desafinación (cents), nivel de los primeros 0,4 s y dónde empieza.

    Con `width`, el nivel y el pico son el de la toma en estéreo tal como la estrecha la mezcla (M² + (width·S)²), no sumada a mono: una toma muy ancha se
    cancela en mono y el nivelado la subiría de más."""
    import numpy as np
    rate, x = load(path)
    mono = x.mean(1)
    top = np.abs(mono).max()
    start = int(np.argmax(np.abs(mono) > top * 0.02))
    offset = max(0, start - int(0.002 * rate))
    body = mono[start:start + int(0.4 * rate)]
    if width is not None:
        wide_all, wide = x, x[start:start + int(0.4 * rate)]
        body = np.hypot((wide[:, 0] + wide[:, -1]) / 2, (wide[:, 0] - wide[:, -1]) / 2 * width)
        top = (np.abs(wide_all[:, 0] + wide_all[:, -1]) / 2 + np.abs(wide_all[:, 0] - wide_all[:, -1]) / 2 * width).max()      # máx |M ± width·S|
    part = mono[start + int(0.04 * rate):start + int(0.64 * rate)]
    size = 2 ** 19
    spectrum = np.abs(np.fft.rfft(part * np.hanning(len(part)), size))
    cents, score = np.arange(-45, 46), 0
    for h in (1, 2, 3):
        bins = np.round(440 * 2 ** ((root - 69 + cents / 100) / 12) * h * size / rate).astype(int)
        score = score + spectrum[np.minimum(bins, len(spectrum) - 1)]
    best = int(cents[int(np.argmax(score))])

    def partial(h):
        at = 440 * 2 ** ((root - 69) / 12) * h * size / rate
        return 20 * np.log10(spectrum[int(at * 0.975):int(at * 1.025) + 1].max() / spectrum.max() + 1e-9)
    # Con la octava mal puesta (ya pasó con el piano) suenan los armónicos impares de la octava de abajo, o faltan los propios.
    if min(partial(0.5), partial(1.5)) > -14 or max(partial(1), partial(3)) < -30:
        raise SystemExit(f"la octava no cuadra con lo que suena: {path} como nota {root}")
    crest = float(20 * np.log10(top / np.sqrt(np.mean(body ** 2))))
    # En el grave pulsado el fundamental sube al principio y el oído sigue a los armónicos: no se corrige más de 25 cents.
    return {"cents": min(max(best, -25), 25), "dudosa": abs(best) > 25, "cresta": crest, "rms": float(20 * np.log10(np.sqrt(np.mean(body ** 2)) + 1e-9)), "offset": offset}


def biquad(kind, f, gain, q):
    """Filtros de Robert Bristow-Johnson."""
    from math import cos, pi, sin, sqrt
    a, w = 10 ** (gain / 40), 2 * pi * f / RATE
    c, al = cos(w), sin(w) / (2 * q)
    if kind == "campana":
        b, d = (1 + al * a, -2 * c, 1 - al * a), (1 + al / a, -2 * c, 1 - al / a)
    else:
        s, r = 1 if kind == "bajos" else -1, 2 * sqrt(a) * al
        b = (a * (a + 1 - s * (a - 1) * c + r), 2 * s * a * (a - 1 - s * (a + 1) * c), a * (a + 1 - s * (a - 1) * c - r))
        d = (a + 1 + s * (a - 1) * c + r, -2 * s * (a - 1 + s * (a + 1) * c), a + 1 + s * (a - 1) * c - r)
    return [[v / d[0] for v in b] + [v / d[0] for v in d]]


def room():
    """Respuesta de una sala pequeña: reflejos tempranos y una cola de 0,9 s que se oscurece. Siempre la misma."""
    import numpy as np
    from scipy.signal import butter, sosfilt
    rng, n = np.random.default_rng(SEED), int(1.4 * RATE)
    t, ir = np.arange(n) / RATE, np.zeros((n, 2))
    for low, high, rt in ((200, 800, 0.95), (800, 2500, 0.85), (2500, 5500, 0.5)):
        ir += sosfilt(butter(2, [low, high], "band", fs=RATE, output="sos"), rng.standard_normal((n, 2)), axis=0) * (10 ** (-3 * t / rt))[:, None]
    ir *= np.clip((t - 0.018) / 0.025, 0, 1)[:, None]
    ir /= np.sqrt((ir ** 2).sum(0))
    for side, times in enumerate(((0.0091, 0.0147, 0.0213, 0.0297), (0.0103, 0.0161, 0.0227, 0.0321))):
        for k, at in enumerate(times):
            ir[int(at * RATE), side] += 0.32 * 0.8 ** k * (-1) ** k
    return sosfilt(butter(2, [180, 6000], "band", fs=RATE, output="sos"), ir, axis=0)


def shares(x, rate):
    """Energía de cada banda, en dB respecto al total."""
    import numpy as np
    power = (np.abs(np.fft.rfft(x, axis=0)) ** 2).sum(1)
    freqs = np.fft.rfftfreq(len(x), 1 / rate)
    return {f"{a}-{b}": round(float(10 * np.log10(power[(freqs >= a) & (freqs < b)].sum() / power.sum() + 1e-12)), 1) for a, b in BANDS}


def floor_db(x):
    """Nivel del tramo más callado de 0,2 s entre la primera nota y el fundido, respecto al total (dB)."""
    import numpy as np
    w = int(0.2 * RATE)
    levels = [np.sqrt(np.mean(x[i:i + w] ** 2)) for i in range(RATE, len(x) - 3 * RATE, w)]
    return round(float(20 * np.log10(min(levels) / np.sqrt(np.mean(x ** 2)))), 1)


def mix_parts(base, work, name, parts, notes_of, hall, room_db, length, facts, used, loose, low=("bassus",), tail_s=1.6, measure_width=None, pad=False, regions=None, levels=None,
              even=False):
    """La mezcla estéreo (pico 0,5) de unas partes: (voz, instrumento, dB, posición), con sus notas en `notes_of`, en el mismo orden.

    `low`: las voces graves, que quedan casi en el centro. `length`: segundos, con un fundido final de `tail_s`.

    `measure_width`: ver `width` en `measure_sample`. `pad`: si las notas acaban antes de `length`, se rellena con silencio (la sala sigue sonando) para
    que el fundido caiga donde se dice y no sobre el final de la mezcla; y cada parte se toca hasta que se apaga su última nota, no hasta que se
    suelta. `facts` no mezcla niveles medidos con anchos distintos.

    `even`: ver `sfz`.

    Por voz: `regions`, opcodes de más para su SFZ; `levels`, [(segundo, dB)] que sube y baja su nivel, en línea recta entre puntos."""
    import numpy as np
    from scipy.signal import butter, fftconvolve, sosfilt
    mix = None
    for n, (part, notes) in enumerate(zip(parts, notes_of)):
        voice, instrument, gain, pan = part
        found = samples(base, instrument)
        keys = {k for k, *_ in notes}
        layers = range(len(INSTRUMENTS[instrument]["capas"]))
        for root, _, path in {s for k in keys for la in layers for s in choose(found, k, la, INSTRUMENTS[instrument]["lejos"])}:
            if str(path) not in facts:
                facts[str(path)] = {**measure_sample(path, root, measure_width), "width": measure_width}
            elif facts[str(path)].get("width") != measure_width:
                raise ValueError(f"la toma ya está medida con otro ancho ({facts[str(path)].get('width')}) y ahora se pide {measure_width}: {path}")
            used.setdefault(instrument, set()).add(str(path.relative_to(base / "bancos")))
        stem = work / f"{name}-{n}"
        stem.with_suffix(".sfz").write_text(sfz(instrument, found, facts, keys, work, (regions or {}).get(voice, ""), even))
        stem.with_suffix(".mid").write_bytes(write_midi(notes))
        subprocess.run(["sfizz_render", "--sfz", f"{stem}.sfz", "--midi", f"{stem}.mid", "--wav", f"{stem}.wav", "-s", str(RATE), "-q", "10",
                        "-p", "128", *([] if pad else ["--use-eot"])], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        _, x = load(f"{stem}.wav")
        if np.abs(x).max() < 1e-4:
            raise SystemExit(f"«{instrument}» ({voice}) no suena en {name}")
        peak_in = float(np.abs(x).max())
        x = sosfilt(butter(2, INSTRUMENTS[instrument]["corte"], "high", fs=RATE, output="sos"), x, axis=0)
        for eq in INSTRUMENTS[instrument]["eq"]:
            x = sosfilt(biquad(*eq), x, axis=0)
        # Estrecha la toma y la coloca: el grave, casi en el centro.
        middle, side = x.mean(1), (x[:, 0] - x[:, 1]) / 2 * (0.35 if voice in low else WIDTH)
        angle = (pan + 1) * np.pi / 4
        x = np.stack([(middle + side) * np.cos(angle), (middle - side) * np.sin(angle)], 1) * 2 ** 0.5 * 10 ** (gain / 20)
        if voice in (levels or {}):
            at, db = zip(*levels[voice])
            x = x * 10 ** (np.interp(np.arange(len(x)) / RATE, at, db) / 20)[:, None]
        loose[f"{name} {voice} {instrument}"] = {"bandas": shares(x, RATE), "pico_de_sfizz": round(20 * np.log10(peak_in), 1),
                                                 "rms": round(float(10 * np.log10(np.mean(x ** 2))), 1), "pico": round(float(20 * np.log10(np.abs(x).max())), 1),
                                                 "pico_en": round(float(np.abs(x).max(1).argmax() / RATE), 2)}
        if mix is None:
            mix = x
        else:
            size = max(len(mix), len(x))
            mix = np.pad(mix, ((0, size - len(mix)), (0, 0))) + np.pad(x, ((0, size - len(x)), (0, 0)))
    if pad:
        mix = np.pad(mix, ((0, max(int(length * RATE) - len(mix), 0)), (0, 0)))
    wet = np.stack([fftconvolve(mix[:, c], hall[:, c])[:len(mix)] for c in (0, 1)], 1)
    wet *= 10 ** (room_db / 20) * np.sqrt(np.mean(mix ** 2) / np.mean(wet ** 2))
    mix = mix + wet
    # Acaba con la caída natural del último acorde y un fundido hasta el silencio.
    mix = mix[:int(length * RATE)]
    ramp = np.ones(len(mix))
    tail = int(tail_s * RATE)
    ramp[-tail:] = np.cos(np.linspace(0, np.pi / 2, tail)) ** 2
    mix = mix * ramp[:, None]
    return mix / np.abs(mix).max() * 0.5


def inside(base, work, references, extracts=None):
    import numpy as np
    from scipy.io import wavfile
    base, work = Path(base), Path(work)
    voices = excerpt(read_midi((base / WORK["archivo"]).read_bytes()))
    facts, report, hall = {}, {"extractos": {}, "referencias": {}, "partes_sueltas": {}}, room()
    for name, spec in chosen(extracts).items():
        played, used = perform(voices, playing(spec)["acordes_desplegados"]), {}
        mix = mix_parts(base, work, name, spec["partes"], without_unisons(spec["partes"], played), hall, spec["sala"],
                        clock(LAST - FIRST) + 0.15 + RING, facts, used, report["partes_sueltas"])
        wavfile.write(work / f"{name}.f32.wav", RATE, mix.astype(np.float32))
        report["extractos"][name] = {"bandas": shares(mix, RATE), "tramo_mas_callado": floor_db(mix), "muestras": {k: sorted(v) for k, v in used.items()}}
    report["dudosas"] = sorted(str(Path(p).relative_to(base / "bancos")) for p, f in facts.items() if f["dudosa"])
    report["afinacion"] = {str(Path(p).relative_to(base / "bancos")): f["cents"] for p, f in sorted(facts.items())}
    for path in references:
        rate, x = load(path)
        report["referencias"][Path(path).name] = shares(x, rate)
    (work / "medidas.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))


# --- En el anfitrión -------------------------------------------------------------------------------------------------------------------------

def loudness(path):
    """LUFS, rango (LU) y pico real (dBTP) con el medidor ebur128 de ffmpeg."""
    text = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128=peak=true:framelog=quiet", "-f", "null", "-"],
                          capture_output=True, text=True, check=True).stderr
    text = text[text.rindex("Summary:"):]
    return {k: float(re.search(p, text)[1]) for k, p in (("lufs", r"I:\s+(-?[\d.]+)"), ("lra", r"LRA:\s+(-?[\d.]+)"), ("pico", r"Peak:\s+(-?[\d.]+)"))}


def seconds_of(path):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                                capture_output=True, text=True, check=True).stdout)


def check_length(seconds, name="el extracto"):
    if seconds > MAX_S:
        raise SystemExit(f"{name} dura {seconds:.1f} s y aquí el máximo son {MAX_S}: una pieza entera pasa por la puerta de direccion.py")


def shared_gain(levels, top=LUFS):
    """La ganancia de cada extracto: todos al mismo LUFS, y más bajo si a alguno no le cabe el pico. Nunca se limita."""
    target = min([top] + [m["lufs"] + PEAK - 0.2 - m["pico"] for m in levels.values()])
    return target, {name: target - m["lufs"] for name, m in levels.items()}


def repo_of(folder):
    """El directorio de git que comparten un repo y sus worktrees, o None."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}      # dentro de un gancho, GIT_DIR manda sobre -C
    done = subprocess.run(["git", "-C", str(folder), "rev-parse", "--git-common-dir"], capture_output=True, text=True, env=env)
    return (Path(folder) / done.stdout.strip()).resolve() if done.returncode == 0 else None


def check_outside_repo(out):
    out, ours = Path(out).resolve(), repo_of(REPO)
    if ours and any(repo_of(folder) == ours for folder in (out, *out.parents) if folder.is_dir()):
        raise SystemExit(f"--salida está dentro del repo ({out}): el repo es público y el audio no entra en git. Elige una carpeta de fuera.")


def only_ours(out, redo, ours, what, full="ya hay una prueba: para sustituirla"):
    """`--salida` se sustituye entera: fuera del repo y, mirando el árbol entero, solo con lo de `ours` (rutas desde `out`).

    `what`: de quién es lo que puede haber. `full`: lo que se dice si ya hay algo y no se pidió `--rehacer`."""
    check_outside_repo(out)
    out = Path(out).resolve()
    if not out.exists():
        return
    if not out.is_dir():
        raise SystemExit(f"{out} no es una carpeta: elige otra en --salida")
    there = {str(p.relative_to(out)) for p in out.rglob("*")}
    if there - ours:
        raise SystemExit(f"en {out} hay cosas que no son de {what} ({', '.join(sorted(there - ours))}): elige otra carpeta en --salida")
    if there and not redo:
        raise SystemExit(f"en {out} {full}, --rehacer")


def chosen(extracts=None):
    """Los extractos pedidos, en su orden; sin pedir ninguno, todos."""
    return {name: spec for name, spec in EXCERPTS.items() if extracts is None or name in extracts}


@contextlib.contextmanager
def temporary(folder, prefix):
    """Una carpeta nueva dentro de `folder`, que se borra al salir."""
    path = Path(tempfile.mkdtemp(dir=folder, prefix=prefix))
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)


@contextlib.contextmanager
def output_folder(out):
    """`out`, creada si falta. Si lo de dentro falla y la creó esta ejecución, se quita: `--salida` queda como estaba."""
    fresh = not out.exists()
    out.mkdir(parents=True, exist_ok=True)
    try:
        yield out
    except BaseException:
        if fresh:
            with contextlib.suppress(OSError):
                out.rmdir()
        raise


def check_unasked(out, names):
    """Con solo algunos extractos, los otros que ya hubiera en `out` se quedarían sin ficha y quizá a otro volumen."""
    others = [f"{name}{suffix}" for name in EXCERPTS if name not in names for suffix in (".wav", ".mp3") if (out / f"{name}{suffix}").exists()]
    if others:
        raise SystemExit(f"en --salida hay extractos que no se piden ({', '.join(others)}) y la ficha nueva no los llevaría: elige otra carpeta o hazlos todos")


def reference_files(references):
    """Las referencias como rutas absolutas; para si falta alguna o dos comparten nombre, que es su clave en `fuentes.json`."""
    paths = [Path(r).resolve() for r in references]
    absent = [str(p) for p in paths if not p.is_file()]
    if absent:
        raise SystemExit("alguna referencia no existe: " + ", ".join(absent))
    names = [p.name for p in paths]
    twice = sorted({n for n in names if names.count(n) > 1})
    if twice:
        raise SystemExit(f"hay dos referencias con el mismo nombre ({', '.join(twice)}): en `fuentes.json` una taparía a la otra; renombra una")
    return paths


def to_wav(source, target):
    """La referencia en WAV: dentro de la imagen solo hay scipy, que no lee otra cosa."""
    try:
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(source), "-map", "0:a:0", "-c:a", "pcm_f32le", str(target)], check=True)
    except subprocess.CalledProcessError:
        raise SystemExit(f"no se puede leer como audio la referencia {source}") from None


def make(base, out, references, extracts=None):
    check_length(clock(LAST - FIRST) + 0.15 + RING)
    check_outside_repo(out)
    names = chosen(extracts)
    check_unasked(Path(out), names)
    sources = reference_files(references)
    problems = missing(base)
    if problems:
        raise SystemExit("No se puede tocar; instálalo como dice motor/muestreado.md:\n- " + "\n- ".join(problems))
    base, out = Path(base).resolve(), Path(out).resolve()
    (base / "trabajo").mkdir(parents=True, exist_ok=True)
    # Cada uno con su carpeta: en `trabajo/` hay cosas de otros scripts, y a `out` solo se pasa lo que salió entero. `new` va dentro de `out`: así está
    # en el mismo disco y vale también la raíz de un montaje, donde no se puede escribir en la carpeta de encima.
    with temporary(base / "trabajo", "sonido-") as work, output_folder(out), temporary(out, ".nuevas-") as new:
        wavs = [work / f"referencia-{i}.wav" for i in range(len(sources))]
        for source, wav in zip(sources, wavs):
            to_wav(source, wav)
        order = ["podman", "run", "--rm", "--network", "none", "-v", f"{base}:{base}:ro", "-v", f"{work}:{work}", "-v", f"{Path(__file__).resolve()}:/sonido.py:ro"]
        subprocess.run([*order, IMAGE, "python3", "-I", "/sonido.py", "dentro", "--base", str(base), "--trabajo", str(work),
                        "--referencias", *map(str, wavs), "--extractos", *names], check=True)
        report = json.loads((work / "medidas.json").read_text())
        report["referencias"] = {source.name: report["referencias"][wav.name] for source, wav in zip(sources, wavs)}
        levels = {name: loudness(work / f"{name}.f32.wav") for name in names}
        target, gains = shared_gain(levels)
        card = {"que_es": "Prueba de sonido con la misma obra. No es una entrega ni una dirección. Nadie la ha oído todavía: las cifras son hechos, no calidad.",
                "obra": {**WORK, "extracto": "estribillo entero, cuatro voces, sin cambiar ninguna nota; los unísonos del mismo instrumento suenan una vez"},
                "cadena": {"interprete": "sfizz_render 1.2.3", "interpretacion": f"dinámica y tempo por frase, semilla {SEED}; acordes y cola de nota, en cada extracto",
                           "por_instrumento": {n: {k: s[k] for k in ("corte", "eq", "ataque", "caida")} for n, s in INSTRUMENTS.items()},
                           "ataque": "% del nivel al empezar cada nota; llega al 100 en 80 ms",
                           "sala": "una sola, por convolución, cola de 0,9 s", "limitador": "no hay; reducción 0 dB", "objetivo_lufs": round(target, 1)},
                "bancos": BANKS, "extractos": {}, "bandas_referencias": report["referencias"], "afinacion_corregida_solo_25_cents": report["dudosas"]}
        for name, spec in names.items():
            wav, mp3 = new / f"{name}.wav", new / f"{name}.mp3"
            quiet = ["ffmpeg", "-v", "error", "-y", "-i"]
            subprocess.run([*quiet, str(work / f"{name}.f32.wav"), "-af", f"volume={gains[name]:.3f}dB:precision=double", "-ar", str(RATE), "-c:a", "pcm_s24le",
                            str(wav)], check=True)
            subprocess.run([*quiet, str(wav), "-c:a", "libmp3lame", "-b:a", "320k", str(mp3)], check=True)
            seconds, final = seconds_of(wav), loudness(wav)
            check_length(seconds, name)
            if final["pico"] > PEAK or abs(final["lufs"] - target) > 0.3:
                raise SystemExit(f"{name}: {final} fuera de {target:.1f} LUFS ±0,3 y {PEAK} dBTP")
            card["extractos"][name] = {"que": spec["que"], "partes": [dict(zip(("voz", "instrumento", "db", "posicion"), p)) for p in spec["partes"]], **playing(spec),
                                       "segundos": round(seconds, 2), **final, "pico_mp3": loudness(mp3)["pico"], "reduccion_limitador_db": 0,
                                       **report["extractos"][name], "sha256": hashlib.sha256(wav.read_bytes()).hexdigest()}
        (new / "fuentes.json").write_text(json.dumps(card, ensure_ascii=False, indent=1) + "\n")
        for file in [f"{name}{suffix}" for name in names for suffix in (".wav", ".mp3")] + ["fuentes.json"]:      # la ficha, la última
            os.replace(new / file, out / file)
    return card


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("orden", choices=("comprobar", "hacer", "dentro"))
    parser.add_argument("--base", default=str(BASE))
    parser.add_argument("--salida")
    parser.add_argument("--trabajo")
    parser.add_argument("--referencias", nargs="*", default=[], help="audios con los que comparar la energía por bandas")
    parser.add_argument("--extractos", nargs="+", choices=tuple(EXCERPTS), help="solo estos; sin él, todos")
    args = parser.parse_args(argv)
    if args.orden == "dentro":
        inside(args.base, args.trabajo, args.referencias, args.extractos)
        return 0
    if args.orden == "comprobar":
        problems = missing(args.base)
        print("\n".join(problems) or "Está todo: la obra, los bancos y sus muestras.")
        return 1 if problems else 0
    if not args.salida:
        parser.error("hacer necesita --salida")
    for name, data in make(args.base, args.salida, args.referencias, args.extractos)["extractos"].items():
        print(f"{name}: {data['segundos']} s, {data['lufs']} LUFS, {data['pico']} dBTP, {data['lra']} LU, {data['bandas']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
