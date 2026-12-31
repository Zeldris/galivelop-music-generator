#!/usr/bin/env python3
"""La música entera del vídeo de GVTerm, P-knz35d (GVMG-99): 65 s bajo la voz, sobre la Dirección que eligió la persona, `gvterm-2-trama` (Q-100).

  python3 gvterm_entera.py comprobar [--base <carpeta>]
  python3 gvterm_entera.py hacer --salida <carpeta> [--texto <json>] [--base <carpeta>] [--rehacer]

Ocho escenas con tiempos estimados: cada una se escribe desde su propio pulso 0, para alargarla o acortarla por compases cuando llegue la locución. Los cuatro
primeros compases son los de la muestra. La guía y su texto, como en `gvterm.py`, de donde salen el sonido, la mezcla y las comprobaciones.
"""
import argparse
import json
import subprocess
import sys
import textwrap
from concurrent.futures import ThreadPoolExecutor
from itertools import accumulate
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))     # dentro de la imagen se corre con -I
import arreglos  # noqa: E402
import direccion  # noqa: E402
import eco  # noqa: E402
import gvterm  # noqa: E402
import sonido  # noqa: E402
import tribu  # noqa: E402
from gvterm import rolled, seconds  # noqa: E402

NAME, SAMPLE = "gvterm", "gvterm-2-trama"
SHEET = Path(__file__).resolve().parent.parent / "encargos/P-knz35d.direccion.json"
TEXT = gvterm.TEXT.with_name("P-knz35d-entera.json")

# Dónde pellizca cada cuerda en un compás: (a, b) son las dos notas graves, de chelo, y (c, d) las dos medias, de viola.
FIGURES = {
    "a": ("a0 b1.5 a2 b3", "c1 d2.5 c3.5"),
    "b": ("a0 b1 b2.5", "c.5 d2 c3"),
    "c": ("a0 b2 a3.5", "d1 c1.5 d3"),
    "violas": ("a0 b2.5", "c.5 d1.5 c2 d3.5"),
    "corre": ("a0 b.5 a1.5 b2 a3", "c1 d2.5 c3.5"),              # todas las corcheas, entre las dos
    "corre-2": ("a0 b1 a1.5 b2.5 a3.5", "c.5 d2 c3"),
    "teclea": ("a0 b.5 a1 b1.5", "c2 d3"),
    "para": ("a0 b1 a2", "c.5 d1.5"),                            # se aparta en el último pulso, para que se oiga llegar la escena
}


def weave(*bars):
    """{trama-grave, trama-alta} de unos compases: (compás de la escena, graves, medias, figura)."""
    out = {"trama-grave": [], "trama-alta": []}
    for bar, low, high, figure in bars:
        pitch = dict(zip("abcd", (*low, *high)))
        for voice, places in zip(out, FIGURES[figure]):
            out[voice] += [(pitch[p[0]], 4 * bar + float(p[1:]), .4) for p in places.split()]
    return out


# Cada escena: compases que dura y notas (nota MIDI, pulso de la escena, duración en pulsos).
STORY = [
    ("cifras", 4, {                     # do, fa, re menor, sol
        "canto": [(55, 3, 1), (60, 4, 3.4), (62, 8, 1.9), (57, 10, 1.4), (59, 12, 3)],
        "contesta": [(55, 6, .5), (60, 6.5, 1), (59, 14, .5), (55, 14.5, 1)],
        "bajo": [(48, 0, 2.4), (41, 4, 2.4), (48, 7, .8), (50, 8, 2.4), (43, 12, 2.4), (47, 15, .8)],
        **weave((0, (48, 55), (60, 64), "a"), (1, (53, 57), (60, 64), "b"), (2, (50, 57), (60, 65), "c"), (3, (50, 55), (60, 62), "b"))}),
    ("se-pierde", 3, {                  # la menor, mi menor, fa: la trama se queda en una cuerda
        "canto": [(60, 0, 3), (59, 4, 2.9), (57, 8, 1.9), (55, 10.5, .5), (60, 11, .5), (59, 11.5, .5)],
        "contesta": [(64, 2, 1), (62, 6, 1)],
        "bajo": [(45, 0, 3), (40, 4, 3), (41, 8, 1.9), (43, 10, 1.8)],
        "trama-grave": [(52, 0, .4), (57, 2, .4), (52, 4, .4), (55, 6, .4), (53, 8, .4), (57, 9.5, .4)],
        "trama-alta": [(55, 11, .4), (59, 11.5, .4)]}),
    ("general", 3, {                    # do, fa y sol, la menor: vuelve entera
        "canto": [(64, 0, 3.4), (62, 4, 1.9), (59, 6, 1.4), (60, 8, 3.2)],
        "contesta": [*rolled(0, (52, 55, 60), 2), (57, 10, .5), (60, 10.5, 1)],
        "bajo": [(48, 0, 2.4), (43, 3, .8), (41, 4, 1.9), (43, 6, 1.8), (45, 8, 2.4), (43, 11, .8)],
        **weave((0, (48, 55), (60, 64), "a"), (1, (53, 57), (60, 62), "c"), (2, (52, 57), (60, 64), "b"))}),
    ("sesion", 3, {                     # fa, mi menor, re menor: pasa a las violas, más recogida
        "canto": [(60, 0, 2.4), (57, 3, .9), (59, 4, 3.3), (65, 8, 1.9), (62, 10, 1.4)],
        "contesta": [*rolled(0, (53, 57), 2), (55, 5.5, .5), (59, 6, 1.2), (53, 9.5, .5), (57, 10, 1.2)],
        "bajo": [(41, 0, 2.4), (48, 3, .8), (40, 4, 2.4), (47, 7, .8), (50, 8, 2.4), (45, 11, .8)],
        **weave((0, (53, 57), (60, 64), "violas"), (1, (52, 55), (59, 64), "violas"), (2, (50, 57), (60, 65), "violas"))}),
    ("procesos", 3, {                   # sol, la menor, fa y sol: corren todas las corcheas y el contrabajo anda
        "canto": [(62, 0, 3.4), (64, 4, 3.4), (60, 8, 1.9), (59, 10, 1.4)],
        "contesta": [(55, 1, .5), (59, 2.5, 1), (57, 5, .5), (60, 6.5, 1)],
        "bajo": [(43, 0, 1.4), (50, 2, .9), (43, 3, .9), (45, 4, 1.4), (52, 6, .9), (45, 7, .9), (41, 8, 1.9), (43, 10, 1.8)],
        **weave((0, (50, 55), (59, 62), "corre"), (1, (52, 57), (60, 64), "corre-2"), (2, (53, 57), (60, 62), "corre"))}),
    ("cuanto-pesa", 3, {                # do, la menor, fa y sol: la trama calla y el piano dice el motivo despacio, casi solo
        "canto": [(60, 0, 3), (55, 4, 1), (60, 5, 1), (59, 6, 1), (64, 7, 2.4), (62, 10, 1.4)],
        "contesta": [*rolled(0, (48, 52, 55), 4), (53, 9, .5), (57, 9.5, 1.4)],
        "bajo": [(48, 0, 3.4), (45, 4, 3.4), (41, 8, 1.9), (43, 10, 1.8)]}),
    ("dos-ordenes", 3, {                # re menor, sol, sol: dos llamadas iguales, una por orden, y se abre
        "canto": [(57, 0, 1), (62, 1, 1.4), (59, 4, 1), (62, 5, 1.4), (62, 8, 1.4), (55, 10.5, .5), (60, 11, .5), (59, 11.5, .5)],
        "contesta": [(53, 2.5, .5), (57, 3, .8), (55, 6.5, .5), (59, 7, .8), *rolled(8, (55, 59, 62), 2)],
        "bajo": [(50, 0, 2.4), (43, 4, 2.4), (43, 8, 1.4), (47, 10, 1.4)],
        **weave((0, (50, 57), (60, 65), "teclea"), (1, (50, 55), (59, 62), "teclea"), (2, (50, 55), (59, 62), "para"))}),
    ("pregunta", 4, {                   # do, fa, sol, do
        "canto": [(64, 0, 3.4), (60, 4, 1.9), (57, 6, 1.4), (59, 8, 1.9), (62, 10, 1.9), (60, 12, 4)],
        "contesta": [*rolled(0, (52, 55, 60), 2), (57, 5.5, .5), (60, 6.5, 1), *rolled(12, (52, 55, 60), 4)],
        "bajo": [(48, 0, 2.4), (43, 3, .8), (41, 4, 2.4), (45, 7, .8), (43, 8, 2.4), (43, 11, .8), (36, 12, 4)],
        **weave((0, (48, 55), (60, 64), "a"), (1, (53, 57), (60, 64), "b"), (2, (50, 55), (59, 62), "c")), }),
]
STORY[-1][2]["trama-grave"].append((48, 12, 2))
*SCENES, END = accumulate((4 * bars for _, bars, _ in STORY), initial=0)
SECONDS = seconds(END)
MOTIF_AT = tuple(start for start, (name, *_) in zip(SCENES, STORY) if name in ("general", "pregunta"))
MUSIC = {voice: [(pitch, start + beat, length) for start, (*_, notes) in zip(SCENES, STORY) for pitch, beat, length in notes.get(voice, [])]
         for voice in ("canto", "trama-grave", "trama-alta", "contesta", "bajo")}
PIECE = {**gvterm.SAMPLES[SAMPLE], "musica": MUSIC}


def check_music():
    for name, bars, notes in STORY:
        for voice, line in notes.items():
            if any(not 0 <= beat < 4 * bars for _, beat, _ in line):
                raise ValueError(f"{name}, {voice}: hay notas fuera de su escena")
    gvterm.check_music(MUSIC, SCENES, END, MOTIF_AT)


def check_choice():
    """La Puerta de Dirección (`docs/ddd.md`): la hoja vale entera y la pieza nace de la Muestra que eligió la persona. No se usa `direccion.refusal`
    porque pide `muestra` en el Encargo, y `gvmg.encargo/1` no lo admite: aquí la Muestra es `SAMPLE`."""
    try:
        sheet = json.loads(SHEET.read_text(encoding="utf-8"))
        found = direccion.sheet_problems(sheet, "P-knz35d", direccion.read_log(direccion.LOG), SHEET.parent)
    except (OSError, ValueError) as error:
        raise SystemExit(f"no se genera la pieza entera: no se puede leer: {error}") from None
    if not found and sheet["eleccion"]["muestra"] != SAMPLE:
        found = [f"la elegida es «{sheet['eleccion']['muestra']}» y esta pieza nace de «{SAMPLE}»"]
    if found:
        raise SystemExit("no se genera la pieza entera:\n- " + "\n- ".join(found))


# --- La guía ---------------------------------------------------------------------------------------------------------------------------------

def read_text(path):
    """[{ve: [[texto, pulso de la escena]…], voz: texto}], una por escena. Los avisos no dicen lo que pone."""
    eco.check_text_outside_repo(path)
    if not Path(path).is_file():
        raise SystemExit(f"falta el texto de la guía: {path}")
    script = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(script, list) or len(script) != len(STORY):
        raise SystemExit(f"{path}: tiene que ser una lista de {len(STORY)} escenas")
    for number, (scene, (_, bars, _)) in enumerate(zip(script, STORY), 1):
        try:
            good = scene["voz"].strip() and scene["ve"] and all(line.strip() and 0 <= beat < 4 * bars for line, beat in scene["ve"])
        except (AttributeError, KeyError, TypeError, ValueError):
            good = False
        if not good:
            raise SystemExit(f"{path}: la escena {number} lleva «voz» y «ve», con textos y pulsos de su escena")
    return script


def guide(script, folder, out):
    """Lo que se ve en cada escena, escrito, y debajo lo que dirá la voz y una barra con el avance."""
    texts = folder / "textos"
    texts.mkdir()

    def text(content, x, y, size, color, start, end):
        path = texts / f"{len(list(texts.iterdir()))}.txt"
        path.write_text(content, encoding="utf-8")
        return (f"drawtext=fontfile='{eco.FONT}':textfile='{path}':expansion=none:x={x}:y={y}:fontsize={size}:fontcolor={color}:line_spacing=10:"
                f"enable='gte(t,{seconds(start)})*lt(t,{seconds(end)})'")

    drawn = [text("Guía para escuchar la música. No es el vídeo final.", 30, 20, 18, "0x7d879f", 0, END), "drawbox=x=140:y=80:w=1000:h=400:color=0x05070d:t=fill",
             "drawbox=x=140:y=684:w=1000:h=6:color=0x2a3350:t=fill", *(f"drawbox=x={140 + round(1000 * b / END)}:y=676:w=3:h=22:color=0x5aa9ff:t=fill" for b in SCENES[1:])]
    for number, (scene, start, end) in enumerate(zip(script, SCENES, (*SCENES[1:], END)), 1):
        drawn.append(text(f"Escena {number} de {len(STORY)}", "w-text_w-30", 20, 18, "0x7d879f", start, end))
        drawn += [text(line, "(w-text_w)/2", 130 + 80 * i, 32, "0xffd36b" if i == len(scene["ve"]) - 1 else "white", start + beat, end)
                  for i, (line, beat) in enumerate(scene["ve"])]
        drawn.append(text(textwrap.fill(scene["voz"], 78), "(w-text_w)/2", 530, 26, "0xE8E6E0", start, end))
    graph = (f"[0:v]{','.join(drawn)}[s];color=c=white:s=6x22:r=25:d={SECONDS}[h];[s][h]overlay=x='140+1000*t/{SECONDS}':y=676:shortest=1[v]")
    arreglos.ffmpeg("-f", "lavfi", "-i", f"color=c=0x0c1120:s=1280x720:r=25:d={SECONDS}", "-filter_complex", graph, "-map", "[v]",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", 20, "-pix_fmt", "yuv420p", "-t", SECONDS, out)


# --- En el anfitrión -------------------------------------------------------------------------------------------------------------------------

def make(base, out, text=TEXT, redo=False):
    check_music()
    check_choice()
    sonido.check_outside_repo(out)
    gvterm.check_folder(out, redo, (NAME,))
    script = read_text(text)
    if not eco.FONT.is_file():
        raise SystemExit(f"falta la letra para el vídeo: {eco.FONT}")
    found = gvterm.problems(base, {NAME: PIECE})
    if found:
        raise SystemExit("No se puede tocar; instálalo como dice motor/muestreado.md:\n- " + "\n- ".join(found))
    base, out = Path(base).resolve(), Path(out).resolve()
    (base / "trabajo").mkdir(exist_ok=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    with eco.temporary(base / "trabajo", "gvterm-") as folder, eco.temporary(out.parent, ".nuevas-") as new, ThreadPoolExecutor(1) as pool:
        for part in ("pistas", "escucha"):
            (new / part).mkdir()
        picture = pool.submit(guide, script, folder, folder / "guia.mp4")
        subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{base}:{base}:ro", "-v", f"{folder}:{folder}", "-v", f"{Path(__file__).resolve().parent}:/p:ro",
                        sonido.IMAGE, "python3", "-I", "/p/gvterm_entera.py", "dentro", "--base", str(base), "--trabajo", str(folder)], check=True)
        picture.result()
        report = json.loads((folder / "medidas.json").read_text())
        target, gains = sonido.shared_gain({NAME: sonido.loudness(folder / f"{NAME}.f64.wav")})
        done = gvterm.finish(NAME, folder, new, gains[NAME], target, SECONDS)
        card = {"que_es": "La música del vídeo de GVTerm, con tiempos estimados. Las cifras son hechos, no calidad.", "musica": "propia del taller", "muestra": SAMPLE,
                "licencia": "se puede publicar en redes y YouTube con el crédito", "creditos": arreglos.CREDIT,
                "bancos": {k: sonido.BANKS[k] for k in ("salamander", "vsco2", "vcsl")}, "semilla": sonido.SEED, "limitador": "no hay", "tono": "do mayor",
                "pulsos_por_minuto": gvterm.BPM, "segundos": SECONDS, "escenas_s": {name: seconds(start) for start, (name, *_) in zip(SCENES, STORY)},
                "partes": PIECE["partes"], **done, **report}
        (new / "fuentes.json").write_text(json.dumps(card, ensure_ascii=False, indent=1) + "\n")
        new.chmod(0o755)
        gvterm.check_folder(out, redo, (NAME,))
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
        report = gvterm.render(Path(args.base), Path(args.trabajo), NAME, PIECE, SCENES, END)
        (Path(args.trabajo) / "medidas.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))
        return 0
    if args.orden == "comprobar":
        check_music()
        found = gvterm.problems(args.base, {NAME: PIECE})
        print("\n".join(found) or "Está todo: la música y los bancos.")
        return 1 if found else 0
    if not args.salida:
        parser.error("hacer necesita --salida")
    card = make(args.base, args.salida, args.texto, args.rehacer)
    print({k: card[k] for k in ("segundos", "escenas_s", "lufs", "lra", "pico", "bandas", "perdida_en_mono_db", "dudosas", "sha256")})
    return 0


if __name__ == "__main__":
    sys.exit(main())
