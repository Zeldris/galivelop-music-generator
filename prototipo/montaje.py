#!/usr/bin/env python3
"""Lo que el comprobador mira del montaje (GVMG-28): la voz sobre la música, la imagen y el borrador con el que se hizo la pieza.

Cada `*_problems` devuelve `(fallos, medidas)`: todos los fallos, como «sitio: qué falla, en X s», y lo medido. Lo que no se puede mirar (un archivo
que falta, sin la pista que hace falta o una voz muda) es un fallo, no una excepción. Solo biblioteca estándar y `ffmpeg`; no importa nada de lo
que compone, y mide desde cero. La tabla de umbrales, en `docs/tasks/GVMG-28.md`; la del sitio para la voz, en `docs/tasks/GVMG-31.md`.
"""
import hashlib
import json
import math
import re
import subprocess
import tempfile
from array import array
from concurrent.futures import ThreadPoolExecutor
from itertools import accumulate
from pathlib import Path

import defectos
from defectos import dot

RATE = 8000                     # Hz a los que se comparan las ondas; el ruido del AAC, que está arriba, se queda fuera
HIGH_RATE, HIGH_HZ = 48000, 4000        # lo que se queda fuera se mira aparte, solo por su energía
FRAME = 80                      # muestras (10 ms) de cada punto de la envolvente
REACH = 0.5                     # s a cada lado en que se busca el desfase
NEAR = 100                      # muestras (12,5 ms) a cada lado del desfase de la envolvente en que se afina sobre la onda
BLOCK, BLOCKS = 2000, 8         # las ventanas de 0,25 s más fuertes sobre las que se afina
TAPS = 32                       # muestras a cada lado con que se interpola una fracción de muestra
OFFSET_S = 0.02                 # s que se admite que la voz o la música estén fuera de su sitio
FOUND = 0.3                     # correlación mínima para dar una señal por presente en la mezcla
PART = RATE // 10               # trozo en que la voz y la música se ajustan con sus propias ganancias
GAIN_DB = 3.0                   # dB que la ganancia de un trozo puede apartarse de la de toda la pieza
EDGE_S = 0.3                    # s junto a una pausa en que la música ya puede estar subiendo
HEARD_V, HEARD_M = -10, -15     # dB respecto de la música (media mientras se habla) desde los que la voz y la música de un trozo se juzgan
FOREIGN_DB = ((1, 0.0), (2, -5.0), (5, -8.0))     # dB de lo que sobra respecto de la música: un trozo, dos seguidos y la mediana de cinco
MASKED_DB = -15                 # dB bajo la voz hasta los que lo que sobra no cuenta: ahí están los picos que recorta el limitador
HEARD_H = -35                   # dB respecto de la música desde los que se juzga lo agudo conocido de un trozo
LOST_DB = 5.0                   # dB que lo agudo de la mezcla puede quedar por debajo del de la voz y la música, dos trozos seguidos
MEASURABLE_S = 0.4              # s de voz que necesita el volumen integrado (un bloque de la norma)
LESS, MORE = 1.0, 2.0           # LU que la distancia puede quedar por debajo y por encima de lo pedido
SPEECH_BELOW, SPEECH_S, BRIDGE = 25, 0.25, 1.5     # habla: lo que no está 25 dB bajo el volumen de la voz 0,25 s; una pausa de menos de 1,5 s no la corta
LENGTH_S = 0.1                  # s que la mezcla puede acabar antes o después que la música
FROM_ZERO = "async=1:first_pts=0" # si la pista empieza tarde dentro del archivo, el hueco es silencio

# El sitio para la voz (GVMG-31). Cada límite sale de separar las mezclas aprobadas de un ruido en la banda: las cifras, en `docs/tasks/GVMG-31.md`.
BAND_RATE, BAND_HZ = 16000, (1000, 4000)        # donde se entienden las consonantes
WINDOW = 20                     # trozos de `PART` con voz (2 s hablados) de cada tramo que se juzga: con reloj, las pausas dejaban palabras sin juzgar
ROOM_DB = 3.0                   # dB que la voz saca a la música en el peor tramo; una excepción solo puede bajarlo
VOICED_DB = 20                  # un trozo suena a voz hasta 20 dB bajo su media mientras se habla
NO_BAND_DB = -40                # de 1 a 4 kHz respecto del total por debajo de lo cual un trozo, o la voz, no tiene consonantes que juzgar
ROOM_CAP = 99.0                 # dB que se dicen si la música no tiene nada en la banda

LOSSLESS = ("flac", "alac", "wavpack", "tta", "ape", "mlp", "truehd", "wmalossless")     # y los `pcm_`, salvo los que comprimen
LOSSY_PCM = ("pcm_alaw", "pcm_mulaw", "pcm_vidc")
BLURRED = ("clics", "recortes", "microcortes")       # lo que se borra al comprimir con pérdidas o al cambiar de frecuencia

WIDTH = 480                     # ancho al que se comparan los fotogramas
SSIM_MIN = 0.98                 # parecido mínimo de un fotograma: recodificado, 0,991 el peor; corrido uno donde se mueve, hasta 0,45
TILE = 8                        # lado de los trozos (a 480 de ancho) en que se mide la diferencia: un cambio pequeño no se pierde en la media
LATE_FRAMES = 0.75              # fotogramas que uno puede verse antes o después: menos de uno, y más que los 21 ms de relleno del AAC a 30 por segundo
TILE_MAX = 16                   # niveles de diferencia media de un trozo: recodificado, 3 como mucho; otra imagen, unos 200


class Unreadable(Exception):
    """Un archivo que no se puede mirar; el texto es el fallo."""


def run(*arguments, text=True):
    """La orden, con su salida en texto (`text`) o en bytes; un título en otra codificación no la estropea."""
    done = subprocess.run(arguments, capture_output=True)
    error = done.stderr.decode(errors="replace")
    if done.returncode:
        raise Unreadable(f"{arguments[0]}: no ha podido leer los archivos ({(error.strip().splitlines() or ['sin mensaje'])[-1][:200]}), en 0.00 s")
    return subprocess.CompletedProcess(arguments, 0, done.stdout.decode(errors="replace") if text else done.stdout, error)


def probed(path, kind, *entries):
    """Lo que `ffprobe` dice de la primera pista `kind`. Las etiquetas pueden venir en cualquier codificación: no se leen, y no estorban."""
    done = subprocess.run(["ffprobe", "-v", "error", "-select_streams", f"{kind[0]}:0", "-show_entries", ":".join(entries), "-of", "json", str(path)],
                          capture_output=True)
    return json.loads(done.stdout.decode(errors="replace") or "{}") if not done.returncode else {}


def stream(site, path, kind, *entries):
    """La primera pista `kind` del archivo y lo que se pida en `entries`; si no hay archivo o pista, el fallo."""
    if not Path(path).is_file():
        raise Unreadable(f"{site}: no existe el archivo {Path(path).name}, en 0.00 s")
    found = probed(path, kind, *(entries or ("stream=codec_type",)))
    if not found.get("streams"):
        name = {"audio": "audio", "video": "vídeo"}[kind]
        raise Unreadable(f"{site}: {Path(path).name} no tiene pista de {name} que se pueda leer, en 0.00 s")
    return found


# --- El sonido ------------------------------------------------------------------------------------------------------------------------------------

def samples(path, start=0.0):
    """El audio desde el segundo `start`: la suma y la diferencia de los dos canales a `RATE`, y lo agudo de los dos, intercalado, a `HIGH_RATE`.

    La diferencia hace falta porque lo que está en contrafase, o en un solo canal, no se ve en la suma."""
    low = f"aresample={RATE}:{FROM_ZERO},aformat=sample_fmts=flt:channel_layouts=stereo"
    high = f"aresample={HIGH_RATE}:{FROM_ZERO},aformat=sample_fmts=flt:channel_layouts=stereo" + f",highpass=f={HIGH_HZ}" * 3
    cut = f"atrim=start={start:.6f},asetpts=PTS-STARTPTS"
    graph = (f"[0:a:0]asplit[l][h];[l]{low},{cut},asplit[m][s];[m]pan=mono|c0=0.5*c0+0.5*c1[o0];[s]pan=mono|c0=0.5*c0-0.5*c1[o1];"
             f"[h]{high},{cut}[o2]")
    with tempfile.TemporaryDirectory() as folder:
        files = [Path(folder) / f"{i}.f32" for i in range(3)]
        outs = [v for i, file in enumerate(files) for v in ("-map", f"[o{i}]", "-f", "f32le", str(file))]
        run("ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-filter_complex", graph, *outs)
        return [array("f", file.read_bytes()) for file in files]


def loudness(path, spans):
    """LUFS integrado de los tramos `spans` del archivo, seguidos. No con `aselect`: hay versiones de ffmpeg que lo dejan pasar todo sin avisar."""
    count = len(spans)
    graph = ";".join([f"[0:a:0]aresample={FROM_ZERO},aformat=channel_layouts=stereo,asplit={count}" + "".join(f"[a{i}]" for i in range(count)),
                      *(f"[a{i}]atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS[p{i}]" for i, (a, b) in enumerate(spans)),
                      "".join(f"[p{i}]" for i in range(count)) + f"concat=n={count}:v=0:a=1,ebur128=framelog=quiet"])
    log = run("ffmpeg", "-hide_banner", "-nostats", "-nostdin", "-i", str(path), "-filter_complex", graph, "-f", "null", "-").stderr
    found = re.findall(r"\bI:\s*(-?[\d.]+) LUFS", log)
    return float(found[-1]) if found else -70.0


def speech(voice, start, length):
    """Los tramos con voz, en segundos desde `start`; ninguno si la voz está muda."""
    said = loudness(voice, [(start, start + length)])
    if said <= -60:
        return []
    # `apad`: si el archivo de la voz acaba antes que la música, lo que falta también es silencio.
    chain = (f"aresample={FROM_ZERO},atrim=start={start:.6f},asetpts=PTS-STARTPTS,apad,atrim=end={length:.6f},"
             f"silencedetect=noise={said - SPEECH_BELOW:.1f}dB:d={SPEECH_S}")
    log = run("ffmpeg", "-hide_banner", "-nostats", "-nostdin", "-i", str(voice), "-map", "0:a:0", "-af", chain, "-f", "null", "-").stderr
    starts, ends = ([max(0.0, float(v)) for v in re.findall(rf"silence_{k}: (-?[\d.]+)", log)] for k in ("start", "end"))
    out, at = [], 0.0
    quiet = [(a, ends[i] if i < len(ends) else length) for i, a in enumerate(starts)]
    for a, b in [*quiet, (length, length)]:
        if a - at > 0.02:
            if out and at - out[-1][1] < BRIDGE:
                out[-1][1] = a
            else:
                out.append([at, a])
        at = b
    return [(a, min(b, length)) for a, b in out]


def energy(x):
    return dot(x, x)


def interpolator(fraction):
    """Los pesos con que se lee una señal `fraction` de muestra antes (seno cardinal con ventana)."""
    out = []
    for n in range(-TAPS, TAPS + 1):
        x = n + fraction
        out.append((math.sin(math.pi * x) / (math.pi * x) if x else 1.0) * math.cos(math.pi * x / (2 * TAPS + 2)) ** 2)
    return out


def shifted(x, lag, size):
    """`x` retrasada `lag` muestras (adelantada si es negativo), de `size` muestras. `lag` puede llevar fracción: con media muestra de error lo
    que sobra al restar es ya más fuerte que la música."""
    whole = round(lag)
    out = array("f", bytes(4 * max(0, whole))) + x[max(0, -whole):]
    out = out[:size]
    out += array("f", bytes(4 * (size - len(out))))
    if abs(lag - whole) < 0.01:
        return out
    weights = interpolator(lag - whole)
    padded = [0.0] * TAPS + out.tolist() + [0.0] * TAPS
    return array("f", (dot(weights, padded[i:i + len(weights)]) for i in range(size)))


def envelope(x):
    return [math.sqrt(energy(x[i:i + FRAME]) / FRAME) for i in range(0, len(x) - FRAME + 1, FRAME)]


def coarse(part, mix):
    """El desfase, en muestras, con el que la envolvente de `part` más se parece a la de `mix`."""
    a, b = envelope(part), envelope(mix)
    mean_a, mean_b = sum(a) / max(1, len(a)), sum(b) / max(1, len(b))
    a, b = [v - mean_a for v in a], [v - mean_b for v in b]
    reach = int(REACH * RATE / FRAME)

    def score(lag):
        left, right = a[max(0, -lag):], b[max(0, lag):]
        size = min(len(left), len(right))
        left, right = left[:size], right[:size]
        norm = math.sqrt(dot(left, left) * dot(right, right))
        return dot(left, right) / norm if norm else 0.0

    return max(range(-reach, reach + 1), key=lambda lag: (score(lag), -abs(lag))) * FRAME


def offset(part, mix):
    """(desfase en muestras, con fracción, de `part` dentro de `mix`; correlación de la onda en él). Positivo: en la mezcla suena tarde.

    La correlación es la media de la de cada bloque: un ruido ajeno, por fuerte que sea, solo estropea los suyos."""
    loud = sorted(((energy(part[i:i + BLOCK]), i) for i in range(0, len(part) - BLOCK + 1, BLOCK)), reverse=True)[:BLOCKS]
    blocks = [(i, part[i:i + BLOCK].tolist(), own) for own, i in loud if own > 0.01 * loud[0][0]]     # en listas, el producto va más deprisa
    if not blocks:
        return 0.0, 0.0
    size = int(REACH * RATE) + NEAR + TAPS + BLOCK
    padded = [0.0] * size + mix.tolist() + [0.0] * size
    squares = list(accumulate((v * v for v in padded), initial=0.0))       # la energía de cualquier trozo, de una resta
    known = {}

    def score(lag):
        if lag not in known:
            total = 0.0
            for i, block, own in blocks:
                at = size + i + lag
                other = squares[at + BLOCK] - squares[at]
                total += dot(block, padded[at:at + BLOCK]) / math.sqrt(own * other) if own * other > 1e-12 else 0.0
            known[lag] = total / len(blocks)
        return known[lag]

    near = {lag for center in (coarse(part, mix), 0) for lag in range(center - NEAR, center + NEAR + 1)}      # en 0, por si un ruido engaña
    best = max(near, key=lambda lag: (score(lag), -abs(lag)))
    around = [score(best + n) for n in range(-TAPS, TAPS + 1)]
    low, high = -0.5, 0.5
    while high - low > 0.002:       # entre dos muestras, la correlación se interpola como la onda
        third = (high - low) / 3
        if dot(interpolator(-low - third), around) < dot(interpolator(third - high), around):
            low += third
        else:
            high -= third
    return best + (low + high) / 2, score(best)


def fit(x, v, m):
    """(a, b, resto) de `x ≈ a·v + b·m` por mínimos cuadrados; `resto`, lo que sobra al cuadrado."""
    vv, mm, vm, xv, xm = energy(v), energy(m), dot(v, m), dot(x, v), dot(x, m)
    det = vv * mm - vm * vm
    if det > 1e-9 * vv * mm:
        a, b = (xv * mm - xm * vm) / det, (xm * vv - xv * vm) / det
    else:
        a, b = (xv / vv if vv else 0.0), (xm / mm if mm and not vv else 0.0)
    return a, b, residue(x, v, m, a, b)


def residue(x, v, m, a, b):
    """La energía de `x - a·v - b·m`, sin recorrer las muestras una a una."""
    return max(0.0, energy(x) + a * a * energy(v) + b * b * energy(m) - 2 * a * dot(x, v) - 2 * b * dot(x, m) + 2 * a * b * dot(v, m))


def middle(pairs):
    """La mediana de los valores de `pairs`, [(valor, peso)]: un tramo que falta no la mueve, como movería a la media."""
    pairs = sorted(pairs)
    half, total = sum(w for _, w in pairs) / 2, 0.0
    for value, weight in pairs:
        total += weight
        if total >= half:
            return value
    return 0.0


def decibels(ratio):
    return 10 * math.log10(ratio + 1e-12)


def parts(mix, voice, music):
    """Cada trozo de 0,1 s de la mezcla: su ganancia de la voz y de la música, sus energías y lo que sobra, abajo y arriba."""
    out = []
    for i in range(0, len(mix[0]) - PART + 1, PART):
        low = [[signal[k][i:i + PART] for signal in (mix, voice, music)] for k in (0, 1)]
        a, b, left = fit(*low[0])
        left += residue(*low[1], a, b)
        scale = HIGH_RATE // RATE
        x, v, m = (energy(signal[2][2 * scale * i:2 * scale * (i + PART)]) / (2 * scale) for signal in (mix, voice, music))
        # Arriba no se resta la onda, que el AAC no la guarda: se compara la energía.
        known = a * a * v + b * b * m
        out.append({"a": a, "b": b, "voice": energy(low[0][1]), "music": energy(low[0][2]), "left": left, "high": max(0.0, x - known), "known": known, "top": x})
    return out


def foreign_parts(rows, gain_v, reference):
    """Los trozos con algo ajeno y lo peor de cada medida, en dB respecto de la música (o de la voz con `MASKED_DB` menos, si es más)."""
    def level(row, name):
        return decibels(row[name] / max(reference, row["b"] ** 2 * row["music"], gain_v ** 2 * row["voice"] * 10 ** (MASKED_DB / 10),
                                        row["known"] if name == "high" else 0.0))

    bad, worst = set(), {}
    for name in ("left", "high"):
        levels = [level(row, name) for row in rows]
        for count, limit in FOREIGN_DB:
            for i in range(len(levels) - count + 1):
                some = levels[i:i + count]
                value = min(some) if count < 3 else sorted(some)[count // 2]
                worst[count] = max(worst.get(count, -120.0), value)
                if value > limit:
                    bad |= {i + k for k, v in enumerate(some) if v > limit}
    return bad, worst


def lost_parts(rows, reference):
    """Los trozos, de dos en dos, en que lo agudo de la mezcla se queda muy por debajo del de la voz y la música, y lo peor, en dB."""
    lost = [-decibels((row["top"] + 1e-12) / (row["known"] + 1e-12)) if row["known"] > reference * 10 ** (HEARD_H / 10) else 0.0 for row in rows]
    pairs = [min(lost[i:i + 2]) for i in range(len(lost) - 1)]
    return {i + k for i, value in enumerate(pairs) if value > LOST_DB for k in (0, 1)}, max([0.0, *pairs])


def gain_problems(rows, gains, reference, spans, foreign):
    """Los trozos en que la voz o la música no van a la ganancia de toda la pieza: falta un trozo, o una frase se ha mezclado de otra forma. Fuera
    de la voz la música puede subir, que es lo normal en las pausas, pero no bajar."""
    found, wrong, worst = [], set(), {}
    for name, key, energy_of, gain, heard in (("voz", "a", "voice", gains[0], HEARD_V), ("música", "b", "music", gains[1], HEARD_M)):
        off = {}
        for i, row in enumerate(rows):
            if i in foreign or decibels(row[energy_of] * gain ** 2 / reference) < heard:
                continue
            change = 2 * decibels(max(0.0, row[key] / gain)) if row[key] > 0 else -120.0
            at = i * PART / RATE
            inside = any(a + EDGE_S <= at and at + PART / RATE <= b - EDGE_S for a, b in spans)
            if name == "música" and change > 0 and not inside:
                continue
            worst[name] = max(worst.get(name, 0.0), abs(change))
            if abs(change) > GAIN_DB:
                off[i] = change
        if off:
            first = min(off)
            how = "falta" if off[first] < -20 else f"suena {abs(off[first]):.1f} dB más {'alta' if off[first] > 0 else 'baja'} que en el resto"
            found.append(f"la mezcla: la {name} {how} (se admiten {GAIN_DB:g} dB; {len(off) * PART / RATE:.1f} s en total), "
                         f"en {first * PART / RATE:.2f} s")
            wrong |= set(off)
    return found, wrong, worst


def voice_problems(music, voice, mixed, asked_lu, accepted_lu=None, voice_from=0.0, silences=(), accepted_room=None):
    """La distancia con la voz (en volumen y de 1 a 4 kHz), el desfase y los defectos de sonido de la mezcla `mixed`, hecha con la pieza `music`,
    que lleva los silencios `silences`, y la voz sola de `voice` desde `voice_from`. `accepted_room`: los dB de 1 a 4 kHz que acepta la persona."""
    with ThreadPoolExecutor(1) as pool:
        broken = pool.submit(mix_defects, mixed, silences)
        try:
            found, measures = voice_checks(music, voice, mixed, asked_lu, accepted_lu, voice_from, accepted_room)
        except Unreadable as error:
            found, measures = [str(error)], {}
        more, defects = broken.result()
    return found + [line for line in more if line not in found], measures | defects


def unseen(codec, rate):
    """Lo que no se puede asegurar de una mezcla por cómo está guardada, y el porqué; None si se ve todo."""
    reasons = []
    if codec in LOSSY_PCM or not (codec.startswith("pcm_") or codec in LOSSLESS):
        reasons.append(f"va en {codec}, que comprime con pérdidas")
    if rate != defectos.RATE:
        reasons.append(f"está a {rate} Hz y se mira a {defectos.RATE}")
    return {"defectos": list(BLURRED), "motivo": f"{' y '.join(reasons)}: eso los borra o los suaviza"} if reasons else None


def mix_defects(mixed, silences):
    """Los clics, recortes, microcortes, fase y canal mudo de la mezcla (GVMG-30); en `sin_mirar`, los que ahí no se pueden asegurar."""
    # A la mitad de volumen: los picos con que el AAC pasa de 0 dBFS se recortarían al pasarlos a enteros, y ese recorte no es de la mezcla.
    chain = f"aresample={defectos.RATE}:{FROM_ZERO},aformat=sample_fmts=flt:channel_layouts=stereo,volume=0.5"
    measures = {}
    try:
        track = stream("la mezcla", mixed, "audio", "stream=codec_name,sample_rate")["streams"][0]
        blind = unseen(track.get("codec_name", "un códec desconocido"), int(track.get("sample_rate", 0)))
        if blind:
            measures["sin_mirar"] = blind
        raw = run("ffmpeg", "-v", "error", "-nostdin", "-i", str(mixed), "-map", "0:a:0", "-af", chain, "-f", "s24le", "-", text=False).stdout
        found, seen = defectos.common_problems(raw, silences)
    except Unreadable as error:
        return [str(error)], {}
    except defectos.EXPECTED as error:
        found, seen = [defectos.failed(error)], {}
    return [f"la mezcla: {line}" for line in found], {"defectos_mezcla": seen | measures}


def voice_checks(music, voice, mixed, asked_lu, accepted_lu, voice_from, accepted_room):
    with ThreadPoolExecutor(3) as pool:         # lo que se tarda es esperar a ffmpeg: se lanza a la vez lo que no depende de lo anterior
        found = [error for error in pool.map(readable, ("la música", "la voz", "la mezcla"), (music, voice, mixed)) if error]
        if found:
            return found, {}
        if voice_from < 0:
            return [f"la voz: se pide desde {voice_from:g} s, antes de que empiece su archivo, en 0.00 s"], {}
        mix, played, said = pool.map(samples, (mixed, music, voice), (0.0, 0.0, voice_from))
        if not said[0]:
            return [f"la voz: su archivo acaba antes del segundo {voice_from:g}, desde el que se pide, en 0.00 s"], {}
        size = min(len(played[0]), len(mix[0]))
        extra = (len(mix[0]) - len(played[0])) / RATE
        if abs(extra) > LENGTH_S:
            found.append(f"la mezcla: acaba {abs(extra):.2f} s {'después' if extra > 0 else 'antes'} que la música, en {size / RATE:.2f} s")
        if size < PART:
            return found or ["la mezcla: ni ella ni la música llegan a 0,1 s, y no se puede medir, en 0.00 s"], {}
        spans = speech(voice, voice_from, size / RATE)
        if not spans:
            return found + [f"la voz: está en silencio desde {voice_from:g} s de su archivo, y sin voz no se puede medir, en 0.00 s"], {}
        more, measures, sound = placed(mix, played, said, size, spans)
        found += more
        if not sound:
            return found, measures
        gain_v, gain_m, lag_s, gains_v, gains_m = sound
        measures["tramos_con_voz_s"] = [[round(a, 2), round(b, 2)] for a, b in spans]
        spoken = sum(b - a for a, b in spans)
        if spoken < MEASURABLE_S:
            return found + [f"la distancia con la voz: solo se habla {spoken:.2f} s, y con menos de {MEASURABLE_S:g} no se puede medir, "
                            f"en {spans[0][0]:.2f} s"], measures
        levels = pool.map(loudness, (voice, music), ([(voice_from + a, voice_from + b) for a, b in spans],
                                                     [(max(0.0, a - lag_s), max(0.0, b - lag_s)) for a, b in spans]))
        voice_lu, music_lu = (level + 20 * math.log10(gain) for level, gain in zip(levels, (gain_v, gain_m)))
    distance = voice_lu - music_lu
    measures["distancia_lu"] = round(distance, 2)
    targets = [asked_lu] + ([] if accepted_lu is None else [accepted_lu])
    low, high = min(targets) - LESS, max(targets) + MORE
    if not low <= round(distance, 1) <= high:
        asked = f"{asked_lu:g}" + ("" if accepted_lu is None else f", con {accepted_lu:g} aceptado")
        found.append(f"la distancia con la voz: mientras se habla, la música queda {distance:.1f} LU bajo la voz y se pedían {asked} "
                     f"(se admite de {low:g} a {high:g}), en {spans[0][0]:.2f} s")
    try:
        more, room = voice_room(music, voice, voice_from, spans, (gains_v, gains_m, lag_s), size // PART, accepted_room)
    except Unreadable as error:
        more, room = [str(error)], {}
    return found + more, measures | room


def band_parts(path, start):
    """La energía de cada trozo de 0,1 s del archivo desde `start`, sumados los dos canales: la de todo el sonido y la de `BAND_HZ`."""
    low, high = BAND_HZ
    cut = f"aresample={BAND_RATE}:{FROM_ZERO},aformat=sample_fmts=flt:channel_layouts=stereo,atrim=start={start:.6f},asetpts=PTS-STARTPTS"
    band = ",".join([f"highpass=f={low}"] * 3 + [f"lowpass=f={high}"] * 3)        # tres veces: lo de fuera cae deprisa
    size = 2 * BAND_RATE * PART // RATE
    with tempfile.TemporaryDirectory() as folder:
        files = [Path(folder) / f"{i}.f32" for i in range(2)]
        run("ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-filter_complex", f"[0:a:0]{cut},asplit[a][b];[b]{band}[c]",
            "-map", "[a]", "-f", "f32le", str(files[0]), "-map", "[c]", "-f", "f32le", str(files[1]))
        signals = [array("f", file.read_bytes()) for file in files]
    return [[energy(x[i:i + size]) for i in range(0, len(x), size)] for x in signals]


def voice_room(music, voice, voice_from, spans, sound, count, accepted):
    """(fallos, medidas): los dB que la voz saca a la música de 1 a 4 kHz mientras se habla, cada una con la ganancia que lleva en la mezcla en
    cada trozo, en todo lo hablado y en el peor tramo de `WINDOW` trozos con voz, que es el que se juzga: la media de toda la pieza
    esconde una frase que no se entiende. Los tramos se cuentan en trozos con voz, no en reloj: una pausa o una palabra corta no queda sin juzgar."""
    gains_v, gains_m, lag_s = sound
    with ThreadPoolExecutor(2) as pool:
        (said, said_band), (_, played_band) = pool.map(band_parts, (voice, music), (voice_from, 0.0))
    late = round(lag_s * RATE / PART)
    said, said_band = ((x + [0.0] * count)[:count] for x in (said, said_band))
    played_band = ([0.0] * max(0, late) + played_band[max(0, -late):] + [0.0] * count)[:count]
    inside = [i for a, b in spans for i in range(round(a * RATE / PART), min(count, round(b * RATE / PART)))]
    floor = sum(said[i] for i in inside) / max(1, len(inside)) * 10 ** (-VOICED_DB / 10)
    voiced = [i for i in inside if said[i] > floor]
    total = sum(said[i] for i in voiced)
    if not total or sum(said_band[i] for i in voiced) < total * 10 ** (NO_BAND_DB / 10):
        return [f"el sitio para la voz: la voz no tiene casi nada de 1 a 4 kHz, y no se puede medir, en {spans[0][0]:.2f} s"], {}
    # Una interjección o una respiración sin nada en la banda no tiene qué tapar: ni se juzga ni cuenta, y se dice cuánto es.
    judged = [i for i in voiced if said_band[i] >= said[i] * 10 ** (NO_BAND_DB / 10)]

    def room(some):
        v, m = sum(said_band[i] * gains_v[i] ** 2 for i in some), sum(played_band[i] * gains_m[i] ** 2 for i in some)
        return min(ROOM_CAP, 10 * math.log10(v / m)) if m > 0 else ROOM_CAP

    size = min(WINDOW, len(judged))
    windows = (judged[k:k + size] for k in range(len(judged) - size + 1))
    worst, at, end = min((room(some), some[0] * PART / RATE, (some[-1] + 1) * PART / RATE) for some in windows)
    whole = room(judged)
    measures = {"voz_1a4k_db": round(worst, 1), "voz_1a4k_global_db": round(whole, 1), "voz_1a4k_peor_s": round(at, 2),
                "voz_1a4k_sin_juzgar_s": round((len(voiced) - len(judged)) * PART / RATE, 2)}
    limit = ROOM_DB if accepted is None else min(ROOM_DB, accepted)
    if round(worst, 1) >= limit:
        return [], measures
    asked = f"{limit:g}" + (f", lo aceptado (sin la excepción, {ROOM_DB:g})" if limit < ROOM_DB else "")
    return [f"el sitio para la voz: de 1 a 4 kHz la voz saca {worst:.1f} dB a la música en el peor tramo (de hasta {WINDOW * PART / RATE:g} s "
            f"hablados) y hacen falta {asked}; en todo lo hablado, {whole:.1f} dB, entre {at:.2f} y {end:.2f} s de la mezcla"], measures


def readable(site, path):
    """El fallo de un archivo sin audio que leer, o nada."""
    try:
        stream(site, path, "audio")
    except Unreadable as error:
        return str(error)
    return None


def placed(mix, played, said, size, spans):
    """(fallos, medidas, (ganancia de la voz, de la música, desfase de la música en s y ganancias de la voz y de la
    música en cada trozo)): si cada una está en su
    sitio, entera y sin nada más. Sin lo último si no se han podido separar."""
    high = 2 * HIGH_RATE // RATE

    def moved(signal, lag):
        return [shifted(signal[0], lag, size), shifted(signal[1], lag, size), shifted(signal[2], round(lag * HIGH_RATE / RATE) * 2, size * high)]

    first = spans[0][0]
    mix = moved(mix, 0)
    voice_lag, voice_like = offset(shifted(said[0], 0, size), mix[0])
    measures = {"voz_correlacion": round(voice_like, 2)}
    if voice_like < FOUND:
        return [f"la mezcla: la voz no está en su sitio ni a {REACH} s de él, en {first:.2f} s"], measures, None
    said = moved(said, voice_lag)
    rest = array("f")
    for i in range(0, size, PART):
        x, v = mix[0][i:i + PART], said[0][i:i + PART]
        gain = dot(x, v) / (energy(v) or 1.0)
        rest.extend(p - gain * q for p, q in zip(x, v))
    music_lag, music_like = offset(shifted(played[0], 0, size), rest)
    measures.update({"voz_desfase_s": round(voice_lag / RATE, 4) + 0.0, "musica_correlacion": round(music_like, 2)})
    if music_like < FOUND:
        return [f"la mezcla: la música no está en su sitio ni a {REACH} s de él, o algo la tapa, en 0.00 s"], measures, None
    measures["musica_desfase_s"] = round(music_lag / RATE, 4) + 0.0
    found = []
    for name, lag, at in (("voz", voice_lag, first), ("música", music_lag, 0.0)):
        if abs(lag / RATE) > OFFSET_S + 0.00005:
            when = "tarde" if lag > 0 else "pronto"
            found.append(f"la mezcla: la {name} suena {round(abs(lag) / RATE, 4):g} s {when} (se admiten {OFFSET_S} s), "
                         f"en {max(0.0, at + lag / RATE):.2f} s")

    rows = parts(mix, said, moved(played, music_lag))
    talking = [row for i, row in enumerate(rows) if any(a <= i * PART / RATE and (i + 1) * PART / RATE <= b for a, b in spans)] or rows
    gain_v, gain_m = middle([(r["a"], r["voice"]) for r in talking]), middle([(r["b"], r["music"]) for r in talking])
    if gain_v <= 0 or gain_m <= 0:
        return found + [f"la mezcla: no se puede separar la voz de la música (ganancias {gain_v:.2f} y {gain_m:.2f}), en {first:.2f} s"], measures, None
    reference = max(sum(r["music"] for r in talking) / len(talking) * gain_m ** 2, 1e-7 * PART)
    foreign, worst = foreign_parts(rows, gain_v, reference)
    measures["sobra_db"] = {f"{count * PART / RATE:g} s": round(db, 1) for count, db in worst.items()}
    more, wrong, changes = gain_problems(rows, (gain_v, gain_m), reference, spans, foreign)
    measures["ganancia_db"] = {name: round(db, 1) for name, db in changes.items()}
    found += more
    foreign = {i for i in foreign if not {i - 1, i, i + 1} & wrong}         # el borde de un trozo que falta no es algo ajeno
    lost, most = lost_parts(rows, reference)
    measures["agudos_perdidos_db"] = round(most, 1)
    lost = {i for i in lost if not {i - 1, i, i + 1} & wrong}
    if lost:
        found.append(f"la mezcla: le faltan agudos (por encima de {HIGH_HZ // 1000} kHz queda {most:.1f} dB por debajo de la voz y la música; "
                     f"se admiten {LOST_DB:g}; {len(lost) * PART / RATE:.1f} s en total), en {min(lost) * PART / RATE:.2f} s")
    if foreign:
        found.append(f"la mezcla: lleva algo que no es ni la voz ni la música ({len(foreign) * PART / RATE:.1f} s en total), "
                     f"en {min(foreign) * PART / RATE:.2f} s")
    # La de cada trozo donde la voz o la música se oyen lo bastante para fiarse de ella; donde no, la de toda la pieza.
    gains_v, gains_m = ([max(0.0, r[key]) if decibels(r[name] * gain ** 2 / reference) >= heard else gain for r in rows]
                        for key, name, gain, heard in (("a", "voice", gain_v, HEARD_V), ("b", "music", gain_m, HEARD_M)))
    return found, measures, (gain_v, gain_m, music_lag / RATE, gains_v, gains_m)


# --- La imagen ------------------------------------------------------------------------------------------------------------------------------------

def packets(path):
    """La huella de los paquetes de vídeo, sin descodificar."""
    return run("ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-map", "0:v:0", "-c", "copy", "-f", "streamhash", "-hash", "sha256", "-").stdout


def header(path):
    """Cómo dice el archivo que se descodifica la imagen: el códec, su cabecera, el formato y el rango y color."""
    keys = "stream=codec_name,pix_fmt,extradata_hash,color_range,color_space,color_transfer,color_primaries,chroma_location"
    found = run("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_data_hash", "sha256", "-show_entries", keys, "-of", "json", str(path))
    return json.loads(found.stdout)["streams"][0]


def look(site, path):
    """Cómo se enseña la imagen del archivo: fotogramas por segundo, tamaño ya girado, matriz de giro, y cuándo sale cada fotograma y acaba el último.

    Los tiempos son los de los paquetes, contados desde que empieza el archivo si lleva también sonido, y desde 0 si no: `-c copy` conserva los
    paquetes aunque la imagen salga tarde. No se usa la duración de la pista, que en un MKV es la del archivo entero."""
    found = stream(site, path, "video", "stream=width,height,r_frame_rate,sample_aspect_ratio", "stream_side_data=displaymatrix,rotation",
                   "packet=pts_time,duration_time,flags", "format=start_time,nb_streams")
    this = found["streams"][0]
    num, den = (float(v) for v in this["r_frame_rate"].split("/"))
    times = sorted((float(p["pts_time"]), float(p.get("duration_time", 0))) for p in found.get("packets", [])
                   if "pts_time" in p and "D" not in p.get("flags", ""))           # «D»: el recorte del archivo no lo enseña
    if not times or not num or not den:
        raise Unreadable(f"{site}: {Path(path).name} no dice cuándo se ve cada fotograma, en 0.00 s")
    start = float(found["format"].get("start_time", 0)) if found["format"]["nb_streams"] > 1 else 0.0
    fps = num / den
    turn = next((d for d in this.get("side_data_list", []) if "displaymatrix" in d), {})
    aspect = this.get("sample_aspect_ratio", "1:1")
    across, down = (float(v) for v in ("1:1" if aspect == "0:1" else aspect).split(":"))      # «0:1»: no se sabe
    size = (round(int(this["width"]) * across / down), int(this["height"]))
    return {"fps": fps, "size": size[::-1] if int(turn.get("rotation", 0)) % 180 else size, "turn": turn.get("displaymatrix"),
            "times": [t - start for t, _ in times], "end": times[-1][0] + (times[-1][1] or 1 / fps) - start}


def out_of_time(mine, theirs, skip, draft_from):
    """El fallo del primer fotograma que no se ve cuando en el borrador, o del final. El primero puede ir en 0 o donde caiga tras el corte."""
    shown, wanted = ([*m["times"][k:], m["end"]] for m, k in ((mine, 0), (theirs, skip)))
    first = wanted[0]
    margin = LATE_FRAMES / mine["fps"]
    for i, (a, b) in enumerate(zip(shown, wanted)):
        off = a - (b - first)
        if not -margin <= off <= first - draft_from + margin:
            what = "acaba" if i == len(shown) - 1 else "se ve"
            return [f"la imagen: {what} {abs(off):.3f} s {'tarde' if off > 0 else 'pronto'} respecto del borrador, en {max(0.0, b - first):.2f} s"]
    return []


def differences(video, draft, skip, size, folder, raw=False):
    """Por cada fotograma común, (parecido SSIM, mayor diferencia de un trozo), saltando los `skip` primeros del borrador. Los dos se escalan al mismo
    tamaño, sacado del `size` con que se ven, y al mismo rango; con `raw`, los niveles tal
    como están guardados, sin convertir el rango."""
    ssim, tiles = folder / "ssim.txt", folder / "trozos.txt"
    high = max(2, round(WIDTH * size[1] / size[0] / 2) * 2)
    tiles_of = f"{WIDTH // TILE}:{math.ceil(high / TILE)}"
    # Para leer lo guardado se dice a ffmpeg que los dos van en el mismo rango: así no convierte ninguno.
    levels = f"setparams=range=pc,scale={WIDTH}:{high}:flags=area:in_range=pc:out_range=pc,format=yuvj420p" if raw else \
        f"scale={WIDTH}:{high}:flags=area:out_range=tv,format=yuv420p"
    same = f"settb=1/1000,setpts=N,{levels},split"
    graph = (f"[0:v:0]{same}[a][c];[1:v:0]trim=start_frame={skip},{same}[b][d];[a][b]ssim=stats_file={ssim}:shortest=1[x];"
             f"[c][d]blend=all_mode=difference:shortest=1,scale={tiles_of}:flags=area,signalstats,metadata=print:file={tiles}[y]")
    run("ffmpeg", "-v", "error", "-nostdin", "-threads", "4", "-i", str(video), "-threads", "4", "-i", str(draft), "-filter_complex", graph,
        "-map", "[x]", "-f", "null", "-", "-map", "[y]", "-f", "null", "-")
    alike = [float(v) for v in re.findall(r"All:([\d.]+)", ssim.read_text())]
    worst = []
    for line in tiles.read_text().splitlines():
        if line.startswith("frame:"):
            worst.append(0.0)
        elif re.search(r"signalstats\.[YUV]MAX=", line):
            worst[-1] = max(worst[-1], float(line.split("=")[1]))
    return list(zip(alike, worst))


def image_problems(video, draft, draft_from=0.0):
    """¿La imagen de `video` es la de `draft` desde su segundo `draft_from`?"""
    try:
        return image_checks(video, draft, draft_from)
    except Unreadable as error:
        return [str(error)], {}


def image_checks(video, draft, draft_from):
    found, both = [], []
    for site, path in (("el vídeo", video), ("el borrador", draft)):
        try:
            both.append(look(site, path))
        except Unreadable as error:
            found.append(str(error))
    if found:
        return found, {}
    mine, theirs = both
    fps = mine["fps"]
    if not 0 <= draft_from < theirs["end"]:
        return [f"el borrador: se pide desde {draft_from:g} s, y va de 0 a {theirs['end']:.2f} s, en {min(max(0.0, draft_from), theirs['end']):.2f} s"], {}
    if abs(fps - theirs["fps"]) > 0.001:
        return [f"la imagen: va a {fps:g} fotogramas por segundo y el borrador a {theirs['fps']:g}, en 0.00 s"], {}
    if mine["size"] != theirs["size"]:
        wide, high = theirs["size"]
        return [f"la imagen: se ve a {mine['size'][0]}x{mine['size'][1]} y el borrador a {wide}x{high}, en 0.00 s"], {}
    # Como `ffmpeg -ss`: el primer fotograma que no empieza antes del corte, con 1 ms de holgura.
    skip = sum(t < draft_from - 0.001 for t in theirs["times"])
    count, expected = len(mine["times"]), len(theirs["times"]) - skip
    if not expected:
        return [f"el borrador: no empieza ningún fotograma desde {draft_from:g} s, en {draft_from:.2f} s"], {}
    common = min(count, expected)
    measures = {"fotogramas": count, "fotogramas_del_borrador": expected}
    if count != expected:
        found.append(f"la imagen: tiene {count} fotogramas y el borrador desde {draft_from:g} s tiene {expected}, en {common / fps:.2f} s")
        mine, theirs = ({**m, "times": m["times"][:k + common], "end": m["times"][k + common - 1]} for m, k in ((mine, 0), (theirs, skip)))
    found += out_of_time(mine, theirs, skip, draft_from)
    if not found and not skip and mine["turn"] == theirs["turn"] and header(video) == header(draft) and packets(video) == packets(draft):
        return [], {**measures, "intacta": True}
    with tempfile.TemporaryDirectory() as folder:
        frames = differences(video, draft, skip, theirs["size"], Path(folder))
        full = [header(path).get("color_range") == "pc" for path in (video, draft)]
        if full[0] != full[1] and frames:
            # Convertido el rango se parece menos que sin convertir: solo ha cambiado la etiqueta, y se ve con otros niveles.
            stored = differences(video, draft, skip, theirs["size"], Path(folder), raw=True)
            if stored and min(a for a, _ in stored) > min(a for a, _ in frames):
                said, was = ("completo" if f else "limitado" for f in full)
                found.append(f"la imagen: cambia de rango sin convertir los píxeles (el vídeo dice {said} y el borrador {was}), en 0.00 s")
    wrong = [i for i, (alike, worst) in enumerate(frames) if alike < SSIM_MIN or worst > TILE_MAX]
    if len(frames) < common:
        lost = min([*wrong, len(frames)])
        found.append(f"la imagen: solo se han podido comparar {len(frames)} fotogramas de {common}; los demás no se descodifican, en {lost / fps:.2f} s")
    if not frames:
        return found, measures
    measures.update({"intacta": False, "parecido_minimo": min(a for a, _ in frames), "diferencia_maxima": max(w for _, w in frames),
                     "fotogramas_distintos": len(wrong)})
    if wrong:
        found.append(f"la imagen: no es la del borrador ({len(wrong)} fotogramas distintos, el último en {wrong[-1] / fps:.2f} s), "
                     f"en {wrong[0] / fps:.2f} s")
    return found, measures


# --- El borrador vigente ---------------------------------------------------------------------------------------------------------------------------

def draft_problems(draft, sha256):
    """¿El borrador sigue siendo el archivo con el que se hizo la pieza?"""
    path = Path(draft)
    if not path.is_file():
        return [f"el borrador: no existe el archivo {path.name}, en 0.00 s"], {}
    found = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1 << 20), b""):
            found.update(block)
    measures = {"sha256": found.hexdigest()}
    sha256 = sha256.strip().lower()
    if measures["sha256"] != sha256:
        return [f"el borrador: ha cambiado desde que se hizo la pieza (ahora {measures['sha256'][:12]}, entonces {sha256[:12]}), en 0.00 s"], measures
    return [], measures
