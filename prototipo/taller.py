#!/usr/bin/env python3
"""La música del vídeo del taller, P-rcq2hn (GVMG-84): 25 s sin voz, con instrumentos grabados.

  python3 taller.py comprobar [--base <carpeta>]
  python3 taller.py hacer --salida <carpeta> [--video <mp4>] [--marca <carpeta>] [--base <carpeta>] [--rehacer]

Dos candidatas; elige la persona tras la Escucha. La melodía nace de las cuatro notas de la entrada de marca (sol, do, si, mi), una octava más abajo, y la
última cae en los cambios del vídeo. Sin golpes, batería, efectos ni limitador. Con `--video`, cada una se monta sobre la imagen, entre la entrada y el
cierre de `marca.py`. `--salida` va fuera del repo y se sustituye entera. Instrumentos y mezcla: `sonido.py`; plan: `docs/tasks/P-rcq2hn.md`.
"""
import argparse
import hashlib
import json
import random
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))     # dentro de la imagen se corre con -I
import arreglos  # noqa: E402
import bases  # noqa: E402
import eco  # noqa: E402
import sonido  # noqa: E402
import tribu  # noqa: E402

RATE = sonido.RATE
SECONDS, TAIL_S = 25.0, 0.7             # el fundido del final cae sobre la última nota, que ya se apaga
FRAME_S = 1.01 / 30                     # un fotograma, con holgura para el redondeo
BPM = 96                                # a este paso las cinco marcas caen en un pulso entero
MARKS = {"cambio-1": 1.88, "cambio-2": 6.25, "cambio-3": 12.5, "cambio-4": 17.5, "cambio-5": 21.25}       # segundos, ±MARK_S; qué son, en la petición
MARK_S, GAP_S, GAP_DB = 0.2, 0.5, -50   # un hueco es medio segundo o más por debajo de ese nivel (dBFS)
FINGERPRINT = "c4b9baf6"                # la huella de las marcas, que se devuelve con el archivo
PEAK = -1.0                             # dBTP que admite el encargo
TOP = 67                                # más arriba, a la persona le suena a xilófono (Q-66)
BRAND = (5, -1, 5)                      # lo que sube y baja el motivo de la entrada
MARCA = sonido.BASE.parent / "escuchas/marca"
FORCE = {"canto": 74, "contesta": 56, "acordes": 50, "bajo": 66}
ROLL = 0.05                             # pulsos entre las notas de un acorde desplegado


def rolled(beat, notes, length):
    return [(n, beat + ROLL * i, length) for i, n in enumerate(notes)]


# (nota MIDI, pulso, duración en pulsos). Pulsos de las marcas: 3, 10, 20, 28 y 34; el final es el 40.
PIANO = {
    # El motivo entra en corcheas y se posa en cada marca. En la 20, en la menor, corto y seco; en la 28, casi solo; en la 34 vuelve entero y baja a do.
    "canto": [(55, 1.5, .5), (60, 2, .5), (59, 2.5, .5), (64, 3, 2), (62, 5, 1), (60, 6, .5), (59, 6.5, .5), (62, 7, 1.4),
              (57, 8.5, .5), (62, 9, .5), (60, 9.5, .5), (65, 10, 2), (64, 12, 1), (62, 13, 1.4), (55, 14.5, .5), (60, 15, .5), (59, 15.5, .5), (64, 16, 2),
              (62, 18, 1.5), (59, 19.5, .4),
              (52, 20, .25), (57, 21, .25), (56, 21.5, .25), (60, 22, .25), (52, 24, .25), (57, 25, .25), (56, 25.5, .25), (59, 26, .25),
              (60, 28, 1.5), (59, 29.5, .5), (57, 30, 2.4), (55, 32.5, .5), (60, 33, .5), (59, 33.5, .5), (64, 34, 1), (62, 35, 1), (60, 36, 4)],
    "contesta": [(55, 4, 1), (52, 4.5, .5), (55, 5.5, 1.4), (53, 7.5, 1), (57, 11, 1), (60, 11.5, 1.4), (59, 13.5, 1), (55, 16.5, .5), (60, 17, .9), (55, 18.5, 1)],
    "acordes": [*rolled(0, (55, 60), 1.4), *rolled(3, (55, 60), 1), *rolled(10, (57, 60), 1), *rolled(16, (55, 60), .5), *rolled(34, (55, 60), 1),
                *rolled(35, (53, 59), 1), *rolled(36, (52, 55), 4)],
    "bajo": [(48, 0, 2.9), (48, 3, 2), (47, 5, 2), (50, 7, 1.4), (43, 8.5, 1.4), (41, 10, 2.9), (43, 13, 1.4), (40, 14.5, 1.4), (48, 16, 2), (47, 18, 1.9),
             (45, 20, .4), (40, 22.5, .4), (45, 23, .4), (44, 24, .4), (40, 26.5, .4), (40, 27, .8), (43, 34, 1), (43, 35, .9), (36, 36, 4)],
    "solo": [(53, 28, 2.9), (55, 31, 2.5)],
}
HARP = {
    # La misma idea, en negras: el motivo ya anda desde el segundo 0 y llega a las marcas sin prisa.
    "canto": [(55, 0, 1), (60, 1, 1), (59, 2, 1), (64, 3, 2.4), (62, 5.5, .5), (60, 6, 1), (57, 7, 1), (62, 8, 1), (60, 9, 1), (65, 10, 2), (67, 12, 1),
              (65, 13, 1), (64, 14, 2), (62, 16, 1), (64, 17, 1), (62, 18, 1.5), (59, 19.5, .4),
              (52, 20, .25), (57, 21, .25), (56, 22, .25), (60, 23, .25), (52, 24, .25), (57, 25, .25), (56, 26, .25), (59, 27, .25),
              (60, 28, 1.5), (57, 29.5, 1.5), (55, 31, 1), (60, 32, 1), (59, 33, 1), (64, 34, 1), (62, 35, 1), (60, 36, 4)],
    "contesta": [(55, 4, .5), (57, 4.5, .5), (55, 5, 1), (57, 11, .5), (60, 11.5, 1.4), (55, 15, .5), (57, 15.5, .5), (53, 17, 1), (55, 19, .9)],
    "acordes": [*rolled(3, (52, 55, 60), 2), *rolled(10, (53, 57, 60), 2), *rolled(14, (52, 55, 60), 1), *rolled(16, (53, 57), 1), *rolled(18, (53, 55), 1),
                *rolled(34, (52, 55, 60), 1), *rolled(35, (53, 55, 59), 1), *rolled(36, (48, 52, 55), 4)],
    "bajo": [(48, 0, 2.9), (48, 3, 2.9), (45, 6, 1), (43, 7, 2.9), (41, 10, 2), (43, 12, 1.9), (48, 14, 1.9), (50, 16, 1.9), (43, 18, 1.9),
             (45, 20, .4), (45, 20.5, .4), (40, 22, .4), (45, 23.5, .4), (44, 24, .4), (44, 24.5, .4), (40, 26, .4), (40, 27.5, .5), (43, 34, 1), (43, 35, .9), (36, 36, 4)],
    "solo": [(53, 28, 2.9)],
}
WORK = {"segundos": SECONDS, "muestras": {
    "taller-1-piano": {
        "que": "Piano de cola delante: canta tranquilo, el arpa le contesta y el contrabajo anda debajo", "musica": PIANO, "sala": -15,
        "partes": [("canto", "piano", 0, 0.0), ("solo", "piano", -6, 0.0), ("contesta", "arpa", -4, -0.3), ("acordes", "arpa", -5, -0.3), ("bajo", "piano", -8, -0.05),
                   ("bajo", "contrabajo pizz.", -3, 0.1)]},
    "taller-2-arpa": {
        "que": "Arpa delante, como en la entrada y el cierre: anda en notas iguales, sin prisa, y el piano la acompaña por debajo", "musica": HARP, "sala": -15,
        "partes": [("canto", "arpa", 0, -0.05), ("solo", "arpa", -6, -0.05), ("contesta", "piano", -5, 0.25), ("acordes", "piano", -7, 0.2),
                   ("bajo", "contrabajo pizz.", -3, 0.1)]}}}


def seconds(beats):
    return beats * 60 / BPM


def check_music(score):
    """Lo que pide el encargo y lo que ya descartó la persona, sobre las notas escritas."""
    for voice, notes in score.items():
        if not notes:
            raise ValueError(f"{voice}: no tiene notas")
        for note in notes:
            if note[1] < 0 or seconds(note[1]) > SECONDS - TAIL_S - 1:
                raise ValueError(f"{voice}: {note} empieza fuera de la música o casi sobre el fundido")
    if max(n[0] for n in score["canto"]) > TOP:
        raise ValueError("canto: demasiado agudo, la persona lo descartó (Q-66)")
    line = sorted(score["canto"], key=lambda n: n[1])
    for a, b in zip(line, line[1:]):
        if a[1] + a[2] > b[1] + 1e-6:
            raise ValueError(f"canto: {a} pisa la siguiente")
    pitches = [n[0] for n in line]
    if tuple(b - a for a, b in zip(pitches[:4], pitches[1:4])) != BRAND:
        raise ValueError("canto: no empieza con el motivo de la entrada")
    if pitches[-1] % 12 or max(score["bajo"], key=lambda n: n[1])[0] % 12:
        raise ValueError("no acaba en do, el tono del cierre")
    for name, second in MARKS.items():
        if not all(any(abs(seconds(n[1]) - second) <= MARK_S for n in notes) for notes in (line, score["bajo"] + score["solo"])):
            raise ValueError(f"en la marca «{name}» no cambia nada")


def perform(score, seed=sonido.SEED):
    """{voz: [(nota, fuerza, inicio, fin)]} en segundos, con las variaciones pequeñas de una mano; un poco más de peso donde cae una marca."""
    played = {}
    for voice, notes in score.items():
        rng, out = random.Random(f"{seed}-{voice}"), []
        for pitch, beat, length in sorted(notes, key=lambda n: (n[1], n[0])):
            at = seconds(beat)
            mark = any(abs(at - second) <= 0.05 for second in MARKS.values())
            force = FORCE.get(voice, FORCE["contesta"]) + rng.uniform(-4, 4) + (4 if mark else -4 if beat % 1 else 0)
            begin = at + 0.01 + max(-0.01, min(0.012, rng.gauss(0, 0.006)))
            out.append((pitch, round(force), begin, max(at + seconds(length) + 0.05, begin + 0.12)))
        played[voice] = sonido.damped(out)
    return played


def problems(base):
    reach = {}
    for spec in WORK["muestras"].values():
        for voice, instrument, *_ in spec["partes"]:
            reach.setdefault(instrument, set()).update(n[0] for n in spec["musica"][voice])
    return sonido.missing(base, works=[], reach=reach)


def inside(base, folder):
    """Dentro de la imagen: toca y mezcla las dos."""
    import numpy as np
    from scipy.io import wavfile
    base, folder = Path(base), Path(folder)
    hall, facts, loose, report = sonido.room(), {}, {}, {}
    for name, spec in WORK["muestras"].items():
        used, notes = {}, sonido.without_unisons(spec["partes"], perform(spec["musica"]))
        mix = sonido.mix_parts(base, folder, name, spec["partes"], notes, hall, spec["sala"], SECONDS, facts, used, loose, low=("bajo",), tail_s=TAIL_S,
                               measure_width=sonido.WIDTH, pad=True)
        wavfile.write(folder / f"{name}.f64.wav", RATE, mix)
        mono = 10 * np.log10(np.mean(mix ** 2) / np.mean(mix.mean(1) ** 2))
        report[name] = {"bandas": sonido.shares(mix, RATE), "perdida_en_mono_db": round(float(mono), 1), "muestras_de_banco": {k: sorted(v) for k, v in used.items()}}
    report["partes_sueltas"] = loose
    report["dudosas"] = sorted(str(Path(p).relative_to(base / "bancos")) for p, f in facts.items() if f["dudosa"])
    (folder / "medidas.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))


# --- En el anfitrión -------------------------------------------------------------------------------------------------------------------------

def gaps(path):
    """[(desde, hasta)] de los huecos, sin contar el que llega al final si empieza con el fundido: ahí se apaga la última nota."""
    said = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", f"silencedetect=noise={GAP_DB}dB:d={GAP_S}", "-f", "null", "-"],
                          capture_output=True, text=True, check=True).stderr
    starts, ends = ([float(x) for x in re.findall(rf"silence_{k}: (-?[\d.]+)", said)] for k in ("start", "end"))
    ends += [SECONDS] * (len(starts) - len(ends))
    return [(a, b) for a, b in zip(starts, ends) if not (b >= SECONDS - 0.05 and a >= SECONDS - TAIL_S - 0.01)]


def check_wav(path):
    if len(eco.read_pcm(path)) != round(SECONDS * RATE) * 6:
        raise SystemExit(f"{path.name}: no dura {SECONDS} s exactos")
    found = gaps(path)
    if found:
        raise SystemExit(f"{path.name}: hay huecos de {GAP_S} s o más: {found}")


def on_picture(video, wav, brand, out):
    """La entrada, el vídeo con la música y el cierre, seguidos."""
    pictures = [brand / "entrada-1.mp4", video, brand / "cierre/cierre-6.mp4"]
    sounds = [brand / "entrada-1.wav", wav, brand / "cierre/cierre-6.wav"]
    shape = "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,format=yuv420p"
    graph = ";".join([*(f"[{i}:v]{shape}[v{i}]" for i in range(3)), *(f"[{i + 3}:a]aresample={RATE}[a{i}]" for i in range(3)),
                      "".join(f"[v{i}][a{i}]" for i in range(3)) + "concat=n=3:v=1:a=1[v][a]"])
    arreglos.ffmpeg(*(x for path in (*pictures, *sounds) for x in ("-i", path)), "-filter_complex", graph, "-map", "[v]", "-map", "[a]", "-c:v", "libx264",
                    "-preset", "veryfast", "-crf", 20, "-c:a", "aac", "-b:a", "384k", "-movflags", "+faststart", out)


def make(base, out, video=None, brand=MARCA, redo=False):
    names = WORK["muestras"]
    for spec in names.values():
        check_music(spec["musica"])
    sonido.check_outside_repo(out)
    films = [f"{n}-montada.mp4" for n in names]
    bases.check_folder(out, WORK, redo, films)
    found = problems(base)
    if video:
        needed = [Path(video), *(Path(brand) / p for p in ("entrada-1.mp4", "entrada-1.wav", "cierre/cierre-6.mp4", "cierre/cierre-6.wav"))]
        found += [f"falta para el montaje: {p}" for p in needed if not p.is_file()]
        if Path(video).is_file() and abs(sonido.seconds_of(video) - SECONDS) > FRAME_S:       # uno más largo dejaría un hueco antes del cierre
            found.append(f"el vídeo no dura {SECONDS} s: {video}")
    if found:
        raise SystemExit("No se puede tocar; instálalo como dice motor/muestreado.md:\n- " + "\n- ".join(found))
    base, out = Path(base).resolve(), Path(out).resolve()
    (base / "trabajo").mkdir(exist_ok=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    with eco.temporary(base / "trabajo", "taller-") as folder, eco.temporary(out.parent, ".nuevas-") as new:
        subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{base}:{base}:ro", "-v", f"{folder}:{folder}", "-v", f"{Path(__file__).resolve().parent}:/p:ro",
                        sonido.IMAGE, "python3", "-I", "/p/taller.py", "dentro", "--base", str(base), "--trabajo", str(folder)], check=True)
        report = json.loads((folder / "medidas.json").read_text())
        target, gains = sonido.shared_gain({n: sonido.loudness(folder / f"{n}.f64.wav") for n in names})
        card = {"que_es": "Candidatas para el vídeo del taller, de 25 s. Las cifras son hechos, no calidad.", "musica": "propia del taller",
                "licencia": "se puede publicar en redes y YouTube con el crédito", "creditos": arreglos.CREDIT,
                "bancos": {k: sonido.BANKS[k] for k in ("salamander", "vsco2", "vcsl")}, "semilla": sonido.SEED, "limitador": "no hay", "tono": "do mayor",
                "pulsos_por_minuto": BPM, "segundos": SECONDS, "marcas_s": MARKS, "huella_de_marcas": FINGERPRINT, "objetivo_lufs": round(target, 1),
                "dudosas": report["dudosas"], "partes_sueltas": report["partes_sueltas"], "muestras": {}}
        for name, spec in names.items():
            wav = new / f"{name}.wav"
            arreglos.ffmpeg("-i", folder / f"{name}.f64.wav", "-af", f"volume={gains[name]:.3f}dB:precision=double", "-ar", RATE, "-c:a", "pcm_s24le", wav)
            check_wav(wav)
            arreglos.ffmpeg("-i", wav, "-c:a", "libmp3lame", "-b:a", "320k", new / f"{name}.mp3")
            final = sonido.loudness(wav)
            if final["pico"] > PEAK or abs(final["lufs"] - target) > 0.3:
                raise SystemExit(f"{name}: {final} fuera de {target:.1f} LUFS ±0,3 y {PEAK} dBTP")
            if video:
                on_picture(Path(video), wav, Path(brand), new / f"{name}-montada.mp4")
            card["muestras"][name] = {"que": spec["que"], "partes": spec["partes"], **final, **report[name], "sha256": hashlib.sha256(wav.read_bytes()).hexdigest()}
        (new / "fuentes.json").write_text(json.dumps(card, ensure_ascii=False, indent=1) + "\n")
        new.chmod(0o755)
        bases.check_folder(out, WORK, redo, films)
        tribu.swap(new, out)
    return card


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("orden", choices=("comprobar", "hacer", "dentro"))
    parser.add_argument("--base", default=str(sonido.BASE))
    parser.add_argument("--salida")
    parser.add_argument("--video")
    parser.add_argument("--marca", default=str(MARCA))
    parser.add_argument("--trabajo")
    parser.add_argument("--rehacer", action="store_true", help="sustituye lo que ya haya en --salida")
    args = parser.parse_args(argv)
    if args.orden == "dentro":
        inside(args.base, args.trabajo)
        return 0
    if args.orden == "comprobar":
        for spec in WORK["muestras"].values():
            check_music(spec["musica"])
        found = problems(args.base)
        print("\n".join(found) or "Está todo: la música y los bancos.")
        return 1 if found else 0
    if not args.salida:
        parser.error("hacer necesita --salida")
    card = make(args.base, args.salida, args.video, args.marca, args.rehacer)
    print(json.dumps({k: v for k, v in card.items() if k != "bancos"}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
