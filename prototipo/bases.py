#!/usr/bin/env python3
"""La base A de P-b9n7r3 (GVMG-85), 26 s, con instrumentos grabados.

  python3 bases.py comprobar [--base <carpeta>]
  python3 bases.py hacer --obra A --salida <carpeta> [--base <carpeta>] [--rehacer]

Elige la persona tras la Escucha. Un golpe de metal, silencio a cero, una pregunta que vuelve tres veces igual, una torcida (una nota equivocada, afinada),
otro golpe con su silencio y la respuesta. La música es propia del taller; no hay limitador. `--salida` va fuera del repo y se sustituye entera.
Instrumentos y mezcla: `sonido.py`; plan: `docs/tasks/P-b9n7r3.md`. Los fragmentos y las candidatas de madera, descartadas por agudas, salen de `6448e04`.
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
BPM, SWING = 105, 0.06                  # la segunda corchea llega un poco tarde
STEMS = ("", "-musica", "-golpe")
METAL = "vcsl/Idiophones/Struck Idiophones"
HIT = ((f"{METAL}/Tubular Bells 1/chimes_D3_pp_rr3.wav", 0),)        # archivo, dB; un re, de la tonalidad
DAMP_S = 0.35                            # lo que tarda la mano en apagar el golpe

# (nota MIDI, pulso, duración). La pregunta sube y se queda en el aire; la torcida acaba en un sol sostenido, que no es de la tonalidad. El bajo se toma en
# serio esa nota equivocada y la usa para llegar a la respuesta. La melodía no pasa del sol
# sostenido de encima del do central, el de la nota torcida: más arriba suena a xilófono.
TOP = 68
QUESTION = ((62, 0, .45), (67, .5, .95), (66, 1.5, 2.4))
CROOKED = ((62, 0, .45), (67, .5, .95), (68, 1.5, 2.4))
ANSWER = ((62, 0, .5), (67, .5, .5), (66, 1, .5), (64, 1.5, .5), (62, 2, .5), (59, 2.5, .5), (60, 3, .5), (57, 3.5, .5), (55, 4, 1), (62, 5, .45), (67, 5.5, 2.6))
FORCE = {"canto": 80, "contesta": 62, "acordes": 52, "bajo": 74}


def at(beat, notes):
    return [(n, beat + b, d) for n, b, d in notes]


def chords(*played, length=.4):
    return [(n, b, length) for b, chord in played for n in chord]


def rings(notes):
    """Lo mismo en las tres preguntas iguales."""
    return [n for b in RINGS for n in at(b, notes)]


# En pulsos: 0 pregunta, las tres iguales (RINGS), la torcida, 24 respuesta. El final, con su última nota, se queda sonando.
RINGS = (8, 12, 16)
CROOKED_BEAT, LAST_BEAT = 20, 29.5
MELODY = [*at(0, QUESTION), *rings(QUESTION), *at(CROOKED_BEAT, CROOKED), *at(24, ANSWER)]
STEP_BASS, STEP_REPLY, STEP_CHORDS = ((43, 0, .9), (47, 2, .9), (50, 3, .8)), ((59, 2.5, .45), (57, 3, .9)), chords((1, (55, 59)), (2, (55, 59)), (3.5, (54, 60)))
CLEAN_BASS = [(45, 24, .9), (50, 25, .9), (47, 26, .9), (50, 27, .9), (43, 28, 4.1)]
CLEAN_REPLY = [(59, 24.5, .45), (57, 25, .45), (55, 25.5, .45), (54, 26, .45), (55, 26.5, .45), (52, 27, .45), (54, 27.5, .45), (50, 28, 4.1)]
CLEAN_CHORDS = [*chords((25, (54, 60))), *chords((LAST_BEAT, (55, 59)), length=2.6)]
WALKING = {
    "canto": MELODY,
    "contesta": [(55, 4.5, .45), (54, 5, .45), (55, 5.5, .45), (59, 6, 1.4), *rings(STEP_REPLY), *CLEAN_REPLY],
    "acordes": [*chords((7, (54, 60))), *rings(STEP_CHORDS), *chords((21, (55, 60))), *CLEAN_CHORDS],
    "bajo": [(43, 2, .9), (40, 4, .9), (43, 6, .9), (45, 7, .8), *rings(STEP_BASS), (48, CROOKED_BEAT, 1.4), (44, 22, 1.6), *CLEAN_BASS],
}
# Cada vez que se repite la pregunta se suma algo; la nota equivocada la arropan con un mi mayor que lleva a la respuesta como si fuera lo previsto.
GATHERING = {
    "canto": MELODY,
    "contesta": [*at(16, STEP_REPLY), *CLEAN_REPLY],
    "acordes": [*at(12, STEP_CHORDS), *at(16, STEP_CHORDS), *chords((22.5, (56, 59)), length=1.2), *CLEAN_CHORDS],
    "bajo": [(43, 4, .9), (50, 5.5, .45), (43, 6, 1.2), *rings(STEP_BASS), (40, 22.5, 1.3), *CLEAN_BASS],
}
# Cada obra: `entradas`, (pulso, segundo) en los que arranca la música; `golpes`, (segundo, hasta, dB frente a la música); `silencios`, tramos a cero para
# todo, sala incluida; `cola`, el fundido del final, sobre lo que ya se apaga. Los tiempos que se entregan salen de ahí (`times`).
WORKS = {
    "A": {
        "que_es": "Candidatas de la base A, de 26 s, con piano de cola: la persona descartó las de madera por agudas (Q-66). Las cifras son hechos, no calidad.",
        "segundos": 26.0, "cola": 0.4, "entradas": ((0, 4.0), (24, 20.9)), "golpes": ((0.1, 2.2, 0), (18.0, 19.2, -1)), "silencios": ((2.2, 4.0), (19.2, 20.9)),
        "muestras": {
            "A-4": {"que": "Piano de cola y contrabajo pellizcado: anda con paso ligero y las tres preguntas suenan iguales, también por debajo", "musica": WALKING,
                    "sala": -16, "partes": [("canto", "piano", 0, 0.0), ("contesta", "piano", -4, 0.05), ("acordes", "piano", -6, 0.05), ("bajo", "piano", -7, -0.05),
                                            ("bajo", "contrabajo pizz.", -2, 0.1)]},
            "A-5": {"que": "Piano de cola con arpa y contrabajo pellizcado: empieza casi solo, se suma algo en cada repetición y arropan muy serios la nota equivocada",
                    "musica": GATHERING, "sala": -16, "partes": [
                        ("canto", "piano", 0, 0.0), ("canto", "arpa", -8, -0.2), ("contesta", "piano", -4, 0.05), ("acordes", "arpa", -4, -0.3), ("bajo", "arpa", -5, 0.1),
                        ("bajo", "contrabajo pizz.", -2, 0.1)]}}},
}


def clock(beat, entries):
    """Pulso -> segundo de la obra, según la última entrada de la música."""
    first, second = max((e for e in entries if e[0] <= beat), default=entries[0])
    return second + (beat - first + (SWING if abs(beat % 1 - .5) < 1e-6 else 0)) * 60 / BPM


def times(work):
    """Los tiempos que se entregan, sacados de lo que arma el audio: golpes, silencios, entradas y los pulsos de la música."""
    entries, (hit, short_hit), (quiet, quiet_again) = work["entradas"], work["golpes"], work["silencios"]
    rings_s = {f"igual-{n}": clock(beat, entries) for n, beat in enumerate(RINGS, 1)}
    found = {"golpe": hit[0], "silencio": quiet[0], "pregunta": entries[0][1], **rings_s, "torcida": clock(CROOKED_BEAT, entries),
             "golpe-corto": short_hit[0], "silencio-2": quiet_again[0], "respuesta": entries[1][1], "nota-final": clock(LAST_BEAT, entries)}
    return {k: round(v, 3) for k, v in found.items()}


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
    if max(n[0] for n in score["canto"]) > TOP:
        raise ValueError("canto: demasiado agudo, la persona lo descartó (Q-66)")
    line = sorted(score["canto"], key=lambda n: n[1])
    for a, b in zip(line, line[1:]):
        if a[1] + a[2] > b[1] + 1e-6:
            raise ValueError(f"canto: {a} pisa la siguiente")


def perform(score, work, seed=sonido.SEED):
    """{voz: [(nota, fuerza, inicio, fin)]} en segundos, con las variaciones pequeñas de una mano."""
    played, entries = {}, work["entradas"]
    for voice, notes in score.items():
        rng, out = random.Random(f"{seed}-{voice}"), []
        for pitch, beat, length in sorted(notes, key=lambda n: (n[1], n[0])):
            force = FORCE[voice] + rng.uniform(-3, 3) + (4 if beat % 4 == 0 else -3 if beat % 1 else 0)
            begin = clock(beat, entries) + 0.01 + max(-0.008, min(0.008, rng.gauss(0, 0.004)))
            out.append((pitch, round(min(max(force, 25), 110)), begin, max(clock(beat, entries) + length * 60 / BPM + 0.05, begin + 0.12)))
        played[voice] = sonido.damped(out)
    return played


def problems(base):
    """Lo que falta para poder tocar, en frases."""
    reach = {}
    for work in WORKS.values():
        for spec in work["muestras"].values():
            for voice, instrument, *_ in spec["partes"]:
                reach.setdefault(instrument, set()).update(n[0] for n in spec["musica"][voice])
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
                                      tail_s=work["cola"], measure_width=sonido.WIDTH, pad=True), work)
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

def check_folder(out, work, redo=False, extra=()):
    """`extra`: otros archivos que también son de la orden (los usa `taller.py`)."""
    out, names = Path(out), work["muestras"]
    ours = {"fuentes.json", "tiempos.json"} | {f"{n}.mp3" for n in names} | {f"{n}{s}.wav" for n in names for s in STEMS} | set(extra)
    if out.exists() and not out.is_dir():
        raise SystemExit(f"{out} no es una carpeta: elige otra en --salida")
    there = {p.name for p in out.iterdir()} if out.is_dir() else set()
    if there - ours:
        raise SystemExit(f"en {out} hay cosas que no son de esta orden ({', '.join(sorted(there - ours))}): elige otra carpeta en --salida")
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
        card = {"que_es": work["que_es"], "musica": "propia del taller", "licencia": "se puede publicar en redes y YouTube con el crédito",
                "creditos": arreglos.CREDIT, "bancos": {k: sonido.BANKS[k] for k in ("salamander", "vsco2", "vcsl")}, "golpe": [p for p, _ in HIT],
                "semilla": sonido.SEED,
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
