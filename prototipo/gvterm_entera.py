#!/usr/bin/env python3
"""La música entera del vídeo de GVTerm, P-knz35d (GVMG-99): 65 s bajo la voz, sobre la Dirección que eligió la persona, `gvterm-2-trama` (Q-100).

  python3 gvterm_entera.py comprobar [--base <carpeta>]
  python3 gvterm_entera.py hacer --salida <carpeta> [--texto <json>] [--base <carpeta>] [--rehacer]
  python3 gvterm_entera.py locucion --salida <carpeta> [--voz <carpeta>] [--base <carpeta>] [--rehacer]
  python3 gvterm_entera.py ficha --salida <carpeta> [--voz <carpeta>]

`hacer` es la pieza que aprobó la persona (Q-101), con tiempos estimados: ocho escenas, cada una escrita desde su propio pulso 0. Los cuatro primeros compases
son los de la muestra. `locucion` es la misma música ajustada a la locución real, una versión por idioma: cada escena dura los compases que pide su frase, y
salen la música, la voz montada, la mezcla, el vídeo de guía y la tabla de tiempos. La guía y su texto, como en `gvterm.py`, de donde salen el sonido, la
mezcla y las comprobaciones. `ficha` completa el `fuentes.json` de una carpeta de `locucion` ya hecha, sin tocar su audio.
"""
import argparse
import array
import json
import math
import os
import subprocess
import sys
import tempfile
import textwrap
import wave
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from itertools import accumulate
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))     # dentro de la imagen se corre con -I
import arreglos  # noqa: E402
import direccion  # noqa: E402
import eco  # noqa: E402
import encargo  # noqa: E402
import gvterm  # noqa: E402
import montaje  # noqa: E402
import procedencia  # noqa: E402
import sonido  # noqa: E402
import tribu  # noqa: E402
from gvterm import rolled, seconds  # noqa: E402

NAME, SAMPLE = "gvterm", "gvterm-2-trama"
SHEET = Path(__file__).resolve().parent.parent / "encargos/P-knz35d.direccion.json"
BRIEF = SHEET.with_name("P-knz35d.encargo.json")
LICENCE = "se puede publicar en redes y YouTube con el crédito"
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


# --- La locución ------------------------------------------------------------------------------------------------------------------------------

VOICE = Path.home() / ".local/share/galivelop-voice/proyectos/portal/escucha/entrega-2026-12-31-gvterm"
LANGUAGES = ("es", "en")
BAR_S = seconds(4)
LEAD, TAIL = (0.25, 0.5), 0.4           # s de aire antes de la frase (mínimo y máximo) y después (mínimo)
TOTAL = (60, 70)                        # s: lo que pide el Origen
MIX_LUFS, MIX_PEAK = -16, -1.2
SPOKEN_DB, SPOKEN_BELOW = -55, 20       # un trozo de 10 ms es habla a menos de 20 dB del nivel de la frase; desde ahí se sigue mientras pase de -55 dBFS sin cortarse
KEPT_S, FADE_S = 0.04, 0.03             # s que se guardan a cada lado al cortar, y la rampa, que acaba antes de que empiece la frase
NAMES = tuple(f"{NAME}-{language}{part}" for language in LANGUAGES for part in ("", "-voz", "-mezcla"))


def more(low, high, figure):
    """Los compases de trama de un compás nuevo."""
    return weave((0, low, high, figure))


# Lo que cambia al alargar o acortar una escena: los compases, en orden. Un número es un compás de la aprobada; lo demás, uno nuevo (pulsos 0 a 4) con el
# material de la escena. Siempre quedan su primer compás y el último.
VARIANTS = {
    ("cifras", 5): (0, 1, {"canto": [(57, 0, 1.9), (60, 2, 1.4)], "contesta": [(57, 2.5, .5), (60, 3, .8)], "bajo": [(41, 0, 2.4), (48, 3, .8)],
                           **more((53, 57), (60, 64), "a")}, 2, 3),
    ("se-pierde", 2): (0, 2),
    ("general", 4): (0, {"canto": [(60, 0, 1.9), (59, 2, 1.4)], "contesta": [(55, 2.5, .5), (60, 3, .8)], "bajo": [(48, 0, 2.4), (43, 3, .8)],
                         **more((48, 55), (60, 64), "c")}, 1, 2),
    ("sesion", 4): (0, 1, {"canto": [(55, 0, .9), (59, 1, 2.4)], "contesta": [(55, 2.5, .5), (59, 3, .8)], "bajo": [(40, 0, 2.4), (47, 3, .8)],
                           **more((55, 52), (64, 59), "violas")}, 2),
    ("cuanto-pesa", 4): (0, {"canto": [(64, 0, 3)], "contesta": [(55, 2, .5), (60, 2.5, 1.4)], "bajo": [(48, 0, 3.4)]}, 1, 2),
    ("dos-ordenes", 2): (0, 2),
    ("pregunta", 3): (0, 2, 3),
}


def scene_notes(index, bars):
    """Las notas de la escena `index` de `STORY` cuando dura `bars` compases."""
    name, own, notes = STORY[index]
    if bars == own:
        return notes
    if (name, bars) not in VARIANTS:
        raise ValueError(f"{name}: no hay música escrita para {bars} compases")
    out = {}
    for position, source in enumerate(VARIANTS[name, bars]):
        if isinstance(source, int):
            source = {voice: [(p, beat - 4 * source, n) for p, beat, n in line if 4 * source <= beat < 4 * source + 4] for voice, line in notes.items()}
        for voice, line in source.items():
            out.setdefault(voice, []).extend((p, 4 * position + beat, n) for p, beat, n in line)
    return out


def version(spoken):
    """La pieza para las ocho frases que duran `spoken` segundos: compases, notas, dónde empieza cada escena y cada frase. La última lleva además su compás
    de cierre."""
    if len(spoken) != len(STORY):
        raise ValueError(f"hacen falta {len(STORY)} frases y hay {len(spoken)}")
    closing = [0] * (len(STORY) - 1) + [1]
    bars = [math.ceil((length + LEAD[0] + TAIL) / BAR_S - 1e-9) + extra for length, extra in zip(spoken, closing)]
    *scenes, end = accumulate((4 * n for n in bars), initial=0)
    notes = [scene_notes(i, n) for i, n in enumerate(bars)]
    music = {voice: [(p, start + beat, n) for start, scene in zip(scenes, notes) for p, beat, n in scene.get(voice, [])] for voice in MUSIC}
    phrases = []
    for start, n, length, extra in zip(scenes, bars, spoken, closing):
        room = (n - extra) * BAR_S - length
        phrases.append(seconds(start) + min(LEAD[1], room - TAIL))
    plan = {"compases": bars, "escenas": tuple(scenes), "fin": end, "musica": music, "frases": phrases, "duran": list(spoken)}
    check_version(plan)
    return plan


def check_version(plan):
    """Ninguna frase fuera de su escena (ni sobre el cierre), el total dentro de lo pedido y la música como la pide `check_music`."""
    ends = [*plan["escenas"][1:], plan["fin"] - 4]
    for (name, *_), start, end, at, length in zip(STORY, plan["escenas"], ends, plan["frases"], plan["duran"]):
        if at < seconds(start) + LEAD[0] - 1e-6 or at + length > seconds(end) - TAIL + 1e-6:
            raise ValueError(f"{name}: la frase, de {at:.2f} a {at + length:.2f} s, se sale de su escena")
    if not TOTAL[0] <= seconds(plan["fin"]) <= TOTAL[1]:
        raise ValueError(f"la pieza dura {seconds(plan['fin']):g} s y se piden de {TOTAL[0]} a {TOTAL[1]}")
    motif = tuple(start for start, (name, *_) in zip(plan["escenas"], STORY) if name in ("general", "pregunta"))
    gvterm.check_music(plan["musica"], plan["escenas"], plan["fin"], motif)


def spoken_span(path):
    """(desde, hasta) en segundos de la frase dentro de su WAV de 16 bits mono. La respiración o el ruido que un hueco separa del habla quedan fuera."""
    with wave.open(str(path)) as file:
        if (file.getnchannels(), file.getsampwidth()) != (1, 2):
            raise SystemExit(f"{path.name}: tiene que ser de 16 bits mono")
        rate, signal = file.getframerate(), array.array("h", file.readframes(file.getnframes()))
    step, floor = rate // 100, 32768 * 10 ** (SPOKEN_DB / 20)
    levels = [math.sqrt(sum(v * v for v in signal[i:i + step]) / len(signal[i:i + step])) for i in range(0, len(signal), step)]
    heard = sorted(v for v in levels if v > floor)
    if not heard:
        raise SystemExit(f"{path.name}: está muda")
    speech = max(floor, heard[int(0.95 * (len(heard) - 1))] * 10 ** (-SPOKEN_BELOW / 20))
    loud = [i for i, v in enumerate(levels) if v >= speech]
    first, last = loud[0], loud[-1]
    while first and levels[first - 1] > floor:
        first -= 1
    while last + 1 < len(levels) and levels[last + 1] > floor:
        last += 1
    return first * step / rate, min(len(signal), (last + 1) * step) / rate


def place_voice(files, spans, plan, out):
    """La voz montada: cada frase cortada y puesta en su segundo, a su nivel."""
    chains = []
    for i, ((begin, end), at) in enumerate(zip(spans, plan["frases"])):
        cut, stop = max(0.0, begin - KEPT_S), end + KEPT_S
        delay = round((at - (begin - cut)) * gvterm.RATE)
        chains.append(f"[{i}:a]aresample={gvterm.RATE},atrim=start={cut:.4f}:end={stop:.4f},asetpts=PTS-STARTPTS,afade=t=in:d={FADE_S},"
                      f"areverse,afade=t=in:d={FADE_S},areverse,adelay={delay}S:all=1[a{i}]")
    total = round(seconds(plan["fin"]) * gvterm.RATE)
    graph = ";".join(chains) + ";" + "".join(f"[a{i}]" for i in range(len(files))) + (
        f"amix=inputs={len(files)}:normalize=0:duration=longest,apad,atrim=end_sample={total},aformat=channel_layouts=stereo[v]")
    arreglos.ffmpeg(*(v for file in files for v in ("-i", file)), "-filter_complex", graph, "-map", "[v]", "-ar", gvterm.RATE, "-c:a", "pcm_s24le", out)


def mix(music, voice, under, out):
    """La voz y la música, con la música fija `under` LU bajo la voz mientras se habla; luego, las dos juntas a `MIX_LUFS` sin pasar de `MIX_PEAK`."""
    length = len(eco.read_pcm(music)) / 6 / gvterm.RATE
    spans = montaje.speech(voice, 0.0, length)
    gain = montaje.loudness(voice, spans) - under - montaje.loudness(music, spans)
    graph = f"[1:a]volume={gain:.3f}dB:precision=double[m];[0:a][m]amix=inputs=2:normalize=0:duration=longest[x]"
    loose = out.with_name("suelta.wav")
    arreglos.ffmpeg("-i", voice, "-i", music, "-filter_complex", graph, "-map", "[x]", "-c:a", "pcm_f32le", loose)
    level = sonido.loudness(loose)
    up = min(MIX_LUFS - level["lufs"], MIX_PEAK - level["pico"])
    arreglos.ffmpeg("-i", loose, "-af", f"volume={up:.3f}dB:precision=double", "-c:a", "pcm_s24le", out)
    loose.unlink()
    gvterm.check_level(out.stem, out, level["lufs"] + up, MIX_PEAK)
    return {"musica_db": round(gain, 2), "mezcla_db": round(up, 2)}


def scene_script(script, plan):
    """El texto de la guía con sus pulsos encogidos o estirados como la escena."""
    return [{**scene, "ve": [[line, beat * n / own] for line, beat in scene["ve"]]} for scene, (_, own, _), n in zip(script, STORY, plan["compases"])]


def timing(language, plan, spans):
    """La tabla de tiempos de un idioma, para quien monta el vídeo."""
    return {"segundos": seconds(plan["fin"]), "escenas": [
        {"escena": scene, "empieza_s": round(seconds(start), 3), "voz_archivo": f"{language}/{i:02}.wav", "frase_empieza_s": round(at, 3),
         "frase_acaba_s": round(at + d, 3), "archivo_sin_cortar_empezaria_s": round(at - begin, 3)}
        for i, ((scene, *_), start, at, d, (begin, _)) in enumerate(zip(STORY, plan["escenas"], plan["frases"], plan["duran"], spans), 1)]}


def under_voice():
    """Los LU que la música queda bajo la voz: lo que piden las dos piezas del Encargo, que es una suposición (Q-22)."""
    pieces = encargo.load(BRIEF)["piezas"]
    asked = {pieces[f"{NAME}-{language}"]["lu_bajo_la_voz"] for language in LANGUAGES}
    if len(asked) != 1:
        raise SystemExit(f"{BRIEF.name}: las dos versiones tienen que pedir la misma `lu_bajo_la_voz` y piden {sorted(asked)}")
    return asked.pop()


def phrase_files(voice, language):
    return [Path(voice) / language / f"{i:02}.wav" for i in range(1, len(STORY) + 1)]


def completed(card, out, voice):
    """La ficha con la licencia, los bancos que suenan, el tempo y las huellas de cada pista de `out` y de cada archivo de la locución. No toca el audio."""
    versions, banks = {}, set()
    for language, done in card["versiones"].items():
        name = f"{NAME}-{language}"
        banks |= {path.split("/")[0] for paths in done["muestras_de_banco"].values() for path in paths}
        # Sin `/` en las claves: `procedencia.py` tomaría una ruta de audio por un banco sin catalogar.
        versions[language] = {**done, "sha256": {part: procedencia.file_hash(Path(out) / f"pistas/{name}{end}.wav")
                                                  for part, end in (("musica", ""), ("voz", "-voz"), ("mezcla", "-mezcla"))},
                              "locucion": {p.name: procedencia.file_hash(p) for p in phrase_files(voice, language)}}
    return {**card, "licencia": LICENCE, "bancos": {name: sonido.BANKS[name] for name in sorted(banks)}, "pulsos_por_minuto": gvterm.BPM,
            "versiones": versions}


def complete(out, voice=VOICE):
    """`ficha`: completa el `fuentes.json` de una carpeta ya hecha. Antes vuelve a montar la voz aparte: si no sale igual que la de la carpeta, la
    locución de `voice` no es con la que se hizo y su huella no se apunta."""
    out = Path(out)
    card = json.loads((out / "fuentes.json").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as folder:
        for language in card["versiones"]:
            files = phrase_files(voice, language)
            spans = [spoken_span(p) for p in files]
            again = Path(folder) / f"{language}.wav"
            place_voice(files, spans, version([b - a for a, b in spans]), again)
            if procedencia.file_hash(again) != procedencia.file_hash(out / f"pistas/{NAME}-{language}-voz.wav"):
                raise SystemExit(f"{language}: la locución de {voice} no es la de {out}: no se completa la ficha")
    card = completed(card, out, voice)
    draft = out / "fuentes.json.nuevo"
    draft.write_text(json.dumps(card, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(draft, out / "fuentes.json")
    return card


def voiced(base, out, voice=VOICE, redo=False):
    """`locucion`: las dos versiones. Tocar va dentro de la imagen; lo demás, en el anfitrión."""
    check_choice()
    sonido.check_outside_repo(out)
    extra = ("tiempos.json",)
    gvterm.check_folder(out, redo, NAMES, extra)
    texts = {language: read_text(TEXT if language == "es" else TEXT.with_name(f"{TEXT.stem}-{language}.json")) for language in LANGUAGES}
    files = {language: phrase_files(voice, language) for language in LANGUAGES}
    under = under_voice()
    missing = [str(p) for line in files.values() for p in line if not p.is_file()]
    if missing:
        raise SystemExit("falta la locución:\n- " + "\n- ".join(missing))
    spans = {language: [spoken_span(p) for p in line] for language, line in files.items()}
    plans = {language: version([b - a for a, b in line]) for language, line in spans.items()}
    if not eco.FONT.is_file():
        raise SystemExit(f"falta la letra para el vídeo: {eco.FONT}")
    found = gvterm.problems(base, {language: {**PIECE, "musica": plan["musica"]} for language, plan in plans.items()})
    if found:
        raise SystemExit("No se puede tocar; instálalo como dice motor/muestreado.md:\n- " + "\n- ".join(found))
    base, out = Path(base).resolve(), Path(out).resolve()
    (base / "trabajo").mkdir(exist_ok=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    with eco.temporary(base / "trabajo", "gvterm-") as folder, eco.temporary(out.parent, ".nuevas-") as new:
        for part in ("pistas", "escucha"):
            (new / part).mkdir()
        (folder / "planes.json").write_text(json.dumps(plans))
        subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{base}:{base}:ro", "-v", f"{folder}:{folder}", "-v", f"{Path(__file__).resolve().parent}:/p:ro",
                        sonido.IMAGE, "python3", "-I", "/p/gvterm_entera.py", "dentro", "--base", str(base), "--trabajo", str(folder)], check=True)
        target, gains = sonido.shared_gain({language: sonido.loudness(folder / f"{NAME}-{language}.f64.wav") for language in LANGUAGES})
        card, table = {}, {}
        for language, plan in plans.items():
            name, length = f"{NAME}-{language}", seconds(plan["fin"])
            music, said, mixed = (new / f"pistas/{name}{part}.wav" for part in ("", "-voz", "-mezcla"))
            arreglos.ffmpeg("-i", folder / f"{name}.f64.wav", "-af", f"volume={gains[language]:.3f}dB:precision=double", "-ar", gvterm.RATE, "-c:a", "pcm_s24le", music)
            if len(eco.read_pcm(music)) != round(length * gvterm.RATE) * 6:
                raise SystemExit(f"{name}: no dura {length} s exactos")
            level = gvterm.check_level(name, music, target)
            place_voice(files[language], spans[language], plan, said)
            levels = mix(music, said, under, mixed)
            picture = folder / language
            picture.mkdir()
            guide(scene_script(texts[language], plan), picture, picture / "guia.mp4", plan)
            arreglos.ffmpeg("-i", picture / "guia.mp4", "-i", mixed, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-t", length,
                            "-movflags", "+faststart", new / f"escucha/{name}.mp4")
            card[language] = {"segundos": length, "compases": plan["compases"], **levels, "musica": level, "mezcla": sonido.loudness(mixed),
                              **json.loads((folder / f"{name}.json").read_text())}
            table[language] = timing(language, plan, spans[language])
        (new / "tiempos.json").write_text(json.dumps(table, ensure_ascii=False, indent=1) + "\n")
        card = {"que_es": "La música del vídeo de GVTerm ajustada a la locución. Las cifras son hechos, no calidad.", "muestra": SAMPLE,
                "creditos": arreglos.CREDIT, "semilla": sonido.SEED, "limitador": "no hay", "musica_lu_bajo_la_voz": under, "versiones": card}
        card = completed(card, new, voice)
        (new / "fuentes.json").write_text(json.dumps(card, ensure_ascii=False, indent=1) + "\n")
        new.chmod(0o755)
        gvterm.check_folder(out, redo, NAMES, extra)
        tribu.swap(new, out)
    return card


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


def guide(script, folder, out, plan=None):
    """Lo que se ve en cada escena, escrito, y debajo lo que dirá la voz y una barra con el avance."""
    texts = folder / "textos"
    texts.mkdir()

    def text(content, x, y, size, color, start, end):
        path = texts / f"{len(list(texts.iterdir()))}.txt"
        path.write_text(content, encoding="utf-8")
        return (f"drawtext=fontfile='{eco.FONT}':textfile='{path}':expansion=none:x={x}:y={y}:fontsize={size}:fontcolor={color}:line_spacing=10:"
                f"enable='gte(t,{seconds(start)})*lt(t,{seconds(end)})'")

    scenes, total = (plan["escenas"], plan["fin"]) if plan else (SCENES, END)
    length = seconds(total)
    drawn = [text("Guía para escuchar la música. No es el vídeo final.", 30, 20, 18, "0x7d879f", 0, total), "drawbox=x=140:y=80:w=1000:h=400:color=0x05070d:t=fill",
             "drawbox=x=140:y=684:w=1000:h=6:color=0x2a3350:t=fill", *(f"drawbox=x={140 + round(1000 * b / total)}:y=676:w=3:h=22:color=0x5aa9ff:t=fill" for b in scenes[1:])]
    for number, (scene, start, end) in enumerate(zip(script, scenes, (*scenes[1:], total)), 1):
        drawn.append(text(f"Escena {number} de {len(STORY)}", "w-text_w-30", 20, 18, "0x7d879f", start, end))
        drawn += [text(line, "(w-text_w)/2", 130 + 80 * i, 32, "0xffd36b" if i == len(scene["ve"]) - 1 else "white", start + beat, end)
                  for i, (line, beat) in enumerate(scene["ve"])]
        drawn.append(text(textwrap.fill(scene["voz"], 78), "(w-text_w)/2", 530, 26, "0xE8E6E0", start, end))
    graph = (f"[0:v]{','.join(drawn)}[s];color=c=white:s=6x22:r=25:d={length}[h];[s][h]overlay=x='140+1000*t/{length}':y=676:shortest=1[v]")
    arreglos.ffmpeg("-f", "lavfi", "-i", f"color=c=0x0c1120:s=1280x720:r=25:d={length}", "-filter_complex", graph, "-map", "[v]",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", 20, "-pix_fmt", "yuv420p", "-t", length, out)


# --- Dentro de la imagen ------------------------------------------------------------------------------------------------------------------------

def render_alone(base, folder, name, *rest):
    """`gvterm.render` con su propio TMPDIR: `sonido.load` convierte los FLAC en un archivo de nombre fijo, y dos a la vez se lo pisan."""
    (folder / f"tmp-{name}").mkdir()
    os.environ["TMPDIR"] = str(folder / f"tmp-{name}")
    return gvterm.render(base, folder, name, *rest)


def inside(base, folder):
    """La aprobada, o las versiones de `planes.json` si las hay, cada una en su proceso."""
    if not (folder / "planes.json").is_file():
        report = gvterm.render(base, folder, NAME, PIECE, SCENES, END)
        (folder / "medidas.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))
        return
    plans = json.loads((folder / "planes.json").read_text())
    with ProcessPoolExecutor(len(plans)) as pool:
        jobs = {f"{NAME}-{language}": pool.submit(render_alone, base, folder, f"{NAME}-{language}", {**PIECE, "musica": plan["musica"]}, tuple(plan["escenas"]), plan["fin"])
                for language, plan in plans.items()}
        for name, job in jobs.items():
            (folder / f"{name}.json").write_text(json.dumps(job.result(), ensure_ascii=False))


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
    parser.add_argument("orden", choices=("comprobar", "hacer", "locucion", "ficha", "dentro"))
    parser.add_argument("--base", default=str(sonido.BASE))
    parser.add_argument("--salida")
    parser.add_argument("--texto", default=str(TEXT))
    parser.add_argument("--trabajo")
    parser.add_argument("--voz", default=str(VOICE))
    parser.add_argument("--rehacer", action="store_true", help="sustituye lo que ya haya en --salida")
    args = parser.parse_args(argv)
    if args.orden == "dentro":
        inside(Path(args.base), Path(args.trabajo))
        return 0
    if args.orden == "comprobar":
        check_music()
        found = gvterm.problems(args.base, {NAME: PIECE})
        print("\n".join(found) or "Está todo: la música y los bancos.")
        return 1 if found else 0
    if not args.salida:
        parser.error(f"{args.orden} necesita --salida")
    if args.orden == "ficha":
        print(json.dumps({language: done["sha256"] for language, done in complete(args.salida, args.voz)["versiones"].items()}, indent=1))
        return 0
    if args.orden == "locucion":
        for language, done in voiced(args.base, args.salida, args.voz, args.rehacer)["versiones"].items():
            print(language, {k: done[k] for k in ("segundos", "compases", "musica", "mezcla", "musica_db", "mezcla_db", "perdida_en_mono_db", "dudosas")})
        return 0
    card = make(args.base, args.salida, args.texto, args.rehacer)
    print({k: card[k] for k in ("segundos", "escenas_s", "lufs", "lra", "pico", "bandas", "perdida_en_mono_db", "dudosas", "sha256")})
    return 0


if __name__ == "__main__":
    sys.exit(main())
