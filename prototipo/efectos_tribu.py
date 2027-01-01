#!/usr/bin/env python3
"""La capa de efectos de la apertura de Tarkor (P-hfva98, GVMG-94): viento, grito y eco sobre las cuatro capas que eligió la persona. No es una pieza.

  python3 efectos_tribu.py hacer --salida <carpeta fuera del repo> [--rehacer]

Deja dos vídeos del 29,2 al 49,5 de la apertura y `pistas/` (cada mezcla, la música, el viento y el grito con su eco; `medidas.json` y `fuentes.json`). Cambian en
lo que queda de música bajo el grito: tambor y maderas que siguen, lejos, o solo el coro tenido. Hasta el golpe final, y en el viento y el grito, son iguales, con
la misma ganancia. Los segundos de este módulo son los del vídeo de 176,0 s. Se comprueban lo que dura, los golpes en su pulso y las rodillas en el 43,18, que la
calma sea solo viento, quién va delante en cada tramo, que la música no se corte, que el eco se oiga, que el viento no silbe y el pico. El plan, en
`docs/tasks/P-hfva98.md`, «Capa de efectos». Si vale lo dice la persona.
"""
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))     # dentro de la imagen se corre con -I
import apertura  # noqa: E402
import arreglos  # noqa: E402
import base_tribu as base  # noqa: E402
import coro_tribu as coro  # noqa: E402
import cuerno_tribu as horn  # noqa: E402
import defectos  # noqa: E402
import eco  # noqa: E402
import eco_grito  # noqa: E402
import gorhorn  # noqa: E402
import orquesta  # noqa: E402
import procedencia  # noqa: E402
import sonido  # noqa: E402
import sonidos_tribu as tribe  # noqa: E402
import tonos  # noqa: E402
import tormenta  # noqa: E402
import tribu  # noqa: E402

RATE = sonido.RATE
START, END, WHOLE = 29.2, 49.5, 40.6                         # la muestra, en segundos del vídeo, y lo que dura la apertura
SECONDS = round(END - START, 3)
FRAMES = round(SECONDS * RATE)
KNEES = 43.18                                                # aquí cae el golpe final
SHIFT = KNEES - START - base.second(base.end())              # lo que hay que sumar al reloj de la base para llegar al de la muestra
MUSIC_FRAMES = FRAMES - round(SHIFT * RATE)
FIRST = 4                                                    # el pulso en que entra la música: el segundo compás
MUSIC_IN = KNEES - (base.end() - FIRST) * tribe.BEAT
CHOIR = "2-coro-de-hombres"
SCREAM_AT, SCREAM_END = eco_grito.START, 45.45
ECHO = "2-lejania"

# Rótulo final de cada versión.
VERSIONS = {"1-tambor-lejano": "tambor lejano", "2-solo-el-coro": "solo el coro"}
GOES_ON = "1-tambor-lejano"                                  # la que sigue con tambor y maderas; en la otra se queda el coro
HOLD_LAST = 36.0                                             # el pulso en que se apagaría el coro tenido, ya fuera de la muestra
HOLD = ((25.5,), (28.0,), (29.25,), (30.75,), (26.5,), (32.5,))        # lo que respira cada cantante del coro tenido tras el golpe, en el orden de `coro.SINGERS`

# La ganancia de toda la música: (segundo del vídeo, dB). Nunca llega a cero: la música no se corta.
LOW_DB, DUCK_DB = -9.0, -15.0
MUSIC_CURVE = ((START, LOW_DB), (MUSIC_IN, LOW_DB), (35.0, 0.0), (43.7, 0.0), (44.0, DUCK_DB), (END, DUCK_DB))
OUT_FROM = 49.2                                              # desde aquí se va la muestra entera; ahí vuelve la voz
SCREAM_OVER = 3.0                                            # LU de los 400 ms más fuertes del grito sobre la música entera

# El viento: capas lejanas de `tormenta.py` con su propio tramo, el reparto de bandas y su curva de fuerza en (segundo del vídeo, dB sobre la calma).
# De cada capa, otro segundo de la grabación: los de la tormenta dejan en estos 20,3 s un tono que se desliza.
WIND_BEDS = {name: {**tormenta.BEDS[name], "desde": at, "entra": 0.0, "acaba": SECONDS} for name, at in (("lejos-1", 4.5), ("lejos-2", 158.3), ("lejos-doble", 50.4))}
TILT = {"grave": 0.0, "cuerpo": -6.0, "alta": -12.0}         # suave: lo agudo, muy por debajo
WIND_CURVE = ((START, 0.0), (32.2, 0.0), (34.6, 4.0), (35.0, -9.0), (41.7, -9.0), (43.0, -3.0), (44.0, -11.0), (49.0, -11.0), (END, -9.0))
WIND_LUFS = -28.0                                            # la calma, en la mezcla acabada

CALM, CALM_LUFS = (START, 32.2), (-32.0, -24.0)              # solo viento, y que se oiga
BEHIND, BEHIND_LU = (35.0, 41.5), 12.0                       # el viento, al menos esto por debajo de la música
SCREAM_LU = 10.0                                             # los 400 ms más fuertes del grito, sobre la música que tienen debajo
UNCUT = (33.0, 49.2)                                         # la música, nunca por debajo de `tribe.NEVER_BELOW`
HEARD, HEARD_LU = (45.6, 47.0), 3.0                          # el eco: la música, como mucho esto por encima
KINDS = ("mezcla", "musica", "viento", "grito-y-eco")


def local(second):
    """El segundo de la muestra que corresponde a ese segundo del vídeo."""
    return second - START


def hits_of(name):
    """{rótulo: [(sonido, pulso, dB, posición)]} de la base elegida desde el pulso 0 hasta el golpe final; en `GOES_ON`, además la frase normal después."""
    chosen = base.hits_of(horn.BASE, 0)
    if name != GOES_ON:
        return chosen
    out = {}
    for label, _, pan, phrase, _ in base.BASES[horn.BASE]:
        more = []
        for turn in range(base.TOTAL, base.TOTAL + 3):
            for voice, steps in phrase.items():
                for at, c in enumerate(steps):
                    beat = turn * base.PHRASE + at * base.STEP
                    if c != "." and beat > base.end() and base.second(beat) + 0.1 <= MUSIC_FRAMES / RATE:
                        more += [(what, beat, base.FORCE[c], pan) for what in base.VOICES[voice]]
        out[label] = chosen[label] + sorted(more, key=lambda hit: hit[1])
    return out


def check_score():
    base.check_score(0)
    horn.check_line()
    coro.check_score()
    if len(HOLD) != len(coro.SINGERS) or len({b for more in HOLD for b in more}) != sum(map(len, HOLD)):
        raise ValueError("el coro tenido: cada cantante, sus respiraciones, y ninguna a la vez que otra")
    for (*_, breath, _, _, strikes), more in zip(coro.SINGERS, HOLD):
        if not more or not base.end() + 1 <= min(more) <= max(more) < HOLD_LAST:
            raise ValueError(f"el coro tenido respira entre el golpe final y el pulso {HOLD_LAST:g}, no en {more}")
        for span in coro.spans(breath, strikes, more, HOLD_LAST):
            if coro.length(span) <= span[2] + span[3]:
                raise ValueError(f"el coro tenido: el trozo del pulso {span[0]:g} al {span[1]:g} no da ni para subir y caer")
    silent, at = coro.most_silent(HOLD)
    if silent > len(coro.SINGERS) // 2:
        raise ValueError(f"el coro tenido se vacía: {silent} de {len(coro.SINGERS)} callan a la vez en el segundo {at:.2f} de la base")
    if min(db for _, db in MUSIC_CURVE) == -math.inf or abs(MUSIC_IN - (START + SHIFT + base.second(FIRST))) > 1e-6:
        raise ValueError("la música no entra en su pulso o su curva la apaga del todo")


def labels_of(name):
    """[(desde, hasta, rótulo)] en segundos de la muestra: lo que va entrando."""
    horn_in, choir_in = (START + SHIFT + s for s in (horn.enters(coro.LINE), base.second(coro.ENTRY)))
    marks = ((START, "solo viento"), (MUSIC_IN, "+ tambor y maderas"), (horn_in, "+ cuerno"), (choir_in, "+ coro de hombres"),
             (41.7, "cae de rodillas (falta el dibujo)"), (SCREAM_AT, f"grito y eco · {VERSIONS[name]}"), (END, ""))
    return [(local(a), local(b), text) for (a, text), (b, _) in zip(marks, marks[1:])]


def check_landing(ms):
    """El golpe final, medido `ms` después de su pulso, cae en las rodillas. Devuelve el segundo del vídeo."""
    at = START + SHIFT + base.second(base.end()) + (math.inf if ms is None else ms / 1000)
    if not abs(at - KNEES) <= base.LATE_MS / 1000 + 1e-9:
        raise SystemExit(f"el golpe final, el pulso {base.end()}, cae en el {at:.3f} s y las rodillas son el {KNEES}: como mucho {base.LATE_MS} ms")
    return round(at, 3)


# --- Dentro de la imagen --------------------------------------------------------------------------------------------------------------------------

def span_of(a, b):
    return slice(round(local(a) * RATE), round(local(b) * RATE))


def lufs(x, a, b):
    """LUFS de `x` entre dos segundos del vídeo."""
    return apertura.level(apertura.powers(apertura.weighted(x)), (local(a), local(b)))


def loudest(x, a, b, wide=0.4):
    """(LUFS, segundo del vídeo) de la ventana más fuerte de `wide` s de `x` que empieza y acaba entre esos segundos."""
    import numpy as np
    power = apertura.powers(apertura.weighted(x))[round(local(a) * 100):round(local(b) * 100)]
    mean = np.convolve(power, np.ones(round(wide * 100)) / round(wide * 100), "valid")
    at = int(mean.argmax())
    return -0.691 + 10 * float(np.log10(max(mean[at], 1e-12))), a + at / 100


def placed(x, at):
    """`x` en la muestra entera, desde el segundo `at` de ella; lo que sobra se pierde."""
    import numpy as np
    out, start = np.zeros((FRAMES, 2)), round(at * RATE)
    part = x[:FRAMES - start]
    out[start:start + len(part)] = part
    return out


def music_gain():
    """La ganancia de la música, muestra a muestra."""
    return tribe.curve([(local(at), db) for at, db in MUSIC_CURVE], FRAMES)[:, None]


def going_out():
    """La salida de la muestra entera, desde `OUT_FROM`."""
    import numpy as np
    t = np.arange(FRAMES) / RATE
    return (np.cos(np.pi / 2 * np.clip((t - local(OUT_FROM)) / (END - OUT_FROM), 0, 1)) ** 2)[:, None]


def woods(name, label, folder, banks, gain, used):
    """(suelto, golpes) de tambor o maderas desde el pulso `FIRST`, en el reloj de la base: todos sus golpes menos los del primer compás, así las tomas son las elegidas."""
    hall = orquesta.rooms()["grande"]
    hits = hits_of(name)[label]
    full, before = (tribe.stem(folder, banks, None, part, hall, used)[:MUSIC_FRAMES] for part in (hits, [h for h in hits if h[1] < FIRST]))
    x, heard = (full - before) * gain, [h for h in hits if h[1] >= FIRST]
    late = base.lateness(x, heard)
    bad = [f"{beat:g} ({ms} ms)" for beat, ms in late if ms is None or abs(ms) > base.LATE_MS]
    if bad:
        raise SystemExit(f"{name}, {label}: golpes fuera de su pulso: {', '.join(bad)}")
    return x, late


def musics(folder, banks):
    """({versión: música con su curva, en la muestra}, {versión: medidas}): las cuatro capas con las ganancias de la mezcla elegida."""
    import numpy as np
    gains, used = {}, set()
    _, _, chosen = coro.mix(CHOIR, folder, banks, gains=gains)
    taken = {s for sound in chosen["sonidos"].values() for s in sound["muestras"]}
    recording = sonido.load(Path(folder) / f"{horn.HORN}.wav")[1].mean(1)
    horn_x = horn.horn(coro.LINE, recording, MUSIC_FRAMES)[0] * gains[horn.LABEL]
    out, reports = {}, {}
    for name in VERSIONS:
        layers, late = [horn_x], {}
        for label, *_ in base.BASES[horn.BASE]:
            x, late[label] = woods(name, label, folder, banks, gains[label], used)
            layers.append(x)
        sung, facts = coro.choir(CHOIR, folder, MUSIC_FRAMES, None if name == GOES_ON else (HOLD, HOLD_LAST))
        layers.append(sung * gains[coro.LABEL])
        landed = check_landing(dict(late[base.BASES[horn.BASE][0][0]])[base.end()])
        out[name] = placed(np.sum(layers, axis=0), SHIFT) * music_gain()
        reports[name] = {"golpe_final_en_s": landed, "peor_desfase_ms": max((ms for found in late.values() for _, ms in found), key=abs),
                         "coro": facts, "muestras": sorted(taken | used)}
    return out, reports


def wind_of(cut):
    """El viento de la muestra, sin nivelar; `cut(capa)` da cada recorte de la grabación."""
    import numpy as np
    bands = {part: np.zeros((FRAMES, 2)) for part in tormenta.PARTS}
    for name, spec in WIND_BEDS.items():
        raw = cut(name)
        rough = tormenta.flatness(raw)
        if rough > tormenta.FLATNESS:
            raise SystemExit(f"viento, {name}: suena a roce (planitud {rough:.2f}; como mucho {tormenta.FLATNESS})")
        for part, x in tormenta.bed(name, raw, spec).items():
            bands[part][:len(x)] += x
    curve = tribe.curve([(local(at), db) for at, db in WIND_CURVE], FRAMES)[:, None]
    return gorhorn.faded(sum(bands[part] * 10 ** (TILT[part] / 20) for part in bands) * curve, tormenta.IN_S, tormenta.IN_S)


def scream_of(mono, music):
    """(grito seco, su eco) en la muestra, desde el 44,0: `eco_grito` tal cual, con el nivel puesto sobre la música entera."""
    dry = placed(eco_grito.placed(mono), local(SCREAM_AT))
    gain = 10 ** ((lufs(music, 35.0, 43.7) + SCREAM_OVER - loudest(dry, SCREAM_AT, SCREAM_END)[0]) / 20)
    dry, hits, room = eco_grito.render(mono * gain, ECHO)
    return placed(dry, local(SCREAM_AT)), placed(sum(hits) + room, local(SCREAM_AT))


def own_gain(whole):
    """dB hasta `tribe.LUFS`, sin pasar del pico: solo ganancia."""
    return float(min(tribe.LUFS - apertura.integrated(apertura.powers(apertura.weighted(whole))), tribe.PEAK - apertura.true_peak(whole)))


def measure(name, music, wind, dry, echo):
    """Las medidas de una versión ya a su nivel; para si no cumple el plan."""
    import numpy as np
    report, whole = {}, music + wind + dry + echo
    calm = span_of(*CALM)
    rest = float(np.abs((music + dry + echo)[calm]).max())
    report["calma_lufs"] = round(lufs(whole, *CALM), 1)
    if rest > 1e-6:
        raise SystemExit(f"{name}: entre {CALM[0]} y {CALM[1]} s solo suena el viento, y hay algo más (pico {20 * math.log10(rest):.0f} dBFS)")
    if not CALM_LUFS[0] <= report["calma_lufs"] <= CALM_LUFS[1]:
        raise SystemExit(f"{name}: el viento de la calma queda a {report['calma_lufs']} LUFS y va entre {CALM_LUFS[0]} y {CALM_LUFS[1]}")
    report["viento_bajo_la_musica_lu"] = round(lufs(music, *BEHIND) - lufs(wind, *BEHIND), 1)
    if report["viento_bajo_la_musica_lu"] < BEHIND_LU:
        raise SystemExit(f"{name}: entre {BEHIND[0]} y {BEHIND[1]} s el viento queda a {report['viento_bajo_la_musica_lu']} LU de la música y hacen falta {BEHIND_LU:g}")
    top, at = loudest(dry, SCREAM_AT, SCREAM_END)
    report["grito_sobre_la_musica_lu"], report["grito_mas_fuerte_en_s"] = round(top - lufs(music, at, at + 0.4), 1), round(at, 2)
    if report["grito_sobre_la_musica_lu"] < SCREAM_LU:
        raise SystemExit(f"{name}: el grito queda {report['grito_sobre_la_musica_lu']} LU sobre la música en el {at:.2f} s y hacen falta {SCREAM_LU:g}")
    dip, when = tribe.quietest(apertura.powers(apertura.weighted(music)), local(UNCUT[0]), local(UNCUT[1]))
    report["musica_mas_callada"] = {"lufs_en_0,3_s": dip, "en_s": round(START + when, 2)}
    if dip < tribe.NEVER_BELOW:
        raise SystemExit(f"{name}: la música se corta en el {START + when:.2f} s ({dip} LUFS; el suelo, {tribe.NEVER_BELOW:g})")
    report["musica_sobre_el_eco_lu"] = round(lufs(music, *HEARD) - lufs(echo, *HEARD), 1)
    if report["musica_sobre_el_eco_lu"] > HEARD_LU:
        raise SystemExit(f"{name}: la música tapa el eco: {report['musica_sobre_el_eco_lu']} LU por encima entre {HEARD[0]} y {HEARD[1]} s, y como mucho {HEARD_LU:g}")
    tones = tonos.find(wind.mean(1), RATE)
    report["tonos_que_se_deslizan_en_el_viento"] = sum(t["desliza"] for t in tones)
    if report["tonos_que_se_deslizan_en_el_viento"]:
        raise SystemExit(f"{name}: el viento silba:\n- " + "\n- ".join(tonos.line(t) for t in tones if t["desliza"]))
    report["lufs_por_tramos"] = {f"{a}-{b}": {k: round(lufs(x, a, b), 1) for k, x in (("mezcla", whole), ("musica", music), ("viento", wind), ("grito_y_eco", dry + echo))}
                                 for a, b in ((START, 32.2), (32.2, 35.0), (35.0, 41.7), (41.7, 44.0), (44.0, SCREAM_END), HEARD, (47.0, 49.0), (49.0, END))}
    return report


def mixes(made_music, mono, wind):
    """{versión: (mezcla, {clase: suelto}, medidas)} con la misma ganancia; el viento y el grito salen iguales para todas."""
    dry, echo = scream_of(mono, made_music[GOES_ON])          # hasta el golpe final la música es la misma en las dos
    low = min(own_gain(music + dry + echo) for music in made_music.values())
    wind = wind * 10 ** ((WIND_LUFS - low - lufs(wind, *CALM)) / 20)
    out = going_out()
    made = {}
    for name, music in made_music.items():
        tracks = {"musica": music * out, "viento": wind * out, "grito-y-eco": (dry + echo) * out}
        whole = sum(tracks.values())
        gain = own_gain(whole)
        turn = 10 ** (gain / 20)
        made[name] = (whole * turn, {k: x * turn for k, x in tracks.items()}, {"ganancia_db": gain})
    made = coro.same_gain(made)
    for name, (_, tracks, report) in made.items():
        turn = 10 ** (report["ganancia_db"] / 20)
        report.update(measure(name, tracks["musica"], tracks["viento"], dry * out * turn, echo * out * turn))
    return made


def inside(banks, folder):
    from scipy.io import wavfile
    folder = Path(folder)
    made_music, reports = musics(folder, banks)
    mono = sonido.load(folder / f"{eco_grito.SOURCE}.wav")[1].mean(1)
    wind = wind_of(lambda name: wavfile.read(folder / f"corte-{name}.wav")[1].astype("float64"))
    for name, (whole, tracks, report) in mixes(made_music, mono, wind).items():
        for kind, x in zip(KINDS, (whole, *(tracks[k] for k in KINDS[1:]))):
            wavfile.write(folder / f"{track_of(name, kind)}.f64.wav", RATE, x)
        reports[name].update(report)
    (folder / "medidas.json").write_text(json.dumps(reports, ensure_ascii=False))


# --- En el anfitrión ------------------------------------------------------------------------------------------------------------------------------

def track_of(name, kind):
    return name if kind == "mezcla" else f"{name}-{kind}"


def check_length():
    tribe.check_sample(SECONDS, "la capa de efectos", WHOLE)


def check_folder(out, redo=False):
    ours = tribe.outputs({name: [track_of(name, kind) for kind in KINDS] for name in VERSIONS})
    tribe.only_ours(out, redo, ours, "efectos_tribu.py")


def check_peak(name, wav, mp4):
    """`wav` y `mp4`: lo que mide `sonido.loudness` de cada uno."""
    if max(wav["pico"], mp4["pico"]) > apertura.MIX_PEAK:
        raise SystemExit(f"{name}: {wav} y en el mp4 {mp4}; el pico, como mucho {apertura.MIX_PEAK} dBTP")


def video(name, wav, folder, mp4, clip):
    """El clip de la tormenta hasta el 35,0 (su 0,5 es el 24,0), fundido con el dibujo del niño, y abajo el rótulo de lo que entra."""
    dissolve, cut = 0.6, local(35.0)
    labels = []
    for i, (a, b, text) in enumerate(labels_of(name)):
        file = Path(folder) / f"rotulo-{name}-{i}.txt"
        file.write_text(text, encoding="utf-8")
        labels.append(f"drawtext=fontfile={eco.FONT}:textfile={file}:expansion=none:fontsize=40:fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=16:"
                      f"x=(w-text_w)/2:y=h-90:enable='gte(t,{a:.3f})*lt(t,{b:.3f})'")
    frame = "scale=1280:720:force_original_aspect_ratio=increase:flags=lanczos,crop=1280:720,setsar=1,fps=30,format=yuv420p,settb=AVTB"
    graph = (f"[0:v]{frame}[a];[1:v]{frame}[b];[a][b]xfade=transition=fade:duration={dissolve}:offset={cut - dissolve:.3f},{','.join(labels)}[v]")
    arreglos.ffmpeg("-ss", round(0.5 + START - 24.0, 3), "-t", round(cut, 3), "-i", clip, "-loop", 1, "-framerate", 30, "-t", round(SECONDS - cut + dissolve, 3),
                    "-i", eco_grito.PICTURE, "-i", wav, "-filter_complex", graph, "-map", "[v]", "-map", "2:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", 18,
                    "-c:a", "aac", "-b:a", "256k", "-t", SECONDS, "-movflags", "+faststart", mp4)


CLIP = Path.home() / ("Desktop/Desarrollos/galivelop-video-generator/content/proyectos/tarkor/2026-12-31/"
                      "01-grito-mi-nombre-entero/video/clips/e03-tormenta.mp4")


def grains_needed():
    """Las grabaciones del catálogo que entran por el cuerno y el coro."""
    return (horn.HORN, *sorted({name for pool in ("A", "B") for name, _ in coro.VERSIONS[CHOIR][pool]}))


def make(out, banks=sonido.BASE, redo=False):
    check_length()
    check_score()
    check_folder(out, redo)
    out, banks, catalogue = Path(out).resolve(), Path(banks).resolve(), procedencia.load()
    for path, what in ((CLIP, "el clip de la tormenta"), (eco_grito.PICTURE, "el dibujo del niño")):
        if not path.is_file():
            raise SystemExit(f"falta {what}: {path}")
    wind_paths, problems = tormenta.recordings(procedencia.BASE, catalogue)
    if problems:
        raise SystemExit("viento:\n- " + "\n- ".join(problems))
    out.parent.mkdir(parents=True, exist_ok=True)
    with eco.temporary(banks / "trabajo", "efectos-") as work, eco.temporary(out.parent, ".nueva-") as new:
        for source in (*grains_needed(), eco_grito.SOURCE):
            entry = catalogue["fuentes"][source]
            path = procedencia.BASE / entry["archivo"]
            eco_grito.check_file(path, entry["sha256"], f"la grabación del catálogo ({source})")
            if source == eco_grito.SOURCE:
                shutil.copyfile(path, work / f"{source}.wav")
            else:
                sonido.to_wav(path, work / f"{source}.wav")
        pre = gorhorn.PRE_S
        for name, spec in WIND_BEDS.items():
            long = SECONDS / (2 if spec.get("doble") else 1)
            arreglos.ffmpeg("-ss", spec["desde"] - pre, "-i", wind_paths[tormenta.WIND[0]], "-af", f"atrim=end_sample={math.ceil((long + pre) * RATE)}",
                            "-ac", 2, "-ar", RATE, "-c:a", "pcm_f32le", work / f"corte-{name}.wav")
        subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{banks}:{banks}:ro", "-v", f"{work}:{work}", "-v", f"{Path(__file__).resolve().parent}:/p:ro",
                        sonido.IMAGE, "python3", "-I", "/p/efectos_tribu.py", "dentro", "--base", str(banks), "--trabajo", str(work)], check=True)
        reports, pieces, tracks = json.loads((work / "medidas.json").read_text()), {}, new / "pistas"
        tracks.mkdir()
        recorded = {horn.HORN, *grains_needed()}
        for name, report in reports.items():
            used = set(report.pop("muestras"))
            sources = {"musica": [*tribe.sources_of(used - recorded, catalogue), *sorted(used & recorded)], "viento": [tormenta.WIND[0]], "grito-y-eco": [eco_grito.SOURCE]}
            sources["mezcla"] = [s for found in sources.values() for s in found]
            for kind in KINDS:
                wav = tracks / f"{track_of(name, kind)}.wav"
                arreglos.ffmpeg("-i", work / f"{track_of(name, kind)}.f64.wav", "-ar", RATE, "-c:a", "pcm_s24le", wav)
                pieces[wav.stem] = {"sha256": procedencia.file_hash(wav), "fuentes": sources[kind], "composicion": procedencia.OWN}
            wav, mp4 = tracks / f"{name}.wav", new / f"{name}.mp4"
            video(name, wav, work, mp4, CLIP)
            found, _ = defectos.defect_problems(wav, {"silencios": [], "final": "cola"}, eco.read_pcm(wav), None)
            report.update(mezcla=sonido.loudness(wav), mp4=sonido.loudness(mp4), defectos=found, rotulos=[[round(a + START, 2), round(b + START, 2), t] for a, b, t in labels_of(name)])
            if found:
                raise SystemExit(f"{name}: " + "; ".join(found))
            check_peak(name, report["mezcla"], report["mp4"])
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
    import argparse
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
        print(name, json.dumps({k: v for k, v in report.items() if k != "rotulos"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
