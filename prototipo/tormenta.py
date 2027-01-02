#!/usr/bin/env python3
"""La tormenta de arena de la apertura de Tarkor (P-hfva98, GVMG-94): una pista de viento de 36,6 s que abre la escena y luego deja sitio a la voz.

  python3 tormenta.py comprobar [--audio <carpeta>]
  python3 tormenta.py hacer --salida <carpeta> [--base <carpeta>] [--audio <carpeta>] [--rehacer]

No es una entrega: la juzga la persona en la Escucha. En `--salida`, fuera del repo: `tormenta.wav`, `tormenta-por-fotograma.json` (la fuerza de 0 a 1 en cada
fotograma, como la de `gorhorn.py`), `medidas.json` y `fuentes.json`. Solo una grabación de viento sin silbidos, con su huella comprobada: la persona rechazó el
ulular («parecen gaviotas») y la arena que corre (P-1qyg5z), así que falla si `tonos.py` encuentra un tono o si algo suena a roce. Sin limitador. Los segundos
salen de `apertura_tiempos.py`; la dirección, de `docs/tasks/P-hfva98.md`.
"""
import argparse
import json
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))     # dentro de la imagen se corre con -I
import apertura_tiempos as tiempos  # noqa: E402
import arreglos  # noqa: E402
import eco  # noqa: E402
import gorhorn  # noqa: E402
import procedencia  # noqa: E402
import sonido  # noqa: E402
import tonos  # noqa: E402
import tribu  # noqa: E402

RATE, FPS = sonido.RATE, gorhorn.FPS
SIZE = round(tiempos.SECONDS * RATE)
WIND = ("soplido-grave",)            # lo único que puede sonar aquí: `viento-ulula` y `soplido-silbido` silban
FILES = ("tormenta.wav", "tormenta-por-fotograma.json", "medidas.json", "fuentes.json")

STORM_LUFS = -15.0                   # la entrada, hasta la primera frase; el pico manda si no cabe
IN_S, OUT_S, EDGE_S = 0.005, 0.12, 0.5                           # entrada y salida de la pista, y el cruce de lo cercano con lo lejano
UNIT = 0.1                           # el RMS al que se iguala cada capa antes de sus dB
STEADY, STEADY_S = 0.5, 0.6          # cuánto se empareja la fuerza de la grabación, para que mande `LEVELS` sin quitarle el azar
YIELD_S, BREATH_S, SHORT_S = 0.35, 0.4, 0.75       # lo que tarda en ceder antes de una frase y en respirar después; en una pausa más corta no respira
FLATNESS = 0.1                       # la ráfaga de arena rechazada medía 0,53; los soplidos aprobados, menos de 0,01
CALM_DROP_DB = 12.0                  # lo que baja en `CALM` frente a la frase en la que cae
VOICE_DROP_DB, MORE_IN_VOICE_DB = 20.0, 4.0        # de la entrada a cada frase: entre 200 Hz y 4 kHz, y cuánto más que en el grave
OFF_S, NEIGHBOUR_S = 0.12, 1.0       # lo que puede apartarse el máximo medido del escrito, y a qué distancia de la racha una frase es su vecina

# Bandas: (paso alto, paso bajo) y cuánto les toca de cada racha. La racha abre el filtro: lo agudo sube más que lo grave.
PARTS = {"grave": (28, 200, 0.6), "cuerpo": (200, 900, 1.0), "alta": (900, 5000, 1.5)}
# Capas: segundo de la grabación, entra, acaba, y dB de cada banda. `doble`: una octava abajo, a media velocidad. `cambia`: los canales al revés.
CHILD, END = tiempos.IMAGES["nino"], tiempos.SECONDS
BEDS = {
    "cerca-1": {"desde": 205.4, "entra": 0.0, "acaba": CHILD + EDGE_S, "db": {"grave": 0, "cuerpo": 0, "alta": -8}},
    "cerca-2": {"desde": 4.4, "entra": 0.0, "acaba": CHILD + EDGE_S, "db": {"cuerpo": -1, "alta": -9}, "cambia": True},
    "cerca-doble": {"desde": 8.2, "entra": 0.0, "acaba": CHILD + EDGE_S, "db": {"grave": 2}, "doble": True},
    "lejos-1": {"desde": 148.0, "entra": CHILD, "acaba": END, "db": {"grave": 0, "cuerpo": 0, "alta": -8}},
    "lejos-2": {"desde": 107.0, "entra": CHILD, "acaba": END, "db": {"cuerpo": -1, "alta": -9}, "cambia": True},
    "lejos-doble": {"desde": 122.0, "entra": CHILD, "acaba": END, "db": {"grave": 2}, "doble": True},
}
# Lo que baja cada banda (dB: grave, cuerpo, alta) frente a la entrada, según el tramo: (desde, hasta, en una frase, en una pausa).
LEVELS = (
    (0.0, tiempos.VOICE[1][1], (-13, -23, -26), (-11, -18, -22)),
    (tiempos.VOICE[1][1], CHILD, None, (-8, -12, -15)),
    (CHILD, tiempos.VOICE_STOPS, (-20, -30, -37), (-18, -26, -33)),
    (tiempos.IMAGES["hoy"], tiempos.VOICE[4][1], (-21, -31, -38), (-19, -27, -34)),
)
CALM_DB, FALLING_DB, THREAD_DB, LAST_DB = (-30, -42, -48), (-25, -32, -40), (-36, -42, -50), (-25, -33, -41)
# Rachas: segundo del máximo, subida, caída y dB. Caen en las pausas, desiguales como ellas; ninguna sobre una frase, y cada una con dB de sobra para sonar más que sus vecinas.
GUSTS = {
    "entrada": {"maximo": 0.6, "subida": 0.6, "caida": 0.9, "db": 3},
    "pausa-1": {"maximo": 2.95, "subida": 0.4, "caida": 0.45, "db": 6},
    "vuelta": {"maximo": 5.95, "subida": 0.6, "caida": 0.95, "db": 5},
    "pausa-2": {"maximo": 10.25, "subida": 0.35, "caida": 0.35, "db": 3},
    "caida": {"maximo": 13.95, "subida": 0.4, "caida": 1.3, "db": 4},
    "pausa-3": {"maximo": 23.2, "subida": 0.4, "caida": 0.55, "db": 3.5},
    "pausa-4": {"maximo": 28.45, "subida": 0.4, "caida": 0.5, "db": 3},
    "pausa-5": {"maximo": 31.7, "subida": 0.45, "caida": 0.35, "db": 6},
}
# Las diez frases; la segunda, hasta que afloja para la calma, que se mide aparte.
SPOKEN = {f"frase-{number}": (start, tiempos.CALM[0] - YIELD_S if start < tiempos.CALM[0] < end else end)
          for number, (start, end) in enumerate(tiempos.PHRASES, 1)}
# Lo que se mide: los tramos de la dirección.
STRETCHES = {"entrada": (0.0, tiempos.VOICE[1][0] - YIELD_S), **SPOKEN, "calma": tiempos.CALM,
             "pausa-1": (tiempos.PHRASES[0][1] + BREATH_S / 2, tiempos.PHRASES[1][0] - YIELD_S), "vuelta": (tiempos.VOICE[1][1] + 0.2, CHILD - YIELD_S),
             "lejos": (CHILD, tiempos.VOICE_STOPS), "caida": (tiempos.VOICE_STOPS, tiempos.SCREAM[0]), "hilo": (tiempos.SCREAM[0] + 0.1, tiempos.ECHO_END),
             "suave": (tiempos.IMAGES["hoy"], tiempos.VOICE[4][1]), "final": (tiempos.VOICE[4][1] + 0.2, END - OUT_S)}
MASKING = {"grave": (20, 200), "voz": (200, 4000)}               # donde la voz se tapa, y donde no


def phrase_at(second):
    """La frase que suena en ese segundo, o None."""
    return next((p for p in tiempos.PHRASES if p[0] <= second <= p[1]), None)


def check_maxima(maxima):
    """Ninguna racha tiene su máximo sobre una frase ni lejos de donde está escrito; `maxima` es {racha: segundo}."""
    for name, second in maxima.items():
        if phrase_at(second):
            raise ValueError(f"la racha «{name}» tiene su máximo en {second:.2f} s, sobre la frase de {phrase_at(second)[0]:.2f} s")
        if abs(second - GUSTS[name]["maximo"]) > OFF_S + 1e-9:
            raise ValueError(f"la racha «{name}» tiene su máximo en {second:.2f} s y está escrito en {GUSTS[name]['maximo']:.2f} s")


def check_plan():
    """Lo que se puede comprobar de lo escrito, sin las grabaciones."""
    sources = {source for source, *_ in cuts().values()}
    if not sources <= set(WIND):
        raise ValueError(f"solo viento sin silbidos: sobra {', '.join(sorted(sources - set(WIND)))}")
    for name, spec in GUSTS.items():
        if spec["maximo"] - spec["subida"] < 0 or spec["maximo"] + spec["caida"] > END + 1e-9:
            raise ValueError(f"la racha «{name}» se sale de la apertura")
    check_maxima({name: spec["maximo"] for name, spec in GUSTS.items()})


def cuts():
    """{capa: (fuente, desde, hasta)} de lo que se lee de las grabaciones, sin contar `PRE_S`."""
    return {name: (spec.get("fuente", WIND[0]), spec["desde"], spec["desde"] + (spec["acaba"] - spec["entra"]) / (2 if spec.get("doble") else 1))
            for name, spec in BEDS.items()}


def points():
    """La curva de `LEVELS`, en [(segundo, (grave, cuerpo, alta))]: cede justo antes de cada frase y respira en las pausas que dan tiempo."""
    found = [(0.0, (0, 0, 0))]
    for start, end, spoken, pause in LEVELS:
        if start:
            found += [(start + 0.15, pause)] if spoken is None else []
        phrases = [p for p in tiempos.PHRASES if spoken and start <= p[0] < end]
        for (first, last), after in zip(phrases, [p[0] for p in phrases[1:]] + [end]):
            if first != tiempos.IMAGES["hoy"]:                   # ahí no cede: vuelve del hilo, subiendo sin salto
                found.append((first - YIELD_S, found[-1][1]))
            found.append((first, spoken))
            if first < tiempos.CALM[0] < last:
                found += [(tiempos.CALM[0] - YIELD_S, spoken), (tiempos.CALM[0], CALM_DB), (tiempos.CALM[1], CALM_DB)]
            else:
                found += [(last, spoken)] + ([(last + BREATH_S, pause)] if after - last > SHORT_S else [])
    found += [(tiempos.VOICE_STOPS + 0.1, LEVELS[2][3]), (tiempos.FALL[1], FALLING_DB), (tiempos.SCREAM[0], THREAD_DB), (tiempos.ECHO_END - 0.2, THREAD_DB),
              (tiempos.VOICE[4][1] + 0.1, LAST_DB), (END, LAST_DB)]
    return sorted(found, key=lambda point: point[0])


# --- Señal (numpy y scipy) -------------------------------------------------------------------------------------------------------------------

def levels(size=None):
    """{banda: ganancia de cada muestra}: la curva, con las rachas encima."""
    import numpy as np
    from scipy.ndimage import uniform_filter1d
    size = size or SIZE
    step = 48                                                    # un punto por milisegundo basta
    at = np.arange(size // step + 2) * step / RATE
    swell = np.zeros(len(at))
    for spec in GUSTS.values():
        rise, fall = (at - spec["maximo"]) / spec["subida"], (at - spec["maximo"]) / spec["caida"]
        swell += spec["db"] * np.cos(np.pi / 2 * np.clip(np.where(rise < 0, rise, fall), -1, 1)) ** 2
    seconds, decibels = zip(*points())
    found = {}
    for index, (part, (_, _, share)) in enumerate(PARTS.items()):
        curve = uniform_filter1d(np.interp(at, seconds, [d[index] for d in decibels]), 80, mode="nearest") + share * swell
        found[part] = np.interp(np.arange(size) / RATE, at, 10 ** (curve / 20))[:, None]
    return found


def steady(x):
    """`x` con la fuerza a medio emparejar y el RMS en `UNIT`: siguen las subidas de la grabación, más cortas."""
    import numpy as np
    from scipy.ndimage import uniform_filter1d
    power = uniform_filter1d((x ** 2).mean(1), round(STEADY_S * RATE), mode="nearest")
    x = x / np.sqrt(np.maximum(power, power.max() * 1e-4))[:, None] ** STEADY
    return x * (UNIT / np.sqrt(np.mean(x ** 2)))


def bed(name, x, spec=None):
    """{banda: señal} de una capa; `x` empieza `PRE_S` antes de su tramo. `spec`: una capa que no es de `BEDS`, con sus mismas claves."""
    from scipy.signal import butter, resample_poly, sosfilt
    spec = spec or BEDS[name]
    pre, size = round(gorhorn.PRE_S * RATE), round((spec["acaba"] - spec["entra"]) * RATE)
    if spec.get("doble"):
        x, pre = resample_poly(x, 2, 1, axis=0), 2 * pre
    x = gorhorn.narrow_below(x, 150)
    x = x[:, ::-1] if spec.get("cambia") else x
    found = {}
    for part, decibels in spec["db"].items():
        high, low, _ = PARTS[part]
        y = x
        for hz, way in ((high, "high"), (low, "low")):
            y = sosfilt(butter(4, hz, way, fs=RATE, output="sos"), y, axis=0)
        y = steady(y[pre:pre + size]) * 10 ** (decibels / 20)
        found[part] = gorhorn.faded(y, EDGE_S if spec["entra"] else IN_S, IN_S if spec["acaba"] == END else EDGE_S)
    return found


def storm(cut):
    """(la pista entera en coma flotante, {racha: segundo de su máximo medido}); `cut(capa)` da cada recorte de `cuts()`."""
    import numpy as np
    bands = {part: np.zeros((SIZE, 2)) for part in PARTS}
    for name, spec in BEDS.items():
        at = round(spec["entra"] * RATE)
        for part, x in bed(name, cut(name)).items():
            bands[part][at:at + len(x)] += x[:SIZE - at]
    gains = levels()
    x = gorhorn.faded(sum(bands[part] * gains[part] for part in PARTS), IN_S, OUT_S)
    return x, maxima_of(x)


def strength(x, seconds):
    """La fuerza (RMS) en una ventana de `gorhorn.ENVELOPE_S` centrada en cada segundo."""
    import numpy as np
    power = np.concatenate([[0.0], np.cumsum((x ** 2).mean(1))])
    half, at = round(gorhorn.ENVELOPE_S * RATE / 2), np.round(np.asarray(seconds) * RATE).astype(int)
    first, last = np.clip(at - half, 0, len(x)), np.clip(at + half, 0, len(x))
    return np.sqrt(np.maximum(power[last] - power[first], 0) / np.maximum(last - first, 1))


def around(name):
    """(desde, hasta) donde una racha tiene que ser lo más fuerte: ella y sus frases vecinas enteras, menos la media ventana que ya coge la pausa de al lado."""
    spec, half = GUSTS[name], gorhorn.ENVELOPE_S / 2
    start, end = spec["maximo"] - spec["subida"], spec["maximo"] + spec["caida"]
    before = [p[0] + half for p in tiempos.PHRASES if 0 <= start - p[1] < NEIGHBOUR_S]
    after = [p[1] - half for p in tiempos.PHRASES if 0 <= p[0] - end < NEIGHBOUR_S]
    return max(before, default=start), min(after, default=end)


def maxima_of(x):
    """{racha: segundo de más fuerza entre ella y sus frases vecinas}: si una frase suena más que su pausa, el máximo cae en la frase."""
    import numpy as np
    found = {}
    for name in GUSTS:
        seconds = np.arange(*around(name), 0.01)
        found[name] = round(float(seconds[np.argmax(strength(x, seconds))]), 2)
    return found


def frame_curve(x, maxima):
    """Lo que se le da a vídeo, con las claves de `viento-por-fotograma.json` de `gorhorn.py`: la fuerza de cada fotograma y los segundos de cada racha."""
    force = strength(x, [i / FPS for i in range(round(tiempos.SECONDS * FPS))])
    times = [{"nombre": name, "inicio": round(spec["maximo"] - spec["subida"], 2), "maximo": maxima[name], "final": round(spec["maximo"] + spec["caida"], 2)}
             for name, spec in GUSTS.items()]
    return {"fps": FPS, "fuerza": [round(float(v), 3) for v in force / force.max()], "soplidos": times}


def flatness(x):
    """Planitud espectral entre 100 y 8000 Hz: 1 sería ruido blanco, lo que suena a arena que corre."""
    import numpy as np
    from scipy.signal import welch
    freqs, power = welch(x, RATE, nperseg=4096, axis=0)
    power = power.sum(1)[(freqs >= 100) & (freqs < 8000)] + 1e-30
    return float(np.exp(np.mean(np.log(power))) / np.mean(power))


def masking(x):
    """El nivel (dB) por debajo de 200 Hz y donde la voz se tapa."""
    import numpy as np
    power = (np.abs(np.fft.rfft(x, axis=0)) ** 2).sum(1) / len(x) ** 2
    freqs = np.fft.rfftfreq(len(x), 1 / RATE)
    return {name: round(float(10 * np.log10(power[(freqs >= a) & (freqs < b)].sum() + 1e-15)), 1) for name, (a, b) in MASKING.items()}


def inside(work):
    """Dentro de la imagen: la pista sin nivelar y lo que solo se puede medir con numpy."""
    import numpy as np
    from scipy.io import wavfile
    work = Path(work)
    def cut(name):
        return wavfile.read(work / f"corte-{name}.wav")[1].astype(np.float64)

    x, maxima = storm(cut)
    wavfile.write(work / "tormenta.f64.wav", RATE, x)
    parts = {name: x[round(start * RATE):round(end * RATE)] for name, (start, end) in STRETCHES.items()}
    # El roce se mide en la grabación, antes del filtro: tras un paso bajo, hasta el ruido blanco parece un soplido.
    raw = {name: round(flatness(cut(name)), 4) for name in cuts()}
    stretches = {name: {**gorhorn.measure(part), "nivel": masking(part)} for name, part in parts.items()}
    report = {"maximos": maxima, "recortes": raw, "tramos": stretches, "tonos": tonos.summary(tonos.find(x, RATE)), "curva": frame_curve(x, maxima)}
    (work / "medidas.json").write_text(json.dumps(report, ensure_ascii=False))


# --- En el anfitrión -------------------------------------------------------------------------------------------------------------------------

def check_folder(out, redo=False):
    sonido.check_outside_repo(out)
    out = Path(out).resolve()
    old = tribu.old_copy(out)
    if old.exists():
        raise SystemExit(f"quedó una copia de un intento anterior en {old}: mírala antes de seguir")
    if not out.exists():
        return
    if not out.is_dir():
        raise SystemExit(f"{out} existe y no es una carpeta")
    there = {str(p.relative_to(out)): p for p in out.rglob("*")}
    foreign = sorted(name for name, path in there.items() if name not in FILES or not path.is_file())      # una carpeta con nombre de salida tampoco es nuestra
    if foreign:
        raise SystemExit(f"en {out} hay cosas que no son de tormenta.py ({', '.join(foreign)}): no se toca, elige otra en --salida")
    if there and not redo:
        raise SystemExit(f"en {out} ya hay una tormenta: para sustituirla, --rehacer")


def loudness_between(wav, start, end, work):
    piece = work / "tramo.wav"
    arreglos.ffmpeg("-i", wav, "-af", f"atrim=start_sample={round(start * RATE)}:end_sample={round(end * RATE)}", "-c:a", "pcm_f32le", piece)
    return sonido.loudness(piece)["lufs"]


def check_report(report):
    """Falla si lo medido no cumple la dirección; devuelve {medida: dB}. No necesita el audio."""
    try:
        check_maxima(report["maximos"])
    except ValueError as error:
        raise SystemExit(str(error)) from None
    rough = [name for name, value in report["recortes"].items() if value > FLATNESS]
    if rough:
        raise SystemExit(f"suena a roce (planitud de más de {FLATNESS} en la grabación, antes del filtro): {', '.join(rough)}")
    if report["tonos"]["cuantos"]:
        raise SystemExit(f"silba, {report['tonos']['cuantos']} tonos:\n- " + "\n- ".join(map(tonos.line, report["tonos"]["peores"])))
    level = {name: part["nivel"] for name, part in report["tramos"].items()}
    drops = {"calma": round(level["frase-2"]["voz"] - level["calma"]["voz"], 1)}
    if drops["calma"] < CALM_DROP_DB:
        raise SystemExit(f"la calma baja {drops['calma']} dB y tienen que ser {CALM_DROP_DB:g} o más")
    for name in SPOKEN:
        low, voice = (level["entrada"][band] - level[name][band] for band in MASKING)
        drops[name] = {"grave": round(low, 1), "voz": round(voice, 1)}
        if voice < VOICE_DROP_DB or voice - low < MORE_IN_VOICE_DB:
            raise SystemExit(f"no cede en la {name}: baja {voice:.1f} dB donde está la voz y {low:.1f} en el grave")
    return drops


def write_storm(raw, wav, work):
    """Escribe la pista nivelada y devuelve (ganancia, sonoridad, muestras); falla si no cumple el contrato o tiene un corte."""
    gain = min(STORM_LUFS - loudness_between(raw, *STRETCHES["entrada"], work), sonido.PEAK - 0.2 - sonido.loudness(raw)["pico"])
    gorhorn.write24(raw, wav, gain)
    final, frames = sonido.loudness(wav), len(eco.read_pcm(wav)) // 6
    if frames != SIZE or final["pico"] > sonido.PEAK:
        raise SystemExit(f"tormenta: {frames} muestras y {final['pico']} dBTP; tienen que ser {SIZE} y {sonido.PEAK} o menos")
    gorhorn.clean(wav, "corte")
    return gain, final, frames


def fill(work, new, catalogue):
    """Escribe en `new` la pista nivelada, su curva y sus fichas, con lo que dejó el contenedor en `work`; falla si algo no cumple la dirección."""
    wav, report = new / "tormenta.wav", json.loads((work / "medidas.json").read_text())
    drops = check_report(report)
    gain, final, frames = write_storm(work / "tormenta.f64.wav", wav, work)
    stretches = {name: {"segundos": [round(start, 2), round(end, 2)], "lufs": loudness_between(wav, start, end, work), **report["tramos"][name],
                        "nivel": {band: round(value + gain, 1) for band, value in report["tramos"][name]["nivel"].items()}}
                 for name, (start, end) in STRETCHES.items()}
    used = {source for source, *_ in cuts().values()}
    sources = [s for s in catalogue["fuentes"] if s in used]
    delivery = {"piezas": {"tormenta": {"sha256": procedencia.file_hash(wav), "fuentes": sources, "composicion": procedencia.OWN}},
                "creditos": procedencia.credits(used, catalogue),
                "licencias": {s: {k: catalogue["fuentes"][s][k] for k in ("nombre", "autor", "licencia", "url")} for s in sources}}
    found, _ = procedencia.delivery_problems(delivery, catalogue)
    if found:
        raise SystemExit("procedencia:\n- " + "\n- ".join(found))
    card = {"limitador": "no hay", "ganancia_db": round(gain, 2), "muestras": frames, **final, "tonos": report["tonos"], "bajadas_db": drops, "tramos": stretches,
            "maximos_de_las_rachas": report["maximos"], "planitud_de_los_recortes": report["recortes"]}
    for name, content in (("tormenta-por-fotograma.json", report["curva"]), ("medidas.json", card), ("fuentes.json", delivery)):
        (new / name).write_text(json.dumps(content, ensure_ascii=False, indent=None if "fotograma" in name else 1) + "\n")
    return card


def recordings(audio, catalogue):
    """({fuente: ruta}, fallos) de las grabaciones de `cuts()`, comprobando que cada una es la del catálogo."""
    found, problems = {}, []
    for source in sorted({source for source, *_ in cuts().values()}):
        entry = catalogue["fuentes"].get(source)
        path = Path(audio) / entry["archivo"] if entry else None
        if entry is None:
            problems.append(f"«{source}» no está en el catálogo")
        elif not path.is_file() or procedencia.file_hash(path) != entry["sha256"]:
            problems.append(f"{path}: falta o no es la grabación del catálogo")
        else:
            found[source] = path
    return found, problems


def check_base(base):
    """En `--base` van los temporales, que son audio: tampoco puede estar en el repo."""
    try:
        sonido.check_outside_repo(base)
    except SystemExit as error:
        raise SystemExit(str(error).replace("--salida", "--base")) from None


def make(base, out, redo=False, audio=procedencia.BASE, catalogue=None):
    check_plan()
    check_folder(out, redo)
    check_base(base)
    catalogue = catalogue or procedencia.load()
    paths, problems = recordings(audio, catalogue)
    if problems:
        raise SystemExit("No se puede tocar; las grabaciones, de las url de prototipo/fuentes.json:\n- " + "\n- ".join(problems))
    base, out, pre = Path(base).resolve(), Path(out).resolve(), gorhorn.PRE_S
    (base / "trabajo").mkdir(parents=True, exist_ok=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    work, new = Path(tempfile.mkdtemp(dir=base / "trabajo", prefix="tormenta-")), Path(tempfile.mkdtemp(dir=out.parent, prefix=".nueva-"))
    try:
        for name, (source, start, end) in cuts().items():
            arreglos.ffmpeg("-ss", start - pre, "-i", paths[source], "-af", f"atrim=end_sample={math.ceil((end - start + pre) * RATE)}",
                            "-ac", 2, "-ar", RATE, "-c:a", "pcm_f32le", work / f"corte-{name}.wav")
        subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{work}:{work}", "-v", f"{Path(__file__).resolve().parent}:/p:ro",
                        sonido.IMAGE, "python3", "-I", "/p/tormenta.py", "dentro", "--trabajo", str(work)], check=True)
        card = fill(work, new, catalogue)
        new.chmod(0o755)
        check_folder(out, redo)        # otra vez: en lo que dura el render puede haber llegado algo ajeno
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
    parser.add_argument("--audio", default=str(procedencia.BASE), help="la carpeta de las grabaciones")
    parser.add_argument("--trabajo")
    parser.add_argument("--rehacer", action="store_true", help="sustituye lo que ya haya en --salida")
    args = parser.parse_args(argv)
    if args.orden == "dentro":
        inside(args.trabajo)
        return 0
    if args.orden == "comprobar":
        check_plan()
        found = recordings(args.audio, procedencia.load())[1]
        print("\n".join(found) or "Está todo: el plan y las grabaciones.")
        return 1 if found else 0
    if not args.salida:
        parser.error("hacer necesita --salida")
    print(json.dumps(make(args.base, args.salida, args.rehacer, args.audio), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
