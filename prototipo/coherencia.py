"""Si la música es la que el propio Encargo declara (GVMG-31): la tonalidad, el tempo, la nota que empieza en una marca, el Motivo y
la repetición (el tempo y la repetición se miden en `pulso.py`).

`coherence_problems` lo llama `comprobador.py`. No juzga el gusto (Q-10): lo que no se declara no se mira, salvo la repetición, que va siempre desde 8 s.
La base es la energía de cada semitono (33 a 96 de MIDI) cada 50 ms. Solo biblioteca estándar y ffmpeg. Lo medido, en `docs/tasks/GVMG-31.md`.
"""
import array
import bisect
import itertools
import math
import operator
import subprocess

import defectos
import notas
import pulso

FS, HOP = 8000, 400                          # mono a 8 kHz, un instante cada 50 ms
STEP_S = HOP / FS
LOW, HIGH = notas.HEARD
CYCLES, LONGEST_S = 30, 0.4                  # cada ventana, 30 ciclos (un semitono queda fuera), y como mucho 400 ms
EARLY = 4                                    # instantes antes del segundo 0: una nota que suena desde el principio también empieza

MAJOR = (6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88)     # perfiles de Krumhansl y Kessler
MINOR = (6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17)
KEY_GAP = 0.10                               # en las diez aprobadas, la verdadera queda a 0,05 como mucho de la mejor
HELD, PEAK_DB, HELD_PART = 2, 6, 0.05        # sin altura: menos de un 5 % de la fuerza en picos que aguantan 0,1 s y sacan 6 dB a los de a dos
                                             # semitonos (ruido y tambor, 2 % o menos; las diez, 13 % o más; notas secas de 0,1 s, 34 %)
QUIET = 1e-3                                 # los instantes 30 dB por debajo del más fuerte no cuentan

RISE_DB, DIP_DB = 6, 1                       # una nota empieza si sube 6 dB; una caída de menos de 1 dB no parte la subida
NOTE_DB = -25                                # y se oye frente al total de su instante
FAINT_DB = -35                               # y frente al instante más fuerte: la verdadera más floja, a −23; el soplo de antes de un ataque, por debajo de −40
HARMONIC_DB, HARMONICS = 5, (12, 19, 24, 28) # armónico (2.º a 5.º): a la vez empieza, 5 dB más fuerte, la de esa distancia por debajo
# Y no pasa de lo que daría un timbre corriente, comparado con otro armónico de la misma nota grave: {distancia: (la del otro, dB de más)}
TIMBRE = {12: (19, 12), 19: (12, 5), 24: (19, 5), 28: (24, 5)}
TOGETHER_S = 0.08
CLEAR_DB = -12                               # la que empieza en lugar de la pedida se nombra si es así de clara
SLACK_S = STEP_S                             # el comienzo se sabe con un instante de holgura

GAP_S = (0.1, 6.0)                           # «cualquier velocidad»: de 0,1 a 6 s entre las dos notas más juntas del Motivo
TOL_S, TOL_PART = 0.05, 0.25                 # cada nota, a 50 ms de su sitio (la peor verdadera, a 36 ms), y nunca a más de un cuarto de ese hueco
INTRUDER_DB, INTRUDER_REACH = 2.5, 2         # entre dos notas del Motivo no empieza otra 2,5 dB más fuerte que las dos, hasta 2 semitonos fuera
SLOW_S, SLOW_INTRUDER_DB = 2.0, -3           # con las notas a más de 2 s, ni 3 dB más floja: con el margen de arriba, los falsos se doblan


def db(power):
    return 10 * math.log10(power) if power > 0 else -200.0


class Base:
    """La energía de cada semitono cada 50 ms de un audio."""

    def __init__(self, path):
        raw = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-ac", "1", "-ar", str(FS), "-f", "f32le", "-"],
                             capture_output=True, check=True).stdout
        samples = array.array("f", raw).tolist()
        pad = [0.0] * int(LONGEST_S * FS + EARLY * HOP)
        signal, kernels = pad + samples + pad, []
        for note in range(LOW, HIGH + 1):
            hertz = 440 * 2 ** ((note - 69) / 12)
            size = max(int(min(CYCLES * FS / hertz, LONGEST_S * FS)), HOP)     # ni menos de un salto: quedarían huecos sin mirar
            window = [0.5 - 0.5 * math.cos(2 * math.pi * (k + 0.5) / size) for k in range(size)]
            scale = sum(window) / 2
            kernels.append((size, *([w * wave(2 * math.pi * hertz * k / FS) / scale for k, w in enumerate(window)] for wave in (math.cos, math.sin))))
        self.rows = []
        for centre in range(len(pad) - EARLY * HOP, len(pad) + len(samples) + EARLY * HOP, HOP):
            row = []
            for size, cosine, sine in kernels:
                part = signal[centre - size // 2:centre - size // 2 + size]
                row.append(defectos.dot(part, cosine) ** 2 + defectos.dot(part, sine) ** 2)
            self.rows.append(row)
        self.totals = list(map(sum, self.rows))
        self.found = {}

    def second(self, index):
        return (index - EARLY) * STEP_S

    def onsets(self, note):
        """[(segundo, dB frente al total)] de cada vez que empieza `note`."""
        def harmonic(second, strength):
            return any(abs(other - second) <= TOGETHER_S and power >= strength * 10 ** (HARMONIC_DB / 10)
                       and self.usual(note - below, below, second, strength)
                       for below in HARMONICS if note - below >= LOW for other, _, power in self.starts(note - below))

        return [(second, level) for second, level, power in self.starts(note) if not harmonic(second, power)]

    def usual(self, low, distance, second, strength):
        """¿Cabe `strength` como armónico de `low` a `distance` semitonos? Mucho más fuerte que otro armónico suyo, es una nota tocada."""
        other, excess = TIMBRE[distance]
        if low + other > HIGH:
            return True
        first = max(int(second / STEP_S) + EARLY - 1, 0)
        there = max((row[low + other - LOW] for row in self.rows[first:first + 7]), default=0.0)
        return strength <= there * 10 ** (excess / 10)

    def sounding(self, note, second):
        """¿Suena ya clara `note` en ese segundo?"""
        row = self.rows[min(max(round(second / STEP_S) + EARLY, 0), len(self.rows) - 1)]
        k, least = note - LOW, max(self.totals) * 10 ** (FAINT_DB / 10)
        return row[k] > least and row[k] >= max(row[max(k - 1, 0):k + 2]) and row[k] >= sum(row) * 10 ** (NOTE_DB / 10)

    def starts(self, note):
        """[(segundo, dB frente al total, energía)] de cada subida de un semitono, sea nota o armónico."""
        if note not in self.found:
            self.found[note] = self.rises(note - LOW)
        return self.found[note]

    def rises(self, k):
        energy = [row[k] for row in self.rows]
        least = max(self.totals, default=0.0) * 10 ** (FAINT_DB / 10)
        rise, dip = 10 ** (RISE_DB / 10), 10 ** (-DIP_DB / 10)
        found, valley, crest = [], 0, 0

        def close():
            top, bottom = energy[crest], energy[valley]
            if top <= max(bottom * rise, least):
                return
            near = [sum(row[q] for row in self.rows[crest:crest + 3]) for q in range(max(k - 1, 0), min(k + 2, len(self.rows[0])))]
            level = db(top / self.totals[crest])
            if near[k - max(k - 1, 0)] < max(near) or level < NOTE_DB:
                return
            half = ((math.sqrt(top) + math.sqrt(bottom)) / 2) ** 2       # la mitad de la subida en amplitud: el centro de la ventana en el ataque
            at = next(i for i in range(valley + 1, crest + 1) if energy[i] >= half)
            part = (half - energy[at - 1]) / (energy[at] - energy[at - 1])
            found.append((self.second(at - 1 + part), level, top))

        for i in range(1, len(energy)):
            if energy[i] >= energy[crest]:
                crest = i
            elif energy[i] < energy[crest] * dip:                        # ya baja: se cierra la subida y se busca el siguiente valle
                if crest > valley:
                    close()
                    valley = crest = i
                if energy[i] <= energy[valley]:
                    valley = crest = i
        if crest > valley:
            close()
        return found


def chroma(base):
    """(las doce clases de altura, qué parte de la fuerza está en picos que aguantan), de los picos entre semitonos vecinos."""
    total, held, strength = [0.0] * 12, 0.0, 0.0
    least, out = max(base.totals, default=0.0) * QUIET, 10 ** (PEAK_DB / 10)
    runs = [0] * (HIGH - LOW + 1)
    for row, whole in zip(base.rows, base.totals):
        if not whole > least:
            runs = [0] * len(runs)
            continue
        for k, value in enumerate(row):
            share = math.sqrt(value / whole)
            strength += share
            if 0 < k < len(row) - 1 and value >= row[k - 1] and value >= row[k + 1]:
                total[(k + LOW) % 12] += share
                sharp = value >= out * max(row[k - 2] if k > 1 else 0.0, row[k + 2] if k + 2 < len(row) else 0.0)
                runs[k] = runs[k] + 1 if sharp else 0                    # un bulto ancho, como los del ruido, no cuenta
                if runs[k] >= HELD:
                    held += share
            else:
                runs[k] = 0
    return total, held / strength if strength else 0.0


def correlation(one, other):
    a, b = sum(one) / len(one), sum(other) / len(other)
    top = sum((x - a) * (y - b) for x, y in zip(one, other))
    bottom = math.sqrt(sum((x - a) ** 2 for x in one) * sum((y - b) ** 2 for y in other))
    return top / bottom if bottom else 0.0


def key_scores(classes):
    """{(tónica, modo): correlación} de las 24 tonalidades."""
    return {(tonic, mode): correlation(classes[tonic:] + classes[:tonic], profile)
            for tonic in range(12) for mode, profile in (("mayor", MAJOR), ("menor", MINOR))}


def key_name(found):
    return f"{notas.SPOKEN[found[0]]} {found[1]}"


def key_problems(base, declared):
    wanted = notas.key(declared)
    if wanted is None:
        return [f"coherencia.tonalidad: no se entiende {declared!r}"], {}
    classes, held = chroma(base)
    if not any(classes) or held < HELD_PART:
        return [f"coherencia.tonalidad: se pide {declared} y no se puede decir: el audio no tiene altura clara "
                f"(solo el {held:.0%} de la fuerza está en notas que aguantan, mínimo {HELD_PART:.0%})"], {"altura": round(held, 2)}
    scores = key_scores(classes)
    best = max(scores, key=scores.get)
    measures = {"declarada": round(scores[wanted], 2), "mejor": key_name(best), "mejor_correlacion": round(scores[best], 2), "altura": round(held, 2)}
    if scores[best] - scores[wanted] <= KEY_GAP:
        return [], measures
    return [f"coherencia.tonalidad: se pide {declared} ({scores[wanted]:.2f}) y lo que más se parece es {key_name(best)} ({scores[best]:.2f}): "
            f"la diferencia pasa de {KEY_GAP:g}"], measures


def note_problems(base, name, mark):
    where, asked, second, margin = f"marcas.{name}", mark["nota"], mark["s"], mark["margen_s"]
    wanted = notas.midi(asked)
    if wanted is None or not LOW <= wanted <= HIGH:
        return [f"{where}: se pide {asked} y no se puede mirar: solo se miran de {notas.spoken(LOW)} a {notas.spoken(HIGH)}, {defectos.at(second)}"], {}

    def inside(note):
        return [(s, level) for s, level in base.onsets(note) if abs(s - second) <= margin + SLACK_S + 1e-9]

    hits = inside(wanted)
    if hits:
        return [], {"s": round(min(hits, key=lambda h: abs(h[0] - second))[0], 2)}
    clear = max(((level, s, note) for note in range(LOW, HIGH + 1) for s, level in inside(note) if level >= CLEAR_DB), default=None)
    there = f"ahí empieza {notas.spoken(clear[2])} ({defectos.at(clear[1])})" if clear else "ahí no empieza ninguna nota clara"
    if base.sounding(wanted, second - margin):
        there += f"; {asked} ya sonaba, y repetida mientras suena no se distingue"
    return [f"{where}: se pide que empiece {asked} a {margin:g} s o menos y {there}, {defectos.at(second)}"], {}


def motif_hits(onsets, times):
    """[(primer segundo, último, peor desvío, segundos de cada nota)] donde las notas empiezan con las proporciones de `times`, en orden de tiempo."""
    order = sorted(range(len(times)), key=times.__getitem__)
    first, last = order[0], order[-1]
    span = times[last] - times[first]
    gap = min(b - a for a, b in itertools.pairwise(sorted(set(times))))
    shortest, longest = (bound * span / gap for bound in GAP_S)
    found = []
    for start in onsets[first]:
        ends = onsets[last]
        for end in ends[bisect.bisect_left(ends, start + shortest - TOL_S):bisect.bisect_right(ends, start + longest + TOL_S)]:
            pace = (end - start) / span
            tolerance = min(TOL_S, TOL_PART * gap * pace)
            seen = []
            for seconds, when in zip(onsets, times):
                expected = start + (when - times[first]) * pace
                k = bisect.bisect_left(seconds, expected)
                near = min(seconds[max(k - 1, 0):k + 1], key=lambda s: abs(s - expected), default=math.inf)
                if abs(near - expected) > 2 * tolerance:
                    break
                seen.append(near)
            else:                                                        # la recta que mejor pasa por todas: un extremo movido no arrastra a las demás
                mean_t, mean_s = sum(times) / len(times), sum(seen) / len(seen)
                slope = sum(map(operator.mul, (t - mean_t for t in times), (s - mean_s for s in seen))) / sum((t - mean_t) ** 2 for t in times)
                off = max(abs(s - mean_s - slope * (t - mean_t)) for t, s in zip(times, seen))
                if slope > 0 and off <= min(TOL_S, TOL_PART * gap * slope) and GAP_S[0] - 0.01 <= gap * slope <= GAP_S[1] + 0.01:
                    found.append((seen[first], seen[last], off, seen))
    return found


def apart(found):
    """Las apariciones que no se pisan, las más que se puede: dos que comparten tiempo son la misma."""
    kept, free = [], -math.inf
    for start, end, *_ in sorted(found, key=lambda hit: (hit[1], hit[2])):
        if start > free + TOL_S:                  # compartir una nota también es pisarse
            kept.append(start)
            free = end if end > start else math.inf
    return kept


def melody(base, values, times, found):
    """(lo que es una melodía, [(primer segundo, segundo de la intrusa)] de lo que no): entre dos de sus notas seguidas no empieza otra,
    en su registro, claramente más fuerte que las dos.

    Sin esto, en una pieza densa casi cualquier cuatro notas casan; con un margen más bajo, un acompañamiento en el registro rompe la melodía."""
    loud = {}
    for note in range(max(min(values) - INTRUDER_REACH, LOW), min(max(values) + INTRUDER_REACH, HIGH) + 1):
        kept = {second for second, _ in base.onsets(note)}          # por su energía y no frente al total, que crece con lo que aún suena
        loud[note] = {second: db(power) for second, _, power in base.starts(note) if second in kept}
    others = sorted((second, level, note) for note, starts in loud.items() for second, level in starts.items())
    order = sorted(range(len(times)), key=times.__getitem__)

    def intruder(seen):
        """El segundo de la primera intrusa, o None."""
        own = set(zip(values, seen))                                    # solo sus propios ataques: la vecina repetida sí cuenta
        spacing = min(b - a for a, b in itertools.pairwise(sorted(set(seen))))
        margin = INTRUDER_DB if spacing <= SLOW_S else SLOW_INTRUDER_DB
        for one, two in itertools.pairwise(order):
            least = max(loud[values[one]][seen[one]], loud[values[two]][seen[two]]) + margin
            first = bisect.bisect_right(others, (seen[one] + TOGETHER_S, math.inf))
            end = bisect.bisect_left(others, (seen[two] - TOGETHER_S,))
            for second, level, note in others[first:end]:
                if level >= least and (note, second) not in own:
                    return second
        return None

    clean, broken = [], []
    for hit in found:
        second = intruder(hit[3])
        if second is None:
            clean.append(hit)
        else:
            broken.append((hit[0], second))
    return clean, broken


def motif_problems(base, motif):
    names, times, wanted = [n for n, _ in motif["notas"]], [float(t) for _, t in motif["notas"]], motif["veces"]
    said = " ".join(names)
    values = [notas.midi(name) for name in names]
    if any(v is None or not LOW <= v <= HIGH for v in values):
        return [f"coherencia.motivo: se pide {said} y no se puede mirar: solo se miran notas de {notas.spoken(LOW)} a {notas.spoken(HIGH)}"], {}
    if len(set(times)) < 2:
        return [f"coherencia.motivo: se pide {said} y no se puede mirar: hacen falta dos notas a distinto tiempo"], {}
    clean, broken = melody(base, values, times, motif_hits([[s for s, _ in base.onsets(v)] for v in values], times))
    found = apart(clean)
    measures = {"veces": len(found), "s": [round(s, 2) for s in found]}
    if len(found) >= wanted:
        return [], measures
    heard = f" (en {', '.join(f'{s:.2f}' for s in found)} s)" if found else ""
    crossed = [second for start, second in broken if all(abs(start - other) > TOL_S for other in found)]
    if crossed:
        heard += f"; suena además con otra nota en medio, {defectos.at(min(crossed))}"
    notes_in_time = [value for _, value in sorted(zip(times, values))]
    if any(one == two for one, two in itertools.pairwise(notes_in_time)):
        heard += "; una nota repetida mientras aún suena no cuenta como otra"
    return [f"coherencia.motivo: se pide {said} {wanted} veces y suena {len(found)}{heard} "
            f"(se busca con {GAP_S[1]:g} s como mucho entre sus notas más juntas)"], measures


def coherence_problems(path, piece, levels, attacks, light):
    """(fallos, medidas) de lo que la pieza, ya validada, declara; `levels`, `attacks` y `light` son del comprobador."""
    declared = piece.get("coherencia") or {}
    looks = []
    if "tonalidad" in declared:
        looks.append(("coherencia.tonalidad", "tonalidad", lambda base: key_problems(base, declared["tonalidad"])))
    if "tempo" in declared and declared["tempo"]:
        looks.append(("coherencia.tempo", "tempo", lambda base: pulso.tempo_problems(light, declared["tempo"])))
    if "motivo" in declared:
        looks.append(("coherencia.motivo", "motivo", lambda base: motif_problems(base, declared["motivo"])))
    for name, mark in piece["marcas"].items():
        if "nota" in mark:
            looks.append((f"marcas.{name}", name, lambda base, name=name, mark=mark: note_problems(base, name, mark)))
    if levels is None or levels.count >= pulso.LEAST_S * 100:     # `count`, en centésimas: una pieza corta no calcula la base
        accepted = piece.get("aceptado", {}).get("repetido_pct", {}).get("valor")
        looks.append(("la repetición", "repetido_pct", lambda base: pulso.repetition_problems(base.rows[EARLY:-EARLY], STEP_S, accepted)))
    found, measures, base = [], {}, None
    for where, key, look in looks:
        try:
            base = base or Base(path)
            problems, measured = look(base)
        except defectos.EXPECTED as error:
            reason = defectos.failed(error).removeprefix("defectos: no se han podido mirar: ")
            problems, measured = [f"{where}: no se ha podido mirar: {reason}"], {}
        found += problems
        if measured not in ({}, [], None):
            if where.startswith("marcas."):
                measures.setdefault("notas", {})[key] = measured
            else:
                measures[key] = measured
    return found, measures
