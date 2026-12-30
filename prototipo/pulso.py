"""El tempo declarado y la repetición (GVMG-31). Lo llama `coherencia.py`; las cifras medidas, en `docs/tasks/GVMG-31.md`."""
import cmath
import itertools
import math
import operator

import defectos

CHUNK_S = 8.0                        # el tramo se juzga por trozos: un pulso que se para y vuelve no cuenta como otro paso
CHUNK_ATTACKS, ATTACKS = 4, 8        # con menos ataques en un trozo, o en el tramo, no hay rejilla que mirar
FIT, GOOD_PART = 0.6, 0.75           # un trozo casa desde 0,6 (1 es exacto; al azar, 0,3), y tienen que casar tres de cada cuatro
NEAR = 0.10                          # otro paso se busca a un 10 % del declarado
PAUSE_S = 3.0                        # sin ataques tanto rato, el pulso se ha parado (`B-1`: 6 s), y vuelve en otra fase
DRIFT, DRIFT_S = 0.0035, 0.05        # se corre: más de un 0,35 % de paso y 50 ms en lo mirado
PACE_REACH, PACE_STEP = 0.04, 0.0002         # el paso que suena se busca a un 4 % del declarado, de 0,02 en 0,02 %
TIE = 0.02                           # los pasos que alinean a menos de un 2 % del mejor empatan, y vale el más cercano al declarado
PACE_ATTACKS = 3                             # con menos ataques entre dos pausas, esa parte no dice a qué paso va

WINDOW_S, LAG_S, LEAST_S = 4.0, 1.0, 8.0     # ventanas de 4 s con la copia a 1 s o más, en piezas de 8 s o más
RANGE_DB, SILENT_DB = 45, -40        # el perfil de cada instante, en dB sobre 45 bajo su máximo; 40 dB bajo el más fuerte es silencio
SAME = 0.98                          # parecido desde el que dos ventanas son un calco; lo medido, en `docs/tasks/GVMG-31.md`
STILL = 0.985                        # una ventana cuyos instantes se parecen así entre sí es un sonido tenido: no hay nada que repetir
SMOOTH_S = 0.2                       # para eso, cada instante es la media de 0,2 s: un vibrato no es algo que cambie
REPEAT_PCT = 30                      # entre las aprobadas y la rechazada por repetitiva: las cifras, en la ficha
STRIDE = 2                           # de cada ventana, un instante de cada dos (la mitad de cuentas); la distancia, cada 50 ms: con 100, un
                                     # bucle cuyo compás no cae en un instante (105 ppm) no se ve


def fit(times, step):
    """El vector medio de las fases de `times` en una rejilla de `step` s: 1 si todos caen en ella, 0 si caen en cualquier sitio."""
    return sum(cmath.exp(2j * math.pi * t / step) for t in times) / len(times)


def judged(attacks, begin, end, step):
    """[(comienzo, ataques, vector o None)] de cada trozo de `CHUNK_S` del tramo, solapados a la mitad."""
    starts = [begin]
    while starts[-1] + CHUNK_S < end - 0.5:
        starts.append(min(starts[-1] + CHUNK_S / 2, end - CHUNK_S))
    out = []
    for start in starts:
        inside = [t for t in attacks if start - 0.05 <= t < min(start + CHUNK_S, end) - 0.05]
        out.append((start, inside, fit(inside, step) if len(inside) >= CHUNK_ATTACKS else None))
    return out


def good(chunk):
    return chunk[2] is not None and abs(chunk[2]) >= FIT


def best_pace(attacks, begin, end, ppm, parts):
    """(parte de trozos que casan, ajuste medio, ppm) del paso cercano que mejor casa."""
    found = []
    for k in range(-100, 101):
        other = ppm * (1 + NEAR * k / 100)
        chunks = judged(attacks, begin, end, 60 / other / parts)
        found.append((sum(map(good, chunks)) / len(chunks), sum(abs(c[2] or 0) for c in chunks) / len(chunks), other))
    return max(found)


def drift(attacks, step):
    """(cuánto se aparta el paso que suena del declarado, en partes de este, y los segundos que abarca lo mirado), o None si no
    hay con qué estimarlo. Cuentan todos los ataques a la vez: el paso es el que mejor los alinea dentro de cada parte entre
    pausas; con ataques muy separados y regulares hay varios casi iguales, y vale el más cercano al declarado. Tras una pausa de `PAUSE_S` el pulso puede volver en otra fase, y eso no es correrse."""
    parts = [[]]
    for t in attacks:
        if parts[-1] and t - parts[-1][-1] > PAUSE_S:
            parts.append([])
        parts[-1].append(t)
    parts = [part for part in parts if len(part) >= PACE_ATTACKS]
    span = sum(part[-1] - part[0] for part in parts)
    if not span:
        return None

    def aligned(off):
        return sum(abs(fit(part, step * (1 + off))) * len(part) for part in parts)

    fine = min(PACE_STEP, step / span / 10)                  # en un tramo muy largo el máximo es estrecho
    reach = math.ceil(PACE_REACH / fine)
    scores = [aligned(k * fine) for k in range(-reach, reach + 1)]

    def refined(index):
        return max(((index - reach + k / 10) * fine for k in range(-10, 11)), key=aligned)

    top = max(scores)
    peaks = [refined(i) for i, score in enumerate(scores)             # cada máximo local alto, afinado antes de compararlos
             if score >= 0.9 * top and score >= max(scores[max(i - 1, 0):i + 2])]
    best = max(map(aligned, peaks))
    return min((off for off in peaks if aligned(off) >= (1 - TIE) * best), key=abs), span


def stretch_problems(attacks, where, stretch):
    begin, end, ppm, parts = stretch["desde_s"], stretch["hasta_s"], stretch["ppm"], stretch["partes"]
    step, asked = 60 / ppm / parts, f"se pide {ppm:g} ppm en {parts} partes de {begin:g} a {end:g} s"
    inside = [t for t in attacks if begin - 0.05 <= t < end - 0.05]
    measures = {"ataques": len(inside)}
    if len(inside) < ATTACKS:
        return [f"{where}: {asked} y no se puede mirar: hay {len(inside)} ataques, y hacen falta {ATTACKS}, {defectos.at(begin)}"], measures
    chunks = judged(attacks, begin, end, step)
    fits = sorted(abs(c[2] or 0) for c in chunks)
    measures["ajuste"] = round(fits[len(fits) // 2], 2)
    if sum(map(good, chunks)) < GOOD_PART * len(chunks):
        share, _, other = best_pace(attacks, begin, end, ppm, parts)
        first = next(c for c in chunks if not good(c))
        if share >= GOOD_PART:
            measures["ppm"] = round(other, 1)
            return [f"{where}: {asked} y el paso no es ese: lo que casa cerca son {other:.1f} ppm, {defectos.at(first[0])}"], measures
        why = "hay pocos ataques" if first[2] is None else f"los ataques no caen en la rejilla (ajuste {abs(first[2]):.2f}, mínimo {FIT:g})"
        return [f"{where}: {asked} y no hay un pulso claro: {why}, {defectos.at(first[0])}"], measures
    estimate = drift(inside, step)
    if estimate is None:
        return [], measures
    slope, span = estimate
    pace = ppm / (1 + slope)
    measures["ppm"] = round(pace, 1)
    if abs(slope) <= DRIFT or abs(slope) * span < DRIFT_S:
        return [], measures
    return [f"{where}: {asked} y el pulso se corre: va a {pace:.1f} ppm, y en {span:.0f} s se "
            f"{'retrasa' if slope > 0 else 'adelanta'} {abs(slope) * span * 1000:.0f} ms, {defectos.at(begin)}"], measures


def tempo_problems(attacks, stretches):
    found, measures = [], []
    for index, stretch in enumerate(stretches):
        problems, measured = stretch_problems(attacks, f"coherencia.tempo[{index}]", stretch)
        found += problems
        measures.append(measured)
    return found, measures


def profiles(rows):
    """Cada instante como un vector de longitud 1; el silencio, en una dimensión aparte: se parece a otro silencio y a nada más."""
    loud = max(map(sum, rows))
    out, sounding = [], []
    for row in rows:
        top = max(row)                       # frente a sí mismo: un acorde que se apaga sigue siendo el mismo, y lo tenido no cuenta
        feature = [max(0.0, 10 * math.log10(v / top) + RANGE_DB) if v > 0 else 0.0 for v in row] if top > 0 else []
        norm = math.hypot(*feature)
        heard = bool(norm) and sum(row) > loud * 10 ** (SILENT_DB / 10)
        out.append([v / norm for v in feature] + [0.0] if heard else [0.0] * len(row) + [1.0])
        sounding.append(heard)
    return out, sounding


def smoothed(units, sounding, span):
    """Cada instante, como la media de los `span` que lo rodean y suenan, de longitud 1."""
    out = []
    for i, unit in enumerate(units):
        near = [units[k] for k in range(max(i - span // 2, 0), min(i - span // 2 + span, len(units))) if sounding[k]]
        mean = list(map(sum, zip(*near)))
        norm = math.hypot(*mean)
        out.append([v / norm for v in mean] if norm else unit)
    return out


def moving(units, sounding, size):
    """¿Qué ventanas tienen algo que repetir? Medio sonando como poco, y sus instantes no todos iguales."""
    out = []
    for first in range(len(units) - size + 1):
        heard = [u for u, s in zip(units[first:first + size], sounding[first:first + size]) if s]
        mean = list(map(sum, zip(*heard)))
        out.append(len(heard) * 2 >= size and defectos.dot(mean, mean) / len(heard) ** 2 < STILL)
    return out


def repetition_problems(rows, step_s, accepted):
    """(fallos, porcentaje o None) de las ventanas que tienen una gemela casi igual; `accepted` solo afloja el límite."""
    if len(rows) * step_s < LEAST_S - 1e-9:
        return [], None
    size, least_lag, every = round(WINDOW_S / step_s), round(LAG_S / step_s), step_s * STRIDE
    units, sounding = profiles(rows)
    mine, width = units[::STRIDE], size // STRIDE
    count = (len(units) - size) // STRIDE + 1
    best = [0.0] * count
    for lag in range(least_lag, len(units) - size + 1):
        total = list(itertools.accumulate(map(defectos.dot, mine, units[lag::STRIDE]), initial=0.0))
        sums = list(map(operator.sub, total[width:], total))[:count]        # la suma de cada ventana que cabe con esta distancia
        best[:len(sums)] = map(max, best, sums)
        back = lag // STRIDE                                              # la copia también tiene gemela: la de atrás
        sums = sums[:count - back]
        best[back:back + len(sums)] = map(max, best[back:], sums)
    counts = moving(smoothed(units, sounding, round(SMOOTH_S / step_s))[::STRIDE], sounding[::STRIDE], width)
    same = [value / width >= SAME and counts[i] for i, value in enumerate(best)]
    part = round(100 * sum(same) / count)
    limit = max(REPEAT_PCT, accepted or 0)
    if part <= limit:
        return [], part
    first = max((i for i in range(count) if same[i]), key=lambda i: (round(best[i] / width, 4), -i))
    window = [v for u in mine[first:first + width] for v in u]
    twin = max((k for k in range(len(units) - size + 1) if abs(k - first * STRIDE) >= least_lag),
               key=lambda k: defectos.dot(window, [v for u in units[k:k + size:STRIDE] for v in u]))
    asked = f"{limit:g} %" + (f", lo aceptado (sin la excepción, {REPEAT_PCT})" if limit > REPEAT_PCT else "")
    return [f"la repetición: el {part} % de la pieza (ventanas de {WINDOW_S:g} s) es casi un calco de otra parte y el límite es {asked}; "
            f"de {first * every:.2f} a {first * every + WINDOW_S:.2f} s está casi igual en {twin * step_s:.2f} s"], part
