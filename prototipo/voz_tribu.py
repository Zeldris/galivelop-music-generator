#!/usr/bin/env python3
"""La capa de la voz de la apertura de Tarkor (P-hfva98, GVMG-94): qué hace la música mientras habla el narrador. No es una pieza.

  python3 voz_tribu.py hacer --salida <carpeta fuera del repo> [--rehacer]

Parte de las pistas de la capa de efectos elegida (`efectos_tribu.py`, el tambor lejano) y de la voz cerrada, sin tocar ninguna: solo cambia la ganancia de la
música entre el 33,8 y el 42,2. Deja dos vídeos del 29,2 al 49,5 y `pistas/` (de cada uno la mezcla, la música, el viento, el grito con su eco y la voz;
`medidas.json` y `fuentes.json`). En `1-contesta` la música sube en las dos pausas de la voz; en `2-sigue-debajo` baja 0,44 dB antes de la tercera frase y no sube nunca. Lo que se mide sobre el audio
acabado está en `measure` y `check_same`. El plan, en `docs/tasks/P-hfva98.md`, «Capa de la voz». Si vale lo dice la persona.
"""
import hashlib
import json
import math
import shutil
import subprocess
import sys
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))     # dentro de la imagen se corre con -I
import apertura  # noqa: E402
import arreglos  # noqa: E402
import defectos  # noqa: E402
import eco  # noqa: E402
import eco_grito  # noqa: E402
import efectos_tribu as fx  # noqa: E402
import procedencia  # noqa: E402
import sonido  # noqa: E402
import sonidos_tribu as tribe  # noqa: E402
import tribu  # noqa: E402

RATE = fx.RATE
CHOSEN = "1-tambor-lejano"                                   # la versión de la capa de efectos que eligió la persona
PARTS = ("musica", "viento", "grito-y-eco")                  # sus pistas sueltas, que suman la mezcla
KINDS = (*fx.KINDS, "voz")

VOICE = eco_grito.VOICE
# La huella es la de las muestras de la ventana y no la del archivo: lo de después del 64,6 puede cambiar.
VOICE_SHA = "3b72b4cc811b356391abdf679766e2d314ab2ccd6e240244fce064113e0848ba"
VOICE_LUFS, VOICE_SLACK_LU = -16.0, 0.3
PHRASES = ((35.04, 37.83), (38.62, 40.01), (40.58, 41.54))  # las frases, en segundos del vídeo
PAUSES = tuple((one[1], two[0]) for one, two in zip(PHRASES, PHRASES[1:]))

# Rótulo final de cada versión.
VERSIONS = {"1-contesta": "contesta", "2-sigue-debajo": "sigue debajo"}
ANSWERS = "1-contesta"                                       # la que sube en las pausas; en la otra la música queda a un nivel fijo
UNDER_LU = {"1-contesta": 12.0, "2-sigue-debajo": 10.5}      # LU de la música por debajo de cada frase
UNDER_MARGIN_LU = 1.0
UNDER_RANGE_LU = tuple(-lu for lu in reversed(tribe.UNDER_RANGE))    # y siempre entre estos
FIXED_SPARE_LU = 0.4                                         # lo que se deja sobre el mínimo al fijar el nivel de la que no se mueve: el viento también suma
FIXED_MOVE_DB = 0.6                                          # lo que se pueden separar sus ganancias de frase a frase, y siempre hacia abajo
EQ_DB, EQ_SLACK_DB = apertura.EXTREMES_DB, 0.5                                # lo que se recorta de más de 200 Hz a 4 kHz bajo la voz
INNER = ((200, 260), (3200, 4000))                           # dónde se mide el medio...
OUTER = ((100, 150), (6000, 6500))                           # ...y lo que queda fuera de esto son los extremos
OVER_LU, OVER_PRESENCE_LU = apertura.VOICE_OVER_LU, apertura.VOICE_OVER_PRESENCE_LU
WIND_UNDER_LU = 15.0
PAUSE_LU = (-4.0, 0.0)                                       # la primera pausa de la que contesta, respecto a la voz, en sus 400 ms más fuertes
RISE_LU, FLAT_LU = 3.0, 0.5                                  # dB de ganancia: lo que sube como poco en una pausa la que contesta, y como mucho la que no

FULL_AT, BACK_AT = fx.FULL_AT, 42.2                          # la música sube al nivel de debajo de la voz y, tras ella, vuelve al suyo
APPROACH = max(at for at, _ in fx.MUSIC_CURVE if at < FULL_AT)  # desde el punto de la curva de la capa de efectos anterior a ese
STRETCH = (APPROACH, BACK_AT)                                # fuera de aquí las dos versiones son iguales
PAUSE_RAMP_S = 0.39                                          # lo que tarda en subir y en bajar en una pausa, si cabe; si no cabe, sube lo que deje `STEEPEST`
STEEPEST = 60.0                                              # dB/s como mucho, en lo más empinado de cada rampa
JUMP_S, JUMP_SLACK_DB = 0.1, 1.0                             # sobre el audio: lo que la ganancia aplicada puede moverse en 100 ms, y el margen de medirlo
BEFORE_SLACK_DB = 0.5                                        # lo que la música puede pasarse, justo antes de la voz, de su ganancia bajo la primera frase
CUT_S, CUT_DB = 0.02, 4.0                                    # y en 20 ms: las pistas reales no pasan de 1,5 dB y un corte seco de 6 dB mide 6


# --- La partitura ---------------------------------------------------------------------------------------------------------------------------------

def curves(name, gains):
    """(puntos del medio, puntos de los extremos) en (segundo del vídeo, dB sobre la música sin curva). `gains`: los dB del medio bajo cada frase.

    Hasta `APPROACH` y desde `BACK_AT` son la curva de la capa de efectos."""
    head = [(at, db) for at, db in fx.MUSIC_CURVE if at < APPROACH]
    tail = [(at, db) for at, db in fx.MUSIC_CURVE if at > BACK_AT]
    found = []
    for extra in (0.0, EQ_DB):
        under = [min(0.0, db + extra) for db in gains]
        points = [*head, (APPROACH, dict(fx.MUSIC_CURVE)[APPROACH]), (FULL_AT, under[0])]
        for i, ((start, end), db) in enumerate(zip(PHRASES, under)):
            points += [(start, db), (end, db)]
            if name == ANSWERS and i < len(PAUSES):
                ramp = min(PAUSE_RAMP_S, (PAUSES[i][1] - PAUSES[i][0]) / 2)
                top = min(0.0, min(gains[i], gains[i + 1]) + STEEPEST * ramp * 2 / math.pi - 1e-6)     # hasta donde quepa sin salto
                points += [(PAUSES[i][0] + ramp, top), (PAUSES[i][1] - ramp, top)]
        found.append(points + [(BACK_AT, 0.0), *tail])
    return tuple(found)


def steepest(points):
    """(dB/s, segundo del vídeo) de la rampa más empinada entre `APPROACH` y `BACK_AT`, que es lo que esta capa mueve."""
    return max((abs(two - one) * math.pi / 2 / (b - a), a) for (a, one), (b, two) in zip(points, points[1:]) if APPROACH <= a and b <= BACK_AT and b - a > 1e-6)


def check_curves(middle, sides):
    for points in (middle, sides):
        times = [at for at, _ in points]
        if times != sorted(times):
            raise SystemExit(f"la curva de la música no va en orden: {times}")
        slope, at = steepest(points)
        if slope > STEEPEST:
            raise SystemExit(f"la música salta: {slope:.0f} dB/s en el {at:.2f} s y como mucho {STEEPEST:g}")


def labels_of(name):
    """[(desde, hasta, rótulo)] en segundos de la muestra."""
    marks = ((fx.START, "solo viento"), (fx.MUSIC_IN, "+ música"), (FULL_AT, f"voz · la música {VERSIONS[name]}"), (fx.FALLING[0], "cae de rodillas (falta el dibujo)"),
             (fx.SCREAM_AT, "grito y eco"), (fx.END, ""))
    return [(fx.local(a), fx.local(b), text) for (a, text), (b, _) in zip(marks, marks[1:])]


# --- La señal (numpy y scipy) ---------------------------------------------------------------------------------------------------------------------

def gain_of(points):
    return tribe.curve([(fx.local(at), db) for at, db in points], fx.FRAMES)[:, None]


def shaped(music, middle_of_music, middle, sides):
    """La música de la capa de efectos con la curva nueva en lugar de la suya: el medio con `middle` y los extremos con `sides`. Donde las curvas son la
    vieja, sale la misma música muestra a muestra."""
    old = fx.music_gain()
    inner, outer = gain_of(middle) / old, gain_of(sides) / old
    return music * outer + middle_of_music * (inner - outer)


def under(said, music, middle_of_music, gains_db):
    """LU de la música sobre la voz en cada frase si el medio lleva esos dB y los extremos `EQ_DB` más. `said`: la energía por bloques de la voz."""
    import numpy as np
    middle = apertura.weighted(middle_of_music)
    rest = apertura.weighted(music - middle_of_music)
    mm, mr, rr = apertura.powers(middle), apertura.powers(middle, rest), apertura.powers(rest)
    old = 20 * np.log10(fx.music_gain()[::apertura.BLOCK, 0])
    found = []
    for (start, end), db in zip(PHRASES, gains_db):
        at = (fx.local(start), fx.local(end))
        first = round(fx.local(start) * 100)
        inner, outer = 10 ** ((db - old[first]) / 20), 10 ** ((min(0.0, db + EQ_DB) - old[first]) / 20)      # la vieja, plana bajo la voz
        found.append(apertura.level(inner ** 2 * mm + 2 * inner * outer * mr + outer ** 2 * rr, at) - apertura.level(said, at))
    return found


def fixed_gains(found, gains, aim):
    """Los dB de la que no se mueve, a partir de los LU (`found`) que dan `gains`: uno para las tres frases y, si ninguno las deja a todas a lo suyo, el más
    alto que hace falta, que solo baja en las frases donde pasaría de su sitio."""
    low = [db + (-aim - UNDER_MARGIN_LU - lu) for db, lu in zip(gains, found)]
    high = [db + (min(-aim + UNDER_MARGIN_LU, -UNDER_RANGE_LU[0] - FIXED_SPARE_LU) - lu) for db, lu in zip(gains, found)]
    if any(a > b for a, b in zip(low, high)):
        raise SystemExit(f"no hay sitio para la música bajo la voz: las frases quedan a {[round(lu, 1) for lu in found]} LU")
    wish = sum(db - aim - lu for db, lu in zip(gains, found)) / len(found)
    one = max(max(low), min(wish, min(high)))
    return [min(one, top) for top in high]


def gains_for(name, voice, music, middle_of_music):
    """Los dB del medio bajo cada frase: en la que contesta, cada frase a lo suyo; en la otra, `fixed_gains`."""
    said = apertura.powers(apertura.weighted(voice))
    aim = UNDER_LU[name]
    gains = [-aim] * len(PHRASES)
    for _ in range(8):
        found = under(said, music, middle_of_music, gains)
        gains = [db - aim - lu for db, lu in zip(gains, found)] if name == ANSWERS else fixed_gains(found, gains, aim)
    return gains


def applied(new, old, a, b):
    """dB de ganancia que lleva `new` respecto a `old` entre dos segundos del vídeo, sin ponderar."""
    import numpy as np
    span = fx.span_of(a, b)
    return 10 * float(np.log10(max(np.mean(new[span] ** 2), 1e-20) / max(np.mean(old[span] ** 2), 1e-20)))


def peak_gain(new, old, a, b):
    """dB de la ganancia aplicada donde más lleva entre dos segundos del vídeo, en ventanas de `JUMP_S`."""
    step = JUMP_S / 2
    return max(applied(new, old, at, min(at + JUMP_S, b)) for at in [a + i * step for i in range(max(1, round((b - a - JUMP_S) / step) + 1))])


def jump(new, old, seconds=JUMP_S):
    """(dB, segundo del vídeo): lo más que se mueve en `seconds` la ganancia aplicada, medida en ventanas de `seconds` cada 10 ms."""
    import numpy as np
    wide = round(seconds * 100)
    a, b = (np.convolve(apertura.powers(x[fx.span_of(APPROACH - 0.5, BACK_AT + 0.5)]), np.ones(wide) / wide, "valid") for x in (new, old))
    db = 10 * np.log10(np.maximum(a, 1e-20) / np.maximum(b, 1e-20))
    moved = np.where((b[wide:] > 1e-8) & (b[:-wide] > 1e-8), np.abs(db[wide:] - db[:-wide]), 0.0)
    at = int(moved.argmax())
    return float(moved[at]), APPROACH - 0.5 + (at + wide) / 100


def measure(name, tracks, chosen, said_voice, turn=1.0):
    """Las medidas de una versión acabada (`tracks`: sus pistas ya a su nivel; `chosen`: las de la elegida; `said_voice`: la ventana de la voz, sin nivelar;
    `turn`: la ganancia común); para si no cumple."""
    import numpy as np
    music, wind, shout, voice = (tracks[kind] for kind in KINDS[1:])
    others, report = music + wind + shout, {}

    def refuse(why):
        raise SystemExit(f"{name}: {why}")
    ends = np.r_[fx.span_of(fx.START, APPROACH), fx.span_of(BACK_AT, fx.END).start:len(music)]        # antes y después de lo que esta capa mueve
    for kind, x, span in (("musica", music, ends), ("viento", wind, slice(None)), ("grito-y-eco", shout, slice(None))):
        off = float(np.abs(x[span] - turn * chosen[kind][span]).max())
        if off > 2 ** -23:
            refuse(f"la pista {kind} no es la de la elegida (se aparta {20 * math.log10(off):.0f} dBFS)")
    gain = float((voice * said_voice).sum() / max((said_voice ** 2).sum(), 1e-20))
    off = float(np.abs(voice - gain * said_voice).max())
    if off > 2 ** -22:                                       # un paso de 24 bits
        refuse(f"la pista voz no es la original por una sola ganancia (se aparta {20 * math.log10(off):.0f} dBFS)")
    said = apertura.powers(apertura.weighted(voice))
    report["voz_lufs"] = round(float(apertura.integrated(said)), 1)
    want = VOICE_LUFS + 20 * math.log10(turn)                # la ganancia común también la mueve
    if abs(report["voz_lufs"] - want) > VOICE_SLACK_LU:
        refuse(f"la voz queda a {report['voz_lufs']} LUFS y va a {want:.1f}")
    whole_voice = apertura.level(said, *[(fx.local(a), fx.local(b)) for a, b in PHRASES])
    heard = [apertura.banded(x, *apertura.PRESENCE) for x in (voice, others)]
    inner = [apertura.banded(x, *INNER) for x in (music, chosen["musica"])]
    outer = [x - apertura.banded(x, *OUTER) for x in (music, chosen["musica"])]
    report["frases"] = []
    for number, (a, b) in enumerate(PHRASES, 1):
        mine = fx.lufs(voice, a, b)
        row = {"desde_s": a, "hasta_s": b, "voz_lufs": round(mine, 1),
               "musica_respecto_a_la_voz_lu": round(fx.lufs(music, a, b) - mine, 1),
               "voz_sobre_lo_demas_lu": round(mine - fx.lufs(others, a, b), 1),
               "voz_sobre_lo_demas_1_4khz_lu": round(fx.lufs(heard[0], a, b) - fx.lufs(heard[1], a, b), 1),
               "viento_bajo_la_voz_lu": round(mine - fx.lufs(wind, a, b), 1),
               "recorte_de_mas_en_el_medio_db": round(applied(outer[0], outer[1], a, b) - applied(inner[0], inner[1], a, b), 1)}
        report["frases"].append(row)
        below, aim = -row["musica_respecto_a_la_voz_lu"], UNDER_LU[name]
        if not (abs(below - aim) <= UNDER_MARGIN_LU + 1e-9 and UNDER_RANGE_LU[0] <= below <= UNDER_RANGE_LU[1]):
            refuse(f"frase {number}: la música queda {below:g} LU bajo la voz y van {aim:g}±{UNDER_MARGIN_LU:g}, entre {UNDER_RANGE_LU[0]:g} y {UNDER_RANGE_LU[1]:g}")
        if abs(row["recorte_de_mas_en_el_medio_db"] - EQ_DB) > EQ_SLACK_DB:
            refuse(f"frase {number}: de 200 Hz a 4 kHz se recortan {row['recorte_de_mas_en_el_medio_db']} dB más que en los extremos y son {EQ_DB:g}")
        if row["voz_sobre_lo_demas_lu"] < OVER_LU:
            refuse(f"frase {number}: la voz queda {row['voz_sobre_lo_demas_lu']} LU sobre todo lo demás y hacen falta {OVER_LU:g}")
        if row["voz_sobre_lo_demas_1_4khz_lu"] < OVER_PRESENCE_LU:
            refuse(f"frase {number}: de 1 a 4 kHz la voz queda {row['voz_sobre_lo_demas_1_4khz_lu']} LU sobre lo demás y hacen falta {OVER_PRESENCE_LU:g}")
        if row["viento_bajo_la_voz_lu"] < WIND_UNDER_LU:
            refuse(f"frase {number}: el viento queda {row['viento_bajo_la_voz_lu']} LU bajo la voz y hacen falta {WIND_UNDER_LU:g}")
    phrase_gains = [applied(*inner, a, b) for a, b in PHRASES]          # de 200 Hz a 4 kHz, donde la ganancia no depende de lo que suene
    side_gains = [applied(*outer, a, b) for a, b in PHRASES]
    gap, report["antes_de_la_voz_db"] = (fx.RISING[1], PHRASES[0][0]), {}
    for where, (new, old), level in (("el medio", inner, phrase_gains[0]), ("los extremos", outer, side_gains[0])):
        over = report["antes_de_la_voz_db"][where] = round(peak_gain(new, old / fx.music_gain(), *gap) - level, 1)       # contra la música sin curva: ahí la elegida sube
        if over > BEFORE_SLACK_DB:
            refuse(f"antes de la voz la música sube {over} dB más que bajo la primera frase en {where}; como mucho {BEFORE_SLACK_DB:g}")
    heavy = [apertura.weighted(x) for x in (music, chosen["musica"])]
    heavy_gains = [applied(*heavy, a, b) for a, b in PHRASES]
    report["pausas"] = []
    for number, (a, b) in enumerate(PAUSES, 1):
        top = fx.loudest(music, a, b)[0]
        row = {"desde_s": a, "hasta_s": b, "musica_respecto_a_la_voz_lu": round(top - whole_voice, 1),
               "sube_db": round(peak_gain(*inner, a, b) - max(phrase_gains), 1),
               "sube_extremos_db": round(peak_gain(*outer, a, b) - max(side_gains), 1),
               "sube_lu": round(peak_gain(*heavy, a, b) - max(heavy_gains), 1)}
        report["pausas"].append(row)
        if name == ANSWERS:
            if row["sube_db"] < RISE_LU:
                refuse(f"pausa {number}: la música no sube: {row['sube_db']} dB y hacen falta {RISE_LU:g}")
            if number == 1 and not PAUSE_LU[0] <= row["musica_respecto_a_la_voz_lu"] <= PAUSE_LU[1]:
                refuse(f"pausa 1: la música queda a {row['musica_respecto_a_la_voz_lu']} LU de la voz y va entre {PAUSE_LU[0]:g} y {PAUSE_LU[1]:g}")
        else:
            for where, rise in (("en el medio", row["sube_db"]), ("en los extremos", row["sube_extremos_db"])):
                if rise > FLAT_LU:
                    refuse(f"pausa {number}: la música sube {rise} dB {where} y aquí no sube")
    if name != ANSWERS:
        moves = [two - one for one, two in zip(phrase_gains, phrase_gains[1:])]
        report["nivel_fijo_se_mueve_db"] = round(max(phrase_gains) - min(phrase_gains), 2)
        if report["nivel_fijo_se_mueve_db"] > FIXED_MOVE_DB or max(moves) > 0.05:
            refuse(f"la música no se queda a un nivel fijo: de frase a frase lleva {[round(db, 1) for db in phrase_gains]} dB")
    report["viento_sobre_la_musica_al_volver_lu"] = round(fx.lufs(wind, *fx.RISING) - fx.lufs(music, *fx.RISING), 1)
    if report["viento_sobre_la_musica_al_volver_lu"] < fx.OVER_LU:
        refuse(f"antes del {fx.RISING[1]} s el viento va delante: queda {report['viento_sobre_la_musica_al_volver_lu']} LU sobre la música y hacen falta {fx.OVER_LU:g}")
    under_music = report["racha_de_la_caida_bajo_la_musica_lu"] = round(fx.lufs(music, *fx.FALLING) - fx.lufs(wind, *fx.FALLING), 1)
    if not fx.FALLING_LU[0] <= under_music <= fx.FALLING_LU[1]:
        refuse(f"la racha de la caída queda a {under_music} LU de la música y va entre {fx.FALLING_LU[0]:g} y {fx.FALLING_LU[1]:g}")
    dip, when = tribe.quietest(apertura.powers(apertura.weighted(music)), fx.local(fx.UNCUT[0]), fx.local(fx.UNCUT[1]))
    report["musica_mas_callada"] = {"lufs_en_0,3_s": dip, "en_s": round(fx.START + when, 2)}
    if dip < tribe.NEVER_BELOW:
        refuse(f"la música se corta en el {fx.START + when:.2f} s ({dip} LUFS; el suelo, {tribe.NEVER_BELOW:g})")
    moved = [jump(x, y) for x, y in (inner, outer)]
    most, at = max(moved)
    report["salto_mayor"] = {"db_en_100_ms": round(most, 1), "en_s": round(at, 2)}
    if most > STEEPEST * JUMP_S + JUMP_SLACK_DB:
        refuse(f"la música salta {most:.1f} dB en {JUMP_S * 1000:.0f} ms en el {at:.2f} s; como mucho {STEEPEST * JUMP_S + JUMP_SLACK_DB:g}")
    most, at = max(jump(x, y, CUT_S) for x, y in (inner, outer))
    report["salto_mayor_en_20_ms"] = {"db": round(most, 1), "en_s": round(at, 2)}
    if most > CUT_DB:
        refuse(f"la música da un corte: {most:.1f} dB en {CUT_S * 1000:.0f} ms en el {at:.2f} s; como mucho {CUT_DB:g}")
    return report


def check_same(made):
    """Las dos versiones, idénticas fuera de `STRETCH` en la música y en todo lo demás en la muestra entera, y a la misma sonoridad."""
    import numpy as np
    (_, one, first), (_, two, second) = made.values()
    outside = np.ones(fx.FRAMES, bool)
    outside[fx.span_of(*STRETCH)] = False
    for kind in KINDS[1:]:
        where = outside if kind == "musica" else slice(None)
        if np.abs(one[kind][where] - two[kind][where]).max() > 2 ** -23:
            raise SystemExit(f"las dos versiones no son iguales: la pista {kind} cambia fuera del tramo de la voz")
    loud = [report["mezcla_lufs"] for report in (first, second)]
    if abs(loud[0] - loud[1]) > apertura.SAME_LU:
        raise SystemExit(f"las dos mezclas no suenan igual de fuertes: {loud} LUFS")


def mixes(chosen, said_voice):
    """{versión: (mezcla, {clase: suelto}, medidas)}. `chosen`: las pistas de la elegida; `said_voice`: la ventana de la voz, sin nivelar."""
    import numpy as np
    outside = np.ones(fx.FRAMES, bool)
    outside[fx.span_of(PHRASES[0][0] - 0.04, PHRASES[-1][1] + 0.06)] = False
    stray = float(np.abs(said_voice[outside]).max(initial=0))
    if stray > 1e-3:
        raise SystemExit(f"la voz suena fuera de sus frases (pico {20 * math.log10(stray):.0f} dBFS): no es la que se midió")
    voice = said_voice * 10 ** ((VOICE_LUFS - apertura.integrated(apertura.powers(apertura.weighted(said_voice)))) / 20)
    music = chosen["musica"]
    middle_of_music = apertura.banded(music, *apertura.MIDDLE)
    made = {}
    for name in VERSIONS:
        middle, sides = curves(name, gains_for(name, voice, music, middle_of_music))
        check_curves(middle, sides)
        tracks = {"musica": shaped(music, middle_of_music, middle, sides), "viento": chosen["viento"], "grito-y-eco": chosen["grito-y-eco"], "voz": voice}
        slope, at = max(steepest(middle), steepest(sides))
        made[name] = (tracks, {"pendiente_maxima": {"db_por_s": round(slope, 1), "en_s": round(at, 2)},
                               "medio_db": [[round(a, 2), round(db, 1)] for a, db in middle if APPROACH <= a <= BACK_AT],
                               "extremos_db": [[round(a, 2), round(db, 1)] for a, db in sides if APPROACH <= a <= BACK_AT]})
    # Una sola ganancia para todo y para las dos: solo baja, y solo si algún pico no cabe.
    gain = min(0.0, tribe.PEAK + 0.05 - max(apertura.true_peak(sum(tracks.values())) for tracks, _ in made.values()))
    turn = 10 ** (gain / 20)
    out = {}
    for name, (tracks, report) in made.items():
        tracks = {kind: x * turn for kind, x in tracks.items()}
        whole = sum(tracks.values())
        report.update(measure(name, tracks, chosen, said_voice, turn))
        report.update(ganancia_comun_db=round(gain, 2), mezcla_lufs=round(float(apertura.integrated(apertura.powers(apertura.weighted(whole)))), 2))
        out[name] = (whole, tracks, report)
    check_same(out)
    return out


def inside(work):
    from scipy.io import wavfile
    work = Path(work)
    chosen = {kind: sonido.load(work / f"elegida-{kind}.wav")[1] for kind in PARTS}
    reports = {}
    for name, (whole, tracks, report) in mixes(chosen, sonido.load(work / "voz.wav")[1]).items():
        for kind, x in zip(KINDS, (whole, *(tracks[k] for k in KINDS[1:]))):
            wavfile.write(work / f"{fx.track_of(name, kind)}.f64.wav", RATE, x)
        reports[name] = report
    (work / "medidas.json").write_text(json.dumps(reports, ensure_ascii=False))


# --- En el anfitrión ------------------------------------------------------------------------------------------------------------------------------

def check_voice(path, out):
    """Escribe en `out` la ventana de la voz, si sus muestras son las que se midieron. El original solo se lee."""
    if not Path(path).is_file():
        raise SystemExit(f"falta la voz: {path}")
    with wave.open(str(path)) as source:
        if (source.getframerate(), source.getsampwidth(), source.getnchannels()) != (RATE, 3, 2):
            raise SystemExit(f"la voz: {path} no es un WAV estéreo de 48 kHz y 24 bits")
        if source.getnframes() < round(fx.END * RATE):
            raise SystemExit(f"la voz: {path} acaba antes del {fx.END} s")
        source.setpos(round(fx.START * RATE))
        data = source.readframes(fx.FRAMES)
    found = hashlib.sha256(data).hexdigest()
    if found != VOICE_SHA:
        raise SystemExit(f"la voz: entre el {fx.START} y el {fx.END} s {path} ya no es la que se midió ({found[:12]}…)")
    with wave.open(str(out), "wb") as made:
        made.setnchannels(2)
        made.setsampwidth(3)
        made.setframerate(RATE)
        made.writeframes(data)


def check_chosen(folder):
    """{clase: ruta} de las pistas de la elegida, tras comprobar formato, duración, huella y que las tres sueltas suman la mezcla; con su ficha."""
    folder = Path(folder)
    card = folder / "fuentes.json"
    if not card.is_file():
        raise SystemExit(f"la capa elegida: falta {card}")
    pieces = json.loads(card.read_text())["piezas"]
    paths, sources, data = {}, {}, {}
    for kind in fx.KINDS:
        stem = fx.track_of(CHOSEN, kind)
        path = folder / f"{stem}.wav"
        if not path.is_file():
            raise SystemExit(f"la capa elegida: falta {path}")
        raw = eco.read_pcm(path)
        if len(raw) != fx.FRAMES * 6:
            raise SystemExit(f"la capa elegida: {path.name} tiene {len(raw) // 6} muestras y tienen que ser {fx.FRAMES}")
        if pieces.get(stem, {}).get("sha256") != procedencia.file_hash(path):
            raise SystemExit(f"la capa elegida: {path.name} no es el de {card.name}")
        paths[kind], sources[kind], data[kind] = path, pieces[stem]["fuentes"], eco.samples_of(raw)
    off = max(abs(whole - a - b - c) for whole, a, b, c in zip(*(data[kind] for kind in fx.KINDS))) // 256
    if off > 3:                                              # cada pista se redondeó a 24 bits por su cuenta
        raise SystemExit(f"la capa elegida: sus tres pistas no suman la mezcla (se apartan {off} pasos de 24 bits)")
    return paths, sources


def make(out, banks=sonido.BASE, redo=False, chosen=None, voice=VOICE):
    tribe.check_sample(fx.SECONDS, "la capa de la voz", fx.WHOLE)
    fx.check_folder(out, redo, VERSIONS, KINDS, "voz_tribu.py")
    out, banks, catalogue = Path(out).resolve(), Path(banks).resolve(), procedencia.load()
    chosen = Path(chosen or procedencia.BASE / "escuchas/tarkor-efectos/pistas")
    for path, what in ((fx.CLIP, "el clip de la tormenta"), (eco_grito.PICTURE, "el dibujo del niño")):
        if not path.is_file():
            raise SystemExit(f"falta {what}: {path}")
    paths, sources = check_chosen(chosen)
    out.parent.mkdir(parents=True, exist_ok=True)
    with eco.temporary(banks / "trabajo", "voz-") as work, eco.temporary(out.parent, ".nueva-") as new:
        for kind in PARTS:
            shutil.copyfile(paths[kind], work / f"elegida-{kind}.wav")
        check_voice(voice, work / "voz.wav")
        subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{work}:{work}", "-v", f"{Path(__file__).resolve().parent}:/p:ro",
                        sonido.IMAGE, "python3", "-I", "/p/voz_tribu.py", "dentro", "--trabajo", str(work)], check=True)
        reports, pieces, tracks = json.loads((work / "medidas.json").read_text()), {}, new / "pistas"
        tracks.mkdir()
        spoken = {}
        for name, report in reports.items():
            for kind in KINDS:
                wav = tracks / f"{fx.track_of(name, kind)}.wav"
                arreglos.ffmpeg("-i", work / f"{fx.track_of(name, kind)}.f64.wav", "-ar", RATE, "-c:a", "pcm_s24le", wav)
                if kind == "voz":
                    spoken[wav.stem] = procedencia.file_hash(wav)
                else:                                        # la voz no sale del catálogo: en la mezcla van las fuentes de lo demás
                    pieces[wav.stem] = {"sha256": procedencia.file_hash(wav), "fuentes": sources[kind], "composicion": procedencia.OWN}
            wav, mp4 = tracks / f"{name}.wav", new / f"{name}.mp4"
            fx.video(name, wav, work, mp4, fx.CLIP, labels_of(name))
            found, _ = defectos.defect_problems(wav, {"silencios": [], "final": "cola"}, eco.read_pcm(wav), None)
            report.update(mezcla=sonido.loudness(wav), mp4=sonido.loudness(mp4), defectos=found,
                          rotulos=[[round(a + fx.START, 2), round(b + fx.START, 2), t] for a, b, t in labels_of(name)])
            if found:
                raise SystemExit(f"{name}: " + "; ".join(found))
            fx.check_peak(name, report["mezcla"], report["mp4"])
        for kind in ("mezcla", "mp4"):
            check_loudness([report[kind]["lufs"] for report in reports.values()], kind)
        ids = {s for piece in pieces.values() for s in piece["fuentes"]}
        card = {"piezas": pieces, "creditos": procedencia.credits(ids, catalogue),
                "licencias": {s: {k: catalogue["fuentes"][s][k] for k in ("nombre", "autor", "licencia", "url")} for s in sorted(ids)},
                "voz": {"que_es": "la voz cerrada del narrador, de galivelop-video-generator; no es una grabación del catálogo",
                        "sha256_de_las_muestras_de_la_ventana": VOICE_SHA, "pistas": spoken}}
        problems, _ = procedencia.delivery_problems(card, catalogue)
        if problems:
            raise SystemExit("procedencia:\n- " + "\n- ".join(problems))
        for file, data in (("medidas.json", reports), ("fuentes.json", card)):
            (tracks / file).write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
        new.chmod(0o755)
        fx.check_folder(out, redo, VERSIONS, KINDS, "voz_tribu.py")
        tribu.swap(new, out)
    return reports


def check_loudness(loud, what):
    if max(loud) - min(loud) > apertura.SAME_LU + 1e-9:
        raise SystemExit(f"las dos versiones no suenan igual de fuertes en {what}: {loud} LUFS")


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("orden", choices=("hacer", "dentro"))
    parser.add_argument("--base", default=str(sonido.BASE))
    parser.add_argument("--salida")
    parser.add_argument("--trabajo")
    parser.add_argument("--rehacer", action="store_true", help="sustituye lo que ya haya en --salida")
    args = parser.parse_args(argv)
    if args.orden == "dentro":
        inside(args.trabajo)
        return 0
    if not args.salida:
        parser.error("hacer necesita --salida")
    for name, report in make(args.salida, args.base, args.rehacer).items():
        print(name, json.dumps({k: v for k, v in report.items() if k not in ("rotulos", "medio_db", "extremos_db")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
