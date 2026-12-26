"""Lo que está roto en la onda aunque el Encargo se cumpla (GVMG-30): clics, recortes, microcortes, bordes, fase, graves, canal mudo y costura del bucle.

`defect_problems` lo llama `comprobador.py`; `common_problems` sirve para cualquier audio en s24le de 48 kHz estéreo, sin Encargo.
`T` es el nivel medio de todo el audio, los dos canales juntos. Solo biblioteca estándar y ffmpeg. Los umbrales y lo medido, en `docs/tasks/GVMG-30.md`.
"""
import itertools
import math
import operator
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor

RATE, FRAME_BYTES, LSB = 48000, 6, 2 ** -23
BLOCK = RATE // 100                          # las potencias se suman cada 10 ms
SIDES = ("izquierdo", "derecho")

CLICK_DB, CLICK_FLOOR_DB = 32, 60            # la tercera diferencia frente a la de su alrededor, y nunca frente a menos de T − 60
CLICK_N, NEAR_N = 8, 12                      # trozos de 8 muestras y, a cada lado, 12 (2 ms) sin el pegado
CLICK_APART_S = 0.01                         # dos aciertos más juntos son el mismo clic
SAME = 2.5 * LSB                             # «iguales»: ±2 del bit 24
CLIP_N, CLIP_OVER = 5, 0.5                   # muestras planas seguidas por encima de esta parte del pico de su canal
HOLD_N, HOLD_DB, HOLD_AROUND = 48, 30, 96    # microcorte: 1 ms quieto con sonido por encima de T − 30 en los 2 ms de cada lado
EDGE_DB = 20
PHASE_DB, BASS_DB = (2.5, 6), (1, 3)         # lo que se puede perder al sumar a mono: en todo y en 1 s
SOUND_DB = 20                                # fase y graves solo se miran donde suena por encima de T − 20
BASS_HZ = 120
MUTE_DB, OTHER_DB, MUTE_N = 36, 25, 20       # un canal bajo T − 36 con el otro sobre T − 25 durante 0,2 s
SEAM_CLICK_S, SEAM_DROP_DB, SEAM_HOLE_DB = 0.005, 12, 20
SEAM_N = 5                                   # los 50 ms de cada lado de la unión, en pasos de 10 ms
SEAM_AROUND = (0.3, 1.0)


def db(power):
    return 10 * math.log10(power) if power > 0 else -200.0


def at(second):
    return f"en {round(second, 2):g} s"


def ffmpeg(raw, graph):
    """Las muestras de `raw` pasadas por el filtro, en float de 32 bits."""
    out = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-f", "s24le", "-ar", str(RATE), "-ac", "2", "-i", "pipe:0",
                          "-filter_complex", graph, "-map", "[out]", "-c:a", "pcm_f32le", "-f", "f32le", "-"],
                         input=raw, capture_output=True, check=True).stdout
    return memoryview(out).cast("f")


def derivatives(raw):
    """Por canal, (muestras, primera diferencia, tercera diferencia), en tantos por uno del fondo de escala."""
    view = ffmpeg(raw, "[0:a]aformat=sample_fmts=dblp,asplit=2[x][a];[a]aderivative,asplit=2[one][b];"
                       "[b]aderivative,aderivative[three];[x][one][three]amerge=inputs=3[out]")
    channels = []
    for c in range(2):
        samples, one, three = (view[k + c::6].tolist() for k in (0, 2, 4))
        one[:1] = [0.0] * len(one[:1])               # las primeras no tienen de dónde restar
        three[:3] = [0.0] * len(three[:3])
        channels.append((samples, one, three))
    return channels


def block_sums(a, b):
    return [math.sumprod(a[k:k + BLOCK], b[k:k + BLOCK]) for k in range(0, len(a), BLOCK)]


def running(values):
    return [0.0, *itertools.accumulate(values)]


class Sound:
    """Lo que se calcula una vez de un audio y usan las medidas."""

    def __init__(self, raw):
        self.raw = raw
        self.channels = derivatives(raw)
        self.count = len(self.channels[0][0])
        left, right = self.channels[0][0], self.channels[1][0]
        self.powers = block_sums(left, left), block_sums(right, right), block_sums(left, right)
        self.sizes = [min(BLOCK, self.count - k) for k in range(0, self.count, BLOCK)]
        self.total = (sum(self.powers[0]) + sum(self.powers[1])) / 2 / self.count          # T, en potencia

    def under(self, decibels):
        """La potencia que queda `decibels` por debajo de T."""
        return self.total * 10 ** (-decibels / 10)


def click_hits(channels, floor):
    """([(segundo, canal)], los dB del peor trozo): donde la tercera diferencia sobresale de la de sus dos lados."""
    hits, worst = [], 0.0
    for c, (_, _, three) in enumerate(channels):
        absolute = map(abs, three + [0.0] * (-len(three) % CLICK_N))
        peaks = list(map(max, *[absolute] * CLICK_N))
        padded = [0.0] * (NEAR_N + 1) + peaks + [0.0] * (NEAR_N + 1)
        around = list(map(max, *(itertools.islice(padded, k, None) for k in range(NEAR_N))))          # el mayor de cada 12 seguidos
        near = map(max, around, itertools.islice(around, NEAR_N + 3, None), itertools.repeat(floor))
        scores = list(map(operator.truediv, peaks, near))
        worst = max(worst, max(scores, default=0.0))
        limit = 10 ** (CLICK_DB / 20)
        hits += [(k * CLICK_N / RATE, c) for k, score in enumerate(scores) if score >= limit]
    return sorted(hits), 20 * math.log10(worst) if worst > 0 else 0.0


def events(hits, apart):
    """[(primer segundo, canales)] juntando los aciertos que están a menos de `apart`."""
    found, last = [], -math.inf
    for second, channel in hits:
        if second - last > apart:
            found.append((second, set()))
        found[-1][1].add(channel)
        last = second
    return found


def where(found):
    """(canal si es de uno solo, segundo del primero) de unos aciertos."""
    sides = set().union(*(channels for _, channels in found))
    return f" en el canal {SIDES[min(sides)]}" if len(sides) == 1 else "", at(found[0][0])


def several(found):
    return "" if len(found) == 1 else f"{len(found)} veces, la primera "


def clicks(sound):
    hits, worst = click_hits(sound.channels, max(math.sqrt(sound.under(CLICK_FLOOR_DB)), 1e-12))
    found = events(hits, CLICK_APART_S)
    problems = []
    if found:
        side, first = where(found)
        many = "un clic" if len(found) == 1 else f"{len(found)} clics"
        problems = [f"clics: {many}{side}, {'' if len(found) == 1 else 'el primero '}{first}"]
    return problems, {"clic_db": round(worst, 1)}


def held_runs(one):
    """[(primera muestra, muestras)] de los tramos de 2 o más muestras iguales."""
    flags = bytes(map(SAME.__ge__, map(abs, one)))
    return [(max(run.start() - 1, 0), run.end() - max(run.start() - 1, 0)) for run in re.finditer(rb"\x01+", flags)]


def stillness(sound, silences=()):
    """Recortes y microcortes: los dos salen de las muestras que no cambian. Un silencio a `cero` del Encargo no es un microcorte."""
    asked = [(s["desde_s"], s["hasta_s"]) for s in silences if s["tipo"] == "cero"]
    flats, holds, longest_flat, longest_hold = [], [], 0, 0
    loud = sound.under(HOLD_DB)
    for c, (samples, one, _) in enumerate(sound.channels):
        half = max(map(abs, samples)) * CLIP_OVER
        for first, count in held_runs(one):
            later = samples[first + 1:first + count]
            high = bytes(map(half.__lt__, map(abs, later)))
            for run in re.finditer(rb"\x01+", high):
                size = len(run[0]) + 1
                longest_flat = max(longest_flat, size)
                if size >= CLIP_N:
                    flats.append(((first + run.start()) / RATE, c, size))
            before = samples[max(first - HOLD_AROUND, 0):first]
            after = samples[first + count:first + count + HOLD_AROUND]
            if before and after and min(math.sumprod(side, side) / len(side) for side in (before, after)) > loud:
                if any(first / RATE < end and (first + count) / RATE > begin for begin, end in asked):
                    continue
                longest_hold = max(longest_hold, count)
                if count >= HOLD_N:
                    holds.append((first / RATE, c, count))
    problems = []
    if flats:
        found = events([(second, c) for second, c, _ in sorted(flats)], 0)
        side, first = where(found)
        problems.append(f"recorte: la onda está plana{side} ({max(size for *_, size in flats)} muestras iguales), {several(found)}{first}")
    if holds:
        found = events([(second, c) for second, c, _ in sorted(holds)], 0)
        side, first = where(found)
        longest = max(count for *_, count in holds) / RATE * 1000
        problems.append(f"microcorte: la onda se queda quieta {longest:.1f} ms{side} en medio del sonido, {several(found)}{first}")
    return problems, {"plano": longest_flat, "quieto": longest_hold}


def mono_loss(sound, powers, limits):
    """(dB que se pierden en todo, el peor en 1 s, los segundos de las ventanas que pasan el máximo), solo donde suena."""
    left, right, cross = (running(values) for values in powers)
    sizes, sound_over = running(sound.sizes), sound.under(SOUND_DB)

    def lost(first, end):
        stereo = (left[end] - left[first] + right[end] - right[first]) / 2
        mono = (left[end] - left[first] + right[end] - right[first] + 2 * (cross[end] - cross[first])) / 4
        if stereo <= sound_over * (sizes[end] - sizes[first]):
            return 0.0
        return min(-db(max(mono, 0.0) / stereo), 99.0)

    count = len(sound.sizes)
    span = min(RATE // BLOCK, count)
    windows = [lost(t, t + span) for t in range(count - span + 1)]
    return lost(0, count), max(windows), [t * BLOCK / RATE for t, loss in enumerate(windows) if loss > limits[1]]


def mono_problems(sound, powers, limits, name, part):
    total, worst, over = mono_loss(sound, powers, limits)
    problems = []
    if total > limits[0]:
        problems = [f"{name}: al sumar a mono se pierden {total:.1f} dB{part} en todo el audio (máximo {limits[0]:g}), {at(over[0] if over else 0)}"]
    elif over:
        found = events([(second, 0) for second in over], 1)
        problems = [f"{name}: al sumar a mono se pierden {worst:.1f} dB{part} en 1 s (máximo {limits[1]:g}), {several(found)}{at(over[0])}"]
    return problems, {f"{name}_db": [round(total, 1), round(worst, 1)]}


def phase(sound):
    return mono_problems(sound, sound.powers, PHASE_DB, "fase", "")


def bass(sound):
    cut = f"highpass=f=20,acrossover=split={BASS_HZ}:order=8th[low][high];[high]anullsink;[low]anull[out]"
    view = ffmpeg(sound.raw, f"[0:a]aformat=sample_fmts=dblp,{cut}")
    left, right = view[0::2].tolist(), view[1::2].tolist()
    powers = block_sums(left, left), block_sums(right, right), block_sums(left, right)
    return mono_problems(sound, powers, BASS_DB, "graves", f" por debajo de {BASS_HZ} Hz")


def mute(sound):
    low, high = sound.under(MUTE_DB), sound.under(OTHER_DB)
    runs = []
    for c in range(2):
        flags = bytes(a < low * n and b > high * n for a, b, n in zip(sound.powers[c], sound.powers[1 - c], sound.sizes))
        runs += [(run.start() * BLOCK / RATE, c, len(run[0])) for run in re.finditer(rb"\x01+", flags)]
    longest = max((size for *_, size in runs), default=0) * BLOCK / RATE
    runs = sorted(run for run in runs if run[2] >= MUTE_N)
    problems = []
    if runs:
        second, c, size = runs[0]
        problems = [f"canal mudo: el canal {SIDES[c]} no suena durante {size * BLOCK / RATE:.2f} s y el otro sí, {several(runs)}{at(second)}"]
    return problems, {"canal_mudo_s": round(longest, 2)}


def edges(sound, final):
    limit = math.sqrt(sound.under(EDGE_DB))
    problems, levels = [], []
    for name, index, second in (("empieza", 0, 0), ("acaba", -1, sound.count / RATE)):
        value = max(abs(channel[0][index]) for channel in sound.channels)
        levels.append(round(max(db(value * value / sound.total), -200.0), 1))
        if value > limit and not (name == "acaba" and final == "bucle"):
            side = [c for c in (0, 1) if abs(sound.channels[c][0][index]) > limit]
            side = f" en el canal {SIDES[side[0]]}" if len(side) == 1 else ""
            problems.append(f"borde: {name} con un chasquido{side}, la muestra está a {levels[-1]:.0f} dB de T (máximo −{EDGE_DB}), {at(second)}")
    return problems, {"borde_db": levels}


def seam(sound, piece, levels):
    """El bucle con el final pegado al principio: un clic, una banda que cae o un hueco en la unión."""
    length = sound.count / RATE
    silences, reach = piece["silencios"], min(length, piece["segundos"])
    if any(s["desde_s"] <= 1e-6 or (s["desde_s"] < length and s["hasta_s"] >= reach - 1e-6) for s in silences):
        return [], {}                                # el borde es un silencio declarado: no hay unión que oír
    side = min(sound.count, round(SEAM_AROUND[1] * RATE))
    if side < (SEAM_AROUND[0] + 0.1) * RATE:
        return [f"costura: el bucle dura {length:.2f} s, muy poco para mirar la unión, {at(length)}"], {}
    head, tail = sound.raw[:side * FRAME_BYTES], sound.raw[-side * FRAME_BYTES:]
    joined = derivatives(tail + head)
    problems, measures = [], {}

    hits, _ = click_hits(joined, max(math.sqrt(sound.under(CLICK_FLOOR_DB)), 1e-12))
    if any(abs(second - side / RATE) <= SEAM_CLICK_S for second, _ in hits):
        problems.append(f"costura: hay un clic en la unión, {at(length)}")

    before, after = levels.mean(levels.count - SEAM_N, levels.count), levels.mean(0, SEAM_N)
    drop = max((db((b + levels.floor) / (a + levels.floor)) for k, (b, a) in enumerate(zip(before, after)) if not levels.masked(k, before)), default=0.0)
    measures["caida_db"] = round(drop, 1)
    if drop >= SEAM_DROP_DB:
        problems.append(f"costura: en la unión el sonido cae {drop:.0f} dB de golpe (máximo {SEAM_DROP_DB}), {at(length)}")

    def mean(first_s, end_s):
        """La potencia de un tramo, contado en segundos desde la unión."""
        first, end = (min(max(side + round(second * RATE), 0), 2 * side) for second in (first_s, end_s))
        return sum(math.sumprod(channel[0][first:end], channel[0][first:end]) for channel in joined) / 2 / max(end - first, 1)

    around = min(mean(-SEAM_AROUND[1], -SEAM_AROUND[0]), mean(*SEAM_AROUND))
    hole = db(around) - db(mean(-0.05, 0.05)) if around > 0 else 0.0
    measures["hueco_db"] = round(hole, 1)
    if hole >= SEAM_HOLE_DB:
        problems.append(f"costura: en la unión hay un hueco, {hole:.0f} dB por debajo de lo que suena a sus lados (máximo {SEAM_HOLE_DB}), {at(length)}")
    return problems, {"costura": measures}


def gather(results):
    found, measures = [], {}
    for problems, measured in results:
        found += problems
        measures.update(measured)
    return found, measures


SILENT = ["defectos: todas las muestras son 0: no hay nada que mirar, en 0 s"], {}


def common_problems(raw, silences=()):
    """(fallos, medidas) de clics, recortes, microcortes, fase y canal mudo; `silences`, los del Encargo."""
    if not raw.strip(b"\0"):
        return SILENT
    sound = Sound(raw)
    return gather((clicks(sound), stillness(sound, silences), phase(sound), mute(sound)))


def defect_problems(path, piece, raw, levels):
    """(fallos, medidas) de una pieza; `levels` es la envolvente del comprobador. `path` no hace falta: todo sale de `raw`."""
    if not raw.strip(b"\0"):
        return SILENT
    with ThreadPoolExecutor(2) as pool:                  # los graves van por su ffmpeg mientras se mira lo demás
        sound = Sound(raw)
        low = pool.submit(bass, sound)
        results = [clicks(sound), stillness(sound, piece["silencios"]), edges(sound, piece["final"]), phase(sound), low.result(), mute(sound)]
    if piece["final"] == "bucle":
        results.append(seam(sound, piece, levels))
    return gather(results)
