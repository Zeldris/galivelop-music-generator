#!/usr/bin/env python3
"""Tres muestras de dirección (GVMG-5, Q-16) con instrumentos grabados, sobre el vídeo.

  python3 arreglos.py comprobar [--base <carpeta>]
  python3 arreglos.py hacer --salida <carpeta> --video <mp4> [--base <carpeta>]

No es una entrega ni una elección: la Dirección la elige la persona tras la Escucha. No se añaden ni se cambian notas (salvo doblar el bajo a la
octava): aquí se decide el pasaje, quién toca cada voz y cómo. `--salida` va fuera del repo. Los instrumentos, la sala y la mezcla son los de
`sonido.py`; el plan, `docs/tasks/P-ghffwg.md`.
"""
import argparse
import hashlib
import json
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))     # dentro de la imagen se corre con -I
import sonido  # noqa: E402

LENGTH = 44.8             # segundos de cada muestra: el final nominal es 42,4 s («DETRÁS.»)
FADE = (42.6, 44.0)       # la cola suena sola y se apaga aquí; después, silencio
HOLD = 44.1               # las notas finales se sueltan aquí, pasado el fundido: soltarlas dentro cortaba la cola
EPS = 1e-6
THIRD = 1 / 3
LUFS = -20.0              # el volumen de las tres; más bajo solo si a alguna no le caben los picos
LAST_CHORD = 124          # negra del primer tiempo del compás 32 de Rameau: ahí acaba, en el acorde de si bemol
RAMEAU_END = 126          # fin de ese primer tiempo (compás de 2/2): lo que sigue es la bajada hacia la vuelta del tema y no se toca
# La frase que exige motor/muestreado.md para publicar algo con el piano.
CREDIT = ("Salamander Grand Piano, Alexander Holm, CC BY 3.0 (https://creativecommons.org/licenses/by/3.0/), "
          "modificado: ecualizado y mezclado")

# --- Las obras -------------------------------------------------------------------------------------------------------------------------------

# Primera voz del canon cancrizante, copiada de la partitura. Duración en corcheas (sin ella, 1), «~» es ligadura, «r» silencio; sin marca, C4-B4.
CANON = """c/4 es/4|g/4 as_/4|b,/4 r/2 g/2~|g/2 fis/4 f/2~|f/2 e/4 es/2~|es/2 d/2 des/2 c/2|b,/2 g,/2 c/2 f/2|es/4 d/4|c/4 es/4
g f g c' g es d es|f g a b c' es f g|as_ d es f g f es d|es f g as_ bes as_ g f|g as_ bes c' des' bes as_ g|a b c' d' es' c' b a|b c' d' es' f' d' g d'
c' d' es' f' es' d' c' b|c'/2 g/2 es/2 c/2"""
PITCH = {"c": 0, "des": 1, "d": 2, "es": 3, "e": 4, "f": 5, "fis": 6, "g": 7, "as_": 8, "a": 9, "bes": 10, "b": 11}
CENTRE, CANON_END = 72, 144        # corcheas: el compás 10 y el final

WORKS = {
    "muestra-5": {"obra": "Ofrenda musical, BWV 1079: canon cancrizante", "autor": "Johann Sebastian Bach (1685-1750)", "año": 1747,
                  "edicion": "notas copiadas a mano de la página 8; esa edición moderna no declara licencia y solo se toman las notas de Bach",
                  "url": "https://archive.org/details/imslp-opfer-bwv-1079-bach-johann-sebastian", "licencia": "obra en dominio público",
                  "sha256": "bc9053cea589b046fcc8b6ac61a685b0b63da310b860d109a70476e9c0dacbd0"},
    "muestra-6": {"obra": "Les Sauvages, compases 1-31 y el primer tiempo del 32", "autor": "Jean-Philippe Rameau (1683-1764)", "año": 1728,
                  "edicion": "Mutopia-2013/02/21-407, sobre Durand 1895", "licencia": "dominio público",
                  "url": "https://www.mutopiaproject.org/ftp/RameauJP/sauvages/", "archivo": "obra/LesSauvages.mid",
                  "sha256": "2e68b87d0bc57e72baf8681f86f42b72bc16c66b7752851b236d434d65e13157"},
    "muestra-7": {"obra": "Von fremden Ländern und Menschen, op. 15 n.º 1, sin repeticiones", "autor": "Robert Schumann (1810-1856)", "año": 1838,
                  "edicion": "Mutopia-2006/01/01-354, sobre «Leichte Stücke», 1900", "licencia": "dominio público",
                  "url": "https://www.mutopiaproject.org/ftp/SchumannR/O15/SchumannOp15No01/", "archivo": "obra/SchumannOp15No01.mid",
                  "sha256": "e58e708afe8b31c634a0e9f3354a4ed94670e929d82926f7ff49dea3ebe146c2"},
}
MIDIS = [w for w in WORKS.values() if "archivo" in w]
# Lo que se puede tocar: la muestra más grave y la más aguda de cada instrumento (medido el 2026-12-24) y, en el contrabajo, los 2 semitonos que
# `sonido.INSTRUMENTS` deja estirar por arriba.
SPAN = {"piano": (24, 93), "arpa": (28, 101), "contrabajo pizz.": (28, 61)}


def canon_line(text=CANON):
    """[(nota, inicio, duración)] en corcheas, con cada ligadura como una sola nota."""
    line, at, tied = [], 0, False
    for i, bar in enumerate(text.replace("\n", "|").split("|"), 1):
        start = at
        for token in bar.split():
            tie = token.endswith("~")
            name, _, length = token.rstrip("~").partition("/")
            length = int(length or 1)
            if name != "r":
                bare = name.rstrip("',")
                note = 60 + PITCH[bare] + 12 * (name.count("'") - name.count(","))
                if tied:
                    if line[-1][0] != note:
                        raise ValueError(f"ligadura entre notas distintas en el compás {i}")
                    line[-1] = (note, line[-1][1], line[-1][2] + length)
                else:
                    line.append((note, at, length))
            tied = tie
            at += length
        if at - start != 8:
            raise ValueError(f"el compás {i} del canon no suma 8 corcheas")
    return line


def mirrored(line, total=CANON_END):
    """La misma línea leída del final al principio."""
    return sorted(((n, total - a - d, d) for n, a, d in line), key=lambda x: x[1])


def canon_voices():
    first = canon_line()
    second = mirrored(first)
    # El contrabajo dobla el tema una octava abajo: está en la primera voz hasta el centro y, al revés, en la segunda desde él.
    bass = [(n - 12, a, d) for n, a, d in first if a < CENTRE] + [(n - 12, a, d) for n, a, d in second if a >= CENTRE]
    return {"voz1": first, "voz2": second, "bajo": bass}, {}


def quarters(tracks, end):
    """Las pistas de `sonido.read_midi` (en blancas) a (nota, inicio, duración) en negras, hasta `end`."""
    if len(tracks) != 2:
        raise ValueError(f"se esperan 2 pistas y el MIDI trae {len(tracks)}")
    return [sorted(((n, a * 2, (b - a) * 2) for n, a, b in t if a * 2 < end - EPS), key=lambda x: (x[1], x[0])) for t in tracks]


def top_line(notes):
    """La línea de arriba: las notas que no empiezan mientras suena (o empieza) otra más aguda."""
    return [(n, a, d) for n, a, d in notes if not any(m > n and b <= a + EPS < b + e - EPS for m, b, e in notes)]


def bass_octave(note):
    low, high = SPAN["contrabajo pizz."]
    while note < low:
        note += 12
    while note > high:
        note -= 12
    return note


def bottom_line(notes):
    """La línea de abajo: las notas que no empiezan mientras suena (o empieza) otra más grave."""
    return [(n, a, d) for n, a, d in notes if not any(m < n and b <= a + EPS < b + e - EPS for m, b, e in notes)]


def rameau_voices(tracks):
    right, left = quarters(tracks, RAMEAU_END)
    # El acorde final se deja sonar: lo que empieza en él dura hasta el final.
    right, left = ([(n, a, RAMEAU_END - a if a >= LAST_CHORD - EPS else d) for n, a, d in hand] for hand in (right, left))
    lowest = {}
    for n, a, d in bottom_line(left):
        key = round(a, 3)
        if key not in lowest or n < lowest[key][0]:
            lowest[key] = (n, a, d)
    wanted = [x for _, x in sorted(lowest.items()) if x[2] >= 1 - 0.01]
    bass = [(bass_octave(n), a, d) for n, a, d in wanted]
    moved = sum(x[0] != y[0] for x, y in zip(wanted, bass))
    return {"derecha": right, "doble": top_line(right), "izquierda": left, "bajo": bass}, {"contrabajo_notas_cambiadas_de_octava": moved}


def schumann_split(tracks):
    """Separa melodía, segunda voz de los acordes, tresillos (y voces tenidas) y bajo, sin perder ni repetir ninguna nota.

    El MIDI trae la melodía y la tercera nota de cada tresillo en la pista de arriba; las otras dos y el bajo, en la de abajo."""
    upper, lower = quarters(tracks, 44)

    def triplet(x):
        return abs(x[2] - THIRD) < 0.02

    def on_grid(x):
        return abs(x[1] * 4 - round(x[1] * 4)) < 0.02
    parts = {"melodia": [], "segunda": [], "interior": [x for x in upper if triplet(x)], "bajo": []}
    for x in upper:
        if not triplet(x):
            higher = any(y[0] > x[0] and abs(y[1] - x[1]) < 0.02 and not triplet(y) for y in upper)
            parts["segunda" if higher else "melodia"].append(x)
    for x in lower:
        bass = not triplet(x) and on_grid(x) and not any(y[0] < x[0] and abs(y[1] - x[1]) < 0.02 and not triplet(y) for y in lower)
        parts["bajo" if bass else "interior"].append(x)
    parts["interior"].sort(key=lambda x: (x[1], x[0]))
    if sum(map(len, parts.values())) != len(upper) + len(lower):
        raise ValueError("al separar las voces se ha perdido o repetido alguna nota")
    return parts


def schumann_voices(tracks):
    parts = schumann_split(tracks)
    moved = sum(bass_octave(n) != n for n, _, _ in parts["bajo"])
    parts["contrabajo"] = [(bass_octave(n), a, d) for n, a, d in parts["bajo"]]
    return parts, {"contrabajo_notas_cambiadas_de_octava": moved}


# --- Cómo se toca ----------------------------------------------------------------------------------------------------------------------------

# Por pieza, en su unidad (`por_negra` unidades son una negra). `anclas`: (posición, segundos) exactos. `forma`: tempo relativo dentro de cada tramo.
# `fuerza`: la frase. `partes`: (voz, instrumento, dB, posición). `peso`: lo que sube o baja cada voz. `marcas`: comienzos que se comprueban.
PIECES = {
    "muestra-5": {
        "que": "El espejo: piano (primera voz), arpa (la misma al revés) y contrabajo (el tema, una octava abajo)",
        "voces": canon_voices, "por_negra": 2, "compas": 8, "sala": -16,
        "anclas": ((0, 0.0), (CENTRE, 21.2), (CANON_END, 42.4)), "marcas": (CENTRE,),
        "forma": ((0, 1.0), (64, 1.0), (72, 0.9), (80, 1.0), (132, 1.0), (144, 0.8)),
        "fuerza": ((0, 60), (16, 66), (36, 74), (56, 70), (72, 60), (88, 70), (108, 77), (128, 70), (144, 58)),
        "partes": (("voz1", "piano", 0.0, -0.3), ("voz2", "arpa", 0, 0.3), ("bajo", "contrabajo pizz.", -4, 0.0)),
        "peso": {"voz1": 3, "voz2": 3, "bajo": -5},
    },
    "muestra-6": {
        "que": "Danza: el arpa manda, el piano dobla en bajo la línea de arriba y el contrabajo las notas largas del bajo",
        "voces": rameau_voices, "por_negra": 1, "compas": 4, "sala": -16,
        "anclas": ((0, 0.0), (64, 21.2), (LAST_CHORD, 42.4), (RAMEAU_END, 43.3)), "marcas": (64, LAST_CHORD),
        "forma": ((0, 1.0), (60, 1.0), (64, 0.9), (66, 1.0), (118, 1.0), (124, 0.78), (126, 0.7)),
        "fuerza": ((0, 70), (16, 78), (28, 70), (32, 74), (48, 82), (62, 68), (64, 70), (80, 80), (96, 84), (112, 70), (120, 80), (124, 72), (126, 68)),
        "partes": (("derecha", "arpa", 0, -0.15), ("doble", "piano", -10, 0.2), ("izquierda", "arpa", -4, 0.1), ("bajo", "contrabajo pizz.", -3, 0.05)),
        "peso": {"derecha": 4, "doble": 0, "izquierda": -6, "bajo": -3},
    },
    "muestra-7": {
        "que": "Cercana: el piano canta, el arpa hace los tresillos y el bajo va en arpa suave y contrabajo",
        "voces": schumann_voices, "por_negra": 1, "compas": 2, "sala": -16,
        # A empieza en 0, B (la negra 16) hacia los 14,4 s y la vuelta del tema (la 28) en 28,2 s.
        "anclas": ((0, 0.0), (16, 14.4), (28, 28.2), (44, 42.4)), "marcas": (16, 28),
        "forma": ((0, 1.0), (6, 1.04), (13, 1.0), (16, 0.93), (17, 1.04), (22, 1.0), (24, 0.86), (26.75, 0.7), (27, 0.42), (27.75, 0.62), (28, 0.93),
                  (30, 1.03), (39, 1.0), (42, 0.84), (44, 0.72)),
        "fuerza": ((0, 52), (5, 62), (8, 54), (13, 62), (16, 54), (20, 60), (24, 52), (27, 44), (28, 52), (33, 64), (36, 56), (40, 52), (44, 40)),
        "partes": (("melodia", "piano", 2.6, 0.05), ("segunda", "piano", -0.4, 0.0), ("interior", "arpa", -5, -0.3), ("bajo", "arpa", -5, 0.15),
                   ("contrabajo", "contrabajo pizz.", -3, 0.1)),
        "peso": {"melodia": 12, "segunda": -4, "interior": -14, "bajo": -6, "contrabajo": -4},
    },
}


def tempo_clock(anchors, shape, step=1 / 64):
    """Función posición -> segundos: en cada tramo entre anclas sigue `shape` y acaba exactamente en la siguiente."""
    segments = []
    for (a, ta), (b, tb) in zip(anchors, anchors[1:]):
        total = [0.0]
        for i in range(round((b - a) / step)):
            total.append(total[-1] + 1 / sonido.curve(shape, a + (i + 0.5) * step))
        segments.append((a, b, ta, tb, total))

    def clock(position):
        a, b, ta, tb, total = next((s for s in segments if position <= s[1]), segments[-1])
        k = min(max((position - a) / step, 0), len(total) - 1)
        i = min(int(k), len(total) - 2)
        return ta + (tb - ta) * (total[i] + (total[i + 1] - total[i]) * (k - i)) / total[-1]
    return clock


def accent(name, position):
    """El compás: el primer tiempo pesa más y lo que cae entre pulsos, menos."""
    if name == "muestra-5":
        beat = position % 8
        return 5 if beat == 0 else 2 if beat == 4 else -3 if beat % 2 else 0
    if name == "muestra-6":
        beat = position % 4
        return 7 if beat < EPS else 2 if abs(beat - 2) < EPS else -7 if abs(beat % 1) > EPS else 0
    return 4 if position % 2 < EPS else 0 if abs(position % 1) < EPS else -2


def perform(name, voices, seed=sonido.SEED):
    """{voz: [(nota, fuerza, inicio, fin)]} en segundos."""
    piece = PIECES[name]
    clock = tempo_clock(piece["anclas"], piece["forma"])
    end, fixed = piece["anclas"][-1][0], [a for a, _ in piece["anclas"]]
    rng, drift, shared = random.Random(seed), 0.0, {}
    # La deriva es de la pieza, no de cada voz: lo que se toca a la vez suena junto.
    for position in sorted({round(a, 3) for notes in voices.values() for _, a, _ in notes}):
        drift = 0.7 * drift + rng.gauss(0, 0.004)
        shared[position] = 0.0 if any(abs(position - a) < 0.01 for a in fixed) else drift
    played = {}
    for index, (voice, notes) in enumerate(voices.items()):
        rng = random.Random(seed * 31 + index)
        out, last, repeats = [], None, 0
        for note, start, length in sorted(notes, key=lambda x: (x[1], x[0])):
            velocity = sonido.curve(piece["fuerza"], start) + piece["peso"][voice] + accent(name, start)
            spread = 4 if name == "muestra-6" and length < 0.99 else 2
            velocity += rng.uniform(-spread, spread)
            velocity += (note - last) * 0.5 if last is not None and abs(note - last) <= 7 and voice != "interior" else 0
            repeats = repeats + 1 if note == last else 0
            velocity -= 3 * (repeats % 2)
            jitter = shared[round(start, 3)]
            if jitter:
                jitter += rng.gauss(0, 0.0015)
            begin = max(clock(start) + jitter, 0.0)
            ring = {"arpa": 0.25, "piano": 0.06, "contrabajo pizz.": 0.1}[next(p[1] for p in piece["partes"] if p[0] == voice)]
            stop = HOLD if start + length >= end - 0.01 else clock(start + length) + ring
            out.append((note, int(min(max(velocity, 22), 110)), begin, max(stop, begin + 0.12)))
            last = note
        played[voice] = sonido.damped(out)
    return played


def load_pieces(base):
    """{muestra: (voces, datos)}. El canon va escrito aquí; las otras dos salen de su MIDI."""
    pieces = {}
    for name, piece in PIECES.items():
        work = WORKS[name]
        if "archivo" in work:
            pieces[name] = piece["voces"](sonido.read_midi((Path(base) / work["archivo"]).read_bytes()))
        else:
            pieces[name] = piece["voces"]()
    return pieces


def reach_of(pieces):
    """{instrumento: notas} que se van a tocar."""
    reach = {}
    for name, (voices, _) in pieces.items():
        for voice, instrument, *_ in PIECES[name]["partes"]:
            reach.setdefault(instrument, set()).update(n for n, _, _ in voices[voice])
    return reach


def problems(base):
    found = sonido.missing(base, works=MIDIS, reach={})
    return found or sonido.missing(base, works=MIDIS, reach=reach_of(load_pieces(base)), any_layer=True)


def tempo_map(name):
    piece = PIECES[name]
    clock, bar, per_quarter = tempo_clock(piece["anclas"], piece["forma"]), piece["compas"], piece["por_negra"]
    return [{"compas": at // bar + 1, "s": round(clock(at), 3), "negras_por_minuto": round(60 * bar / per_quarter / (clock(at + bar) - clock(at)), 1)}
            for at in range(0, piece["anclas"][-1][0] - bar + 1, bar)]


# --- Dentro de la imagen ---------------------------------------------------------------------------------------------------------------------

def onset_near(mix, at, window=0.12):
    """Segundos del ataque más fuerte cerca de `at`: donde más sube la energía de las diferencias (10 ms a cada lado)."""
    import numpy as np
    power = (np.diff(mix.mean(1)) ** 2).cumsum()
    size, hop = int(0.01 * sonido.RATE), int(0.001 * sonido.RATE)
    around = range(max(int((at - window) * sonido.RATE), size), int((at + window) * sonido.RATE), hop)
    rise = [(power[i + size] - power[i] + 1e-12) / (power[i] - power[i - size] + 1e-12) for i in around]
    return around[int(np.argmax(rise))] / sonido.RATE


def inside(base, work):
    import numpy as np
    from scipy.io import wavfile
    base, work = Path(base), Path(work)
    pieces = load_pieces(base)
    facts, report, hall = {}, {"muestras": {}, "partes_sueltas": {}}, sonido.room()
    for name, (voices, notes_about) in pieces.items():
        piece, used = PIECES[name], {}
        played = perform(name, voices)
        parts = piece["partes"]
        heard = sonido.without_unisons(parts, played)
        mix = sonido.mix_parts(base, work, name, parts, heard, hall, piece["sala"], FADE[1], facts, used, report["partes_sueltas"],
                               low=("bajo", "contrabajo"), tail_s=FADE[1] - FADE[0],
                               measure_width=sonido.WIDTH, pad=True)
        size = int(LENGTH * sonido.RATE)
        mix = np.pad(mix, ((0, size - len(mix)), (0, 0)))
        wavfile.write(work / f"{name}.f32.wav", sonido.RATE, mix.astype(np.float32))
        clock = tempo_clock(piece["anclas"], piece["forma"])
        marks = {}
        for position in piece["marcas"]:
            at = clock(position)
            onsets = [begin for notes in heard for _, _, begin, _ in notes if abs(begin - at) < 0.02]
            marks[str(position)] = {"s_previsto": round(at, 3), "s_en_los_eventos": round(min(onsets), 3) if onsets else None,
                                    "s_medido_en_el_audio": round(onset_near(mix, at), 3)}
        report["muestras"][name] = {"bandas": sonido.shares(mix, sonido.RATE), "marcas": marks, **notes_about,
                                    "notas": {p[0] + " (" + p[1] + ")": len(n) for p, n in zip(parts, heard)},
                                    "muestras": {k: sorted(v) for k, v in used.items()}}
    report["dudosas"] = sorted(str(Path(p).relative_to(base / "bancos")) for p, f in facts.items() if f["dudosa"])
    (work / "medidas.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))


# --- En el anfitrión -------------------------------------------------------------------------------------------------------------------------

def check_video(video):
    video = Path(video).resolve()
    if not video.is_file():
        raise SystemExit(f"falta el vídeo: {video}")
    seconds = sonido.seconds_of(video)
    if seconds < LENGTH:
        raise SystemExit(f"el vídeo dura {seconds:.1f} s y la muestra necesita {LENGTH}: {video}")
    return video


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, args)], check=True)


def make(base, out, video):
    video = check_video(video)
    sonido.check_length(LENGTH, "la muestra")
    sonido.check_outside_repo(out)
    found = problems(base)
    if found:
        raise SystemExit("No se puede tocar; instálalo como dice motor/muestreado.md:\n- " + "\n- ".join(found))
    base, out = Path(base).resolve(), Path(out).resolve()
    work = base / "trabajo" / "direcciones"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    here = Path(__file__).resolve().parent
    subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{base}:{base}:ro", "-v", f"{work}:{work}",
                    "-v", f"{here / 'sonido.py'}:/sonido.py:ro", "-v", f"{here / 'arreglos.py'}:/arreglos.py:ro",
                    sonido.IMAGE, "python3", "-I", "/arreglos.py", "dentro", "--base", str(base), "--trabajo", str(work)], check=True)
    report = json.loads((work / "medidas.json").read_text())
    levels = {name: sonido.loudness(work / f"{name}.f32.wav") for name in PIECES}
    target, gains = sonido.shared_gain(levels, LUFS)
    card = {"creditos": CREDIT,
            "que_es": "Tres muestras de dirección. No son entregas y nadie las ha oído todavía: las cifras son hechos, no calidad.",
            "video": {"archivo": video.name, "segundos_usados": LENGTH, "sonido_del_video": "quitado"},
            "cadena": {"interprete": "sfizz_render 1.2.3", "semilla": sonido.SEED, "limitador": "no hay; reducción 0 dB",
                       "objetivo_lufs": round(target, 1), "fundido_s": FADE,
                       "por_instrumento": {n: {k: sonido.INSTRUMENTS[n][k] for k in ("banco", "corte", "eq", "ataque", "caida")} for n in SPAN}},
            "bancos": sonido.BANKS, "muestras": {}, "afinacion_corregida_solo_25_cents": report["dudosas"]}
    # Todo se escribe aparte y se mueve al final: si una falla, en `out` sigue lo de antes, con su fuentes.json.
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out, prefix=".nuevas-") as folder:
        new = Path(folder)
        for name, piece in PIECES.items():
            wav, mp3, mp4 = (new / f"{name}.{kind}" for kind in ("wav", "mp3", "mp4"))
            ffmpeg("-i", work / f"{name}.f32.wav", "-af", f"volume={gains[name]:.3f}dB:precision=double", "-ar", sonido.RATE, "-c:a", "pcm_s24le", wav)
            ffmpeg("-i", wav, "-c:a", "libmp3lame", "-b:a", "320k", mp3)
            # La imagen se vuelve a codificar para cortarla en el fotograma justo (copiada, sobran o faltan); el sonido del vídeo no entra.
            ffmpeg("-i", video, "-i", wav, "-map", "0:v:0", "-map", "1:a:0", "-c:v", "libx264", "-crf", 18, "-pix_fmt", "yuv420p", "-c:a", "aac",
                   "-b:a", "256k", "-t", LENGTH, mp4)
            seconds, final = sonido.seconds_of(wav), sonido.loudness(wav)
            sonido.check_length(seconds, name)
            if final["pico"] > sonido.PEAK or abs(final["lufs"] - target) > 0.3:
                raise SystemExit(f"{name}: {final} fuera de {target:.1f} LUFS ±0,3 y {sonido.PEAK} dBTP")
            card["muestras"][name] = {
                "que": piece["que"], "fuente": WORKS[name],
                "partes": [dict(zip(("voz", "instrumento", "db", "posicion"), p)) for p in piece["partes"]],
                "tempo": tempo_map(name), "segundos": round(seconds, 3), **final, "pico_mp3": sonido.loudness(mp3)["pico"],
                "pico_mp4": sonido.loudness(mp4)["pico"], "reduccion_limitador_db": 0, **report["muestras"][name],
                "sha256": hashlib.sha256(wav.read_bytes()).hexdigest()}
        (new / "fuentes.json").write_text(json.dumps(card, ensure_ascii=False, indent=1) + "\n")
        for path in sorted(new.iterdir(), key=lambda p: p.name == "fuentes.json"):
            path.replace(out / path.name)
    return card


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("orden", choices=("comprobar", "hacer", "dentro"))
    parser.add_argument("--base", default=str(sonido.BASE))
    parser.add_argument("--salida")
    parser.add_argument("--video")
    parser.add_argument("--trabajo")
    args = parser.parse_args(argv)
    if args.orden == "dentro":
        inside(args.base, args.trabajo)
        return 0
    if args.orden == "comprobar":
        found = problems(args.base)
        print("\n".join(found) or "Está todo: las obras, los bancos y sus muestras.")
        return 1 if found else 0
    if not args.salida or not args.video:
        parser.error("hacer necesita --salida y --video")
    for name, data in make(args.base, args.salida, args.video)["muestras"].items():
        print(f"{name}: {data['segundos']} s, {data['lufs']} LUFS, {data['pico']} dBTP, {data['lra']} LU, {data['marcas']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
