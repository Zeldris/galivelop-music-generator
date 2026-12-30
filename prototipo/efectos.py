#!/usr/bin/env python3
"""Los dos efectos del cartón del organillo de «Solo cambia la música» (P-xdmjw5, GVMG-89), dos candidatas de cada uno.

  python3 efectos.py hacer --salida <carpeta> [--base <carpeta>] [--musica <carpeta>] [--texto <json>] [--rehacer]

ROCE (un cartón sale y otro entra por una ranura de madera) y ENCAJE (el golpe al asentar). Salen de grabaciones CC0 (`fuentes.json`): se recortan,
se filtran y se ajusta su nivel; sin eco, sin limitador y sin nada sintetizado. En `--salida`, fuera del repo: las pistas sueltas (`pistas/`), un
vídeo por candidata con una guía dibujada del cambio de cartón y los efectos sobre la candidata 1 de las músicas de P-bmtc0n, `medidas.json`,
`fuentes.json` y `licencia.txt`; `--salida` se sustituye entera, y solo al acabar. Los rótulos se leen del mismo JSON local que `cambia.py`. Solo biblioteca estándar y ffmpeg.
"""
import argparse
import array
import hashlib
import json
import math
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cambia  # noqa: E402
import defectos  # noqa: E402
import procedencia  # noqa: E402
import sonido  # noqa: E402
import tribu  # noqa: E402

RATE = 48000
CEILING_DB = -9.0                    # pico: por debajo de él cabe la música encima
WINDOW = RATE // 20                  # el nivel es el del tramo de 50 ms más fuerte (LUFS no se puede medir en menos de 0,4 s)
LEVEL_DB = {"roce": -31.0, "encaje": -24.0}
LENGTH_S = {"roce": (0.6, 1.0), "encaje": (0.05, 0.3)}
FADE_IN_S = 0.003
MUSIC_S, STEP_S = 8.0, 9.0           # cada música dura 8 s; la siguiente entra 9 s después de la anterior
CHANGE_S = 1.4                       # el roce empieza este tiempo antes de que entre la música siguiente
SETTLE_S = 0.15                      # entre el fin del roce y el encaje

# partes: (fuente del catálogo, desde, hasta en la grabación, cuándo entra, fundido de salida). La primera de un roce es el cartón que sale.
EFFECTS = {
    "roce-1": {"partes": (("carton-desliza-1", 0.03, 0.43, 0.00, 0.10), ("carton-desliza-2", 0.05, 0.55, 0.36, 0.12)),
               "filtro": "highpass=f=90,lowpass=f=12000"},
    "encaje-1": {"partes": (("carton-golpe", 0.022, 0.272, 0.0, 0.09),), "filtro": "highpass=f=70,lowpass=f=4500"},
    "roce-2": {"partes": (("carton-caja", 6.45, 6.90, 0.00, 0.10), ("carton-caja", 7.35, 7.85, 0.40, 0.14)),
               "filtro": "pan=stereo|c0=0.5*c0+0.5*c1|c1=0.5*c0+0.5*c1,highpass=f=110,lowpass=f=9000"},   # a mono: los graves de la toma se anulaban al sumar
    "encaje-2": {"partes": (("madera-golpe", 0.108, 0.318, 0.0, 0.08),), "filtro": "highpass=f=80,lowpass=f=6000"},
}
NUMBERS = ("1", "2")
WHAT = "efectos de cartón de P-xdmjw5"      # lo que dice `medidas.json`: así se reconoce una carpeta de esta orden


def seconds(spec):
    return max(at + (end - start) for _, start, end, at, _ in spec["partes"])


def kind(name):
    return name.rsplit("-", 1)[0]


def sources_of(spec):
    return list(dict.fromkeys(part[0] for part in spec["partes"]))


def check_recipes():
    for name, spec in EFFECTS.items():
        low, high = LENGTH_S[kind(name)]
        if not low <= seconds(spec) <= high:
            raise ValueError(f"{name}: dura {seconds(spec):.3f} s y tiene que durar entre {low} y {high}")
        if spec["partes"][0][3] != 0:
            raise ValueError(f"{name}: empieza con silencio")


def ffmpeg(*args):
    return subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, args)], check=True, capture_output=True).stdout


def graph(spec):
    """El filtro de un efecto: cada recorte en su sitio, sumados sin normalizar."""
    chains = []
    for i, (_, start, end, at, fade) in enumerate(spec["partes"]):
        length = end - start
        chains.append(f"[{i}:a]aresample={RATE},aformat=channel_layouts=stereo,atrim=start={start}:end={end},asetpts=PTS-STARTPTS,"
                      f"afade=t=in:d={FADE_IN_S},afade=t=out:st={length - fade:.3f}:d={fade},adelay={round(at * 1000)}:all=1[p{i}]")
    mix = "".join(f"[p{i}]" for i in range(len(chains)))
    total = round(seconds(spec) * RATE)
    chains.append(f"{mix}amix=inputs={len(spec['partes'])}:normalize=0:duration=longest,{spec['filtro']},apad=whole_len={total},atrim=end_sample={total}[a]")
    return ";".join(chains)


def samples(path):
    raw = ffmpeg("-i", path, "-f", "f32le", "-ac", "2", "-ar", RATE, "-")
    out = array.array("f")
    out.frombytes(raw)
    return out


def measure(data):
    """(pico, nivel del tramo de 50 ms más fuerte), en dBFS, de muestras estéreo entrelazadas."""
    peak = max(map(abs, data), default=0.0)
    size, hop = WINDOW * 2, WINDOW // 5 * 2
    loud = 0.0
    for i in range(0, max(len(data) - size, 0) + 1, hop):
        block = data[i:i + size]
        loud = max(loud, sum(v * v for v in block) / len(block))
    return defectos.db(peak * peak), defectos.db(loud)


def render(name, inputs, out):
    """Escribe el WAV de un efecto con su nivel; devuelve sus medidas."""
    spec = EFFECTS[name]
    with tempfile.TemporaryDirectory(dir=out.parent) as temp:
        raw = Path(temp) / "crudo.wav"
        args = [part for source, *_ in spec["partes"] for part in ("-i", inputs[source])]
        ffmpeg(*args, "-filter_complex", graph(spec), "-map", "[a]", "-c:a", "pcm_f32le", raw)
        peak, level = measure(samples(raw))
        gain = min(LEVEL_DB[kind(name)] - level, CEILING_DB - peak)
        ffmpeg("-i", raw, "-af", f"volume={gain:.3f}dB:precision=double", "-ar", RATE, "-c:a", "pcm_s24le", out)
    data = samples(out)
    peak, level = measure(data)
    first = next((i // 2 for i, v in enumerate(data) if abs(v) > 10 ** ((peak - 40) / 20)), None)
    with wave.open(str(out)) as file:
        frames = file.readframes(file.getnframes())
        length = file.getnframes() / RATE
    found, more = defectos.defect_problems(out, {"silencios": [], "final": "cola"}, frames, None)
    return {"segundos": round(length, 3), "pico_dbfs": round(peak, 1), "nivel_50ms_dbfs": round(level, 1),
            "primer_sonido_ms": round(first / RATE * 1000, 1), "defectos": found, **more}


def check_measures(name, got):
    if got["defectos"]:
        raise SystemExit(f"{name}: " + "; ".join(got["defectos"]))
    low, high = LENGTH_S[kind(name)]
    if not low <= got["segundos"] <= high:
        raise SystemExit(f"{name}: dura {got['segundos']} s")
    if got["primer_sonido_ms"] > 20:
        raise SystemExit(f"{name}: empieza con {got['primer_sonido_ms']} ms de silencio")
    if got["pico_dbfs"] > CEILING_DB + 0.1:
        raise SystemExit(f"{name}: pico de {got['pico_dbfs']} dBFS")


def inputs_of(base, catalogue):
    """{fuente: ruta}, comprobando que cada grabación usada es la del catálogo."""
    found = {}
    for name in sorted({source for spec in EFFECTS.values() for source in sources_of(spec)}):
        entry = catalogue["fuentes"].get(name)
        if entry is None:
            raise SystemExit(f"«{name}» no está en el catálogo")
        path = Path(base) / entry["archivo"]
        if not path.is_file() or procedencia.file_hash(path) != entry["sha256"]:
            raise SystemExit(f"{path}: falta o no es la grabación del catálogo")
        found[name] = path
    return found


# --- La guía ---------------------------------------------------------------------------------------------------------------------------------

def timeline(number):
    """[(segundo del roce, segundo del encaje)] de los dos cambios."""
    roce = seconds(EFFECTS[f"roce-{number}"])
    return [(i * STEP_S - CHANGE_S, i * STEP_S - CHANGE_S + roce + SETTLE_S) for i in (1, 2)]


def total_s():
    return STEP_S * 2 + MUSIC_S


def video_graph(number, font, texts, labels):
    """El filtro de la imagen: la ventana del organillo, la ranura y los tres cartones; en cada cambio sale uno y entra otro con una mano."""
    def text(content, x, y, size, color="white", when=None):
        path = texts / f"{len(list(texts.iterdir()))}.txt"
        path.write_text(content, encoding="utf-8")
        return f"drawtext=fontfile='{font}':textfile='{path}':expansion=none:x={x}:y={y}:fontsize={size}:fontcolor={color}" + (f":enable='{when}'" if when else "")

    def box(x, y, w, h, color):
        return f"drawbox=x={x}:y={y}:w={w}:h={h}:color={color}:t=fill"

    total, changes, roce = total_s(), timeline(number), seconds(EFFECTS[f"roce-{number}"])
    scene = [box(280, 100, 720, 560, "0x4a2e1a"), box(330, 140, 620, 290, "0x0c1120"),
             box(390, 260, 90, 170, "0x7a2c0c"), box(405, 320, 60, 110, "0xff8a2a")]
    for x in (540, 640, 740, 840):
        scene += [box(x, 310, 48, 120, "0x1b2339"), box(x + 9, 275, 30, 30, "0x1b2339"), box(x + 56, 330, 16, 22, "0xffe7a8")]
    scene += [box(310, 470, 660, 150, "0x1c120a")]
    chains = [f"color=c=0x151922:s=1280x720:r=25:d={total},{','.join(scene)}[s0]"]
    holes = {0: ((1, 0), (2, 2), (4, 1), (6, 0), (7, 2), (9, 1)), 1: ((0, 2), (3, 1), (4, 0), (5, 2), (8, 0), (10, 1)),
             2: ((1, 1), (2, 1), (3, 0), (6, 2), (8, 2), (9, 0), (10, 0))}
    for card, color in enumerate(("0xd9b77a", "0xc9a066", "0xe3c896")):
        drawn = [box(30 + 42 * col, 18 + 34 * row, 26, 14, "0x2b1c0e") for col, row in holes[card]]
        chains.append(f"color=c={color}:s=500x118:r=25:d={total},{','.join(drawn)}[c{card}]")
    stream = "s0"
    for card in range(3):
        x, y = "390", "486"
        if card:                                                   # entra por la derecha en la segunda mitad del roce
            start = changes[card - 1][0] + roce * 0.45
            x = f"if(lt(t,{start:.3f}),1300,max(390,1300-(t-{start:.3f})*{910 / (roce * 0.55):.1f}))"
        if card < 2:                                               # y sale por la izquierda en la primera
            start = changes[card][0]
            x = f"if(lt(t,{start:.3f}),{x},390-(t-{start:.3f})*{900 / (roce * 0.45):.1f})"
        if card:                                                   # hasta el encaje queda 10 px alto
            y = f"if(lt(t,{changes[card - 1][1]:.3f}),476,486)"
        if card < 2:
            y = f"if(between(t,{changes[card][0]:.3f},{changes[card][1] + STEP_S:.3f}),476,{y})"
        chains.append(f"[{stream}][c{card}]overlay=x='{x}':y='{y}':eval=frame[s{card + 1}]")
        stream = f"s{card + 1}"
    for i, (start, _) in enumerate(changes):                       # la mano: sigue al que sale y después al que entra
        half = start + roce * 0.45
        hand = f"if(lt(t,{half:.3f}),560-(t-{start:.3f})*{900 / (roce * 0.45):.1f},max(560,1470-(t-{half:.3f})*{910 / (roce * 0.55):.1f}))"
        chains.append(f"color=c=0xd99a74:s=110x70:r=25:d={total},drawbox=x=0:y=52:w=110:h=18:color=0x8a4a30:t=fill[h{i}]")
        chains.append(f"[{stream}][h{i}]overlay=x='{hand}':y=590:eval=frame:enable='between(t,{start:.3f},{start + roce:.3f})'[m{i}]")
        stream = f"m{i}"
    front = [box(280, 450, 720, 22, "0x6b4526"), box(280, 610, 720, 22, "0x6b4526"),
             text(f"Candidata {number}", 30, 24, 34, "0xffd36b"), text("Guía para escuchar los efectos. No es el vídeo final.", 30, 68, 20, "0x7d879f")]
    for i, mood in enumerate(cambia.MOODS):
        front.append(text(labels[mood], "(w-text_w)/2", 672, 32, "white", f"between(t,{i * STEP_S},{i * STEP_S + MUSIC_S})"))
    for start, seat in changes:
        front.append(text("ROCE", "w-text_w-40", 400, 40, "0x5aa9ff", f"between(t,{start:.3f},{start + roce:.3f})"))
        front.append(text("ENCAJE", "w-text_w-40", 400, 40, "0xffd36b", f"between(t,{seat:.3f},{seat + 0.4:.3f})"))
    chains.append(f"[{stream}]{','.join(front)}[v]")
    return ";".join(chains)


def audio_graph(number):
    """Las tres músicas (entradas 0 a 2) con el roce (3) y el encaje (4) en cada cambio."""
    chains = ["[0:a]anull[a0]", f"[1:a]adelay={round(STEP_S * 1000)}:all=1[a1]", f"[2:a]adelay={round(2 * STEP_S * 1000)}:all=1[a2]",
              "[3:a]asplit=2[r0][r1]", "[4:a]asplit=2[e0][e1]"]
    for i, (start, seat) in enumerate(timeline(number)):
        chains += [f"[r{i}]adelay={round(start * 1000)}:all=1[x{i}]", f"[e{i}]adelay={round(seat * 1000)}:all=1[y{i}]"]
    chains.append(f"[a0][a1][a2][x0][y0][x1][y1]amix=inputs=7:normalize=0:duration=longest,apad=whole_dur={total_s()},atrim=end={total_s()}[a]")
    return ";".join(chains)


def video(number, folder, music, labels):
    font = subprocess.run(["fc-match", "-f", "%{file}", "Noto Sans"], capture_output=True, text=True, check=True).stdout
    out = folder / f"candidata-{number}.mp4"
    with tempfile.TemporaryDirectory(dir=folder) as texts:
        full = video_graph(number, font, Path(texts), labels) + ";" + audio_graph(number)
        wavs = [music / f"{mood}-1.wav" for mood in cambia.MOODS] + [folder / "pistas" / f"{kind_}-{number}.wav" for kind_ in ("roce", "encaje")]
        ffmpeg(*[part for wav in wavs for part in ("-i", wav)], "-filter_complex", full, "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset",
               "veryfast", "-crf", 20, "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", "-t", total_s(), "-movflags", "+faststart", out)
    return out


def files():
    """Todo lo que esta orden deja en su carpeta, con su ruta dentro de ella."""
    return {"medidas.json", "fuentes.json", "licencia.txt", "pistas"} | {f"pistas/{name}.wav" for name in EFFECTS} | {f"candidata-{n}.mp4" for n in NUMBERS}


def check_folder(out, redo=False):
    """Una carpeta vacía o que no existe vale; con algo dentro, solo la de esta orden y con `redo`."""
    if out.exists() and not out.is_dir():
        raise SystemExit(f"{out} no es una carpeta: elige otra en --salida")
    there = {str(path.relative_to(out)) for path in out.rglob("*")} if out.is_dir() else set()
    if there - files():
        raise SystemExit(f"en {out} hay cosas que no son de esta orden ({', '.join(sorted(there - files()))}): elige otra carpeta en --salida")
    if not there:
        return
    try:
        card = json.loads((out / "medidas.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        card = None
    if not isinstance(card, dict) or card.get("que") != WHAT:         # `fuentes.json` y `licencia.txt` se llaman igual en otras órdenes
        raise SystemExit(f"{out} no es una salida de «efectos.py hacer» (lo diría su medidas.json): elige otra carpeta en --salida")
    if not redo:
        raise SystemExit(f"{out} ya tiene una salida; usa --rehacer")


def make(base, out, music, text=cambia.TEXT, redo=False, catalogue=None, videos=True):
    check_recipes()
    catalogue = catalogue or procedencia.load()
    sonido.check_outside_repo(out)
    out = Path(out).resolve()
    check_folder(out, redo)
    inputs = inputs_of(base, catalogue)
    if videos:
        labels = cambia.read_text(text)["rotulos"]
        missing = [str(Path(music) / f"{mood}-1.wav") for mood in cambia.MOODS if not (Path(music) / f"{mood}-1.wav").is_file()]
        if missing:
            raise SystemExit("faltan las músicas: " + ", ".join(missing))
    out.parent.mkdir(parents=True, exist_ok=True)
    new = Path(tempfile.mkdtemp(dir=out.parent, prefix=".nuevas-"))
    try:
        card = fill(new, inputs, catalogue, Path(music) if videos else None, labels if videos else None)
        new.chmod(0o755)
        check_folder(out, redo)        # otra vez: en lo que dura el render puede haber llegado algo ajeno
        tribu.swap(new, out)
        return card
    finally:
        shutil.rmtree(new, ignore_errors=True)


def fill(out, inputs, catalogue, music=None, labels=None):
    """Escribe en `out` las pistas, las fichas y, con `music`, los vídeos."""
    (out / "pistas").mkdir()
    pieces, measures, everything = {}, {}, set()
    for name, spec in EFFECTS.items():
        wav = out / "pistas" / f"{name}.wav"
        measures[name] = render(name, inputs, wav)
        check_measures(name, measures[name])
        used = [source for source in catalogue["fuentes"] if source in sources_of(spec)]
        everything.update(used)
        pieces[name] = {"sha256": hashlib.sha256(wav.read_bytes()).hexdigest(), "fuentes": used, "composicion": procedencia.OWN}
    delivery = {"piezas": pieces, "creditos": procedencia.credits(everything, catalogue)}
    found, _ = procedencia.delivery_problems(delivery, catalogue)
    if found:
        raise SystemExit("procedencia:\n- " + "\n- ".join(found))
    card = {"que": WHAT, "limitador": "no hay", "muestras": measures}
    if music:
        card["musica_nivel_50ms_dbfs"] = {mood: round(measure(samples(music / f"{mood}-1.wav"))[1], 1) for mood in cambia.MOODS}
        for number in NUMBERS:
            video(number, out, music, labels)
    (out / "medidas.json").write_text(json.dumps(card, ensure_ascii=False, indent=1) + "\n")
    (out / "fuentes.json").write_text(json.dumps(delivery, ensure_ascii=False, indent=1) + "\n")
    (out / "licencia.txt").write_text(licence(pieces, catalogue), encoding="utf-8")
    return card


def licence(pieces, catalogue):
    lines = ["Efectos montados en el taller a partir de grabaciones CC0: se pueden publicar en redes y YouTube, sin crédito obligatorio.", ""]
    for name, piece in pieces.items():
        said = [f"«{s['nombre']}», {s['autor']}, {s['licencia']}, {s['url']}" for s in (catalogue["fuentes"][i] for i in piece["fuentes"])]
        lines.append(f"- {name}: {'; '.join(said)}")
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("orden", choices=("hacer",))
    parser.add_argument("--salida", required=True)
    parser.add_argument("--base", default=str(procedencia.BASE))
    parser.add_argument("--musica", default=str(procedencia.BASE / "escuchas/social-2027-01/solo-cambia-la-musica"))
    parser.add_argument("--texto", default=str(cambia.TEXT))
    parser.add_argument("--rehacer", action="store_true")
    args = parser.parse_args(argv)
    card = make(args.base, args.salida, args.musica, args.texto, args.rehacer)
    print(json.dumps(card, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
