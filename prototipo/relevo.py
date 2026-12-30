#!/usr/bin/env python3
"""La base B de P-b9n7r3 (GVMG-85), 26 s, con instrumentos grabados y las voces en pistas sueltas.

  python3 relevo.py comprobar [--base <carpeta>]
  python3 relevo.py hacer --salida <carpeta> [--base <carpeta>] [--rehacer]

Elige la persona tras la Escucha. Un pulso al que se le cruza otro que no encaja, y se paran; una nota grave que se apaga; vuelve el pulso, ahora con el otro
en su sitio, y las voces entran de una en una con la misma melodía y cierran juntas. Son cuatro frases repartidas entre dos, tres o cuatro voces: la forma y
los tiempos no cambian. La mezcla es la suma exacta de sus pistas. Sin batería, golpes, efectos ni limitador. `--salida` va fuera del repo y se sustituye
entera. Instrumentos y mezcla: `sonido.py` y `tribu.py`; plan: `docs/tasks/P-b9n7r3.md`.
"""
import argparse
import hashlib
import json
import os
import random
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))     # dentro de la imagen se corre con -I
import arreglos  # noqa: E402
import bases  # noqa: E402
import eco  # noqa: E402
import sonido  # noqa: E402
import tribu  # noqa: E402

RATE = sonido.RATE
SECONDS, TAIL_S = 26.0, 0.4             # el fundido solo cae sobre la sala: la última nota ya se ha soltado
BPM = 104
START, EMBER, TURNS = 0.1, 5.0, 11.7    # segundos: el pulso, la nota que se apaga y la primera voz
PHRASE, PHRASES = 4, 4                  # pulsos de una frase, y cuántas
CLOSE = PHRASE * PHRASES                # pulso del cierre, contado desde la primera voz
LAST = CLOSE + 4                        # y de la nota final
SHARE = {4: (1, 1, 1, 1), 3: (1, 1, 2), 2: (2, 2)}      # frases que toca cada voz, según cuántas sean
SHARED = ("pulso", "contrapulso", "brasa")               # pistas que no dependen del número de voces
TOP = 64                                # límite propio de esta obra, más bajo que el de las otras: nada agudo (Q-76)
ROOM_DB = -15
# Nivel de cada pista frente a las voces, medido por encima de 200 Hz mientras suena: es lo que se oye también en la tele.
LEVEL = {"pulso": -4, "contrapulso": -10, "brasa": -6}
FORCE = {"pulso": 76, "contrapulso": 62, "brasa": 58, "piano": 72, "arpa": 72,
         "chelos": 61, "trombones": 61}      # siempre en la capa suave: en la frontera (70) alternaba con la fuerte, que sale unos 20 cents baja en el chelo
EARLY = {"chelos": 0.05}                # segundos: el arco suave tarda en sonar, y quien lo toca se adelanta
PAN = {"chelos": -0.3, "piano": 0.15, "arpa": 0.35, "trombones": -0.1}
PARTS = {"pulso": (("contrabajo pizz.", 0, 0.0), ("piano", -7, 0.0)), "contrapulso": (("chelos pizz.", 0, 0.25),), "brasa": (("piano", 0, 0.0),)}

# (nota MIDI, pulso, duración en pulsos). Cada frase cuenta desde su primer pulso; `cierre`, una línea por voz en orden de entrada: con las dos primeras y el
# pulso ya suenan la fundamental y la tercera. `bajo`, el pulso en cada frase; `contra`, lo que toca el otro en los contratiempos.
CELLO_FIRST = {
    "que": "Empieza el chelo; siguen piano, arpa y trombón. En re mayor, con una melodía que sube frase a frase",
    "voces": ("chelos", "piano", "arpa", "trombones"),
    # El pulso anda; el otro entra cada tres cuartos de pulso y con otra nota. El primero se retrasa para seguirlo, casi caen juntos y se paran.
    "tropiezo": {"pulso": ((38, 0, .8), (45, 1, .4), (47, 1.5, .4), (45, 2, .8), (42, 3, .8), (38, 4, .6), (45, 4.9, .4), (38, 5.65, .4), (45, 6.1, .3), (33, 7, .5)),
                 "contrapulso": ((48, 2.25, .4), (53, 3, .4), (48, 3.75, .4), (53, 4.5, .4), (48, 5.25, .4), (53, 6, .4), (48, 6.55, .3), (48, 6.9, .3))},
    "brasa": 38,
    "frases": (((50, 0, .95), (54, 1, .45), (57, 1.5, .95), (55, 2.5, .45), (54, 3, .9)),
               ((59, 0, .95), (57, 1, .45), (54, 1.5, .95), (57, 2.5, .45), (59, 3, .9)),
               ((62, 0, .95), (59, 1, .45), (55, 1.5, .95), (57, 2.5, .45), (59, 3, .9)),
               ((61, 0, .95), (59, 1, .45), (57, 1.5, .95), (52, 2.5, .45), (55, 3, .9))),
    "bajo": ((38, 45, 47, 45, 42), (35, 42, 40, 42, 38), (31, 38, 40, 38, 35), (33, 40, 42, 40, 37)),
    "contra": ((45, 54), (47, 54), (47, 55), (49, 55)),
    "cierre": (((59, 0, .95), (57, 1, .45), (59, 1.5, .45), (61, 2, .95), (57, 3, .45), (61, 3.5, .45), (62, 4, 3.2)),
               ((55, 0, 1.9), (57, 2, 1.9), (54, 4, 3.2)), ((50, 0, 1.9), (52, 2, 1.9), (57, 4, 3.2)), ((47, 0, 1.9), (49, 2, 1.9), (50, 4, 3.2))),
    "bajo-cierre": ((31, 0, .9), (38, 1, .9), (33, 2, .9), (40, 3, .9), (38, 4, 3.6)),
    "contra-cierre": ((47, .5, .4), (50, 1.5, .4), (49, 2.5, .4), (52, 3.5, .4)),
}
PIANO_FIRST = {
    "que": "Empieza el piano; siguen chelo, trombón y arpa. En sol mayor, más cantada, con una nota larga en mitad de cada frase",
    "voces": ("piano", "chelos", "trombones", "arpa"),
    # Dos por uno contra tres: el pulso va en negras, el otro lo parte en tresillos lentos.
    "tropiezo": {"pulso": ((31, 0, .8), (38, 1, .8), (31, 2, .8), (38, 3, .8), (31, 4, .7), (38, 4.85, .5), (31, 5.8, .4), (31, 6.2, .3), (38, 7, .5)),
                 "contrapulso": ((51, 2.33, .4), (46, 3, .4), (51, 3.67, .4), (46, 4.33, .4), (51, 5, .4), (46, 5.67, .4), (51, 6.33, .3), (46, 6.85, .3))},
    "brasa": 43,
    "frases": (((55, 0, .45), (57, .5, .45), (59, 1, 1.4), (57, 2.5, .45), (55, 3, .9)),
               ((59, 0, .45), (57, .5, .45), (55, 1, 1.4), (52, 2.5, .45), (55, 3, .9)),
               ((52, 0, .45), (55, .5, .45), (60, 1, 1.4), (59, 2.5, .45), (57, 3, .9)),
               ((54, 0, .45), (57, .5, .45), (62, 1, 1.4), (60, 2.5, .45), (57, 3, .9))),
    "bajo": ((31, 38, 40, 38, 35), (40, 35, 38, 35, 31), (36, 43, 45, 43, 40), (38, 45, 47, 45, 42)),
    "contra": ((47, 50), (47, 52), (48, 52), (48, 54)),
    "cierre": (((60, 0, .45), (62, .5, .45), (64, 1, .9), (62, 2, .45), (60, 2.5, .45), (57, 3, .9), (55, 4, 3.2)),
               ((55, 0, 1.9), (54, 2, 1.9), (59, 4, 3.2)), ((52, 0, 1.9), (50, 2, 1.9), (50, 4, 3.2)), ((48, 0, 1.9), (45, 2, 1.9), (47, 4, 3.2))),
    "bajo-cierre": ((36, 0, .9), (43, 1, .9), (38, 2, .9), (45, 3, .9), (31, 4, 3.6)),
    "contra-cierre": ((52, .5, .4), (55, 1.5, .4), (48, 2.5, .4), (54, 3.5, .4)),
}
WORKS = {"B-1-chelo": CELLO_FIRST, "B-2-piano": PIANO_FIRST}
BASS_BEATS = ((0, .9), (1, .45), (1.5, .45), (2, .9), (3, .9))


def seconds(beats):
    return beats * 60 / BPM


def voice(number, count):
    return f"voz-{number}-de-{count}"


def tracks(count):
    """Las pistas que suman la mezcla de `count` voces."""
    return [*SHARED, *(voice(n, count) for n in range(1, count + 1))]


def starts(count):
    """Frase en la que entra cada voz."""
    return [sum(SHARE[count][:n]) for n in range(count)]


def score(spec):
    """{pista: [(nota, segundo, duración en segundos, pulso)]}, con las voces de los tres repartos."""
    def put(zero, beat, notes):
        return [(n, zero + seconds(beat + b), seconds(d), b) for n, b, d in notes]
    fall = spec["tropiezo"]
    out = {
        "pulso": [*put(START, 0, fall["pulso"]), *put(TURNS, -1, ((spec["bajo"][0][1], 0, .45), (spec["bajo"][0][4], .5, .45))),
                  *(n for i, line in enumerate(spec["bajo"]) for n in put(TURNS, i * PHRASE, [(p, b, d) for p, (b, d) in zip(line, BASS_BEATS)])),
                  *put(TURNS, CLOSE, spec["bajo-cierre"])],
        "contrapulso": [*put(START, 0, fall["contrapulso"]),
                        *(n for i, chord in enumerate(spec["contra"]) for n in put(TURNS, i * PHRASE, [(p, b, .4) for b in (.5, 1.5, 2.5, 3.5) for p in chord])),
                        *put(TURNS, CLOSE, spec["contra-cierre"])],
        "brasa": [(spec["brasa"], EMBER, 4.5, 0)],
    }
    for count, share in SHARE.items():
        for n, first in enumerate(starts(count)):
            mine = [note for i in range(first, first + share[n]) for note in put(TURNS, i * PHRASE, spec["frases"][i])]
            out[voice(n + 1, count)] = mine + put(TURNS, CLOSE, spec["cierre"][n])
    return out


def parts(spec, track):
    if track in PARTS:
        return [(track, *p) for p in PARTS[track]]
    instrument = spec["voces"][int(track.split("-")[1]) - 1]
    return [(track, instrument, 0, PAN[instrument])]


def times(spec, count):
    """Los tiempos que se entregan, sacados de las notas."""
    played = score(spec)
    voices = [played[voice(n, count)] for n in range(1, count + 1)]
    before = [n for track in ("pulso", "contrapulso") for n in played[track] if n[1] < EMBER]
    found = {"pulso": played["pulso"][0][1], "tropiezo": played["contrapulso"][0][1], "se-para": max(n[1] + n[2] for n in before), "nota-sola": played["brasa"][0][1],
             "vuelve-el-pulso": min(n[1] for n in played["pulso"] if n[1] > EMBER), **{f"voz-{n}": notes[0][1] for n, notes in enumerate(voices, 1)},
             "cierre": voices[0][-len(spec["cierre"][0])][1], "nota-final": voices[0][-1][1]}
    return {k: round(v, 3) for k, v in found.items()}


def check_music(spec):
    """Lo que pide el encargo y lo que ya descartó la persona, sobre las notas escritas."""
    played = score(spec)
    for track, notes in played.items():
        for note in notes:
            if note[1] < 0 or note[1] + note[2] > SECONDS - TAIL_S:
                raise ValueError(f"{track}: {note} suena fuera de la música o sobre el fundido")
        if track in SHARED:
            continue
        if max(n[0] for n in notes) > TOP:
            raise ValueError(f"{track}: demasiado agudo para esta obra (Q-76)")
        for a, b in zip(notes, notes[1:]):
            if a[1] + a[2] > b[1] + 1e-6:
                raise ValueError(f"{track}: {a} pisa la siguiente")
    for count in SHARE:
        close = TURNS + seconds(CLOSE) - 1e-6
        turns = [[n for n in played[voice(k, count)] if n[1] < close] for k in range(1, count + 1)]
        for k, (a, b) in enumerate(zip(turns, turns[1:]), 1):
            if not 0 <= b[0][1] - (a[-1][1] + a[-1][2]) < seconds(.5):
                raise ValueError(f"con {count} voces, la {k + 1} no entra justo cuando acaba la {k}")
        final = {n[0] % 12 for t in ("pulso", *(voice(k, count) for k in range(1, count + 1))) for n in played[t] if abs(n[1] - TURNS - seconds(LAST)) < 1e-6}
        root = spec["bajo-cierre"][-1][0]
        if not {root % 12, (root + 4) % 12} <= final:
            raise ValueError(f"con {count} voces, no acaba en mayor")
    return played


def perform(spec, track, notes, seed=sonido.SEED):
    """[(nota, fuerza, inicio, fin)], con las variaciones pequeñas de una mano."""
    rng, out = random.Random(f"{seed}-{track.split('-de-')[0]}"), []
    instrument = parts(spec, track)[0][1]
    middle, early = FORCE[track if track in SHARED else instrument], EARLY.get(instrument, 0)
    for pitch, at, length, beat in sorted(notes, key=lambda n: (n[1], n[0])):
        force = middle + rng.uniform(-4, 4) + (4 if beat == 0 else -3 if beat % 1 else 0)
        begin = max(at - early + max(-0.01, min(0.012, rng.gauss(0, 0.005))), 0)
        out.append((pitch, round(force), begin, max(at + length + 0.04, begin + 0.12)))
    return sonido.damped(out)


def problems(base):
    reach = {}
    for spec in WORKS.values():
        for track, notes in score(spec).items():
            for _, instrument, *_ in parts(spec, track):
                reach.setdefault(instrument, set()).update(n[0] for n in notes)
    with tribu.own_instruments():
        return sonido.missing(base, works=[], reach=reach)


# --- Dentro de la imagen ---------------------------------------------------------------------------------------------------------------------

def level(x, notes):
    """dB de lo que suena por encima de 200 Hz mientras tocan sus notas."""
    import numpy as np
    from scipy.signal import butter, sosfilt
    heard = sosfilt(butter(2, 200, "high", fs=RATE, output="sos"), x, axis=0)
    on = np.zeros(len(x), bool)
    for _, begin, length, _ in notes:
        on[round(begin * RATE):round((begin + length) * RATE)] = True
    return float(10 * np.log10(np.mean(heard[on] ** 2)))


def own_tmp():
    """Cada proceso, su carpeta temporal: `sonido.load` convierte siempre a un archivo con el mismo nombre."""
    os.environ["TMPDIR"] = tempfile.mkdtemp()


def measured(sample):
    path, root = sample
    return path, {**sonido.measure_sample(path, root, sonido.WIDTH), "width": sonido.WIDTH}


def takes(base):
    """[(archivo, nota)] de todas las tomas que se van a tocar."""
    found = set()
    for spec in WORKS.values():
        for track, notes in score(spec).items():
            for _, instrument, *_ in parts(spec, track):
                all_takes, kind = sonido.samples(base, instrument), sonido.INSTRUMENTS[instrument]
                found |= {(str(path), root) for n in notes for layer in range(len(kind["capas"])) for root, _, path in sonido.choose(all_takes, n[0], layer, kind["lejos"])}
    return sorted(found)


def gain(track, measured_db):
    """dB que ponen una pista a su nivel."""
    return LEVEL.get(track, 0) - measured_db


def inside(base, folder):
    """Toca cada pista por su lado, las pone a su nivel y las suma. Las tomas se miden antes, una vez cada una."""
    from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
    import numpy as np
    from scipy.io import wavfile
    base, folder = Path(base), Path(folder)
    hall, report = sonido.room(), {}
    with tribu.own_instruments(), ProcessPoolExecutor(4, initializer=own_tmp) as pool:
        facts = dict(pool.map(measured, takes(base), chunksize=8))

    def play(job):
        name, spec, track, notes = job
        used, loose = {}, {}
        mine = parts(spec, track)
        x = sonido.mix_parts(base, folder, f"{name}-{track}", mine, [perform(spec, track, notes)] * len(mine), hall, ROOM_DB, SECONDS, facts, used, loose, low=("pulso", "brasa"),
                             tail_s=TAIL_S, measure_width=sonido.WIDTH, pad=True)
        return x * 10 ** (gain(track, level(x, notes)) / 20), used, loose

    jobs = [(name, spec, track, notes) for name, spec in WORKS.items() for track, notes in score(spec).items()]
    with tribu.own_instruments(), ThreadPoolExecutor(4) as pool:
        done = dict(zip(((j[0], j[2]) for j in jobs), pool.map(play, jobs)))
    for name in WORKS:
        mine = {t: d for (n, t), d in done.items() if n == name}
        mixes = {count: sum(mine[t][0] for t in tracks(count)) for count in SHARE}
        scale = 0.5 / max(np.abs(m).max() for m in mixes.values())
        for track, (x, *_) in mine.items():
            wavfile.write(folder / f"{name}-{track}.f64.wav", RATE, x * scale)
        for count, mix in mixes.items():
            wavfile.write(folder / f"{name}-{count}-voces.f64.wav", RATE, mix * scale)
        whole = mixes[4]
        used = {}
        for _, u, _ in mine.values():
            for instrument, files in u.items():
                used.setdefault(instrument, set()).update(files)
        report[name] = {"bandas": sonido.shares(whole, RATE), "perdida_en_mono_db": round(float(10 * np.log10(np.mean(whole ** 2) / np.mean(whole.mean(1) ** 2))), 1),
                        "partes_sueltas": {k: {"bandas": v["bandas"], "pico_en": v["pico_en"]}      # su nivel se mide antes de `gain`: no vale
                                           for *_, loose in mine.values() for k, v in loose.items()}, "muestras_de_banco": {k: sorted(v) for k, v in used.items()}}
    doubtful = sorted(str(Path(p).relative_to(base / "bancos")) for p, f in facts.items() if f["dudosa"])
    (folder / "medidas.json").write_text(json.dumps({"dudosas": doubtful, "muestras": report}, ensure_ascii=False, indent=1))


# --- En el anfitrión -------------------------------------------------------------------------------------------------------------------------

def files():
    """Todo lo que escribe la orden, además de `fuentes.json` y `tiempos.json`."""
    return [f"{name}-{count}-voces.{kind}" for name in WORKS for count in SHARE for kind in ("wav", "mp3")] + [f"{name}-{t}.wav" for name, spec in WORKS.items() for t in score(spec)]


def check_sum(mix, stems, step=101, slack=8):
    """Las pistas suman la mezcla (se mira una muestra de cada `step`; `slack`, el redondeo a 24 bits)."""
    whole, *loose = (eco.read_pcm(p) for p in (mix, *stems))
    if {len(d) for d in (whole, *loose)} != {round(SECONDS * RATE) * 6}:
        raise SystemExit(f"{Path(mix).name}: no duran {SECONDS} s ella y sus pistas")
    for at in range(0, len(whole) - 2, 3 * step):
        a, b = (sum(int.from_bytes(d[at:at + 3], "little", signed=True) for d in group) for group in ([whole], loose))
        if abs(a - b) > slack:
            raise SystemExit(f"{Path(mix).name}: sus pistas no suman la mezcla en {at / 6 / RATE:.2f} s")


def make(base, out, redo=False):
    for spec in WORKS.values():
        check_music(spec)
    sonido.check_outside_repo(out)
    nothing = {"muestras": {}}
    bases.check_folder(out, nothing, redo, files())
    found = problems(base)
    if found:
        raise SystemExit("No se puede tocar; instálalo como dice motor/muestreado.md:\n- " + "\n- ".join(found))
    base, out = Path(base).resolve(), Path(out).resolve()
    (base / "trabajo").mkdir(exist_ok=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    with eco.temporary(base / "trabajo", "relevo-") as folder, eco.temporary(out.parent, ".nuevas-") as new:
        subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{base}:{base}:ro", "-v", f"{folder}:{folder}", "-v", f"{Path(__file__).resolve().parent}:/p:ro",
                        sonido.IMAGE, "python3", "-I", "/p/relevo.py", "dentro", "--base", str(base), "--trabajo", str(folder)], check=True)
        report = json.loads((folder / "medidas.json").read_text())
        # Una sola ganancia por obra, la de cuatro voces: las pistas sirven para los tres repartos. Se mide el pico de todos.
        levels = {}
        for name in WORKS:
            each = [sonido.loudness(folder / f"{name}-{count}-voces.f64.wav") for count in SHARE]
            levels[name] = {**each[0], "pico": max(m["pico"] for m in each)}
        target, gains = sonido.shared_gain(levels)
        card = {"que_es": "Candidatas de la base B, de 26 s, con las voces en pistas sueltas. Las cifras son hechos, no calidad.", "musica": "propia del taller",
                "licencia": "se puede publicar en redes y YouTube con el crédito", "creditos": arreglos.CREDIT,
                "bancos": {k: sonido.BANKS[k] for k in ("salamander", "vsco2", "vcsl")}, "semilla": sonido.SEED, "limitador": "no hay", "pulsos_por_minuto": BPM,
                "segundos": SECONDS, "objetivo_lufs": round(target, 1), "nivel_db": LEVEL, "dudosas": report["dudosas"], "muestras": {}}
        for name, spec in WORKS.items():
            for wav in (f for f in files() if f.startswith(f"{name}-") and f.endswith(".wav")):
                arreglos.ffmpeg("-i", folder / wav.replace(".wav", ".f64.wav"), "-af", f"volume={gains[name]:.3f}dB:precision=double", "-ar", RATE, "-c:a", "pcm_s24le", new / wav)
            card["muestras"][name] = {"que": spec["que"], "voces": spec["voces"], **report["muestras"][name], "repartos": {}}
            for count in SHARE:
                wav = new / f"{name}-{count}-voces.wav"
                check_sum(wav, [new / f"{name}-{t}.wav" for t in tracks(count)])
                final = sonido.loudness(wav)
                if final["pico"] > sonido.PEAK or count == 4 and abs(final["lufs"] - target) > 0.3:
                    raise SystemExit(f"{wav.name}: {final} fuera de {target:.1f} LUFS ±0,3 y {sonido.PEAK} dBTP")
                arreglos.ffmpeg("-i", wav, "-c:a", "libmp3lame", "-b:a", "320k", wav.with_suffix(".mp3"))
                card["muestras"][name]["repartos"][count] = {**final, "pistas": tracks(count), "sha256": hashlib.sha256(wav.read_bytes()).hexdigest()}
        (new / "tiempos.json").write_text(json.dumps({"segundos": SECONDS, "empieza_en_s": {f"{name}-{count}-voces": times(spec, count) for name, spec in WORKS.items()
                                                                                            for count in SHARE}}, ensure_ascii=False, indent=1) + "\n")
        (new / "fuentes.json").write_text(json.dumps(card, ensure_ascii=False, indent=1) + "\n")
        new.chmod(0o755)
        bases.check_folder(out, nothing, redo, files())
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
        inside(args.base, args.trabajo)
        return 0
    if args.orden == "comprobar":
        for spec in WORKS.values():
            check_music(spec)
        found = problems(args.base)
        print("\n".join(found) or "Está todo: la música y los bancos.")
        return 1 if found else 0
    if not args.salida:
        parser.error("hacer necesita --salida")
    card = make(args.base, args.salida, args.rehacer)
    print(json.dumps({n: {"repartos": {c: (r["lufs"], r["pico"]) for c, r in m["repartos"].items()}, "bandas": m["bandas"], "mono": m["perdida_en_mono_db"]}
                      for n, m in card["muestras"].items()}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
