#!/usr/bin/env python3
"""El agua de la intro de cine del faro (P-nza5wd, GVMG-92), sin música: mar en calma, las nueve letras que salen del agua y la ola.

  python3 intro_agua.py comprobar [--audio <carpeta>]
  python3 intro_agua.py hacer --salida <carpeta> [--audio <carpeta>] [--rehacer]

En `--salida`, fuera del repo, `pistas/`: `mar.wav`, `letras.wav`, `ola.wav`, su suma `agua.wav` (estéreo, 48 kHz y 24 bits, los 539 fotogramas a 24 fps
del vídeo), `medidas.json` (con el segundo medido de cada rotura), `fuentes.json` y `licencia.txt`. Las grabaciones, de `fuentes.json`, con su huella
comprobada; la señal (numpy y scipy) corre en la imagen del taller. Sin limitador y sin nada sintetizado. Dirección: `docs/tasks/P-nza5wd.md`.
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
import efectos  # noqa: E402
import gorhorn  # noqa: E402
import procedencia  # noqa: E402
import sonido  # noqa: E402
import tribu  # noqa: E402

RATE = sonido.RATE
FRAMES, FPS = 539, 24                # el vídeo aprobado
SIZE = FRAMES * RATE // FPS
SECONDS = SIZE / RATE
CEILING_DBTP = -1.0
CALM = (0.5, 3.0)                    # el mar en calma con el que se comparan las letras
CALM_DB = -38.0                      # su RMS en dBFS
MARK_S = 0.020                       # lo que puede apartarse de su marca el máximo de una rotura
SEEK_S = 0.15                        # dónde se busca ese máximo alrededor de la marca
RISE_DB = 6.0                        # lo que tiene que subir sobre lo de justo antes: un máximo hay siempre, aunque no rompa nada
WHAT = "agua de la intro del faro (P-nza5wd)"     # lo que dice `medidas.json`: así se reconoce una carpeta de esta orden
OVER_SEA_DB = (10.0, 14.0)
BIG = ("G", "I")

# La tabla de la ficha: (letra, marca en s, sitio en pantalla de 0 a 1, dB sobre el mar en calma, toma de la rotura (fuente, desde, hasta), lo que dura la cascada).
LETTERS = (
    ("G", 7.81, 0.43, 13.0, ("roca-al-agua", 10.65, 12.15), 1.5),
    ("A", 8.37, 0.49, 11.4, ("roca-salpica", 0.0, 1.5), 1.2),
    ("L", 8.93, 0.53, 11.0, ("roca-al-agua", 0.0, 1.5), 1.3),
    ("I", 9.68, 0.56, 12.5, ("roca-al-agua", 7.75, 9.25), 1.5),
    ("V", 10.03, 0.59, 11.8, ("chapuzon", 0.0, 1.5), 1.0),
    ("E", 10.57, 0.65, 11.2, ("roca-al-agua", 2.55, 4.05), 1.1),
    ("L", 11.11, 0.67, 11.1, ("piedra-al-agua", 0.0, 1.2), 1.2),
    ("O", 11.63, 0.72, 12.0, ("roca-al-agua", 4.95, 6.45), 1.4),
    ("P", 12.13, 0.75, 11.4, ("zambullida", 0.2, 1.7), 1.5),
)
# Cada letra lee su burbujeo, su cascada y su goteo de un sitio distinto.
BUBBLES = ("burbujas-paja", 2.0, 4.4, 1.0)            # (fuente, primer segundo, paso entre letras, lo que se lee)
FALL = ("cascada-agua", 5.0, 7.0, 1.6)
DRIPS = ("goteo-piedra", 17.0, 4.0, 1.3)
BUBBLES_LEAD_S = 0.45                # el burbujeo crece desde aquí antes de la marca
# Tramos largos: (fuente, desde, hasta).
LONG = {"mar": ("mar-rocas", 84.5, 107.5), "casco": ("casco-orilla", 24.0, 28.0), "ola-grave": ("ola-bajo-agua", 8.0, 16.0),
        "cresta": ("ola-rompe", 23.3, 28.3), "espuma": ("espuma-ola", 10.0, 16.0)}
# Las curvas: (segundo, dB). Entre puntos, en línea recta en dB; −90 es silencio.
SEA = ((0, 0), (3.3, 0), (3.65, -20), (4.0, -20), (4.6, -9), (6.0, 0), (15.0, 0), (18.0, 1), (20.0, -4), (20.6, -10), (SECONDS, -30))
OPEN = ((0, 1), (3.3, 1), (3.65, 0), (4.0, 0), (6.0, 1), (SECONDS, 1))        # 0: velado (paso bajo); 1: abierto
HULL = ((0, 0), (3.2, 0), (3.6, -90), (SECONDS, -90))
WAVE_LOW = ((0, -90), (14.49, -90), (14.5, -30), (15.0, -11), (16.0, -7), (17.0, -3.5), (18.0, -1), (19.0, 0), (20.0, 0), (20.6, -3), (21.5, -11), (SECONDS, -40))
CREST = ((0, -90), (17.99, -90), (18.0, -20), (19.0, -4), (20.5, 0), (21.3, -9), (SECONDS, -40))
FOAM = ((0, -90), (18.9, -90), (19.0, -20), (20.0, 0), (20.6, -1), (21.6, -8), (SECONDS, -30))
CREST_AT, FOAM_AT = 19.4, 20.1       # dónde cae el máximo de cada rompiente
WAVE_DB = {"ola-grave": -23.0, "cresta": -21.0, "espuma": -24.0}           # RMS de los 50 ms más fuertes de cada capa, antes de su curva
FADE_OUT_S = 1.6
EVEN_FROM = (14.0, 15.0)             # desde aquí el mar se sostiene parejo: sus olas propias no hacen bajones bajo la que crece
CLIMB = (15.0, 19.5)                 # dónde `agua` solo puede crecer, medida en ventanas de medio segundo
CLIMB_DROP_DB, CLIMB_DB = 2.0, 8.0   # lo más que puede caer bajo lo ya alcanzado, y lo menos que tiene que subir en total
EVENT_DB = 8.0                       # un suceso con tono sobresale esto de sus frecuencias vecinas y de su antes y después
STEMS = ("mar", "letras", "ola", "agua")


def cuts():
    """{recorte: (fuente, desde, hasta)} de todo lo que se lee de las grabaciones."""
    found = dict(LONG)
    for i, (_, _, _, _, splash, fall) in enumerate(LETTERS):
        found[f"rotura-{i}"] = splash
        for key, (source, first, step, length) in (("burbujeo", BUBBLES), ("cascada", FALL), ("goteo", DRIPS)):
            found[f"{key}-{i}"] = (source, first + i * step, first + i * step + max(length, fall if key == "cascada" else 0))
    return found


# --- Señal (numpy y scipy) -------------------------------------------------------------------------------------------------------------------

def curve(points, size=None):
    """La ganancia muestra a muestra de una curva de (segundo, dB)."""
    import numpy as np
    size = SIZE if size is None else size
    at, db = zip(*points)
    got = 10 ** (np.interp(np.arange(size) / RATE, at, db) / 20)
    got[got <= 10 ** (-89.9 / 20)] = 0.0
    return got


def envelope(x, window_s):
    """El RMS de `x` en una ventana centrada en cada muestra."""
    import numpy as np
    from scipy.ndimage import uniform_filter1d
    return np.sqrt(np.maximum(uniform_filter1d((x ** 2).mean(1), round(window_s * RATE), mode="constant"), 0.0))


def even(x, window_s=1.0):
    """`x` con su envolvente lenta llevada a la mediana (como mucho ±12 dB): lo que crezca encima ya no tropieza con sus olas."""
    import numpy as np
    power = envelope(x, window_s)
    gain = np.clip(np.median(power) / (power + 1e-12), 0.25, 4.0)
    return x * gain[:, None]


def level(x, window_s=0.05):
    """El RMS de los `window_s` más fuertes."""
    return float(envelope(x, window_s).max())


def peak_at(x, around=None, seek=SEEK_S):
    """El segundo del máximo de la envolvente de 20 ms; con `around`, solo entre `around - seek` y `around + seek`."""
    import numpy as np
    power = envelope(x, 0.02)
    first, last = (0, len(x)) if around is None else (max(round((around - seek) * RATE), 0), round((around + seek) * RATE))
    return (first + int(np.argmax(power[first:last]))) / RATE


def rise(x, second):
    """Los dB que sube la envolvente de 20 ms en `second` sobre lo más bajo de los 200 ms anteriores (hasta 40 ms antes)."""
    import numpy as np
    power = envelope(x, 0.02)
    top = round(second * RATE)
    before = power[max(top - round(0.2 * RATE), 0):max(top - round(0.04 * RATE), 1)]
    return float(20 * np.log10((power[top] + 1e-12) / (before.min() + 1e-12)))


def placed(x, at, size=None):
    """`x` sobre silencio, con su muestra 0 en el segundo `at`; lo que se sale se corta."""
    import numpy as np
    size = SIZE if size is None else size
    out = np.zeros((size, 2))
    start = round(at * RATE)
    first, last = max(start, 0), min(start + len(x), size)
    out[first:last] = x[first - start:last - start]
    return out


def panned(x, where):
    """Estrecha la anchura y coloca de 0 (izquierda) a 1 (derecha) a potencia constante; los graves, en el centro."""
    import numpy as np
    middle, side = x.mean(1), (x[:, 0] - x[:, 1]) / 2 * 0.4
    left, right = np.cos(where * np.pi / 2) * np.sqrt(2), np.sin(where * np.pi / 2) * np.sqrt(2)
    return gorhorn.narrow_below(np.stack([(middle + side) * left, (middle - side) * right], 1), 200)


def slowed(x):
    """A la mitad de velocidad: una octava abajo, que es de donde sale el peso."""
    from scipy.signal import resample_poly
    return resample_poly(x, 2, 1, axis=0)


def scaled(x, db, window_s=0.05):
    """`x` con sus `window_s` más fuertes a `db` dBFS."""
    top = level(x, window_s)
    if top <= 0:
        raise ValueError("un recorte está en silencio")
    return x * (10 ** (db / 20) / top)


def splash(x, weight_db=-2.0):
    """(rotura, segundo de su máximo): el agua que salpica y, a media velocidad, su peso; sube en 120 ms y cae tras el máximo."""
    import numpy as np
    bright, heavy = gorhorn.filtered(x, 110, 9000), gorhorn.filtered(slowed(x), 75, 260)
    top, low = peak_at(bright), peak_at(heavy)
    heavy = heavy[max(round((low - top) * RATE), 0):]
    heavy = placed(heavy, max(top - low, 0.0), len(bright))
    body = bright + scaled(heavy, 20 * np.log10(level(bright)) + weight_db)
    top = peak_at(body)
    t = np.arange(len(body)) / RATE - top
    gain = np.where(t < -0.12, -90.0, np.where(t < 0, t / 0.12 * 24, np.interp(t, (0, 0.03, 0.3, 0.6, 1.0), (0, 0, -15, -30, -90))))
    return body * (10 ** (gain / 20))[:, None] * (gain > -89)[:, None], top


def letter(i, clips, target_db):
    """La pista entera de una letra, con su rotura de `target_db` dBFS en la marca."""
    import numpy as np
    name, mark, where, _, _, fall_s = LETTERS[i]
    break_, top = splash(clips[f"rotura-{i}"], 1.0 if name in BIG else -2.0)
    out = placed(scaled(break_, target_db), mark - top)
    # El burbujeo: crece hasta justo antes de la marca y lo tapa la rotura.
    bubbling = gorhorn.filtered(slowed(clips[f"burbujeo-{i}"]), 70, 600)[:round((BUBBLES_LEAD_S + 0.15) * RATE)]
    bubbling = gorhorn.faded(bubbling, BUBBLES_LEAD_S - 0.05, 0.2)
    out += placed(scaled(bubbling, target_db - 11.0), mark - BUBBLES_LEAD_S)
    falling = gorhorn.filtered(clips[f"cascada-{i}"], 280, 8000)[:round(fall_s * RATE)]
    falling = gorhorn.faded(falling, 0.12, fall_s - 0.15) * np.linspace(1.0, 0.4, len(falling))[:, None]
    out += placed(scaled(falling, target_db - 11.0), mark + 0.06)
    dripping = gorhorn.faded(gorhorn.filtered(clips[f"goteo-{i}"], 900, 9000), 0.3, 0.7)
    out += placed(scaled(dripping, target_db - 20.0), mark + 0.6)
    return panned(out, where)


def sea(clips):
    """El mar de toda la intro: velado y abierto según la tabla, y al principio el agua contra el casco."""
    import numpy as np
    x = gorhorn.filtered(clips["mar"], 45, 9000)[round(0.5 * RATE):][:SIZE]
    if len(x) < SIZE:
        raise ValueError("el recorte del mar no llega al final")
    calm = slice(round(CALM[0] * RATE), round(CALM[1] * RATE))
    x = x * (10 ** (CALM_DB / 20) / ((x[calm] ** 2).mean() ** 0.5))
    flat = np.interp(np.arange(SIZE) / RATE, EVEN_FROM, (0.0, 1.0))[:, None]
    x = x * (1 - flat) + even(x) * flat
    muffled = gorhorn.filtered(x, 45, 700)
    opening = (curve_linear(OPEN))[:, None]
    out = (muffled * (1 - opening) + x * opening) * curve(SEA)[:, None]
    hull = gorhorn.filtered(clips["casco"], 120, 5000)[:round(3.8 * RATE)]
    hull = hull * (10 ** ((CALM_DB - 3.0) / 20) / ((hull ** 2).mean() ** 0.5))
    out += placed(gorhorn.faded(hull, 0.05, 0.3), 0.0) * curve(HULL)[:, None]
    return gorhorn.faded(gorhorn.narrow_below(out, 150), 0.05, FADE_OUT_S)


def curve_linear(points):
    import numpy as np
    return np.interp(np.arange(SIZE) / RATE, *zip(*points))


def wave_(clips):
    """La ola: el grave que sube desde 15, la cresta desde 18, el rompiente y la espuma que se apaga."""
    low = gorhorn.filtered(clips["ola-grave"], 55, 500)
    low = scaled(low, WAVE_DB["ola-grave"], 0.5)
    out = placed(even(low), 14.5) * curve(WAVE_LOW)[:, None]
    for name, at, points, high, top_hz in (("cresta", CREST_AT, CREST, 80, 9000), ("espuma", FOAM_AT, FOAM, 350, 10000)):
        x = gorhorn.filtered(clips[name], high, top_hz)
        out += placed(scaled(x, WAVE_DB[name]), at - peak_at(x)) * curve(points)[:, None]
    return gorhorn.faded(gorhorn.narrow_below(out, 150), 0.01, FADE_OUT_S)


def stems(clips):
    """{pista: señal} de las cuatro, desde los recortes."""
    import numpy as np
    water = sea(clips)
    quiet = 20 * np.log10(calm_level(water))          # las letras se ponen sobre el mar que ha salido, medido como en `measures`
    letters = np.zeros((SIZE, 2))
    for i, (_, _, _, over, _, _) in enumerate(LETTERS):
        letters += letter(i, clips, quiet + over)
    letters = gorhorn.faded(letters, 0.01, 0.5)
    ola = wave_(clips)
    return {"mar": water, "letras": letters, "ola": ola, "agua": water + letters + ola}


def tones(x, over_db=14.0, frames=4):
    """[(segundo, Hz)] de los tonos sueltos entre 800 y 9000 Hz: una frecuencia `over_db` sobre lo que la rodea durante `frames` ventanas seguidas (~170 ms)."""
    import numpy as np
    from scipy.ndimage import median_filter, uniform_filter1d
    from scipy.signal import stft
    f, t, z = stft(x.mean(1), RATE, nperseg=4096, noverlap=2048)
    band = (f >= 800) & (f < 9000)
    power = uniform_filter1d(np.abs(z[band]) ** 2, 3, axis=1)
    around = median_filter(power, size=(41, 1)) + 1e-20
    heard = power.sum(0)
    hot = (power > around * 10 ** (over_db / 10)) & (heard > heard.max() * 1e-3)
    wide = hot.copy()
    wide[1:] |= hot[:-1]
    wide[:-1] |= hot[1:]
    run, found = np.zeros(len(power), int), []
    for k in range(hot.shape[1]):
        run = np.where(wide[:, k], run + 1, 0)
        for b in np.flatnonzero((run == frames) & hot[:, k]):
            second, hz = round(float(t[k]), 2), round(float(f[band][b]))
            if not found or second - found[-1][0] > 0.2:
                found.append((second, hz))
    return found


def events(x, over_db=EVENT_DB):
    """[(segundo, Hz)] de los sucesos cortos con tono entre 500 y 9000 Hz (desde unos 60 ms): un reclamo, un golpe que suena."""
    import numpy as np
    from scipy.ndimage import find_objects, label, median_filter, uniform_filter
    from scipy.signal import stft
    f, t, z = stft(x.mean(1), RATE, nperseg=4096, noverlap=3072)
    band = (f >= 500) & (f < 9000)
    power = uniform_filter(np.abs(z[band]) ** 2, (3, 4))
    near = 10 * np.log10(power / (median_filter(power, (41, 1)) + 1e-20) + 1e-9)
    past = 10 * np.log10(power / (median_filter(power, (1, 95)) + 1e-20) + 1e-9)
    both = np.minimum(near, past)
    lab, _ = label((both > over_db) & (power > power.sum(0).max() * 1e-5), structure=np.ones((3, 3)))
    found = []
    for k, box in enumerate(find_objects(lab)):
        if box[1].stop - box[1].start >= 3:
            top = np.unravel_index(np.where(lab[box] == k + 1, both[box], 0).argmax(), lab[box].shape)[0]
            found.append((round(float(t[box[1].start]), 2), round(float(f[band][box[0].start + top]))))
    return sorted(found)


def climb(x):
    """Los dBFS de `x` en cada medio segundo de la subida de la ola."""
    import numpy as np
    return [round(float(10 * np.log10(np.mean(x[round(at * RATE):round((at + 0.5) * RATE)] ** 2) + 1e-20)), 1)
            for at in np.arange(CLIMB[0], CLIMB[1], 0.5)]


def calm_level(water):
    """El RMS de 50 ms habitual (la mediana) del mar en calma."""
    import numpy as np
    return float(np.median(envelope(water[round(CALM[0] * RATE):round(CALM[1] * RATE)], 0.05)))


def measures(made):
    """Lo que se mide de las pistas: cada rotura en la suma de las letras, cuánto sobresale del mar en calma, las bandas, la mono y los tonos."""
    import numpy as np
    quiet = calm_level(made["mar"])
    breaks = []
    for i, (name, mark, where, *_) in enumerate(LETTERS):
        found = peak_at(made["letras"], mark)
        around = slice(round((mark - SEEK_S) * RATE), round((mark + SEEK_S) * RATE))
        over = float(20 * np.log10(envelope(made["agua"], 0.05)[around].max() / quiet))
        part = made["letras"][round((mark - 0.05) * RATE):round((mark + 0.3) * RATE)]
        breaks.append({"letra": name, "marca": mark, "medido": round(found, 3), "desvio_ms": round((found - mark) * 1000, 1),
                       "subida_db": round(rise(made["letras"], found), 1), "sobre_mar_db": round(over, 1),
                       "sitio": where, "lados_db": round(float(10 * np.log10((part[:, 1] ** 2).sum() / (part[:, 0] ** 2).sum())), 1),
                       "grave_80_250_db": gorhorn.measure(part)["bandas"]["80-250"]})
    return {"que": WHAT, "mar_en_calma_dbfs": round(float(20 * np.log10(quiet)), 1), "roturas": breaks,
            "sucesos_en_calma": events(made["mar"]), "subida_ola_db": climb(made["agua"]),
            "pistas": {name: {**gorhorn.measure(x), "pico_dbfs": round(float(20 * np.log10(np.abs(x).max() + 1e-12)), 1), "tonos_sueltos": tones(x)}
                       for name, x in made.items()}}


def problems(report):
    """Lo que no cumple la ficha, de lo medido."""
    found = []
    for got in report["roturas"]:
        if abs(got["desvio_ms"]) > MARK_S * 1000:
            found.append(f"{got['letra']} ({got['marca']} s): la rotura cae a {got['desvio_ms']} ms de su marca")
        if got["subida_db"] < RISE_DB:
            found.append(f"{got['letra']} ({got['marca']} s): no hay rotura: solo sube {got['subida_db']} dB, menos de {RISE_DB}")
        if not OVER_SEA_DB[0] <= got["sobre_mar_db"] <= OVER_SEA_DB[1]:
            found.append(f"{got['letra']} ({got['marca']} s): {got['sobre_mar_db']} dB sobre el mar en calma, fuera de {OVER_SEA_DB}")
    for name, got in report["pistas"].items():
        if got["tonos_sueltos"]:
            found.append(f"{name}: tonos sueltos en {got['tonos_sueltos'][:5]}")
    if report["sucesos_en_calma"]:
        found.append(f"mar: sucesos con tono en {report['sucesos_en_calma'][:5]}")
    levels = report["subida_ola_db"]
    drops = [round(max(levels[:i + 1]) - got, 1) for i, got in enumerate(levels)]
    if max(drops) > CLIMB_DROP_DB or levels[-1] - levels[0] < CLIMB_DB:
        found.append(f"la ola no crece sin bajones de {CLIMB[0]} a {CLIMB[1]} s: {levels}")
    return found


# --- Dentro de la imagen ---------------------------------------------------------------------------------------------------------------------

def inside(work):
    import numpy as np
    from scipy.io import wavfile
    work = Path(work)
    made = stems({name: wavfile.read(work / f"corte-{name}.wav")[1].astype(np.float64) for name in cuts()})
    for name, x in made.items():
        wavfile.write(work / f"{name}.f64.wav", RATE, x)
    (work / "medidas.json").write_text(json.dumps(measures(made), ensure_ascii=False, indent=1))


# --- En el anfitrión -------------------------------------------------------------------------------------------------------------------------

def outputs():
    """Lo que este módulo deja en `--salida`: lo único que `--rehacer` puede sustituir."""
    return {"pistas", *(f"pistas/{n}" for n in (*(f"{s}.wav" for s in STEMS), "medidas.json", "fuentes.json", "licencia.txt"))}


def own(out):
    """Si lo que hay en `out` es de una vez anterior: cada cosa de su tipo (una carpeta y archivos, sin enlaces) y un `medidas.json` que lo diga."""
    for path in out.rglob("*"):
        folder = str(path.relative_to(out)) == "pistas"
        if path.is_symlink() or not (path.is_dir() if folder else path.is_file()):
            return False
    try:
        return json.loads((out / "pistas" / "medidas.json").read_text(encoding="utf-8")).get("que") == WHAT
    except (OSError, ValueError, AttributeError):
        return False


def check_folder(out, redo=False):
    sonido.check_outside_repo(out)
    out = Path(out).resolve()
    if tribu.old_copy(out).exists():
        raise SystemExit(f"quedó una copia de un intento anterior en {tribu.old_copy(out)}: mírala antes de seguir")
    if not out.exists():
        return
    if not out.is_dir():
        raise SystemExit(f"{out} existe y no es una carpeta")
    there = {str(p.relative_to(out)) for p in out.rglob("*")}
    foreign = sorted(there - outputs())
    if foreign:
        raise SystemExit(f"en {out} hay cosas que no son de intro_agua.py ({', '.join(foreign)}): no se toca, elige otra en --salida")
    if there - {"pistas"} and not own(out) or there == {"pistas"} and not (out / "pistas").is_dir():
        raise SystemExit(f"{out} no es una carpeta de intro_agua.py (por el tipo de lo que hay o por su medidas.json): no se toca, elige otra en --salida")
    if there and not redo:
        raise SystemExit(f"en {out} ya hay pistas: para sustituirlas, --rehacer")


def recordings(audio, catalogue):
    """({fuente: ruta}, fallos) de las grabaciones que se usan, comprobando que cada una es la del catálogo."""
    found, wrong = {}, []
    for source in sorted({c[0] for c in cuts().values()}):
        entry = catalogue["fuentes"].get(source)
        path = Path(audio) / entry["archivo"] if entry else None
        if entry is None:
            wrong.append(f"«{source}» no está en el catálogo")
        elif not path.is_file() or procedencia.file_hash(path) != entry["sha256"]:
            wrong.append(f"{path}: falta o no es la grabación del catálogo")
        else:
            found[source] = path
    return found, wrong


def sources_of(stem):
    """Las fuentes de una pista, en el orden de los recortes."""
    keys = {"mar": ("mar", "casco"), "ola": ("ola-grave", "cresta", "espuma"),
            "letras": tuple(k for k in cuts() if k not in LONG)}
    keys["agua"] = tuple(cuts())
    return list(dict.fromkeys(cuts()[k][0] for k in keys[stem]))


def fill(work, new, catalogue):
    """Escribe en `new/pistas` los WAV y las fichas, con lo que dejó el contenedor en `work`."""
    tracks = new / "pistas"
    tracks.mkdir()
    report = json.loads((work / "medidas.json").read_text())
    wrong = problems(report)
    if wrong:
        raise SystemExit("no cumple la ficha:\n- " + "\n- ".join(wrong))
    # Una sola ganancia para las cuatro, de modo que `agua` siga siendo la suma; solo baja si no cabe el pico.
    loud = sonido.loudness(work / "agua.f64.wav")
    gain = min(0.0, CEILING_DBTP - 0.2 - loud["pico"])
    pieces, report["ganancia_db"] = {}, round(gain, 2)
    # Las fichas dicen los niveles de lo que se escribe: la ganancia es una sola, así que se suma.
    report["mar_en_calma_dbfs"] = round(report["mar_en_calma_dbfs"] + gain, 1)
    report["subida_ola_db"] = [round(v + gain, 1) for v in report["subida_ola_db"]]
    for got in report["pistas"].values():
        got["pico_dbfs"] = round(got["pico_dbfs"] + gain, 1)
    for name in STEMS:
        wav = tracks / f"{name}.wav"
        gorhorn.write24(work / f"{name}.f64.wav", wav, gain)
        frames = len(wav_frames(wav)) // 6
        final = sonido.loudness(wav)
        if frames != SIZE or final["pico"] > CEILING_DBTP:
            raise SystemExit(f"{name}: {frames} muestras y {final['pico']} dBTP; tienen que ser {SIZE} y {CEILING_DBTP} o menos")
        report["pistas"][name].update(muestras=frames, **final)
        pieces[name] = {"sha256": hashlib.sha256(wav.read_bytes()).hexdigest(), "fuentes": sources_of(name), "composicion": procedencia.OWN}
    delivery = {"piezas": pieces, "creditos": procedencia.credits({s for p in pieces.values() for s in p["fuentes"]}, catalogue)}
    found, _ = procedencia.delivery_problems(delivery, catalogue)
    if found:
        raise SystemExit("procedencia:\n- " + "\n- ".join(found))
    (tracks / "fuentes.json").write_text(json.dumps(delivery, ensure_ascii=False, indent=1) + "\n")
    (tracks / "medidas.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n")
    (tracks / "licencia.txt").write_text(efectos.licence(pieces, catalogue).replace(
        "Efectos montados en el taller a partir de grabaciones CC0", "Agua montada en el taller con grabaciones CC0 o de dominio público"), encoding="utf-8")
    return report


def wav_frames(wav):
    import wave
    with wave.open(str(wav)) as f:
        return f.readframes(f.getnframes())


def make(out, redo=False, audio=procedencia.BASE, catalogue=None):
    check_folder(out, redo)
    catalogue = catalogue or procedencia.load()
    paths, wrong = recordings(audio, catalogue)
    if wrong:
        raise SystemExit("No se puede montar; las grabaciones, de las url de prototipo/fuentes.json:\n- " + "\n- ".join(wrong))
    out = Path(out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    work, new = Path(tempfile.mkdtemp(dir=out.parent, prefix=".trabajo-")), Path(tempfile.mkdtemp(dir=out.parent, prefix=".nuevas-"))
    try:
        for name, (source, start, end) in cuts().items():
            arreglos.ffmpeg("-ss", start, "-i", paths[source], "-af", f"aresample={RATE},atrim=end_sample={round((end - start) * RATE)}",
                            "-ac", 2, "-ar", RATE, "-c:a", "pcm_f32le", work / f"corte-{name}.wav")
        subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{work}:{work}", "-v", f"{Path(__file__).resolve().parent}:/p:ro",
                        sonido.IMAGE, "python3", "-I", "/p/intro_agua.py", "dentro", "--trabajo", str(work)], check=True)
        report = fill(work, new, catalogue)
        new.chmod(0o755)
        check_folder(out, redo)          # otra vez: mientras se montaba puede haber llegado algo ajeno
        tribu.swap(new, out)
        return report
    finally:
        shutil.rmtree(work, ignore_errors=True)
        shutil.rmtree(new, ignore_errors=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("orden", choices=("comprobar", "hacer", "dentro"))
    parser.add_argument("--salida")
    parser.add_argument("--audio", default=str(procedencia.BASE), help="la carpeta de las grabaciones")
    parser.add_argument("--trabajo")
    parser.add_argument("--rehacer", action="store_true", help="sustituye lo que ya haya en --salida")
    args = parser.parse_args(argv)
    if args.orden == "dentro":
        inside(args.trabajo)
        return 0
    if args.orden == "comprobar":
        wrong = recordings(args.audio, procedencia.load())[1]
        print("\n".join(wrong) or "Están todas las grabaciones.")
        return 1 if wrong else 0
    if not args.salida:
        parser.error("hacer necesita --salida")
    print(json.dumps(make(args.salida, args.rehacer, args.audio), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
