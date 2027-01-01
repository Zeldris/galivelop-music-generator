#!/usr/bin/env python3
"""Base rítmica de dos instrumentos para la apertura de Tarkor (GVMG-94): el primer paso después de la Escucha del 2027-01-01 (Q-107). No es una pieza.

  python3 base_tribu.py hacer --salida <carpeta fuera del repo> [--rehacer]

Deja dos vídeos, uno por base, y `pistas/`. En cada uno suena primero el tambor grande solo y luego entra el segundo instrumento, y nada más.
Lo que se comprueba, para que no vuelva a ser un batido: solo dos instrumentos, los dos sobre la misma frase de dos compases que se repite,
y cada golpe, medido en el audio, cae en su pulso. Si el ritmo gusta lo dice la persona.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))     # dentro de la imagen se corre con -I
import apertura  # noqa: E402
import arreglos  # noqa: E402
import defectos  # noqa: E402
import eco  # noqa: E402
import orquesta  # noqa: E402
import procedencia  # noqa: E402
import sonido  # noqa: E402
import sonidos_tribu as tribe  # noqa: E402
import tribu  # noqa: E402

RATE = sonido.RATE
STEP = 0.25                                                  # una letra, un cuarto de pulso
PHRASE = 8                                                   # pulsos de la frase: dos compases, pregunta y respuesta
ALONE, TOTAL = 1, 3                                          # frases del tambor solo, y todas
SECONDS = 15.5                                               # la pieza dura 36,6 s, y una muestra, como mucho la mitad
LATE_MS = 12                                                 # un golpe a menos de esto de su pulso se oye en su sitio (criterio propio)
FORCE = {"X": 0, "x": -4, "o": -8}
VOICES = {"maza": ("maza", "bombo"), "grave": ("madera grave",), "aguda": ("madera aguda",), "mano": ("mano",)}

# Base: los dos instrumentos, cada uno (rótulo, dB, posición, {voz: frase}, {voz: la frase que cierra}).
BASES = {
    "1-tambor-y-maderas": (       # se reparten un solo ritmo: donde calla el tambor contesta la madera
        ("tambor grande", 0, 0,
         {"maza": "X.....X.....X..." "X.....X.....X..."}, {"maza": "X.....X.....X..." "X.....X...X.X.X."}),
        ("maderas", -4, .15,
         {"grave": "....X.....x....." "....X.....x.....", "aguda": "........X.....x." "........X.....xx"},
         {"grave": "....X.....x....." "....X.....x.....", "aguda": "........X.....x." "........X......."})),
    "2-tambor-y-manos": (         # galope de guerra: las manos corren sin parar y el tambor marca el paso
        ("tambor grande", 0, 0,
         {"maza": "X.......X.x....." "X.......X.x.X..."}, {"maza": "X.......X.x....." "X.......X...X.X."}),
        ("tambor a mano", -3, .1,
         {"mano": "X.oox.ooX.oox.oo" "X.oox.ooX.oox.oo"}, {"mano": "X.oox.ooX.oox.oo" "X.oox.ooX.ooX.X."})),
}


def second(beat):
    return tribe.second(beat)


def end():
    return PHRASE * TOTAL


def hits_of(name):
    """{rótulo: [(sonido, pulso, dB, posición)]} con el golpe final, los dos a la vez."""
    out = {}
    for i, (label, _, pan, phrase, closing) in enumerate(BASES[name]):
        mine = []
        for turn in range(ALONE * i, TOTAL):
            for voice, steps in (closing if turn == TOTAL - 1 else phrase).items():
                mine += [(what, turn * PHRASE + at * STEP, FORCE[c], pan) for at, c in enumerate(steps) if c != "." for what in VOICES[voice]]
        first = next(iter(phrase))
        out[label] = sorted(mine + [(what, end(), 0, pan) for what in VOICES[first]], key=lambda hit: hit[1])
    return out


def check_score():
    for name, sounds in BASES.items():
        if len(sounds) != 2:
            raise ValueError(f"{name}: una base lleva dos instrumentos y tiene {len(sounds)}")
        for label, _, _, phrase, closing in sounds:
            for steps in (*phrase.values(), *closing.values()):
                if len(steps) * STEP != PHRASE or set(steps) - {*FORCE, "."}:
                    raise ValueError(f"{name}, {label}: la frase «{steps}» no mide {PHRASE} pulsos o lleva una letra que no es de la partitura")
        strong = {beat for _, beat, db, _ in hits_of(name)[sounds[0][0]] if db == 0}
        if any(beat not in strong for beat in range(0, end() + 1, 4)):
            raise ValueError(f"{name}: el tambor grande no abre fuerte todos los compases")
        if tribe.has_motif([hit for hits in hits_of(name).values() for hit in hits]):
            raise ValueError(f"{name}: suenan los tres golpes del motivo reservado (Q-54)")


def labels_of(name):
    first, other = (sound[0] for sound in BASES[name])
    joins = second(PHRASE * ALONE)
    return [(0.0, joins, first), (joins, SECONDS, f"{first} + {other}")]


# --- Dentro de la imagen --------------------------------------------------------------------------------------------------------------------------

def lateness(x, hits):
    """[(pulso, ms)] de cada golpe fuerte: cuánto después (o antes, en negativo) de su pulso sube el sonido a la mitad de su fuerza."""
    import numpy as np
    wide = round(0.005 * RATE)
    power = np.sqrt(np.convolve(x.mean(1) ** 2, np.ones(wide) / wide, "same"))
    out = []
    for beat in sorted({beat for _, beat, db, _ in hits if db > FORCE["o"]}):
        start = max(0, round((second(beat) - 0.04) * RATE))
        around = power[start:round((second(beat) + 0.1) * RATE)]
        top = int(around.argmax())
        below = np.flatnonzero(around[:top + 1] < around[top] / 2)
        out.append((beat, round(((start + (int(below[-1]) + 1 if len(below) else 0)) / RATE - second(beat)) * 1000, 1)))
    return out


def mix(name, folder, base):
    """(mezcla, {rótulo: suelto}, medidas): sin limitador ni compresor; solo ganancias."""
    import numpy as np
    hall, frames, alone, report = orquesta.rooms()["grande"], round(SECONDS * RATE), {}, {"sonidos": {}}
    for i, (label, weight, *_) in enumerate(BASES[name]):
        used, hits = set(), hits_of(name)[label]
        x = tribe.stem(folder, base, None, hits, hall, used)[:frames]
        late = lateness(x, hits)
        off = [f"{beat:g} ({ms} ms)" for beat, ms in late if abs(ms) > LATE_MS]
        if off:
            raise SystemExit(f"{name}, {label}: golpes fuera de su pulso: {', '.join(off)}")
        level = apertura.level(apertura.powers(apertura.weighted(x)), (second(PHRASE * ALONE * i), second(end())))
        alone[label] = x * 10 ** ((tribe.LUFS + weight - level) / 20)
        report["sonidos"][label] = {"entra_en_s": round(second(PHRASE * ALONE * i), 2), "muestras": sorted(used), "golpes_medidos": len(late),
                                    "peor_desfase_ms": max((ms for _, ms in late), key=abs)}
    fade = (SECONDS - 1.0, SECONDS)
    alone = {label: eco.faded(x, fade) for label, x in alone.items()}
    whole = np.sum(list(alone.values()), axis=0)
    gain = min(tribe.LUFS - apertura.integrated(apertura.powers(apertura.weighted(whole))), tribe.PEAK - apertura.true_peak(whole))
    gain = 10 ** (gain / 20)
    body = whole[round(second(PHRASE * ALONE) * RATE):round(second(end()) * RATE)]
    report["bandas"] = sonido.shares(body, RATE)
    return whole * gain, {label: x * gain for label, x in alone.items()}, report


def inside(base, folder):
    from scipy.io import wavfile
    folder, reports = Path(folder), {}
    for name in BASES:
        whole, alone, reports[name] = mix(name, folder, base)
        tracks = {name: whole, **{f"{name}-suelto-{i}": x for i, x in enumerate(alone.values(), 1)}}
        for track, x in tracks.items():
            wavfile.write(folder / f"{track}.f64.wav", RATE, x)
        reports[name]["pistas"] = list(tracks)
    (folder / "medidas.json").write_text(json.dumps(reports, ensure_ascii=False))


# --- En el anfitrión ------------------------------------------------------------------------------------------------------------------------------

def check_folder(out, redo=False):
    sonido.check_outside_repo(out)
    out = Path(out).resolve()
    ours = {"pistas", *(f"{name}.mp4" for name in BASES)}
    if out.exists() and (not out.is_dir() or {p.name for p in out.iterdir()} - ours):
        raise SystemExit(f"en {out} hay cosas que no son de base_tribu.py: elige otra carpeta")
    if out.exists() and any(out.iterdir()) and not redo:
        raise SystemExit(f"en {out} ya hay una prueba: para sustituirla, --rehacer")


def make(out, base=sonido.BASE, redo=False):
    check_score()
    check_folder(out, redo)
    out, base, catalogue = Path(out).resolve(), Path(base).resolve(), procedencia.load()
    out.parent.mkdir(parents=True, exist_ok=True)
    with eco.temporary(base / "trabajo", "base-") as work, eco.temporary(out.parent, ".nueva-") as new:
        subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{base}:{base}:ro", "-v", f"{work}:{work}", "-v", f"{Path(__file__).resolve().parent}:/p:ro",
                        sonido.IMAGE, "python3", "-I", "/p/base_tribu.py", "dentro", "--base", str(base), "--trabajo", str(work)], check=True)
        reports, pieces, tracks = json.loads((work / "medidas.json").read_text()), {}, new / "pistas"
        tracks.mkdir()
        for name, report in reports.items():
            used = {s for sound in report["sonidos"].values() for s in sound["muestras"]}
            for track in report.pop("pistas"):
                wav = tracks / f"{track}.wav"
                arreglos.ffmpeg("-i", work / f"{track}.f64.wav", "-ar", RATE, "-c:a", "pcm_s24le", wav)
                pieces[track] = {"sha256": procedencia.file_hash(wav), "fuentes": tribe.sources_of(used, catalogue), "composicion": procedencia.OWN}
            wav, mp4 = tracks / f"{name}.wav", new / f"{name}.mp4"
            tribe.picture(name, wav, work, mp4, labels_of(name), SECONDS)
            found, _ = defectos.defect_problems(wav, {"silencios": [], "final": "cola"}, eco.read_pcm(wav), None)
            report.update(mezcla=sonido.loudness(wav), mp4=sonido.loudness(mp4), defectos=found)
            if max(report["mezcla"]["pico"], report["mp4"]["pico"]) > apertura.MIX_PEAK:
                raise SystemExit(f"{name}: {report['mezcla']} y en el mp4 {report['mp4']}; el pico, como mucho {apertura.MIX_PEAK} dBTP")
        ids = {s for piece in pieces.values() for s in piece["fuentes"]}
        card = {"piezas": pieces, "creditos": procedencia.credits(ids, catalogue),
                "licencias": {s: {k: catalogue["fuentes"][s][k] for k in ("nombre", "autor", "licencia", "url")} for s in sorted(ids)}}
        problems, _ = procedencia.delivery_problems(card, catalogue)
        if problems:
            raise SystemExit("procedencia:\n- " + "\n- ".join(problems))
        for file, data in (("medidas.json", reports), ("fuentes.json", card)):
            (tracks / file).write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
        new.chmod(0o755)
        check_folder(out, redo)
        tribu.swap(new, out)
    return reports


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("orden", choices=("hacer", "dentro"))
    parser.add_argument("--base", default=str(sonido.BASE))
    parser.add_argument("--salida")
    parser.add_argument("--trabajo")
    parser.add_argument("--rehacer", action="store_true", help="sustituye lo que ya haya en --salida")
    args = parser.parse_args(argv)
    if args.orden == "dentro":
        inside(args.base, args.trabajo)
        return 0
    if not args.salida:
        parser.error("hacer necesita --salida")
    for name, report in make(args.salida, args.base, args.rehacer).items():
        print(name, json.dumps({k: v for k, v in report.items() if k != "sonidos"}, ensure_ascii=False))
        for label, sound in report["sonidos"].items():
            print(f"  {sound['entra_en_s']:5.2f} s  {sound['golpes_medidos']} golpes, el peor a {sound['peor_desfase_ms']} ms de su pulso  {label}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
