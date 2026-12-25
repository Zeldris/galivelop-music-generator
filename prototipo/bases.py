#!/usr/bin/env python3
"""Los dos fragmentos de dirección de la base A de P-b9n7r3 (GVMG-85): la misma música con dos grupos de instrumentos grabados.

  python3 bases.py comprobar [--base <carpeta>]
  python3 bases.py hacer --salida <carpeta> [--base <carpeta>] [--rehacer]

No son una entrega ni una elección: elige la persona tras la Escucha (Q-61 a Q-64). Un golpe de metal, silencio a cero, la pregunta dos veces igual, una
torcida (una nota equivocada, afinada) y la respuesta. La música es propia del taller; no hay limitador. `--salida` va fuera del repo y se sustituye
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
SILENCE = (1.75, 2.6)                   # segundos: el golpe se apaga antes y la música entra después
BREATH = (12, 0.25)                     # antes de la respuesta, un respiro: (pulso, segundos)
SECONDS, TAIL = 14.5, 1.0
STEMS = ("", "-musica", "-golpe")
METAL = "vcsl/Idiophones/Struck Idiophones"
HIT = ((f"{METAL}/Tubular Bells 1/chimes_D4_p_rr1.wav", 0), (f"{METAL}/Hand Bells, Nepalese/HB_3.wav", -13))        # archivo, dB
HIT_AT, DAMP_S, HIT_DB = 0.1, 0.35, 0.0     # cuándo suena, lo que tarda la mano en apagarlo y su nivel frente a la música

SALTERIO = {"banco": "vcsl", "carpeta": "Chordophones/Zithers/Psaltery, Bowed and Plucked/Pluck", "patron": r"_(?P<nota>[A-G]#?\d)_Main_Pluck_(?P<capa>rr)\d\.wav$",
            "lejos": 2, "capas": ["rr"], "octava": 12, "ataque": 50, "caida": 0.6, "corte": 200, "eq": [("campana", 3200, -3.0, 0.8), ("agudos", 6000, -4.0, 0.7)]}

# (nota MIDI, pulso, duración). La pregunta sube y se queda en el aire; la torcida acaba en un sol sostenido, que no es de la
# tonalidad. El bajo se toma en serio esa nota equivocada y la usa para llegar a la respuesta.
QUESTION = ((74, 0, .45), (79, .5, .9), (78, 1.5, 1.4))
CROOKED = ((74, 0, .45), (79, .5, .9), (80, 1.5, 1.6))
ANSWER = ((74, 12, .45), (79, 12.5, .45), (78, 13, .45), (76, 13.5, .45), (74, 14, .45), (71, 14.5, .45), (72, 15, .45), (69, 15.5, .45), (67, 16, 1), (74, 17, .4), (79, 17.5, 1.5))
SCORE = {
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
# (voz, instrumento, dB, posición). Las dos muestras tocan lo mismo.
SAMPLES = {
    "base-A-madera": {"que": "Taller de juguete: marimba, strumstick y contrabajo pellizcado", "sala": -17, "partes": [
        ("canto", "marimba", 0, -0.1), ("doble", "strumstick", -3, 0.2), ("contesta", "strumstick", -1, 0.35), ("rasgueo", "strumstick", -4, 0.4),
        ("bajo", "contrabajo pizz.", 1, 0.05)]},
    "base-A-cuerda": {"que": "Cuerda pulsada: arpas, salterio y contrabajo pellizcado", "sala": -17, "partes": [
        ("canto", "arpa celta", 0, -0.1), ("doble", "salterio", -5, 0.2), ("contesta", "arpa", -2, -0.35), ("rasgueo", "arpa", -4, 0.35),
        ("bajo", "contrabajo pizz.", 1, 0.05)]},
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


def clock(beat):
    """Pulso -> segundo desde que entra la música."""
    whole = int(beat)
    return (whole + (beat - whole) + (SWING if abs(beat - whole - .5) < 1e-6 else 0)) * 60 / BPM + (BREATH[1] if beat >= BREATH[0] else 0)


def voices(score):
    return {**score, "doble": [n for n in score["canto"] if n[0] >= DOUBLED_FROM]}


def check_music(score):
    limit = SECONDS - SILENCE[1] - TAIL
    for voice, notes in score.items():
        if not notes:
            raise ValueError(f"{voice}: no tiene notas")
        late = [n for n in notes if n[1] < 0 or clock(n[1]) > limit]
        if late:
            raise ValueError(f"{voice}: {late[0]} empieza fuera de la música o sobre el fundido")
    line = sorted(score["canto"], key=lambda n: n[1])
    for a, b in zip(line, line[1:]):
        if a[1] + a[2] > b[1] + 1e-6:
            raise ValueError(f"canto: {a} pisa la siguiente")


def perform(score, seed=sonido.SEED):
    """{voz: [(nota, fuerza, inicio, fin)]} en segundos, con las variaciones pequeñas de una mano. El doble va pegado al canto."""
    played = {}
    for voice, notes in voices(score).items():
        rng, out = random.Random(f"{seed}-{'canto' if voice == 'doble' else voice}"), []
        nudge = {n: (rng.uniform(-3, 3), max(-0.008, min(0.008, rng.gauss(0, 0.004)))) for n in score["canto" if voice == "doble" else voice]}
        for note in sorted(notes, key=lambda n: (n[1], n[0])):
            pitch, beat, length = note
            force = FORCE[voice] + nudge[note][0] + (4 if beat % 4 == 0 else -3 if beat % 1 else 0) - (4 if 4 <= beat < 8 else 0)
            begin = max(0.0, clock(beat) + 0.01 + nudge[note][1] + (0.007 if voice == "rasgueo" and pitch % 2 else 0))
            out.append((pitch, round(min(max(force, 25), 110)), begin, max(clock(beat + length) + 0.05, begin + 0.12)))
        played[voice] = sonido.damped(out)
    return played


def problems(base):
    """Lo que falta para poder tocar, en frases."""
    reach = {}
    for spec in SAMPLES.values():
        for voice, instrument, *_ in spec["partes"]:
            reach.setdefault(instrument, set()).update(n[0] for n in voices(SCORE)[voice])
    with own_instruments():
        found = sonido.missing(base, works=[], reach=reach)
    return found + [f"falta el golpe de metal: {Path(base) / 'bancos' / path}" for path, _ in HIT if not (Path(base) / "bancos" / path).is_file()]


# --- Dentro de la imagen ---------------------------------------------------------------------------------------------------------------------

def strike(base, hall):
    """El golpe con su sala, de 0 al principio de la música; desde SILENCE[0], a cero."""
    import numpy as np
    from scipy.signal import resample_poly
    x = np.zeros((round(SILENCE[1] * RATE), 2))
    for path, db in HIT:
        rate, take = sonido.load(Path(base) / "bancos" / path)
        take = resample_poly(np.stack([take[:, 0], take[:, -1]], 1), RATE, rate, axis=0)
        middle, side = take.mean(1), (take[:, 0] - take[:, 1]) / 2 * sonido.WIDTH
        start = int(np.argmax(np.abs(middle) > np.abs(middle).max() * 0.02))
        take = np.stack([middle + side, middle - side], 1)[max(0, start - 96):]
        take = take / np.abs(take).max() * 10 ** (db / 20)
        at = round(HIT_AT * RATE)
        size = min(len(take), len(x) - at)
        take = take[:size]
        take[:48] *= np.linspace(0, 1, 48)[:, None]
        x[at:at + size] += take
    x = x + eco.wet(x, hall) * 10 ** (-17 / 20)
    end, ramp = round(SILENCE[0] * RATE), round(DAMP_S * RATE)
    x[end - ramp:end] *= (np.cos(np.linspace(0, np.pi / 2, ramp)) ** 2)[:, None]
    x[end:] = 0
    return x


def inside(base, work):
    import numpy as np
    from scipy.io import wavfile
    base, work, hall, facts, loose = Path(base), Path(work), sonido.room(), {}, {}
    played, hit = perform(SCORE), strike(base, sonido.room())
    rms = lambda x: 10 * np.log10(np.mean(x ** 2))  # noqa: E731
    body = slice(round(HIT_AT * RATE), round((HIT_AT + 1) * RATE))
    report = {}
    for name, spec in SAMPLES.items():
        used, notes = {}, sonido.without_unisons(spec["partes"], played)
        music = sonido.mix_parts(base, work, name, spec["partes"], notes, hall, spec["sala"], SECONDS - SILENCE[1], facts, used, loose, low=("bajo",),
                                 tail_s=TAIL, pad=True)
        mine = hit * 10 ** ((rms(music) + HIT_DB - rms(hit[body])) / 20)
        alone = np.zeros((round(SECONDS * RATE), 2))
        beaten = alone.copy()
        alone[len(hit):len(hit) + len(music)] = music[:len(alone) - len(hit)]
        beaten[:len(hit)] = mine
        for stem, x in zip(STEMS, (alone + beaten, alone, beaten)):
            wavfile.write(work / f"{name}{stem}.f64.wav", RATE, x)
        mix = alone + beaten
        report[name] = {"bandas": sonido.shares(mix, RATE), "perdida_en_mono_db": round(float(rms(mix) - rms(mix.mean(1))), 1),
                        "muestras_de_banco": {k: sorted(v) for k, v in used.items()}}
    report["partes_sueltas"] = loose
    report["dudosas"] = sorted(str(Path(p).relative_to(base / "bancos")) for p, f in facts.items() if f["dudosa"])
    (work / "medidas.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))


# --- En el anfitrión -------------------------------------------------------------------------------------------------------------------------

def check_folder(out, redo=False):
    out = Path(out)
    ours = {"fuentes.json"} | {f"{n}.mp3" for n in SAMPLES} | {f"{n}{s}.wav" for n in SAMPLES for s in STEMS}
    if out.exists() and not out.is_dir():
        raise SystemExit(f"{out} no es una carpeta: elige otra en --salida")
    there = {p.name for p in out.iterdir()} if out.is_dir() else set()
    if there - ours:
        raise SystemExit(f"en {out} hay cosas que no son de bases.py ({', '.join(sorted(there - ours))}): elige otra carpeta en --salida")
    if there and not redo:
        raise SystemExit(f"en {out} ya hay muestras: para sustituirlas, --rehacer")


def check_silence(path):
    data = eco.read_pcm(path)
    if len(data) != round(SECONDS * RATE) * 6:
        raise SystemExit(f"{path.name}: no dura {SECONDS} s")
    if any(data[round(SILENCE[0] * RATE) * 6:round(SILENCE[1] * RATE) * 6]):
        raise SystemExit(f"{path.name}: el silencio no está a cero")


def make(base, out, redo=False):
    check_music(SCORE)
    sonido.check_outside_repo(out)
    check_folder(out, redo)
    found = problems(base)
    if found:
        raise SystemExit("No se puede tocar; instálalo como dice motor/muestreado.md:\n- " + "\n- ".join(found))
    base, out = Path(base).resolve(), Path(out).resolve()
    (base / "trabajo").mkdir(exist_ok=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    with eco.temporary(base / "trabajo", "bases-") as folder, eco.temporary(out.parent, ".nuevas-") as new:
        subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{base}:{base}:ro", "-v", f"{folder}:{folder}", "-v", f"{Path(__file__).resolve().parent}:/p:ro",
                        sonido.IMAGE, "python3", "-I", "/p/bases.py", "dentro", "--base", str(base), "--trabajo", str(folder)], check=True)
        report = json.loads((folder / "medidas.json").read_text())
        # La misma ganancia para las tres pistas de una muestra y el mismo volumen para las dos muestras: se comparan los instrumentos.
        target, gains = sonido.shared_gain({n: sonido.loudness(folder / f"{n}.f64.wav") for n in SAMPLES})
        card = {"que_es": "Dos fragmentos para elegir de oído los instrumentos de la base A. No es una entrega: las cifras son hechos, no calidad.",
                "musica": "propia del taller", "bancos": {k: sonido.BANKS[k] for k in ("vsco2", "vcsl")}, "golpe": [p for p, _ in HIT], "semilla": sonido.SEED,
                "limitador": "no hay", "pulsos_por_minuto": BPM, "segundos": SECONDS, "silencio_s": SILENCE, "objetivo_lufs": round(target, 1),
                "dudosas": report["dudosas"], "partes_sueltas": report["partes_sueltas"], "muestras": {}}
        for name, spec in SAMPLES.items():
            for stem in STEMS:
                arreglos.ffmpeg("-i", folder / f"{name}{stem}.f64.wav", "-af", f"volume={gains[name]:.3f}dB:precision=double", "-ar", RATE, "-c:a", "pcm_s24le",
                                new / f"{name}{stem}.wav")
                check_silence(new / f"{name}{stem}.wav")
            arreglos.ffmpeg("-i", new / f"{name}.wav", "-c:a", "libmp3lame", "-b:a", "320k", new / f"{name}.mp3")
            final = sonido.loudness(new / f"{name}.wav")
            if final["pico"] > sonido.PEAK or abs(final["lufs"] - target) > 0.3:
                raise SystemExit(f"{name}: {final} fuera de {target:.1f} LUFS ±0,3 y {sonido.PEAK} dBTP")
            card["muestras"][name] = {"que": spec["que"], "partes": spec["partes"], **final, **report[name],
                                      "sha256": hashlib.sha256((new / f"{name}.wav").read_bytes()).hexdigest()}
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
    parser.add_argument("--trabajo")
    parser.add_argument("--rehacer", action="store_true", help="sustituye lo que ya haya en --salida")
    args = parser.parse_args(argv)
    if args.orden == "dentro":
        with own_instruments():
            inside(args.base, args.trabajo)
        return 0
    if args.orden == "comprobar":
        check_music(SCORE)
        found = problems(args.base)
        print("\n".join(found) or "Está todo: la música, los bancos y el golpe.")
        return 1 if found else 0
    if not args.salida:
        parser.error("hacer necesita --salida")
    card = make(args.base, args.salida, args.rehacer)
    print(json.dumps({k: v for k, v in card.items() if k not in ("bancos",)}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
