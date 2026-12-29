#!/usr/bin/env python3
"""La música de 18 s de la muestra de tráiler del faro (P-a3dayv, GVMG-87), en dos candidatas con instrumentos grabados.

  python3 faro_trailer.py comprobar [--base <carpeta>]
  python3 faro_trailer.py hacer --salida <carpeta> [--base <carpeta>] [--rehacer]

No es una entrega: elige la persona tras la Escucha. 100 pulsos por minuto con el primero en el 0; las marcas de la Petición caen en pulsos. Lo escrito va en
segundos: los golpes, sin ninguna desviación de mano. El silencio del 13,2 al 14,4 es cero digital: lo de antes se corta ahí y lo de después se toca aparte.
Sin limitador (los golpes grabados se redondean uno a uno, como en `tribu.py`). `--salida` va fuera del repo. Dirección: `docs/tasks/P-a3dayv.md`.
"""
import argparse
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
FINGERPRINT = "f9073867"                        # la huella de las marcas que trae la Petición
MARKS = ((0.0, "noche"), (4.8, "enciende"), (7.2, "cerca"), (9.6, "linterna"), (10.8, "mar"), (12.0, "chispas"), (13.2, "oscuro"), (14.4, "final"))
HITS = (4.8, 7.2, 9.6, 10.8, 12.0, 14.4)        # donde tiene que oírse un ataque, ±0,03 s
SILENCE = (13.2, 14.4)
PEAK_MARK = 12.0
TOLERANCE = 0.03
CUT_S = 0.06                                    # rampa del corte antes del silencio
FADE_FROM = 16.0                                # desde aquí el golpe final baja además por un fundido, hasta el 18
TRUE_PEAK = -1.3                                # dBTP a los que se lleva cada mezcla; el tope de la Petición es -1
FINAL_UNDER_DB = 2.0                            # el golpe final, por debajo del de `chispas`
WINDOW_S = 0.4                                  # con la que se compara lo fuerte de cada golpe

PERC = "vsco2/VSCO 1 Percussion/drums/other/ethnic/giant"
VCSL = "vcsl/Membranophones/Struck Membranophones"
IDIO = "vcsl/Idiophones/Struck Idiophones"
# golpe: (tomas que se turnan, paso bajo en Hz, segundos que se tocan como mucho)
DRUMS = {
    "maza": ((f"{PERC}/mallet/EthnicLargeMallet_hit_ff_1.wav", f"{PERC}/mallet/EthnicLargeMallet_hit_ff_2.wav"), 4500, 3),
    "maza suave": ((f"{PERC}/mallet/EthnicLargeMallet_hit_mf_1.wav",), 3000, 3),
    "mano": ((f"{PERC}/hand/EthnicLargeHand_hit_f_1.wav", f"{PERC}/hand/EthnicLargeHand_hit_mp_1.wav"), 4500, 3),
    "palos": ((f"{PERC}/sticks/EthnicLargeSticks_hit_f_1.wav", f"{PERC}/sticks/EthnicLargeSticks_hit_mf_1.wav"), 4000, 3),
    "bombo": ((f"{VCSL}/Bass Drum 2/bassdrum_hit_ff.wav",), 2000, 8),
    "bombo medio": ((f"{VCSL}/Bass Drum 2/bassdrum_hit_mf1.wav", f"{VCSL}/Bass Drum 2/bassdrum_hit_mf2.wav"), 1500, 6),
    "redoble": ((f"{VCSL}/Bass Drum 2/bassdrum_roll_pp.wav",), 600, 13),
    "marco": ((f"{VCSL}/Frame Drum/HDrumL_Hit_v3_rr1_Sum.wav", f"{VCSL}/Frame Drum/HDrumL_Hit_v3_rr2_Sum.wav"), 4000, 3),
    "marco apagado": ((f"{VCSL}/Frame Drum/HDrumL_HitMuted_v3_rr1_Sum.wav", f"{VCSL}/Frame Drum/HDrumL_HitMuted_v3_rr2_Sum.wav"), 4000, 2),
    "gong": ((f"{IDIO}/Gong 2/hit_full2_loudest_ST.mp3",), 5000, 10),
    "gong suave": ((f"{IDIO}/Gong 2/hit_light2.mp3",), 3000, 10),
    "yunque": ((f"{IDIO}/Anvil/Anvil_Hit1_v3_rr1_Mid.wav", f"{IDIO}/Anvil/Anvil_Hit2_v3_rr1_Mid.wav"), 6000, 2),
}


def beats(first, last, step=1.0):
    """Segundos de los pulsos `first` a `last` (sin este), de `step` en `step`."""
    return [round((first + i * step) * BEAT, 3) for i in range(round((last - first) / step))]


def hit(at, *drums):
    """[(golpe, segundo, dB, posición)] de varios que caen a la vez."""
    return [(drum, at, db, pan) for drum, db, pan in drums]


def pulses(drum, times, start_db, end_db, pan):
    """Un golpe repetido que va creciendo."""
    return [(drum, t, round(start_db + (end_db - start_db) * i / max(len(times) - 1, 1), 1), pan) for i, t in enumerate(times)]


def stab(notes, at, length, force):
    return [(n, at, length, force) for n in notes]


def joined(*groups):
    out = {}
    for voices in groups:
        for voice, notes in voices.items():
            out.setdefault(voice, []).extend(notes)
    return out


def bed(voice, pitch, force, end=13.2, length=5.4, overlap=1.2, start=0.0):
    """Una nota grave sostenida como se sostiene un arco, tomada otra vez a cada tramo (`sonido.damped` recorta cada toma antes de la siguiente)."""
    notes, at = [], start
    while at < end - overlap:
        notes.append((pitch, round(at, 3), round(min(length, end - at), 3), force))
        at += length - overlap
    return {voice: notes}


# Voces: (voz, instrumento, dB, posición). Notas: (MIDI, segundo, duración en segundos, fuerza).
def drums_1():
    before = [("redoble", 0.0, -30.0, 0.0)]
    before += hit(4.8, ("maza", -5, 0.0), ("bombo", -7, 0.0))
    before += hit(7.2, ("maza", -7, 0.0), ("marco", -7, -0.2))
    before += pulses("mano", beats(13, 22), -14, -5, 0.3) + pulses("marco apagado", beats(12.5, 22), -18, -8, -0.3)
    before += pulses("maza suave", beats(14, 16, 2) + beats(20, 22, 4), -11, -9, 0.0) + pulses("palos", beats(18.25, 20, .25) + beats(20.5, 22, .25), -20, -8, 0.2)
    before += hit(9.6, ("maza", -3, 0.0), ("bombo", -5, 0.0))
    before += hit(10.8, ("maza", -2, -0.1), ("bombo", -4, 0.1), ("palos", -7, 0.3))
    before += hit(12.0, ("maza", 2, 0.0), ("bombo", 1, 0.0), ("palos", -2, -0.3), ("marco", -2, 0.3), ("gong", -5, 0.0))
    return before, hit(14.4, ("maza", 0, 0.0), ("bombo", 0, 0.0), ("gong suave", -8, 0.0))


def drums_2():
    before = [("redoble", 0.0, -34.0, 0.0), ("gong suave", 4.8, -10.0, -0.2)]
    before += hit(4.8, ("bombo", -6, 0.0))
    before += hit(7.2, ("bombo medio", -7, 0.0), ("marco apagado", -6, 0.2))
    before += pulses("marco apagado", beats(12.5, 22, .5), -17, -8, 0.25) + pulses("bombo medio", beats(14, 16, 2) + beats(20.5, 22, .5), -12, -9, 0.0)
    before += hit(9.6, ("bombo", -4, 0.0), ("yunque", -13, 0.3))
    before += hit(10.8, ("bombo", -3, 0.0), ("yunque", -12, -0.3))
    before += hit(12.0, ("bombo", 2, 0.0), ("maza", 0, 0.0), ("gong", -1, 0.0), ("yunque", -9, 0.0))
    return before, hit(14.4, ("bombo", 0, 0.0), ("gong", -5, 0.0))


def candidate_1():
    before, after = drums_1()
    return {
        "que": "Tambores: un redoble de bombo muy suave y un re de contrabajo con arco; después, maza, bombo y tambores de mano que aprietan el paso",
        "golpes": before, "golpes_final": after,
        "lecho": (("grave", "contrabajo con arco", 0, 0.0), ("quinta", "chelos", -7, -0.2)),
        "lecho_notas": joined(bed("grave", 38, 56), bed("quinta", 45, 44, start=2.4)),
        "partes": (("bajo", "contrabajo pizz.", 0, 0.05),),
        "notas": {"bajo": [(38, t, .5, round(58 + 30 * (t - 7.2) / 6)) for t in beats(12, 22)]},
        "partes_final": (("final", "contrabajo con arco", 0, 0.0),),
        "notas_final": {"final": [(38, 14.4, 2.8, 90)]},
        "lecho_db": -24.0, "notas_db": -9.0,
    }


def candidate_2():
    before, after = drums_2()
    ostinato = [(n, t, .25, round(56 + 34 * (t - 7.2) / 6)) for t, n in zip(beats(12, 22, .5), [38, 38, 45, 38, 39, 38, 45, 38] * 3)]
    brass = (("coro", "trombones", 0, 0.25), ("tuba", "tuba", -2, -0.15))
    return {
        "que": "Metal y cuerda: chelos que rozan un semitono, golpes de trombones y tuba con gong y yunque, y un ostinato de cuerda pellizcada",
        "golpes": before, "golpes_final": after,
        "lecho": (("grave", "contrabajo con arco", 0, -0.05), ("roce", "chelos", -6, 0.25)),
        "lecho_notas": joined(bed("grave", 33, 54), bed("roce", 46, 40, start=2.4)),
        "partes": brass + (("ostinato", "chelos pizz.", 1, 0.0),),
        "notas": {
            "coro": stab((50, 57), 4.8, .7, 76) + stab((50, 57), 9.6, .45, 92) + stab((53, 57), 10.8, .45, 98) + stab((50, 56, 57), 12.0, 1.15, 112),
            "tuba": stab((38,), 4.8, .7, 80) + stab((38,), 9.6, .45, 92) + stab((41,), 10.8, .45, 98) + stab((33,), 12.0, 1.15, 112),
            "ostinato": ostinato,
        },
        "partes_final": brass,
        "notas_final": {"coro": stab((50, 57), 14.4, 2.2, 100), "tuba": stab((38,), 14.4, 2.4, 100)},
        "lecho_db": -23.0, "notas_db": -3.0,
    }


CANDIDATES = {"faro-1": candidate_1(), "faro-2": candidate_2()}


def check_music(candidate):
    """Lo que se puede comprobar de lo escrito."""
    before = [(d, t) for d, t, _, _ in candidate["golpes"]]
    after = [(d, t) for d, t, _, _ in candidate["golpes_final"]]
    notes_before = [n for group in ("lecho_notas", "notas") for notes in candidate[group].values() for n in notes]
    notes_after = [n for notes in candidate["notas_final"].values() for n in notes]
    if any(t >= SILENCE[0] for _, t in before) or any(n[1] >= SILENCE[0] for n in notes_before):
        raise ValueError("algo suena desde el silencio")
    if any(t < SILENCE[1] for _, t in after) or any(n[1] < SILENCE[1] for n in notes_after):
        raise ValueError("el final empieza antes de tiempo")
    times = [t for d, t in before + after if d != "redoble"]
    missed = [m for m in HITS if not any(abs(t - m) <= 0.001 for t in times)]
    if missed:
        raise ValueError(f"sin golpe en {missed}")
    if min(times) < HITS[0]:
        raise ValueError("un golpe antes del primero")


def needed(base):
    return sorted({Path(base) / "bancos" / f for takes, *_ in DRUMS.values() for f in takes})


def problems(base):
    reach = {}
    for candidate in CANDIDATES.values():
        for group, notes in (("lecho", "lecho_notas"), ("partes", "notas"), ("partes_final", "notas_final")):
            for voice, instrument, *_ in candidate[group]:
                reach.setdefault(instrument, set()).update(n[0] for n in candidate[notes][voice])
    with tribu.own_instruments():
        found = sonido.missing(base, works=[], reach=reach, any_layer=True)
    return found + [f"falta el golpe: {path}" for path in needed(base) if not path.is_file()]


# --- Señal (numpy y scipy) -------------------------------------------------------------------------------------------------------------------

def take(path, top, seconds):
    """Una toma a 48 kHz desde su ataque, estrechada, con 0,15 s de cuerpo a nivel 1 y el pico redondeado."""
    import numpy as np
    from scipy.signal import butter, resample_poly, sosfilt
    rate, x = sonido.load(path)
    x = x if x.shape[1] == 2 else np.repeat(x[:, :1], 2, 1)
    x = resample_poly(x, RATE // 100, rate // 100, axis=0) if rate != RATE else x
    middle, side = x.mean(1), (x[:, 0] - x[:, 1]) / 2 * sonido.WIDTH
    x = sosfilt(butter(2, [30, top], "band", fs=RATE, output="sos"), np.stack([middle + side, middle - side], 1), axis=0)
    level = np.abs(x).max(1)
    start = max(int(np.argmax(level > 0.1 * level.max())) - int(0.003 * RATE), 0)
    x = x[start:start + int(seconds * RATE)].copy()
    ramp, tail = int(0.002 * RATE), min(int(0.2 * RATE), len(x))
    x[:ramp] *= np.linspace(0, 1, ramp)[:, None]
    x[-tail:] *= np.linspace(1, 0, tail)[:, None]
    x /= np.sqrt(np.mean(x[:int(0.15 * RATE) if seconds < 13 else len(x)] ** 2))      # el redoble no es un golpe: su nivel es el de toda la toma
    return tribu.ROUND * np.tanh(x / tribu.ROUND)


def strokes(files, hits, hall, room_db=-13):
    """Los golpes en su segundo exacto, con sala. `files`: {golpe: [tomas en WAV]}, que se turnan."""
    import numpy as np
    from scipy.signal import fftconvolve
    size = round(SECONDS * RATE)
    bus, turn, cache = np.zeros((size, 2)), {}, {}
    for drum, at, db, pan in hits:
        path = files[drum][turn.get(drum, 0) % len(files[drum])]
        turn[drum] = turn.get(drum, 0) + 1
        key = (str(path), drum)
        x = cache[key] if key in cache else cache.setdefault(key, take(path, *DRUMS[drum][1:]))
        begin = round(at * RATE)
        n = min(len(x), size - begin)
        bus[begin:begin + n] += x[:n] * 10 ** (db / 20) * np.array([min(1, 1 - pan), min(1, 1 + pan)])
    wet = np.stack([fftconvolve(bus[:, c], hall[:, c])[:size] for c in (0, 1)], 1)
    return bus + wet * 10 ** (room_db / 20)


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
    """Equilibra y suma las capas `lecho`, `golpes`, `notas`, `final_golpes` y `final_notas`. Devuelve (mezcla, stems) con la mezcla a pico 0,5."""
    import numpy as np
    drums = cut(layers["golpes"])
    top = level(drums, PEAK_MARK)

    def at(x, measured, wanted):
        return x * 10 ** ((wanted - measured) / 20)
    quiet = cut(layers["lecho"])
    quiet = at(quiet, level(quiet, 1.0, 3.0), top + lecho_db)
    notes = cut(layers["notas"])
    notes = at(notes, max(level(notes, m) for m in HITS if m < SILENCE[0]), top + notas_db)
    final_drums, final_notes = layers["final_golpes"], layers["final_notas"]
    final_notes = at(final_notes, level(final_notes, SILENCE[1]), level(final_drums, SILENCE[1]) + notas_db)
    final_drums, final_notes = close(final_drums), close(final_notes)
    loud = level(drums + notes + quiet, PEAK_MARK)
    excess = level(final_drums + final_notes, SILENCE[1]) - (loud - FINAL_UNDER_DB)
    down = 10 ** (-max(excess, 0) / 20)
    stems = {"lecho": quiet, "percusion": drums + final_drums * down, "notas": notes + final_notes * down}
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
    files = {}
    for drum, (takes, *_) in DRUMS.items():
        files[drum] = [work / f"{Path(f).stem}.wav" if f.endswith(".mp3") else base / "bancos" / f for f in takes]
    with tribu.own_instruments():
        for name, c in CANDIDATES.items():
            used = {}

            def play(label, parts, notes):
                played = [sonido.damped(sorted(((n, force, at, at + length) for n, at, length, force in c[notes][voice]), key=lambda e: (e[2], e[0])))
                          for voice, *_ in c[parts]]
                return sonido.mix_parts(base, work, f"{name}-{label}", c[parts], played, hall, -15, SECONDS, facts, used, {},
                                        low=("grave", "bajo", "tuba", "final"), tail_s=0.01, measure_width=sonido.WIDTH, pad=True)
            layers = {"lecho": play("lecho", "lecho", "lecho_notas"), "notas": play("notas", "partes", "notas"),
                      "final_notas": play("final", "partes_final", "notas_final"),
                      "golpes": strokes(files, c["golpes"], hall), "final_golpes": strokes(files, c["golpes_final"], hall)}
            mix, stems = assemble(layers, c["lecho_db"], c["notas_db"])
            wavfile.write(work / f"{name}.f64.wav", RATE, mix)
            for stem, x in stems.items():
                wavfile.write(work / f"{name}-{stem}.f64.wav", RATE, x)
            report[name] = {**measure(mix), "muestras": {**{k: sorted(v) for k, v in used.items()},
                                                         "golpes": sorted({f for d, *_ in c["golpes"] + c["golpes_final"] for f in DRUMS[d][0]})}}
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


def make(base, out, redo=False):
    for candidate in CANDIDATES.values():
        check_music(candidate)
    sonido.check_outside_repo(out)
    out = Path(out).resolve()
    ours = {*(f"{n}.{k}" for n in CANDIDATES for k in ("wav", "json")), "medidas.json", "fuentes.json", "escucha", "stems"}
    there = {p.name for p in out.iterdir()} if out.is_dir() else set()
    if out.exists() and (not out.is_dir() or there - ours or (there and not redo)):
        raise SystemExit(f"{out} ya tiene cosas: con --rehacer se sustituye, si todas son de faro_trailer.py")
    found = problems(base)
    if found:
        raise SystemExit("No se puede tocar; instálalo como dice motor/muestreado.md:\n- " + "\n- ".join(found))
    base = Path(base).resolve()
    (base / "trabajo").mkdir(exist_ok=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    work, new = Path(tempfile.mkdtemp(dir=base / "trabajo", prefix="faro-")), Path(tempfile.mkdtemp(dir=out.parent, prefix=".nuevas-"))
    try:
        for path in needed(base):
            if path.suffix == ".mp3":
                arreglos.ffmpeg("-i", path, "-c:a", "pcm_s24le", work / f"{path.stem}.wav")
        subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{base}:{base}:ro", "-v", f"{work}:{work}", "-v",
                        f"{Path(__file__).resolve().parent}:/p:ro", sonido.IMAGE, "python3", "-I", "/p/faro_trailer.py", "dentro", "--base", str(base),
                        "--trabajo", str(work)], check=True)
        report = json.loads((work / "medidas.json").read_text())
        catalogue = procedencia.load()
        sources = [bank for bank in catalogue["fuentes"] if bank in ("vsco2", "vcsl")]
        (new / "escucha").mkdir()
        (new / "stems").mkdir()
        card = {"limitador": "no hay", "dudosas": report["dudosas"], "candidatas": {}}
        pieces = {}
        for number, name in enumerate(CANDIDATES, 1):
            got = report[name]
            check_measured(name, got)
            gain = TRUE_PEAK - sonido.loudness(work / f"{name}.f64.wav")["pico"]
            wav = new / f"{name}.wav"
            for source, target in [(f"{name}.f64.wav", wav), *((f"{name}-{s}.f64.wav", new / "stems" / f"{name}-{s}.wav") for s in ("lecho", "percusion", "notas"))]:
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
