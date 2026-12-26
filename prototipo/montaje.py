#!/usr/bin/env python3
"""Lo que el comprobador mira del montaje (GVMG-28): la voz sobre la música, la imagen y el borrador con el que se hizo la pieza.

Cada `*_problems` devuelve `(fallos, medidas)`: todos los fallos, como «sitio: qué falla, en X s», y lo medido. Lo que no se puede mirar (un archivo
que falta, sin la pista que hace falta o una voz muda) es un fallo, no una excepción. Solo biblioteca estándar y `ffmpeg`; no importa nada de lo
que compone, y mide desde cero. La tabla de umbrales, en `docs/tasks/GVMG-28.md`.
"""
import hashlib
import json
import math
import re
import subprocess
import tempfile
from array import array
from itertools import accumulate
from operator import mul
from pathlib import Path

RATE = 8000                     # Hz de las señales que se comparan: la voz y la música van de sobra, y el ruido del AAC, que está arriba, se queda fuera
FRAME = 80                      # muestras (10 ms) de cada punto de la envolvente
REACH = 0.5                     # s a cada lado en que se busca el desfase
NEAR = 100                      # muestras (12,5 ms) a cada lado del desfase de la envolvente en que se afina sobre la onda
BLOCK, BLOCKS = 2000, 8         # las ventanas de 0,25 s más fuertes sobre las que se afina
OFFSET_S = 0.02                 # s que se admite que la voz o la música estén fuera de su sitio
FOUND = 0.3                     # correlación mínima para dar una señal por presente en la mezcla: en las piezas reales, la voz 0,99 y la música 0,88
WINDOW = RATE // 2              # ventana en que se mira lo que la voz y la música no explican
PART = RATE // 10               # trozo de la ventana con sus propias ganancias
FOREIGN_DB = -8.0               # dB de lo que sobra respecto de la música: en las piezas reales, como mucho -16,7
LESS, MORE = 1.0, 2.0           # LU que la distancia puede quedar por debajo y por encima de lo pedido
SPEECH_BELOW, SPEECH_S, BRIDGE = 25, 0.25, 1.5     # habla: lo que no está 25 dB bajo el volumen de la voz 0,25 s; una pausa de menos de 1,5 s no la corta
LENGTH_S = 0.1                  # s que la mezcla puede acabar antes que la música

WIDTH = 480                     # ancho al que se comparan los fotogramas
SSIM_MIN = 0.98                 # parecido mínimo de un fotograma: recodificado, 0,991 el peor; corrido uno donde se mueve, hasta 0,45
TILES = "60:34"                 # trozos de 8x8 (a 480 de ancho) en que se mide la diferencia: un cambio pequeño no se pierde en la media
LATE_FRAMES = 0.75              # fotogramas que uno puede verse antes o después: menos de uno, y más que los 21 ms de relleno del AAC a 30 por segundo
TILE_MAX = 16                   # niveles de diferencia media de un trozo: recodificado, 3 como mucho; otra imagen, unos 200


def dot(x, y):
    """El producto escalar; `math.sumprod` (Python 3.12) es varias veces más rápido."""
    return math.sumprod(x, y) if hasattr(math, "sumprod") else sum(map(mul, x, y))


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

def samples(path, start=0.0, length=None):
    """El audio en mono a `RATE`, desde el segundo `start`; si la pista empieza tarde dentro del archivo, se rellena con silencio."""
    end = "" if length is None else f":end={start + length:.6f}"
    chain = (f"aresample={RATE}:async=1:first_pts=0,aformat=sample_fmts=flt:channel_layouts=stereo,pan=mono|c0=0.5*c0+0.5*c1,"
             f"atrim=start={start:.6f}{end},asetpts=PTS-STARTPTS")
    out = run("ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-map", "0:a:0", "-af", chain, "-f", "f32le", "-", text=False).stdout
    return array("f", out)


def loudness(path, spans):
    """LUFS integrado de los tramos `spans` del archivo, seguidos. No con `aselect`: hay versiones de ffmpeg que lo dejan pasar todo sin avisar."""
    count = len(spans)
    graph = ";".join([f"[0:a:0]aformat=channel_layouts=stereo,asplit={count}" + "".join(f"[a{i}]" for i in range(count)),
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
    chain = f"atrim=start={start:.6f},asetpts=PTS-STARTPTS,apad,atrim=end={length:.6f},silencedetect=noise={said - SPEECH_BELOW:.1f}dB:d={SPEECH_S}"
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


def shifted(x, lag, size):
    """`x` retrasada `lag` muestras (adelantada si es negativo), de `size` muestras."""
    out = array("f", bytes(4 * max(0, lag))) + x[max(0, -lag):]
    out = out[:size]
    return out + array("f", bytes(4 * (size - len(out))))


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
    """(desfase en muestras de `part` dentro de `mix`, correlación de la onda en él). Positivo: en la mezcla suena tarde."""
    near = coarse(part, mix)
    loud = sorted(range(0, len(part) - BLOCK + 1, BLOCK), key=lambda i: -energy(part[i:i + BLOCK]))[:BLOCKS]
    blocks = [(i, part[i:i + BLOCK].tolist()) for i in loud]        # en listas, el producto escalar va bastante más deprisa
    own = sum(energy(b) for _, b in blocks)
    size = len(mix) + abs(near) + NEAR + BLOCK
    padded = [0.0] * size + mix.tolist() + [0.0] * size
    squares = list(accumulate((v * v for v in padded), initial=0.0))       # la energía de cualquier trozo, de una resta

    def score(lag):
        both = other = 0.0
        for i, block in blocks:
            at = size + i + lag
            both += dot(block, padded[at:at + BLOCK])
            other += squares[at + BLOCK] - squares[at]
        return both / math.sqrt(own * other) if own * other > 1e-12 else 0.0

    scores = {lag: score(lag) for lag in range(near - NEAR, near + NEAR + 1)}
    best = max(scores, key=lambda lag: (scores[lag], -abs(lag)))
    return best, scores[best]


def fit(mix, voice, music, pieces):
    """(a, b) de `mix ≈ a·voice + b·music` por mínimos cuadrados sobre los trozos `pieces`."""
    vv = mm = vm = xv = xm = 0.0
    for i, j in pieces:
        x, v, m = mix[i:j], voice[i:j], music[i:j]
        vv += energy(v)
        mm += energy(m)
        vm += dot(v, m)
        xv += dot(x, v)
        xm += dot(x, m)
    det = vv * mm - vm * vm
    if det > 1e-9 * vv * mm:
        return (xv * mm - xm * vm) / det, (xm * vv - xv * vm) / det
    return (xv / vv if vv else 0.0), (xm / mm if not vv and mm else 0.0)


def leftovers(mix, voice, music, reference):
    """[(segundo, dB)]: en cada ventana, lo que la voz y la música no explican respecto de la música. Se ajusta a trozos de 0,1 s, cada uno con sus
    ganancias (así no cuentan ni la música que baja entre frases ni el limitador), y se toma la mediana: un pico que el limitador recorta dura menos.
    `reference` es la energía media por muestra de la música en la mezcla."""
    out = []
    for start in range(0, len(mix), WINDOW):
        found = []
        for i in range(start, min(start + WINDOW, len(mix)), PART):
            x, v, m = mix[i:i + PART], voice[i:i + PART], music[i:i + PART]
            a, b = fit(x, v, m, [(0, len(x))])
            left = sum((s - a * p - b * q) ** 2 for s, p, q in zip(x, v, m))
            floor = max(b * b * energy(m), reference * len(x), 1e-7 * len(x))
            found.append(10 * math.log10(left / floor + 1e-12))
        out.append((start / RATE, sorted(found)[len(found) // 2]))
    return out


def voice_problems(music, voice, mixed, asked_lu, accepted_lu=None, voice_from=0.0):
    """La distancia con la voz y el desfase de la mezcla `mixed`, hecha con la pieza `music` y la voz sola de `voice` desde `voice_from`."""
    try:
        return voice_checks(music, voice, mixed, asked_lu, accepted_lu, voice_from)
    except Unreadable as error:
        return [str(error)], {}


def voice_checks(music, voice, mixed, asked_lu, accepted_lu, voice_from):
    found = []
    for site, path in (("la música", music), ("la voz", voice), ("la mezcla", mixed)):
        try:
            stream(site, path, "audio")
        except Unreadable as error:
            found.append(str(error))
    if found:
        return found, {}
    mix, part = samples(mixed), samples(music)
    size = len(part)
    short = (size - len(mix)) / RATE
    if short > LENGTH_S:
        found.append(f"la mezcla: acaba {short:.2f} s antes que la música, en {len(mix) / RATE:.2f} s")
    size = min(size, len(mix))
    said = samples(voice, voice_from, size / RATE)
    spans = speech(voice, voice_from, size / RATE)
    if not spans:
        return found + [f"la voz: está en silencio desde {voice_from:g} s de su archivo, y sin voz no se puede medir, en 0.00 s"], {}
    mix, said = mix[:size], shifted(said, 0, size)
    talking = [(int(a * RATE), min(size, int(b * RATE))) for a, b in spans]
    first = spans[0][0]

    voice_lag, voice_like = offset(said, mix)
    if voice_like < FOUND:
        return found + [f"la mezcla: la voz no está en su sitio ni a {REACH} s de él, en {first:.2f} s"], {"voz_correlacion": round(voice_like, 2)}
    said = shifted(said, voice_lag, size)
    gain_v, _ = fit(mix, said, shifted(part, 0, size), talking)
    rest = array("f", (x - gain_v * v for x, v in zip(mix, said)))
    music_lag, music_like = offset(shifted(part, 0, size), rest)
    measures = {"voz_desfase_s": round(voice_lag / RATE, 4), "voz_correlacion": round(voice_like, 2), "musica_correlacion": round(music_like, 2)}
    if music_like < FOUND:
        return found + [f"la mezcla: la música no está en su sitio ni a {REACH} s de él, en 0.00 s"], measures
    aligned = shifted(part, music_lag, size)
    gain_v, gain_m = fit(mix, said, aligned, talking)
    measures["musica_desfase_s"] = round(music_lag / RATE, 4)
    for name, lag, at in (("voz", voice_lag, first), ("música", music_lag, 0.0)):
        if abs(lag / RATE) > OFFSET_S:
            when = "tarde" if lag > 0 else "pronto"
            found.append(f"la mezcla: la {name} suena {abs(lag) / RATE:.3f} s {when} (se admiten {OFFSET_S} s), en {at + lag / RATE:.2f} s")
    if gain_v <= 0 or gain_m <= 0:
        return found + [f"la mezcla: no se puede separar la voz de la música (ganancias {gain_v:.2f} y {gain_m:.2f}), en {first:.2f} s"], measures

    reference = sum(energy(aligned[i:j]) for i, j in talking) * gain_m ** 2 / sum(j - i for i, j in talking)
    left = leftovers(mix, said, aligned, reference)
    measures["sobra_db"] = round(max(db for _, db in left), 1)
    foreign = [at for at, db in left if db > FOREIGN_DB]
    if foreign:
        found.append(f"la mezcla: lleva algo que no es ni la voz ni la música ({len(foreign) * WINDOW / RATE:g} s en total), en {foreign[0]:.2f} s")

    lag_s = music_lag / RATE
    in_music = [(max(0.0, a - lag_s), max(0.0, b - lag_s)) for a, b in spans]
    voice_lu = loudness(voice, [(voice_from + a, voice_from + b) for a, b in spans]) + 20 * math.log10(gain_v)
    music_lu = loudness(music, in_music) + 20 * math.log10(gain_m)
    distance = voice_lu - music_lu
    measures.update({"distancia_lu": round(distance, 2), "tramos_con_voz_s": [[round(a, 2), round(b, 2)] for a, b in spans]})
    targets = [asked_lu] + ([] if accepted_lu is None else [accepted_lu])
    low, high = min(targets) - LESS, max(targets) + MORE
    if not low <= round(distance, 1) <= high:
        asked = f"{asked_lu:g}" + ("" if accepted_lu is None else f", con {accepted_lu:g} aceptado")
        found.append(f"la distancia con la voz: mientras se habla, la música queda {distance:.1f} LU bajo la voz y se pedían {asked} "
                     f"(se admite de {low:g} a {high:g}), en {first:.2f} s")
    return found, measures


# --- La imagen ------------------------------------------------------------------------------------------------------------------------------------

def packets(path):
    """La huella de los paquetes de vídeo, sin descodificar."""
    return run("ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-map", "0:v:0", "-c", "copy", "-f", "streamhash", "-hash", "sha256", "-").stdout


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
    across, down = (float(v) for v in this.get("sample_aspect_ratio", "1:1").replace("0:1", "1:1").split(":"))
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


def differences(video, draft, skip, folder):
    """Por cada fotograma común, (parecido SSIM, mayor diferencia de un trozo), saltando los `skip` primeros del borrador."""
    ssim, tiles = folder / "ssim.txt", folder / "trozos.txt"
    same = f"settb=1/1000,setpts=N,scale={WIDTH}:-2:flags=area,format=yuv420p,split"
    graph = (f"[0:v:0]{same}[a][c];[1:v:0]trim=start_frame={skip},{same}[b][d];[a][b]ssim=stats_file={ssim}:shortest=1[x];"
             f"[c][d]blend=all_mode=difference:shortest=1,scale={TILES}:flags=area,signalstats,metadata=print:file={tiles}[y]")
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
    if not found and not skip and mine["turn"] == theirs["turn"] and packets(video) == packets(draft):
        return [], {**measures, "intacta": True}
    with tempfile.TemporaryDirectory() as folder:
        frames = differences(video, draft, skip, Path(folder))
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
    if measures["sha256"] != sha256.lower():
        return [f"el borrador: ha cambiado desde que se hizo la pieza (ahora {measures['sha256'][:12]}, entonces {sha256[:12]}), en 0.00 s"], measures
    return [], measures
