#!/usr/bin/env python3
"""Un trozo de 15 s de la marcha de guerra para P-nqezbg (GVMG-83), para oírlo antes de hacer ninguna muestra entera.

  python3 marcha.py comprobar [--base <carpeta>] [--voces <carpeta>]
  python3 marcha.py hacer --salida <carpeta> [--base <carpeta>] [--voces <carpeta>] [--rehacer]

No es una entrega ni una elección: decide la persona tras la Escucha. Tambores, bajos y trombones a 110 golpes por minuto, con los cuatro gritos que eligió
la persona; crece durante seis compases y se corta en seco. Los gritos van también en pista aparte y no hay limitador. La música es propia del taller. Las
voces y `--salida` van fuera del repo. Instrumentos: `sonido.py`; tambores: `tribu.py`; sala y corte: `eco.py`; plan: `docs/tasks/P-nqezbg.md`.
"""
import argparse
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
VOICES = Path.home() / ".local/share/galivelop-audio/trabajo/gritos/elegidas"
NAME, STEMS = "marcha", ("", "-musica", "-gritos")
FILES = {"fuentes.json", f"{NAME}.mp3"} | {f"{NAME}{s}.wav" for s in STEMS}
SECONDS, BPM = 15.0, 110
END, CUT = 24, 25                       # pulso del último golpe y pulso en el que se corta todo
DRUMS_DB, ROOM_DB, SHOUTS_DB = 2.0, -16, 1.0        # tambores y gritos, respecto al nivel de las notas y al de la música
DRUM_GAIN = {"bombo": 5, "maza": 1, "mano": 0, "palos": -1}
WEIGHT = {"canto": 6, "coro": -4, "ronco": 2, "suelo": 0}
FORCE = ((0, 78), (8, 88), (16, 98), (24, 112))
PARTS = [("canto", "trombones", 1, 0.2), ("coro", "trombones", -5, -0.3), ("ronco", "tuba", -3, 0.0), ("suelo", "contrabajo con arco", -5, 0.0)]

# Grito: segundo en el que rompe la segunda sílaba, medido en su archivo; ahí cae el golpe. Con otra toma hay que medirlo otra vez.
SHOUTS = {"orco-1": 0.60, "orco-2": 0.36, "orca-1": 0.54, "orca-2": 0.44}
# (voz, pulso en el que rompe, dB, posición): uno a uno, y los cuatro juntos en los dos puntos altos
CALLS = [("orco-1", 8, 0, -0.15), ("orca-1", 12, 0, 0.3), ("orco-2", 14, 0, -0.35), ("orca-2", 16, 0, 0.2)] + [
    (voice, beat, db, pan) for beat, db in ((20, -4), (END, -2)) for voice, pan in (("orco-1", -0.2), ("orca-1", 0.5), ("orco-2", -0.55), ("orca-2", 0.25))]

# acorde: (bajo, quinta de los trombones)
CHORDS = {"D": (38, (45, 50)), "Bb": (34, (46, 53)), "C": (36, (43, 48)), "F": (41, (45, 53)), "A": (33, (45, 52))}
HARMONY = ((0, "D"), (18, "Bb"), (19, "F"), (20, "D"), (21.5, "Bb"), (22, "C"), (23, "A"), (END, "D"))
# El metal contesta a cada grito y sube hasta el corte: (nota, pulso, duración)
RIFF = [(50, 9, .5), (50, 9.5, .5), (53, 10, 1), (51, 11, .5), (50, 11.5, .5), (50, 13, .5), (53, 14.5, .5), (55, 15, .9),
        (57, 17, .5), (57, 17.5, .5), (58, 18, 1), (57, 19, .5), (55, 19.5, .5), (57, 20, 1.5), (58, 21.5, .5), (60, 22, 1), (61, 23, 1), (62, END, 1)]


def clock(beat):
    return beat * 60 / BPM


def root(beat):
    return CHORDS[[c for at, c in HARMONY if at <= beat][-1]]


def voices():
    """{voz: [(nota, pulso, duración)]}: el canto está escrito; los bajos y el coro salen de los acordes."""
    growl = [(root(bar + b)[0], bar + b, d) for bar in range(4, END, 4) for b, d in ((0, .9), (1.5, .45), (2, .9), (3, .45), (3.5, .45))]
    ground = [(root(b)[0], b, .9) for b in range(4, END)]
    choir = [(n, at, d) for _, at, d in RIFF if 16 <= at for n in root(at)[1]]
    last = root(END)[0]
    return {"canto": RIFF, "coro": choir, "ronco": growl + [(last, END, 1)], "suelo": ground + [(last, END, 1)]}


def drums():
    """[(tambor, fuerza, pulso, posición)]. Bombo y maza llevan el paso, las manos galopan entre medias y los palos entran con el metal."""
    hits = []
    for bar in range(0, END, 4):
        level, last = -4 + bar // 4, bar == END - 4
        hits += [("bombo", v, b, 0.0) for v, b in ((108, bar), (90, bar + 1.5), (102, bar + 2))] + [("maza", v, b, 0.0) for v, b in ((100, bar), (96, bar + 2))]
        if bar == 0:
            hits += [("maza", 82, 3, 0.0), ("maza", 88, 3.5, 0.0), ("mano", 76, 1, -0.4), ("mano", 76, 1, 0.4)]
            hits += [("mano", 80, 3, -0.4), ("mano", 80, 3, 0.4), ("mano", 72, 3.75, 0.4)]
        else:
            beats = ((.5, 64), (.75, 58), (1, 86), (1.5, 66), (1.75, 60)) + (() if last else ((2.5, 64), (2.75, 58), (3, 88), (3.5, 72), (3.75, 66)))
            hits += [("mano", v, bar + b, side) for b, v in beats for side in ((-0.4, 0.4) if b in (1, 3) else (-0.4,) if b % 1 == .5 else (0.4,))]
            hits += [] if last else [("maza", 84, bar + 3.5, 0.0)]
        if bar >= 8:
            hits += [("palos", 92, bar + 1, -0.3)] + ([] if last else [("palos", 94, bar + 3, 0.3)])
        if last:                                        # el redoble que empuja al corte
            hits += [(d, 78 + round(17 * (b - 2.5)), bar + b, p) for b in (2.5, 2.75, 3, 3.25, 3.5, 3.75) for d, p in (("maza", 0.0), ("mano", -0.4), ("mano", 0.4))]
        hits = [h if h[2] < bar else (h[0], h[1] + level, *h[2:]) for h in hits]
    return hits + [("bombo", 112, END, 0.0), ("maza", 108, END, 0.0), ("palos", 92, END, -0.3), ("palos", 92, END, 0.3)]


def calls():
    """[(voz, segundo en el que empieza su archivo, dB, posición)]: adelantado para que la sílaba fuerte caiga en su golpe."""
    return [(voice, clock(beat) - SHOUTS[voice], db, pan) for voice, beat, db, pan in CALLS]


def perform(seed=sonido.SEED):
    """({voz: [(nota, fuerza, inicio, fin)]}, [(tambor, fuerza, inicio, posición, distancia)]) en segundos. Los primeros tiempos caen exactos."""
    def start(rng, beat):
        return clock(beat) + (0 if beat % 4 == 0 else rng.gauss(0, 0.005))
    played = {}
    for i, (voice, notes) in enumerate(voices().items()):
        rng = random.Random(seed * 31 + i)
        played[voice] = sonido.damped([(n, int(min(max(sonido.curve(FORCE, at) + WEIGHT[voice] + rng.uniform(-3, 3), 25), 120)), start(rng, at), clock(at + d) + 0.02)
                                       for n, at, d in sorted(notes, key=lambda x: (x[1], x[0]))])
    rng = random.Random(seed * 37)
    return played, [(d, v, start(rng, b), p, 0.0) for d, v, b, p in sorted(drums(), key=lambda h: h[2])]


def check_music():
    for voice, notes in voices().items():
        starts = sorted({at for _, at, _ in notes})
        for note, at, length in notes:
            if at + length > CUT or any(at < other < at + length - 1e-6 for other in starts):
                raise ValueError(f"{voice}: la nota {(note, at, length)} pisa la siguiente o pasa del corte")
    for hit in drums():
        if not (1 <= hit[1] <= 127 and 0 <= hit[2] <= END):
            raise ValueError(f"golpe fuera de margen: {hit}")
    for voice, start, *_ in calls():
        if start < 0:
            raise ValueError(f"{voice}: el grito empezaría en {start:.2f} s")
    if not clock(CUT) < SECONDS <= sonido.MAX_S:
        raise ValueError("el corte tiene que dejar silencio antes del final")


def problems(base, shouts):
    reach, written = {}, voices()
    for voice, instrument, *_ in PARTS:
        reach.setdefault(instrument, set()).update(n for n, _, _ in written[voice])
    with tribu.own_instruments():
        found = sonido.missing(base, works=[], reach=reach, any_layer=True)
    found += [f"faltan golpes de «{d}»" for d in DRUM_GAIN if not all(tribu.takes(base, d))]
    return found + [f"falta el grito {p}" for p in (Path(shouts) / f"{v}-grave.wav" for v in SHOUTS) if not p.is_file()]


# --- Dentro de la imagen ---------------------------------------------------------------------------------------------------------------------

def level_syllables(x, hit):
    """Las dos sílabas al mismo nivel (sin esto, la primera tapa a la que cae en el golpe) y la segunda, a nivel 1. Cambia de una a otra en el hueco
    que las separa: es una ganancia por sílaba, no un compresor."""
    import numpy as np
    step = RATE // 100
    level = np.array([np.sqrt(np.mean(x[i:i + step] ** 2)) for i in range(0, len(x) - step, step)])
    loud = lambda part: np.sqrt(np.mean(np.sort(part)[-15:] ** 2))         # sus 0,15 s más fuertes
    gap = hit // step - 20 + int(np.argmin(level[hit // step - 20:hit // step]))
    first, second = 1 / loud(level[:gap]), 1 / loud(level[gap:])
    return x * np.interp(np.arange(len(x)), [gap * step, (gap + 1) * step], [first, second])


def shout_bus(folder, size, hall):
    """Los gritos con su sala, cada uno al mismo nivel."""
    import numpy as np
    bus = np.zeros((size, 2))
    for voice, start, db, pan in calls():
        rate, x = sonido.load(Path(folder) / f"{voice}-grave.wav")
        if rate != RATE:
            raise SystemExit(f"{voice}: el grito no está a {RATE} Hz")
        x, hit, at = x[:, 0], round(SHOUTS[voice] * RATE), round(start * RATE)
        x = level_syllables(x, hit) * 10 ** (db / 20)
        n, angle = min(len(x), size - at), (pan + 1) * np.pi / 4
        bus[at:at + n] += x[:n, None] * np.array([np.cos(angle), np.sin(angle)]) * 2 ** 0.5
    return bus + eco.wet(bus, hall) * 10 ** (ROOM_DB / 20)


def span(x, beat, length):
    return x[round(clock(beat) * RATE):round(clock(beat + length) * RATE)]


def inside(base, work, folder):
    import numpy as np
    from scipy.io import wavfile
    base, work = Path(base), Path(work)
    size, hall, facts, used = round(SECONDS * RATE), sonido.room(), {}, {}
    played, hits = perform()
    notes = sum(eco.voice_bus(base, work, f"{NAME}-{i}", part, mine, facts, used, size)
                for i, (part, mine) in enumerate(zip(PARTS, sonido.without_unisons(PARTS, played))))
    notes = notes + eco.wet(notes, hall) * 10 ** (ROOM_DB / 20)
    beaten = np.zeros((size, 2))
    for i, (drum, gain) in enumerate(DRUM_GAIN.items()):
        (dry, send), _ = eco.hit_buses(base, [h for h in hits if h[0] == drum], size, SECONDS, used, sonido.SEED + i)
        beaten += (dry + eco.wet(send, hall) * 10 ** (ROOM_DB / 20)) * 10 ** (gain / 20)
    sounding = slice(round(clock(8) * RATE), round(clock(CUT) * RATE))              # desde que toca todo el grupo
    level = tribu.middle_level
    beaten *= 10 ** ((level(notes[sounding]) + DRUMS_DB - level(beaten[sounding])) / 20)
    music, shouts = notes + beaten, shout_bus(folder, size, hall)
    alone = np.concatenate([span(shouts, beat, .45) for _, beat, db, _ in CALLS if db == 0])
    shouts *= 10 ** ((level(music[sounding]) + SHOUTS_DB - level(alone)) / 20)
    music, shouts = (eco.join(x, np.zeros_like(x), (clock(CUT), SECONDS)) for x in (music, shouts))
    top = 0.5 / max(np.abs(x).max() for x in (music + shouts, music, shouts))
    for stem, x in zip(STEMS, (music + shouts, music, shouts)):
        wavfile.write(work / f"{NAME}{stem}.f64.wav", RATE, (x * top).astype(np.float64))
    mix = music + shouts
    report = {"nivel_por_compas_db": [round(level(span(mix, b, 4)) - level(mix[sounding]), 1) for b in range(0, END, 4)],
              "grito_sobre_musica_db": {f"{v}@{b}": round(level(span(shouts, b, .45)) - level(span(music, b, .45)), 1) for v, b, *_ in CALLS},
              "tambores_sobre_notas_db": round(level(beaten[sounding]) - level(notes[sounding]), 1), "bandas": sonido.shares(mix[sounding], RATE),
              "pico_sobre_medio_db": round(float(20 * np.log10(np.abs(mix).max() / np.sqrt(np.mean(mix[sounding] ** 2)))), 1),
              "perdida_en_mono_db": round(float(10 * np.log10(np.mean(mix ** 2) / np.mean(mix.mean(1) ** 2))), 1),
              "dudosas": sorted(str(Path(p).relative_to(base / "bancos")) for p, f in facts.items() if f["dudosa"]),
              "muestras_de_banco": {k: sorted(v) for k, v in used.items()}}
    (work / "medidas.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))


# --- En el anfitrión -------------------------------------------------------------------------------------------------------------------------

def check_folder(out, redo=False):
    there = {p.name for p in Path(out).iterdir()} if Path(out).is_dir() else set()
    if tribu.old_copy(Path(out).resolve()).exists():
        raise SystemExit(f"quedó una copia de un intento anterior junto a {out}: mírala antes de seguir")
    if there - FILES:
        raise SystemExit(f"en {out} hay cosas que no son de marcha.py ({', '.join(sorted(there - FILES))}): elige otra carpeta en --salida")
    if there and not redo:
        raise SystemExit(f"en {out} ya hay un trozo: para sustituirlo, --rehacer")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def make(base, out, shouts=VOICES, redo=False):
    check_music()
    sonido.check_outside_repo(out)
    check_folder(out, redo)
    found = problems(base, shouts)
    if found:
        raise SystemExit("No se puede tocar:\n- " + "\n- ".join(found))
    base, out, shouts = Path(base).resolve(), Path(out).resolve(), Path(shouts).resolve()
    (base / "trabajo").mkdir(exist_ok=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    with eco.temporary(base / "trabajo", "marcha-") as work, eco.temporary(out.parent, ".nuevas-") as new:
        here = Path(__file__).resolve().parent
        mounts = [x for f in ("sonido.py", "arreglos.py", "tribu.py", "tarkor.py", "voz.py", "eco.py", "marcha.py") for x in ("-v", f"{here / f}:/{f}:ro")]
        subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{base}:{base}:ro", "-v", f"{work}:{work}", "-v", f"{shouts}:/voces:ro", *mounts,
                        sonido.IMAGE, "python3", "-I", "/marcha.py", "dentro", "--base", str(base), "--trabajo", str(work), "--voces", "/voces"], check=True)
        levels = [sonido.loudness(work / f"{NAME}{s}.f64.wav") for s in STEMS]
        target, gains = sonido.shared_gain({NAME: {"lufs": levels[0]["lufs"], "pico": max(f["pico"] for f in levels)}}, arreglos.LUFS)
        for stem in STEMS:
            arreglos.ffmpeg("-i", work / f"{NAME}{stem}.f64.wav", "-af", f"volume={gains[NAME]:.3f}dB:precision=double", "-ar", RATE, "-c:a", "pcm_s24le",
                            new / f"{NAME}{stem}.wav")
        arreglos.ffmpeg("-i", new / f"{NAME}.wav", "-c:a", "libmp3lame", "-b:a", "320k", new / f"{NAME}.mp3")
        for stem in STEMS:
            data = eco.read_pcm(new / f"{NAME}{stem}.wav")
            silence = data[round(clock(CUT) * RATE) * 6:]
            if len(data) != round(SECONDS * RATE) * 6 or any(silence):
                raise SystemExit(f"{NAME}{stem}.wav: no dura {SECONDS} s o no queda a cero tras el corte")
        card = {"que_es": "Un trozo para decidir de oído. No es una entrega y nadie lo ha oído todavía: las cifras son hechos, no calidad.",
                "musica": "propia del taller", "bancos": {k: sonido.BANKS[k] for k in ("vsco2", "vcsl")}, "semilla": sonido.SEED, "limitador": "no hay",
                "segundos": SECONDS, "golpes_por_minuto": BPM, "corte_s": round(clock(CUT), 3), "objetivo_lufs": round(target, 1),
                "medidas": {f"{NAME}{s}.wav": sonido.loudness(new / f"{NAME}{s}.wav") for s in STEMS},
                "gritos": {"licencia": "la del modelo de voz está sin comprobar", "sha256": {v: sha(shouts / f"{v}-grave.wav") for v in SHOUTS}},
                "sha256": {f"{NAME}{s}.wav": sha(new / f"{NAME}{s}.wav") for s in STEMS}, **json.loads((work / "medidas.json").read_text())}
        (new / "fuentes.json").write_text(json.dumps(card, ensure_ascii=False, indent=1) + "\n")
        new.chmod(0o755)
        check_folder(out, redo)
        tribu.swap(new, out)
    return card


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("orden", choices=("comprobar", "hacer", "dentro"))
    parser.add_argument("--base", default=str(sonido.BASE))
    parser.add_argument("--voces", default=str(VOICES))
    parser.add_argument("--salida")
    parser.add_argument("--trabajo")
    parser.add_argument("--rehacer", action="store_true", help="sustituye el trozo que ya haya en --salida")
    args = parser.parse_args(argv)
    if args.orden == "dentro":
        with tribu.own_instruments():
            inside(args.base, args.trabajo, args.voces)
        return 0
    if args.orden == "comprobar":
        check_music()
        found = problems(args.base, args.voces)
        print("\n".join(found) or "Está todo: la música, los bancos y los gritos.")
        return 1 if found else 0
    if not args.salida:
        parser.error("hacer necesita --salida")
    print(json.dumps({k: v for k, v in make(args.base, args.salida, args.voces, args.rehacer).items() if k not in ("muestras_de_banco", "bancos", "sha256")},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
