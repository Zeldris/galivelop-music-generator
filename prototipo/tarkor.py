#!/usr/bin/env python3
"""La pieza entera de P-ghffwg (GVMG-5): `muestra-9`, la elegida, y una segunda parte hasta el final del vídeo.

  python3 tarkor.py comprobar [--base <carpeta>]
  python3 tarkor.py hacer --salida <carpeta> --video <mp4> [--base <carpeta>] [--muestra <muestra-9.wav>] [--rehacer]

No está aprobada: la aprueba la persona tras la Escucha. Antes de escribir nada pasa la puerta de `direccion.py`. La primera parte sale de `tribu.py` sin
cambiar nada y se compara con el WAV elegido; las marcas, los silencios y la duración, de `encargos/P-ghffwg.json`; la partitura de la segunda parte y su
porqué, de `docs/tasks/P-ghffwg.md`. `--salida` va fuera del repo y se sustituye entera.
"""
import argparse
import hashlib
import json
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))     # dentro de la imagen se corre con -I
import arreglos  # noqa: E402
import sonido  # noqa: E402
import tribu  # noqa: E402
import voz  # noqa: E402

ENCARGO = Path(__file__).resolve().parent.parent / "encargos/P-ghffwg.json"
ID, NAME, SAMPLE = "P-ghffwg", "pieza-1", "muestra-9"
CHOSEN = Path.home() / ".local/share/galivelop-audio/escuchas/tarkor-tribu/muestra-9.wav"
FILES = (f"{NAME}.wav", f"{NAME}.mp3", f"{NAME}.mp4", "ficha.json")

# --- La segunda parte: (nota, pulso, duración en pulsos) y (tambor, fuerza, pulso, posición) ----------------------------------------------------
BEATS = {"pregunta": 0, "pausa": 24, "cita": 26, "resolucion": 32, "cierre": 38}         # marca del encargo: pulso
CLOSE, LET_GO = BEATS["cierre"], 22                                                      # en LET_GO se suelta todo lo de la pregunta
MOTIF = [(62, 32, 2), (65, 34, 1), (67, 35, 1), (69, 36, 1), (72, 37, 1), (74, CLOSE, 2)]
BACKWARDS = [(62, 32, 2), (60, 34, 1), (57, 35, 1), (55, 36, 1), (53, 37, 1), (50, CLOSE, 2)]
MOTIF_HITS = [("maza", 94, 32, 0.0), ("bombo", 90, 32, 0.0), ("tronco", 66, 33, -0.6), ("mano", 82, 34, -0.5), ("mano", 82, 36, 0.5), ("tronco", 66, 37, 0.6),
              ("maza", 97, CLOSE, 0.0), ("bombo", 97, CLOSE, 0.0)]


def chord(name, at, length):
    return [(n, at, length) for n in tribu.CHORDS[name][1]]


def root(name, at, length):
    return (tribu.CHORDS[name][0], at, length)


# nivel_db: respecto al tramo de 28,2 a 37,8 s, medido de `tramo[0]` a `tramo[1]`. tambores_db: respecto a las notas, como en `tribu.py`.
# fundido: segundos (desde, hasta) después de la marca de `tramo[1]`; ahí ya solo queda sala, menos en el cierre, que se apaga como la muestra.
BLOCKS = {
    "pregunta": {
        "voces": {"canto": [(50, 0, 2), (53, 2, 1), (55, 3, 1), (57, 4, 3), (52, 16, 2), (55, 18, 1), (57, 19, 3)],
                  "respuesta": [(58, 8, 2), (57, 10, 1), (53, 11, 1), (55, 12, 3)],
                  "suelo": [root("Dm", 0, 8), root("Bb", 8, 4), root("Gm", 12, 4), root("A5", 16, 6)]},
        "golpes": [h for bar in range(5) for h in (("mano", 44, 4 * bar, 0.0), ("mano", 40, 4 * bar + 1.5, 0.0), ("tronco", 46, 4 * bar + 3, 0.6 if bar % 2 else -0.6))],
        "fuerza": ((0, 50), (22, 50)), "tramo": ("pregunta", "pausa"), "nivel_db": -8.0, "tambores_db": -7.0, "fundido": (-0.2, 0.8)},
    "cita": {
        "voces": {"canto": [(50, 26, 2), (53, 28, 1), (55, 29, 1), (57, 30, 2)]},
        "golpes": [], "fuerza": ((26, 48), (32, 48)), "tramo": ("cita", "resolucion"), "nivel_db": -10.0, "fundido": (1.0, 2.0)},
    "motivo": {
        "voces": {"canto": MOTIF, "respuesta": BACKWARDS, "coro": chord("Dm", 32, 4) + chord("C", 36, 2) + chord("D5", CLOSE, 2),
                  "ronco": [root("Dm", 32, 4), root("C", 36, 2), root("D5", CLOSE, 2)], "suelo": [root("Dm", 32, 4), root("C", 36, 2), root("D5", CLOSE, 2)]},
        "golpes": MOTIF_HITS, "fuerza": ((32, 86), (37, 94), (CLOSE, 100)), "tramo": ("resolucion", "cierre"), "nivel_db": 0.0,
        "tambores_db": tribu.PIECES[SAMPLE]["tambores_db"], "fundido": (0.6, 3.1)},
}
LEVEL_SLACK = 1.0                       # dB que puede separarse cada tramo de lo que pide el plan, en la mezcla acabada
HIT_FADE = 0.05                         # s de fundido al final de cada golpe de esta parte: sin él, el corte a los 3 s hace un clic

# --- El volumen ----------------------------------------------------------------------------------------------------------------------------------
TARGETS = (-15.0, -16.0, -17.0, -18.0)  # LUFS: se baja uno cada vez que haya que frenar más de MAX_BRAKE_DB
MAX_BRAKE_DB = 4.0
CEILING = -1.2                          # dBTP a los que frena: el margen es la diferencia entre medidores
LOOK_S, RELEASE_S = 0.005, 0.05         # máximo móvil y suavizado de ±LOOK_S: el freno empieza unos 10 ms antes de la punta; suelta en unos 50 ms
BRAKING_DB = 0.1                        # por debajo no se cuenta como freno

QUIET_DB = -50                          # nivel al acabar cada silencio, respecto a la mezcla
SAME_DB = -130                          # lo más que puede quedar al restar la muestra elegida de la primera parte, respecto a 0 dBFS
# Un ataque: la energía de `ATTACK_BAND` sube `MIN_RISE_DB` o más entre los `ATTACK_S` de antes y los de después.
ATTACK_BAND, ATTACK_S, MIN_RISE_DB = (40, 200), 0.08, 9.0
PAST_MARGIN_S = 0.1                     # se busca hasta este tanto más allá de `margen_s`: así un ataque que llega tarde se ve


def read_order(path=ENCARGO):
    """El encargo, si pide lo que este script toca y la puerta de la Dirección lo deja pasar."""
    import direccion
    order = json.loads(Path(path).read_text(encoding="utf-8"))
    if order.get("id") != ID:
        raise SystemExit(f"{path}: `id` tiene que ser «{ID}» y es {order.get('id')!r}")
    said = direccion.refusal(path, ID, order.get("duracion_s"))
    if said:
        raise SystemExit(said)
    if order.get("muestra") != SAMPLE:
        raise SystemExit(f"{path} nace de {order.get('muestra')!r} y este script toca «{SAMPLE}»")
    check_marks_of(order)
    return order


def check_marks_of(order):
    """La primera parte tiene sus marcas en `tribu.ANCHORS`: tienen que ser las del encargo, y las demás, las que lleva la segunda."""
    marks, start = order["marcas"], order["marcas"]["pregunta"]
    first = sorted(s for s in marks.values() if s < start)
    if first != [s for _, s in tribu.ANCHORS]:
        raise SystemExit(f"el encargo pide {first} en la primera parte y tribu.py toca {[s for _, s in tribu.ANCHORS]}")
    if {k for k, s in marks.items() if s >= start} != set(BEATS):
        raise SystemExit(f"las marcas de la segunda parte no son {', '.join(BEATS)}")
    if start != tribu.LENGTH:
        raise SystemExit(f"la segunda parte empieza en {start} s y la muestra acaba en {tribu.LENGTH}")


def anchors_of(order):
    """(pulso, segundo desde el comienzo de la segunda parte)."""
    marks = order["marcas"]
    return tuple((beat, round(marks[name] - marks["pregunta"], 6)) for name, beat in BEATS.items())


def clock_of(order):
    return arreglos.tempo_clock(anchors_of(order), ((0, 1.0), (CLOSE, 1.0)))


def check_score():
    """La partitura cumple lo que promete el plan: el espejo, los golpes que se leen igual del revés y la pausa vacía."""
    if [n for n, *_ in BACKWARDS] != [n - 12 for n, *_ in reversed(MOTIF)]:
        raise ValueError("los trombones no tocan el motivo leído del final al principio")
    if [x[1:] for x in MOTIF] != [x[1:] for x in BACKWARDS]:
        raise ValueError("los dos bandos no tocan a la vez")
    turn = 32 + CLOSE
    if {(d, b, p) for d, _, b, p in MOTIF_HITS} != {(d, turn - b, -p) for d, _, b, p in MOTIF_HITS}:
        raise ValueError("los golpes del motivo no se leen igual en los dos sentidos")
    ends = [a + d for notes in BLOCKS["pregunta"]["voces"].values() for _, a, d in notes] + [b for _, _, b, _ in BLOCKS["pregunta"]["golpes"]]
    if max(ends) > LET_GO:
        raise ValueError(f"algo de la pregunta pasa del pulso {LET_GO}")
    for name, block in BLOCKS.items():
        for voice, notes in block["voces"].items():
            if voice == "coro":
                continue
            line = sorted(notes, key=lambda x: x[1])
            if any(a + d > b + 1e-6 for (_, a, d), (_, b, _) in zip(line, line[1:])):
                raise ValueError(f"{name}, {voice}: una nota pisa la siguiente")


def parts_of(block):
    return tuple(p for p in tribu.PIECES[SAMPLE]["partes"] if block["voces"].get(p[0]))


def perform(name, order):
    """{voz: [(nota, fuerza, inicio, fin)]}, en segundos desde el comienzo de la segunda parte."""
    block = BLOCKS[name]
    return tribu.perform(None, clock=clock_of(order), anchors=anchors_of(order), end=CLOSE, hold=order["duracion_s"] - order["marcas"]["pregunta"],
                         force=block["fuerza"], voices=block["voces"])


def starts(order):
    """Segundos del vídeo en que empieza cada nota y cada golpe de la pieza."""
    sample, begin, clock = tribu.PIECES[SAMPLE], order["marcas"]["pregunta"], clock_of(order)
    notes = [b for found in tribu.perform(sample).values() for _, _, b, _ in found]
    notes += [begin + b for name in BLOCKS for found in perform(name, order).values() for _, _, b, _ in found]
    hits = [tribu.CLOCK(b) for _, _, b, _ in tribu.drums_of(sample)] + [begin + clock(b) for block in BLOCKS.values() for _, _, b, _ in block["golpes"]]
    return sorted(notes), sorted(hits)


def check_silences(order, begins):
    """Nada empieza dentro de un silencio. En sus bordes sí: ahí están las marcas."""
    for quiet in order["silencios"]:
        inside_it = [round(b, 3) for b in begins if quiet["desde_s"] + 0.02 < b < quiet["hasta_s"] - 0.02]
        if inside_it:
            raise SystemExit(f"en el silencio de {quiet['desde_s']} a {quiet['hasta_s']} s empieza algo: {inside_it}")


def problems(base):
    reach = {}
    for block in BLOCKS.values():
        for voice, instrument, *_ in parts_of(block):
            reach.setdefault(instrument, set()).update(n for n, _, _ in block["voces"][voice])
    with tribu.own_instruments():
        found = sonido.missing(base, works=[], reach=reach, any_layer=True)
    return list(dict.fromkeys(tribu.problems(base) + found))


# --- Dentro de la imagen -------------------------------------------------------------------------------------------------------------------------

def cut(x, a, b):
    return x[round(a * sonido.RATE):round(b * sonido.RATE)]


def rms_db(x):
    import numpy as np
    return round(float(10 * np.log10(np.mean(x ** 2) + 1e-20)), 1)


def difference(ours, chosen):
    """dB (sobre 0 dBFS) que quedan al restar la muestra elegida, quitada la ganancia constante, y esa ganancia."""
    import numpy as np
    gain = float((ours * chosen).sum() / (ours ** 2).sum())
    return {"ganancia_db": round(20 * math.log10(gain), 3), "residuo_db": rms_db(ours * gain - chosen),
            "residuo_pico_db": round(float(20 * np.log10(np.abs(ours * gain - chosen).max() + 1e-12)), 1)}


def second_part(base, work, order, facts, report):
    """La segunda parte, con cada bloque a su nivel respecto a `report["referencia"]`."""
    import numpy as np
    hall, clock, anchors, marks = sonido.room(), clock_of(order), anchors_of(order), order["marcas"]
    begin, room = marks["pregunta"], tribu.PIECES[SAMPLE]["sala"]
    total = np.zeros((round((order["duracion_s"] - begin) * sonido.RATE), 2))
    for name, block in BLOCKS.items():
        used = report["muestras"].setdefault(name, {})
        a, b = (marks[m] - begin for m in block["tramo"])
        fade = [b + s for s in block["fundido"]]
        parts = parts_of(block)
        heard = sonido.without_unisons(parts, perform(name, order))
        mix = sonido.mix_parts(base, work, name, parts, heard, hall, room, fade[1], facts, used, report["partes_sueltas"], low=("ronco", "suelo"),
                               tail_s=fade[1] - fade[0], measure_width=sonido.WIDTH, pad=True)
        if block["golpes"]:
            hits = sorted(block["golpes"], key=lambda h: h[2])
            drums = tribu.drum_bus(base, hits, hall, room + 2, used, clock=clock, anchors=anchors, seconds=fade[1], fade_out=HIT_FADE)
            drums *= (0.5 - 0.5 * np.cos(np.pi * np.clip((fade[1] - np.arange(len(drums)) / sonido.RATE) / (fade[1] - fade[0]), 0, 1)))[:, None]
            drums *= 10 ** ((tribu.middle_level(mix) + block["tambores_db"] - tribu.middle_level(drums)) / 20)
            size = max(len(mix), len(drums))
            mix, drums = (np.pad(x, ((0, size - len(x)), (0, 0))) for x in (mix, drums))
            mix = mix + drums
        mix *= 10 ** ((report["referencia"] + block["nivel_db"] - tribu.middle_level(cut(mix, a, b))) / 20)
        size = min(len(mix), len(total))
        total[:size] += mix[:size]
    return total


def inside(base, work, chosen):
    """La mezcla entera antes del freno."""
    import numpy as np
    from scipy.io import wavfile
    base, work = Path(base), Path(work)
    order = json.loads((work / "encargo.json").read_text())
    tribu.inside(base, work, {SAMPLE: tribu.PIECES[SAMPLE]})
    first_report = json.loads((work / "medidas.json").read_text())      # se pisa abajo: sus tomas también son de la pieza
    _, first = sonido.load(work / f"{SAMPLE}.f32.wav")
    _, approved = sonido.load(chosen)
    marks, facts = order["marcas"], {}
    report = {"muestras": {SAMPLE: first_report["muestras"][SAMPLE]["muestras"]}, "partes_sueltas": {}, "referencia": tribu.middle_level(cut(first, marks["reescribe"], marks["moneda"])),
              "igual_que_la_muestra_antes_del_freno": difference(first, approved)}
    second = second_part(base, work, order, facts, report)
    mix = np.concatenate([first, second])
    mix *= 0.5 / np.abs(mix).max()
    wavfile.write(work / "entera.f32.wav", sonido.RATE, mix.astype(np.float32))
    report["dudosas"] = sorted({*first_report["dudosas"], *(str(Path(p).relative_to(base / "bancos")) for p, f in facts.items() if f["dudosa"])})
    report["muestras"] = {k: {i: sorted(s) for i, s in v.items()} for k, v in report["muestras"].items()}
    (work / "medidas.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))


def attacks(mono, marks, window):
    """{marca: (segundo, dB)} del ataque más fuerte a `window` s o menos de cada marca. Ver `ATTACK_BAND`."""
    import numpy as np
    from scipy.signal import butter, sosfiltfilt
    size, hop = round(ATTACK_S * sonido.RATE), sonido.RATE // 1000
    lead = round(window * sonido.RATE) + size                 # la primera marca está en 0: con silencio delante se mide como las demás
    low = sosfiltfilt(butter(2, ATTACK_BAND, "band", fs=sonido.RATE, output="sos"), np.pad(mono, lead))
    power = np.concatenate([[0.0], np.cumsum(low ** 2)])
    found = {}
    for name, second in marks.items():
        at = lead + round(second * sonido.RATE)
        i = np.arange(at - round(window * sonido.RATE), at + round(window * sonido.RATE) + 1, hop)
        rise = (power[i + size] - power[i] + 1e-12) / (power[i] - power[i - size] + 1e-12)
        best = int(rise.argmax())
        found[name] = (float((i[best] - lead) / sonido.RATE), float(10 * np.log10(rise[best])))
    return found


def reduction(x, ceiling_db=CEILING):
    """dB que hay que bajar cada muestra: 0 en casi toda la pieza y, junto a cada punta que pasa del techo, una curva suave que ya ha llegado al salir la punta."""
    import numpy as np
    from scipy.ndimage import maximum_filter1d
    from scipy.signal import fftconvolve, resample_poly
    fine = np.abs(resample_poly(x, 4, 1, axis=0)).max(1)
    peak = np.maximum.reduce([fine[k::4][:len(x)] for k in range(4)])
    need = np.maximum(20 * np.log10(peak + 1e-12) - ceiling_db, 0)
    look = int(LOOK_S * sonido.RATE)
    held, fall, now = maximum_filter1d(need, 2 * look + 1), math.exp(-1 / (RELEASE_S / 3 * sonido.RATE)), 0.0
    for i in range(int(np.argmax(held > 0)), len(held)):
        now = max(held[i], now * fall)
        held[i] = now if now > 1e-4 else 0.0
    window = np.hanning(2 * look + 3)[1:-1]
    return np.maximum(fftconvolve(held, window / window.sum(), mode="same"), 0)


def braked_spans(down, hits):
    """Lo que frena: máximo, tiempo total y cada vez, con el segundo de su punta; y cuántas caen lejos de un golpe."""
    import numpy as np
    on = np.flatnonzero(np.diff(np.concatenate([[False], down > BRAKING_DB, [False]]).astype(int)))
    spans = [{"s": round(float((a + down[a:b].argmax()) / sonido.RATE), 2), "db": round(float(down[a:b].max()), 2), "ms": round((b - a) / sonido.RATE * 1000)}
             for a, b in zip(on[::2], on[1::2])]
    return {"maximo_db": round(float(down.max()), 2), "segundos_en_total": round(float((down > BRAKING_DB).mean() * len(down) / sonido.RATE), 2),
            "tanto_por_ciento": round(float((down > BRAKING_DB).mean() * 100), 1), "veces": spans,
            "lejos_de_un_golpe": [s["s"] for s in spans if not any(-0.03 < s["s"] - h < 0.25 for h in hits)]}


def brake(work, gain):
    """La mezcla con `gain` dB más y las puntas frenadas, y todo lo que se mide de ella."""
    import numpy as np
    from scipy.io import wavfile
    work = Path(work)
    order = json.loads((work / "encargo.json").read_text())
    _, x = sonido.load(work / "entera.f32.wav")
    x = x * 10 ** (gain / 20)
    down = reduction(x)
    x = x * 10 ** (-down / 20)[:, None]
    wavfile.write(work / "frenada.f32.wav", sonido.RATE, x.astype(np.float32))
    marks, end, mono, whole = order["marcas"], order["duracion_s"], x.mean(1), rms_db(x)
    heard = attacks(mono, marks, order["margen_s"] + PAST_MARGIN_S)
    names = sorted(marks, key=marks.get)
    reference = tribu.middle_level(cut(x, marks["reescribe"], marks["moneda"]))
    report = {"freno": braked_spans(down, starts(order)[1]),
              # En «pausa» no empieza nada: ahí cuenta `al_empezar_db` del silencio, no el ataque.
              "marcas": {name: {"s_pedido": marks[name], "s_medido": round(heard[name][0], 3), "subida_db": round(heard[name][1], 1)}
                         for name in names},
              "silencios": [{"desde_s": q["desde_s"], "hasta_s": q["hasta_s"], "al_empezar_db": round(rms_db(cut(x, q["desde_s"], q["desde_s"] + 0.1)) - whole, 1),
                             "ultimos_0_6_s_db": round(rms_db(cut(x, q["hasta_s"] - 0.6, q["hasta_s"])) - whole, 1),
                             "entero_db": round(rms_db(cut(x, q["desde_s"], q["hasta_s"])) - whole, 1),
                             "al_acabar_db": round(rms_db(cut(x, q["hasta_s"] - 0.1, q["hasta_s"])) - whole, 1)} for q in order["silencios"]],
              "ultimos_0_1_s_db": round(rms_db(cut(x, end - 0.1, end)) - whole, 1),
              "nivel_por_tramo_db": {a: round(tribu.middle_level(cut(x, marks[a], marks[b] if b else end)) - reference, 1) for a, b in zip(names, names[1:] + [None])},
              "perdida_en_mono_db": round(float(10 * np.log10(np.mean(x ** 2) / np.mean(mono ** 2))), 1),
              "bandas": sonido.shares(x, sonido.RATE)}
    (work / "final.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))


# --- En el anfitrión -----------------------------------------------------------------------------------------------------------------------------

def in_image(base, work, chosen, *order):
    here = Path(__file__).resolve().parent
    mounts = [x for f in ("sonido.py", "arreglos.py", "tribu.py", "voz.py", "tarkor.py") for x in ("-v", f"{here / f}:/{f}:ro")]
    subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{base}:{base}:ro", "-v", f"{work}:{work}", "-v", f"{chosen}:/elegida.wav:ro", *mounts,
                    sonido.IMAGE, "python3", "-I", "/tarkor.py", *order, "--base", str(base), "--trabajo", str(work)], check=True)


def master(work, run):
    """(LUFS pedidos, medidas) de la mezcla frenada: al volumen más alto de TARGETS que no pide frenar más de MAX_BRAKE_DB. `run(gain)` la hace."""
    raw, tried = sonido.loudness(work / "entera.f32.wav")["lufs"], {}
    missed = {}
    for target in TARGETS:
        gain = target - raw
        for _ in range(4):
            run(gain)
            found = json.loads((work / "final.json").read_text())
            tried[str(target)] = found["freno"]["maximo_db"]
            if found["freno"]["maximo_db"] > MAX_BRAKE_DB:
                break
            now = sonido.loudness(work / "frenada.f32.wav")["lufs"]
            if abs(now - target) <= 0.1:
                return target, {**found, "ganancia_antes_del_freno_db": round(gain, 2), "freno_maximo_por_volumen_db": tried}
            gain += target - now
        else:
            missed[str(target)] = now
    if missed:
        raise SystemExit(f"tras 4 vueltas de volumen no se llega a lo pedido (medido por volumen pedido: {missed}; freno máximo: {tried})")
    raise SystemExit(f"ni a {TARGETS[-1]} LUFS basta con frenar {MAX_BRAKE_DB} dB (máximo por volumen: {tried})")


def format_of(path):
    text = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=codec_name,sample_rate,channels,duration_ts", "-of", "json",
                           str(path)], capture_output=True, text=True, check=True).stdout
    stream = json.loads(text)["streams"][0]
    return {"codec": stream["codec_name"], "hz": int(stream["sample_rate"]), "canales": stream["channels"], "muestras_por_canal": int(stream["duration_ts"])}


def volume_exception(lufs, asked):
    """{} si `lufs` cumple la Petición; si no, la excepción escrita en el encargo que lo acepta, como campo de la ficha. Sin ella, para."""
    wanted, slack = asked["lufs"], asked["tolerancia_lufs"]
    if round(abs(lufs - wanted), 3) <= slack:
        return {}
    said = f"{NAME}: sale a {lufs} LUFS y la Petición pide {wanted} ±{slack}"
    accepted = asked.get("lufs_aceptado")
    if accepted is None:
        raise SystemExit(f"{said}; no hay excepción (`medidas.lufs_aceptado`) en el encargo")
    if not isinstance(accepted, dict) or not isinstance(accepted.get("lufs"), (int, float)) or not accepted.get("fuente"):
        raise SystemExit(f"{said}; `medidas.lufs_aceptado` tiene que ser {{\"lufs\": número, \"fuente\": texto}} y es {accepted!r}")
    if round(abs(lufs - accepted["lufs"]), 3) > 0.1:
        raise SystemExit(f"{said}; la excepción solo acepta {accepted['lufs']} ±0,1 ({accepted['fuente']})")
    return {"excepcion_de_volumen": {"medido": lufs, "pedido": {"lufs": wanted, "tolerancia_lufs": slack}, "aceptado": accepted["lufs"], "fuente": accepted["fuente"]}}


def check_audio(found, order):
    """Para el script con el primer fallo de lo medido. Devuelve lo que la ficha tiene que decir además."""
    def stop(why):
        raise SystemExit(f"{NAME}: {why}")
    asked = {"codec": "pcm_s24le", "hz": order["medidas"]["hz"], "canales": order["medidas"]["canales"],
             "muestras_por_canal": round(order["duracion_s"] * order["medidas"]["hz"])}
    if found["formato"] != asked:
        stop(f"el formato o la duración es {found['formato']} y tiene que ser {asked}")
    if abs(found["lufs"] - found["lufs_pedidos"]) > 0.3:
        stop(f"sale a {found['lufs']} LUFS y tienen que ser {found['lufs_pedidos']} ±0,3")
    extra = volume_exception(found["lufs"], order["medidas"])
    if found["pico"] > order["medidas"]["pico_dbtp"]:
        stop(f"el pico es {found['pico']} dBTP y el máximo son {order['medidas']['pico_dbtp']}")
    same = found["igual_que_la_muestra_antes_del_freno"]["residuo_db"]
    if same > SAME_DB:
        stop(f"la primera parte no es la muestra elegida: quedan {same} dB y el máximo son {SAME_DB}")
    for name, mark in found["marcas"].items():
        if name == "pausa":                                     # aquí no empieza nada: lo que se pide es que ya esté callado
            continue
        if abs(mark["s_medido"] - mark["s_pedido"]) > order["margen_s"] or mark["subida_db"] < MIN_RISE_DB:
            stop(f"en la marca «{name}» ({mark['s_pedido']} s) no hay un ataque claro: {mark}")
    for quiet in found["silencios"]:
        if quiet["desde_s"] == order["marcas"]["pausa"] and quiet["al_empezar_db"] > QUIET_DB:
            stop(f"en la pausa ({quiet['desde_s']} s) aún suena algo: {quiet['al_empezar_db']} dB de la mezcla y el máximo son {QUIET_DB}")
        if quiet["al_acabar_db"] > QUIET_DB:
            stop(f"el silencio de {quiet['desde_s']} s acaba a {quiet['al_acabar_db']} dB de la mezcla y el máximo son {QUIET_DB}")
    if found["ultimos_0_1_s_db"] > QUIET_DB:
        stop(f"al final quedan {found['ultimos_0_1_s_db']} dB: no se ha apagado")
    for block in BLOCKS.values():
        level = found["nivel_por_tramo_db"][block["tramo"][0]]
        if abs(level - block["nivel_db"]) > LEVEL_SLACK:
            stop(f"el tramo «{block['tramo'][0]}» suena a {level} dB y el plan pide {block['nivel_db']}")
    return extra


def check_folder(out, redo=False):
    """La carpeta se sustituye entera: solo puede tener lo que hace este script, y con algo dentro hace falta `redo`."""
    out = Path(out).resolve()
    old = tribu.old_copy(out)                                   # la aparta `tribu.swap`
    if old.exists():
        raise SystemExit(f"quedó una copia de un intento anterior en {old}: mírala antes de seguir")
    if not out.exists():
        return
    there = {p.name for p in out.iterdir()} if out.is_dir() else {out.name}
    if there - set(FILES) or not out.is_dir():
        raise SystemExit(f"en {out} hay cosas que no son de tarkor.py ({', '.join(sorted(there - set(FILES)))}): elige otra carpeta en --salida")
    if there and not redo:
        raise SystemExit(f"en {out} ya está la pieza: para sustituirla, --rehacer")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check_chosen(path):
    """El WAV que la persona eligió, y no otro: su huella está en la hoja de dirección."""
    path = Path(path).resolve()
    sheet = json.loads(ENCARGO.with_name(f"{ID}.direccion.json").read_text(encoding="utf-8"))
    print_of = next(s["huella"] for s in sheet["muestras"] if s["id"] == SAMPLE)
    if not path.is_file() or sha(path) != print_of:
        raise SystemExit(f"{path} no es la {SAMPLE} que eligió la persona (huella {print_of[:12]}…)")
    return path


def make(base, out, video, chosen=CHOSEN, encargo=ENCARGO, redo=False):
    order = read_order(encargo)                                 # la puerta, antes que nada
    length = order["duracion_s"]
    tribu.check_music()
    check_score()
    notes, hits = starts(order)
    check_silences(order, notes + hits)
    video, chosen = voz.check_video(video, length), check_chosen(chosen)
    sonido.check_outside_repo(out)
    check_folder(out, redo)
    found = problems(base)
    if found:
        raise SystemExit("No se puede tocar; instálalo como dice motor/muestreado.md:\n- " + "\n- ".join(found))
    base, out = Path(base).resolve(), Path(out).resolve()
    (base / "trabajo").mkdir(exist_ok=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    works = [Path(tempfile.mkdtemp(dir=base / "trabajo", prefix="tarkor-")) for _ in range(2)]
    new = Path(tempfile.mkdtemp(dir=out.parent, prefix=".nuevas-"))
    try:
        for work in works:                                      # dos veces entera: tiene que salir lo mismo
            (work / "encargo.json").write_text(json.dumps(order))
            in_image(base, work, chosen, "dentro")
        prints = [sha(work / "entera.f32.wav") for work in works]
        if prints[0] != prints[1]:
            raise SystemExit("dos renders seguidos no dan lo mismo")
        work = works[0]
        report = json.loads((work / "medidas.json").read_text())
        target, final = master(work, lambda gain: in_image(base, work, chosen, "frenar", "--ganancia", f"{gain:.3f}"))
        wav, mp3, mp4 = (new / f for f in FILES[:3])
        arreglos.ffmpeg("-i", work / "frenada.f32.wav", "-c:a", "pcm_s24le", wav)
        measured = {"segundos": sonido.seconds_of(wav), "formato": format_of(wav), "lufs_pedidos": target, **sonido.loudness(wav),
                    "igual_que_la_muestra_antes_del_freno": report["igual_que_la_muestra_antes_del_freno"], **final}
        measured.update(check_audio(measured, order))
        arreglos.ffmpeg("-i", wav, "-c:a", "libmp3lame", "-b:a", "320k", mp3)
        arreglos.ffmpeg("-i", video, "-i", wav, "-map", "0:v:0", "-map", "1:a:0", "-c:v", "libx264", "-preset", "veryfast", "-crf", 17, "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "256k", "-t", length, "-movflags", "+faststart", mp4)
        card = {"pieza": NAME, "encargo": ID, "nace_de": order["muestra"],
                "que_es": "La pieza entera. Esta ficha no dice si está aprobada: eso vive en docs/records/escuchas.jsonl. Las cifras son hechos, no calidad.",
                "musica": "propia del taller", **measured,
                "render_repetido": {"iguales": True, "sha256_antes_del_freno": prints[0]},
                "espejo": {"chelos": [n for n, *_ in MOTIF], "trombones": [n for n, *_ in BACKWARDS],
                           "que": "las alturas de los trombones son las de los chelos leídas del final al principio, una octava abajo; "
                                  "las duraciones van a la vez en los dos, no al revés. Los golpes se leen igual en los dos sentidos, con los lados cambiados"},
                "nada_empieza_en_los_silencios": True,
                "segunda_parte": BLOCKS,
                "partes": [dict(zip(("voz", "instrumento", "db", "posicion"), p)) for p in tribu.PIECES[SAMPLE]["partes"]],
                "cadena": {"interprete": "sfizz_render 1.2.3", "semilla": sonido.SEED, "sala_db": tribu.PIECES[SAMPLE]["sala"], "golpes_redondeados": tribu.ROUND,
                           "fundido_de_cada_golpe_s": f"{HIT_FADE}, solo en la segunda parte",
                           "freno": {"techo_dbtp": CEILING, "anticipacion_s": 2 * LOOK_S, "suelta_s": RELEASE_S, "maximo_permitido_db": MAX_BRAKE_DB}},
                "bancos": {k: sonido.BANKS[k] for k in ("vsco2", "vcsl")}, "afinacion_corregida_solo_25_cents": report["dudosas"], "muestras": report["muestras"],
                "video": {"archivo": video.name, "sha256": sha(video), "sonido_del_video": "quitado"},
                "sha256": {SAMPLE: sha(chosen), **{p.name: sha(p) for p in (wav, mp3, mp4)}}}
        (new / "ficha.json").write_text(json.dumps(card, ensure_ascii=False, indent=1) + "\n")
        new.chmod(0o755)
        check_folder(out, redo)                                 # otra vez: el render tarda, y `swap` borra lo que haya
        tribu.swap(new, out)
        return card
    finally:
        for folder in (*works, new):
            shutil.rmtree(folder, ignore_errors=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("orden", choices=("comprobar", "hacer", "dentro", "frenar"))
    parser.add_argument("--base", default=str(sonido.BASE))
    parser.add_argument("--salida")
    parser.add_argument("--video")
    parser.add_argument("--muestra", default=str(CHOSEN), help="el WAV de la muestra elegida, para comparar la primera parte")
    parser.add_argument("--trabajo")
    parser.add_argument("--ganancia", type=float)
    parser.add_argument("--rehacer", action="store_true", help="sustituye la pieza que ya haya en --salida")
    args = parser.parse_args(argv)
    if args.orden in ("dentro", "frenar"):
        if not (Path(__file__).resolve().parent == Path("/") and Path("/run/.containerenv").exists()):      # tocan sin pasar la puerta
            raise SystemExit(f"`{args.orden}` solo corre dentro de la imagen, lanzado por `hacer`")
        with tribu.own_instruments():
            inside(args.base, args.trabajo, "/elegida.wav") if args.orden == "dentro" else brake(args.trabajo, args.ganancia)
        return 0
    if args.orden == "comprobar":
        order = read_order()
        check_score()
        notes, hits = starts(order)
        check_silences(order, notes + hits)
        found = problems(args.base)
        print("\n".join(found) or "Está todo: el encargo, la Dirección, la partitura, los bancos y sus muestras.")
        return 1 if found else 0
    if not args.salida or not args.video:
        parser.error("hacer necesita --salida y --video")
    card = make(args.base, args.salida, args.video, args.muestra, redo=args.rehacer)
    said = ("formato", "lufs_pedidos", "lufs", "excepcion_de_volumen", "pico", "lra", "igual_que_la_muestra_antes_del_freno", "freno", "marcas", "silencios",
            "ultimos_0_1_s_db", "nivel_por_tramo_db", "perdida_en_mono_db", "bandas")
    print(json.dumps({k: card[k] for k in said if k in card}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
