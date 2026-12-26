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
from functools import partial

RATE, FRAME_BYTES, LSB = 48000, 6, 2 ** -23
BLOCK = RATE // 100                          # las potencias se suman cada 10 ms
SIDES = ("izquierdo", "derecho")

CLICK_DB, CLICK_FLOOR_DB = 32, 60            # la tercera diferencia frente a la de su alrededor, y nunca frente a menos de T − 60
CLICK_N, NEAR_N = 8, 12                      # trozos de 8 muestras y, a cada lado, 12 (2 ms) sin el pegado
WIDE_N, WIDE_DB = 90, 37                     # y frente a la mediana de los 15 ms de cada lado, que otro clic pegado no puede subir
TAIL_N = WIDE_N + 128                        # esa mediana no se mira en los últimos 36 ms: un AAC rellena ahí hasta 1.024 muestras tras cortar el sonido
TRAIN = (13, 50, 4)                          # ni si de 26 a 100 ms, a un lado, hay 4 tramos de 2 ms con la mitad de fuerza: es el timbre (una onda cuadrada)
ALONE, PERIOD = 2, (5, 17)                   # ni si está solo a 4 ms y se repite a distancia pareja, de 10 a 34 ms: los flancos de una sierra
CORNER_DB, ENTER_DB, ENTER_N = 4, 4, 30      # una nota que entra dobla la onda sin romperla: ver `is_entry`
CLICK_APART_S = 0.01                         # dos aciertos más juntos son el mismo clic
SAME = 2.5 * LSB                             # «iguales»: ±2 del bit 24
CLIP_N, CLIP_OVER = 5, 0.5                   # muestras planas seguidas por encima de esta parte del pico de su canal
HOLD_N, HOLD_DB, HOLD_AROUND = 48, 30, 96    # microcorte: 1 ms quieto con sonido por encima de T − 30 en los 2 ms de cada lado
CUT_N, CUT_AROUND = 48, 480                  # y cortado a los dos lados más de golpe que un fundido de 1 ms hasta el pico de sus 10 ms
RINGING, RINGING_N = 0.02, 40                # o que uno de 0,83 ms desde que pasa del 2 %: antes puede ir el rizado de un cambio de frecuencia
ASKED_PART, ASKED_EDGE_S = 0.9, 0.01         # el tramo quieto es un silencio pedido si cubre esta parte de él, o si empieza o acaba con él
EDGE_DB = 20
QUIET_N, QUIET_DB = 12, 6                    # en un bucle, el otro borde calla si sus 12 últimas muestras no llegan a 6 dB por debajo de ese máximo
PHASE_DB, BASS_DB = (2.5, 6), (1, 3)         # lo que se puede perder al sumar a mono: en todo y en 1 s
SOUND_DB = 20                                # fase y graves solo se miran donde suena por encima de T − 20
BASS_HZ = 120
MUTE_DB, OTHER_DB, MUTE_N = 36, 25, 20       # un canal bajo T − 36 con el otro sobre T − 25 durante 0,2 s
SEAM_CLICK_S, SEAM_DROP_DB, SEAM_HOLE_DB = 0.005, 12, 20
SEAM_N = 5                                   # los 50 ms de cada lado de la unión, en pasos de 10 ms
SEAM_AROUND = (0.3, 1.0)
EXPECTED = (OSError, subprocess.SubprocessError, ValueError, ArithmeticError, LookupError, MemoryError, RuntimeError)     # lo que puede fallar al mirar


def db(power):
    return 10 * math.log10(power) if power > 0 else -200.0


def tidy(decibels):
    """Con un decimal y sin `-0.0`."""
    return round(decibels, 1) + 0.0


def dot(x, y):
    """El producto escalar; `math.sumprod` (Python 3.12) es varias veces más rápido."""
    return math.sumprod(x, y) if hasattr(math, "sumprod") else sum(map(operator.mul, x, y))


def failed(error):
    """El fallo que se dice cuando algo de `EXPECTED` no deja mirar los defectos: de una orden, la última línea de su error."""
    lines = (getattr(error, "stderr", None) or b"").decode(errors="replace").strip().splitlines()
    if lines:
        reason = lines[-1][:200]
    else:
        reason = "no hay memoria" if isinstance(error, MemoryError) else str(error) or type(error).__name__
    return f"defectos: no se han podido mirar: {reason}"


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
    return [dot(a[k:k + BLOCK], b[k:k + BLOCK]) for k in range(0, len(a), BLOCK)]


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


def is_entry(peak, one, k):
    """¿Es el trozo `k` el arranque de una nota, y no un clic? Lo que entra desde (casi) nada, como un bombo sin ataque, dobla la onda: su tercera
    diferencia no pasa de la pendiente que trae. Un escalón la dobla, y una muestra suelta la triplica. Lo de antes se mira a 5 ms: puede llevar rampa."""
    after = max(map(abs, one[(k + 2) * CLICK_N:(k + 2 + NEAR_N) * CLICK_N]), default=0.0)
    before = max(map(abs, one[max(k - WIDE_N, 0) * CLICK_N:max(k - ENTER_N, 0) * CLICK_N]), default=0.0)
    return peak <= after * 10 ** (CORNER_DB / 20) and after >= before * 10 ** (ENTER_DB / 20)


def is_timbre(tops, block):
    """¿Se repite este pico, más allá de lo que dura una ráfaga de clics? `tops` es el mayor de cada 2 ms."""
    near, far, least = TRAIN
    strong = [k - block for k in range(max(block - far, 0), min(block + far, len(tops))) if tops[k] >= tops[block] / 2]
    if any(sum(near <= side * k for k in strong) >= least for side in (-1, 1)):
        return True
    if -ALONE in strong or ALONE in strong:
        return False                                 # clics seguidos: entre dos flancos hay calma
    first, last = PERIOD
    periods = [k for k in strong if first <= abs(k) <= last]
    return any(abs(other + k) <= 1 or abs(other - 2 * k) <= 1 for k in periods for other in strong)


def middle(values):
    """La mediana, la de abajo si son pares."""
    return sorted(values)[(len(values) - 1) // 2] if values else 0.0


def click_hits(channels, floor):
    """([(segundo, canal)], los dB del peor trozo frente a los 2 ms y frente a los 15 ms): donde la tercera diferencia sobresale de sus dos lados."""
    hits, worst = set(), [0.0, 0.0]
    for c, (_, one, three) in enumerate(channels):
        absolute = map(abs, three + [0.0] * (-len(three) % CLICK_N))
        peaks = list(map(max, *[absolute] * CLICK_N))
        padded = [0.0] * (NEAR_N + 1) + peaks + [0.0] * (NEAR_N + 1)
        around = list(map(max, *(itertools.islice(padded, k, None) for k in range(NEAR_N))))          # el mayor de cada 12 seguidos
        near = map(max, around, itertools.islice(around, NEAR_N + 3, None), itertools.repeat(floor))
        close = enumerate(map(operator.truediv, peaks, near))
        wide = []                                    # solo el mayor de cada 2 ms: con todos se tardaría doce veces más
        tops = [max(peaks[start:start + NEAR_N]) for start in range(0, len(peaks), NEAR_N)]
        for block, peak in enumerate(tops):
            if peak > floor:
                k = peaks.index(peak, block * NEAR_N)
                if k >= len(peaks) - TAIL_N:
                    break
                sides = peaks[max(k - 1 - WIDE_N, 0):max(k - 1, 0)], peaks[k + 2:k + 2 + WIDE_N]
                wide.append((k, peak / max(*map(middle, sides), floor)))
        for which, (scores, limit) in enumerate(((close, CLICK_DB), (wide, WIDE_DB))):
            limit = 10 ** (limit / 20)
            for k, score in scores:
                if score >= limit:
                    if is_entry(peaks[k], one, k) or which and is_timbre(tops, k // NEAR_N):
                        continue
                    hits.add((k * CLICK_N / RATE, c))
                if score > worst[which]:
                    worst[which] = score
    return sorted(hits), [tidy(20 * math.log10(score)) if score > 0 else 0.0 for score in worst]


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
    return problems, {"clic_db": worst[0], "clic_15ms_db": worst[1]}


def held_runs(one):
    """[(primera muestra, muestras)] de los tramos de 2 o más muestras iguales."""
    flags = bytes(map(SAME.__ge__, map(abs, one)))
    return [(max(run.start() - 1, 0), run.end() - max(run.start() - 1, 0)) for run in re.finditer(rb"\x01+", flags)]


def is_cut(side):
    """¿Se corta aquí el sonido de golpe? `side` va desde el corte hacia fuera. Con un fundido, ninguna muestra pasa de la rampa; cortado a pelo, la primera
    ya pasa, salvo en un cruce por cero de un grave de menos de unos 150 Hz, que baja más despacio que la rampa."""
    peak = max(map(abs, side))
    first = next(k for k, value in enumerate(side) if abs(value) >= RINGING * peak)
    return (any(abs(value) * CUT_N > peak * k for k, value in enumerate(side[:CUT_N], 2))
            or any(abs(value) > peak * (RINGING + k / RINGING_N) for k, value in enumerate(side[first:first + RINGING_N], 2)))


def is_asked(begins, ends, begin, end):
    """¿Es el tramo quieto de `begins` a `ends` el silencio pedido de `begin` a `end`, o lo que la voz deja de él?"""
    inside = begins >= begin - ASKED_EDGE_S and ends <= end + ASKED_EDGE_S
    edge = begins <= begin + ASKED_EDGE_S or ends >= end - ASKED_EDGE_S
    return inside and edge or min(ends, end) - max(begins, begin) >= ASKED_PART * (end - begin)


def stillness(sound, silences=()):
    """Recortes y microcortes: los dos salen de las muestras que no cambian. El silencio a `cero` que pide el Encargo no es un microcorte,
    pero sí uno más corto que caiga dentro: encima puede sonar la voz. Si la voz acaba o entra a mitad, lo que queda llega a un borde del silencio."""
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
            if before and after and min(dot(side, side) / len(side) for side in (before, after)) > loud:
                begins, ends = first / RATE, (first + count) / RATE
                if any(is_asked(begins, ends, *silence) for silence in asked):
                    continue
                if not (is_cut(samples[max(first - CUT_AROUND, 0):first][::-1]) and is_cut(samples[first + count:first + count + CUT_AROUND])):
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
    """(dB que se pierden en todo, el peor en 1 s, los segundos de las ventanas que pasan el máximo, el segundo en que empieza), solo donde suena.

    Empieza en los primeros 10 ms de la primera ventana mala que suenan y pierden más del máximo: la ventana puede empezar casi 1 s antes."""
    left, right, cross = (running(values) for values in powers)
    sizes, sound_over = running(sound.sizes), sound.under(SOUND_DB)

    def lost(first, end, sound_over=sound_over):
        stereo = (left[end] - left[first] + right[end] - right[first]) / 2
        mono = (left[end] - left[first] + right[end] - right[first] + 2 * (cross[end] - cross[first])) / 4
        if stereo <= max(sound_over * (sizes[end] - sizes[first]), 1e-20):
            return 0.0
        return min(-db(max(mono, 0.0) / stereo), 99.0)

    count = len(sound.sizes)
    span = min(RATE // BLOCK, count)
    windows = [lost(t, t + span) for t in range(count - span + 1)]
    over = [t for t, loss in enumerate(windows) if loss > limits[1]]
    blocks, limit = (range(over[0], over[0] + span), limits[1]) if over else (range(count), limits[0])
    first = next((t for t in blocks if lost(t, t + 1) > limit), blocks[0])
    if first and lost(first - 1, first, 0.0) > limit:
        first -= 1                                   # ya empezaba en el de antes, aunque entrando aún no sonara
    return lost(0, count), max(windows), [t * BLOCK / RATE for t in over], first * BLOCK / RATE


def mono_problems(sound, powers, limits, name, part):
    total, worst, over, first = mono_loss(sound, powers, limits)
    problems = []
    if total > limits[0]:
        problems = [f"{name}: al sumar a mono se pierden {total:.1f} dB{part} en todo el audio (máximo {limits[0]:g}), {at(first)}"]
    elif over:
        found = events([(second, 0) for second in over], 1)
        problems = [f"{name}: al sumar a mono se pierden {worst:.1f} dB{part} en 1 s (máximo {limits[1]:g}), {several(found)}{at(first)}"]
    return problems, {f"{name}_db": [tidy(total), tidy(worst)]}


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
    """La primera y la última muestra. En un bucle suenan pegadas, y de esa unión se ocupa `seam`: solo se juzga la que cae junto a un borde que calla."""
    limit = math.sqrt(sound.under(EDGE_DB))
    quiet = limit * 10 ** (-QUIET_DB / 20)
    problems, levels = [], []
    for name, index, second in (("empieza", 0, 0), ("acaba", -1, sound.count / RATE)):
        value = max(abs(channel[0][index]) for channel in sound.channels)
        levels.append(tidy(max(db(value * value / sound.total), -200.0)))
        side = []
        for c, (samples, *_) in enumerate(sound.channels):
            other = samples[:QUIET_N] if index else samples[-QUIET_N:]
            if abs(samples[index]) > limit and (final != "bucle" or max(map(abs, other)) < quiet):
                side.append(c)
        if side:
            one = f" en el canal {SIDES[side[0]]}" if len(side) == 1 else ""
            problems.append(f"borde: {name} con un chasquido{one}, la muestra está a {levels[-1]:.0f} dB de T (máximo −{EDGE_DB}), {at(second)}")
    return problems, {"borde_db": levels}


def seam(sound, piece, levels):
    """El bucle con el final pegado al principio: un clic, una banda que cae o un hueco en la unión."""
    length = sound.count / RATE
    side = min(sound.count, round(SEAM_AROUND[1] * RATE))
    joined = derivatives(sound.raw[-side * FRAME_BYTES:] + sound.raw[:side * FRAME_BYTES])
    problems, measures = [], {}

    hits, _ = click_hits(joined, max(math.sqrt(sound.under(CLICK_FLOOR_DB)), 1e-12))
    if any(abs(second - side / RATE) <= SEAM_CLICK_S for second, _ in hits):
        problems.append(f"costura: hay un clic en la unión, {at(length)}")

    silences, reach = piece["silencios"], min(length, piece["segundos"])
    if any(s["desde_s"] <= 1e-6 or (s["desde_s"] < length and s["hasta_s"] >= reach - 1e-6) for s in silences):
        return problems, {}                          # el borde es un silencio declarado: que caiga o que haya un hueco es lo pedido
    if side < (SEAM_AROUND[0] + 0.1) * RATE:
        return problems + [f"costura: el bucle dura {length:.2f} s, muy poco para mirar la unión, {at(length)}"], {}

    before, after = levels.mean(levels.count - SEAM_N, levels.count), levels.mean(0, SEAM_N)
    drop = max((db((b + levels.floor) / (a + levels.floor)) for k, (b, a) in enumerate(zip(before, after)) if not levels.masked(k, before)), default=0.0)
    measures["caida_db"] = tidy(drop)
    if drop >= SEAM_DROP_DB:
        problems.append(f"costura: en la unión el sonido cae {drop:.0f} dB de golpe (máximo {SEAM_DROP_DB}), {at(length)}")

    def mean(first_s, end_s):
        """La potencia de un tramo, contado en segundos desde la unión."""
        first, end = (min(max(side + round(second * RATE), 0), 2 * side) for second in (first_s, end_s))
        return sum(dot(channel[0][first:end], channel[0][first:end]) for channel in joined) / 2 / max(end - first, 1)

    around = min(mean(-SEAM_AROUND[1], -SEAM_AROUND[0]), mean(*SEAM_AROUND))
    hole = db(around) - db(mean(-0.05, 0.05)) if around > 0 else 0.0
    measures["hueco_db"] = tidy(hole)
    if hole >= SEAM_HOLE_DB:
        problems.append(f"costura: en la unión hay un hueco, {hole:.0f} dB por debajo de lo que suena a sus lados (máximo {SEAM_HOLE_DB}), {at(length)}")
    return problems, {"costura": measures}


def gather(looks):
    """Todo lo que sale de las medidas; la que no se puede hacer es un fallo más, y no calla los de las otras."""
    found, measures = [], {}
    for look in looks:
        try:
            problems, measured = look()
        except EXPECTED as error:
            problems, measured = [failed(error)], {}
        found += [line for line in problems if line not in found]
        measures.update(measured)
    return found, measures


SILENT = ["defectos: todas las muestras son 0: no hay nada que mirar, en 0 s"], {}


def common_problems(raw, silences=()):
    """(fallos, medidas) de clics, recortes, microcortes, fase y canal mudo; `silences`, los del Encargo."""
    if not raw.strip(b"\0"):
        return SILENT
    sound = Sound(raw)
    return gather((partial(clicks, sound), partial(stillness, sound, silences), partial(phase, sound), partial(mute, sound)))


def defect_problems(path, piece, raw, levels):
    """(fallos, medidas) de una pieza; `levels` es la envolvente del comprobador. `path` no hace falta: todo sale de `raw`."""
    if not raw.strip(b"\0"):
        return SILENT
    with ThreadPoolExecutor(2) as pool:                  # los graves van por su ffmpeg mientras se mira lo demás
        sound = Sound(raw)
        low = pool.submit(bass, sound)
        looks = [partial(clicks, sound), partial(stillness, sound, piece["silencios"]), partial(edges, sound, piece["final"]), partial(phase, sound),
                 low.result, partial(mute, sound)]
        if piece["final"] == "bucle":
            looks.append(partial(seam, sound, piece, levels))
        return gather(looks)
