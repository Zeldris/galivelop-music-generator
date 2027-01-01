#!/usr/bin/env python3
"""Prueba de sonidos de tribu para la apertura de Tarkor (GVMG-94): dos paletas, para que la persona diga «esto es un orco» o «esto no». No es una pieza.

  python3 sonidos_tribu.py hacer --salida <carpeta fuera del repo> [--rehacer]

Deja `1-piel-y-aliento.mp4`, `2-hueso-y-garganta.mp4` y `pistas/` (cada mezcla, cada lecho sin voz y cada sonido suelto; `medidas.json` y `fuentes.json`).
Cada sonido entra delante un compás, con su rótulo, y se queda detrás; luego todos juntos, y al final una frase de Gorhorn con el lecho más bajo, sin cortarse.
La mezcla corre dentro de la imagen del muestreador, sin red. No se inventa ningún sonido: todo es grabado o son los gritos ya entregados.
"""
import argparse
import json
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))     # dentro de la imagen se corre con -I
import apertura  # noqa: E402
import apertura_tiempos  # noqa: E402
import arreglos  # noqa: E402
import defectos  # noqa: E402
import direccion  # noqa: E402
import eco  # noqa: E402
import frases  # noqa: E402
import marcha  # noqa: E402
import orquesta  # noqa: E402
import procedencia  # noqa: E402
import sonido  # noqa: E402
import tonos  # noqa: E402
import tribu  # noqa: E402

RATE, BEAT, LEAD_S = sonido.RATE, orquesta.BEAT, 0.25        # 110 pulsos; lo que se espera antes del primer golpe
TOGETHER, UNDER, BACK, END = 20, 28, 36, 40                  # pulsos: todos juntos, debajo de la voz, vuelve a subir y golpe final
SECONDS = 24.5
VOICE_AT = round(LEAD_S + UNDER * BEAT + 0.35, 2)
VOICE = "01.wav"
FRAMES = round(SECONDS * RATE)
LUFS, PEAK = -16.0, apertura.MIX_PEAK - apertura.PEAK_SPARE
BEHIND_DB = -13.0                                            # el sonido que ya se presentó, detrás del que entra
UNDER_LU = -11.5                                             # el lecho respecto a la voz
UNDER_RANGE = (-13.0, -10.0)
SOLO_SPREAD_LU = 2.0
NEVER_BELOW = -45.0                                          # LUFS en 0,3 s: por debajo, se diría que la música se ha cortado
ROOM_DB = -13.0
GIANT, WOOD = tribu.GIANT, "vcsl/Idiophones/Struck Idiophones"
DIDG = "vcsl/Aerophones/Lip Aerophones/Didgeridoo/Didgeridoo1_"
BREATH, STEPS, JAW = "respiracion-monstruo", "pisadas-grupo", "quijada-hueso"
FILES = {name: f"freesound_{number}.mp3" for name, number in ((BREATH, 574208), (STEPS, 758223), (JAW, 880100))}

# Trozo: ([(archivo o grabación, desde, hasta)], velocidad: menos de 1 es más grave y más lento, paso alto y paso bajo en Hz, s que tarda en llegar a su fuerza;
# con 0, es un golpe y se corta justo donde rompe)
GRAINS = {
    "pie": ([(STEPS, a, b) for a, b in ((0.21, 0.50), (3.21, 3.50), (5.21, 5.40), (8.40, 8.62), (12.29, 12.60), (15.02, 15.32))], 0.55, 45, 1500, 0),
    "echa": ([(BREATH, a, b) for a, b in ((22.10, 22.98), (24.20, 25.10), (27.27, 27.98), (29.48, 30.28))], 1.0, 70, 6000, 0.12),
    "coge": ([(BREATH, 17.38, 18.26)], 1.25, 150, 5000, 0.30),
    "madera grave": ([(f"{WOOD}/Slit Drum/LogDrumLo_MedM_v{v}_rr1_Sum.wav", 0, 1) for v in (2, 3)], 0.85, 60, 4000, 0),
    "madera aguda": ([(f"{WOOD}/Slit Drum/LogDrumHi_MedM_v{v}_rr1_Sum.wav", 0, 1) for v in (2, 3)], 1.0, 60, 4000, 0),
    "palo": ([(f"{GIANT}/EthnicLargeStick_rimshot_{i}.wav", 0, 0.6) for i in (1, 2, 3)], 0.6, 100, 2800, 0),
    "diente": ([(JAW, a, b) for a, b in ((24.05, 24.22), (29.26, 29.38), (40.27, 40.46), (42.06, 42.25), (46.75, 46.92))], 0.9, 90, 5000, 0),
    "dientes": ([(JAW, a, b) for a, b in ((26.62, 27.32), (28.17, 28.76), (29.40, 29.88))], 0.9, 90, 5000, 0),
    "semillas": ([(f"{WOOD}/Shaker, Large/LShaker_{n}_Mid.wav", 0, 0.5) for n in ("Hit_rr1", "Shake1D_rr2", "Hit_rr2", "Shake1D_rr3")], 0.6, 200, 3500, 0.02),
    "carraca": ([(f"{WOOD}/Ratchet/Ratchet{n}_Mid.wav", 0, 0.4) for n in ("1_Crank_rr1", "2_Crank_v1_rr1", "1_Crank_rr3")], 0.5, 200, 3500, 0),
    "zumbido": ([(f"{DIDG}Sus3_Main.wav", 1.0, 3.2)], 0.9, 50, 1800, 0.05),
    "ladrido": ([(f"{DIDG}Bark1_Main_rr3.wav", 0, 0.46), (f"{DIDG}Phrase5_Main.wav", 3.33, 3.80), (f"{DIDG}Phrase5_Main.wav", 0.59, 0.96)], 0.85, 50, 1800, 0.03),
}


def feet(*beats):
    """La tribu pisa casi a la vez: seis pies por golpe, a los dos lados."""
    return [("pie", b + late, db, pan) for b in beats for late, db, pan in ((0, 0, -.1), (.02, -2, .5), (.035, -2, -.6), (.055, -4, .8), (.06, -4, -.85), (.03, -3, .15))]


def shout(beat, *takes, db=0):
    return [(take, beat, db - 2 * (i > 0), pan) for i, (take, pan) in enumerate(zip(takes, (-.15, .45, -.5, .25)))]


# Sonido: rótulo, clase, dB cuando suenan todos, y sus dos compases de 4 pulsos (se alternan): (tambor o trozo, pulso, dB, posición).
PALETTES = {
    "1-piel-y-aliento": (
        ("tambor de piel, a mano", -3, (
            [("mano", b, db, p) for b, db, p in ((0, 0, -.1), (.5, -7, .2), (.75, -4, -.2), (1, -2, .1), (1.5, 0, -.1), (2, -6, .2), (2.25, -5, -.2), (2.5, -1, .1), (3, -2, -.1), (3.25, -7, .2), (3.5, -2, -.2), (3.75, -4, .2))],
            [("mano", b, db, p) for b, db, p in ((0, 0, -.1), (.25, -6, .2), (.75, -3, -.2), (1.25, -4, .1), (1.5, 0, -.1), (2, -2, .2), (2.5, -1, -.2), (2.75, -5, .1), (3, 0, -.1), (3.5, -2, .2), (3.75, -3, -.2))])),
        ("tambor grande, con maza", 0, (
            [(d, b, db, 0) for b, db in ((0, 0), (.75, -5), (1.5, -1), (2, -3), (3, -1), (3.5, -4)) for d in (("maza", "bombo") if db > -4 else ("maza",))],
            [(d, b, db, 0) for b, db in ((0, 0), (1, -4), (1.5, -1), (2.25, -4), (2.5, -2), (3, 0), (3.5, -3), (3.75, -4)) for d in (("maza", "bombo") if db > -3 else ("maza",))])),
        ("tambor de marco", -4, (
            [("marco", b, db, .35) for b, db in ((0, 0), (.5, -4), (1, -1), (1.25, -6), (1.5, -3), (2, 0), (2.75, -3), (3, -1), (3.5, -2))],
            [("marco", b, db, .35) for b, db in ((0, 0), (.5, -4), (.75, -5), (1, -1), (1.75, -3), (2, 0), (2.5, -3), (3, -1), (3.25, -5), (3.5, -2))])),
        ("pisadas de la tribu", -3, (feet(0, 1, 2, 3, 3.5), feet(0, 1, 2, 2.5, 3))),
        ("respiración de la tribu", -2, (
            [(g, b + late, db + less, pan) for g, b, db in (("echa", 0, 0), ("coge", 1, -5), ("echa", 2, 0), ("coge", 3, -5)) for late, less, pan in ((0, 0, 0), (.05, -5, -.7), (.08, -6, .7))],) * 2),
    ),
    "2-hueso-y-garganta": (
        ("palos y madera hueca", -1, (
            [("madera grave", b, db, -.2) for b, db in ((0, 0), (1.5, -1), (2.5, -2), (3, -3))] + [("madera aguda", b, db, .2) for b, db in ((.75, -3), (1, -4), (2, -2), (3.5, -2), (3.75, -4))]
            + [("palo", b, db, .1) for b, db in ((0, -5), (1.5, -5), (3, -5))],
            [("madera grave", b, db, -.2) for b, db in ((0, 0), (.75, -3), (1.5, -1), (3, -1))] + [("madera aguda", b, db, .2) for b, db in ((.5, -4), (1, -3), (2, -2), (2.25, -4), (2.5, -2), (3.5, -2))]
            + [("palo", b, db, .1) for b, db in ((0, -5), (1.5, -5), (2.5, -5), (3, -5))])),
        ("hueso: una quijada", -4, (
            [("diente", b, db, -.4) for b, db in ((0, 0), (.5, -3), (.75, -2), (1.5, 0), (2, -2), (2.5, -1), (2.75, -3))] + [("dientes", 3, 1, -.3), ("dientes", 1, -3, -.5)],
            [("diente", b, db, -.4) for b, db in ((0, 0), (.25, -3), (.75, -1), (1.5, 0), (2.5, 0), (3, -2), (3.5, -1))] + [("dientes", 2, 0, -.3)])),
        ("carraca y semillas", -6, (
            [("semillas", b / 2, 0 if b % 2 else -4, .5) for b in range(8)] + [("carraca", 1.5, 0, .3), ("carraca", 3.5, 0, .3), ("carraca", 3.75, -3, .3)],
            [("semillas", b / 2, 0 if b % 2 else -4, .5) for b in range(8)] + [("carraca", .5, -1, .3), ("carraca", 2.5, 0, .3)])),
        ("didyeridú", -1, (
            [("zumbido", b, -5, 0) for b in (0, 2)] + [("ladrido", b, db, 0) for b, db in ((0, 0), (.75, -4), (1.5, -1), (2.5, 0), (3.5, -2))],
            [("zumbido", b, -5, 0) for b in (0, 2)] + [("ladrido", b, db, 0) for b, db in ((0, 0), (1, -3), (1.5, -1), (2, -3), (3, 0), (3.5, -3))])),
        ("gritos de la tribu", 0, (
            shout(0, "tugh-m-01", "tugh-f-01", "tugh-m-03", "tugh-f-04") + shout(1, "tugh-m-04", db=-5) + shout(1.5, "tugh-f-02", "tugh-m-02", db=-3) + shout(2.5, "tugh-m-03", "tugh-f-03", "tugh-m-01", "tugh-f-01"),
            shout(.5, "tugh-m-04", db=-4) + shout(1, "tugh-m-01", "tugh-f-04", "tugh-m-03", "tugh-f-01") + shout(2, "tugh-f-03", "tugh-m-02", db=-2))),
    ),
}
LAST = {"1-piel-y-aliento": {"respiración de la tribu": [("echa", 0, 0, 0), ("echa", .05, -4, -.7), ("echa", .08, -5, .7)]},
        "2-hueso-y-garganta": {"gritos de la tribu": shout(0, "rokthar-m-02", "rokthar-f-02", "rokthar-m-04", "rokthar-f-04")}}
HUSHED = ("respiración de la tribu", "gritos de la tribu")   # callan mientras habla: un jadeo bajo la voz parecería suyo, y los gritos la tapan
SHOUT_ENDS = UNDER - 1.5                                     # el último pulso en que puede romper un grito antes de la voz


def second(beat):
    return LEAD_S + beat * BEAT


def hits_of(name):
    """{rótulo: [(tambor, trozo o toma, pulso, dB, posición)]} de los 40 pulsos, con el golpe final."""
    out = {}
    for i, (label, _, bars) in enumerate(PALETTES[name]):
        mine = []
        for bar in range(i, END // 4):
            if label in HUSHED and UNDER <= bar * 4 < BACK:
                continue
            mine += [(what, bar * 4 + b, db, pan) for what, b, db, pan in bars[(bar - i) % 2]]
        last = LAST[name].get(label) or [(what, b, db, pan) for what, b, db, pan in bars[0] if b < .1]
        out[label] = mine + [(what, END + b, db, pan) for what, b, db, pan in last]
    return out


def labels_of(name):
    """[(desde, hasta, rótulo)] de lo que se lee en pantalla; lo último, hasta el final."""
    solo = [(second(4 * i), second(4 * i + 4), label) for i, (label, *_) in enumerate(PALETTES[name])]
    return [(0.0, solo[0][1], solo[0][2]), *solo[1:], (second(TOGETHER), second(UNDER), "todos juntos"),
            (second(UNDER), second(BACK), "bajo la voz: baja, no se corta"), (second(BACK), SECONDS, "vuelve a subir")]


def has_motif(hits):
    """¿Suenan los tres golpes reservados (Q-54)? Con la vara de `frases.py`, contando como bombo todo lo que no es un grito."""
    return any(frases.has_motif([(low, 100 + 4 * db, second(beat)) for what, beat, db, _ in hits if what not in marcha.SHOUTS and (low == "bombo" or what == low)])
               for low in ("bombo", *tribu.DRUMS))


def check_score():
    for name, sounds in PALETTES.items():
        if len(sounds) * 4 != TOGETHER:
            raise ValueError(f"{name}: tienen que entrar {TOGETHER // 4} sonidos, uno por compás")
        for label, hits in hits_of(name).items():
            if any(what not in tribu.DRUMS and what not in GRAINS and what not in marcha.SHOUTS for what, *_ in hits):
                raise ValueError(f"{name}, {label}: hay algo que no es percusión, trozo grabado ni grito entregado")
            if has_motif(hits):
                raise ValueError(f"{name}, {label}: suenan los tres golpes del motivo reservado (Q-54)")
            if any(what in marcha.SHOUTS and SHOUT_ENDS < beat < BACK for what, beat, *_ in hits):
                raise ValueError(f"{name}, {label}: un grito cae bajo la voz")


# --- Dentro de la imagen --------------------------------------------------------------------------------------------------------------------------

def grain(folder, base, name, which, used):
    """Un trozo a 48 kHz y a nivel 1 en sus 0,15 s más fuertes, con los bordes fundidos."""
    import numpy as np
    from scipy.signal import butter, resample_poly, sosfiltfilt
    cuts, speed, low, high, _ = GRAINS[name]
    source, start, end = cuts[which % len(cuts)]
    path = Path(folder) / f"{source}.wav" if source in FILES else Path(base) / "bancos" / source
    used.add(source)
    rate, x = sonido.load(path)
    ratio = Fraction(RATE / (rate * speed)).limit_denominator(400)
    x = resample_poly(x[round(start * rate):round(end * rate)].mean(1), ratio.numerator, ratio.denominator)
    x = sosfiltfilt(butter(2, [low, high], "band", fs=RATE, output="sos"), x)
    strike = GRAINS[name][4] == 0
    if strike:
        x = x[max(0, int(np.argmax(np.abs(x) > 0.3 * np.abs(x).max())) - round(0.004 * RATE)):]
    into, out = round((0.004 if strike else 0.012) * RATE), min(round(0.06 * RATE), len(x) // 3)
    x[:into] *= np.linspace(0, 1, into)
    x[-out:] *= np.linspace(1, 0, out) ** 2
    x = marcha.even(np.pad(x, (0, max(0, round(0.2 * RATE) - len(x)))))
    top = tribu.ROUND * (1 if strike else 1.6)               # el pico, redondeado como en los tambores: sin esto, un golpe seco obliga a bajar lo demás
    x = top * np.tanh(x / top)
    return sosfiltfilt(butter(2, high, "low", fs=RATE, output="sos"), x)          # al redondearlo nacen agudos: un chasquido en cada pisada


def stem(folder, base, shouts, hits, hall, used):
    import numpy as np
    count, taken = {}, {}
    drums = [(what, 100 + 4 * db, second(beat), pan, 0.0) for what, beat, db, pan in hits if what in tribu.DRUMS]     # 4 de fuerza, 1 dB; elige también la toma
    out = eco.hit_buses(Path(base), drums, FRAMES, float("inf"), taken)[0][0]
    used.update(path for paths in taken.values() for path in paths)
    for what, beat, db, pan in hits:
        if what in tribu.DRUMS:
            continue
        if what in marcha.SHOUTS:
            x, before = sonido.load(Path(shouts) / f"{what}-grave.wav")[1][:, 0], marcha.SHOUTS[what]
            x = marcha.even(x) if what in marcha.WHOLE else marcha.level_syllables(x, round(before * RATE))
            used.add(f"{what}-grave.wav")
            beat += 0.05 * (abs(pan) > .2)                   # una tribu no rompe a la vez
        else:
            count[what] = count.get(what, -1) + 1
            x, before = grain(folder, base, what, count[what], used), GRAINS[what][4]
        at, angle = max(0, round((second(beat) - before) * RATE)), (pan + 1) * np.pi / 4
        x = x[:FRAMES - at]
        out[at:at + len(x)] += x[:, None] * np.array([np.cos(angle), np.sin(angle)]) * 2 ** 0.5 * 10 ** (db / 20)
    return out + eco.wet(out, hall) * 10 ** (ROOM_DB / 20)


def curve(points):
    """Ganancia por muestra, en veces, de unos puntos (segundo, dB) unidos por medio coseno."""
    import numpy as np
    t, db = np.arange(FRAMES) / RATE, np.full(FRAMES, float(points[0][1]))
    for (a, one), (b, two) in zip(points, points[1:]):
        inside = t >= a
        db[inside] = one + (two - one) * (0.5 - 0.5 * np.cos(np.pi * np.clip((t[inside] - a) / max(b - a, 1e-6), 0, 1)))
    return 10 ** (db / 20)


def quietest(blocks, start, end):
    """El hueco más bajo: (LUFS, segundo) de los 0,3 s más callados."""
    import numpy as np
    power = np.convolve(blocks[round(start * 100):round(end * 100)], np.ones(30) / 30, "valid")
    at = int(power.argmin())
    return round(-0.691 + 10 * float(np.log10(max(power[at], 1e-12))), 1), round(start + at / 100, 2)


def mix(name, folder, base, shouts, voice):
    """(mezcla, lecho, {rótulo: suelto}, medidas): sin limitador ni compresor; solo ganancias."""
    import numpy as np
    hall, used, bed, alone, report = orquesta.rooms()["grande"], set(), np.zeros((FRAMES, 2)), {}, {"sonidos": {}}
    spoken = VOICE_AT + len(voice) / RATE
    for i, (label, weight, _) in enumerate(PALETTES[name]):
        mine, start = set(), second(4 * i)
        x = stem(folder, base, shouts, hits_of(name)[label], hall, mine)
        x *= 10 ** (-apertura.level(apertura.powers(apertura.weighted(x)), (start, start + 4 * BEAT)) / 20) * 10 ** (LUFS / 20)
        alone[label] = x
        enter, all_in = second(4 * i + 4), second(TOGETHER)
        behind = [] if enter >= all_in else [(enter - .1, 0), (enter + .05, BEHIND_DB), (all_in - .1, BEHIND_DB)]
        bed += x * curve([(0, 0), *behind, *([] if behind else [(all_in - .1, 0)]), (all_in + .02, weight - 3)])[:, None]
        used |= mine
        report["sonidos"][label] = {"entra_en_s": round(start, 2), "muestras": sorted(mine)}
    bed = eco.faded(bed, (SECONDS - 1.3, SECONDS))
    blocks = apertura.powers(apertura.weighted(bed))
    together = apertura.level(blocks, (second(TOGETHER), second(UNDER)))
    bed *= curve([(0, 0), (second(TOGETHER) - .1, 0), (second(TOGETHER), LUFS + 1.5 - together)])[:, None]
    speech = np.zeros((FRAMES, 2))
    at = round(VOICE_AT * RATE)
    speech[at:at + len(voice)] = voice
    speech *= 10 ** ((LUFS + 1 - apertura.level(apertura.powers(apertura.weighted(speech)), (VOICE_AT, spoken))) / 20)
    now = apertura.level(apertura.powers(apertura.weighted(bed)), (VOICE_AT, spoken))
    down = LUFS + 1 + UNDER_LU - now
    bed *= curve([(0, 0), (VOICE_AT - .4, 0), (VOICE_AT - .02, down), (spoken - .05, down), (spoken + .4, 0)])[:, None]
    whole = bed + speech
    gain = min(LUFS - apertura.integrated(apertura.powers(apertura.weighted(whole))), PEAK - apertura.true_peak(whole))
    whole, bed, speech = (x * 10 ** (gain / 20) for x in (whole, bed, speech))
    low, clear = apertura.powers(apertura.weighted(bed)), apertura.powers(apertura.weighted(speech))
    for i, label in enumerate(alone):
        report["sonidos"][label]["lufs_al_entrar"] = round(apertura.level(low, (second(4 * i), second(4 * i + 4))), 1)
        tones = tonos.summary(tonos.find(alone[label].mean(1), RATE))
        body = alone[label][round(second(4 * i) * RATE):round(second(4 * i + 4) * RATE)]
        report["sonidos"][label].update(tonos=tones, bandas=sonido.shares(body, RATE))
    dip = quietest(low, LEAD_S, second(END))
    presence = [apertura.level(apertura.powers(apertura.weighted(apertura.banded(x, *apertura.PRESENCE))), (VOICE_AT, spoken)) for x in (speech, bed)]
    tv = apertura.level(apertura.powers(apertura.weighted(bed - apertura.banded(bed, (-2, -1), (140, 160)))), (second(TOGETHER), second(UNDER)))
    report.update(juntos_lufs=round(apertura.level(low, (second(TOGETHER), second(UNDER))), 1), juntos_sin_graves_lufs=round(tv, 1), juntos_bandas=sonido.shares(bed[round(second(TOGETHER) * RATE):round(second(UNDER) * RATE)], RATE),
                  voz_s=[VOICE_AT, round(spoken, 2)], voz_lufs=round(apertura.level(clear, (VOICE_AT, spoken)), 1),
                  lecho_bajo_la_voz_lu=round(apertura.level(low, (VOICE_AT, spoken)) - apertura.level(clear, (VOICE_AT, spoken)), 1),
                  voz_sobre_lecho_1_a_4_khz_lu=round(presence[0] - presence[1], 1), lecho_mas_callado={"lufs_en_0,3_s": dip[0], "en_s": dip[1]},
                  tonos=tonos.summary(tonos.find(bed.mean(1), RATE)), ganancia_db=round(gain, 2))
    solos = [s["lufs_al_entrar"] for s in report["sonidos"].values()]
    if dip[0] < NEVER_BELOW:
        raise SystemExit(f"{name}: la música se corta en el {dip[1]} s ({dip[0]} LUFS)")
    if not UNDER_RANGE[0] <= report["lecho_bajo_la_voz_lu"] <= UNDER_RANGE[1]:
        raise SystemExit(f"{name}: el lecho queda a {report['lecho_bajo_la_voz_lu']} LU de la voz")
    if max(solos) - min(solos) > SOLO_SPREAD_LU:
        raise SystemExit(f"{name}: los sonidos sueltos no suenan igual de fuerte: {solos}")
    return whole, bed, alone, report


def inside(base, folder):
    from scipy.io import wavfile
    folder, reports = Path(folder), {}
    voice = sonido.load("/voz/" + VOICE)[1]
    for name in PALETTES:
        whole, bed, alone, reports[name] = mix(name, folder, base, "/gritos", voice)
        tracks = {name: whole, f"{name}-sin-voz": bed, **{f"{name}-suelto-{i}": x * .5 for i, x in enumerate(alone.values(), 1)}}
        for track, x in tracks.items():
            wavfile.write(folder / f"{track}.f64.wav", RATE, x)
        reports[name]["pistas"] = list(tracks)
    (folder / "medidas.json").write_text(json.dumps(reports, ensure_ascii=False))


# --- En el anfitrión ------------------------------------------------------------------------------------------------------------------------------

def picture(name, wav, folder, mp4, labels, seconds):
    """Fondo liso y el rótulo de lo que suena, grande y en el centro. `labels`: [(desde, hasta, rótulo)]."""
    def text(i, words, size, y, color, when=""):
        file = Path(folder) / f"rotulo-{i}.txt"
        file.write_text(words, encoding="utf-8")
        return f"drawtext=fontfile={eco.FONT}:textfile={file}:expansion=none:fontsize={size}:fontcolor={color}:x=(w-text_w)/2:y={y}{when}"
    number, title = name.split("-", 1)
    parts = [text("titulo", f"{number} · {title.replace('-', ' ')}", 44, 90, "0xC8A878")]
    parts += [text(i, label, 72, "(h-text_h)/2", "white", f":enable='gte(t,{a:.3f})*lt(t,{b:.3f})'") for i, (a, b, label) in enumerate(labels)]
    arreglos.ffmpeg("-f", "lavfi", "-i", f"color=c=0x1A1410:s=1280x720:r=30:d={seconds}", "-i", wav, "-vf", ",".join(parts), "-c:v", "libx264", "-preset", "veryfast",
                    "-crf", 18, "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", "-t", seconds, "-movflags", "+faststart", mp4)


def sources_of(used, catalogue):
    found = {s if s in FILES else "qwen3-tts" if s.endswith("-grave.wav") else s.split("/")[0] for s in used}
    if found - set(catalogue["fuentes"]):
        raise SystemExit(f"procedencia: no están en el catálogo: {', '.join(sorted(found - set(catalogue['fuentes'])))}")
    return [s for s in catalogue["fuentes"] if s in found]


def outputs(names):
    """Todo lo que escribe una prueba desde `--salida`; `names`: {vídeo: sus pistas}."""
    return {"pistas", "pistas/medidas.json", "pistas/fuentes.json", *(f"{name}.mp4" for name in names),
            *(f"pistas/{track}.wav" for tracks in names.values() for track in tracks)}


def only_ours(out, redo, ours, what):
    """`--salida` se sustituye entera: fuera del repo y, mirando el árbol entero, solo con lo de `ours`."""
    sonido.check_outside_repo(out)
    out = Path(out).resolve()
    if not out.exists():
        return
    there = {str(p.relative_to(out)) for p in out.rglob("*")} if out.is_dir() else set()
    if not out.is_dir() or there - ours:
        raise SystemExit(f"en {out} hay cosas que no son de {what} ({', '.join(sorted(there - ours)) or 'no es una carpeta'}): elige otra carpeta")
    if there and not redo:
        raise SystemExit(f"en {out} ya hay una prueba: para sustituirla, --rehacer")


def check_folder(out, redo=False):
    names = {name: [name, f"{name}-sin-voz", *(f"{name}-suelto-{i}" for i in range(1, len(sounds) + 1))] for name, sounds in PALETTES.items()}
    only_ours(out, redo, outputs(names), "sonidos_tribu.py")


def check_sample(seconds, what):
    """Ninguna prueba pasa de muestra: como mucho, la mitad de la apertura (docs/ddd.md § 4)."""
    whole = apertura_tiempos.SECONDS
    if not direccion.fits(seconds, whole):
        raise SystemExit(f"{what} no se genera: dura {seconds:g} s y la apertura, {whole:g}; una muestra dura {direccion.sample_limit(whole)}")


def make(out, base=sonido.BASE, redo=False):
    check_sample(SECONDS, "la prueba de sonidos de tribu (ya se escuchó y está cerrada)")
    check_score()
    check_folder(out, redo)
    out, base, catalogue = Path(out).resolve(), Path(base).resolve(), procedencia.load()
    voice = apertura.VOICE_FOLDER / VOICE
    apertura.pcm_of(voice, "la voz")
    out.parent.mkdir(parents=True, exist_ok=True)
    with eco.temporary(base / "trabajo", "sonidos-") as work, eco.temporary(out.parent, ".nueva-") as new:
        for source, file in FILES.items():
            path = procedencia.BASE / "efectos" / file
            if not path.is_file() or procedencia.file_hash(path) != catalogue["fuentes"][source]["sha256"]:
                raise SystemExit(f"{path}: falta o no es la grabación del catálogo ({source})")
            sonido.to_wav(path, work / f"{source}.wav")
        subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{base}:{base}:ro", "-v", f"{work}:{work}", "-v", f"{marcha.VOICES}:/gritos:ro",
                        "-v", f"{voice.parent}:/voz:ro", "-v", f"{Path(__file__).resolve().parent}:/p:ro", sonido.IMAGE, "python3", "-I", "/p/sonidos_tribu.py", "dentro",
                        "--base", str(base), "--trabajo", str(work)], check=True)
        reports, pieces, tracks = json.loads((work / "medidas.json").read_text()), {}, new / "pistas"
        tracks.mkdir()
        for name, report in reports.items():
            used = {s for sound in report["sonidos"].values() for s in sound["muestras"]}
            for track in report.pop("pistas"):
                wav = tracks / f"{track}.wav"
                arreglos.ffmpeg("-i", work / f"{track}.f64.wav", "-ar", RATE, "-c:a", "pcm_s24le", wav)
                pieces[track] = {"sha256": procedencia.file_hash(wav), "fuentes": sources_of(used, catalogue), "composicion": procedencia.OWN}
            wav, mp4 = tracks / f"{name}.wav", new / f"{name}.mp4"
            picture(name, wav, work, mp4, labels_of(name), SECONDS)
            found, _ = defectos.defect_problems(wav, {"silencios": [], "final": "cola"}, eco.read_pcm(wav), None)
            report.update(mezcla=sonido.loudness(wav), mp4=sonido.loudness(mp4), defectos=found, rotulos=[[round(a, 2), round(b, 2), label] for a, b, label in labels_of(name)])
            if found:
                raise SystemExit(f"{name}: " + "; ".join(found))
            if max(report["mezcla"]["pico"], report["mp4"]["pico"]) > apertura.MIX_PEAK or abs(report["mezcla"]["lufs"] - LUFS) > .3:
                raise SystemExit(f"{name}: {report['mezcla']} y en el mp4 {report['mp4']}; tienen que ser {LUFS} LUFS y como mucho {apertura.MIX_PEAK} dBTP")
        ids = {s for piece in pieces.values() for s in piece["fuentes"]}
        card = {"piezas": pieces, "creditos": procedencia.credits(ids, catalogue), "licencias": {s: {k: catalogue["fuentes"][s][k] for k in ("nombre", "autor", "licencia", "url")} for s in sorted(ids)}}
        problems, _ = procedencia.delivery_problems(card, catalogue)
        if problems:
            raise SystemExit("procedencia:\n- " + "\n- ".join(problems))
        card["voz"] = "La frase de las mezclas es la voz cerrada que entregó galivelop-voice-generator: no es de este taller."
        for file, data in (("medidas.json", reports), ("fuentes.json", card)):
            (tracks / file).write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
        new.chmod(0o755)
        check_folder(out, redo)
        tribu.swap(new, out)
    return reports


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("orden", choices=("hacer", "dentro"))
    parser.add_argument("--base", default=str(sonido.BASE))
    parser.add_argument("--salida")
    parser.add_argument("--trabajo")
    parser.add_argument("--rehacer", action="store_true", help="sustituye lo que ya haya en --salida")
    args = parser.parse_args(argv)
    if args.orden == "dentro":
        inside(args.base, args.trabajo)
        return 0
    if not args.salida:
        parser.error("hacer necesita --salida")
    for name, report in make(args.salida, args.base, args.rehacer).items():
        print(name, json.dumps({k: v for k, v in report.items() if k not in ("sonidos", "rotulos")}, ensure_ascii=False))
        for label, sound in report["sonidos"].items():
            print(f"  {sound['entra_en_s']:5.2f} s {sound['lufs_al_entrar']:6.1f} LUFS  tonos {sound['tonos']['cuantos']:3} ({sound['tonos']['se_deslizan']} se deslizan)  "
                  + " ".join(f"{v:6.1f}" for v in sound["bandas"].values()) + f"  {label}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
