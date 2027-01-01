#!/usr/bin/env python3
"""La música de 18 s de la muestra de tráiler del faro (P-a3dayv, GVMG-87), en dos candidatas con instrumentos de viento grabados.

  python3 faro_trailer.py comprobar [--base <carpeta>]
  python3 faro_trailer.py hacer --salida <carpeta> [--base <carpeta>] [--rehacer]

No es una entrega: elige la persona tras la Escucha. 100 pulsos por minuto con el primero en el 0; las marcas de la Petición caen en pulsos. Lo escrito va en
segundos: los golpes son acordes secos de viento, sin ninguna desviación de mano. No hay percusión:
la persona pidió que no suene a Tarkor, que es de otro proyecto. El silencio del 13,2 al 14,4 es cero digital: lo de antes se corta ahí y lo de después se toca aparte.
Sin limitador. `--salida` va fuera del repo. Dirección: `docs/tasks/P-a3dayv.md`.
"""
import argparse
import contextlib
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))     # dentro de la imagen se corre con -I
import arreglos  # noqa: E402
import procedencia  # noqa: E402
import sonido  # noqa: E402
import tribu  # noqa: E402

RATE = sonido.RATE
SECONDS, BPM = 18.0, 100
BEAT = 60 / BPM
STEMS = ("lecho", "golpes", "notas")             # las pistas sueltas que van a `stems/`
FINGERPRINT = "f9073867"                        # la huella de las marcas que trae la Petición
MARKS = ((0.0, "noche"), (4.8, "enciende"), (7.2, "cerca"), (9.6, "linterna"), (10.8, "mar"), (12.0, "chispas"), (13.2, "oscuro"), (14.4, "final"))
HITS = (4.8, 7.2, 9.6, 10.8, 12.0, 14.4)        # donde tiene que oírse un ataque, ±0,03 s
SILENCE = (13.2, 14.4)
PEAK_MARK = 12.0
TOLERANCE = 0.03
CUT_S = 0.06                                    # rampa del corte antes del silencio
FADE_FROM = 16.0                                # desde aquí el golpe final baja además por un fundido, hasta el 18
SPEAK_S = 0.022                                 # lo que tarda un viento en hablar: golpes y paso se adelantan esto para que el ataque caiga en su marca
TRUE_PEAK = -1.3                                # dBTP a los que se lleva cada mezcla; el tope de la Petición es -1
FINAL_UNDER_DB = 2.0                            # el golpe final, por debajo del de `chispas`
WINDOW_S = 0.4                                  # con la que se compara lo fuerte de cada golpe

# Instrumentos de viento de VSCO 2 CE, en la tabla de `sonido.py` solo mientras se usan. `stac` es la toma corta, la que da el ataque.
def wind(folder, pattern, layers, reach, attack, release, cutoff, eq=()):
    return {"banco": "vsco2", "carpeta": folder, "patron": pattern, "capas": list(layers), "lejos": reach, "octava": 12, "ataque": attack,
            "caida": release, "corte": cutoff, "eq": list(eq)}


NOTE = r"_(?P<nota>[A-G]#?\d)_v(?P<capa>\d)"
SOFTEN = (("campana", 2800, -3.0, 0.8), ("agudos", 6000, -4.0, 0.7))
WINDS = {
    "tuba sostenida": wind("Brass/Tuba/sus", NOTE + r"_rr1_Mid\.wav$", "123", 3, 45, 0.35, 40),
    "tuba seca": wind("Brass/Tuba/stac", NOTE + r"_rr\d_Sum\.wav$", "12", 3, 85, 0.3, 40),
    "trombones sostenidos": wind("Brass/Tenor Trombone/sus", NOTE + r"_1\.wav$", "123", 4, 45, 0.4, 70, SOFTEN),
    "trombones secos": wind("Brass/Tenor Trombone/stac", NOTE + r"_rr\d\.wav$", "23", 4, 85, 0.3, 70, SOFTEN),
    "trompas": wind("Brass/F Horn/sus", NOTE + r"_1\.wav$", "123", 3, 45, 0.5, 70),
    "trompas secas": wind("Brass/F Horn/stac", NOTE + r"_rr\d\.wav$", "12", 3, 85, 0.3, 70),
    "clarinete": wind("Woodwinds/Clarinet/susLong", NOTE + r"_rr1_sum\.wav$", "12", 3, 35, 0.6, 90),
    "clarinete seco": wind("Woodwinds/Clarinet/stac", NOTE + r"_rr\d_sum\.wav$", "13", 3, 80, 0.2, 90),
    "fagot": wind("Woodwinds/Bassoon/sus", NOTE + r"_1\.wav$", "12", 3, 40, 0.5, 55),
    "fagot seco": wind("Woodwinds/Bassoon/stac", NOTE + r"_rr\d\.wav$", "12", 3, 80, 0.2, 55),
    "oboe seco": wind("Woodwinds/Oboe/Stacc", NOTE + r"_rr\d_Main\.wav$", "13", 3, 80, 0.2, 180, SOFTEN),
    "flauta seca": wind("Woodwinds/Flute/stac", NOTE + r"_rr\d\.wav$", "13", 3, 80, 0.2, 180, SOFTEN),
}
# Lo fuerte de cada golpe, en dB: crecen hasta «chispas».
HIT_DB = {4.8: -2.0, 7.2: -5.0, 9.6: -2.0, 10.8: -1.0, 12.0: 2.0}


@contextlib.contextmanager
def winds():
    before = dict(sonido.INSTRUMENTS)
    sonido.INSTRUMENTS.update(WINDS)
    try:
        yield
    finally:
        sonido.INSTRUMENTS.clear()
        sonido.INSTRUMENTS.update(before)


def beats(first, last, step=1.0):
    """Segundos de los pulsos `first` a `last` (sin este), de `step` en `step`."""
    return [round((first + i * step) * BEAT, 3) for i in range(round((last - first) / step))]


def chord(at, length, force, **voices):
    """{voz: [(MIDI, segundo, duración en segundos, fuerza)]} de un acorde. En el nombre de la voz, `_` es un espacio."""
    return {voice.replace("_", " "): [(n, at, length, force) for n in notes] for voice, notes in voices.items()}


def joined(*groups):
    out = {}
    for voices in groups:
        for voice, notes in voices.items():
            out.setdefault(voice, []).extend(notes)
    return out


def pulse(voice, times, pitches, start, end, length=0.25):
    """Notas cortas en cada tiempo, recorriendo `pitches`, cada vez más fuertes."""
    return {voice: [(pitches[i % len(pitches)], t, length, round(start + (end - start) * i / max(len(times) - 1, 1))) for i, t in enumerate(times)]}


def parts(*rows):
    """(voz, instrumento, dB, posición) de cada voz."""
    return tuple(rows)


HIT_PARTS = parts(("tuba", "tuba seca", 0, -0.1), ("trombones", "trombones secos", -1, 0.25), ("trompas", "trompas secas", -1, -0.3),
                  ("fagot", "fagot seco", -3, 0.15), ("clarinete", "clarinete seco", -5, -0.2), ("oboe", "oboe seco", -7, 0.3),
                  ("flauta", "flauta seca", -8, -0.35), ("tuba larga", "tuba sostenida", -4, -0.05), ("trombones largos", "trombones sostenidos", -5, 0.2),
                  ("trompas largas", "trompas", -5, -0.25))
FOGHORN = parts(("grave", "tuba sostenida", 0, -0.05), ("trombón", "trombones sostenidos", -3, 0.15), ("trompa", "trompas", -5, -0.2),
                ("fagot", "fagot", -4, 0.25), ("clarinete", "clarinete", -6, -0.25))


def used_parts(all_parts, notes):
    return tuple(p for p in all_parts if p[0] in notes)


def candidate(que, bed, hits, moving, final, lecho_db, notas_db):
    moving_parts = parts(("fagot", "fagot seco", 0, 0.1), ("clarinete", "clarinete seco", -2, -0.25), ("oboe", "oboe seco", -6, 0.3),
                         ("trompas", "trompas", 0, -0.2))
    return {"que": que, "lecho": used_parts(FOGHORN, bed), "lecho_notas": bed, "golpes": used_parts(HIT_PARTS, hits), "golpes_notas": hits,
            "partes": used_parts(moving_parts, moving), "notas": moving, "partes_final": used_parts(HIT_PARTS, final), "notas_final": final,
            "lecho_db": lecho_db, "notas_db": notas_db}


# Voces: (voz, instrumento, dB, posición). Notas: (MIDI, segundo, duración en segundos, fuerza).
def candidate_1():
    """Oscura, en re menor: sirena de niebla en re, fagot y clarinete en el paso, y un mi bemol que roza en «chispas»."""
    bed = joined({"grave": [(38, 0.0, 4.2, 100)], "trombón": [(38, 0.0, 4.0, 80)], "trompa": [(50, 0.15, 3.7, 62)]},
                 {"fagot": [(45, 3.6, 9.6, 55)], "clarinete": [(50, 3.6, 9.6, 45)]})
    hits = joined(chord(4.8, .45, 88, tuba=(38,), trombones=(50, 57), trompas=(53,), fagot=(50,)),
                  chord(7.2, .3, 78, tuba=(38,), trombones=(45,), fagot=(50,), clarinete=(57,)),
                  chord(9.6, .4, 100, tuba=(38,), trombones=(50, 53), trompas=(57,), fagot=(50,), clarinete=(62,)),
                  chord(10.8, .4, 106, tuba=(34,), trombones=(50, 53), trompas=(58,), fagot=(46,), clarinete=(62,)),
                  chord(12.0, .5, 120, tuba=(38,), trombones=(50, 57), trompas=(53, 57, 62), fagot=(50,), clarinete=(63,)),
                  chord(12.0, 1.2, 112, tuba_larga=(38,), trombones_largos=(50, 57), trompas_largas=(53, 62)))
    moving = joined(pulse("fagot", beats(12, 22), (50, 50, 45, 50), 66, 108),
                    pulse("clarinete", [round(t + BEAT / 2, 3) for t in beats(12, 22)], (57, 53, 57, 51), 56, 102),
                    chord(7.2, 2.5, 60, trompas=(50, 57)), chord(9.6, 1.3, 78, trompas=(53, 58)), chord(10.8, 1.3, 96, trompas=(55, 58)))
    final = joined(chord(14.4, .5, 112, tuba=(38,), trombones=(50, 57), trompas=(53, 57), fagot=(50,), clarinete=(62,)),
                   chord(14.4, 3.4, 96, tuba_larga=(38,), trombones_largos=(50, 57), trompas_largas=(53, 57)))
    return candidate("Viento oscuro, en re menor: una sirena de niebla de tuba y trombón, fagot y clarinete que marcan el paso, trompas que crecen y "
                     "acordes secos de metal", bed, hits, moving, final, -17.0, -7.0)


def candidate_2():
    """Clara, en re mayor: más aguda, con oboe y flauta en los golpes y en el paso."""
    bed = joined({"grave": [(33, 0.0, 4.2, 96)], "trombón": [(45, 0.0, 4.0, 78)], "trompa": [(52, 0.15, 3.7, 70)]},
                 {"clarinete": [(57, 3.6, 9.6, 48), (52, 3.6, 9.6, 42)]})
    hits = joined(chord(4.8, .45, 88, tuba=(38,), trombones=(45, 50), trompas=(54, 57), oboe=(62,), flauta=(74,)),
                  chord(7.2, .3, 80, tuba=(38,), trompas=(54,), fagot=(50,), clarinete=(62,), oboe=(69,)),
                  chord(9.6, .4, 98, tuba=(31,), trombones=(50, 55), trompas=(59, 62), oboe=(67,), flauta=(74,)),
                  chord(10.8, .4, 106, tuba=(33,), trombones=(52, 57), trompas=(57, 61), oboe=(69,), flauta=(76,)),
                  chord(12.0, .5, 120, tuba=(38,), trombones=(50, 57), trompas=(54, 57, 62), clarinete=(62,), oboe=(66, 69), flauta=(74, 81)),
                  chord(12.0, 1.2, 112, tuba_larga=(38,), trombones_largos=(50, 57), trompas_largas=(54, 62)))
    moving = joined(pulse("clarinete", beats(12, 22, .5), (62, 66, 69, 66), 58, 104, .2),
                    pulse("fagot", beats(12, 22), (50, 45), 64, 102),
                    pulse("oboe", [round(t + BEAT / 2, 3) for t in beats(16, 22)], (74, 69), 56, 90, .2),
                    chord(7.2, 2.5, 58, trompas=(57, 62)), chord(9.6, 1.3, 76, trompas=(59, 62)), chord(10.8, 1.3, 94, trompas=(57, 61)))
    final = joined(chord(14.4, .5, 112, tuba=(38,), trombones=(50, 57), trompas=(54, 57), clarinete=(62,), oboe=(66,), flauta=(74,)),
                   chord(14.4, 3.4, 96, tuba_larga=(38,), trombones_largos=(50, 57), trompas_largas=(54, 62)))
    return candidate("Viento claro, en re mayor: una sirena de niebla en la, clarinete que corre en corcheas con fagot y oboe, y trompas, oboe y "
                     "flauta que abren los golpes", bed, hits, moving, final, -17.0, -6.0)


CANDIDATES = {"viento-1": candidate_1(), "viento-2": candidate_2()}
NOTE_GROUPS = (("lecho", "lecho_notas"), ("golpes", "golpes_notas"), ("partes", "notas"), ("partes_final", "notas_final"))


def attacks(music, *groups):
    return [n[1] for group in groups for notes in music[group].values() for n in notes]


def check_music(music):
    """Lo que se puede comprobar de lo escrito."""
    if any(t >= SILENCE[0] for t in attacks(music, "lecho_notas", "golpes_notas", "notas")):
        raise ValueError("algo suena desde el silencio")
    if any(t < SILENCE[1] for t in attacks(music, "notas_final")):
        raise ValueError("el final empieza antes de tiempo")
    times = attacks(music, "golpes_notas", "notas_final")
    missed = [m for m in HITS if not any(abs(t - m) <= 0.001 for t in times)]
    if missed:
        raise ValueError(f"sin golpe en {missed}")
    if min(times) < HITS[0]:
        raise ValueError("un golpe antes del primero")


def problems(base):
    reach = {}
    for music in CANDIDATES.values():
        for group, notes in NOTE_GROUPS:
            for voice, instrument, *_ in music[group]:
                reach.setdefault(instrument, set()).update(n[0] for n in music[notes][voice])
    with winds():
        return sonido.missing(base, works=[], reach=reach, any_layer=True)


# --- Señal (numpy y scipy) -------------------------------------------------------------------------------------------------------------------

def ahead(x, seconds=SPEAK_S):
    """La misma capa, `seconds` antes."""
    import numpy as np
    n = round(seconds * RATE)
    return np.concatenate([x[n:], np.zeros_like(x[:n])])


def cut(x):
    """Lo de antes del silencio: baja en `CUT_S` y desde el 13,2 es cero."""
    import numpy as np
    out, end, ramp = x.copy(), round(SILENCE[0] * RATE), round(CUT_S * RATE)
    out[end - ramp:end] *= np.cos(np.linspace(0, np.pi / 2, ramp))[:, None] ** 2
    out[end:] = 0
    return out


def close(x):
    """Lo del golpe final: nada antes del 14,4 (menos los 3 ms del ataque de la toma) y cero en el 18."""
    import numpy as np
    out = x.copy()
    out[:round((SILENCE[1] - 0.005) * RATE)] = 0
    begin = round(FADE_FROM * RATE)
    out[begin:] *= np.cos(np.linspace(0, np.pi / 2, len(out) - begin))[:, None] ** 2
    return out


def level(x, a, seconds=WINDOW_S):
    """dB del tramo que empieza en `a`."""
    import numpy as np
    return float(10 * np.log10(np.mean(x[round(a * RATE):round((a + seconds) * RATE)] ** 2) + 1e-20))


def assemble(layers, lecho_db, notas_db):
    """Equilibra y suma las capas `lecho`, `golpes`, `notas` y `final`. Devuelve (mezcla, stems) con la mezcla a pico 0,5."""
    import numpy as np
    hits = cut(layers["golpes"])
    top = level(hits, PEAK_MARK)

    def at(x, measured, wanted):
        return x * 10 ** ((wanted - measured) / 20)
    quiet = cut(layers["lecho"])
    quiet = at(quiet, level(quiet, 1.0, 3.0), top + lecho_db)
    notes = cut(layers["notas"])
    notes = at(notes, max(level(notes, m) for m in HITS if m < SILENCE[0]), top + notas_db)
    final = close(layers["final"])
    final = at(final, level(final, SILENCE[1]), level(hits + notes + quiet, PEAK_MARK) - FINAL_UNDER_DB)
    stems = {"lecho": quiet, "golpes": hits + final, "notas": notes}
    mix = sum(stems.values())
    scale = 0.5 / np.abs(mix).max()
    return mix * scale, {k: v * scale for k, v in stems.items()}


def measure(mix):
    """Las cifras de la mezcla: ataques, silencio y lo fuerte de cada golpe."""
    import numpy as np
    quiet = mix[round(SILENCE[0] * RATE):round(SILENCE[1] * RATE) - round(0.005 * RATE)]
    return {"segundos": len(mix) / RATE,
            "ataques_s": {str(m): round(arreglos.onset_near(mix, m), 3) for m in HITS},
            "pico_en_el_silencio": float(np.abs(quiet).max()),
            "nivel_por_golpe_db": {str(m): round(level(mix, m) - level(mix, PEAK_MARK), 1) for m in HITS},
            "lecho_db": round(level(mix, 0.5, 4.0) - level(mix, PEAK_MARK), 1),
            "ultimos_50_ms_db": round(float(20 * np.log10(np.abs(mix[-round(0.05 * RATE):]).max() / np.abs(mix).max() + 1e-9)), 1),
            "bandas": sonido.shares(mix, RATE),
            "perdida_en_mono_db": round(float(10 * np.log10(np.mean(mix ** 2) / np.mean(mix.mean(1) ** 2))), 1)}


def check_measured(name, got):
    late = {m: t for m, t in got["ataques_s"].items() if abs(t - float(m)) > TOLERANCE}
    if late:
        raise SystemExit(f"{name}: ataques fuera de su marca: {late}")
    if got["pico_en_el_silencio"] > 0:
        raise SystemExit(f"{name}: algo suena en el silencio")
    louder = {m: d for m, d in got["nivel_por_golpe_db"].items() if d > 0}
    if louder:
        raise SystemExit(f"{name}: más fuerte que «chispas»: {louder}")


# --- Dentro de la imagen ---------------------------------------------------------------------------------------------------------------------

def inside(base, work):
    import numpy as np
    from scipy.io import wavfile
    base, work = Path(base), Path(work)
    hall, facts, report = sonido.room(), {}, {}
    with winds():
        for name, c in CANDIDATES.items():
            used = {}

            def play(label, group, notes, curve=None):
                played = [sonido.damped(sorted(((n, force, at, at + length) for n, at, length, force in c[notes][voice]), key=lambda e: (e[2], e[0])))
                          for voice, *_ in c[group]]
                return sonido.mix_parts(base, work, f"{name}-{label}", c[group], played, hall, -12, SECONDS, facts, used, {},
                                        low=("grave", "tuba", "tuba larga"), tail_s=0.01, measure_width=sonido.WIDTH, pad=True,
                                        levels={voice: curve for voice, *_ in c[group]} if curve else None)
            # Cada golpe tiene su nivel desde un poco antes de su marca hasta el siguiente.
            steps = [(t, db) for (a, db), b in zip(HIT_DB.items(), [*HIT_DB, SILENCE[0]][1:]) for t in (a - 0.02, b - 0.03)]
            layers = {"lecho": play("lecho", "lecho", "lecho_notas"), "golpes": ahead(play("golpes", "golpes", "golpes_notas", steps)),
                      "notas": ahead(play("notas", "partes", "notas")), "final": play("final", "partes_final", "notas_final")}
            mix, stems = assemble(layers, c["lecho_db"], c["notas_db"])
            wavfile.write(work / f"{name}.f64.wav", RATE, mix)
            for stem, x in stems.items():
                wavfile.write(work / f"{name}-{stem}.f64.wav", RATE, x)
            report[name] = {**measure(mix), "muestras": {k: sorted(v) for k, v in used.items()}}
    report["dudosas"] = sorted(str(Path(p).relative_to(base / "bancos")) for p, f in facts.items() if f["dudosa"])
    (work / "medidas.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))


# --- En el anfitrión -------------------------------------------------------------------------------------------------------------------------

def video_filter(number, font, texts):
    """La guía: un faro apagado en la niebla y lo que le pasa en cada marca, con su nombre y la línea de tiempo."""
    def text(content, x, y, size, color="white", when=None):
        path = texts / f"{len(list(texts.iterdir()))}.txt"
        path.write_text(content, encoding="utf-8")
        return f"drawtext=fontfile='{font}':textfile='{path}':expansion=none:x={x}:y={y}:fontsize={size}:fontcolor={color}" + (f":enable='{when}'" if when else "")

    def box(x, y, w, h, color, when=None):
        return f"drawbox=x={x}:y={y}:w={w}:h={h}:color={color}:t=fill" + (f":enable='{when}'" if when else "")

    def span(a, b=SECONDS):
        return f"gte(t,{a - 0.001:.3f})*lt(t,{b - 0.001:.3f})"

    scene = [box(0, 500, 1280, 220, "0x0a1420"), box(470, 470, 340, 60, "0x1a1f2b"), box(590, 220, 100, 260, "0x2b3242"), box(590, 300, 100, 40, "0x3a2a30"),
             box(575, 200, 130, 24, "0x3b4356"), box(605, 140, 70, 60, "0x141a26"), box(595, 122, 90, 20, "0x3b4356")]
    # Niebla: bandas claras casi transparentes.
    scene += [box(x, y, w, h, "0x9fb0c8@0.08") for x, y, w, h in ((0, 250, 700, 60), (420, 340, 860, 70), (0, 430, 1280, 90), (300, 130, 500, 45))]
    # enciende: la lámpara; desde ahí queda encendida menos en el silencio.
    lit = f"{span(4.8, 13.2)}+{span(14.4)}"
    scene += [box(605, 140, 70, 60, "0xffd36b", lit), box(560, 105, 160, 130, "0xffd36b@0.18", lit)]
    # cerca: el pulso, y olas que se acercan.
    for i, t in enumerate(beats(12, 22)):
        scene += [box(560 - (i % 2) * 40, 570, 160 + (i % 2) * 80, 8, "0x4d6b8a", span(t, t + 0.3))]
    # linterna: el haz a los dos lados.
    for i in range(6):
        w, h = 95, 30 + i * 22
        for x in (560 - w * (i + 1), 720 + w * i):
            scene += [box(x, 170 - h // 2, w, h, f"0xffe7a8@{0.5 - i * 0.06:.2f}", f"{span(9.6, 13.2)}+{span(14.4, 15.6)}"),
                      box(x, 170 - h // 2, w, h, f"0xffe7a8@{(0.5 - i * 0.06) * 0.45:.2f}", span(15.6, 16.8))]
    # mar: el agua rompe.
    for i in range(12):
        scene += [box(40 + i * 108, 505 + (i % 3) * 18, 70, 14, "0x7fc4ff", span(10.8, 13.2)), box(60 + i * 108, 490 + (i % 2) * 14, 30, 10, "white", span(10.8, 11.2))]
    # chispas.
    for i in range(40):
        scene += [box(640 + (i * 137 % 420) - 210, 170 + (i * 71 % 260) - 150, 8, 8, "0xffb040", span(12.0 + (i % 3) * 0.08, 12.6 + (i % 5) * 0.12))]
    scene += [box(0, 0, 1280, 720, "black", span(*SILENCE))]
    for t in HITS:
        scene += [box(0, 0, 1280, 14, "white", span(t, t + 0.12)), box(0, 706, 1280, 14, "white", span(t, t + 0.12))]
    bar_x, bar_w = 140, 1000
    for i, (at, mark) in enumerate(MARKS):
        end = MARKS[i + 1][0] if i + 1 < len(MARKS) else SECONDS
        x = bar_x + round(bar_w * at / SECONDS)
        label = {"noche": "noche: fondo grave", "enciende": "enciende: primer golpe", "cerca": "cerca: entra el ritmo", "linterna": "linterna: golpe",
                 "mar": "mar: golpe", "chispas": "chispas: el golpe más fuerte", "oscuro": "oscuro: silencio", "final": "final: último golpe y se apaga"}[mark]
        scene += [text(f"{at:.1f}  {label}".replace(".", ",", 1), "(w-text_w)/2", 605, 36, "white", span(at, end)), box(x, 660, 3, 26, "0x7d879f"),
                  text(mark, x, 690, 15, "0x7d879f")]
    scene += [box(bar_x, 670, bar_w, 6, "0x2a3350"), text(f"Candidata {number}", 30, 30, 34, "0xffd36b"),
              text("Guía para juzgar la sincronía. No es el vídeo final.", 30, 74, 20, "0x7d879f")]
    return (f"[0:v]{','.join(scene)}[scene];color=c=white:s=6x28:r=25:d={SECONDS}[head];"
            f"[scene][head]overlay=x='{bar_x}+{bar_w}*t/{SECONDS}':y=659:shortest=1[v]")


def video(number, wav, out, work):
    texts = work / f"textos-{number}"
    texts.mkdir()
    font = subprocess.run(["fc-match", "-f", "%{file}", "Noto Sans"], capture_output=True, text=True, check=True).stdout
    arreglos.ffmpeg("-f", "lavfi", "-i", f"color=c=0x060a14:s=1280x720:r=25:d={SECONDS}", "-i", wav, "-filter_complex", video_filter(number, font, texts),
                    "-map", "[v]", "-map", "1:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", 20, "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k",
                    "-t", SECONDS, "-movflags", "+faststart", out)


def sheet(wav, name, sources):
    return {"archivo": wav.name, "segundos": SECONDS, "pulsos_por_minuto": BPM, "primer_pulso_s": 0.0, "huella_marcas": FINGERPRINT,
            "marcas": [{"segundo": s, "marca": m} for s, m in MARKS], "que": CANDIDATES[name]["que"],
            "sha256": hashlib.sha256(wav.read_bytes()).hexdigest(), "fuentes": sources, "composicion": procedencia.OWN}


def outputs():
    """Todo lo que escribe la orden, desde `--salida`."""
    return {"medidas.json", "fuentes.json", "escucha", "stems", *(f"{n}.{kind}" for n in CANDIDATES for kind in ("wav", "json")),
            *(f"escucha/{n}.mp4" for n in CANDIDATES), *(f"stems/{n}-{s}.wav" for n in CANDIDATES for s in STEMS)}


def check_folder(out, redo=False):
    sonido.only_ours(out, redo, outputs(), "faro_trailer.py", "ya hay pistas: para sustituirlas")


def make(base, out, redo=False):
    for candidate in CANDIDATES.values():
        check_music(candidate)
    sonido.check_outside_repo(out)
    out = Path(out).resolve()
    check_folder(out, redo)
    found = problems(base)
    if found:
        raise SystemExit("No se puede tocar; instálalo como dice motor/muestreado.md:\n- " + "\n- ".join(found))
    base = Path(base).resolve()
    (base / "trabajo").mkdir(exist_ok=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    work, new = Path(tempfile.mkdtemp(dir=base / "trabajo", prefix="faro-")), Path(tempfile.mkdtemp(dir=out.parent, prefix=".nuevas-"))
    try:
        subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{base}:{base}:ro", "-v", f"{work}:{work}", "-v",
                        f"{Path(__file__).resolve().parent}:/p:ro", sonido.IMAGE, "python3", "-I", "/p/faro_trailer.py", "dentro", "--base", str(base),
                        "--trabajo", str(work)], check=True)
        report = json.loads((work / "medidas.json").read_text())
        catalogue = procedencia.load()
        sources = [bank for bank in catalogue["fuentes"] if bank == "vsco2"]
        (new / "escucha").mkdir()
        (new / "stems").mkdir()
        card = {"limitador": "no hay", "dudosas": report["dudosas"], "candidatas": {}}
        pieces = {}
        for number, name in enumerate(CANDIDATES, 1):
            got = report[name]
            check_measured(name, got)
            gain = TRUE_PEAK - sonido.loudness(work / f"{name}.f64.wav")["pico"]
            wav = new / f"{name}.wav"
            for source, target in [(f"{name}.f64.wav", wav), *((f"{name}-{s}.f64.wav", new / "stems" / f"{name}-{s}.wav") for s in STEMS)]:
                arreglos.ffmpeg("-i", work / source, "-af", f"volume={gain:.3f}dB:precision=double", "-ar", RATE, "-c:a", "pcm_s24le", target)
            final = sonido.loudness(wav)
            frames = sonido.seconds_of(wav)
            if final["pico"] > -1.0 or abs(frames - SECONDS) > 1e-4:
                raise SystemExit(f"{name}: {final['pico']} dBTP y {frames} s")
            data = sheet(wav, name, sources)
            (new / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
            pieces[name] = {k: data[k] for k in ("sha256", "fuentes", "composicion")}
            card["candidatas"][name] = {"que": CANDIDATES[name]["que"], **final, **got}
            video(number, wav, new / "escucha" / f"{name}.mp4", work)
        delivery = {"piezas": pieces, "creditos": procedencia.credits(sources, catalogue)}
        (new / "fuentes.json").write_text(json.dumps(delivery, ensure_ascii=False, indent=1) + "\n")
        (new / "medidas.json").write_text(json.dumps(card, ensure_ascii=False, indent=1) + "\n")
        new.chmod(0o755)
        check_folder(out, redo)        # otra vez: en lo que dura el render puede haber llegado algo ajeno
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
    parser.add_argument("--rehacer", action="store_true", help="sustituye lo que ya haya en --salida")
    args = parser.parse_args(argv)
    if args.orden == "dentro":
        inside(args.base, args.trabajo)
        return 0
    if args.orden == "comprobar":
        for candidate in CANDIDATES.values():
            check_music(candidate)
        found = problems(args.base)
        print("\n".join(found) or "Está todo: la música y los bancos.")
        return 1 if found else 0
    if not args.salida:
        parser.error("hacer necesita --salida")
    card = make(args.base, args.salida, args.rehacer)
    for name, got in card["candidatas"].items():
        print(name, json.dumps({k: v for k, v in got.items() if k not in ("que", "muestras")}, ensure_ascii=False))
    print("dudosas:", card["dudosas"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
