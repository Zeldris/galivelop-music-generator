#!/usr/bin/env python3
"""Tres muestras de dirección para P-nqezbg (GVMG-83): toca con instrumentos grabados las partituras de `encargos/P-nqezbg.partituras.json`.

  python3 eco.py comprobar [--base <carpeta>]
  python3 eco.py hacer --salida <carpeta> [--texto <json>] [--base <carpeta>] [--rehacer]

No es una entrega ni una elección: elige la persona tras la Escucha. Cada muestra sale entera, sin los pasos (`-musica`) y solo con ellos (`-pasos`),
con la misma ganancia, y en un MP4 con el texto de las escenas sobre fondo oscuro. Ese texto se lee de un archivo de fuera del repo: el repo es público y
el guion no ha salido. `--salida` va fuera del repo y se sustituye entera. Instrumentos: `sonido.py`; tambores: `tribu.py`; plan: `docs/tasks/P-nqezbg.md`.
"""
import argparse
import array
import contextlib
import hashlib
import json
import random
import shutil
import subprocess
import sys
import tempfile
import textwrap
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))     # dentro de la imagen se corre con -I
import arreglos  # noqa: E402
import sonido  # noqa: E402
import tarkor  # noqa: E402
import tribu  # noqa: E402

SCORE = Path(__file__).resolve().parent.parent / "encargos/P-nqezbg.partituras.json"
TEXT = Path.home() / ".local/share/galivelop-audio/textos/P-nqezbg.json"
FONT = Path("/usr/share/fonts/TTF/DejaVuSans.ttf")
RATE, LUFS = sonido.RATE, arreglos.LUFS
STEMS = ("", "-musica", "-pasos")                   # entera, sin pasos y solo pasos
CUT_S = 0.025                                       # rampa que acaba justo en el silencio: es seco, solo sin clic
WEIGHT = {**tribu.WEIGHT, "bajo": 0, "contra": -6, "pasos": 0}
LOW = ("ronco", "suelo", "bajo", "pasos")           # voces graves: casi en el centro
ONE_LINE = ("chelos", "trombones", "tuba", "contrabajo con arco")       # arco y viento: una línea no se pisa a sí misma
HITS = ("golpes", "respuestas", "pasos")            # los dos primeros son música; los pasos van aparte
FAR_DB, FAR_HZ, SPLIT_DB = -14.0, (8000.0, 900.0), 6.0     # a distancia 1: nivel, paso bajo (de cerca, de lejos) y cuánto baja lo seco y sube la sala
SIZE, FONT_PX, WRAP, LINE_PX = (1280, 720), 48, 38, 68


def load_score(path=SCORE):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def instruments():
    return {**sonido.INSTRUMENTS, **tribu.INSTRUMENTS}


def clock_of(spec):
    """Pulso -> segundo según las anclas; pasada la última sigue al tempo del último tramo (las notas finales suenan hasta el fundido)."""
    anchors = spec["anclas"]
    inner = arreglos.tempo_clock(anchors, ((0, 1.0), (anchors[-1][0], 1.0)))
    (a, ta), (b, tb) = anchors[-2:]

    def clock(beat):
        return tb + (beat - b) * (tb - ta) / (b - a) if beat > b else inner(beat)
    return clock


def forbidden(second, score):
    """El tramo (desde, hasta) donde no puede empezar nada y en el que cae `second` (al milisegundo, que es como lo toca sfizz), o None."""
    ms = round(second * 1000)
    return next(((a, b) for a, b in (score["silencio_s"], *score["huecos_s"]) if round(a * 1000) <= ms < round(b * 1000)), None)


def perform(score, name, seed=sonido.SEED):
    """Lo que suena, en segundos: {"voces": {voz: [(nota, fuerza, inicio, fin)]}, "pasos_notas": [...], y por tipo de golpe [(tambor, fuerza, inicio, posición,
    distancia)]}. Lo que cae en una marca no se humaniza; lo que, humanizado, caería donde no puede empezar nada, tampoco."""
    spec, clock = score["muestras"][name], clock_of(score["muestras"][name])
    marks = [*score["marcas_s"].values(), *(s for _, s in spec["anclas"])]

    def start(rng, beat, spread):
        exact = clock(beat)
        if any(abs(exact - m) < 0.005 for m in marks):
            return exact
        moved = max(exact + rng.gauss(0, spread), 0)
        return exact if forbidden(moved, score) else moved

    def line(voice, notes, index):
        rng, out = random.Random(seed * 31 + index), []
        for note, at, length in sorted(notes, key=lambda n: (n[1], n[0])):
            begin = start(rng, at, 0.006)
            velocity = sonido.curve(spec["fuerza"], at) + WEIGHT[voice] + rng.uniform(-3, 3)
            out.append((note, int(min(max(velocity, 25), 115)), begin, max(clock(at + length) + 0.04, begin + 0.15)))
        return sonido.damped(out)

    played = {"voces": {voice: line(voice, notes, i) for i, (voice, notes) in enumerate(spec["voces"].items())},
              "pasos_notas": line("pasos", spec.get("pasos_notas", {}).get("notas", []), len(spec["voces"]))}
    for i, kind in enumerate(HITS):
        rng = random.Random(seed * 37 + i)
        played[kind] = [(drum, velocity, start(rng, beat, 0.005), pan, far[0] if far else 0.0)
                        for drum, velocity, beat, pan, *far in sorted(spec.get(kind, []), key=lambda h: h[2])]
    return played


def check_starts(name, played, score):
    """Nada empieza en el silencio ni en los huecos, en ninguna pista."""
    tracks = {**played["voces"], "pasos_notas": played["pasos_notas"], **{k: played[k] for k in HITS}}
    for track, events in tracks.items():
        for event in events:
            where = forbidden(event[2], score)
            if where:
                raise ValueError(f"{name}, {track}: algo empieza en {event[2]:.3f} s, dentro del {'silencio' if list(where) == score['silencio_s'] else 'hueco'} {list(where)}")


def parts_of(spec):
    """Las partes de la música y, si la hay, la de los pasos con notas."""
    steps = spec.get("pasos_notas")
    return [tuple(p) for p in spec["partes"]], [("pasos", steps["instrumento"], steps["db"], steps["posicion"])] if steps else []


def check_score(score):
    """Lo que se puede comprobar de las partituras sin bancos ni imagen."""
    silence = score["silencio_s"][0]
    for name, spec in score["muestras"].items():
        def stop(why):
            raise ValueError(f"{name}: {why}")
        anchors = spec["anclas"]
        if anchors[0] != [0, 0.0] or any(b <= a or tb <= ta for (a, ta), (b, tb) in zip(anchors, anchors[1:])):
            stop("las anclas tienen que empezar en [0, 0] y crecer en pulsos y en segundos")
        if anchors[-1][1] > score["segundos"]:
            stop(f"las anclas pasan de los {score['segundos']} s de la muestra")
        late = [k for k, s in score["marcas_s"].items() if not 0 <= s <= anchors[-1][1]]
        if late:
            stop(f"el reloj no llega a las marcas {', '.join(late)}")
        music, steps = parts_of(spec)
        unknown = sorted({p[1] for p in music + steps} - set(instruments()))
        if unknown:
            stop(f"instrumento desconocido: {', '.join(unknown)}")
        if {p[0] for p in music} != set(spec["voces"]):
            stop("cada voz escrita necesita su parte y cada parte, su voz")
        for kind in HITS:
            for hit in spec.get(kind, []):
                drum, velocity, _, pan, *far = hit
                if drum not in tribu.DRUMS:
                    stop(f"tambor desconocido en {kind}: {hit}")
                if not (1 <= velocity <= 127 and -1 <= pan <= 1 and all(0 <= d <= 1 for d in far)):
                    stop(f"fuerza, posición o distancia fuera de margen en {kind}: {hit}")
        if not spec.get("pasos"):
            stop("faltan los pasos")
        clock = clock_of(spec)
        written = [(p[0], p[1], spec["voces"][p[0]]) for p in music] + [(p[0], p[1], spec["pasos_notas"]["notas"]) for p in steps]
        for voice, instrument, notes in written:
            line = sorted(notes, key=lambda n: n[1])
            for note, at, length in line:
                if clock(at) < silence and clock(at + length) > silence + 0.001:
                    stop(f"{voice}: la nota {[note, at, length]} se mantiene dentro del silencio")
                if instrument in ONE_LINE and any(at < a < at + length - 1e-6 for _, a, _ in line):
                    stop(f"{voice} ({instrument}): la nota {[note, at, length]} pisa la siguiente")
        check_starts(name, perform(score, name), score)


def problems(score, base):
    reach = {}
    for spec in score["muestras"].values():
        music, steps = parts_of(spec)
        for voice, instrument, *_ in music + steps:
            notes = spec["pasos_notas"]["notas"] if voice == "pasos" else spec["voces"][voice]
            reach.setdefault(instrument, set()).update(n for n, _, _ in notes)
    with tribu.own_instruments():
        found = sonido.missing(base, works=[], reach=reach, any_layer=True)
    drums = sorted({h[0] for s in score["muestras"].values() for k in HITS for h in s.get(k, [])})
    return found + [f"faltan golpes de «{d}», capa {'/'.join(tribu.DRUMS[d][2][i])}: {Path(base) / 'bancos' / tribu.DRUMS[d][0]}"
                    for d in drums for i, layer in enumerate(tribu.takes(base, d)) if not layer]


# --- El texto en pantalla --------------------------------------------------------------------------------------------------------------------

def check_text_outside_repo(path):
    ours = sonido.repo_of(sonido.REPO)
    if ours and any(sonido.repo_of(folder) == ours for folder in Path(path).resolve().parents if folder.is_dir()):
        raise SystemExit(f"--texto está dentro del repo ({path}): el repo es público y ese texto no ha salido. Guárdalo fuera.")


def read_text(path, seconds):
    """[(desde, hasta, texto)] de un JSON local. Los avisos nombran la línea por su número, nunca por lo que dice."""
    check_text_outside_repo(path)
    if not Path(path).is_file():
        raise SystemExit(f"falta el texto de las escenas: {path}")
    lines = json.loads(Path(path).read_text(encoding="utf-8"))
    last = 0.0
    for i, line in enumerate(lines, 1):
        if not (isinstance(line, list) and len(line) == 3 and isinstance(line[2], str) and line[2].strip()):
            raise SystemExit(f"{path}, línea {i}: tiene que ser [desde, hasta, «texto»]")
        start, end, _ = line
        if not all(isinstance(t, (int, float)) for t in (start, end)):
            raise SystemExit(f"{path}, línea {i}: «desde» y «hasta» tienen que ser números")
        if not last <= start < end <= seconds:
            raise SystemExit(f"{path}, línea {i}: {start}-{end} no va en orden, se solapa o sale de los {seconds} s")
        last = end
    return lines


def text_filter(lines, folder):
    """El filtro de ffmpeg: cada renglón, centrado, solo en su tramo. El texto va en archivos de `folder`, no en la orden."""
    out = []
    for i, (start, end, text) in enumerate(lines):
        rows = textwrap.wrap(text, WRAP)
        top = (SIZE[1] - len(rows) * LINE_PX) // 2
        for j, row in enumerate(rows):
            path = Path(folder) / f"texto-{i}-{j}.txt"
            path.write_text(row, encoding="utf-8")
            out.append(f"drawtext=fontfile={FONT}:textfile={path}:expansion=none:fontsize={FONT_PX}:fontcolor=0xE8E6E0:x=(w-text_w)/2:y={top + j * LINE_PX}:"
                       f"y_align=font:enable='gte(t,{start})*lt(t,{end})'")
    return ",".join(out) or "null"


# --- Dentro de la imagen ---------------------------------------------------------------------------------------------------------------------

def voice_bus(base, work, tag, part, notes, facts, used, size):
    """Una parte sin sala y sin normalizar: la misma cadena que `sonido.mix_parts`, que aquí no sirve porque lleva cada mezcla a su pico."""
    import numpy as np
    from scipy.signal import butter, sosfilt
    voice, instrument, gain, pan = part
    spec = sonido.INSTRUMENTS[instrument]
    found, keys = sonido.samples(base, instrument), {k for k, *_ in notes}
    for root, _, path in {s for k in keys for la in range(len(spec["capas"])) for s in sonido.choose(found, k, la, spec["lejos"])}:
        if str(path) not in facts:
            facts[str(path)] = sonido.measure_sample(path, root, sonido.WIDTH)
        used.setdefault(instrument, set()).add(str(path.relative_to(base / "bancos")))
    stem = work / tag
    stem.with_suffix(".sfz").write_text(sonido.sfz(instrument, found, facts, keys, work))
    stem.with_suffix(".mid").write_bytes(sonido.write_midi(notes))
    subprocess.run(["sfizz_render", "--sfz", f"{stem}.sfz", "--midi", f"{stem}.mid", "--wav", f"{stem}.wav", "-s", str(RATE), "-q", "10", "-p", "128"],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    _, x = sonido.load(f"{stem}.wav")
    if np.abs(x).max() < 1e-4:
        raise SystemExit(f"«{instrument}» ({voice}) no suena en {tag}")
    x = sosfilt(butter(2, spec["corte"], "high", fs=RATE, output="sos"), x, axis=0)
    for eq in spec["eq"]:
        x = sosfilt(sonido.biquad(*eq), x, axis=0)
    middle, side = x.mean(1), (x[:, 0] - x[:, 1]) / 2 * (0.35 if voice in LOW else sonido.WIDTH)
    angle = (pan + 1) * np.pi / 4
    x = np.stack([(middle + side) * np.cos(angle), (middle - side) * np.sin(angle)], 1) * 2 ** 0.5 * 10 ** (gain / 20)
    return np.pad(x[:size], ((0, size - len(x[:size])), (0, 0)))


def cutoff(distance):
    """Paso bajo de un golpe lejano: exponencial de 8 kHz (aquí) a 900 Hz (lejos)."""
    return FAR_HZ[0] * (FAR_HZ[1] / FAR_HZ[0]) ** distance


def hit_buses(base, hits, size, split, used, seed=sonido.SEED):
    """[[seco, envío a la sala] de antes del silencio, ídem de después]. Lejos: menos nivel y menos agudos, y menos seco que sala."""
    import numpy as np
    from scipy.signal import butter, sosfilt
    rng, last, cache = random.Random(seed), {}, {}
    buses = [[np.zeros((size, 2)) for _ in range(2)] for _ in range(2)]
    for drum, velocity, start, pan, distance in sorted(hits, key=lambda h: h[2]):
        layers = tribu.takes(base, drum)
        layer = layers[min(int(max(velocity - 40, 0) / 60 * len(layers)), len(layers) - 1)]
        path = rng.choice([p for p in layer if p != last.get(drum)] or layer)
        last[drum] = path
        used.setdefault(drum, set()).add(str(path.relative_to(base / "bancos")))
        x = cache[path] if path in cache else cache.setdefault(path, tribu.one_hit(path, tribu.DRUMS[drum][4], tarkor.HIT_FADE))
        if distance:
            x = sosfilt(butter(2, cutoff(distance), "low", fs=RATE, output="sos"), x, axis=0)
        level = tribu.DRUMS[drum][3] + (velocity - 100) * 0.25 + rng.uniform(-0.7, 0.7) + FAR_DB * distance
        at = int(start * RATE)
        n = max(min(len(x), size - at), 0)
        placed = x[:n] * np.array([min(1, 1 - pan), min(1, 1 + pan)])
        dry, send = buses[start >= split]
        dry[at:at + n] += placed * 10 ** ((level - SPLIT_DB * distance) / 20)
        send[at:at + n] += placed * 10 ** ((level + SPLIT_DB * distance) / 20)
    return buses


def wet(x, hall):
    import numpy as np
    from scipy.signal import fftconvolve
    return np.stack([fftconvolve(x[:, c], hall[:, c])[:len(x)] for c in (0, 1)], 1)


def join(before, after, silence):
    """Lo de antes, cortado en seco al empezar el silencio; lo de después, desde que acaba. Entre los dos, cero exacto y nada de antes vuelve."""
    import numpy as np
    lo, hi = (round(s * RATE) for s in silence)
    before, after = before.copy(), after.copy()
    ramp = round(CUT_S * RATE)
    before[lo - ramp:lo] *= (np.cos(np.linspace(0, np.pi / 2, ramp)) ** 2)[:, None]
    before[lo:] = 0
    after[:hi] = 0
    return before + after


def faded(x, fade):
    import numpy as np
    start, end = fade
    left = np.clip((end - np.arange(len(x)) / RATE) / (end - start), 0, 1)
    return x * (0.5 - 0.5 * np.cos(np.pi * left))[:, None]


def render(base, work, score, name, hall, facts, used):
    """(música, pasos) de una muestra, en coma flotante y sin ganancia final."""
    import numpy as np
    spec, played = score["muestras"][name], perform(score, name)
    check_starts(name, played, score)
    size, split, silence = round(score["segundos"] * RATE), score["silencio_s"][0], score["silencio_s"]
    music, steps = parts_of(spec)
    heard = sonido.without_unisons(music, played["voces"]) + [played["pasos_notas"]] * len(steps)
    dry = {kind: [np.zeros((size, 2)), np.zeros((size, 2))] for kind in ("notas", "pasos")}
    for n, (part, notes) in enumerate(zip(music + steps, heard)):
        for side in (0, 1):
            mine = [e for e in notes if (e[2] >= split) == side]
            if mine:
                dry["notas" if n < len(music) else "pasos"][side] += voice_bus(base, work, f"{name}-{n}-{side}", part, mine, facts, used, size)
    whole = dry["notas"][0] + dry["notas"][1]
    room = 10 ** (spec["sala"] / 20) * np.sqrt(np.mean(whole ** 2) / np.mean(wet(whole, hall) ** 2))     # la sala de las notas, como en `mix_parts`
    notes, step_notes = ([x + wet(x, hall) * room for x in dry[k]] for k in ("notas", "pasos"))
    buses = [hit_buses(base, hits, size, split, used) for hits in (played["golpes"] + played["respuestas"], played["pasos"])]
    drums, step_drums = ([d + wet(s, hall) * 10 ** ((spec["sala"] + 2) / 20) for d, s in bus] for bus in buses)        # la sala de `tribu.drum_bus`
    notes, step_notes, drums, step_drums = (join(x[0], x[1], silence) for x in (notes, step_notes, drums, step_drums))
    gain = 10 ** ((tribu.middle_level(notes) + spec["tambores_db"] - tribu.middle_level(drums)) / 20)
    return faded(notes + drums * gain, score["fundido_s"]), faded(step_notes + step_drums * gain, score["fundido_s"])


def inside(base, work, score):
    """Toca las muestras y deja en `work` las tres mezclas de cada una y las medidas."""
    import numpy as np
    from scipy.io import wavfile
    base, work = Path(base), Path(work)
    facts, report, hall = {}, {"muestras": {}}, sonido.room()
    marks = sorted(score["marcas_s"].items(), key=lambda m: m[1])
    for name in score["muestras"]:
        used = {}
        music, steps = render(base, work, score, name, hall, facts, used)
        top = 0.5 / np.abs(music + steps).max()
        music, steps = music * top, steps * top
        mix = music + steps
        for stem, x in zip(STEMS, (mix, music, steps)):
            wavfile.write(work / f"{name}{stem}.f64.wav", RATE, x.astype(np.float64))      # en 64 bits: así las pistas suman a un paso de 24
        report["muestras"][name] = {
            "perdida_en_mono_db": round(float(10 * np.log10(np.mean(mix ** 2) / np.mean(mix.mean(1) ** 2))), 1),
            "bandas": sonido.shares(mix, RATE),
            "nivel_por_tramo_db": {a: round(tribu.middle_level(mix[round(s * RATE):round(t * RATE)]) - tribu.middle_level(mix), 1)
                                   for (a, s), (_, t) in zip(marks, marks[1:])},
            "muestras_de_banco": {k: sorted(v) for k, v in used.items()}}
    report["dudosas"] = sorted(str(Path(p).relative_to(base / "bancos")) for p, f in facts.items() if f["dudosa"])
    (work / "medidas.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))


# --- En el anfitrión -------------------------------------------------------------------------------------------------------------------------

def read_pcm(path):
    """Los bytes de un WAV de 48 kHz, 24 bits y estéreo."""
    with wave.open(str(path)) as f:
        if (f.getframerate(), f.getsampwidth(), f.getnchannels()) != (RATE, 3, 2):
            raise SystemExit(f"{path.name}: no es un WAV estéreo de 48 kHz y 24 bits")
        return f.readframes(f.getnframes())


def samples_of(data):
    """Las muestras de 24 bits como enteros de 32 (por 256)."""
    wide = bytearray(len(data) // 3 * 4)
    for i in range(3):
        wide[i + 1::4] = data[i::3]
    return array.array("i", bytes(wide))


def check_sound(paths, score):
    """Lo que se comprueba sobre los tres WAV acabados: la duración exacta, el silencio a cero y que música más pasos sea la entera. Devuelve el silencio medido."""
    data = [read_pcm(p) for p in paths]
    lo, hi = (round(s * RATE) * 6 for s in score["silencio_s"])
    for path, x in zip(paths, data):
        if len(x) != round(score["segundos"] * RATE) * 6:
            raise SystemExit(f"{path.name} dura {len(x) / 6 / RATE:.3f} s y tiene que durar {score['segundos']}")
        if x[lo:hi] != bytes(hi - lo):
            raise SystemExit(f"{path.name}: el silencio de {score['silencio_s']} s no está a cero")
    mix, music, steps = (samples_of(x) for x in data)
    worst = max(map(lambda a, b, c: abs(a - b - c), mix, music, steps)) // 256
    if worst > 2:
        raise SystemExit(f"{paths[0].name}: música y pasos no suman la entera (hasta {worst} pasos de 24 bits)")
    return {"desde_s": score["silencio_s"][0], "hasta_s": score["silencio_s"][1], "muestra_maxima": 0, "suma_de_pistas_error_maximo_lsb": worst,
            "medido_en": "los WAV: el MP3 y el MP4, al comprimir, no quedan a cero en los bordes"}


def files_of(names):
    return {"fuentes.json"} | {f"{n}{stem}.wav" for n in names for stem in STEMS} | {f"{n}.{kind}" for n in names for kind in ("mp3", "mp4")}


def check_folder(out, names, redo=False):
    """La carpeta se sustituye entera: solo puede tener lo que hace este script, y con algo dentro hace falta `redo`."""
    out = Path(out)
    old = tribu.old_copy(out.resolve())
    if old.exists():
        raise SystemExit(f"quedó una copia de un intento anterior en {old}: mírala antes de seguir")
    if not out.exists():
        return
    there = {p.name for p in out.iterdir()} if out.is_dir() else {out.name}
    if there - files_of(names):
        raise SystemExit(f"en {out} hay cosas que no son de eco.py ({', '.join(sorted(there - files_of(names)))}): elige otra carpeta en --salida")
    if there and not redo:
        raise SystemExit(f"en {out} ya hay muestras: para sustituirlas, --rehacer")


@contextlib.contextmanager
def temporary(folder, prefix):
    path = Path(tempfile.mkdtemp(dir=folder, prefix=prefix))
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)


def make(base, out, text=TEXT, redo=False, score_path=SCORE):
    score = load_score(score_path)
    check_score(score)
    names = list(score["muestras"])
    sonido.check_length(score["segundos"], "la muestra")
    sonido.check_outside_repo(out)
    check_folder(out, names, redo)
    lines = read_text(text, score["segundos"])
    if not FONT.is_file():
        raise SystemExit(f"falta la letra para el vídeo: {FONT}")
    found = problems(score, base)
    if found:
        raise SystemExit("No se puede tocar; instálalo como dice motor/muestreado.md:\n- " + "\n- ".join(found))
    base, out = Path(base).resolve(), Path(out).resolve()
    (base / "trabajo").mkdir(exist_ok=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    with temporary(base / "trabajo", "eco-") as work, temporary(out.parent, ".nuevas-") as new:
        here = Path(__file__).resolve().parent
        mounts = [x for f in ("sonido.py", "arreglos.py", "tribu.py", "tarkor.py", "voz.py", "eco.py") for x in ("-v", f"{here / f}:/{f}:ro")]
        subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{base}:{base}:ro", "-v", f"{work}:{work}", "-v",
                        f"{Path(score_path).resolve()}:/partituras.json:ro", *mounts, sonido.IMAGE, "python3", "-I", "/eco.py", "dentro", "--base", str(base),
                        "--trabajo", str(work), "--partituras", "/partituras.json"], check=True)
        report = json.loads((work / "medidas.json").read_text())
        levels = {}
        for name in names:
            found = [sonido.loudness(work / f"{name}{stem}.f64.wav") for stem in STEMS]
            levels[name] = {"lufs": found[0]["lufs"], "pico": max(f["pico"] for f in found)}       # el pico más alto de las tres manda
        target, gains = sonido.shared_gain(levels, LUFS)
        card = {"que_es": "Tres muestras de dirección. No son entregas y nadie las ha oído todavía: las cifras son hechos, no calidad.",
                "musica": "propia del taller", "bancos": {k: sonido.BANKS[k] for k in ("vsco2", "vcsl")}, "semilla": sonido.SEED,
                "limitador": "no hay", "objetivo_lufs": round(target, 1), "segundos": score["segundos"], "marcas_s": score["marcas_s"],
                "silencio_s": score["silencio_s"], "huecos_s": score["huecos_s"], "fundido_s": score["fundido_s"],
                "afinacion_corregida_solo_25_cents": report["dudosas"], "muestras": {}}
        picture = work / "imagen.mp4"
        with tempfile.TemporaryDirectory(prefix="eco-texto-") as words:        # fuera de `base`, que puede estar en el repo
            arreglos.ffmpeg("-f", "lavfi", "-i", f"color=c=0x111318:s={SIZE[0]}x{SIZE[1]}:r=25:d={score['segundos']}", "-vf", text_filter(lines, words),
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", 18, "-pix_fmt", "yuv420p", picture)
        for name in names:
            spec = score["muestras"][name]
            wavs = [new / f"{name}{stem}.wav" for stem in STEMS]
            for stem, wav in zip(STEMS, wavs):
                arreglos.ffmpeg("-i", work / f"{name}{stem}.f64.wav", "-af", f"volume={gains[name]:.3f}dB:precision=double", "-ar", RATE, "-c:a", "pcm_s24le", wav)
            arreglos.ffmpeg("-i", wavs[0], "-c:a", "libmp3lame", "-b:a", "320k", new / f"{name}.mp3")
            arreglos.ffmpeg("-i", picture, "-i", wavs[0], "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k",
                            "-t", score["segundos"], "-movflags", "+faststart", new / f"{name}.mp4")
            silence = check_sound(wavs, score)
            finals = [sonido.loudness(w) for w in wavs]
            if abs(finals[0]["lufs"] - target) > 0.3:
                raise SystemExit(f"{name}: {finals[0]} fuera de {target:.1f} LUFS ±0,3")
            high = [w.name for w, f in zip(wavs, finals) if f["pico"] > sonido.PEAK]
            if high:
                raise SystemExit(f"{', '.join(high)}: el pico pasa de {sonido.PEAK} dBTP")
            steps = parts_of(spec)[1]
            card["muestras"][name] = {
                "que": spec["que"], "partes": [dict(zip(("voz", "instrumento", "db", "posicion"), p)) for p in [*spec["partes"], *steps]],
                "lufs": finals[0]["lufs"], "lra": finals[0]["lra"], "pico": {w.name: f["pico"] for w, f in zip(wavs, finals)},
                "sha256": {w.name: hashlib.sha256(w.read_bytes()).hexdigest() for w in wavs}, "silencio": silence, **report["muestras"][name]}
        (new / "fuentes.json").write_text(json.dumps(card, ensure_ascii=False, indent=1) + "\n")
        new.chmod(0o755)
        check_folder(out, names, redo)        # otra vez: en lo que dura el render puede haber llegado algo ajeno
        tribu.swap(new, out)
    return card


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("orden", choices=("comprobar", "hacer", "dentro"))
    parser.add_argument("--base", default=str(sonido.BASE))
    parser.add_argument("--partituras", default=str(SCORE))
    parser.add_argument("--texto", default=str(TEXT))
    parser.add_argument("--salida")
    parser.add_argument("--trabajo")
    parser.add_argument("--rehacer", action="store_true", help="sustituye las muestras que ya haya en --salida")
    args = parser.parse_args(argv)
    if args.orden == "dentro":
        with tribu.own_instruments():
            inside(args.base, args.trabajo, load_score(args.partituras))
        return 0
    if args.orden == "comprobar":
        score = load_score(args.partituras)
        check_score(score)
        found = problems(score, args.base)
        print("\n".join(found) or "Está todo: las partituras, los bancos y sus muestras.")
        return 1 if found else 0
    if not args.salida:
        parser.error("hacer necesita --salida")
    for name, data in make(args.base, args.salida, args.texto, args.rehacer, args.partituras)["muestras"].items():
        print(name, json.dumps({k: v for k, v in data.items() if k not in ("que", "partes", "muestras_de_banco")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
