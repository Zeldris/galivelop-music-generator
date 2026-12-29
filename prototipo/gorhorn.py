#!/usr/bin/env python3
"""El sonido de Gorhorn (P-1qyg5z, GVMG-91): tambores graves (dos candidatas), viento, efectos sueltos y una mezcla de 9 s sobre la muestra.

  python3 gorhorn.py comprobar [--base <carpeta>] [--audio <carpeta>]
  python3 gorhorn.py hacer --salida <carpeta> [--base <carpeta>] [--audio <carpeta>] [--video <mp4>] [--rehacer]

No es una entrega: elige la persona tras la Escucha. En la raíz de `--salida`, fuera del repo, solo `1-latido.mp4` y `2-hoguera.mp4` (el vídeo copiado sin
recodificar, con la mezcla); lo demás, en `pistas/`. 96 pulsos por minuto y 32 pulsos, sin melodía, voces ni platillos. Los tambores y el viento duran 20 s
y son circulares (lo que pasa del final vuelve al principio, o se funde con él); los efectos sueltos no: su cola queda al final. El motivo de los tres golpes
es el de la escena 2 de `entera.py`. Las grabaciones, de `fuentes.json`, con su huella comprobada. Sin limitador. Dirección y tiempos:
`docs/tasks/P-1qyg5z.md`.
"""
import argparse
import hashlib
import json
import math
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
import efectos  # noqa: E402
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
BANDS = ((20, 80), (80, 250), (250, 1000), (1000, 4000), (4000, 12000))
BANK_NAMES = ("vsco2", "vcsl")
VIDEO = Path.home() / "Desktop/images-social/galivelop/Tarkor/2027-01/muestra-escena-3.mp4"

# El viento: el tramo de la grabación dura los 20 s más el fundido que une el final con el principio.
XFADE_S, PRE_S = 4.0, 1.0            # `PRE_S`: lo que se lee antes de cada tramo, para que los filtros ya estén en marcha
AMBIENT = ("viento-desierto", 10.0, 34.0)
AMBIENT_LUFS = -28.0
# Efectos sueltos: (fuente, desde, hasta, entrada, salida, paso alto, paso bajo, capa). La capa: (fuente, desde, dB respecto a la principal).
EFFECTS = {
    "rafaga-arena": ("rafaga-duna", 108.6, 112.6, 1.4, 1.6, 120, 8000, ("viento-llano", 40.0, -14.0)),
    "plumas": ("pluma-roce", 6.4, 8.3, 0.25, 0.5, 400, 7000, None),
    "cuero": ("cuero-tension", 2.5, 5.8, 0.02, 0.4, 90, 6000, None),
    "trueno-lejano": ("trueno-lejano", 0.5, 16.5, 0.3, 4.0, 35, 450, None),
}
EFFECT_LEVEL_DB, EFFECT_CEILING_DB = -24.0, -6.0     # cada efecto suelto: sus 50 ms más fuertes, y su pico como mucho

# La mezcla de 9 s: la misma en las dos, cambiando los tambores.
MIX_S, MIX_LUFS = 9.0, -24.0
DRUMS_FROM_S = 12.47                  # compás 6 (12,5 s), con sitio para el golpe que la mano adelanta
MIX_IN_S, MIX_OUT_S = 0.02, 0.6
WIND_DB = -3.0                        # lo que se baja la pista del viento
MIX_EFFECTS = (("trueno-lejano", 0.6, -7.0), ("plumas", 1.15, -13.0), ("cuero", 3.4, -10.0), ("rafaga-arena", 3.2, -6.0))     # (efecto, segundo, dB)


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


def filtered(x, high, low, bells=()):
    """Paso alto y paso bajo suaves (12 dB por octava) y las campanas (Hz, dB, Q)."""
    from scipy.signal import butter, sosfilt
    chain = [butter(2, high, "high", fs=RATE, output="sos"), butter(2, low, "low", fs=RATE, output="sos")]
    for sos in chain + [sonido.biquad("campana", *bell) for bell in bells]:
        x = sosfilt(sos, x, axis=0)
    return x


def narrow_below(x, hz):
    """Estéreo solo por encima de `hz`: la diferencia entre los canales pasa por un paso alto."""
    import numpy as np
    from scipy.signal import butter, sosfilt
    middle, side = x.mean(1), sosfilt(butter(2, hz, "high", fs=RATE, output="sos"), (x[:, 0] - x[:, 1]) / 2)
    return np.stack([middle + side, middle - side], 1)


def crossfaded(x, size):
    """Bucle de `size` muestras: lo que sobra de `x` se funde con el principio a potencia constante, así que la vuelta sigue la grabación."""
    import numpy as np
    over = len(x) - size
    turn = np.linspace(0, np.pi / 2, over)[:, None]
    out = x[:size].copy()
    out[:over] = out[:over] * np.sin(turn) + x[size:] * np.cos(turn)
    return out


def levelled(x, window_s=4.0, amount=0.8):
    """Quita las subidas y bajadas lentas de un bucle: la ganancia sale de la potencia en `window_s`, mirada en redondo."""
    import numpy as np
    block = RATE // 10
    power = np.array([np.mean(x[i:i + block] ** 2) for i in range(0, len(x), block)]) + 1e-20
    reach = max(round(window_s * 10) // 2, 1)
    slow = np.mean([np.roll(power, k) for k in range(-reach, reach + 1)], 0)
    gain = (np.median(slow) / slow) ** (amount / 2)
    at = np.arange(len(gain)) * block + block / 2
    return x * np.interp(np.arange(len(x)), at, gain, period=len(x))[:, None]


def ambient(x):
    """El viento en bucle, con hueco para la voz; `x` empieza `PRE_S` antes del tramo. Arriba de 4,5 kHz hay sobre todo soplido constante de la grabación,
    y por debajo de 150 Hz los dos canales se anulan al sumar: ahí va en mono."""
    x = narrow_below(filtered(x, 45, 4500, ((450, 2.0, 0.7), (2200, -4.0, 0.8))), 150)[round(PRE_S * RATE):]
    return levelled(crossfaded(x[:SIZE + round(XFADE_S * RATE)], SIZE))


def faded(x, rise_s, fall_s):
    """Entrada y salida en coseno: empieza y acaba en cero."""
    import numpy as np
    x = x.copy()
    for seconds, way in ((rise_s, 1), (fall_s, -1)):
        n = round(seconds * RATE)
        ramp = np.sin(np.linspace(0, np.pi / 2, n))[:, None] ** 2
        part = slice(None, n) if way == 1 else slice(-n, None)
        x[part] *= ramp[::way]
    return x


def effect(name, x, under=None):
    """Un efecto suelto; `x` (y la capa `under`) empiezan `PRE_S` antes de su tramo."""
    import numpy as np
    _, start, end, rise, fall, high, low, layer = EFFECTS[name]
    pre, size = round(PRE_S * RATE), round((end - start) * RATE)
    out = filtered(x, high, low)[pre:pre + size]
    if layer:
        more = filtered(under, high, low)[pre:pre + size]
        out = out + more * np.sqrt(np.mean(out ** 2) / np.mean(more ** 2)) * 10 ** (layer[2] / 20)
    out = faded(out, rise, fall)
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

def cuts():
    """{nombre del recorte: (fuente, desde, hasta)} de lo que se lee de las grabaciones."""
    found = {"viento": AMBIENT}
    for name, (source, start, end, *_, layer) in EFFECTS.items():
        found[name] = (source, start, end)
        if layer:
            found[f"{name}-capa"] = (layer[0], layer[1], layer[1] + end - start)
    return found


def inside(base, work):
    import numpy as np
    from scipy.io import wavfile
    base, work, report = Path(base), Path(work), {}
    for name in CANDIDATES:
        used = {}
        mix = render(base, name, used)
        wavfile.write(work / f"{name}.f64.wav", RATE, mix)
        report[name] = {**measure(mix), "golpes": len(perform(name)), "muestras": {k: sorted(v) for k, v in used.items()}}
    def cut(name):
        return wavfile.read(work / f"corte-{name}.wav")[1].astype(np.float64)

    wind = ambient(cut("viento"))
    wavfile.write(work / "ambiente-viento.f64.wav", RATE, wind)
    report["ambiente-viento"] = measure(wind)
    for name, spec in EFFECTS.items():
        got = effect(name, cut(name), cut(f"{name}-capa") if spec[-1] else None)
        wavfile.write(work / f"{name}.f64.wav", RATE, got)
        report[name] = measure(got)
    (work / "medidas.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))


# --- En el anfitrión -------------------------------------------------------------------------------------------------------------------------

def outputs():
    """Lo que este módulo deja en `--salida`: lo único que `--rehacer` puede sustituir."""
    tracks = [*(f"tambores-{n}.{kind}" for n in CANDIDATES for kind in ("wav", "json")), *(f"mezcla-{n}.wav" for n in CANDIDATES),
              "ambiente-viento.wav", *(f"{n}.wav" for n in EFFECTS), "medidas.json", "fuentes.json", "licencia.txt"]
    return {"pistas", *(f"pistas/{t}" for t in tracks), *(f"{i}-{n}.mp4" for i, n in enumerate(CANDIDATES, 1))}


def old_outputs():
    """Lo que dejaba antes, todo en la raíz: también se puede sustituir."""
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
    there = {str(p.relative_to(out)) for p in out.rglob("*")}
    foreign = sorted(there - outputs() - old_outputs())
    if foreign:
        raise SystemExit(f"en {out} hay cosas que no son de gorhorn.py ({', '.join(foreign)}): no se toca, elige otra en --salida")
    if there and not redo:
        raise SystemExit(f"en {out} ya hay candidatas: para sustituirlas, --rehacer")


def recordings(audio, catalogue):
    """({fuente: ruta}, fallos) de las grabaciones que se usan, comprobando que cada una es la del catálogo."""
    found, problems = {}, []
    for source in sorted({c[0] for c in cuts().values()}):
        entry = catalogue["fuentes"].get(source)
        path = Path(audio) / entry["archivo"] if entry else None
        if entry is None:
            problems.append(f"«{source}» no está en el catálogo")
        elif not path.is_file() or procedencia.file_hash(path) != entry["sha256"]:
            problems.append(f"{path}: falta o no es la grabación del catálogo")
        else:
            found[source] = path
    return found, problems


def mix(layers, out):
    """Suma [(wav, dB, segundo en que entra, segundo de la pista desde el que se lee)] en `MIX_S` segundos de 32 bits; una pista leída desde más allá de 0 da la vuelta."""
    size = round(MIX_S * RATE)
    args, chains = [], []
    for i, (wav, gain, at, start) in enumerate(layers):
        first = round(start * RATE)
        args += [*(("-stream_loop", "1") if start else ()), "-i", wav]
        chains.append(f"[{i}:a]atrim=start_sample={first}:end_sample={first + size},asetpts=PTS-STARTPTS,volume={gain:.3f}dB:precision=double,"
                      f"adelay={round(at * RATE)}S:all=1[p{i}]")
    names = "".join(f"[p{i}]" for i in range(len(layers)))
    chains.append(f"{names}amix=inputs={len(layers)}:normalize=0:duration=longest,apad=whole_len={size},atrim=end_sample={size},"
                  f"afade=t=in:d={MIX_IN_S},afade=t=out:st={MIX_S - MIX_OUT_S}:d={MIX_OUT_S}:curve=qsin[a]")
    arreglos.ffmpeg(*args, "-filter_complex", ";".join(chains), "-map", "[a]", "-ar", RATE, "-c:a", "pcm_f32le", out)


def clean(wav, final="cola"):
    """Falla si `defectos.py` encuentra algo en el WAV."""
    problems, _ = defectos.defect_problems(wav, {"silencios": [], "final": final}, eco.read_pcm(wav), None)
    if problems:
        raise SystemExit(f"{wav.name}: " + "; ".join(problems))


def write24(source, wav, gain):
    arreglos.ffmpeg("-i", source, "-af", f"volume={gain:.3f}dB:precision=double", "-ar", RATE, "-c:a", "pcm_s24le", wav)


def make(base, out, redo=False, audio=procedencia.BASE, video=VIDEO, catalogue=None):
    check_music()
    check_folder(out, redo)
    catalogue = catalogue or procedencia.load()
    found = takes_missing(base)
    paths, problems = recordings(audio, catalogue)
    if not Path(video).is_file():
        problems.append(f"falta el vídeo: {video}")
    if found or problems:
        raise SystemExit("No se puede tocar; instálalo como dice motor/muestreado.md:\n- " + "\n- ".join(found + problems))
    base, out, video = Path(base).resolve(), Path(out).resolve(), Path(video).resolve()
    seen = procedencia.file_hash(video)
    (base / "trabajo").mkdir(exist_ok=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    work, new = Path(tempfile.mkdtemp(dir=base / "trabajo", prefix="gorhorn-")), Path(tempfile.mkdtemp(dir=out.parent, prefix=".nuevas-"))
    try:
        for name, (source, start, end) in cuts().items():
            arreglos.ffmpeg("-ss", start - PRE_S if start >= PRE_S else 0, "-i", paths[source], "-af",
                            f"adelay={round(max(PRE_S - start, 0) * RATE)}S:all=1,atrim=end_sample={round((end - start + PRE_S) * RATE)}",
                            "-ac", 2, "-ar", RATE, "-c:a", "pcm_f32le", work / f"corte-{name}.wav")
        subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{base}:{base}:ro", "-v", f"{work}:{work}", "-v",
                        f"{Path(__file__).resolve().parent}:/p:ro", sonido.IMAGE, "python3", "-I", "/p/gorhorn.py", "dentro", "--base", str(base),
                        "--trabajo", str(work)], check=True)
        card = fill(work, new, catalogue, video)
        if procedencia.file_hash(video) != seen:
            raise SystemExit(f"{video} ha cambiado durante el montaje")
        new.chmod(0o755)
        check_folder(out, redo)        # otra vez: en lo que dura el render puede haber llegado algo ajeno
        tribu.swap(new, out)
        return card
    finally:
        shutil.rmtree(work, ignore_errors=True)
        shutil.rmtree(new, ignore_errors=True)


def fill(work, new, catalogue, video):
    """Escribe en `new` las pistas, las mezclas, los vídeos y las fichas, con lo que dejó el contenedor en `work`."""
    tracks = new / "pistas"
    tracks.mkdir()
    report = json.loads((work / "medidas.json").read_text())
    used = {name: sorted({source for key, (source, *_) in cuts().items() if key in (name, f"{name}-capa")}, key=list(catalogue["fuentes"]).index)
            for name in EFFECTS}
    used["ambiente-viento"] = [AMBIENT[0]]
    banks = [bank for bank in catalogue["fuentes"] if bank in BANK_NAMES]
    target, gains = sonido.shared_gain({n: sonido.loudness(work / f"{n}.f64.wav") for n in CANDIDATES}, LUFS)
    card = {"limitador": "no hay", "semilla": sonido.SEED, "objetivo_lufs": round(target, 1), "candidatas": {}, "pistas": {}, "mezcla": {}}
    pieces = {}

    def piece(wav, sources):
        pieces[wav.stem] = {"sha256": hashlib.sha256(wav.read_bytes()).hexdigest(), "fuentes": sources, "composicion": procedencia.OWN}
        return pieces[wav.stem]

    def looped(wav, goal):
        """Comprueba una pista de 20 s que se repite; devuelve su volumen y sus medidas."""
        final = sonido.loudness(wav)
        frames = len(eco.read_pcm(wav)) // 6
        if frames != SIZE or final["pico"] > sonido.PEAK or abs(final["lufs"] - goal) > 0.3:
            raise SystemExit(f"{wav.stem}: {frames} muestras y {final}; tienen que ser {SIZE}, {sonido.PEAK} dBTP o menos y {goal:.1f} LUFS ±0,3")
        problems, measures = seam(wav)
        if problems:
            raise SystemExit(f"{wav.stem}: " + "; ".join(problems))
        return {**final, **measures, **report[wav.stem.removeprefix("tambores-")]}

    for name, candidate in CANDIDATES.items():
        wav = tracks / f"tambores-{name}.wav"
        write24(work / f"{name}.f64.wav", wav, gains[name])
        card["candidatas"][name] = looped(wav, target)
        data = {"archivo": wav.name, "segundos": SECONDS, "muestras": SIZE, "pulsos_por_minuto": BPM, "bucle": True, "que": candidate["que"],
                **piece(wav, banks)}
        (tracks / f"tambores-{name}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
    wind = tracks / "ambiente-viento.wav"
    goal, gain = sonido.shared_gain({"v": sonido.loudness(work / "ambiente-viento.f64.wav")}, AMBIENT_LUFS)
    write24(work / "ambiente-viento.f64.wav", wind, gain["v"])
    card["pistas"]["ambiente-viento"] = looped(wind, goal)
    piece(wind, used["ambiente-viento"])
    for name in EFFECTS:
        wav = tracks / f"{name}.wav"
        peak, level = efectos.measure(efectos.samples(work / f"{name}.f64.wav"))
        write24(work / f"{name}.f64.wav", wav, min(EFFECT_LEVEL_DB - level, EFFECT_CEILING_DB - peak))
        clean(wav)
        peak, level = efectos.measure(efectos.samples(wav))
        card["pistas"][name] = {"segundos": round(len(eco.read_pcm(wav)) / 6 / RATE, 3), "pico_dbfs": round(peak, 1), "nivel_50ms_dbfs": round(level, 1),
                                **report[name]}
        piece(wav, used[name])
    for number, name in enumerate(CANDIDATES, 1):
        drums = (tracks / f"tambores-{name}.wav", 0.0, 0.0, DRUMS_FROM_S)
        air = (wind, WIND_DB, 0.0, 0.0)
        raw = work / f"mezcla-{name}.f32.wav"
        mix([drums, air] + [(tracks / f"{e}.wav", db, at, 0.0) for e, at, db in MIX_EFFECTS], raw)
        got = sonido.loudness(raw)
        gain = min(MIX_LUFS - got["lufs"], sonido.PEAK - 0.2 - got["pico"])
        wav = tracks / f"mezcla-{name}.wav"
        write24(raw, wav, gain)
        clean(wav)
        out = new / f"{number}-{name}.mp4"
        arreglos.ffmpeg("-i", video, "-i", wav, "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "320k", "-movflags", "+faststart", out)
        final, aac = sonido.loudness(wav), sonido.loudness(out)
        if final["pico"] > sonido.PEAK or aac["pico"] > sonido.PEAK or abs(final["lufs"] - MIX_LUFS) > 1:
            raise SystemExit(f"mezcla {name}: {final} y en el mp4 {aac}; tienen que ser {MIX_LUFS} LUFS ±1 y {sonido.PEAK} dBTP o menos")
        alone = {}
        for key, layer in (("tambores", drums), ("viento", air)):
            mix([layer], work / "sola.wav")
            alone[key] = sonido.loudness(work / "sola.wav")["lufs"]
        card["mezcla"][name] = {**final, "pico_mp4": aac["pico"], **measure_wav(wav, work), "ganancia_db": round(gain, 2),
                                "tambores_lufs": round(alone["tambores"] + gain, 1), "viento_lufs": round(alone["viento"] + gain, 1),
                                "viento_bajo_tambores_db": round(alone["tambores"] - alone["viento"], 1)}
        mixed = banks + [s for s in catalogue["fuentes"] if s in {x for u in used.values() for x in u}]
        piece(wav, mixed)
    everything = {s for p in pieces.values() for s in p["fuentes"]}
    delivery = {"piezas": pieces, "creditos": procedencia.credits(everything, catalogue)}
    found, _ = procedencia.delivery_problems(delivery, catalogue)
    if found:
        raise SystemExit("procedencia:\n- " + "\n- ".join(found))
    card["efectos_en_la_mezcla"] = [{"efecto": e, "segundo": at, "db": db} for e, at, db in MIX_EFFECTS]
    (tracks / "fuentes.json").write_text(json.dumps(delivery, ensure_ascii=False, indent=1) + "\n")
    (tracks / "medidas.json").write_text(json.dumps(card, ensure_ascii=False, indent=1) + "\n")
    (tracks / "licencia.txt").write_text(efectos.licence(pieces, catalogue).replace(
        "Efectos montados en el taller a partir de grabaciones CC0", "Sonido montado en el taller con bancos y grabaciones CC0"), encoding="utf-8")
    return card


def measure_wav(wav, work):
    """Bandas y pérdida en mono de un WAV, en el anfitrión y sin numpy: la pérdida y cada banda salen del medidor `astats` de ffmpeg."""
    def power(chain):
        text = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(wav), "-af", f"{chain}astats=measure_perchannel=none", "-f", "null", "-"],
                              capture_output=True, text=True, check=True).stderr
        return 10 ** (float(text.rsplit("RMS level dB:", 1)[1].split()[0]) / 10)

    total = power("aformat=sample_fmts=dblp,")
    band = "aformat=sample_fmts=dblp,highpass=f={0}:r=f64,highpass=f={0}:r=f64,lowpass=f={1}:r=f64,lowpass=f={1}:r=f64,"
    return {"bandas": {f"{a}-{b}": round(10 * math.log10(power(band.format(a, b)) / total + 1e-12), 1) for a, b in BANDS},
            "perdida_en_mono_db": round(10 * math.log10(total / power("aformat=sample_fmts=dblp,pan=mono|c0=0.5*c0+0.5*c1,")), 1)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("orden", choices=("comprobar", "hacer", "dentro"))
    parser.add_argument("--base", default=str(sonido.BASE))
    parser.add_argument("--salida")
    parser.add_argument("--audio", default=str(procedencia.BASE), help="la carpeta de las grabaciones")
    parser.add_argument("--video", default=str(VIDEO))
    parser.add_argument("--trabajo")
    parser.add_argument("--rehacer", action="store_true", help="sustituye lo que ya haya en --salida")
    args = parser.parse_args(argv)
    if args.orden == "dentro":
        inside(args.base, args.trabajo)
        return 0
    if args.orden == "comprobar":
        check_music()
        found = takes_missing(args.base) + recordings(args.audio, procedencia.load())[1]
        print("\n".join(found) or "Está todo: la música y los bancos.")
        return 1 if found else 0
    if not args.salida:
        parser.error("hacer necesita --salida")
    card = make(args.base, args.salida, args.rehacer, args.audio, args.video)
    for group in ("candidatas", "pistas", "mezcla"):
        for name, got in card[group].items():
            print(group, name, json.dumps({k: v for k, v in got.items() if k != "muestras"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
