#!/usr/bin/env python3
"""El sonido de marca de P-afnkdj (GVMG-5): un motivo propio de cuatro notas sobre un fondo grabado. La entrada, en tres candidatas, y el cierre.

  python3 marca.py comprobar [--base <carpeta>] [--ambiente <carpeta>]
  python3 marca.py hacer entrada --salida <carpeta> [--video <mp4>] [--base <carpeta>] [--ambiente <carpeta>] [--rehacer]
  python3 marca.py hacer faro --salida <carpeta> [--video <mp4>] [--base <carpeta>] [--ambiente <carpeta>] [--rehacer]
  python3 marca.py hacer cierre --salida <carpeta> [--video <mp4>] [--sobre <mp4> ...] [--base <carpeta>] [--ambiente <carpeta>] [--rehacer]

No es una entrega: aprueba la persona tras la Escucha. De las candidatas eligió `entrada-1` (Q-25); los dos cierres siguen a su frase y la resuelven en
do. De cada pieza salen la mezcla, el motivo y el fondo, que sumados dan la mezcla; con `--video` (la muestra muda), también montada sobre la imagen, y
con `--sobre` (vídeos con su sonido), el cierre de 8 s sumado a su final. `--salida` va fuera del repo.
Instrumentos, sala y mezcla: los de `sonido.py`. De dónde salen las grabaciones del fondo: `motor/muestreado.md`.
"""
import argparse
import array
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))     # dentro de la imagen se corre con -I
import arreglos  # noqa: E402
import sonido  # noqa: E402

PEAK = -1.0                           # dBTP de la mezcla; sin limitador: si el pico no cabe, se para
SCALE = {0, 2, 4, 5, 7, 9, 11}        # do mayor
AMBIENT = sonido.BASE.parent / "ambiente"

SOURCES = {
    "olas": {"archivo": "aporee_45977_52245.wav", "sha256": "ed0aedbeafa3437e64b11134bf47c3de4283ce9cc67becc52a0b6c087c81381e",
             "que": "Waves at Praia de Seaia (Malpica, A Coruña)", "autor": "Nicolas Germain", "url": "https://archive.org/details/aporee_45977_52245",
             "licencia": "Public Domain Mark 1.0"},
    "gaviota": {"archivo": "aporee_53971_61695.mp3", "sha256": "a36c6c5ad3e7c584e9d53610454a6c4006301d210030e44c0bfcb9e189bf8e44",
                "que": "Gulls, 2am King St (Aldeburgh, Reino Unido)", "autor": "david.j.pitt", "url": "https://archive.org/details/aporee_53971_61695",
                "licencia": "Public Domain Mark 1.0"},
}

# Los tiempos de cada forma, en segundos y con la cola incluida en `dura`. `apoyo`: en qué segundo cae la última nota del motivo, y `quieto`, el tramo
# donde se compara con el fondo. `entra` y `sale`: los fundidos del fondo; el motivo solo lleva el del final.
# `mar`: desde qué segundo de la grabación, y los dB que queda bajo el motivo quieto, medido en el tramo dado. `ola`: en qué segundo rompe, si rompe.
# `gaviotas`: (desde, hasta) de la grabación, en qué segundo empieza, dB bajo el motivo quieto y posición. `imagen`: en qué segundo de la muestra empieza.
FORMS = {
    "entrada": {"dura": 3.2, "apoyo": 1.72, "quieto": (1.65, 2.4), "entra": 0.35, "sale": 0.42, "despliega": 0.02, "lufs": -18.0,
                "mar": {"desde": 117.2, "bajo": 9.0, "medido": (1.65, 2.4)}, "ola": 2.75, "gaviotas": ((39.7, 40.95, 0.3, 15.0, 0.45),), "imagen": 0},
    # La ola que rompe al acabar la entrada es la que baja aquí.
    "cierre-6": {"dura": 6.0, "apoyo": 3.9, "quieto": (3.83, 4.58), "entra": 0.12, "sale": 0.7, "despliega": 0.05, "lufs": -20.5,
                 "mar": {"desde": 119.45, "bajo": 4.5, "medido": (0.35, 0.65)}, "ola": 0.5,
                 "gaviotas": ((39.7, 40.95, 0.75, 15.0, 0.45), (42.9, 44.0, 1.75, 19.0, -0.35)), "imagen": 3.2},
    # Sin ola: entra debajo del final de la voz. El mar, un tramo en calma que crece un poco hacia el apoyo.
    "cierre-8": {"dura": 8.0, "apoyo": 4.1, "quieto": (4.03, 4.78), "entra": 0.6, "sale": 0.8, "despliega": 0.05, "lufs": -20.0,
                 "mar": {"desde": 110.5, "bajo": 8.0, "medido": (2.5, 4.0)}, "ola": None, "gaviotas": ((39.7, 40.95, 0.25, 15.0, 0.45),), "imagen": None},
    # La entrada para la imagen de 5 s del faro (P-tdb30k): `entrada-1` 1,18 s más tarde, con la última nota cuando el nombre ya está quieto. La ola es la
    # misma de la grabación, algo más tarde dentro de la subida de la imagen; el mar empieza antes y se mide sobre el mismo trozo.
    "faro": {"dura": 5.0, "apoyo": 2.9, "quieto": (2.83, 3.58), "entra": 0.35, "sale": 0.42, "despliega": 0.02, "lufs": -18.0,
             "mar": {"desde": 115.75, "bajo": 9.0, "medido": (3.1, 3.85)}, "ola": 4.2, "gaviotas": ((39.7, 40.95, 0.6, 15.0, 0.45),), "imagen": 0},
}
FAMILIES = {"entrada": "candidatas_de_entrada", "cierre": "cierres", "faro": "entrada_del_faro"}      # lo que se hace de una vez, y su nombre en la ficha
CHOSEN = "entrada-1"
TRIAL_S = 16                          # s del final de un vídeo en los que se prueba el cierre
SUM_LSB = 3                           # LSB de 24 bits que puede separar la mezcla de motivo + fondo: lo que deja el redondeo

# `motivo`: (nota, segundo). La última es la de apoyo. `debajo`: lo que suena con ella: (voz, nota); `antes`: lo que suena antes: (voz, nota, segundo).
# `fuerzas`: una por nota del motivo; sin ellas, `FORCE` y `LAST_FORCE`. En los cierres compensan que el arpa tiene el sol 4 grabado más fuerte.
# `partes`: (voz, instrumento, dB, posición); una voz puede salir dos veces, doblada por otro instrumento.
MOTIFS = {
    "entrada-1": {
        "forma": "entrada",
        "que": "Sube y se abre: sol, do, si, mi. Arpa de concierto, con el contrabajo debajo de la última nota",
        "motivo": ((67, 0.82), (72, 1.12), (71, 1.42), (76, 1.72)), "debajo": (("acorde", 55), ("acorde", 60), ("grave", 36)),
        "partes": (("motivo", "arpa", 0, -0.05), ("acorde", "arpa", -8, 0.1), ("grave", "contrabajo pizz.", -7, 0.0)),
    },
    "entrada-2": {
        "forma": "entrada",
        "que": "Va y vuelve: mi, la, re, do. Piano, con el arpa doblándolo por debajo",
        "motivo": ((76, 0.72), (69, 1.05), (74, 1.38), (72, 1.72)), "debajo": (("acorde", 52), ("acorde", 55), ("grave", 48), ("grave", 36)),
        "partes": (("motivo", "piano", 0, 0.05), ("motivo", "arpa", -9, -0.15), ("acorde", "piano", -9, 0.0), ("grave", "piano", -6, 0.0)),
    },
    "entrada-3": {
        "forma": "entrada",
        "que": "Baja y se posa: la, sol, re, mi. Arpa celta, con piano y contrabajo debajo de la última nota",
        "motivo": ((81, 0.86), (79, 1.09), (74, 1.32), (76, 1.72)), "debajo": (("acorde", 60), ("acorde", 67), ("grave", 36)),
        "partes": (("motivo", "arpa celta", 0, -0.1), ("acorde", "piano", -9, 0.1), ("grave", "contrabajo pizz.", -7, 0.0)),
    },
    # Los dos cierres siguen a la entrada: su frase al mismo pulso, sin nada debajo y entrando más flojo, y re y do más anchos (la persona, 2026-12-28: los de
    # antes no armonizaban con ella y sonaban tropezados). En el de 8 s el mi cae con el acorde final de la música de P-h7jkhy (3,1 s), que está en do.
    "cierre-6": {
        "forma": "cierre-6", "que": "La frase de la entrada, más floja, que sigue por re y se posa en do. Arpa de concierto y contrabajo",
        "motivo": ((67, 1.9), (72, 2.2), (71, 2.5), (76, 2.8), (74, 3.35), (72, 3.9)),
        "fuerzas": (36, 48, 50, 56, 60, 66), "debajo": (("grave", 36), ("acorde", 55), ("acorde", 60), ("acorde", 64)),
        "partes": (("motivo", "arpa", 0, -0.05), ("acorde", "arpa", -8, 0.1), ("grave", "contrabajo pizz.", -7, 0.0)),
    },
    "cierre-8": {
        "forma": "cierre-8", "que": "El mismo cierre, algo más tranquilo, para ir sobre el final de la música de la presentación",
        "motivo": ((67, 2.2), (72, 2.5), (71, 2.8), (76, 3.1), (74, 3.6), (72, 4.1)),
        "fuerzas": (36, 48, 50, 56, 60, 66), "debajo": (("grave", 36), ("acorde", 55), ("acorde", 60), ("acorde", 64)),
        "partes": (("motivo", "arpa", 0, -0.05), ("acorde", "arpa", -8, 0.1), ("grave", "contrabajo pizz.", -7, 0.0)),
    },
}
MOTIFS["faro-5"] = {**MOTIFS[CHOSEN], "forma": "faro", "que": "La entrada elegida, con los tiempos de la imagen de 5 s del faro",
                    "motivo": tuple((n, round(at + 1.18, 2)) for n, at in MOTIFS[CHOSEN]["motivo"])}
FORCE, LAST_FORCE, UNDER_FORCE = 64, 74, 58
HOME = {0, 4, 7}                      # el acorde de do: en el cierre, lo que no es suyo se apaga al llegar el apoyo


def family(kind):
    return {name: spec for name, spec in MOTIFS.items() if name.startswith(f"{kind}-")}


def perform(name):
    """{voz: [(nota, fuerza, inicio, fin)]}: todo sigue sonando hasta el final, como un arpa que nadie apaga; el acorde entra desplegado.

    En los cierres el arpa sí apaga, al posarse, las notas que no son del acorde: si no, el si y el re seguirían rozando con el do."""
    spec = MOTIFS[name]
    form = FORMS[spec["forma"]]
    land, stop, closing = form["apoyo"], form["dura"] + 0.5, spec["forma"].startswith("cierre")

    def end(note, at):
        return land + 0.05 if closing and at < land and note % 12 not in HOME else stop
    forces = spec.get("fuerzas") or (FORCE,) * (len(spec["motivo"]) - 1) + (LAST_FORCE,)
    played = {"motivo": [(n, force, at, end(n, at)) for (n, at), force in zip(spec["motivo"], forces, strict=True)]}
    for voice, note, at in spec.get("antes", ()):
        played.setdefault(voice, []).append((note, UNDER_FORCE, at, end(note, at)))
    for i, (voice, note) in enumerate(sorted(spec["debajo"], key=lambda x: x[1])):
        played.setdefault(voice, []).append((note, UNDER_FORCE, land + form["despliega"] * i, stop))
    return {voice: sonido.damped(notes) for voice, notes in played.items()}


def steps(notes):
    return tuple(b - a for a, b in zip(notes, notes[1:]))


def check_motifs(motifs=None):
    """Lo que pide el encargo, sobre las notas escritas."""
    motifs = MOTIFS if motifs is None else motifs
    shapes, brand = {}, [n for n, _ in motifs[CHOSEN]["motivo"]]
    for name, spec in motifs.items():
        notes, times = zip(*spec["motivo"])
        form = FORMS[spec["forma"]]
        land, (first, last) = form["apoyo"], form["quieto"]
        closing = spec["forma"].startswith("cierre")
        if not closing:
            if not 3 <= len(notes) <= 4:
                raise SystemExit(f"{name}: el motivo tiene {len(notes)} notas y se piden tres o cuatro")
            if spec["forma"] != "entrada" and list(notes) != brand:
                raise SystemExit(f"{name}: tiene que llevar las notas de {CHOSEN}")
        elif list(notes[:len(brand)]) != brand:
            raise SystemExit(f"{name}: el cierre tiene que empezar con el motivo de {CHOSEN}")
        elif notes[-1] % 12 or min(n for _, n in spec["debajo"]) % 12:
            raise SystemExit(f"{name}: el cierre tiene que resolver en do, arriba y en el bajo")
        if times[-1] != land or not first <= land <= last or list(times) != sorted(set(times)):
            raise SystemExit(f"{name}: la última nota tiene que ser la de apoyo, en {land} s, y las otras ir antes y en orden")
        strange = [n for n in (*notes, *(n for _, n, *_ in (*spec.get("antes", ()), *spec["debajo"]))) if n % 12 not in SCALE]
        if strange:
            raise SystemExit(f"{name}: notas fuera de do mayor: {strange}")
        if spec["forma"] == "entrada":
            if steps(notes) in shapes:
                raise SystemExit(f"{name} es el mismo motivo que {shapes[steps(notes)]}")
            shapes[steps(notes)] = name


def problems(base, ambient):
    reach = {}
    for name, spec in MOTIFS.items():
        played = perform(name)
        for voice, instrument, *_ in spec["partes"]:
            reach.setdefault(instrument, set()).update(n for n, *_ in played[voice])
    found = sonido.missing(base, works=[], reach=reach, any_layer=True)
    for name, source in SOURCES.items():
        path = Path(ambient) / source["archivo"]
        if not path.is_file():
            found.append(f"falta la grabación «{name}»: {path} ({source['url']})")
        elif hashlib.sha256(path.read_bytes()).hexdigest() != source["sha256"]:
            found.append(f"la grabación «{name}» no es la apuntada (otra huella): {path}")
    return found


# --- Dentro de la imagen -----------------------------------------------------------------------------------------------------------------------

def rms(x, a, b):
    """dB de `x` entre los segundos a y b, sumando la energía de los dos canales."""
    import numpy as np
    return float(10 * np.log10(np.mean(x[int(a * sonido.RATE):int(b * sonido.RATE)] ** 2) + 1e-12))


def fades(form):
    """Los fundidos del fondo: entra desde el silencio y se apaga con la imagen."""
    import numpy as np
    n, into, out = round(form["dura"] * sonido.RATE), int(form["entra"] * sonido.RATE), int(form["sale"] * sonido.RATE)
    ramp = np.ones(n)
    ramp[:into] = np.sin(np.linspace(0, np.pi / 2, into)) ** 2
    ramp[-out:] = np.cos(np.linspace(0, np.pi / 2, out)) ** 2
    return ramp[:, None]


def background(work, hall, kind):
    """(olas, [gaviotas]) de una forma, enteras. Las olas, sin su grave y menos anchas (de origen casi se anulan en mono); las gaviotas, filtradas y con
    sala: lejos."""
    import numpy as np
    from scipy.signal import butter, fftconvolve, sosfilt
    form = FORMS[kind]
    n = round(form["dura"] * sonido.RATE)
    _, sea = sonido.load(work / f"{kind}-olas.wav")
    sea = sosfilt(butter(2, 90, "high", fs=sonido.RATE, output="sos"), sea, axis=0)
    sea = sosfilt(sonido.biquad("agudos", 5000, -3.0, 0.7), sea, axis=0)[-n:]
    middle, side = sea.mean(1), (sea[:, 0] - sea[:, 1]) / 2 * 0.5
    sea = np.stack([middle + side, middle - side], 1)
    gulls = []
    for i, (*_, start, _, pan) in enumerate(form["gaviotas"]):
        _, gull = sonido.load(work / f"{kind}-gaviota-{i}.wav")
        dry = sosfilt(butter(4, [1000, 3500], "band", fs=sonido.RATE, output="sos"), gull.mean(1))
        edge = int(0.08 * sonido.RATE)
        dry[:edge] *= np.linspace(0, 1, edge)
        dry[-edge:] *= np.linspace(1, 0, edge)
        line = np.zeros(n)
        at = int(start * sonido.RATE)
        line[at:at + len(dry)] = dry[:n - at]
        wet = np.stack([fftconvolve(line, hall[:, c])[:n] for c in (0, 1)], 1)
        wet *= np.sqrt(np.mean(line ** 2) / np.mean(wet ** 2))
        angle = (pan + 1) * np.pi / 4
        gulls.append(0.5 * line[:, None] * [np.cos(angle), np.sin(angle)] + wet)
    return sea, gulls


def inside(base, work, kind):
    import numpy as np
    from scipy.io import wavfile
    base, work = Path(base), Path(work)
    hall, facts, behinds = sonido.room(), {}, {}
    report = {"piezas": {}, "partes_sueltas": {}}
    for name, spec in family(kind).items():
        form = FORMS[spec["forma"]]
        length, quiet, sea_of = form["dura"], form["quieto"], form["mar"]
        if spec["forma"] not in behinds:
            behinds[spec["forma"]] = background(work, hall, spec["forma"])
        sea, gulls = behinds[spec["forma"]]
        used, played = {}, perform(name)
        notes = [played[voice] for voice, *_ in spec["partes"]]
        motif = sonido.mix_parts(base, work, name, spec["partes"], notes, hall, -13, length, facts, used, report["partes_sueltas"],
                                 low=("grave",), tail_s=form["sale"], measure_width=sonido.WIDTH, pad=True)
        level = rms(motif, *quiet)
        behind = sea * 10 ** ((level - sea_of["bajo"] - rms(sea, *sea_of["medido"])) / 20)
        for gull, (*_, start, under, _) in zip(gulls, form["gaviotas"]):
            behind = behind + gull * 10 ** ((level - under - rms(gull, start, start + 1.2)) / 20)
        behind = behind * fades(form)
        for part, x in (("motivo", motif), ("fondo", behind), ("mezcla", motif + behind)):
            wavfile.write(work / f"{name}-{part}.f32.wav", sonido.RATE, x.astype(np.float32))
        mix = motif + behind
        mono = mix.mean(1)
        report["piezas"][name] = {
            "bandas": sonido.shares(mix, sonido.RATE), "bandas_motivo": sonido.shares(motif, sonido.RATE),
            "motivo_sobre_fondo_db": round(level - rms(behind, *quiet), 1), "apoyo_sobre_el_total_db": round(level - rms(mix, 0, length), 1),
            "ola_bajo_el_apoyo_db": round(level - rms(behind, form["ola"] - 0.15, form["ola"] + 0.15), 1) if form["ola"] else None,
            "pierde_en_mono_db": round(float(10 * np.log10(np.mean(mix ** 2) / np.mean(mono ** 2))), 1),
            "ultimos_20_ms_db": round(rms(mix, length - 0.02, length) - rms(mix, 0, length), 1),
            "nivel_cada_0_2_s_db": [round(rms(mix, i / 5, (i + 1) / 5) - rms(mix, 0, length), 1) for i in range(round(length * 5))],
            "muestras": {k: sorted(v) for k, v in used.items()}}
    (work / "medidas.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))


# --- En el anfitrión ---------------------------------------------------------------------------------------------------------------------------

def check_audio(name, seconds, level, form):
    if abs(seconds - form["dura"]) > 0.0005 or level["pico"] > PEAK or abs(level["lufs"] - form["lufs"]) > 0.3:
        raise SystemExit(f"{name}: {seconds} s, {level}; tenían que ser {form['dura']} s, {form['lufs']} LUFS ±0,3 y {PEAK} dBTP como mucho, sin limitador")


def samples(path):
    """Las muestras de un WAV de 24 bits, en enteros de 32 (las de 24, por 256). Sin numpy: fuera de la imagen no lo hay."""
    with wave.open(str(path), "rb") as wav:
        if wav.getsampwidth() != 3:
            raise SystemExit(f"{path}: no es de 24 bits")
        raw = wav.readframes(wav.getnframes())
    wide = bytearray(len(raw) // 3 * 4)
    wide[1::4], wide[2::4], wide[3::4] = raw[0::3], raw[1::3], raw[2::3]
    found = array.array("i", bytes(wide))
    if sys.byteorder == "big":
        found.byteswap()
    return found


def check_sum(folder, name):
    """Para si, en los WAV que se entregan, motivo + fondo no da la mezcla."""
    mix, motif, behind = (samples(Path(folder) / f"{name}{end}.wav") for end in ("", "-motivo", "-fondo"))
    if not len(mix) == len(motif) == len(behind):
        raise SystemExit(f"{name}: mezcla, motivo y fondo no duran lo mismo")
    worst = max((abs(a + b - m) for m, a, b in zip(mix, motif, behind)), default=0) / 256
    if worst > SUM_LSB:
        raise SystemExit(f"{name}: motivo + fondo no suman la mezcla: se separan {worst:.0f} LSB de 24 bits y el máximo son {SUM_LSB}")


def outputs(kind, out):
    """Los audios y vídeos que hay en `out` de las piezas de la familia."""
    ends = (".wav", ".mp4", "-*.wav", "-*.mp4")
    return [path for name in family(kind) for end in ends for path in sorted(Path(out).glob(f"{name}{end}"))]


def check_no_folders(out, kind):
    """`swap` aparta y borra lo que case con una salida: una carpeta con ese nombre se llevaría lo que tenga dentro."""
    folders = [p for p in outputs(kind, out) if p.is_dir() and not p.is_symlink()]
    if folders:
        inside = sorted(str(p.relative_to(out)) for folder in folders for p in (folder, *folder.rglob("*")))
        raise SystemExit(f"en {out} hay cosas que no son de marca.py ({', '.join(inside)}): elige otra carpeta en --salida")


def check_folder(out, kind, redo=False):
    """No pisa la ficha de otra cosa y, sin `redo`, tampoco lo ya hecho (ni sus audios, aunque falte la ficha)."""
    path = Path(out) / "fuentes.json"
    if path.exists():
        try:
            card = json.loads(path.read_text())
        except ValueError:
            card = None
        if not isinstance(card, dict) or FAMILIES[kind] not in card:
            raise SystemExit(f"{path} no es una ficha de «marca.py hacer {kind}»: elige otra carpeta en --salida")
    check_no_folders(Path(out), kind)
    if not redo and (path.exists() or outputs(kind, out)):
        raise SystemExit(f"en {out} ya hay salidas de «marca.py hacer {kind}»: para sustituirlas, --rehacer")


def swap(new, out, kind):
    """Cambia las salidas de la familia en `out` por las de `new`, la ficha la última. Si algo falla, quedan las de antes."""
    check_no_folders(out, kind)        # otra vez: en lo que dura el render puede haber llegado una
    before = [p for p in (out / "fuentes.json", *outputs(kind, out)) if p.exists()]
    # Fuera de la carpeta temporal de `new`: si tampoco se pudieran devolver, no se borran con ella.
    old = Path(tempfile.mkdtemp(dir=out, prefix=".viejas-"))
    moved = []
    try:
        for path in before:
            path.replace(old / path.name)
            moved.append((path, old / path.name))
        for path in sorted(new.iterdir(), key=lambda p: (p.name == "fuentes.json", p.name)):
            path.replace(out / path.name)
            moved.append((path, out / path.name))
    except BaseException:
        for origin, target in reversed(moved):
            target.replace(origin)
        old.rmdir()
        raise
    shutil.rmtree(old, ignore_errors=True)


def cut_sources(ambient, work, kinds):
    """El trozo de cada grabación, a 48 kHz. Las olas llevan 1 s de más delante, que se quita tras filtrar."""
    for kind in kinds:
        form = FORMS[kind]
        cuts = [("olas", "olas", form["mar"]["desde"] - 1, form["dura"] + 1)]
        cuts += [(f"gaviota-{i}", "gaviota", a, b - a) for i, (a, b, *_) in enumerate(form["gaviotas"])]
        for name, source, a, seconds in cuts:
            arreglos.ffmpeg("-i", Path(ambient) / SOURCES[source]["archivo"], "-ss", f"{a:.3f}", "-t", f"{seconds:.3f}", "-ar", sonido.RATE, "-ac", 2,
                            "-c:a", "pcm_f32le", work / f"{kind}-{name}.wav")


def on_picture(video, wav, form, out):
    arreglos.ffmpeg("-ss", form["imagen"], "-i", video, "-i", wav, "-map", "0:v:0", "-map", "1:a:0", "-t", form["dura"], "-c:v", "libx264", "-crf", 18,
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "384k", "-movflags", "+faststart", out)


def on_the_end(film, wav, out):
    """Los últimos `TRIAL_S` de un vídeo con su sonido, con la pieza sumada para que acaben a la vez. Devuelve el volumen y el pico."""
    cut = sonido.seconds_of(film) - TRIAL_S
    delay = round((TRIAL_S - sonido.seconds_of(wav)) * 1000)
    if cut < 0 or delay < 0:
        raise SystemExit(f"{film} dura menos de {TRIAL_S} s, o la pieza dura más")
    arreglos.ffmpeg("-ss", f"{cut:.3f}", "-i", film, "-i", wav, "-filter_complex",
                    f"[1:a]adelay={delay}:all=1[b];[0:a][b]amix=inputs=2:duration=longest:normalize=0[a]", "-map", "0:v:0", "-map", "[a]", "-t", TRIAL_S,
                    "-c:v", "libx264", "-crf", 20, "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "384k", "-movflags", "+faststart", out)
    return sonido.loudness(out)


def make(kind, base, ambient, out, video=None, over=(), redo=False):
    check_motifs()
    sonido.check_outside_repo(out)
    found = problems(base, ambient)
    found += [f"falta el vídeo: {v}" for v in (video, *over) if v and not Path(v).is_file()]
    if found:
        raise SystemExit("No se puede hacer; ver motor/muestreado.md:\n- " + "\n- ".join(found))
    base, out, key = Path(base).resolve(), Path(out).resolve(), FAMILIES[kind]
    check_folder(out, kind, redo)
    (base / "trabajo/marca").mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(dir=base / "trabajo/marca"))
    here = Path(__file__).resolve().parent
    mounts = [x for f in ("sonido.py", "arreglos.py", "marca.py") for x in ("-v", f"{here / f}:/{f}:ro")]
    pieces = family(kind)
    kinds = list(dict.fromkeys(spec["forma"] for spec in pieces.values()))
    try:
        cut_sources(ambient, work, kinds)
        subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{base}:{base}:ro", "-v", f"{work}:{work}", *mounts, sonido.IMAGE, "python3", "-I",
                        "/marca.py", "dentro", kind, "--base", str(base), "--trabajo", str(work)], check=True)
        report = json.loads((work / "medidas.json").read_text())
        card = {"que_es": "Para la Escucha. No son entregas y nadie las ha oído todavía: las cifras son hechos, no calidad.",
                "creditos": arreglos.CREDIT if any(i == "piano" for s in pieces.values() for _, i, *_ in s["partes"]) else None,
                "tonalidad": "do mayor", "melodia": "propia del taller (Q-19)", "limitador": "no hay", "bancos": sonido.BANKS, "fondo": SOURCES,
                "formas": {k: FORMS[k] for k in kinds}, key: {}}
        out.mkdir(parents=True, exist_ok=True)
        # Se prepara aparte: si algo falla no quedan audios nuevos junto a una ficha vieja.
        with tempfile.TemporaryDirectory(dir=out, prefix=".nuevas-") as folder:
            new = Path(folder)
            for name, spec in pieces.items():
                form = FORMS[spec["forma"]]
                gain = form["lufs"] - sonido.loudness(work / f"{name}-mezcla.f32.wav")["lufs"]
                hashes, trials = {}, {}
                for part in ("mezcla", "motivo", "fondo"):              # la misma ganancia: motivo y fondo suman la mezcla
                    wav = new / (f"{name}.wav" if part == "mezcla" else f"{name}-{part}.wav")
                    arreglos.ffmpeg("-i", work / f"{name}-{part}.f32.wav", "-af", f"volume={gain:.3f}dB:precision=double", "-ar", sonido.RATE, "-c:a", "pcm_s24le", wav)
                    hashes[wav.name] = hashlib.sha256(wav.read_bytes()).hexdigest()
                wav = new / f"{name}.wav"
                seconds, level = sonido.seconds_of(wav), sonido.loudness(wav)
                check_audio(name, seconds, level, form)
                check_sum(new, name)
                if video and form["imagen"] is not None:
                    on_picture(video, wav, form, new / f"{name}.mp4")
                if form["imagen"] is None:
                    for film in map(Path, over):
                        trials[film.name] = on_the_end(film, wav, new / f"{name}-sobre-{film.stem}.mp4")
                card[key][name] = {
                    "que": spec["que"], "motivo": [[sonido.note_name(n), at] for n, at in spec["motivo"]],
                    "partes": [dict(zip(("voz", "instrumento", "db", "posicion"), p)) for p in spec["partes"]],
                    "segundos": seconds, **level, **report["piezas"][name], "sha256": hashes, **({"sobre": trials} if trials else {})}
            (new / "fuentes.json").write_text(json.dumps(card, ensure_ascii=False, indent=1) + "\n")
            swap(new, out, kind)
        return card
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("orden", choices=("comprobar", "hacer", "dentro"))
    parser.add_argument("familia", nargs="?", choices=tuple(FAMILIES))
    parser.add_argument("--base", default=str(sonido.BASE))
    parser.add_argument("--ambiente", default=str(AMBIENT))
    parser.add_argument("--salida")
    parser.add_argument("--video")
    parser.add_argument("--sobre", nargs="+", default=())
    parser.add_argument("--trabajo")
    parser.add_argument("--rehacer", action="store_true", help="sustituye lo ya hecho de esa familia en --salida")
    args = parser.parse_args(argv)
    if args.orden != "comprobar" and not args.familia:
        parser.error(f"{args.orden} necesita qué hacer: {' o '.join(FAMILIES)}")
    if args.orden == "dentro":
        inside(args.base, args.trabajo, args.familia)
        return 0
    if args.orden == "comprobar":
        check_motifs()
        found = problems(args.base, args.ambiente)
        print("\n".join(found) or "Está todo: los motivos, los bancos con sus muestras y las grabaciones del fondo.")
        return 1 if found else 0
    if not args.salida:
        parser.error("hacer necesita --salida")
    card = make(args.familia, args.base, args.ambiente, args.salida, args.video, args.sobre, redo=args.rehacer)
    for name, data in card[FAMILIES[args.familia]].items():
        print(name, json.dumps({k: v for k, v in data.items() if k not in ("muestras", "partes", "sha256")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
