#!/usr/bin/env python3
"""La tormenta de arena de la apertura de Tarkor (P-hfva98, GVMG-94): una pista de viento de 36,6 s para poner debajo de una voz.

  python3 tormenta.py comprobar [--audio <carpeta>]
  python3 tormenta.py hacer --salida <carpeta> [--base <carpeta>] [--audio <carpeta>] [--rehacer]

No es una entrega: la juzga la persona en la Escucha. En `--salida`, fuera del repo: `tormenta.wav`, `tormenta-por-fotograma.json` (la fuerza de 0 a 1 en cada
fotograma, como la de `gorhorn.py`), `medidas.json` y `fuentes.json`. Solo grabaciones de viento del catálogo, con su huella comprobada: ni ruido sintetizado
ni arena que corre, que la persona rechazó en P-1qyg5z. Sin limitador. Los segundos salen de `apertura_tiempos.py`; la dirección, de `docs/tasks/P-hfva98.md`.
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
import defectos  # noqa: E402
import eco  # noqa: E402
import efectos  # noqa: E402
import gorhorn  # noqa: E402
import procedencia  # noqa: E402
import sonido  # noqa: E402
import tribu  # noqa: E402

RATE, FPS = sonido.RATE, gorhorn.FPS
SIZE = round(tiempos.SECONDS * RATE)
WIND = ("viento-ulula", "soplido-grave", "soplido-silbido")      # lo único que puede sonar aquí
FILES = ("tormenta.wav", "tormenta-por-fotograma.json", "medidas.json", "fuentes.json")

STORM_LUFS = -18.0                   # los 7 primeros segundos; el pico manda si no cabe
IN_S, OUT_S, EDGE_S = 0.02, 0.12, 0.05                           # entrada y salida de la pista, y las de cada capa
UNIT = 0.1                           # el RMS al que se iguala cada capa antes de sus dB
CALM_DROP_DB, BEFORE_S = 12.0, 1.0   # lo que tiene que bajar en `CALM` frente al segundo de antes de empezar a ceder
YIELD_S = 0.35                       # lo que tarda en ceder
FLATNESS = 0.1                       # la ráfaga de arena rechazada medía 0,53; los soplidos aprobados, menos de 0,01

# Volumen de lo cercano, en (segundo, dB): fuerte, cede para la voz, casi nada en `CALM`, vuelve y se aleja con el cambio de imagen.
V1, (CALM, CALM_END), CHILD = tiempos.VOICE[1], tiempos.CALM, tiempos.IMAGES["nino"]
NEAR = ((0, 0), (V1[0] - 0.1, 0), (V1[0] + 0.4, -6.5), (CALM - YIELD_S, -6.5), (CALM, -28), (CALM_END - 0.05, -28), (V1[1] + 0.15, -3), (V1[1] + 0.6, 0),
        (CHILD - 0.3, 0), (CHILD + 0.1, -14), (CHILD + 0.5, -40))
FALL, ECHO_END, TODAY = tiempos.FALL[0], tiempos.ECHO_END, tiempos.IMAGES["hoy"]
# Capas seguidas: fuente, segundo de la grabación (o de la vuelta de `gorhorn.ambient`, si es el ulular), entra, acaba, (paso alto, paso bajo), volumen.
BEDS = {
    "ulular-cerca": {"fuente": "viento-ulula", "desde": 0.0, "entra": 0.0, "acaba": CHILD + 0.5, "filtro": (90, 4500),
                     "nivel": ((V1[0], -4), (V1[0] + 0.4, -8), (V1[1], -8), (V1[1] + 0.5, -4))},      # es lo que más tapa la voz: cede más que el cuerpo
    "cuerpo-cerca": {"fuente": "soplido-grave", "desde": 204.9, "entra": 0.0, "acaba": CHILD + 0.5, "filtro": (40, 1800), "nivel": ((0, 0),)},
    "ulular-lejos": {"fuente": "viento-ulula", "desde": 7.0, "entra": CHILD - 0.3, "acaba": tiempos.SECONDS, "filtro": (90, 800),
                     "nivel": ((CHILD - 0.3, -40), (CHILD + 0.2, -19), (FALL - 0.6, -19), (FALL, -36), (ECHO_END, -36), (TODAY + 0.2, -19))},
    "cuerpo-lejos": {"fuente": "soplido-grave", "desde": 123.2, "entra": CHILD - 0.3, "acaba": FALL + 0.2, "filtro": (50, 450),
                     "nivel": ((CHILD - 0.3, -40), (CHILD + 0.2, -16), (FALL - 0.6, -16), (FALL, -36))},
    "ulular-suave": {"fuente": "viento-ulula", "desde": 14.0, "entra": ECHO_END, "acaba": tiempos.SECONDS, "filtro": (90, 2500),
                     "nivel": ((ECHO_END, -40), (TODAY + 0.2, -15))},
}
GAP = (tiempos.VOICE[3][1] + tiempos.VOICE[4][0]) / 2            # el hueco entre los párrafos 3 y 4
LAST = tiempos.VOICE[4][1] + 0.75                                # y el de después del último
# Soplidos: segundo de su máximo aquí, el de su cuerpo y el de su silbido (dB bajo el cuerpo) en las grabaciones, subida, caída, filtro, dB, y si entra por
# la derecha. Cortos y de sitios distintos, para que no se repitan.
GUSTS = {
    "golpe-1": {"maximo": 0.75, "cuerpo": 4.3, "silbido": (14.6, -11), "subida": 0.7, "caida": 1.2, "filtro": (50, 2600), "db": 2},
    "golpe-2": {"maximo": 1.95, "cuerpo": 14.2, "subida": 1.1, "caida": 1.6, "filtro": (45, 2000), "db": 2, "derecha": True},
    "golpe-3": {"maximo": 2.9, "cuerpo": 129.2, "silbido": (19.9, -12), "subida": 0.9, "caida": 1.4, "filtro": (50, 2400), "db": 1},
    "golpe-4": {"maximo": 3.85, "cuerpo": 10.3, "subida": 0.8, "caida": 1.1, "filtro": (45, 2000), "db": 2, "derecha": True},
    "vuelta": {"maximo": 6.0, "cuerpo": 8.4, "silbido": (23.5, -9), "subida": 0.9, "caida": 1.4, "filtro": (40, 3000), "db": 5},
    "hueco": {"maximo": GAP, "cuerpo": 59.4, "subida": 0.45, "caida": 0.5, "filtro": (70, 1800), "db": -6},
    "final": {"maximo": LAST, "cuerpo": 51.1, "subida": 0.7, "caida": 0.7, "filtro": (60, 2000), "db": -5, "derecha": True},
}
# Lo que se mide: los tramos de la dirección, más lo de antes de la calma y la vuelta.
STRETCHES = {"entrada": (0.0, V1[0]), "bajo-la-voz": (V1[0] + 0.4, CALM - YIELD_S), "antes-de-la-calma": (CALM - YIELD_S - BEFORE_S, CALM - YIELD_S),
             "calma": tiempos.CALM, "vuelta": (V1[1] + 0.2, CHILD - 0.2), "lejos": (CHILD + 0.5, FALL - 0.6), "hilo": (FALL + 0.2, ECHO_END),
             "suave": (TODAY + 0.2, tiempos.SECONDS), "salida": (tiempos.SECONDS - 0.6, tiempos.SECONDS - OUT_S)}


def is_near(spec):
    """Lo que suena antes de la imagen del niño sigue el volumen de lo cercano."""
    return spec.get("entra", spec.get("maximo")) < CHILD - 0.3


def spoken(second):
    """El párrafo que suena en ese segundo, o None."""
    return next((n for n, (start, end) in tiempos.VOICE.items() if start <= second <= end), None)


def check_maxima(maxima):
    """Desde la escena de hoy, ningún soplido tiene su máximo sobre un párrafo; `maxima` es {soplido: segundo}."""
    for name, second in maxima.items():
        if second >= TODAY and spoken(second):
            raise ValueError(f"el soplido «{name}» tiene su máximo en {second:.2f} s, sobre el párrafo {spoken(second)}")


def check_plan():
    """Lo que se puede comprobar de lo escrito, sin las grabaciones."""
    sources = {source for source, *_ in cuts().values()}
    if not sources <= set(WIND):
        raise ValueError(f"solo viento: sobra {', '.join(sorted(sources - set(WIND)))}")
    for name, spec in GUSTS.items():
        if spec["maximo"] - spec["subida"] < 0 or spec["maximo"] + spec["caida"] > tiempos.SECONDS + 1e-9:
            raise ValueError(f"el soplido «{name}» se sale de la apertura")
    check_maxima({name: spec["maximo"] for name, spec in GUSTS.items()})


def cuts():
    """{nombre del recorte: (fuente, desde, hasta)} de lo que se lee de las grabaciones."""
    found = {"ulular": gorhorn.AMBIENT}
    for name, spec in BEDS.items():
        if spec["fuente"] != gorhorn.AMBIENT[0]:
            found[name] = (spec["fuente"], spec["desde"], spec["desde"] + spec["acaba"] - spec["entra"])
    for name, spec in GUSTS.items():
        for key, source, peak in ((name, "soplido-grave", spec["cuerpo"]), (f"{name}-silbido", "soplido-silbido", spec.get("silbido", (None,))[0])):
            if peak is not None:
                found[key] = (source, peak - spec["subida"] - gorhorn.SEEK_S, peak + spec["caida"] + gorhorn.SEEK_S)
    return found


# --- Señal (numpy y scipy) -------------------------------------------------------------------------------------------------------------------

def levels(points, start, size):
    """La ganancia de cada muestra desde el segundo `start`, con los dB en línea recta entre los puntos."""
    import numpy as np
    seconds, decibels = zip(*points)
    return 10 ** (np.interp(start + np.arange(size) / RATE, seconds, decibels) / 20)[:, None]


def to_unit(x, part=slice(None)):
    """`x` con el RMS de ese trozo en `UNIT`."""
    import numpy as np
    return x * (UNIT / np.sqrt(np.mean(x[part] ** 2)))


def bed(name, x):
    """Una capa seguida; `x` es la vuelta de `gorhorn.ambient` o un recorte que empieza `PRE_S` antes de su tramo."""
    import numpy as np
    spec = BEDS[name]
    pre, size = round(gorhorn.PRE_S * RATE), round((spec["acaba"] - spec["entra"]) * RATE)
    if spec["fuente"] == gorhorn.AMBIENT[0]:
        x = x[(np.arange(size + pre) + round(spec["desde"] * RATE) - pre) % len(x)]
    x = to_unit(gorhorn.narrow_below(gorhorn.filtered(x, *spec["filtro"]), 150)[pre:pre + size])
    return gorhorn.faded(x * levels(spec["nivel"], spec["entra"], size), EDGE_S, EDGE_S)


def gust(name, body, whistle=None):
    """Un soplido con los máximos del cuerpo y del silbido a la vez; los recortes, como los de `gorhorn.gust`."""
    spec = GUSTS[name]
    rise, half, size = spec["subida"], gorhorn.ENVELOPE_S / 2, round((spec["subida"] + spec["caida"]) * RATE)
    top = slice(round((rise - half) * RATE), round((rise + half) * RATE))

    def part(x):
        return to_unit(gorhorn.aligned(gorhorn.narrow_below(gorhorn.filtered(x, *spec["filtro"]), 150), rise, size), top)

    out = part(body) if whistle is None else part(body) + part(whistle) * 10 ** (spec["silbido"][1] / 20)
    out = gorhorn.panned(gorhorn.faded(out, rise, spec["caida"])) * 10 ** (spec["db"] / 20)
    return out[:, ::-1] if spec.get("derecha") else out


def storm(cut):
    """(la pista entera en coma flotante, {soplido: segundo de su máximo medido}); `cut(nombre)` da cada recorte de `cuts()`."""
    import numpy as np
    from scipy.ndimage import uniform_filter1d
    near, rest, maxima, wanted = np.zeros((SIZE, 2)), np.zeros((SIZE, 2)), {}, cuts()
    near_level = levels(NEAR, 0, SIZE)
    turn = gorhorn.ambient(cut("ulular"))
    for name, spec in BEDS.items():
        x, at = bed(name, cut(name) if name in wanted else turn), round(spec["entra"] * RATE)
        (near if is_near(spec) else rest)[at:at + len(x)] += x
    for name, spec in GUSTS.items():
        x = gust(name, cut(name), cut(f"{name}-silbido") if "silbido" in spec else None)
        at = round((spec["maximo"] - spec["subida"]) * RATE)
        x = x[:SIZE - at]
        (near if is_near(spec) else rest)[at:at + len(x)] += x
        heard = x * near_level[at:at + len(x)] if is_near(spec) else x
        maxima[name] = round(float(at + np.argmax(uniform_filter1d((heard ** 2).sum(1), round(gorhorn.ENVELOPE_S * RATE), mode="constant"))) / RATE, 2)
    return gorhorn.faded(near * near_level + rest, IN_S, OUT_S), maxima


def flatness(x):
    """Planitud espectral entre 100 y 8000 Hz: 1 sería ruido blanco, lo que suena a arena que corre."""
    import numpy as np
    from scipy.signal import welch
    freqs, power = welch(x, RATE, nperseg=4096, axis=0)
    power = power.sum(1)[(freqs >= 100) & (freqs < 8000)] + 1e-30
    return float(np.exp(np.mean(np.log(power))) / np.mean(power))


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
    stretches = {name: {**gorhorn.measure(part), "planitud": round(flatness(part), 4)} for name, part in parts.items()}
    report = {"maximos": maxima, "recortes": raw, "tramos": stretches}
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


def rms_db(data, start, end):
    """El RMS (dBFS) entre dos segundos, de muestras estéreo entrelazadas."""
    part = data[round(start * RATE) * 2:round(end * RATE) * 2]
    return defectos.db(sum(v * v for v in part) / len(part))


def frame_curve(data, maxima):
    """Lo que se le da a vídeo, con las claves de `viento-por-fotograma.json` de `gorhorn.py`: la fuerza de cada fotograma y los segundos de cada soplido."""
    strength = gorhorn.envelope(data, [i / FPS for i in range(round(tiempos.SECONDS * FPS))])
    top = max(strength)
    times = [{"nombre": name, "inicio": round(spec["maximo"] - spec["subida"], 2), "maximo": maxima[name], "final": round(spec["maximo"] + spec["caida"], 2)}
             for name, spec in GUSTS.items()]
    return {"fps": FPS, "fuerza": [round(v / top, 3) for v in strength], "soplidos": times}


def loudness_between(wav, start, end, work):
    piece = work / "tramo.wav"
    arreglos.ffmpeg("-i", wav, "-af", f"atrim=start_sample={round(start * RATE)}:end_sample={round(end * RATE)}", "-c:a", "pcm_f32le", piece)
    return sonido.loudness(piece)["lufs"]


def fill(work, new, catalogue):
    """Escribe en `new` la pista nivelada, su curva y sus fichas, con lo que dejó el contenedor en `work`; falla si algo no cumple la dirección."""
    raw, wav = work / "tormenta.f64.wav", new / "tormenta.wav"
    report = json.loads((work / "medidas.json").read_text())
    try:
        check_maxima(report["maximos"])
    except ValueError as error:
        raise SystemExit(str(error)) from None
    gain = min(STORM_LUFS - loudness_between(raw, 0, CHILD, work), sonido.PEAK - 0.2 - sonido.loudness(raw)["pico"])
    gorhorn.write24(raw, wav, gain)
    final, frames, data = sonido.loudness(wav), len(eco.read_pcm(wav)) // 6, efectos.samples(wav)
    if frames != SIZE or final["pico"] > sonido.PEAK:
        raise SystemExit(f"tormenta: {frames} muestras y {final['pico']} dBTP; tienen que ser {SIZE} y {sonido.PEAK} o menos")
    drop = rms_db(data, *STRETCHES["antes-de-la-calma"]) - rms_db(data, *STRETCHES["calma"])
    if drop < CALM_DROP_DB:
        raise SystemExit(f"la calma baja {drop:.1f} dB y tienen que ser {CALM_DROP_DB:g} o más")
    gorhorn.clean(wav, "corte")
    stretches = {name: {"segundos": [round(start, 2), round(end, 2)], "rms_dbfs": round(rms_db(data, start, end), 1),
                        "lufs": loudness_between(wav, start, end, work), **report["tramos"][name]} for name, (start, end) in STRETCHES.items()}
    rough = [name for name, value in report["recortes"].items() if value > FLATNESS]
    if rough:
        raise SystemExit(f"suena a roce (planitud de más de {FLATNESS} en la grabación, antes del filtro): {', '.join(rough)}")
    used = {source for source, *_ in cuts().values()}
    sources = [s for s in catalogue["fuentes"] if s in used]
    delivery = {"piezas": {"tormenta": {"sha256": procedencia.file_hash(wav), "fuentes": sources, "composicion": procedencia.OWN}},
                "creditos": procedencia.credits(used, catalogue),
                "licencias": {s: {k: catalogue["fuentes"][s][k] for k in ("nombre", "autor", "licencia", "url")} for s in sources}}
    found, _ = procedencia.delivery_problems(delivery, catalogue)
    if found:
        raise SystemExit("procedencia:\n- " + "\n- ".join(found))
    card = {"limitador": "no hay", "ganancia_db": round(gain, 2), "muestras": frames, **final, "bajada_en_la_calma_db": round(drop, 1), "tramos": stretches,
            "maximos_de_los_soplidos": report["maximos"], "planitud_de_los_recortes": report["recortes"]}
    for name, content in (("tormenta-por-fotograma.json", frame_curve(data, report["maximos"])), ("medidas.json", card), ("fuentes.json", delivery)):
        (new / name).write_text(json.dumps(content, ensure_ascii=False, indent=None if "fotograma" in name else 1) + "\n")
    return card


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
    paths, problems = gorhorn.recordings(audio, catalogue)       # las comprueba todas, también las que aquí no suenan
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
        found = gorhorn.recordings(args.audio, procedencia.load())[1]
        print("\n".join(found) or "Está todo: el plan y las grabaciones.")
        return 1 if found else 0
    if not args.salida:
        parser.error("hacer necesita --salida")
    print(json.dumps(make(args.base, args.salida, args.rehacer, args.audio), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
