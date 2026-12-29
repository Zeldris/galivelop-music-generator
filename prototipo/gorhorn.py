#!/usr/bin/env python3
"""La base de tambores graves de Gorhorn (P-1qyg5z, GVMG-91): 20 s que se repiten sin salto, en dos candidatas.

  python3 gorhorn.py comprobar [--base <carpeta>]
  python3 gorhorn.py hacer --salida <carpeta> [--base <carpeta>] [--rehacer]

No es una entrega: elige la persona tras la Escucha. 96 pulsos por minuto y 32 pulsos, sin melodía, voces ni platillos. El bucle es circular: la cola de
golpes y sala que pasa de los 20 s se suma al principio. El motivo de los tres golpes es el de la escena 2 de `entera.py`. Sin limitador. `--salida` va fuera del
repo. Dirección: `docs/tasks/P-1qyg5z.md`.

El ambiente, los efectos y la mezcla de 9 s se añaden aquí después: las capas que se repiten salen por `loop`; los efectos sueltos no, su cola queda al final.
"""
import argparse
import hashlib
import json
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))     # dentro de la imagen se corre con -I
import arreglos  # noqa: E402
import comprobador  # noqa: E402
import defectos  # noqa: E402
import eco  # noqa: E402
import entera  # noqa: E402
import procedencia  # noqa: E402
import sonido  # noqa: E402
import tribu  # noqa: E402

RATE = sonido.RATE
SECONDS, BPM, BEATS = 20.0, 96, 32
BEAT = 60 / BPM
SIZE = round(SECONDS * RATE)
LEAD_S, TAIL_S = 0.05, 5.0           # sitio para el golpe que se adelanta al 0 y para lo que sigue sonando después del 20
LUFS = -24.0
TIME_S, VELOCITY = 0.007, 4          # la mano: desviación típica del tiempo y lo que varía la fuerza
ROOM_DB = -13
MOTIF_BEATS = (29, 30, 31)           # en el último compás, uno por pulso
FAR_FLOOR = 0.35                     # los tres, lejanos: la distancia del motivo empieza aquí y no en 0
BANDS = ((20, 80), (80, 250), (250, 1000), (1000, 4000))
BANK_NAMES = ("vsco2", "vcsl")


# --- Lo escrito ------------------------------------------------------------------------------------------------------------------------------
# Golpes: (tambor, fuerza, pulso, posición, distancia).

def floor():
    """El suelo: el corazón (bombo en 1 y 2,5, con la maza muy suave que le da cuerpo) en siete compases; en el octavo, solo el primer latido."""
    hits = []
    for bar in range(8):
        for at, bass, body in ((0, 80, 66), (1.5, 73, 54)):
            if bar < 7 or at == 0:
                hits += [("bombo", bass, bar * 4 + at, 0.0, 0.0), ("maza", body, bar * 4 + at, 0.0, 0.0)]
    return hits


def motif():
    """Los tres golpes de Tarkor de la escena 2, cada uno más lejos, en el último compás."""
    hits = entera.echo()["golpes"]
    seconds = sorted({h[2] for h in hits})
    return [(drum, velocity, MOTIF_BEATS[seconds.index(at)], pan, FAR_FLOOR + (1 - FAR_FLOOR) * far) for drum, velocity, at, pan, far in hits]


def latido():
    """El pandero de marco contesta en algunos compases y deja aire en los demás."""
    answers = ((1, 2.5, 62), (3, 3, 66), (3, 3.5, 52), (5, 2.5, 60), (5, 3, 50), (6, 3.5, 56))
    return floor() + [("marco", velocity, bar * 4 + at, -0.25, 0.0) for bar, at, velocity in answers] + motif()


def hoguera():
    """Una mano que anda en corcheas suaves; los acentos caen en sitios distintos cada compás."""
    accents = ((0, 5), (3, 6), (2, 7), (0, 3, 6), (5,), (1, 4, 6), (3, 7))
    hits = []
    for bar, loud in enumerate(accents):
        for i in range(8):
            velocity = 72 if i in loud else 50 if i % 2 == 0 else 45
            swing = 0.04 if i % 2 else 0.0                              # la segunda corchea, un poco tarde
            hits.append(("mano", velocity, bar * 4 + i / 2 + swing, 0.2 if i % 2 else -0.2, 0.1))
    hits += [("mano", 52, 28, -0.2, 0.1), ("mano", 44, 28.5, 0.2, 0.1)]      # se aparta para que se oigan los tres
    return floor() + hits + motif()


CANDIDATES = {
    "latido": {"que": "Un bombo muy grave como un corazón, un pandero de marco que contesta en algunos compases y aire; al final, tres golpes lejanos",
               "golpes": latido},
    "hoguera": {"que": "El mismo corazón con un tambor de mano que anda en corcheas suaves, como quien toca junto al fuego; al final, tres golpes lejanos",
                "golpes": hoguera},
}


def perform(name, seed=sonido.SEED):
    """[(tambor, fuerza, segundo, posición, distancia)] con la mano: cada golpe se mueve un poco en tiempo y en fuerza, siempre igual con la misma semilla."""
    rng = random.Random(f"{name}-{seed}")
    hits = sorted(CANDIDATES[name]["golpes"](), key=lambda h: (h[2], h[0]))
    return [(drum, velocity + rng.uniform(-VELOCITY, VELOCITY), beat * BEAT + rng.gauss(0, TIME_S), pan, far) for drum, velocity, beat, pan, far in hits]


def check_music():
    """Lo que se puede comprobar de lo escrito."""
    if abs(BEATS * BEAT - SECONDS) > 1e-9:
        raise ValueError(f"{BEATS} pulsos a {BPM} no son {SECONDS:g} s")
    for name, candidate in CANDIDATES.items():
        hits = candidate["golpes"]()
        if any(not 0 <= h[2] < BEATS for h in hits):
            raise ValueError(f"{name}: un golpe fuera de los {BEATS} pulsos")
        if {h[2] for h in hits if h[4] > 0 and h[0] in ("bombo", "maza")} != set(MOTIF_BEATS):
            raise ValueError(f"{name}: faltan los tres golpes lejanos del último compás")


def takes_missing(base):
    drums = sorted({h[0] for c in CANDIDATES.values() for h in c["golpes"]()})
    return [f"faltan golpes de «{d}», capa {'/'.join(tribu.DRUMS[d][2][i])}: {Path(base) / 'bancos' / tribu.DRUMS[d][0]}"
            for d in drums for i, layer in enumerate(tribu.takes(base, d)) if not layer]


# --- Señal (numpy y scipy) -------------------------------------------------------------------------------------------------------------------

def loop(x, lead=0, size=None):
    """`x`, que empieza `lead` muestras antes del 0, doblado sobre `size`: lo que pasa del final se suma al principio, y lo de antes del 0, al final."""
    import numpy as np
    size = SIZE if size is None else size
    out = np.zeros((size, *x.shape[1:]))
    np.add.at(out, (np.arange(len(x)) - lead) % size, x)
    return out


def shaped(x):
    """Cuerpo entre 80 y 250 Hz para la tele, sin subgrave inútil, y hueco arriba para la voz."""
    from scipy.signal import butter, sosfilt
    chain = [butter(2, 38, "high", fs=RATE, output="sos"), sonido.biquad("campana", 55, -4.0, 0.9), sonido.biquad("campana", 140, 4.5, 0.8),
             butter(2, 1100, "low", fs=RATE, output="sos")]
    for sos in chain:
        x = sosfilt(sos, x, axis=0)
    return x


def render(base, name, used, seed=sonido.SEED):
    """La vuelta de 20 s, estéreo, en coma flotante y con el pico a 0,5."""
    import numpy as np
    hits = [(d, v, at + LEAD_S, pan, far) for d, v, at, pan, far in perform(name, seed)]
    size = SIZE + round((LEAD_S + TAIL_S) * RATE)
    (dry, send), _ = eco.hit_buses(Path(base), hits, size, float("inf"), used, seed)
    mix = shaped(dry + eco.wet(send, sonido.room()) * 10 ** (ROOM_DB / 20))
    out = loop(mix, round(LEAD_S * RATE))
    return out * (0.5 / np.abs(out).max())


def measure(x):
    """Energía por bandas (dB respecto al total) y lo que se pierde al sumar a mono."""
    import numpy as np
    power = (np.abs(np.fft.rfft(x, axis=0)) ** 2).sum(1)
    freqs = np.fft.rfftfreq(len(x), 1 / RATE)
    return {"bandas": {f"{a}-{b}": round(float(10 * np.log10(power[(freqs >= a) & (freqs < b)].sum() / power.sum() + 1e-12)), 1) for a, b in BANDS},
            "perdida_en_mono_db": round(float(10 * np.log10(np.mean(x ** 2) / np.mean(x.mean(1) ** 2))), 1)}


def seam(wav):
    """(fallos, medidas) de la unión del bucle, con lo que mide `defectos.py`."""
    levels = comprobador.Levels(comprobador.envelope(wav), sonido.loudness(wav)["lufs"])
    return defectos.seam(defectos.Sound(eco.read_pcm(wav)), {"silencios": [], "segundos": SECONDS}, levels)


# --- Dentro de la imagen ---------------------------------------------------------------------------------------------------------------------

def inside(base, work):
    from scipy.io import wavfile
    base, work, report = Path(base), Path(work), {}
    for name in CANDIDATES:
        used = {}
        mix = render(base, name, used)
        wavfile.write(work / f"{name}.f64.wav", RATE, mix)
        report[name] = {**measure(mix), "golpes": len(perform(name)), "muestras": {k: sorted(v) for k, v in used.items()}}
    (work / "medidas.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))


# --- En el anfitrión -------------------------------------------------------------------------------------------------------------------------

def outputs():
    """Lo que este módulo deja en `--salida`: lo único que `--rehacer` puede sustituir."""
    return {*(f"tambores-{n}.{kind}" for n in CANDIDATES for kind in ("wav", "json")), "medidas.json", "fuentes.json"}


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
    there = {p.name for p in out.iterdir()}
    if there - outputs():
        raise SystemExit(f"en {out} hay cosas que no son de gorhorn.py ({', '.join(sorted(there - outputs()))}): no se toca, elige otra en --salida")
    if there and not redo:
        raise SystemExit(f"en {out} ya hay candidatas: para sustituirlas, --rehacer")


def make(base, out, redo=False):
    check_music()
    check_folder(out, redo)
    found = takes_missing(base)
    if found:
        raise SystemExit("No se puede tocar; instálalo como dice motor/muestreado.md:\n- " + "\n- ".join(found))
    base, out = Path(base).resolve(), Path(out).resolve()
    (base / "trabajo").mkdir(exist_ok=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    work, new = Path(tempfile.mkdtemp(dir=base / "trabajo", prefix="gorhorn-")), Path(tempfile.mkdtemp(dir=out.parent, prefix=".nuevas-"))
    try:
        subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{base}:{base}:ro", "-v", f"{work}:{work}", "-v",
                        f"{Path(__file__).resolve().parent}:/p:ro", sonido.IMAGE, "python3", "-I", "/p/gorhorn.py", "dentro", "--base", str(base),
                        "--trabajo", str(work)], check=True)
        report = json.loads((work / "medidas.json").read_text())
        catalogue = procedencia.load()
        sources = [bank for bank in catalogue["fuentes"] if bank in BANK_NAMES]
        target, gains = sonido.shared_gain({n: sonido.loudness(work / f"{n}.f64.wav") for n in CANDIDATES}, LUFS)
        card = {"limitador": "no hay", "semilla": sonido.SEED, "objetivo_lufs": round(target, 1), "candidatas": {}}
        pieces = {}
        for name, candidate in CANDIDATES.items():
            wav = new / f"tambores-{name}.wav"
            arreglos.ffmpeg("-i", work / f"{name}.f64.wav", "-af", f"volume={gains[name]:.3f}dB:precision=double", "-ar", RATE, "-c:a", "pcm_s24le", wav)
            final = sonido.loudness(wav)
            frames = len(eco.read_pcm(wav)) // 6
            if frames != SIZE or final["pico"] > sonido.PEAK or abs(final["lufs"] - target) > 0.3:
                raise SystemExit(f"{name}: {frames} muestras y {final}; tienen que ser {SIZE}, {sonido.PEAK} dBTP o menos y {target:.1f} LUFS ±0,3")
            problems, measures = seam(wav)
            if problems:
                raise SystemExit(f"{name}: " + "; ".join(problems))
            data = {"archivo": wav.name, "segundos": SECONDS, "muestras": frames, "pulsos_por_minuto": BPM, "bucle": True, "que": candidate["que"],
                    "sha256": hashlib.sha256(wav.read_bytes()).hexdigest(), "fuentes": sources, "composicion": procedencia.OWN}
            (new / f"tambores-{name}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
            pieces[name] = {k: data[k] for k in ("sha256", "fuentes", "composicion")}
            card["candidatas"][name] = {**final, **measures, **report[name]}
        delivery = {"piezas": pieces, "creditos": procedencia.credits(sources, catalogue)}
        (new / "fuentes.json").write_text(json.dumps(delivery, ensure_ascii=False, indent=1) + "\n")
        (new / "medidas.json").write_text(json.dumps(card, ensure_ascii=False, indent=1) + "\n")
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
    parser.add_argument("--trabajo")
    parser.add_argument("--rehacer", action="store_true", help="sustituye lo que ya haya en --salida")
    args = parser.parse_args(argv)
    if args.orden == "dentro":
        inside(args.base, args.trabajo)
        return 0
    if args.orden == "comprobar":
        check_music()
        found = takes_missing(args.base)
        print("\n".join(found) or "Está todo: la música y los bancos.")
        return 1 if found else 0
    if not args.salida:
        parser.error("hacer necesita --salida")
    for name, got in make(args.base, args.salida, args.rehacer)["candidatas"].items():
        print(name, json.dumps({k: v for k, v in got.items() if k != "muestras"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
