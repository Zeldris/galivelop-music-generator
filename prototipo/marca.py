#!/usr/bin/env python3
"""Candidatas de la entrada del sonido de marca de P-afnkdj (GVMG-5): un motivo propio de cuatro notas sobre un fondo grabado.

  python3 marca.py comprobar [--base <carpeta>] [--ambiente <carpeta>]
  python3 marca.py hacer --salida <carpeta> [--video <mp4>] [--base <carpeta>] [--ambiente <carpeta>]

No es una entrega ni una elección: la elige la persona tras la Escucha. El fondo es el mismo en todas, para que solo se compare el motivo. De cada una
salen la mezcla, el motivo y el fondo, que sumados dan la mezcla; con `--video` (mudo), también montada sobre la imagen. `--salida` va fuera del repo.
Instrumentos, sala y mezcla: los de `sonido.py`. De dónde salen las grabaciones del fondo: `motor/muestreado.md`.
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
import sonido  # noqa: E402

LENGTH = 3.2                          # s, con la cola incluida
REST = (1.65, 2.4)                    # el nombre está quieto: aquí se apoya el motivo
LAND = 1.72                           # s en que cae la nota de apoyo
CREST = 2.75                          # s en que rompe la ola
FADE_S = 0.42                         # el fundido del final, con la ola
LUFS, PEAK = -18.0, -1.0              # la mezcla; sin limitador: si el pico no cabe, se para
UNDER = 9.0                           # dB que el fondo queda bajo el motivo mientras el nombre está quieto
GULL_UNDER = 15.0                     # dB que la gaviota queda bajo el motivo
SCALE = {0, 2, 4, 5, 7, 9, 11}        # do mayor
AMBIENT = sonido.BASE.parent / "ambiente"

# desde/hasta: el trozo que se usa, en segundos de la grabación. en: en qué segundo de la entrada empieza.
SOURCES = {
    "olas": {"archivo": "aporee_45977_52245.wav", "sha256": "ed0aedbeafa3437e64b11134bf47c3de4283ce9cc67becc52a0b6c087c81381e",
             "que": "Waves at Praia de Seaia (Malpica, A Coruña)", "autor": "Nicolas Germain", "url": "https://archive.org/details/aporee_45977_52245",
             "licencia": "Public Domain Mark 1.0", "cresta": 119.95},
    "gaviota": {"archivo": "aporee_53971_61695.mp3", "sha256": "a36c6c5ad3e7c584e9d53610454a6c4006301d210030e44c0bfcb9e189bf8e44",
                "que": "Gulls, 2am King St (Aldeburgh, Reino Unido)", "autor": "david.j.pitt", "url": "https://archive.org/details/aporee_53971_61695",
                "licencia": "Public Domain Mark 1.0", "desde": 39.7, "hasta": 40.95, "en": 0.3},
}

# `motivo`: (nota, segundo). La última es la de apoyo, en LAND. `debajo`: lo que suena con ella: (voz, nota).
# `partes`: (voz, instrumento, dB, posición); una voz puede salir dos veces, doblada por otro instrumento.
MOTIFS = {
    "entrada-1": {
        "que": "Sube y se abre: sol, do, si, mi. Arpa de concierto, con el contrabajo debajo de la última nota",
        "motivo": ((67, 0.82), (72, 1.12), (71, 1.42), (76, LAND)), "debajo": (("acorde", 55), ("acorde", 60), ("grave", 36)),
        "partes": (("motivo", "arpa", 0, -0.05), ("acorde", "arpa", -8, 0.1), ("grave", "contrabajo pizz.", -7, 0.0)),
    },
    "entrada-2": {
        "que": "Va y vuelve: mi, la, re, do. Piano, con el arpa doblándolo por debajo",
        "motivo": ((76, 0.72), (69, 1.05), (74, 1.38), (72, LAND)), "debajo": (("acorde", 52), ("acorde", 55), ("grave", 48), ("grave", 36)),
        "partes": (("motivo", "piano", 0, 0.05), ("motivo", "arpa", -9, -0.15), ("acorde", "piano", -9, 0.0), ("grave", "piano", -6, 0.0)),
    },
    "entrada-3": {
        "que": "Baja y se posa: la, sol, re, mi. Arpa celta, con piano y contrabajo debajo de la última nota",
        "motivo": ((81, 0.86), (79, 1.09), (74, 1.32), (76, LAND)), "debajo": (("acorde", 60), ("acorde", 67), ("grave", 36)),
        "partes": (("motivo", "arpa celta", 0, -0.1), ("acorde", "piano", -9, 0.1), ("grave", "contrabajo pizz.", -7, 0.0)),
    },
}
FORCE, LAST_FORCE, UNDER_FORCE = 64, 74, 58


def perform(name):
    """{voz: [(nota, fuerza, inicio, fin)]}: todo sigue sonando hasta el final, como un arpa que nadie apaga; el acorde entra desplegado."""
    spec, stop = MOTIFS[name], LENGTH + 0.5
    played = {"motivo": [(n, LAST_FORCE if at == LAND else FORCE, at, stop) for n, at in spec["motivo"]]}
    for i, (voice, note) in enumerate(sorted(spec["debajo"], key=lambda x: x[1])):
        played.setdefault(voice, []).append((note, UNDER_FORCE, LAND + 0.02 * i, stop))
    return {voice: sonido.damped(notes) for voice, notes in played.items()}


def check_motifs(motifs=None):
    """Lo que pide el encargo, sobre las notas escritas."""
    motifs = MOTIFS if motifs is None else motifs
    shapes = {}
    for name, spec in motifs.items():
        notes, times = zip(*spec["motivo"])
        if not 3 <= len(notes) <= 4:
            raise SystemExit(f"{name}: el motivo tiene {len(notes)} notas y se piden tres o cuatro")
        if times[-1] != LAND or not REST[0] <= LAND <= REST[1] or list(times) != sorted(set(times)):
            raise SystemExit(f"{name}: la última nota tiene que ser la de apoyo, en {LAND} s, y las otras ir antes y en orden")
        strange = [n for n in (*notes, *(n for _, n in spec["debajo"])) if n % 12 not in SCALE]
        if strange:
            raise SystemExit(f"{name}: notas fuera de do mayor: {strange}")
        shape = tuple(b - a for a, b in zip(notes, notes[1:]))
        if shape in shapes:
            raise SystemExit(f"{name} es el mismo motivo que {shapes[shape]}")
        shapes[shape] = name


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


def fades():
    """Entra desde el silencio en 0,35 s y se apaga con la ola en los últimos `FADE_S`."""
    import numpy as np
    n, into, out = round(LENGTH * sonido.RATE), int(0.35 * sonido.RATE), int(FADE_S * sonido.RATE)
    ramp = np.ones(n)
    ramp[:into] = np.sin(np.linspace(0, np.pi / 2, into)) ** 2
    ramp[-out:] = np.cos(np.linspace(0, np.pi / 2, out)) ** 2
    return ramp[:, None]


def background(work, hall):
    """(olas, gaviota), de `LENGTH` segundos. Las olas, sin su grave y menos anchas (de origen casi se anulan en mono); la gaviota, filtrada y con sala: lejos."""
    import numpy as np
    from scipy.signal import butter, fftconvolve, sosfilt
    n = round(LENGTH * sonido.RATE)
    _, sea = sonido.load(work / "olas.wav")
    sea = sosfilt(butter(2, 90, "high", fs=sonido.RATE, output="sos"), sea, axis=0)
    sea = sosfilt(sonido.biquad("agudos", 5000, -3.0, 0.7), sea, axis=0)[-n:]
    middle, side = sea.mean(1), (sea[:, 0] - sea[:, 1]) / 2 * 0.5
    sea = np.stack([middle + side, middle - side], 1)
    _, gull = sonido.load(work / "gaviota.wav")
    dry = sosfilt(butter(4, [1000, 3500], "band", fs=sonido.RATE, output="sos"), gull.mean(1))
    edge = int(0.08 * sonido.RATE)
    dry[:edge] *= np.linspace(0, 1, edge)
    dry[-edge:] *= np.linspace(1, 0, edge)
    line = np.zeros(n)
    at = int(SOURCES["gaviota"]["en"] * sonido.RATE)
    line[at:at + len(dry)] = dry[:n - at]
    wet = np.stack([fftconvolve(line, hall[:, c])[:n] for c in (0, 1)], 1)
    wet *= np.sqrt(np.mean(line ** 2) / np.mean(wet ** 2))
    angle = (0.45 + 1) * np.pi / 4                                       # a la derecha
    return sea, 0.5 * line[:, None] * [np.cos(angle), np.sin(angle)] + wet


def inside(base, work):
    import numpy as np
    from scipy.io import wavfile
    base, work = Path(base), Path(work)
    hall, facts = sonido.room(), {}
    report = {"candidatas": {}, "partes_sueltas": {}}
    sea, gull = background(work, hall)
    for name, spec in MOTIFS.items():
        used, played = {}, perform(name)
        notes = [played[voice] for voice, *_ in spec["partes"]]
        motif = sonido.mix_parts(base, work, name, spec["partes"], notes, hall, -13, LENGTH, facts, used, report["partes_sueltas"],
                                 low=("grave",), tail_s=FADE_S, measure_width=sonido.WIDTH, pad=True)
        level = rms(motif, *REST)
        behind = sea * 10 ** ((level - UNDER - rms(sea, *REST)) / 20)
        start = SOURCES["gaviota"]["en"]
        behind = (behind + gull * 10 ** ((level - GULL_UNDER - rms(gull, start, start + 1.2)) / 20)) * fades()
        for kind, x in (("motivo", motif), ("fondo", behind), ("mezcla", motif + behind)):
            wavfile.write(work / f"{name}-{kind}.f32.wav", sonido.RATE, x.astype(np.float32))
        mix = motif + behind
        mono = mix.mean(1)
        report["candidatas"][name] = {
            "bandas": sonido.shares(mix, sonido.RATE), "bandas_motivo": sonido.shares(motif, sonido.RATE),
            "motivo_sobre_fondo_db": {"nombre_quieto": round(rms(motif, *REST) - rms(behind, *REST), 1), "ola": round(rms(motif, 2.6, 2.9) - rms(behind, 2.6, 2.9), 1)},
            "pierde_en_mono_db": round(float(10 * np.log10(np.mean(mix ** 2) / np.mean(mono ** 2))), 1),
            "ultimos_20_ms_db": round(rms(mix, LENGTH - 0.02, LENGTH) - rms(mix, 0, LENGTH), 1),
            "nivel_cada_0_2_s_db": [round(rms(mix, i / 5, (i + 1) / 5) - rms(mix, 0, LENGTH), 1) for i in range(16)],
            "muestras": {k: sorted(v) for k, v in used.items()}}
    (work / "medidas.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))


# --- En el anfitrión ---------------------------------------------------------------------------------------------------------------------------

def check_audio(name, seconds, level):
    if abs(seconds - LENGTH) > 0.0005 or level["pico"] > PEAK or abs(level["lufs"] - LUFS) > 0.3:
        raise SystemExit(f"{name}: {seconds} s, {level}; tenían que ser {LENGTH} s, {LUFS} LUFS ±0,3 y {PEAK} dBTP como mucho, sin limitador")


def cut_sources(ambient, work):
    """El trozo de cada grabación, a 48 kHz. Las olas llevan 1 s de más delante, que se quita tras filtrar."""
    sea, gull = SOURCES["olas"], SOURCES["gaviota"]
    start = sea["cresta"] - CREST - 1
    for name, source, a, seconds in (("olas", sea, start, LENGTH + 1), ("gaviota", gull, gull["desde"], gull["hasta"] - gull["desde"])):
        arreglos.ffmpeg("-i", Path(ambient) / source["archivo"], "-ss", f"{a:.3f}", "-t", f"{seconds:.3f}", "-ar", sonido.RATE, "-ac", 2, "-c:a", "pcm_f32le",
                        work / f"{name}.wav")


def make(base, ambient, out, video=None):
    check_motifs()
    sonido.check_outside_repo(out)
    found = problems(base, ambient)
    if video and not Path(video).is_file():
        found.append(f"falta el vídeo: {video}")
    if found:
        raise SystemExit("No se puede hacer; ver motor/muestreado.md:\n- " + "\n- ".join(found))
    base, out = Path(base).resolve(), Path(out).resolve()
    card_path = out / "fuentes.json"
    if card_path.exists() and "candidatas_de_entrada" not in json.loads(card_path.read_text()):
        raise SystemExit(f"{card_path} no es una ficha de marca.py: elige otra carpeta en --salida")
    (base / "trabajo/marca").mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(dir=base / "trabajo/marca"))
    here = Path(__file__).resolve().parent
    mounts = [x for f in ("sonido.py", "arreglos.py", "marca.py") for x in ("-v", f"{here / f}:/{f}:ro")]
    try:
        cut_sources(ambient, work)
        subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{base}:{base}:ro", "-v", f"{work}:{work}", *mounts, sonido.IMAGE, "python3", "-I",
                        "/marca.py", "dentro", "--base", str(base), "--trabajo", str(work)], check=True)
        report = json.loads((work / "medidas.json").read_text())
        card = {"que_es": "Candidatas de dirección. No son entregas y nadie las ha oído todavía: las cifras son hechos, no calidad.",
                "creditos": arreglos.CREDIT, "tonalidad": "do mayor", "melodia": "propia del taller (Q-19)", "apoyo_s": LAND, "ola_s": CREST,
                "limitador": "no hay", "objetivo_lufs": LUFS, "bancos": sonido.BANKS, "fondo": SOURCES, "candidatas_de_entrada": {}}
        out.mkdir(parents=True, exist_ok=True)
        # Se prepara aparte: si algo falla no quedan audios nuevos junto a una ficha vieja.
        with tempfile.TemporaryDirectory(dir=out, prefix=".nuevas-") as folder:
            new = Path(folder)
            for name, spec in MOTIFS.items():
                gain = LUFS - sonido.loudness(work / f"{name}-mezcla.f32.wav")["lufs"]
                hashes = {}
                for kind in ("mezcla", "motivo", "fondo"):              # la misma ganancia: motivo y fondo suman la mezcla
                    wav = new / (f"{name}.wav" if kind == "mezcla" else f"{name}-{kind}.wav")
                    arreglos.ffmpeg("-i", work / f"{name}-{kind}.f32.wav", "-af", f"volume={gain:.3f}dB:precision=double", "-ar", sonido.RATE, "-c:a", "pcm_s24le", wav)
                    hashes[wav.name] = hashlib.sha256(wav.read_bytes()).hexdigest()
                wav = new / f"{name}.wav"
                seconds, level = sonido.seconds_of(wav), sonido.loudness(wav)
                check_audio(name, seconds, level)
                if video:
                    arreglos.ffmpeg("-i", video, "-i", wav, "-map", "0:v:0", "-map", "1:a:0", "-t", LENGTH, "-c:v", "libx264", "-crf", 18, "-pix_fmt", "yuv420p",
                                    "-c:a", "aac", "-b:a", "384k", "-movflags", "+faststart", new / f"{name}.mp4")
                card["candidatas_de_entrada"][name] = {
                    "que": spec["que"], "motivo": [[sonido.note_name(n), at] for n, at in spec["motivo"]],
                    "partes": [dict(zip(("voz", "instrumento", "db", "posicion"), p)) for p in spec["partes"]],
                    "segundos": seconds, **level, **report["candidatas"][name], "sha256": hashes}
            card_path.unlink(missing_ok=True)
            for path in sorted(new.iterdir()):
                path.replace(out / path.name)
        card_path.write_text(json.dumps(card, ensure_ascii=False, indent=1) + "\n")
        return card
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("orden", choices=("comprobar", "hacer", "dentro"))
    parser.add_argument("--base", default=str(sonido.BASE))
    parser.add_argument("--ambiente", default=str(AMBIENT))
    parser.add_argument("--salida")
    parser.add_argument("--video")
    parser.add_argument("--trabajo")
    args = parser.parse_args(argv)
    if args.orden == "dentro":
        inside(args.base, args.trabajo)
        return 0
    if args.orden == "comprobar":
        check_motifs()
        found = problems(args.base, args.ambiente)
        print("\n".join(found) or "Está todo: los motivos, los bancos con sus muestras y las grabaciones del fondo.")
        return 1 if found else 0
    if not args.salida:
        parser.error("hacer necesita --salida")
    card = make(args.base, args.ambiente, args.salida, args.video)
    for name, data in card["candidatas_de_entrada"].items():
        print(name, json.dumps({k: v for k, v in data.items() if k not in ("muestras", "partes", "sha256")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
