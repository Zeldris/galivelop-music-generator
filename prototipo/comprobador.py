#!/usr/bin/env python3
"""El comprobador único del audio terminado (GVMG-28): dice «vale» o qué falla y en qué segundo.

  python3 comprobador.py <encargo> <pieza> <audio.wav> [--huella-audio <sha256>] [--huella-marcas <8 hex>]
          [--voz <archivo> [--voz-desde s] --con-voz <archivo>] [--video <mp4> --borrador <mp4> [--borrador-desde s]]
          [--huella-borrador <sha256>] [--entrega <P-….entrega.json> [--ficha <json>]]

<encargo> es un archivo o su id (`P-…`, en `encargos/`). Sale con 0 («vale», con la huella y las medidas) o con 1, con todos los fallos.
La procedencia, con `--entrega`, la mira `procedencia.py` (GVMG-32).
Aquí se mide el audio solo (los defectos de la onda, en `defectos.py`) y se atiende la orden; la voz, la imagen y el borrador los mira `montaje.py`. No importa nada de lo que compone.
Algunos umbrales cambian con la familia de la pieza (`familias.py`, GVMG-10).
Una pieza de menos de 0,4 s no tiene LUFS: si no se piden, su volumen es el del tramo de 50 ms más fuerte, como en `efectos.py` (GVMG-89).
Solo biblioteca estándar y ffmpeg. La tabla de medidas y los umbrales, con lo medido en las piezas aprobadas, en `docs/tasks/GVMG-28.md`.
"""
import argparse
import array
import hashlib
import json
import math
import re
import struct
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import coherencia  # noqa: E402
import defectos  # noqa: E402
import encargo  # noqa: E402
import familias  # noqa: E402
import procedencia  # noqa: E402

RATE, FRAME_BYTES = 48000, 6                # lo que se pide: 48 kHz, 24 bits y estéreo
ENV_RATE, HOP = 24000, 240                  # la envolvente: un valor cada 10 ms
PER_S = ENV_RATE // HOP
BANDS = familias.BANDS
NO_LOUDNESS = -69.9                         # ebur128 da -70 cuando no hay nada que medir
LOUDNESS_SLACK = 0.3
SHORT_S, SHORT_WINDOW_S = 0.4, 0.05          # por debajo de SHORT_S no hay LUFS: el nivel es el del tramo de SHORT_WINDOW_S más fuerte
UNKNOWN_SIZE = 0xFFFFFFFF                   # lo que pone en la cabecera quien escribe por una tubería
PEAK_SLACK, PAD_S = 0.05, 0.1               # holgura del pico; ebur128 solo escribe tramos enteros de PAD_S
HEARD_HZ = 20                               # lo que hay por debajo no se oye: no tapa un hueco
END_GAP_S = 1.0                             # el hueco del final de una `cola`; los demás, `hueco_s` por debajo de L − `hueco_db`
DYING_DB, DYING_S = 63, 1                   # el último DYING_S que se apaga antes de una `cola` solo es hueco por debajo de L − DYING_DB
EDGE_S = 0.02                               # holgura en los bordes de un silencio
QUIET_DB, TAIL_S, END_S = 50, 0.1, 0.01     # L − QUIET_DB: los últimos TAIL_S de una `cola` y los últimos END_S del archivo
CUT_DB, SWELL_DB = 20, 6                    # `cola`: los TAIL_S antes de callar, por debajo de L − CUT_DB; y dentro no resube más de SWELL_DB
FELL_N = 2                                  # `cola`: los pasos del final donde un corte en seco todavía suena
RISE_N, FLOOR_DB = 5, 45                    # por debajo de L − FLOOR_DB, lo que sube no cuenta
SETTLED_DB, STILL_DB = 5, 0.4               # un ataque deja de crecer en los 0,2 s siguientes o, si es blando, a los 0,3 s; un fundido, no
MASKED_DB = 15                              # la banda que sube no se oye si queda más de esto por debajo del total
CHANGE_N, TIMBRE = 30, 0.25                 # cambio de nivel o de reparto entre bandas, con 0,3 s a cada lado
PLATEAU = 0.98                              # el cambio está donde es el mayor de su alrededor, con un 2 % de holgura
STEADY_S, LEAST_S = 3, 0.5
# Demasiado aguda (GVMG-13): la parte de la potencia por encima de SHARP_HZ. SHARP_SHARE es la mitad del hueco entre lo aprobado (0,424 como
# mucho en `marca`) y lo rechazado por agudo (0,514 como poco). Avisa, no bloquea, y solo en las familias con música aprobada y medida.
SHARP_HZ, SHARP_SHARE = 600, 0.47
SHARP_FAMILIES = ("marca", "clasica", "tambores", "camara", "orquestal", "comedia", "terror")


def db(power):
    return 10 * math.log10(power) if power > 0 else -200.0


def at(second):
    return f"en {round(second, 2):g} s"


def run(args):
    return subprocess.run(args, capture_output=True, check=True).stdout


def header_problem(path):
    """Qué le pasa a un WAV cuyo bloque de datos no dice lo que hay en el archivo, o None."""
    cut = "está truncado: promete más muestras de las que tiene"
    size = path.stat().st_size
    with path.open("rb") as file:
        head = file.read(12)
        if head[:4] != b"RIFF" or head[8:] != b"WAVE":
            return None
        while True:
            chunk = file.read(8)
            if len(chunk) < 8:
                return cut                   # se acaba sin haber llegado a los datos
            name, length = struct.unpack("<4sI", chunk)
            if name == b"data":
                if length == UNKNOWN_SIZE:
                    return "la cabecera no lleva el tamaño (se escribió por una tubería): no se puede saber si está entero"
                return cut if file.tell() + length > size else None
            file.seek(length + length % 2, 1)


def open_audio(path):
    """(formato, muestras en s24le de 48 kHz estéreo). ValueError si no hay audio que mirar."""
    if not path.is_file():
        raise ValueError("no existe el archivo")
    if not path.stat().st_size:
        raise ValueError("el archivo está vacío")
    try:
        said = json.loads(run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
                               "stream=codec_name,sample_rate,channels:format=format_name", "-of", "json", str(path)]))
        stream = said["streams"][0]
        found = (said["format"]["format_name"], stream["codec_name"], int(stream["sample_rate"]), stream["channels"])
        raw = run(["ffmpeg", "-v", "error", "-nostdin", "-xerror", "-i", str(path), "-map", "0:a:0", "-ar", str(RATE), "-ac", "2", "-f", "s24le", "-"])
    except (subprocess.CalledProcessError, KeyError, IndexError, ValueError):
        raise ValueError("no es un audio que se pueda leer (o está roto)") from None
    if not raw:
        raise ValueError("no tiene ninguna muestra")
    return found, raw


def loudness(path, ceiling):
    """(volumen integrado, pico real en dBTP, segundo del primer pico por encima de `ceiling` o None).

    Se añade un tramo de silencio para que salga el último, aunque no esté entero; el volumen es el de antes de añadirlo."""
    out = run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-map", "0:a:0", "-af",
               f"apad=pad_dur={PAD_S},ebur128=peak=true:metadata=1,ametadata=print:file=-", "-f", "null", "-"]).decode()
    integrated, peak, first, second = [-70.0, -70.0], 0.0, None, 0.0
    for line in out.splitlines():
        if line.startswith("frame:"):
            second = float(line.rsplit("pts_time:", 1)[1])
        elif line.startswith("lavfi.r128.I="):
            integrated.append(float(line.split("=")[1]))
        elif line.startswith("lavfi.r128.true_peak="):
            peak = float(line.split("=")[1])
            if first is None and db(peak * peak) > ceiling + PEAK_SLACK:
                first = second
    return integrated[-2], db(peak * peak), first


def envelope(path):
    """Por cada 10 ms, la potencia media de los dos canales, entera, por cada banda de `BANDS` y, al final, sin lo que no se oye."""
    count = len(BANDS) + 2
    graph = f"[0:a:0]aresample={ENV_RATE},aformat=channel_layouts=stereo:sample_fmts=flt,asplit={count}" + "".join(f"[i{k}]" for k in range(count))
    for k, (low, high) in enumerate(BANDS):
        graph += f";[i{k + 1}]highpass=f={low}" + (f",lowpass=f={high}" if high else "") + f"[b{k}]"
    graph += f";[i{count - 1}]highpass=f={HEARD_HZ},highpass=f={HEARD_HZ}[b{len(BANDS)}]"
    graph += ";[i0]" + "".join(f"[b{k}]" for k in range(count - 1)) + f"amerge=inputs={count}[out]"
    raw = run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-filter_complex", graph, "-map", "[out]", "-c:a", "pcm_f32le", "-f", "f32le", "-"])
    channels = 2 * count
    view = memoryview(raw).cast("f")
    frames = []
    for start in range(0, len(view), HOP * channels):
        block = view[start:start + HOP * channels]
        samples = len(block) // channels
        power = [math.hypot(*block[c::channels].tolist()) ** 2 / samples for c in range(channels)]
        frames.append([(power[2 * k] + power[2 * k + 1]) / 2 for k in range(count)])
    return frames


class Levels:
    """La envolvente, con las sumas acumuladas para sacar la potencia media de cualquier tramo sin recorrerlo."""

    def __init__(self, frames, loud, limits=familias.COMUNES):
        self.count, self.loud, self.limits = len(frames), loud, limits
        self.heard = [db(min(frame[0], frame[-1])) for frame in frames]
        self.sums = [[0.0] * (len(BANDS) + 1)]
        for frame in frames:
            self.sums.append([total + value for total, value in zip(self.sums[-1], frame)])
        self.scores = {}
        self.floor = 10 ** ((loud - FLOOR_DB) / 10)

    def mean(self, first, end, size=None):
        """La potencia por columna de [first, end); con `size`, lo que caiga fuera del audio cuenta como silencio."""
        low, high = min(max(first, 0), self.count), min(max(end, 0), self.count)
        size = size or max(high - low, 1)
        return [(b - a) / size for a, b in zip(self.sums[low], self.sums[max(high, low)])]

    def level(self, first, end):
        """El nivel de [first, end) respecto al volumen."""
        return db(self.mean(first, end, end - first)[0]) - self.loud

    def grows(self, band, first, second):
        """Cuánto sube una banda de un tramo a otro, sin contar lo que queda bajo el suelo."""
        before, after = (self.mean(a, b, b - a)[band] + self.floor for a, b in (first, second))
        return db(after / before)

    def masked(self, band, after):
        """¿Queda la banda tan por debajo del total que lo que suba en ella no se oye?"""
        return db(after[band]) < db(after[0]) - MASKED_DB

    def is_attack(self, t, band, after):
        """¿Lo que sube aquí en esta banda se oye y deja de crecer, o está tapado o es un fundido que sigue subiendo?"""
        if self.masked(band, after):
            return False
        here = (t, t + RISE_N)
        if all(self.grows(band, here, (t + k * RISE_N, t + (k + 1) * RISE_N)) <= SETTLED_DB for k in range(1, 5)):
            return True
        return self.grows(band, (t + 20, t + 30), (t + 30, t + 40)) <= STILL_DB

    def rises(self):
        """Cuánto sube, en cada instante, la banda que más sube de los 50 ms de antes a los 50 ms de después: (todo, lo que no está tapado,
        solo lo que es un ataque)."""
        every, heard, clear = [], [], []
        for t in range(self.count):
            after, before = self.mean(t, t + RISE_N, RISE_N), self.mean(t - RISE_N, t, RISE_N)
            up = [db((a + self.floor) / (b + self.floor)) for a, b in zip(after, before)]
            every.append(max(up))
            heard.append(max(rise for band, rise in enumerate(up) if not self.masked(band, after)))        # el total nunca lo está
            clear.append(max((rise for band, rise in enumerate(up) if rise >= self.limits["ataque_db"] and self.is_attack(t, band, after)), default=0.0))
        return every, heard, clear

    def score(self, t):
        """Cuánto cambia aquí el nivel o el timbre, de los 0,3 s de antes a los de después; desde 1, es un cambio."""
        if t not in self.scores:
            self.scores[t] = self.measure_change(t)
        return self.scores[t]

    def measure_change(self, t):
        if t < 1 or self.count - t < CHANGE_N // 3:
            return 0.0
        after, before = self.mean(t, t + CHANGE_N), self.mean(t - CHANGE_N, t)
        level = abs(db(after[0] + self.floor) - db(before[0] + self.floor)) / self.limits["cambio_db"]
        if min(after[0], before[0]) <= self.floor:
            return level
        a, b = sum(after[1:]) or 1, sum(before[1:]) or 1
        return max(level, sum(abs(x / a - y / b) for x, y in zip(after[1:], before[1:])) / 2 / TIMBRE)

    def changes(self, t):
        """¿Está aquí el cambio? No basta con que se note: a menos de 0,3 s no puede haber un sitio donde cambie más."""
        score = self.score(t)
        return score >= 1 and score >= PLATEAU * max(self.score(near) for near in range(t - CHANGE_N, t + CHANGE_N + 1))


def onsets(rises, threshold):
    """Los segundos donde la subida pasa de `threshold` y es la mayor de 50 ms a cada lado."""
    found, last = [], None
    for t, rise in enumerate(rises):
        if rise >= threshold and rise >= max(rises[max(t - RISE_N, 0):t + RISE_N + 1]) and (last is None or t - last > RISE_N):
            found.append(t / PER_S)
            last = t
    return found


def power(raw, first_s, end_s):
    """La potencia media (0 dB = fondo de escala) de las muestras entre dos segundos, los dos canales juntos."""
    piece = raw[max(round(first_s * RATE), 0) * FRAME_BYTES:max(round(end_s * RATE), 0) * FRAME_BYTES]
    if not piece:
        return 0.0
    wide = bytearray(len(piece) // 3 * 4)
    for k in range(3):
        wide[k + 1::4] = piece[k::3]
    samples = array.array("i", bytes(wide))
    if sys.byteorder == "big":
        samples.byteswap()
    return (math.hypot(*samples.tolist()) / 2 ** 31) ** 2 / len(samples)


def short_level(raw):
    """El nivel (dBFS) del tramo de SHORT_WINDOW_S más fuerte, mirado cada 10 ms."""
    steps = int(max(len(raw) // FRAME_BYTES / RATE - SHORT_WINDOW_S, 0) * PER_S + 1e-6) + 1
    return db(max(power(raw, k / PER_S, k / PER_S + SHORT_WINDOW_S) for k in range(steps)))


def volume_problems(piece, loud, peak, peak_s):
    found = []
    asked, ceiling = piece["volumen"]["lufs"], piece["volumen"]["pico_dbtp"]
    if asked is not None:
        tolerance = piece["volumen"]["tolerancia_lu"]
        fits = abs(loud - asked) <= tolerance + 1e-9
        accepted = piece["aceptado"].get("lufs", {}).get("valor")
        if not fits and accepted is not None:
            fits = min(asked, accepted) - LOUDNESS_SLACK - 1e-9 <= loud <= max(asked, accepted) + LOUDNESS_SLACK + 1e-9
        if not fits:
            also = "" if accepted is None else f" (o hasta {accepted:g}, lo aceptado)"
            found.append(f"volumen: sale a {loud:.1f} LUFS y se piden {asked:g} ±{tolerance:g}{also}")
    if peak_s is not None:
        found.append(f"pico: {peak:.1f} dBTP y el máximo son {ceiling:g}, el primero {at(peak_s)}")
    return found


def length_problems(piece, samples):
    seconds, margin = piece["segundos"], piece["margen_s"]
    wrong = samples != round(seconds * RATE) if margin == 0 else abs(samples / RATE - seconds) > margin + 1e-9
    if not wrong:
        return []
    allowed = "exactos" if margin == 0 else f"±{margin:g}"
    return [f"duración: dura {samples / RATE:.5f} s ({samples} muestras) y se piden {seconds:g} {allowed}"]


def quiet_runs(flags):
    """[(desde, hasta)] en segundos de los tramos seguidos en verdadero."""
    runs, start = [], None
    for t, quiet in enumerate([*flags, False]):
        if quiet and start is None:
            start = t
        elif not quiet and start is not None:
            runs.append((start / PER_S, t / PER_S))
            start = None
    return runs


def quiet_flags(piece, levels):
    """Por cada 10 ms, si no se oye nada y ningún silencio lo explica."""
    quiet = [value < levels.loud - levels.limits["hueco_db"] for value in levels.heard]
    for silence in piece["silencios"]:
        if silence["tipo"] == "cola":
            start = min(math.ceil(silence["desde_s"] * PER_S), levels.count)
            for t in range(start - 1, max(start - DYING_S * PER_S, 0) - 1, -1):
                if not quiet[t]:
                    break
                quiet[t] = levels.heard[t] < levels.loud - DYING_DB
    for silence in piece["silencios"]:
        for t in range(int(silence["desde_s"] * PER_S), min(math.ceil(silence["hasta_s"] * PER_S), levels.count)):
            quiet[t] = False
    return quiet


def gap_problems(piece, levels):
    found = []
    for first, end in quiet_runs(quiet_flags(piece, levels)):
        closing = piece["final"] == "cola" and end >= levels.count / PER_S
        if closing and end - first > END_GAP_S + 1e-9:
            found.append(f"hueco: al final hay {end - first:.2f} s sin nada que se oiga y como mucho son {END_GAP_S:g}, {at(first)}")
        elif not closing and end - first >= levels.limits["hueco_s"] - 1 / PER_S - 1e-9:          # uno que no empieza en la rejilla llena un paso menos
            found.append(f"hueco: {end - first:.2f} s sin nada que se oiga fuera de los silencios, {at(first)}")
    return found


def swell(levels, first_s, end_s):
    """El segundo donde el nivel (de 0,1 s) resube más de SWELL_DB sobre lo más bajo a lo que había llegado, o None."""
    size, lowest = round(TAIL_S * PER_S), math.inf
    for t in range(math.ceil(first_s * PER_S - 1e-6), math.floor(end_s * PER_S + 1e-6) - size + 1):
        level = max(levels.level(t, t + size), -FLOOR_DB)
        lowest = min(lowest, level)
        if level > lowest + SWELL_DB:
            return (t + size) / PER_S
    return None


def cut(levels, first_s, end_s):
    """(segundo, nivel) de los TAIL_S de antes de callar del todo entre dos instantes, si es un corte en seco y no algo que se apaga; o None.

    No basta la media: un golpe muy seco la sube con su ataque y ya se ha apagado al callar. El final (FELL_N pasos antes del último, que puede
    estar a medias) tiene que seguir sonando."""
    last = max((t + 1 for t in range(round(first_s * PER_S), min(round(end_s * PER_S), levels.count)) if levels.level(t, t + 1) > -QUIET_DB), default=0)
    level = levels.level(last - round(TAIL_S * PER_S), last)
    return (last / PER_S, level) if min(level, levels.level(last - 1 - FELL_N, last - 1)) > -CUT_DB else None


def silence_problems(piece, raw, levels, attacks):
    found = []
    length = len(raw) // FRAME_BYTES / RATE
    for index, silence in enumerate(piece["silencios"]):
        first, end = silence["desde_s"], silence["hasta_s"]
        where = f"silencios[{index}]"
        if silence["tipo"] == "cero":
            start = math.ceil((first + EDGE_S) * RATE - 1e-6)
            inside = raw[start * FRAME_BYTES:max(math.floor((end - EDGE_S) * RATE + 1e-6), start) * FRAME_BYTES]
            if not inside:
                found.append(f"{where}: del silencio a cero de {first:g} a {end:g} no queda nada que mirar (es muy corto o cae fuera del audio), {at(first)}")
            sounding = inside.lstrip(b"\0")
            if sounding:
                second = (start + (len(inside) - len(sounding)) // FRAME_BYTES) / RATE
                found.append(f"{where}: el silencio a cero de {first:g} a {end:g} no es silencio digital, {at(second)}")
            continue
        last = length if end >= min(length, piece["segundos"]) - 1e-6 else end - EDGE_S          # la que llega al final llega hasta el del audio
        if last <= first + 1e-9:
            found.append(f"{where}: de la cola de {first:g} a {end:g} no queda nada que mirar (es muy corta o cae fuera del audio), {at(first)}")
            continue
        allowed = max([mark["margen_s"] for mark in piece["marcas"].values() if mark["pide"] == "ataque" and abs(mark["s"] - first) < 1e-6],
                      default=RISE_N / PER_S)
        inside = [second for second in attacks if first + allowed + 1e-9 < second < end - EDGE_S - 1e-9]
        if inside:
            found.append(f"{where}: en la cola de {first:g} a {end:g} empieza algo, {at(inside[0])}")
        else:
            second = swell(levels, first + allowed, last)
            if second is not None:
                found.append(f"{where}: la cola de {first:g} a {end:g} vuelve a crecer más de {SWELL_DB} dB en vez de apagarse, {at(second)}")
        level = db(power(raw, max(last - TAIL_S, first), last)) - levels.loud
        if level > -QUIET_DB:
            found.append(f"{where}: la cola no se ha apagado: acaba a {level:.0f} dB del volumen y tiene que bajar de −{QUIET_DB}, {at(last - TAIL_S)}")
        elif last < length or piece["final"] != "cola":                       # la que acaba con el audio la mira `ending_problems`
            before = max((other["hasta_s"] for other in piece["silencios"] if other["hasta_s"] <= first + 1e-6), default=0)
            dry = cut(levels, before, last)
            if dry:
                found.append(f"{where}: antes de la cola de {first:g} a {end:g}, o dentro, la música se corta en seco: justo antes de callar está a "
                             f"{dry[1]:.0f} dB del volumen (tiene que bajar de −{CUT_DB}), {at(dry[0])}")
    return found


def window(piece, mark, levels):
    """Los instantes de la ventana de una marca, recortada con los silencios (GVMG-9)."""
    second, margin = mark["s"], mark["margen_s"]
    first = max(math.ceil((second - margin) * PER_S - 0.5), 0)
    end = min(math.floor((second + margin) * PER_S + 0.5), levels.count - 1)
    inside = range(first, end + 1)
    for silence in piece["silencios"]:
        if mark["pide"] == "ataque" and silence["tipo"] == "cola" and abs(silence["desde_s"] - second) < 1e-6:
            continue
        if mark["pide"] == "cambio" and silence["tipo"] == "cola" and silence["desde_s"] <= second < silence["hasta_s"]:
            continue                         # lo que se apaga también puede cambiar
        inside = [t for t in inside if not silence["desde_s"] + EDGE_S + 1e-9 < t / PER_S < silence["hasta_s"] - EDGE_S - 1e-9]
    return list(inside)


def steady_level(piece, levels, first_s, end_s):
    """(potencia media, segundos mirados) entre dos instantes, sin contar los silencios."""
    total, count = 0.0, 0
    for t in range(max(round(first_s * PER_S), 0), min(round(end_s * PER_S), levels.count)):
        if not any(s["desde_s"] <= t / PER_S < s["hasta_s"] for s in piece["silencios"]):
            total += levels.sums[t + 1][0] - levels.sums[t][0]
            count += 1
    return total / max(count, 1), count / PER_S


def mark_problems(piece, levels, attacks, light, measures):
    found = []
    for name, mark in piece["marcas"].items():
        second, asks = mark["s"], mark["pide"]
        where = f"marcas.{name}"
        if asks == "sigue":
            before, seen_before = steady_level(piece, levels, second - STEADY_S, second)
            after, seen_after = steady_level(piece, levels, second, second + STEADY_S)
            if min(seen_before, seen_after) < LEAST_S:
                found.append(f"{where}: no hay {LEAST_S:g} s de música a cada lado con que comparar, {at(second)}")
                continue
            step = db(after) - db(before)
            measures[name] = {"escalon_db": round(step, 2)}
            most = levels.limits["sigue_db"]
            if abs(step) > most:
                found.append(f"{where}: pide que siga igual y el nivel cambia {step:+.1f} dB (máximo {most:g}), {at(second)}")
            continue
        if asks == "cambio" and any(abs(s["desde_s"] - second) < 1e-6 for s in piece["silencios"]):
            measures[name] = {"silencio_desde_s": second}
            continue
        inside = window(piece, mark, levels)
        if not inside:
            found.append(f"{where}: su ventana queda entera dentro de un silencio o fuera del audio, {at(second)}")
            continue
        wanted = attacks if asks == "ataque" else light
        allowed = set(inside)
        hits = [t for t in wanted if round(t * PER_S) in allowed]
        if hits:
            measures[name] = {"s": min(hits, key=lambda t: abs(t - second))}
        elif asks == "ataque":
            near = f"el más cercano está en {min(attacks, key=lambda t: abs(t - second)):g} s" if attacks else "no hay ninguno en todo el audio"
            found.append(f"{where}: no hay un ataque a {mark['margen_s']:g} s o menos; {near}, {at(second)}")
        elif any(levels.changes(t) for t in inside):
            measures[name] = {"cambia": True}
        else:
            found.append(f"{where}: no hay ataque ni cambio de nivel o de timbre a {mark['margen_s']:g} s o menos, {at(second)}")
    return found


def ending_problems(piece, raw, levels):
    found = []
    length = len(raw) // FRAME_BYTES / RATE
    if piece["final"] == "cola":
        level = db(power(raw, length - END_S, length)) - levels.loud
        if level > -QUIET_DB:
            found.append(f"final: pide cola y acaba sonando, a {level:.0f} dB del volumen (tiene que bajar de −{QUIET_DB}), {at(length)}")
            return found
        dry = cut(levels, 0, length)
        if dry:
            found.append(f"final: pide cola y se corta en seco: justo antes de callar está a {dry[1]:.0f} dB del volumen (tiene que bajar de −{CUT_DB}), "
                         f"{at(dry[0])}")
        return found
    edges = [("final", length - TAIL_S, length)]
    if piece["final"] == "bucle":
        edges.append(("principio", 0, TAIL_S))
        silences = piece["silencios"]                    # si el borde es un silencio declarado, no tiene que sonar
        reach = min(length, piece["segundos"])           # el audio puede pasarse de `segundos` dentro de `margen_s`
        covered = {"final": any(s["desde_s"] < length and s["hasta_s"] >= reach - 1e-6 for s in silences),
                   "principio": any(s["desde_s"] <= 1e-6 for s in silences)}
        edges = [edge for edge in edges if not covered[edge[0]]]
    for name, first, end in edges:
        if db(power(raw, first, end)) - levels.loud < -familias.COMUNES["hueco_db"]:          # los bordes, iguales para todas
            found.append(f"final: pide {piece['final']} y el {name} no suena, {at(max(first, 0))}")
    return found


def high_share(levels):
    """La parte de la potencia de toda la pieza que hay por encima de SHARP_HZ, o None si no suena nada."""
    mean = levels.mean(0, levels.count)
    if not mean[0]:
        return None
    return sum(power for (low, _), power in zip(BANDS, mean[1:]) if low >= SHARP_HZ) / mean[0]


def audio_problems(path, piece):
    """(fallos, medidas) del audio solo contra una pieza de un Encargo ya validado."""
    path, measures = Path(path), {}
    try:
        limits = familias.limits(piece["familia"])
    except ValueError as error:
        return [f"familias: {familias.PATH.name}: {line}" for line in str(error).splitlines()], measures
    try:
        broken = header_problem(path) if path.is_file() else None
        if broken:
            return [f"audio: {broken}"], measures
        (container, codec, rate, channels), raw = open_audio(path)
        samples = len(raw) // FRAME_BYTES
        found = []
        if (container, codec, rate, channels) != ("wav", "pcm_s24le", RATE, 2):
            found.append(f"formato: es {container} {codec}, {rate} Hz y {channels} canales, y tiene que ser wav pcm_s24le, {RATE} Hz y 2 canales")
        found += length_problems(piece, samples)
        measures.update(formato={"codec": codec, "hz": rate, "canales": channels}, segundos=round(samples / RATE, 5))
        if not raw.strip(b"\0"):
            return found + ["audio: todas las muestras son 0: no suena nada, y lo demás no se ha podido mirar"], measures
        with ThreadPoolExecutor() as pool:           # las dos pasadas de ffmpeg, a la vez
            meter, bands = pool.submit(loudness, path, piece["volumen"]["pico_dbtp"]), pool.submit(envelope, path)
            (loud, peak, peak_s), frames = meter.result(), bands.result()
        measures.update(lufs=round(loud, 2), pico_dbtp=round(peak, 2))
        if samples < SHORT_S * RATE and piece["volumen"]["lufs"] is None:
            loud = short_level(raw)
            measures.update(lufs=None, nivel_50ms_dbfs=round(loud, 1))
        if loud <= NO_LOUDNESS:
            return found + ["volumen: no se puede medir (dura menos de 0,4 s o casi no suena), y lo demás no se ha podido mirar"], measures
        levels = Levels(frames, loud, limits)
        share = high_share(levels) if piece["familia"] in SHARP_FAMILIES else None
        if share is not None:
            measures["agudos"] = round(share, 3)
    except ValueError as error:
        return [f"audio: {error}"], measures
    except (OSError, subprocess.CalledProcessError) as error:
        return [f"audio: no se ha podido mirar: {error}"], measures
    every, heard, clear = levels.rises()
    attack, slight = limits["ataque_db"], limits["leve_db"]
    attacks, light, starts = onsets(clear, attack), onsets(heard, slight), onsets(every, familias.COMUNES["ataque_db"])     # las colas, iguales para todas
    marks = {}
    found += volume_problems(piece, loud, peak, peak_s)
    found += gap_problems(piece, levels)
    found += silence_problems(piece, raw, levels, starts)          # en un silencio no empieza nada, tampoco un fundido
    found += mark_problems(piece, levels, attacks, light, marks)
    found += ending_problems(piece, raw, levels)
    measures["marcas"] = marks
    try:
        said, measures["defectos"] = defectos.defect_problems(path, piece, raw, levels)
    except defectos.EXPECTED as error:
        said = [defectos.failed(error)]
    found += said
    try:
        said, coherent = coherencia.coherence_problems(path, piece, levels, attacks, light)
    except defectos.EXPECTED as error:
        said, coherent = [f"coherencia: no se ha podido mirar: {error}"], {}
    if coherent:
        measures["coherencia"] = coherent
    found += said
    return found, measures


def sha256_of(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as file:
        for block in iter(lambda: file.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def stamp_problems(args, piece, sha256):
    found = []
    if args.huella_audio is not None and args.huella_audio.strip().lower() != sha256:
        found.append(f"huella del audio: es {sha256 or '(no se ha podido leer)'} y se esperaba {args.huella_audio}")
    asked = piece.get("huella_marcas")
    if asked is None and args.huella_marcas is not None:
        found.append("huella de las marcas: el Encargo no lleva `huella_marcas`: no hay con qué comparar --huella-marcas")
    elif asked is not None and args.huella_marcas is None:
        found.append("huella de las marcas: el Encargo lleva `huella_marcas` y falta dar --huella-marcas")
    elif asked is not None and args.huella_marcas.strip().lower() != asked.lower():
        found.append(f"huella de las marcas: las vigentes son {args.huella_marcas} y la pieza se hizo con {asked}")
    return found


def pair_problems(args, piece):
    """Lo que no se ha podido mirar, por no haberlo dado entero."""
    found = []
    if piece["uso"] == "bajo-voz" and not (args.voz and args.con_voz):
        found.append("voz: la pieza es `bajo-voz` y faltan --voz y --con-voz: la distancia con la voz no se ha mirado")
    elif piece["uso"] != "bajo-voz" and (args.voz or args.con_voz):
        found.append("voz: la pieza no es `bajo-voz`: no hay con qué comparar --voz ni --con-voz")
    elif bool(args.voz) != bool(args.con_voz):
        found.append("voz: --voz y --con-voz van juntos")
    if args.voz_desde is not None and not args.voz:
        found.append("voz: --voz-desde sin --voz")
    if args.video and not args.borrador:
        found.append("imagen: --video sin --borrador: no hay con qué comparar")
    if args.borrador_desde is not None and not args.video:
        found.append("imagen: --borrador-desde sin --video")
    if args.huella_borrador is not None and not args.borrador:
        found.append("borrador: --huella-borrador sin --borrador: no se ha podido mirar")
    if args.borrador and not args.video and args.huella_borrador is None:
        found.append("borrador: --borrador sin --video ni --huella-borrador: no se ha mirado nada de él")
    if args.ficha and not args.entrega:
        found.append("procedencia: --ficha sin --entrega: no hay con qué cruzarla")
    return found


def montage_problems(args, piece):
    """La voz, la imagen y el borrador, que mira `montaje.py`."""
    wanted = []
    if piece["uso"] == "bajo-voz" and args.voz and args.con_voz:
        accepted, room = (piece["aceptado"].get(key, {}).get("valor") for key in ("lu_bajo_la_voz", "voz_1a4k_db"))
        wanted.append(("voz", "voice_problems", (args.audio, args.voz, args.con_voz, piece["lu_bajo_la_voz"], accepted, args.voz_desde or 0.0,
                                                 piece["silencios"], *([] if room is None else [room]))))
    if args.video and args.borrador:
        wanted.append(("imagen", "image_problems", (args.video, args.borrador, args.borrador_desde or 0.0)))
    if args.borrador and args.huella_borrador is not None:
        wanted.append(("borrador", "draft_problems", (args.borrador, args.huella_borrador)))
    found, measures = [], {}
    for name, function, values in wanted:
        try:
            import montaje
            said, measured = getattr(montaje, function)(*values)
        except (ImportError, AttributeError, OSError, ValueError, subprocess.CalledProcessError) as error:
            said, measured = [f"{name}: no se ha podido mirar: {error}"], {}
        found += said
        measures[name] = measured
    return found, measures


def provenance_problems(args, sha256):
    """La procedencia, que mira `procedencia.py`: (fallos, medidas). Sin `--entrega` no hay nada que mirar."""
    if args.entrega is None:
        return [], {}
    found, read = [], {}
    for name, load in (("catalogo", procedencia.load), ("entrega", lambda: procedencia.read_json(args.entrega, "entrega")),
                       ("ficha", None if args.ficha is None else lambda: procedencia.read_json(args.ficha, "ficha"))):
        try:
            read[name] = load and load()
        except ValueError as error:
            found += str(error).splitlines()
    measures = {}
    if "catalogo" in read and "entrega" in read:
        said, measures = procedencia.source_problems(read["entrega"], args.pieza, sha256, read["catalogo"], read.get("ficha"))
        found += said
    return [f"procedencia: {line}" for line in found], measures


def brief(value):
    """El archivo de un Encargo, dado por su ruta o por su id."""
    if re.fullmatch(r"P-[0-9a-z]+", value) and not Path(value).is_file():
        return encargo.FOLDER / f"{value}{encargo.SUFFIX}"
    return Path(value)


def finite(text):
    """Un número de segundos; ni nan ni inf."""
    value = float(text)
    if not math.isfinite(value):
        raise argparse.ArgumentTypeError(f"tiene que ser un número finito de segundos, no {text}")
    return value


def parse(argv):
    parser = argparse.ArgumentParser(description="Comprueba el audio terminado contra su Encargo")
    parser.add_argument("encargo")
    parser.add_argument("pieza")
    parser.add_argument("audio", type=Path)
    for name in ("--huella-audio", "--huella-marcas", "--huella-borrador"):
        parser.add_argument(name)
    for name in ("--voz", "--con-voz", "--video", "--borrador", "--entrega", "--ficha"):
        parser.add_argument(name, type=Path)
    for name in ("--voz-desde", "--borrador-desde"):
        parser.add_argument(name, type=finite)
    return parser.parse_args(argv)


def main(argv=None):
    args = parse(argv)
    try:
        order = encargo.load(brief(args.encargo))
    except ValueError as error:
        encargo.say(f"FALLA {args.encargo}: el Encargo no vale")
        for line in str(error).splitlines():
            encargo.say(f"  {line}")
        return 1
    piece = order["piezas"].get(args.pieza)
    if piece is None:
        encargo.say(f"FALLA {order['id']}: no tiene la pieza «{args.pieza}»; tiene {', '.join(order['piezas'])}")
        return 1
    try:
        sha256 = sha256_of(args.audio)
    except OSError:
        sha256 = None
    found, measures = audio_problems(args.audio, piece)
    found += stamp_problems(args, piece, sha256) + pair_problems(args, piece)
    said, others = montage_problems(args, piece)
    found += said
    measures.update(others)
    said, origin = provenance_problems(args, sha256)
    found += said
    if origin:
        measures["procedencia"] = origin
    encargo.say(f"{'FALLA' if found else 'vale '} {order['id']} {args.pieza} {args.audio}")
    try:
        if not familias.calibrated(piece["familia"]):
            encargo.say(f"  aviso: la familia {piece['familia']} no está calibrada: umbrales comunes")
    except ValueError:
        pass                                 # ya está entre los fallos, con su motivo
    sharp = measures.get("agudos")
    if sharp is not None and sharp > SHARP_SHARE:
        encargo.say(f"  aviso: aguda: {sharp:g} de la potencia está por encima de {SHARP_HZ} Hz y el tope es {SHARP_SHARE:g} (la mitad del hueco "
                    "entre la música aprobada y la rechazada por aguda, docs/tasks/GVMG-13.md): no cambia el veredicto, escúchala")
    blind = measures.get("voz", {}).get("defectos_mezcla", {}).get("sin_mirar")
    if blind:                                # no es un fallo, pero un «vale» a secas diría que se ha mirado
        encargo.say(f"  aviso: la mezcla: no se puede asegurar que no tenga {', '.join(blind['defectos'])}: {blind['motivo']}")
    if args.entrega is None:                 # una Toma todavía no tiene entrega: no cambia el veredicto
        encargo.say("  procedencia: sin mirar: falta --entrega")
    for line in found:
        encargo.say(f"  {line}")
    if not found:
        encargo.say(f"  sha256 {sha256}")
        encargo.say(f"  {json.dumps(measures, ensure_ascii=False)}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
