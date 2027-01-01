#!/usr/bin/env python3
"""Las dos muestras de la música del vídeo de GVTerm, P-knz35d (GVMG-99): 25 s bajo la voz, con instrumentos grabados.

  python3 gvterm.py comprobar [--base <carpeta>]
  python3 gvterm.py hacer --salida <carpeta> [--texto <json>] [--base <carpeta>] [--rehacer]

Cubren las tres primeras escenas y cierran. La persona escucha `escucha/`, con cada muestra sobre una guía con el texto de la voz; las pistas van en
`pistas/`. El texto no ha salido y el repo es público: se lee de fuera. Sin batería ni limitador. Sonido y mezcla: `sonido.py`; plan: `docs/tasks/P-knz35d.md`.
"""
import argparse
import hashlib
import json
import random
import subprocess
import sys
import textwrap
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))     # dentro de la imagen se corre con -I
import arreglos  # noqa: E402
import eco  # noqa: E402
import sonido  # noqa: E402
import tribu  # noqa: E402

RATE = sonido.RATE
BPM = 96
SCENES = (0, 16, 28)                    # pulso en que empieza cada escena: 0, 10 y 17,5 s
QUESTIONS = (16, 20, 24)                # y cada una de las tres preguntas de la segunda
END = 40                                # pulsos: 25 s
SECONDS, TAIL_S = END * 60 / BPM, 0.7   # el fundido cae sobre el último acorde, que ya se apaga
TOP = 67                                # más arriba, a la persona le suena a xilófono (Q-66)
BRAND = (55, 60, 59, 64)                # sol, do, si, mi: el motivo de la entrada de marca, que aquí abre la escena del panel
REST, PHRASE = 0.5, 5                   # bajo la voz: una frase no pasa de 5 pulsos de la primera nota a la última, y entre frases hay aire
TEXT = Path.home() / ".local/share/galivelop-audio/textos/P-knz35d.json"
FORCE = {"canto": 68, "contesta": 54, "acordes": 48, "bajo": 66, "trama-grave": 58, "trama-alta": 50}


def rolled(beat, notes, length):
    return [(n, beat + 0.05 * i, length) for i, n in enumerate(notes)]


def weave(beat, low, high, figure):
    """Un compás de la trama: dos cuerdas graves y dos medias que se reparten las corcheas. (grave, alta)."""
    a, b = low
    c, d = high
    places = {"a": ([(a, 0), (b, 1.5), (a, 2), (b, 3)], [(c, 1), (d, 2.5), (c, 3.5)]),
              "b": ([(a, 0), (b, 1), (b, 2.5)], [(c, .5), (d, 2), (c, 3)]),
              "c": ([(a, 0), (b, 2), (a, 3.5)], [(d, 1), (c, 1.5), (d, 3)])}[figure]
    return [[(n, beat + at, .4) for n, at in side] for side in places]


# (nota MIDI, pulso, duración en pulsos). Diez compases: cuatro de la escena 1, tres de la 2 y tres de la 3.
STEPS = {
    "canto": [(55, .5, .5), (60, 1, .5), (59, 1.5, .5), (64, 2, 1.6), (60, 5.5, .5), (62, 6, .5), (60, 6.5, 1.2),
              (57, 8.5, .5), (60, 9, .5), (62, 9.5, .5), (65, 10, 1.6), (62, 12.5, .5), (59, 13, 1), (62, 14, 1.4),
              (57, 16, .9), (62, 17, 1.8), (59, 20, .9), (64, 21, 1.8), (60, 24, .9), (65, 25, .9),       # tres preguntas que suben y no resuelven
              (55, 26.5, .5), (60, 27, .5), (59, 27.5, .5), (64, 28, 1.5), (62, 29.5, .5), (60, 30, 1.2),
              (57, 32.5, .5), (60, 33, .5), (62, 33.5, .5), (59, 34, 1), (62, 35, .9), (60, 36, 4)],
    "contesta": [(52, 4, .5), (57, 4.5, .5), (60, 5, .4), (55, 7.5, .4), (57, 11, .5), (60, 11.5, .5), (55, 15, .5), (59, 15.5, .4),
                 (53, 18, .5), (57, 18.5, 1.2), (55, 22, .5), (59, 22.5, 1.2), (55, 30.5, .5), (52, 31, .5), (55, 31.5, .8)],
    "acordes": [*rolled(1, (52, 55), .5), *rolled(3, (52, 55), .5), *rolled(6, (52, 57), .5), *rolled(9, (53, 57), .5), *rolled(13, (53, 55), .5),
                *rolled(28, (52, 55, 60), 1), *rolled(33, (53, 57), .5), *rolled(35, (53, 55), .5), *rolled(36, (48, 52, 55), 4)],
    "bajo": [(48, 0, 1.4), (43, 2, .9), (47, 3, .9), (45, 4, 1.4), (40, 6, .9), (43, 7, .9), (41, 8, 1.4), (48, 10, .9), (45, 11, .9),
             (43, 12, 1.4), (50, 14, .9), (43, 15, .8), (50, 16, 2.4), (45, 19, .8), (40, 20, 2.4), (47, 23, .8), (41, 24, 1.9), (43, 26, 1.8),
             (48, 28, 1.4), (43, 30, .9), (45, 31, .9), (41, 32, 1.9), (43, 34, .9), (43, 35, .8), (36, 36, 4)],
}
BARS = [weave(*bar) for bar in ((0, (48, 55), (60, 64), "a"), (4, (53, 57), (60, 64), "b"), (8, (50, 57), (60, 65), "c"), (12, (50, 55), (60, 62), "b"),
                                (28, (48, 55), (60, 64), "a"), (32, (53, 57), (60, 62), "c"))]
WEAVE = {
    "canto": [(55, 3, 1), (60, 4, 3.4), (62, 8, 1.9), (57, 10, 1.4), (59, 12, 3), (60, 16, 3), (59, 20, 2.9), (57, 24, 1.9),
              (55, 26.5, .5), (60, 27, .5), (59, 27.5, .5), (64, 28, 3.4), (62, 32, 1.9), (59, 34, 1.9), (60, 36, 4)],
    # En la escena 2 la trama se queda en una cuerda grave: falta algo. Vuelve entera con el panel.
    "trama-grave": [*(n for low, _ in BARS for n in low), (52, 16, .4), (57, 18, .4), (52, 20, .4), (55, 22, .4), (53, 24, .4), (57, 25.5, .4), (48, 36, 2)],
    "trama-alta": [*(n for _, high in BARS for n in high), (55, 27, .4), (59, 27.5, .4)],
    "contesta": [(55, 6, .5), (60, 6.5, 1), (59, 14, .5), (55, 14.5, 1), (64, 18, 1), (62, 22, 1), *rolled(28, (52, 55, 60), 2), *rolled(36, (52, 55, 60), 4)],
    "bajo": [(48, 0, 2.4), (41, 4, 2.4), (48, 7, .8), (50, 8, 2.4), (43, 12, 2.4), (47, 15, .8), (45, 16, 3), (40, 20, 3), (41, 24, 1.9), (43, 26, 1.8),
             (48, 28, 2.4), (43, 31, .8), (41, 32, 1.9), (43, 34, 1.8), (36, 36, 4)],
}
SAMPLES = {
    "gvterm-1-paso": {
        "que": "El contrabajo anda y el piano canta en frases cortas; el arpa contesta en los huecos", "musica": STEPS, "sala": -16,
        "partes": [("canto", "piano", 0, 0.0), ("contesta", "arpa", -4, -0.3), ("acordes", "arpa", -6, -0.3), ("bajo", "contrabajo pizz.", -1.5, 0.1)]},
    "gvterm-2-trama": {
        "que": "Una trama de cuerdas pellizcadas lleva el pulso; el piano solo pone notas largas", "musica": WEAVE, "sala": -16,
        "partes": [("canto", "piano", -1, 0.0), ("trama-grave", "chelos pizz.", -4, 0.25), ("trama-alta", "violas pizz.", -6, -0.3),
                   ("contesta", "arpa", -6, -0.15), ("bajo", "contrabajo pizz.", -3, 0.05)]},
}


def seconds(beats):
    return beats * 60 / BPM


def check_music(score, scenes=SCENES, end=END, motif_at=(SCENES[2],)):
    """Lo que pide el encargo y lo que ya descartó la persona, sobre las notas escritas. `motif_at`: las escenas que abre el motivo."""
    for voice, notes in score.items():
        for note in notes:
            if note[1] < 0 or seconds(note[1]) > seconds(end) - TAIL_S - 1:
                raise ValueError(f"{voice}: {note} empieza fuera de la música o casi sobre el fundido")
        if max(n[0] for n in notes) > TOP:
            raise ValueError(f"{voice}: demasiado agudo, la persona lo descartó (Q-66)")
    line = sorted(score["canto"], key=lambda n: n[1])
    begin = line[0][1]
    for a, b in zip(line, line[1:]):
        rest = b[1] - a[1] - a[2]
        if rest < -1e-6:
            raise ValueError(f"canto: {a} pisa la siguiente")
        if rest >= REST - 1e-6:
            begin = b[1]
        if b[1] - begin > PHRASE:
            raise ValueError(f"canto: la frase que empieza en el pulso {begin} no deja sitio a la voz")
    for beat in scenes[1:]:
        if not all(any(n[1] == beat for n in score[voice]) for voice in ("canto", "bajo")):
            raise ValueError(f"en el pulso {beat} empieza una escena y no cambia nada")
    for beat in motif_at:
        if tuple(n[0] for n in line if beat - 2 <= n[1] <= beat) != BRAND:
            raise ValueError(f"canto: el motivo de la entrada no abre la escena del pulso {beat}")
    if line[-1][0] % 12 or max(score["bajo"], key=lambda n: n[1])[0] % 12:
        raise ValueError("no acaba en do")


def perform(score, scenes=SCENES, seed=sonido.SEED):
    """{voz: [(nota, fuerza, inicio, fin)]} en segundos, con las variaciones pequeñas de una mano; más peso donde empieza una escena."""
    played = {}
    for voice, notes in score.items():
        rng, out = random.Random(f"{seed}-{voice}"), []
        for pitch, beat, length in sorted(notes, key=lambda n: (n[1], n[0])):
            force = FORCE[voice] + rng.uniform(-4, 4) + (4 if beat in scenes else -4 if beat % 1 else 0)
            begin = seconds(beat) + 0.01 + max(-0.01, min(0.012, rng.gauss(0, 0.006)))
            out.append((pitch, round(force), begin, max(seconds(beat + length) + 0.05, begin + 0.12)))
        played[voice] = sonido.damped(out)
    return played


def problems(base, specs=SAMPLES):
    reach = {}
    for spec in specs.values():
        for voice, instrument, *_ in spec["partes"]:
            reach.setdefault(instrument, set()).update(n[0] for n in spec["musica"][voice])
    return sonido.missing(base, works=[], reach=reach)


def render(base, folder, name, spec, scenes=SCENES, end=END):
    """Dentro de la imagen: toca y mezcla una."""
    import numpy as np
    from scipy.io import wavfile
    facts, used, loose = {}, {}, {}
    notes = sonido.without_unisons(spec["partes"], perform(spec["musica"], scenes))
    mix = sonido.mix_parts(base, folder, name, spec["partes"], notes, sonido.room(), spec["sala"], seconds(end), facts, used, loose, low=("bajo",), tail_s=TAIL_S,
                           measure_width=sonido.WIDTH, pad=True)
    wavfile.write(folder / f"{name}.f64.wav", RATE, mix)
    mono = 10 * np.log10(np.mean(mix ** 2) / np.mean(mix.mean(1) ** 2))
    return {"bandas": sonido.shares(mix, RATE), "perdida_en_mono_db": round(float(mono), 1), "partes_sueltas": loose,
            "dudosas": sorted(str(Path(p).relative_to(base / "bancos")) for p, f in facts.items() if f["dudosa"]),
            "muestras_de_banco": {k: sorted(v) for k, v in used.items()}}


def inside(base, folder):
    """Las dos a la vez: cada una es un proceso y no comparten nada."""
    with ProcessPoolExecutor(len(SAMPLES)) as pool:
        jobs = {name: pool.submit(render, Path(base), Path(folder), name, spec) for name, spec in SAMPLES.items()}
        report = {name: job.result() for name, job in jobs.items()}
    (Path(folder) / "medidas.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))


# --- La guía ---------------------------------------------------------------------------------------------------------------------------------

def read_text(path):
    """{cifras: 2 textos, preguntas: 3, orden: texto, panel: texto, voz: 3}. Los avisos no dicen lo que pone."""
    eco.check_text_outside_repo(path)
    if not Path(path).is_file():
        raise SystemExit(f"falta el texto de la guía: {path}")
    text = json.loads(Path(path).read_text(encoding="utf-8"))
    for key, count in (("cifras", 2), ("preguntas", 3), ("orden", 1), ("panel", 1), ("voz", 3)):
        value = text.get(key) if isinstance(text, dict) else None
        lines = [value] if count == 1 else value
        if not isinstance(lines, list) or len(lines) != count or not all(isinstance(t, str) and t.strip() for t in lines):
            raise SystemExit(f"{path}: en «{key}» tiene que haber {count} texto(s)")
    return text


def guide_filter(script, folder):
    """La imagen: dos cifras, una terminal con tres preguntas y el panel que se abre; debajo, lo que dirá la voz y una barra con el avance."""
    def text(content, x, y, size, color, start, end=END):
        path = folder / f"{len(list(folder.iterdir()))}.txt"
        path.write_text(content, encoding="utf-8")
        return (f"drawtext=fontfile='{eco.FONT}':textfile='{path}':expansion=none:x={x}:y={y}:fontsize={size}:fontcolor={color}:line_spacing=10:"
                f"enable='gte(t,{seconds(start)})*lt(t,{seconds(end)})'")

    def box(x, y, w, h, color, start=0, end=END):
        return f"drawbox=x={x}:y={y}:w={w}:h={h}:color={color}:t=fill:enable='gte(t,{seconds(start)})*lt(t,{seconds(end)})'"

    _, lost, panel = SCENES
    out = [text("Guía para escuchar la música. No es el vídeo final.", 30, 20, 18, "0x7d879f", 0)]
    out += [text(line, "(w-text_w)/2", 190 + 110 * i, 46, "0xffd36b" if i else "white", i * 8, lost) for i, line in enumerate(script["cifras"])]
    out += [box(140, 80, 1000, 400, "0x05070d", lost), text(">", 170, 430, 28, "0x7de08a", lost)]
    out += [text(line, 260 + 60 * i, 130 + 90 * i, 36, "white", beat, panel) for i, (line, beat) in enumerate(zip(script["preguntas"], QUESTIONS))]
    out += [text(script["orden"], 205, 430, 28, "0x7de08a", panel - 1.5), box(170, 110, 940, 290, "0x18233d", panel),
            text(script["panel"], 200, 130, 34, "0xffd36b", panel)]
    out += [box(200, 200 + 45 * i, width, 22, "0x5aa9ff", panel + i / 2) for i, width in enumerate((620, 480, 780, 350))]
    for line, start, end in zip(script["voz"], SCENES, (*SCENES[1:], END)):
        out.append(text(textwrap.fill(line, 78), "(w-text_w)/2", 530, 26, "0xE8E6E0", start, end))
    out += [box(140, 684, 1000, 6, "0x2a3350"), *(box(140 + round(1000 * beat / END), 676, 3, 22, "0x5aa9ff") for beat in SCENES[1:])]
    return f"[0:v]{','.join(out)}[s];color=c=white:s=6x22:r=25:d={SECONDS}[h];[s][h]overlay=x='140+1000*t/{SECONDS}':y=676:shortest=1[v]"


def guide(script, folder, out):
    """La misma imagen para las dos, sin sonido."""
    texts = folder / "textos"
    texts.mkdir()
    arreglos.ffmpeg("-f", "lavfi", "-i", f"color=c=0x0c1120:s=1280x720:r=25:d={SECONDS}", "-filter_complex", guide_filter(script, texts), "-map", "[v]",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", 20, "-pix_fmt", "yuv420p", "-t", SECONDS, out)


# --- En el anfitrión -------------------------------------------------------------------------------------------------------------------------

def files(names, extra=()):
    """Todo lo que escribe la orden, desde `--salida`."""
    return {"fuentes.json", *extra, *(f"pistas/{n}.wav" for n in names), *(f"escucha/{n}.mp4" for n in names)}


def check_folder(out, redo=False, names=tuple(SAMPLES), extra=()):
    """`--salida` se sustituye entera: solo puede tener lo de esta orden."""
    out = Path(out)
    if out.is_symlink() or out.exists() and not out.is_dir():
        raise SystemExit(f"{out} no es una carpeta: elige otra en --salida")
    there = {str(p.relative_to(out)) for p in out.rglob("*") if p.is_symlink() or not p.is_dir()}
    if there - files(names, extra):
        raise SystemExit(f"en {out} hay cosas que no son de esta orden ({', '.join(sorted(there - files(names, extra)))}): elige otra carpeta en --salida")
    if there and not redo:
        raise SystemExit(f"en {out} ya hay muestras: para sustituirlas, --rehacer")


def check_level(name, wav, target, peak=sonido.PEAK):
    """El volumen y el pico de un WAV, que tienen que ser `target` LUFS ±0,3 sin pasar de `peak` dBTP."""
    level = sonido.loudness(wav)
    if level["pico"] > peak or abs(level["lufs"] - target) > 0.3:
        raise SystemExit(f"{name}: {level} fuera de {target:.1f} LUFS ±0,3 y {peak} dBTP")
    return level


def finish(name, folder, new, gain, target, length=SECONDS):
    """El WAV de una a su volumen, comprobado, y puesto sobre la guía."""
    wav = new / f"pistas/{name}.wav"
    arreglos.ffmpeg("-i", folder / f"{name}.f64.wav", "-af", f"volume={gain:.3f}dB:precision=double", "-ar", RATE, "-c:a", "pcm_s24le", wav)
    if len(eco.read_pcm(wav)) != round(length * RATE) * 6:
        raise SystemExit(f"{name}: no dura {length} s exactos")
    final = check_level(name, wav, target)
    arreglos.ffmpeg("-i", folder / "guia.mp4", "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-t", length,
                    "-movflags", "+faststart", new / f"escucha/{name}.mp4")
    return {**final, "sha256": hashlib.sha256(wav.read_bytes()).hexdigest()}


def make(base, out, text=TEXT, redo=False):
    for spec in SAMPLES.values():
        check_music(spec["musica"])
    sonido.check_outside_repo(out)
    check_folder(out, redo)
    script = read_text(text)
    if not eco.FONT.is_file():
        raise SystemExit(f"falta la letra para el vídeo: {eco.FONT}")
    found = problems(base)
    if found:
        raise SystemExit("No se puede tocar; instálalo como dice motor/muestreado.md:\n- " + "\n- ".join(found))
    base, out = Path(base).resolve(), Path(out).resolve()
    (base / "trabajo").mkdir(exist_ok=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    with eco.temporary(base / "trabajo", "gvterm-") as folder, eco.temporary(out.parent, ".nuevas-") as new, ThreadPoolExecutor(2) as pool:
        for part in ("pistas", "escucha"):
            (new / part).mkdir()
        picture = pool.submit(guide, script, folder, folder / "guia.mp4")
        subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{base}:{base}:ro", "-v", f"{folder}:{folder}", "-v", f"{Path(__file__).resolve().parent}:/p:ro",
                        sonido.IMAGE, "python3", "-I", "/p/gvterm.py", "dentro", "--base", str(base), "--trabajo", str(folder)], check=True)
        picture.result()
        report = json.loads((folder / "medidas.json").read_text())
        target, gains = sonido.shared_gain({n: sonido.loudness(folder / f"{n}.f64.wav") for n in SAMPLES})
        done = {n: pool.submit(finish, n, folder, new, gains[n], target) for n in SAMPLES}
        card = {"que_es": "Dos muestras para el vídeo de GVTerm, de 25 s. Las cifras son hechos, no calidad.", "musica": "propia del taller",
                "licencia": "se puede publicar en redes y YouTube con el crédito", "creditos": arreglos.CREDIT,
                "bancos": {k: sonido.BANKS[k] for k in ("salamander", "vsco2", "vcsl")}, "semilla": sonido.SEED, "limitador": "no hay", "tono": "do mayor",
                "pulsos_por_minuto": BPM, "segundos": SECONDS, "escenas_s": [seconds(b) for b in SCENES], "objetivo_lufs": round(target, 1),
                "muestras": {n: {"que": spec["que"], "partes": spec["partes"], **done[n].result(), **report[n]} for n, spec in SAMPLES.items()}}
        (new / "fuentes.json").write_text(json.dumps(card, ensure_ascii=False, indent=1) + "\n")
        new.chmod(0o755)
        check_folder(out, redo)
        tribu.swap(new, out)
    return card


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("orden", choices=("comprobar", "hacer", "dentro"))
    parser.add_argument("--base", default=str(sonido.BASE))
    parser.add_argument("--salida")
    parser.add_argument("--texto", default=str(TEXT))
    parser.add_argument("--trabajo")
    parser.add_argument("--rehacer", action="store_true", help="sustituye lo que ya haya en --salida")
    args = parser.parse_args(argv)
    if args.orden == "dentro":
        inside(args.base, args.trabajo)
        return 0
    if args.orden == "comprobar":
        for spec in SAMPLES.values():
            check_music(spec["musica"])
        found = problems(args.base)
        print("\n".join(found) or "Está todo: la música y los bancos.")
        return 1 if found else 0
    if not args.salida:
        parser.error("hacer necesita --salida")
    card = make(args.base, args.salida, args.texto, args.rehacer)
    for name, sample in card["muestras"].items():
        print(name, {k: sample[k] for k in ("lufs", "lra", "pico", "bandas", "perdida_en_mono_db", "dudosas")})
    return 0


if __name__ == "__main__":
    sys.exit(main())
