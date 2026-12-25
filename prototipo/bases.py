#!/usr/bin/env python3
"""La base A de P-b9n7r3 (GVMG-85), con instrumentos grabados: los dos fragmentos de dirección y las candidatas de 26 s.

  python3 bases.py comprobar [--base <carpeta>]
  python3 bases.py hacer --obra fragmentos|A --salida <carpeta> [--base <carpeta>] [--rehacer]

Elige la persona tras la Escucha. Un golpe de metal, silencio a cero, una pregunta que se repite igual, una vez torcida (una nota equivocada, afinada) y la
respuesta; en la A vuelve el golpe antes de la respuesta. La música es propia del taller; no hay limitador. `--salida` va fuera del repo y se sustituye
entera. Instrumentos y mezcla: `sonido.py`; plan: `docs/tasks/P-b9n7r3.md`.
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
import eco  # noqa: E402
import sonido  # noqa: E402
import tribu  # noqa: E402

RATE = sonido.RATE
BPM, SWING = 105, 0.06                  # la segunda corchea llega un poco tarde
STEMS = ("", "-musica", "-golpe")
METAL = "vcsl/Idiophones/Struck Idiophones"
HIT = ((f"{METAL}/Tubular Bells 1/chimes_D4_p_rr1.wav", 0), (f"{METAL}/Hand Bells, Nepalese/HB_3.wav", -13))        # archivo, dB
DAMP_S = 0.35                            # lo que tarda la mano en apagar el golpe

SALTERIO = {"banco": "vcsl", "carpeta": "Chordophones/Zithers/Psaltery, Bowed and Plucked/Pluck", "patron": r"_(?P<nota>[A-G]#?\d)_Main_Pluck_(?P<capa>rr)\d\.wav$",
            "lejos": 2, "capas": ["rr"], "octava": 12, "ataque": 50, "caida": 0.6, "corte": 200, "eq": [("campana", 3200, -3.0, 0.8), ("agudos", 6000, -4.0, 0.7)]}

# (nota MIDI, pulso, duración). La pregunta sube y se queda en el aire; la torcida acaba en un sol sostenido, que no es de la
# tonalidad. El bajo se toma en serio esa nota equivocada y la usa para llegar a la respuesta.
QUESTION = ((74, 0, .45), (79, .5, .9), (78, 1.5, 1.4))
CROOKED = ((74, 0, .45), (79, .5, .9), (80, 1.5, 1.6))
ANSWER = ((74, 12, .45), (79, 12.5, .45), (78, 13, .45), (76, 13.5, .45), (74, 14, .45), (71, 14.5, .45), (72, 15, .45), (69, 15.5, .45), (67, 16, 1), (74, 17, .4), (79, 17.5, 1.5))
FRAGMENT = {
    "canto": [(n, bar + b, d) for bar, phrase in ((0, QUESTION), (4, QUESTION), (8, CROOKED)) for n, b, d in phrase] + list(ANSWER),
    "contesta": [(71, 2.5, .45), (69, 3, .9), (67, 6.5, .45), (66, 7, .45), (67, 7.5, .45), (71, 12.5, .45), (69, 13, .45), (67, 13.5, .45), (66, 14, .45),
                 (67, 14.5, .45), (64, 15, .45), (66, 15.5, .45), (62, 16, 2)],
    # Nada por debajo de 57: ahí el strumstick casi no tiene fundamental.
    "rasgueo": [(n, b, .4) for b, chord in ((1, (59, 62)), (2, (59, 62)), (3.5, (60, 62)), (5, (59, 64)), (6, (59, 62)), (9, (60, 64)), (13, (57, 60)),
                                            (14, (59, 62)), (16, (59, 62))) for n in chord],
    "bajo": [(43, 0, .9), (47, 2, .9), (50, 3, .8), (40, 4, .9), (43, 6, .9), (47, 7, .8), (48, 8, 1.4), (44, 11.5, .45), (45, 12, .9), (50, 13, .9), (47, 14, .9),
             (50, 15, .9), (43, 16, 2.5)],
}
FORCE = {"canto": 80, "doble": 66, "contesta": 62, "rasgueo": 52, "bajo": 74}
DOUBLED_FROM = 70                       # el salterio no baja de ahí: el doble calla en las notas graves, en los dos grupos
WOOD = [("canto", "marimba", 0, -0.1), ("doble", "strumstick", -3, 0.2), ("contesta", "strumstick", -1, 0.35), ("rasgueo", "strumstick", -4, 0.4),
        ("bajo", "contrabajo pizz.", 1, 0.05)]


def at(beat, notes):
    return [(n, beat + b, d) for n, b, d in notes]


def chords(*played, length=.4):
    return [(n, b, length) for b, chord in played for n in chord]


# --- La A entera, en pulsos: 0 pregunta, 8, 12 y 16 las tres iguales, 20 torcida, 24 respuesta. El final se queda sonando.
RINGS = (8, 12, 16)
CLEAN = at(12, [*ANSWER[:-1], (79, 17.5, 2.6)])
CLEAN_BASS = [(45, 24, .9), (50, 25, .9), (47, 26, .9), (50, 27, .9), (43, 28, 3.8)]
CLEAN_REPLY = [(71, 24.5, .45), (69, 25, .45), (67, 25.5, .45), (66, 26, .45), (67, 26.5, .45), (64, 27, .45), (66, 27.5, .45), (62, 28, 3.6)]
CLEAN_CHORDS = chords((25, (57, 60)), (26, (59, 62)), (28, (59, 62)))
STEP_BASS, STEP_REPLY, STEP_CHORDS = ((43, 0, .9), (47, 2, .9), (50, 3, .8)), ((71, 2.5, .45), (69, 3, .9)), chords((1, (59, 62)), (2, (59, 62)), (3.5, (60, 62)))
MELODY = [*at(0, QUESTION), *(n for b in RINGS for n in at(b, QUESTION)), *at(20, CROOKED), *CLEAN]
WALKING = {
    "canto": MELODY,
    "contesta": [(67, 4.5, .45), (66, 5, .45), (67, 5.5, .45), (71, 6, 1.4), *(n for b in RINGS for n in at(b, STEP_REPLY)), *CLEAN_REPLY],
    "rasgueo": [*chords((5, (59, 62)), (7, (60, 62))), *(n for b in RINGS for n in at(b, STEP_CHORDS)), *chords((21, (60, 64))), *CLEAN_CHORDS],
    "bajo": [(43, 2, .9), (40, 4, .9), (43, 6, .9), (45, 7, .8), *(n for b in RINGS for n in at(b, STEP_BASS)), (48, 20, 1.4), (44, 22, 1.6), *CLEAN_BASS],
}
# Cada vez que se repite la pregunta se suma uno; la nota equivocada la arropan con un mi mayor que lleva a la respuesta como si fuera lo previsto.
GATHERING = {
    "canto": MELODY,
    "contesta": [*at(16, STEP_REPLY), *CLEAN_REPLY],
    "rasgueo": [*at(12, STEP_CHORDS), *at(16, STEP_CHORDS), *chords((22.5, (64, 68)), length=1.2), *CLEAN_CHORDS],
    "bajo": [(43, 4, .9), (50, 5.5, .45), (43, 6, 1.2), *(n for b in RINGS for n in at(b, STEP_BASS)), (40, 22.5, 1.3), *CLEAN_BASS],
}
# Otra melodía: pregunta el strumstick y las maderas marcan el paso.
ASK, ASK_WRONG = ((71, 0, .45), (74, .5, .9), (76, 1.5, 1.6)), ((71, 0, .45), (74, .5, .9), (75, 1.5, 2.2))
KNOCK, STRIDE = ((59, 1, .4), (55, 2.5, .4), (59, 3, .4), (62, 3.5, .4)), ((43, 0, .9), (48, 2, .9), (50, 3, .8))
SWAPPED = {
    "canto": [*at(0, ASK), *(n for b in RINGS for n in at(b, ASK)), *at(20, ASK_WRONG),
              *at(24, [(71, 0, .45), (74, .5, .45), (76, 1, .45), (79, 1.5, .9), (78, 2.5, .45), (76, 3, .45), (74, 3.5, .45), (72, 4, .45), (71, 4.5, .45), (69, 5, .45),
                       (67, 5.5, 2.6)])],
    "contesta": [(64, 4.5, .45), (67, 5, .45), (71, 5.5, .9), (69, 6.5, .9), *(n for b in RINGS for n in at(b, KNOCK)), *chords((22.5, (57, 63)), length=1.2),
                 *chords((24.5, (59, 64)), (25.5, (60, 64)), (26.5, (60, 67)), (27.5, (60, 64)), (28.5, (60, 66))), *chords((29.5, (59, 62)), length=2.6)],
    "bajo": [(43, 2, .9), (40, 4, .9), (45, 6, .9), (50, 7, .8), *(n for b in RINGS for n in at(b, STRIDE)), (48, 20, 1.4), (47, 22, 1.7),
             (40, 24, .9), (48, 25, .9), (48, 26, .9), (45, 27, .9), (50, 28, .9), (38, 29, .45), (43, 29.5, 2.6)],
}
# Cada obra: `entradas`, (pulso, segundo) en los que arranca la música; `golpes`, (segundo, hasta, dB frente a la música); `silencios`, tramos a cero para
# todo, sala incluida; `suave`, pulsos que se tocan más flojo; `cola`, el fundido del final, sobre lo que ya se apaga; `partes`, los tiempos que se entregan.
WORKS = {
    "fragmentos": {
        "que_es": "Dos fragmentos para elegir de oído los instrumentos de la base A. No es una entrega: las cifras son hechos, no calidad.",
        "segundos": 14.5, "cola": 1.0, "entradas": ((0, 2.6), (12, 2.6 + 12 * 60 / BPM + 0.25)), "golpes": ((0.1, 1.75, 0),), "silencios": ((1.75, 2.6),), "suave": (4, 8),
        "partes": {"golpe": 0.1, "silencio": 1.75, "pregunta": 2.6},
        "muestras": {
            "base-A-madera": {"que": "Taller de juguete: marimba, strumstick y contrabajo pellizcado", "musica": FRAGMENT, "sala": -17, "partes": WOOD},
            "base-A-cuerda": {"que": "Cuerda pulsada: arpas, salterio y contrabajo pellizcado", "musica": FRAGMENT, "sala": -17, "partes": [
                ("canto", "arpa celta", 0, -0.1), ("doble", "salterio", -5, 0.2), ("contesta", "arpa", -2, -0.35), ("rasgueo", "arpa", -4, 0.35),
                ("bajo", "contrabajo pizz.", 1, 0.05)]}}},
    "A": {
        "que_es": "Candidatas de la base A, de 26 s, con los instrumentos que eligió la persona (Q-65). Las cifras son hechos, no calidad.",
        "segundos": 26.0, "cola": 0.4, "entradas": ((0, 4.0), (24, 20.9)), "golpes": ((0.1, 2.2, 0), (18.0, 19.2, -1)), "silencios": ((2.2, 4.0), (19.2, 20.9)), "suave": None,
        "partes": {"golpe": 0.1, "silencio": 2.2, "pregunta": 4.0, "igual-1": 8, "igual-2": 12, "igual-3": 16, "torcida": 20, "golpe-corto": 18.0, "silencio-2": 19.2,
                   "respuesta": 20.9, "nota-final": 29.5},
        "muestras": {
            "A-1": {"que": "La del fragmento elegido: anda con paso ligero desde el principio y las tres preguntas suenan igual, también por debajo", "musica": WALKING,
                    "sala": -17, "partes": WOOD},
            "A-2": {"que": "Empieza la marimba casi sola y se suma un instrumento en cada repetición; todos arropan muy serios la nota equivocada", "musica": GATHERING,
                    "sala": -17, "partes": WOOD},
            "A-3": {"que": "Otra melodía: pregunta el strumstick y la marimba marca el paso, más seca y con más sorna", "musica": SWAPPED, "sala": -17, "partes": [
                ("canto", "strumstick", 6, -0.1), ("contesta", "marimba", -6, 0.3), ("bajo", "contrabajo pizz.", 1, 0.05)]}}},
}


@contextlib.contextmanager
def own_instruments():
    """El salterio, en la tabla de `sonido.py` solo mientras se usa."""
    before = dict(sonido.INSTRUMENTS)
    sonido.INSTRUMENTS["salterio"] = SALTERIO
    try:
        yield
    finally:
        sonido.INSTRUMENTS.clear()
        sonido.INSTRUMENTS.update(before)


def clock(beat, entries):
    """Pulso -> segundo de la obra, según la última entrada de la música."""
    first, second = max((e for e in entries if e[0] <= beat), default=entries[0])
    return second + (beat - first + (SWING if abs(beat % 1 - .5) < 1e-6 else 0)) * 60 / BPM


def voices(score):
    return {**score, "doble": [n for n in score["canto"] if n[0] >= DOUBLED_FROM]}


def times(work):
    """Los tiempos que se entregan: los que llevan pulso (enteros o de compás) pasan a segundos."""
    beats = {"igual-1", "igual-2", "igual-3", "torcida", "nota-final"}
    return {k: round(clock(v, work["entradas"]) if k in beats else v, 3) for k, v in work["partes"].items()}


def check_music(score, work):
    entries = work["entradas"]
    for voice, notes in score.items():
        if not notes:
            raise ValueError(f"{voice}: no tiene notas")
        for note in notes:
            begin, end = clock(note[1], entries), clock(note[1], entries) + note[2] * 60 / BPM
            if note[1] < 0 or begin > work["segundos"] - work["cola"] - 0.5:
                raise ValueError(f"{voice}: {note} empieza fuera de la música o sobre el fundido")
            if any(begin < b and end > a for a, b in work["silencios"]):
                raise ValueError(f"{voice}: {note} suena dentro de un silencio")
    line = sorted(score["canto"], key=lambda n: n[1])
    for a, b in zip(line, line[1:]):
        if a[1] + a[2] > b[1] + 1e-6:
            raise ValueError(f"canto: {a} pisa la siguiente")


def perform(score, work, seed=sonido.SEED):
    """{voz: [(nota, fuerza, inicio, fin)]} en segundos, con las variaciones pequeñas de una mano. El doble va pegado al canto."""
    played, entries, soft = {}, work["entradas"], work["suave"]
    for voice, notes in voices(score).items():
        rng, out = random.Random(f"{seed}-{'canto' if voice == 'doble' else voice}"), []
        nudge = {n: (rng.uniform(-3, 3), max(-0.008, min(0.008, rng.gauss(0, 0.004)))) for n in score["canto" if voice == "doble" else voice]}
        for note in sorted(notes, key=lambda n: (n[1], n[0])):
            pitch, beat, length = note
            force = FORCE[voice] + nudge[note][0] + (4 if beat % 4 == 0 else -3 if beat % 1 else 0) - (4 if soft and soft[0] <= beat < soft[1] else 0)
            begin = clock(beat, entries) + 0.01 + nudge[note][1] + (0.007 if voice == "rasgueo" and pitch % 2 else 0)
            out.append((pitch, round(min(max(force, 25), 110)), begin, max(clock(beat, entries) + length * 60 / BPM + 0.05, begin + 0.12)))
        played[voice] = sonido.damped(out)
    return played


def problems(base):
    """Lo que falta para poder tocar, en frases."""
    reach = {}
    for work in WORKS.values():
        for spec in work["muestras"].values():
            for voice, instrument, *_ in spec["partes"]:
                reach.setdefault(instrument, set()).update(n[0] for n in voices(spec["musica"])[voice])
    with own_instruments():
        found = sonido.missing(base, works=[], reach=reach)
    return found + [f"falta el golpe de metal: {Path(base) / 'bancos' / path}" for path, _ in HIT if not (Path(base) / "bancos" / path).is_file()]


# --- Dentro de la imagen ---------------------------------------------------------------------------------------------------------------------

def strike(base, hall, work):
    """Los golpes con su sala, cada uno apagado donde dice la obra."""
    import numpy as np
    from scipy.signal import resample_poly
    out = np.zeros((round(work["segundos"] * RATE), 2))
    for begin, end, gain in work["golpes"]:
        x = np.zeros((round((end - begin) * RATE), 2))
        for path, db in HIT:
            rate, take = sonido.load(Path(base) / "bancos" / path)
            take = resample_poly(np.stack([take[:, 0], take[:, -1]], 1), RATE, rate, axis=0)
            middle, side = take.mean(1), (take[:, 0] - take[:, 1]) / 2 * sonido.WIDTH
            start = int(np.argmax(np.abs(middle) > np.abs(middle).max() * 0.02))
            take = np.stack([middle + side, middle - side], 1)[max(0, start - 96):]
            take = take / np.abs(take).max() * 10 ** (db / 20)
            take = take[:len(x)]
            take[:48] *= np.linspace(0, 1, 48)[:, None]
            x[:len(take)] += take
        x = x + eco.wet(x, hall) * 10 ** (-17 / 20)
        ramp = round(DAMP_S * RATE)
        x[-ramp:] *= (np.cos(np.linspace(0, np.pi / 2, ramp)) ** 2)[:, None]
        out[round(begin * RATE):round(begin * RATE) + len(x)] = x * 10 ** (gain / 20)
    return out


def hush(x, work):
    """A cero en los silencios, con una bajada corta antes de cada uno: ahí ya casi no suena nada."""
    import numpy as np
    for a, b in work["silencios"]:
        start, ramp = round(a * RATE), round(0.2 * RATE)
        x[start - ramp:start] *= (np.cos(np.linspace(0, np.pi / 2, ramp)) ** 2)[:, None]
        x[start:round(b * RATE)] = 0
    return x


def inside(base, folder, name_of_work):
    import numpy as np
    from scipy.io import wavfile
    base, folder, work = Path(base), Path(folder), WORKS[name_of_work]
    hall, facts, loose, report = sonido.room(), {}, {}, {}
    hit = strike(base, hall, work)
    rms = lambda x: 10 * np.log10(np.mean(x ** 2))  # noqa: E731
    first = work["golpes"][0][0]
    body = slice(round(first * RATE), round((first + 1) * RATE))
    for name, spec in work["muestras"].items():
        used, notes = {}, sonido.without_unisons(spec["partes"], perform(spec["musica"], work))
        alone = hush(sonido.mix_parts(base, folder, name, spec["partes"], notes, hall, spec["sala"], work["segundos"], facts, used, loose, low=("bajo",),
                                      tail_s=work["cola"], pad=True), work)
        alone[:round(work["entradas"][0][1] * RATE)] = 0
        beaten = hit * 10 ** ((rms(alone[np.abs(alone).max(1) > 0]) - rms(hit[body])) / 20)
        mix = alone + beaten
        for stem, x in zip(STEMS, (mix, alone, beaten)):
            wavfile.write(folder / f"{name}{stem}.f64.wav", RATE, x)
        report[name] = {"bandas": sonido.shares(mix, RATE), "perdida_en_mono_db": round(float(rms(mix) - rms(mix.mean(1))), 1),
                        "muestras_de_banco": {k: sorted(v) for k, v in used.items()}}
    report["partes_sueltas"] = loose
    report["dudosas"] = sorted(str(Path(p).relative_to(base / "bancos")) for p, f in facts.items() if f["dudosa"])
    (folder / "medidas.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))


# --- En el anfitrión -------------------------------------------------------------------------------------------------------------------------

def check_folder(out, work, redo=False):
    out, names = Path(out), work["muestras"]
    ours = {"fuentes.json", "tiempos.json"} | {f"{n}.mp3" for n in names} | {f"{n}{s}.wav" for n in names for s in STEMS}
    if out.exists() and not out.is_dir():
        raise SystemExit(f"{out} no es una carpeta: elige otra en --salida")
    there = {p.name for p in out.iterdir()} if out.is_dir() else set()
    if there - ours:
        raise SystemExit(f"en {out} hay cosas que no son de bases.py ({', '.join(sorted(there - ours))}): elige otra carpeta en --salida")
    if there and not redo:
        raise SystemExit(f"en {out} ya hay muestras: para sustituirlas, --rehacer")


def check_silence(path, work):
    data = eco.read_pcm(path)
    if len(data) != round(work["segundos"] * RATE) * 6:
        raise SystemExit(f"{path.name}: no dura {work['segundos']} s")
    for a, b in work["silencios"]:
        if any(data[round(a * RATE) * 6:round(b * RATE) * 6]):
            raise SystemExit(f"{path.name}: el silencio de {a} a {b} s no está a cero")


def make(base, out, which, redo=False):
    work = WORKS[which]
    for spec in work["muestras"].values():
        check_music(spec["musica"], work)
    sonido.check_outside_repo(out)
    check_folder(out, work, redo)
    found = problems(base)
    if found:
        raise SystemExit("No se puede tocar; instálalo como dice motor/muestreado.md:\n- " + "\n- ".join(found))
    base, out = Path(base).resolve(), Path(out).resolve()
    (base / "trabajo").mkdir(exist_ok=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    with eco.temporary(base / "trabajo", "bases-") as folder, eco.temporary(out.parent, ".nuevas-") as new:
        subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{base}:{base}:ro", "-v", f"{folder}:{folder}", "-v", f"{Path(__file__).resolve().parent}:/p:ro",
                        sonido.IMAGE, "python3", "-I", "/p/bases.py", "dentro", "--base", str(base), "--trabajo", str(folder), "--obra", which],
                       check=True)
        report = json.loads((folder / "medidas.json").read_text())
        # La misma ganancia para las tres pistas de una muestra y el mismo volumen para las dos muestras: se comparan los instrumentos.
        target, gains = sonido.shared_gain({n: sonido.loudness(folder / f"{n}.f64.wav") for n in work["muestras"]})
        card = {"que_es": work["que_es"], "musica": "propia del taller", "licencia": "bancos grabados en CC0 1.0: se puede publicar en redes y YouTube",
                "bancos": {k: sonido.BANKS[k] for k in ("vsco2", "vcsl")}, "golpe": [p for p, _ in HIT], "semilla": sonido.SEED,
                "limitador": "no hay", "pulsos_por_minuto": BPM, "segundos": work["segundos"], "silencios_s": work["silencios"], "objetivo_lufs": round(target, 1),
                "dudosas": report["dudosas"], "partes_sueltas": report["partes_sueltas"], "muestras": {}}
        for name, spec in work["muestras"].items():
            for stem in STEMS:
                arreglos.ffmpeg("-i", folder / f"{name}{stem}.f64.wav", "-af", f"volume={gains[name]:.3f}dB:precision=double", "-ar", RATE, "-c:a", "pcm_s24le",
                                new / f"{name}{stem}.wav")
                check_silence(new / f"{name}{stem}.wav", work)
            arreglos.ffmpeg("-i", new / f"{name}.wav", "-c:a", "libmp3lame", "-b:a", "320k", new / f"{name}.mp3")
            final = sonido.loudness(new / f"{name}.wav")
            if final["pico"] > sonido.PEAK or abs(final["lufs"] - target) > 0.3:
                raise SystemExit(f"{name}: {final} fuera de {target:.1f} LUFS ±0,3 y {sonido.PEAK} dBTP")
            card["muestras"][name] = {"que": spec["que"], "partes": spec["partes"], **final, **report[name],
                                      "sha256": hashlib.sha256((new / f"{name}.wav").read_bytes()).hexdigest()}
        (new / "tiempos.json").write_text(json.dumps({"segundos": work["segundos"], "empieza_en_s": times(work), "silencios_a_cero_s": work["silencios"]},
                                                     ensure_ascii=False, indent=1) + "\n")
        (new / "fuentes.json").write_text(json.dumps(card, ensure_ascii=False, indent=1) + "\n")
        new.chmod(0o755)
        check_folder(out, work, redo)
        tribu.swap(new, out)
    return card


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("orden", choices=("comprobar", "hacer", "dentro"))
    parser.add_argument("--obra", choices=tuple(WORKS))
    parser.add_argument("--base", default=str(sonido.BASE))
    parser.add_argument("--salida")
    parser.add_argument("--trabajo")
    parser.add_argument("--rehacer", action="store_true", help="sustituye lo que ya haya en --salida")
    args = parser.parse_args(argv)
    if args.orden == "dentro":
        with own_instruments():
            inside(args.base, args.trabajo, args.obra)
        return 0
    if args.orden == "comprobar":
        for work in WORKS.values():
            for spec in work["muestras"].values():
                check_music(spec["musica"], work)
        found = problems(args.base)
        print("\n".join(found) or "Está todo: la música, los bancos y el golpe.")
        return 1 if found else 0
    if not (args.salida and args.obra):
        parser.error("hacer necesita --obra y --salida")
    card = make(args.base, args.salida, args.obra, args.rehacer)
    print(json.dumps({k: v for k, v in card.items() if k not in ("bancos",)}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
