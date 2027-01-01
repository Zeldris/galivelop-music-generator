#!/usr/bin/env python3
"""Las tres músicas de 8 s de «Solo cambia la música» (P-bmtc0n, GVMG-86) y sus notas con tiempo (P-qazc24, GVMG-88).

  python3 cambia.py comprobar [--base <carpeta>]
  python3 cambia.py hacer --salida <carpeta> [--texto <json>] [--base <carpeta>] [--rehacer]

Elige la persona tras la Escucha. Dos candidatas; en cada una, una melodía corta común que cambia de carácter: traviesa (pizzicato y fagot picado),
inquietante (contrabajo y chelos
con arco que no resuelven, con un semitono de roce, y unas notas de piano) y triste (piano solo). Las tres duran lo mismo,
van al mismo volumen y acaban solas, sin fundido. La frase cae en el segundo 3,4: ahí las traviesas y las tristes se apartan; en la inquietante de la
candidata elegida (la 2), un pedal sostenido, bajan sus voces agudas (`hueco`). Sin voz, batería, efectos ni limitador. Los textos de la guía no están en el repo, que es público: se leen de
`--texto`, {"rotulos": {"traviesa": …, "inquietante": …, "triste": …}, "frase": …}.
`--salida` va fuera del repo y se sustituye entera. Instrumentos y mezcla: `sonido.py`; dirección: `docs/tasks/P-bmtc0n.md`.
"""
import argparse
import contextlib
import hashlib
import json
import random
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))     # dentro de la imagen se corre con -I
import arreglos  # noqa: E402
import bases  # noqa: E402
import eco  # noqa: E402
import procedencia  # noqa: E402
import sonido  # noqa: E402
import tribu  # noqa: E402

RATE = sonido.RATE
SECONDS = 8.0
CLICK_S = 0.01                  # rampa contra el chasquido del corte: ahí ya no suena nada, no es un fundido
VOICE = (3.4, 6.2)              # la frase, hacia el 3,4 (P-qazc24); se ajustará cuando midan la voz
HOOK_S = 1.5                    # el carácter se reconoce antes
START = 0.05
TOP = 68                        # nada agudo
LONG_S = 1.8                    # desde esta duración escrita, la cola de la nota se mide en el audio
TAIL_DB = -40                   # y acaba donde cae esto por debajo de su máximo
QUIET_END_DB = -35              # los últimos 50 ms, frente al máximo: si no, es un corte
ROOM_DB = -16
UNDER_DB = -4.0                 # lo que tiene que caer bajo la frase, por encima de 500 Hz, una música con `hueco`
HELD_S = 0.1                    # una nota de arco no se apaga antes de lo escrito por más de esto
MOODS = ("traviesa", "inquietante", "triste")
TEXT = Path.home() / ".local/share/galivelop-audio/textos/P-bmtc0n.json"       # rótulos y frase del guion: fuera del repo

INSTRUMENTS = {
    "fagot picado": {"banco": "vsco2", "carpeta": "Woodwinds/Bassoon/stac", "patron": r"_(?P<nota>[A-G]#?\d)_v(?P<capa>\d)_rr\d\.wav$", "lejos": 2,
                     "capas": ["1", "2"], "octava": 12, "ataque": 70, "caida": 0.25, "corte": 70, "eq": [("campana", 2500, -2.0, 0.8)]},
}
BOWED = ("chelos", "contrabajo con arco")

# Notas: (MIDI, pulso, duración en pulsos, fuerza). El pulso 0 cae en START. `motivo`: la melodía común de la candidata; sus tres primeras notas abren
# la voz `canta` de las tres músicas. `partes`: (voz, instrumento, dB, posición).
PIZZ_1 = (("fagot", "fagot picado", 0, -0.2), ("bajo", "contrabajo pizz.", -2, 0.1), ("acordes", "violas pizz.", -7, 0.3))
PIZZ_2 = (("canta", "violas pizz.", 0, -0.15), ("fagot", "fagot picado", -3, 0.25), ("bajo", "contrabajo pizz.", -2, 0.05))


def chord(beat, pitches, length, force):
    return [(n, beat, length, force) for n in pitches]


CANDIDATES = {
    "1": {
        "motivo": (57, 62, 61, 57, 58, 57),
        "que": "Melodía que salta del la al re y suspira (la, re, do sostenido, la, si bemol, la)",
        "traviesa": {
            "bpm": 108, "canta": "fagot", "partes": PIZZ_1,
            "que": "El fagot lleva la melodía picada; contrabajo pellizcado a paso de puntillas y violas en los contratiempos",
            "notas": {
                "fagot": [(57, 0, .4, 84), (62, 1, .35, 82), (61, 1.5, .35, 70), (57, 2, .4, 80), (58, 3, .3, 66), (57, 3.5, .4, 84),
                          (58, 11, .3, 62), (57, 11.5, .3, 70), (50, 12.5, .4, 92)],
                "bajo": [(38, 0, .8, 80), (45, 1, .6, 66), (38, 2, .8, 74), (45, 3, .6, 66), (38, 4, .8, 68), (45, 5, .6, 58),
                         (38, 6, .8, 46), (45, 8, 1.6, 42), (38, 10, .8, 46), (45, 11.5, .4, 62), (38, 12.5, .6, 88)],
                "acordes": [*chord(.5, (53, 57), .3, 62), *chord(1.5, (53, 57), .3, 56), *chord(2.5, (53, 57), .3, 62), *chord(4, (55, 58), .3, 56),
                            *chord(4.5, (55, 58), .3, 50), *chord(5, (52, 57), .3, 58), *chord(11, (52, 55), .3, 54), *chord(12.5, (53, 57, 62), .4, 84)],
            },
        },
        "inquietante": {
            "bpm": 60, "canta": "piano", "larga": "bajo",
            "partes": (("bajo", "contrabajo con arco", 0, -0.05), ("chelo", "chelos", -5, -0.3), ("roce", "chelos", -7, 0.3), ("piano", "piano", -2, 0.05)),
            "que": "Contrabajo y chelos con un re que no resuelve y un mi bemol que lo roza; el piano deja caer la melodía y no la termina",
            "notas": {
                "bajo": [(38, 0, 7.3, 62)],
                "chelo": [(50, 0, 7.3, 52)],
                "roce": [(51, .55, 6.75, 48)],
                "piano": [(57, .2, 1.0, 60), (62, 1.15, 1.2, 56), (61, 2.3, 1.1, 50), (58, 6.35, .95, 46)],
            },
        },
        "triste": {
            "bpm": 54, "canta": "melodia", "partes": (("melodia", "piano", 0, 0.05), ("izquierda", "piano", -5, -0.1)),
            "que": "Piano solo, menor y muy despacio; bajo la frase la melodía se queda quieta",
            "notas": {
                "melodia": [(57, 0, .98, 62), (62, 1, .98, 66), (61, 2, .98, 58), (57, 3, 1.7, 42), (58, 5, .48, 52), (57, 5.5, .48, 46), (62, 6, .6, 50)],
                "izquierda": [*chord(0, (50, 53), 1.9, 46), *chord(2, (45, 52), .95, 40), *chord(3, (46, 53), 2.9, 34),
                              *chord(6, (38, 45, 53), .6, 46)],
            },
        },
    },
    "2": {
        "motivo": (62, 65, 64, 61, 62),
        "que": "Melodía que da la vuelta al re sin salir de él (re, fa, mi, do sostenido, re)",
        "traviesa": {
            "bpm": 100, "canta": "canta", "partes": PIZZ_2,
            "que": "La melodía la llevan las violas pellizcadas; el fagot contesta abajo, con sorna, y el contrabajo anda",
            "notas": {
                "canta": [(62, 0, .4, 82), (65, 1, .35, 80), (64, 1.5, .35, 68), (61, 2, .9, 78), (62, 3, .4, 82),
                          (64, 10.75, .25, 62), (61, 11.1, .25, 68), (62, 11.75, .4, 90)],
                "fagot": [(50, .5, .25, 62), (45, 2.5, .25, 66), (50, 3.5, .25, 56), (52, 3.75, .25, 62), (53, 4, .3, 78), (52, 4.5, .3, 60), (50, 5, .35, 68),
                          (49, 10.75, .25, 58), (50, 11.75, .45, 90)],
                "bajo": [(38, 0, .7, 78), (45, 1, .6, 62), (38, 2, .7, 72), (45, 3, .6, 62), (38, 4, .7, 66), (45, 5, .6, 54),
                         (38, 6, .8, 44), (45, 8, .8, 40), (38, 9.5, .8, 44), (45, 10.75, .4, 58), (38, 11.75, .6, 86)],
            },
        },
        "inquietante": {
            "bpm": 60, "canta": "piano", "larga": "bajo",
            "partes": (("bajo", "contrabajo con arco", 0, 0.0), ("chelo", "chelos", -5, -0.3), ("roce", "chelos", -7, 0.3), ("piano", "piano", -2, 0.05)),
            "que": "Se queda en la nota de la: contrabajo y chelos con un si bemol que la roza; tres notas de piano y una cuarta que no llega a casa",
            # Sitio para la frase sin tocar las notas: bajan estas voces (el contrabajo, el pedal, no).
            "hueco": {"db": -3.5, "voces": ("chelo", "roce", "piano")},
            # La toma del chelo, subida dos semitonos, se acaba antes que la nota: se repite su tramo sostenido (inicio, fin y fundido, en segundos de la toma).
            "bucle": {"chelo": (3.0, 6.0, 0.5)},
            "notas": {
                "bajo": [(33, 0, 7.3, 64)],
                "chelo": [(45, 0, 7.3, 52)],
                "roce": [(46, .7, 6.6, 50)],
                "piano": [(62, .25, 1.3, 56), (65, 1.3, 1.35, 58), (64, 2.75, .9, 48), (61, 6.4, .9, 44)],
            },
        },
        "triste": {
            "bpm": 50, "canta": "melodia", "partes": (("melodia", "piano", 0, 0.05), ("izquierda", "piano", -6, -0.1)),
            "que": "Piano solo con la izquierda en notas sueltas, más despacio; la última frase vuelve al re y se queda",
            "notas": {
                "melodia": [(62, 0, .98, 64), (65, 1, .98, 66), (64, 2, .98, 56), (61, 3, 1.7, 40), (62, 5.2, .85, 50)],
                "izquierda": [(50, 0, .9, 48), (57, .5, .45, 40), (53, 1, .9, 42), (57, 1.5, .45, 36), (45, 2, .9, 42), (55, 2.5, .45, 36),
                              (46, 3, 1.9, 32), (43, 4.4, .55, 34), (38, 5.2, .8, 46), (45, 5.35, .65, 40), (53, 5.5, .5, 38)],
            },
        },
    },
}


def names():
    """[(nombre del archivo, candidata, carácter)], en el orden en que se oyen."""
    return [(f"{mood}-{number}", number, mood) for number in CANDIDATES for mood in MOODS]


def score(spec):
    """{voz: [(nota, segundo, duración en segundos, fuerza)]}, por orden de entrada."""
    beat = 60 / spec["bpm"]
    return {voice: sorted(((n, START + at * beat, length * beat, force) for n, at, length, force in notes), key=lambda n: (n[1], n[0]))
            for voice, notes in spec["notas"].items()}


@contextlib.contextmanager
def own_instruments():
    """Los de arco de `tribu.py` y el fagot, en la tabla de `sonido.py` solo mientras se usan."""
    with tribu.own_instruments():
        sonido.INSTRUMENTS.update(INSTRUMENTS)
        yield


def check_music(candidate):
    """Lo que pide el encargo y lo que ya descartó la persona, sobre las notas escritas."""
    head = tuple(candidate["motivo"][:3])
    for mood in MOODS:
        spec = candidate[mood]
        played = score(spec)
        if set(played) != {p[0] for p in spec["partes"]}:
            raise ValueError(f"{mood}: las voces escritas y las de sus partes no son las mismas")
        everything = [n for notes in played.values() for n in notes]
        for note in everything:
            if note[1] < 0 or note[1] + note[2] > SECONDS - 0.5:
                raise ValueError(f"{mood}: {note} suena fuera de la música o sin sitio para apagarse")
            if note[0] > TOP:
                raise ValueError(f"{mood}: {note} es demasiado agudo")
        line = played[spec["canta"]]
        if tuple(n[0] for n in line[:3]) != head:
            raise ValueError(f"{mood}: no abre con la melodía común")
        if line[1][1] >= HOOK_S:
            raise ValueError(f"{mood}: la melodía tarda en reconocerse")
        before = sum(1 for n in everything if n[1] < VOICE[0]) / VOICE[0]
        under = sum(1 for n in everything if VOICE[0] <= n[1] < VOICE[1]) / (VOICE[1] - VOICE[0])
        if under > before / 2:
            raise ValueError(f"{mood}: no deja sitio a la frase")


def perform(mood, spec, seed=sonido.SEED):
    """{voz: [(nota, fuerza, inicio, fin)]}, con las variaciones pequeñas de una mano."""
    out = {}
    instruments = {voice: instrument for voice, instrument, *_ in spec["partes"]}
    for voice, notes in score(spec).items():
        rng, mine = random.Random(f"{seed}-{mood}-{voice}"), []
        early = 0.05 if instruments[voice] in BOWED else 0        # el arco suave tarda en sonar, y quien lo toca se adelanta
        for pitch, at, length, force in notes:
            begin = max(at - early + max(-0.008, min(0.008, rng.gauss(0, 0.004))), 0)
            mine.append((pitch, round(force + rng.uniform(-2, 2)), begin, max(at + length + 0.02, begin + 0.1)))
        out[voice] = sonido.damped(mine)
    return out


def treatment(spec):
    """Lo que `sonido.mix_parts` cambia en las voces de esta música: el bucle de una toma corta y la bajada bajo la frase."""
    regions = {voice: f"loop_mode=loop_sustain loop_start={round(a * 44100)} loop_end={round(b * 44100)} loop_crossfade={fade} "
               for voice, (a, b, fade) in spec.get("bucle", {}).items()}          # las tomas del banco van a 44,1 kHz
    gap = spec.get("hueco", {"voces": (), "db": 0})
    # Vuelve antes de la nota de piano del 6,4.
    points = [(VOICE[0] - 0.3, 0), (VOICE[0], gap["db"]), (VOICE[1], gap["db"]), (VOICE[1] + 0.2, 0)]
    return {"regions": regions, "levels": dict.fromkeys(gap["voces"], points)}


def check_room(name, spec, measured):
    if "hueco" in spec and measured["bajo_la_frase_db"] > UNDER_DB:
        raise SystemExit(f"{name}: bajo la frase solo cae {measured['bajo_la_frase_db']} dB; tiene que caer {-UNDER_DB} o más")


def check_held(name, spec, tails):
    """`tails`: [(voz, i, segundo en que se apaga)] de las notas largas."""
    instruments = {voice: instrument for voice, instrument, *_ in spec["partes"]}
    for voice, i, end in tails:
        _, at, length, _ = score(spec)[voice][i]
        if instruments[voice] in BOWED and end < at + length - HELD_S:
            raise SystemExit(f"{name}: la nota de {voice} se apaga en {end} s y está escrita hasta {at + length:.2f} s")


def note_list(spec, played, tails):
    """Las notas de un WAV, sacadas de la partitura; `tails`: {(voz, i): segundo en que se apaga de verdad} de las largas."""
    out = []
    for voice, instrument, *_ in spec["partes"]:
        for i, (pitch, force, begin, end) in enumerate(played[voice]):
            written = score(spec)[voice][i]
            # El arco se adelanta al tocar, pero se oye donde está escrito.
            start = written[1] if instrument in BOWED else begin
            last = tails.get((voice, i), written[1] + written[2])
            note = {"inicio_s": round(start, 3), "duracion_s": round(min(last, SECONDS) - start, 3), "altura_midi": pitch, "altura": sonido.note_name(pitch),
                    "instrumento": instrument, "voz": voice, "fuerza": force}
            if (voice, i) in tails:
                note.update(larga=True, duracion_escrita_s=round(written[2], 3))
            if voice == spec.get("larga"):
                note["nota_que_no_termina"] = True
            out.append(note)
    return sorted(out, key=lambda n: (n["inicio_s"], n["altura_midi"]))


def problems(base):
    reach = {}
    for _, number, mood in names():
        spec = CANDIDATES[number][mood]
        played = score(spec)
        for voice, instrument, *_ in spec["partes"]:
            reach.setdefault(instrument, set()).update(n[0] for n in played[voice])
    with own_instruments():
        return sonido.missing(base, works=[], reach=reach, any_layer=True)


# --- Dentro de la imagen ---------------------------------------------------------------------------------------------------------------------

def last_sound(x, below_db):
    """Segundo en que el audio cae `below_db` por debajo de su tramo de 20 ms más fuerte."""
    import numpy as np
    step = round(0.02 * RATE)
    power = np.array([np.mean(x[i:i + step] ** 2) for i in range(0, len(x) - step + 1, step)])
    loud = np.nonzero(power > power.max() * 10 ** (below_db / 10))[0]
    return float((loud[-1] + 1) * step / RATE)


def heard(x, a, b):
    """dB por encima de 500 Hz entre `a` y `b`: donde vive la frase."""
    import numpy as np
    from scipy.signal import butter, sosfilt
    high = sosfilt(butter(4, 500, "high", fs=RATE, output="sos"), x, axis=0)
    return float(10 * np.log10(np.mean(high[round(a * RATE):round(b * RATE)] ** 2) + 1e-12))


def inside(base, folder):
    import numpy as np
    from scipy.io import wavfile
    base, folder = Path(base), Path(folder)
    hall, facts, report = sonido.room(), {}, {}
    with own_instruments():
        for name, number, mood in names():
            spec, used, loose = CANDIDATES[number][mood], {}, {}
            played = perform(mood, spec)
            mix = sonido.mix_parts(base, folder, name, spec["partes"], [played[p[0]] for p in spec["partes"]], hall, ROOM_DB, SECONDS, facts, used, loose,
                                   low=("bajo",), tail_s=CLICK_S, measure_width=sonido.WIDTH, pad=True, **treatment(spec))
            wavfile.write(folder / f"{name}.f64.wav", RATE, mix)
            tails = []
            written = score(spec)
            for voice, instrument, gain, pan in spec["partes"]:
                for i, note in enumerate(written[voice]):
                    if note[2] >= LONG_S:
                        alone = sonido.mix_parts(base, folder, f"{name}-{voice}-{i}", [(voice, instrument, gain, pan)], [[played[voice][i]]], hall, ROOM_DB,
                                                 SECONDS, facts, {}, {}, low=("bajo",), tail_s=CLICK_S, measure_width=sonido.WIDTH, pad=True,
                                                 **treatment(spec))
                        tails.append((voice, i, round(last_sound(alone, TAIL_DB), 3)))
            end = mix[-round(0.05 * RATE):]
            peak = np.abs(mix).max()
            outside = 10 * np.log10((10 ** (heard(mix, 0, VOICE[0]) / 10) + 10 ** (heard(mix, VOICE[1], SECONDS - 0.5) / 10)) / 2)
            report[name] = {"colas": tails, "bandas": sonido.shares(mix, RATE),
                            "perdida_en_mono_db": round(float(10 * np.log10(np.mean(mix ** 2) / np.mean(mix.mean(1) ** 2))), 1),
                            "primer_sonido_s": round(float(np.argmax(np.abs(mix).max(1) > peak * 0.05) / RATE), 3),
                            "final_db": round(float(20 * np.log10(np.abs(end).max() / peak + 1e-9)), 1),
                            "bajo_la_frase_db": round(float(heard(mix, *VOICE) - outside), 1),
                            "muestras_de_banco": {k: sorted(v) for k, v in used.items()}}
    doubtful = sorted(str(Path(p).relative_to(base / "bancos")) for p, f in facts.items() if f["dudosa"])
    (folder / "medidas.json").write_text(json.dumps({"dudosas": doubtful, "muestras": report}, ensure_ascii=False, indent=1))


# --- En el anfitrión -------------------------------------------------------------------------------------------------------------------------

def film(number):
    """El vídeo de `escucha/` de una candidata."""
    return f"candidatas-{number}.mp4"


def files():
    """Todo lo que escribe la orden, además de `fuentes.json`."""
    return [f"{name}.{kind}" for name, *_ in names() for kind in ("wav", "mp3", "json")] + ["medidas.json", "licencia.txt", "escucha"]


def tree():
    """`files()` y lo que va dentro de `escucha/`: el árbol que `--rehacer` puede sustituir."""
    return [*files(), *(f"escucha/{film(number)}" for number in CANDIDATES)]


def check_ending(name, measured):
    if measured["final_db"] > QUIET_END_DB:
        raise SystemExit(f"{name}: a los {SECONDS} s todavía suena ({measured['final_db']} dB): se cortaría")
    if measured["primer_sonido_s"] > 0.3:
        raise SystemExit(f"{name}: empieza tarde, en {measured['primer_sonido_s']} s")


def sources_of(number, mood, catalogue):
    """Los bancos que suenan en esa música, en el orden del catálogo; uno que no esté en él, ValueError."""
    banks = {sonido.INSTRUMENTS[instrument]["banco"] for _, instrument, *_ in CANDIDATES[number][mood]["partes"]}
    unknown = banks - set(catalogue["fuentes"])
    if unknown:
        raise ValueError("\n".join(f"«{bank}» no está en el catálogo" for bank in sorted(unknown)))
    return [bank for bank in catalogue["fuentes"] if bank in banks]


def read_text(path):
    """Rótulos y frase de la guía, de un JSON local. Los avisos no repiten lo que dice."""
    eco.check_text_outside_repo(path)
    if not Path(path).is_file():
        raise SystemExit(f"falta el texto de la guía: {path}")
    text = json.loads(Path(path).read_text(encoding="utf-8"))
    labels = text.get("rotulos") if isinstance(text, dict) else None
    wanted = [labels.get(mood) for mood in MOODS] + [text.get("frase")] if isinstance(labels, dict) else [None]
    if not all(isinstance(t, str) and t.strip() for t in wanted):
        raise SystemExit(f"{path}: tiene que ser {{«rotulos»: {{{', '.join(MOODS)}}}, «frase»: texto}}")
    return text


def check_listening(out):
    """`escucha/` se sustituye con la salida: solo puede tener los vídeos de esta orden."""
    folder = Path(out) / "escucha"
    if not folder.exists() and not folder.is_symlink():
        return
    ours = {film(number) for number in CANDIDATES}
    if folder.is_symlink() or not folder.is_dir():
        raise SystemExit(f"{folder}: no es una carpeta; no la sustituyo")
    other = sorted(p.name for p in folder.iterdir() if p.name not in ours or p.is_symlink() or not p.is_file())
    if other:
        raise SystemExit(f"{folder} tiene cosas que no son de aquí ({', '.join(other)}); no la sustituyo")


def video_filter(number, font, texts, script):
    """El guion de ffmpeg de la guía: la misma escena tres veces, con su rótulo y la marca de dónde cae la frase."""
    def text(content, x, y, size, color="white", when=None):
        path = texts / f"{len(list(texts.iterdir()))}.txt"
        path.write_text(content, encoding="utf-8")
        return f"drawtext=fontfile='{font}':textfile='{path}':expansion=none:x={x}:y={y}:fontsize={size}:fontcolor={color}" + (f":enable='{when}'" if when else "")

    def box(x, y, w, h, color):
        return f"drawbox=x={x}:y={y}:w={w}:h={h}:color={color}:t=fill"

    scene = [box(0, 520, 1280, 200, "0x070a13"),
             box(70, 250, 240, 270, "0x3a2418"), box(120, 370, 140, 150, "0x7a2c0c"),
             box(150, 420, 80, 100, "0xff8a2a"), box(172, 455, 36, 65, "0xffd36b")]
    for x in (450, 640, 830, 1020):
        scene += [box(x, 390, 70, 130, "0x1b2339"), box(x + 13, 340, 44, 44, "0x1b2339"), box(x + 82, 410, 24, 34, "0xffe7a8"), box(x + 70, 420, 14, 6, "0x1b2339")]
    line = f"between(mod(t,{SECONDS}),{VOICE[0]},{VOICE[1]})"
    bar_x, bar_w = 140, 1000
    phrase_x, phrase_w = bar_x + round(bar_w * VOICE[0] / SECONDS), round(bar_w * (VOICE[1] - VOICE[0]) / SECONDS)
    scene += [text(f"Candidata {number}", 30, 24, 34, "0xffd36b"), text("Boceto para escuchar la música. No es el vídeo final.", 30, 68, 20, "0x7d879f"),
              text(script["frase"], "(w-text_w)/2", 565, 34, "white", line), box(bar_x, 650, bar_w, 10, "0x2a3350"), box(phrase_x, 650, phrase_w, 10, "0x5aa9ff"),
              text("aquí la frase", phrase_x, 668, 20, "0x5aa9ff")]
    for i, mood in enumerate(MOODS):
        when = f"between(t,{i * SECONDS},{(i + 1) * SECONDS - 0.001})"
        scene += [text(script["rotulos"][mood], "(w-text_w)/2", 150, 44, "white", when), text(f"{i + 1} de 3 · {mood}", "w-text_w-30", 30, 24, "0x7d879f", when)]
    return (f"[0:v]{','.join(scene)}[scene];color=c=white:s=6x34:r=25:d={SECONDS * len(MOODS)}[head];"
            f"[scene][head]overlay=x='{bar_x}+{bar_w}*mod(t,{SECONDS})/{SECONDS}':y=638:shortest=1[v]")


def video(number, folder, work, script):
    """El MP4 de una candidata: sus tres músicas seguidas sobre la guía."""
    texts = work / f"textos-{number}"
    texts.mkdir()
    font = subprocess.run(["fc-match", "-f", "%{file}", "Noto Sans"], capture_output=True, text=True, check=True).stdout
    graph = work / f"guia-{number}.txt"
    graph.write_text(video_filter(number, font, texts, script), encoding="utf-8")
    wavs = [folder / f"{mood}-{number}.wav" for mood in MOODS]
    inputs = [part for wav in wavs for part in ("-i", wav)]
    out = folder / "escucha" / film(number)
    arreglos.ffmpeg("-f", "lavfi", "-i", f"color=c=0x0c1120:s=1280x720:r=25:d={SECONDS * len(MOODS)}", *inputs, "-filter_complex",
                    graph.read_text(encoding="utf-8") + ";[1:a][2:a][3:a]concat=n=3:v=0:a=1[a]", "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset",
                    "veryfast", "-crf", 20, "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", "-t", SECONDS * len(MOODS), "-movflags", "+faststart", out)
    return out


def make(base, out, text=TEXT, redo=False):
    for candidate in CANDIDATES.values():
        check_music(candidate)
    script = read_text(text)
    sonido.check_outside_repo(out)
    check_listening(out)
    nothing = {"muestras": {}}
    bases.check_folder(out, nothing, redo, tree())
    found = problems(base)
    if found:
        raise SystemExit("No se puede tocar; instálalo como dice motor/muestreado.md:\n- " + "\n- ".join(found))
    base, out = Path(base).resolve(), Path(out).resolve()
    (base / "trabajo").mkdir(exist_ok=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    catalogue = procedencia.load()
    with eco.temporary(base / "trabajo", "cambia-") as folder, eco.temporary(out.parent, ".nuevas-") as new:
        subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{base}:{base}:ro", "-v", f"{folder}:{folder}", "-v",
                        f"{Path(__file__).resolve().parent}:/p:ro", sonido.IMAGE, "python3", "-I", "/p/cambia.py", "dentro", "--base", str(base),
                        "--trabajo", str(folder)], check=True)
        report = json.loads((folder / "medidas.json").read_text())
        for name, number, mood in names():
            got = report["muestras"][name]
            check_ending(name, got)
            check_room(name, CANDIDATES[number][mood], got)
            check_held(name, CANDIDATES[number][mood], got["colas"])
        # El mismo volumen para las seis: el que quepa en la de picos más altos, sin limitador.
        target, gains = sonido.shared_gain({name: sonido.loudness(folder / f"{name}.f64.wav") for name, *_ in names()})
        pieces, measures, everything = {}, {}, set()
        (new / "escucha").mkdir()
        with own_instruments():
            for name, number, mood in names():
                spec, got = CANDIDATES[number][mood], report["muestras"][name]
                wav = new / f"{name}.wav"
                arreglos.ffmpeg("-i", folder / f"{name}.f64.wav", "-af", f"volume={gains[name]:.3f}dB:precision=double", "-ar", RATE, "-c:a", "pcm_s24le", wav)
                if len(eco.read_pcm(wav)) != round(SECONDS * RATE) * 6:
                    raise SystemExit(f"{wav.name}: no dura {SECONDS} s")
                final = sonido.loudness(wav)
                if final["pico"] > sonido.PEAK or abs(final["lufs"] - target) > 0.3:
                    raise SystemExit(f"{wav.name}: {final} fuera de {target:.1f} LUFS ±0,3 y {sonido.PEAK} dBTP")
                arreglos.ffmpeg("-i", wav, "-c:a", "libmp3lame", "-b:a", "320k", wav.with_suffix(".mp3"))
                tails = {(voice, i): end for voice, i, end in got["colas"]}
                notes = {"archivo": wav.name, "segundos": SECONDS, "pulsos_por_minuto": spec["bpm"], "tonalidad": "re menor",
                         "tiempos": "segundos desde el principio del WAV; salen de la partitura, y en las notas largas la duración es hasta que se apaga en el audio",
                         "notas": note_list(spec, perform(mood, spec), tails)}
                (new / f"{name}.json").write_text(json.dumps(notes, ensure_ascii=False, indent=1) + "\n")
                sources = sources_of(number, mood, catalogue)
                everything.update(sources)
                pieces[name] = {"sha256": hashlib.sha256(wav.read_bytes()).hexdigest(), "fuentes": sources, "composicion": procedencia.OWN}
                measures[name] = {"que": spec["que"], "segundos": SECONDS, **final, **{k: v for k, v in got.items() if k != "colas"},
                                  "creditos": procedencia.credits(sources, catalogue)}
        delivery = {"piezas": pieces, "creditos": procedencia.credits(everything, catalogue)}
        found, _ = procedencia.delivery_problems(delivery, catalogue)
        if found:
            raise SystemExit("procedencia:\n- " + "\n- ".join(found))
        card = {"objetivo_lufs": round(target, 1), "limitador": "no hay", "semilla": sonido.SEED, "frase_s": list(VOICE),
                "candidatas": {n: c["que"] for n, c in CANDIDATES.items()}, "dudosas": report["dudosas"], "muestras": measures}
        (new / "medidas.json").write_text(json.dumps(card, ensure_ascii=False, indent=1) + "\n")
        (new / "fuentes.json").write_text(json.dumps(delivery, ensure_ascii=False, indent=1) + "\n")
        (new / "licencia.txt").write_text(licence(measures, everything, catalogue), encoding="utf-8")
        for number in CANDIDATES:
            video(number, new, folder, script)
        new.chmod(0o755)
        bases.check_folder(out, nothing, redo, tree())
        check_listening(out)
        tribu.swap(new, out)
    return card


def licence(measures, used, catalogue):
    """El texto de licencia y crédito de cada música; `used`: los bancos que suenan en alguna."""
    banks = []
    for name, entry in catalogue["fuentes"].items():
        if name in used:
            credited = procedencia.CREDITED.get(entry["licencia"])
            banks.append(f"{entry['nombre']} ({credited[0]}, con crédito)" if credited else f"{entry['nombre']} ({entry['licencia']}, sin crédito obligatorio)")
    lines = ["Música propia del taller, tocada con instrumentos grabados. Se puede publicar en redes y YouTube.", f"Bancos: {'; '.join(banks)}.", "",
             "Crédito que hay que poner con cada una:"]
    lines += [f"- {name}: {one['creditos'] or 'no hace falta'}" for name, one in measures.items()]
    return "\n".join(lines) + "\n"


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
        for candidate in CANDIDATES.values():
            check_music(candidate)
        read_text(args.texto)
        found = problems(args.base)
        print("\n".join(found) or "Está todo: la música y los bancos.")
        return 1 if found else 0
    if not args.salida:
        parser.error("hacer necesita --salida")
    card = make(args.base, args.salida, args.texto, args.rehacer)
    print(json.dumps({n: {k: v for k, v in m.items() if k not in ("que", "creditos", "muestras_de_banco", "bandas")} for n, m in card["muestras"].items()},
                     ensure_ascii=False, indent=1))
    print("dudosas:", card["dudosas"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
