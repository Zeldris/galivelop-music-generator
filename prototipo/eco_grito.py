#!/usr/bin/env python3
"""El eco del grito del niño en la apertura de Tarkor (P-hfva98, GVMG-94): grita al cielo en una hondonada y nadie contesta.

  python3 eco_grito.py hacer --salida <carpeta fuera del repo> [--rehacer]

Deja dos versiones del eco sobre el grito que hizo `galivelop-voice-generator`, cada una en un vídeo (41,0-51,0 s, con la voz) y en `pistas/`: la mezcla, el grito seco
y el eco solo, de 5,0 s exactos cuyo segundo 0 es el 44,0 del vídeo. Al grito solo se le cambia la ganancia; antes de entrar en el eco se le bajan los tonos que
sobresalen, para que no queden silbidos que se deslizan. Se comprueba que el eco calla al llegar al 49,0, que cada rebote es más flojo y más oscuro que el anterior,
que ningún tono del eco que se deslice dura más que el más largo del grito, que los sueltos suman la mezcla, que aguanta en mono y que el MP4 lleva la voz y el grito.
Si suena a lejanía lo dice la persona.
"""
import array
import json
import math
import shutil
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
import sonidos_tribu  # noqa: E402
import tonos  # noqa: E402
import tribu  # noqa: E402

RATE = sonido.RATE
SOURCE = "grito-orco-adulto"
START, SECONDS = 44.0, 5.0                                   # el segundo 0 de cada WAV es el 44,0; en el 49,0, silencio
FRAMES = round(SECONDS * RATE)
SILENT_S, SILENT_DB = 0.01, -80.0
FADE = (3.8, 4.98)                                           # la caída del eco acaba antes de los 10 ms que tienen que ser silencio
FIRST_DB = (-14.0, -6.0)                                     # el primer rebote respecto al grito: audible sin competir
MONO_DB = 3.0
GULL_HZ = (1000, 1750)                                       # donde la persona oyó como gaviotas los tonos que se deslizan
TONE_WINDOW, TONE_AROUND_HZ, TONE_OVER_DB = 4096, 250, 3.0   # lo que entra al eco no sobresale más de esto de la mediana de su alrededor
TONE_KEEP_HZ = 150                                           # con esta anchura (sigma) se le devuelve su reparto de agudos y graves
BRIGHT_HZ, DARKER_DB = 1000, 1.0                             # cada rebote tiene al menos esto menos de su energía por encima de esa altura
MP4_DB = -12.0                                               # lo que el audio del MP4 puede apartarse de voz + muestra (el AAC se aparta mucho menos)
OVER_VOICE_LU = 4.0                                          # el grito, respecto a la voz que vuelve en 49,5 (criterio propio)
SOUNDS = ("mezcla", "grito", "eco")

# Cada rebote: (segundos de retardo, dB respecto al grito, paso bajo en Hz, cuánto se difumina de 0 a 1, cuánto dura la difusión en s, posición de -1 a 1).
VERSIONS = {
    "1-canon": {"rebotes": [(0.95, -8.0, 1200, 0.25, 0.04, -0.45), (1.97, -13.0, 900, 0.5, 0.09, 0.5), (3.15, -18.0, 700, 0.75, 0.16, -0.35)],
                "cola_db": -18.0},
    "2-lejania": {"rebotes": [(2.3, -13.0, 900, 0.5, 0.12, -0.4)], "cola_db": -8.0},
}
FAR = "2-lejania"                                            # la de la cola grande y un solo rebote
FAR_RT60_S, FAR_RISE_S = 4.5, 0.25
PICTURE = apertura.PICTURES / apertura.PICTURE["nino"]
VOICE = Path.home() / ("Desktop/Desarrollos/galivelop-video-generator/content/proyectos/tarkor/2026-12-31/"
                       "01-grito-mi-nombre-entero/video/voice.wav")
VOICE_SHA256 = "809b7925272128695d5b88a101209f7ebf9ae7c4069841b625537ca4c6a7e441"
CLIP = (41.0, 51.0)
QUIET, QUIET_DBFS = (41.8, 49.5), -40.0                      # ahí la voz tiene que callar: el grito lo pone este repo


def check_score():
    for name, spec in VERSIONS.items():
        hits = spec["rebotes"]
        if name != FAR and not 3 <= len(hits) <= 4:
            raise ValueError(f"{name}: lleva 3 o 4 repeticiones y tiene {len(hits)}")
        if name == FAR and len(hits) != 1:
            raise ValueError(f"{name}: lleva un solo rebote y tiene {len(hits)}")
        if not FIRST_DB[0] <= hits[0][1] <= FIRST_DB[1]:
            raise ValueError(f"{name}: el primer rebote está a {hits[0][1]} dB y va entre {FIRST_DB[0]} y {FIRST_DB[1]}")
        for a, b in zip(hits, hits[1:]):
            if b[1] >= a[1] or b[2] >= a[2] or b[3] <= a[3]:
                raise ValueError(f"{name}: cada repetición va más floja, más oscura y más difusa que la anterior")
            if a[5] * b[5] >= 0:
                raise ValueError(f"{name}: las repeticiones alternan de lado")
        gaps = [b[0] - a[0] for a, b in zip([(0,), *hits], hits)]
        if any(b <= a for a, b in zip(gaps, gaps[1:])):
            raise ValueError(f"{name}: los huecos entre repeticiones se van abriendo")
        if any(abs(hit[5]) > 0.6 for hit in hits):
            raise ValueError(f"{name}: un rebote no llega a los extremos")


# --- Dentro de la imagen --------------------------------------------------------------------------------------------------------------------------

def db(x, reference):
    """La energía de `x` respecto a la de `reference`, en dB."""
    import numpy as np
    return 10 * float(np.log10(max(float((x ** 2).sum()), 1e-20) / float((reference ** 2).sum())))


def lowpass(x, hz):
    from scipy.signal import butter, sosfilt
    return sosfilt(butter(2, hz, "low", fs=RATE, output="sos"), x, axis=0)


def placed(mono):
    """El grito seco, en el centro y desde el segundo 0, sin tocarle nada."""
    import numpy as np
    if len(mono) > FRAMES:
        raise SystemExit(f"el grito dura {len(mono) / RATE:.2f} s y no cabe en {SECONDS:g}")
    out = np.zeros((FRAMES, 2))
    out[:len(mono)] = mono[:, None]
    return out


def unpitched(mono):
    """El grito como entra al eco: cada tono que sobresale de su alrededor, rebajado, con el mismo reparto de graves y agudos. El grito seco no pasa por aquí."""
    import numpy as np
    from scipy.ndimage import gaussian_filter1d, median_filter
    from scipy.signal import istft, stft
    shape = {"nperseg": TONE_WINDOW, "noverlap": TONE_WINDOW * 7 // 8}
    freqs, _, bins = stft(mono, RATE, **shape)
    level = np.abs(bins)
    floor = median_filter(level, size=(2 * round(TONE_AROUND_HZ / freqs[1]) + 1, 1))
    flat = bins * np.minimum(1, floor * 10 ** (TONE_OVER_DB / 20) / (level + 1e-20))
    width = TONE_KEEP_HZ / freqs[1]
    flat *= np.sqrt(gaussian_filter1d(level ** 2, width, axis=0) / (gaussian_filter1d(np.abs(flat) ** 2, width, axis=0) + 1e-30))
    return istft(flat, RATE, **shape)[1][:len(mono)]


def bounce(mono, hit, seed):
    """Un rebote de 5 s: retrasado, oscurecido, difuminado, a un lado y a su nivel respecto al grito."""
    import numpy as np
    delay, level, hz, blur, blur_s, pan = hit
    start = round(delay * RATE)
    if start + len(mono) > FRAMES:
        raise SystemExit(f"el rebote de {delay:g} s acaba en {delay + len(mono) / RATE:.2f} s: la versión se sale de los {SECONDS:g} s")
    size = round(blur_s * RATE)
    noise = np.random.default_rng(sonido.SEED + seed).standard_normal((size, 2)) * np.exp(-5 * np.arange(size) / size)[:, None]
    noise /= np.sqrt((noise ** 2).sum(0))
    dry = np.zeros((FRAMES, 2))
    dry[start:start + len(mono)] = unpitched(mono)[:, None]
    dark = lowpass(dry, hz)
    out = (1 - blur) * dark + blur * eco.wet(dark, noise)
    angle = (pan + 1) * np.pi / 4
    out *= np.array([np.cos(angle), np.sin(angle)]) * 2 ** 0.5
    return out * 10 ** ((level - db(out, placed(mono))) / 20)


def long_room():
    """Una sala enorme y abierta, de `FAR_RT60_S`: ruido que crece en `FAR_RISE_S` y cae. Los dos canales comparten casi todo: en mono no se pierde."""
    import numpy as np
    size = FRAMES
    t = np.arange(size) / RATE
    rng = np.random.default_rng(sonido.SEED + 100)
    shared, sides = rng.standard_normal((size, 1)), rng.standard_normal((size, 2))
    out = (shared + 0.5 * sides) * (10 ** (-3 * t / FAR_RT60_S) * np.clip(t / FAR_RISE_S, 0, 1))[:, None]
    return out / np.sqrt((out ** 2).sum(0))


def tail(mono, name):
    """La cola de sala. En la lejanía, además una sala enorme detrás, que se va oscureciendo: el grito se aleja."""
    import numpy as np
    dry = placed(mono)
    out = eco.wet(placed(unpitched(mono)), orquesta.rooms()["grande"])
    if name == FAR:
        out = eco.wet(out, long_room())
        far = np.clip((np.arange(FRAMES) / RATE - 0.5) / 2.5, 0, 1)[:, None]         # de oscura a muy oscura
        out = (1 - far) * lowpass(out, 3000) + far * lowpass(out, 1100)
    return out * 10 ** ((VERSIONS[name]["cola_db"] - db(out, dry)) / 20)


def render(mono, name):
    """(grito seco, [rebotes], cola), ya con la caída puesta en el eco."""
    hits = [eco.faded(bounce(mono, hit, i), FADE) for i, hit in enumerate(VERSIONS[name]["rebotes"])]
    return placed(mono), hits, eco.faded(tail(mono, name), FADE)


def mono_loss(x):
    """Los dB que se pierden al sumar a mono."""
    import numpy as np
    return 10 * float(np.log10((x ** 2).mean() / (x.mean(1) ** 2).mean()))


def sliding(x):
    """Los tonos que se deslizan, del más largo al más corto."""
    return [t for t in tonos.find(x.mean(1), RATE) if t["desliza"]]


def in_gull_band(tone):
    return tone["hz"][0] < GULL_HZ[1] and tone["hz"][1] > GULL_HZ[0]


def longest(tones):
    return {"dura_s": tones[0]["dura_s"], "hz": tones[0]["hz"]} if tones else {"dura_s": 0, "hz": None}


def bright_db(x):
    """La parte de la energía de `x` que está por encima de `BRIGHT_HZ`, en dB."""
    import numpy as np
    power = (np.abs(np.fft.rfft(x, axis=0)) ** 2).sum(1)
    high = power[np.fft.rfftfreq(len(x), 1 / RATE) > BRIGHT_HZ].sum()
    return 10 * float(np.log10(max(float(high), 1e-20) / float(power.sum())))


def measure(name, dry, hits, room):
    """Las medidas de una versión; para si el eco no cumple."""
    import numpy as np
    echo = np.sum(hits, axis=0) + room
    whole = dry + echo
    levels = [round(db(x, dry), 1) for x in hits]
    if not FIRST_DB[0] <= levels[0] <= FIRST_DB[1]:
        raise SystemExit(f"{name}: el primer rebote queda a {levels[0]} dB del grito y va entre {FIRST_DB[0]} y {FIRST_DB[1]}")
    if any(b >= a for a, b in zip(levels, levels[1:])):
        raise SystemExit(f"{name}: las repeticiones no bajan en orden: {levels} dB")
    bright = [round(bright_db(x), 1) for x in (dry, *hits)]                   # el grito y, detrás, cada rebote
    if any(b > a - DARKER_DB for a, b in zip(bright, bright[1:])):
        raise SystemExit(f"{name}: cada rebote va más oscuro que lo anterior y por encima de {BRIGHT_HZ} Hz quedan {bright} dB (del grito al último rebote)")
    last = float(np.abs(whole[-round(SILENT_S * RATE):]).max())
    if len(whole) != FRAMES or last > 10 ** (SILENT_DB / 20):
        raise SystemExit(f"{name}: no acaba en silencio a los {SECONDS:g} s")
    loss = {k: round(mono_loss(x), 2) for k, x in (("mezcla", whole), ("eco", echo))}
    if max(loss.values()) > MONO_DB:
        raise SystemExit(f"{name}: al sumar a mono pierde demasiado: {loss} dB")
    gulls, own = sliding(echo), sliding(dry)
    tones = {}
    for where, keep in (("todo", lambda t: True), ("de_1_a_1_75_khz", in_gull_band)):
        mine, theirs = [t for t in gulls if keep(t)], [t for t in own if keep(t)]
        tones[where] = {"grito": {"cuantos": len(theirs), **longest(theirs)}, "eco": {"cuantos": len(mine), **longest(mine)}}
        if longest(mine)["dura_s"] > longest(theirs)["dura_s"]:
            raise SystemExit(f"{name}: el eco lleva un tono que se desliza {longest(mine)['dura_s']} s, en {mine[0]['hz']} Hz, y el más largo del grito "
                             f"({where.replace('_', ' ')}) dura {longest(theirs)['dura_s']}")
    alone = {}
    if name == FAR:                                                  # el único rebote se tiene que distinguir de la cola
        a = round(VERSIONS[name]["rebotes"][0][0] * RATE)
        window = slice(a, a + round(0.8 * RATE))
        alone["rebote_sobre_cola_db"] = round(db(hits[0][window], room[window]), 1)
        if alone["rebote_sobre_cola_db"] < 3:
            raise SystemExit(f"{name}: el rebote lejano se pierde en la cola: {alone['rebote_sobre_cola_db']} dB")
    half = [round(db(echo[round(a * RATE):round((a + 0.5) * RATE)], dry[:RATE // 2]), 1) for a in (3.5, 4.0, 4.5)]
    if not half[0] > half[1] > half[2]:
        raise SystemExit(f"{name}: el final del eco no cae: {half} dB")
    return {"rebotes_db": levels, "agudos_grito_y_rebotes_db": bright, "cola_db": round(db(room, dry), 1), "eco_db": round(db(echo, dry), 1), "mono_pierde_db": loss,
            "ultimos_10_ms_pico": last, "caida_3p5_4_4p5_db": half, "tonos_que_se_deslizan": tones, **alone}


def loudness(x):
    return apertura.integrated(apertura.powers(apertura.weighted(x)))


def inside(folder):
    from scipy.io import wavfile
    folder, reports = Path(folder), {}
    scream = sonido.load(folder / f"{SOURCE}.wav")[1].mean(1)
    voice = sonido.load(folder / "voz.wav")[1]
    at = round((START - CLIP[0]) * RATE)
    if len(voice) < round((CLIP[1] - CLIP[0]) * RATE):
        raise SystemExit(f"el tramo de voz dura {len(voice) / RATE:.2f} s y el vídeo, {CLIP[1] - CLIP[0]:g}")
    back = voice[round((QUIET[1] - CLIP[0]) * RATE):]
    size = apertura.BLOCK
    gain = 10 ** ((loudness(back[:len(back) // size * size]) + OVER_VOICE_LU - loudness(placed(scream)[:len(scream) // size * size])) / 20)
    for name in VERSIONS:
        dry, hits, room = render(scream * gain, name)
        report = measure(name, dry, hits, room)
        echo = sum(hits) + room
        report["grito_ganancia_db"] = round(20 * math.log10(gain), 2)
        peak = apertura.true_peak(dry + echo)
        if peak > apertura.MIX_PEAK:
            raise SystemExit(f"{name}: pico de {peak:.2f} dBTP, y como mucho {apertura.MIX_PEAK}")
        report["pico_dbtp"] = round(peak, 2)
        for kind, x in zip(SOUNDS, (dry + echo, dry, echo)):
            wavfile.write(folder / f"{name}-{kind}.f64.wav", RATE, x)
        over = voice[:round((CLIP[1] - CLIP[0]) * RATE)].copy()                  # la banda del vídeo, sumada aquí: `amix` pierde pistas a veces
        over[at:at + FRAMES] += dry + echo
        wavfile.write(folder / f"{name}-sobre-voz.f64.wav", RATE, over)
        reports[name] = report
    (folder / "medidas.json").write_text(json.dumps(reports, ensure_ascii=False))


# --- En el anfitrión ------------------------------------------------------------------------------------------------------------------------------

def check_file(path, sha256, what):
    path = Path(path)
    if not path.is_file() or procedencia.file_hash(path) != sha256:
        raise SystemExit(f"{path}: falta o no es {what}")


def peak_dbfs(wav, start, end):
    top = apertura.top_between(wav, start, end)
    return 20 * math.log10(max(top, 1) / 2 ** 23)


def check_voice(wav):
    peak = peak_dbfs(wav, *QUIET)
    if peak > QUIET_DBFS:
        raise SystemExit(f"la voz suena entre {QUIET[0]} y {QUIET[1]} s (pico {peak:.1f} dBFS): ahí va el grito, y habría que silenciar ese tramo")
    return round(peak, 1)


def check_sum(mix, dry, echo):
    """La mezcla, el grito y el eco escritos: 5,0 s exactos, la suma de los sueltos es la mezcla y acaba en silencio."""
    data = [eco.samples_of(eco.read_pcm(p)) for p in (mix, dry, echo)]
    if any(len(d) != 2 * FRAMES for d in data):
        raise SystemExit(f"{mix.name}: {[len(d) // 2 for d in data]} muestras y tienen que ser {FRAMES}")
    worst = max(abs(m - a - b) for m, a, b in zip(*data)) // 256
    if worst > 2:
        raise SystemExit(f"{mix.name}: los sueltos no suman la mezcla (se apartan {worst} pasos de 24 bits)")
    if max(map(abs, data[0][-2 * round(SILENT_S * RATE):])) / 2 ** 31 > 10 ** (SILENT_DB / 20):
        raise SystemExit(f"{mix.name}: los últimos 10 ms no son silencio")
    return worst


def video(name, wav, folder, mp4):
    """El dibujo del niño, fijo y con su rótulo, de 41,0 a 51,0, con `wav` (la voz y la muestra, ya sumadas)."""
    seconds, label = CLIP[1] - CLIP[0], Path(folder) / f"rotulo-{name}.txt"
    label.write_text(f"{name.replace('-', ' · ', 1)} — grito y eco", encoding="utf-8")
    graph = ("[0:v]scale=1280:720:force_original_aspect_ratio=increase:flags=lanczos,crop=1280:720,setsar=1,format=yuv420p,"
             f"drawtext=fontfile={eco.FONT}:textfile={label}:expansion=none:fontsize=40:fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=16:x=(w-text_w)/2:y=h-90[v]")
    arreglos.ffmpeg("-loop", 1, "-framerate", 30, "-i", PICTURE, "-i", wav, "-filter_complex", graph, "-map", "[v]", "-map", "1:a", "-c:v", "libx264",
                    "-preset", "veryfast", "-crf", 18, "-c:a", "aac", "-b:a", "256k", "-t", seconds, "-movflags", "+faststart", mp4)


def check_mp4(mp4, voice, mix):
    """El audio del MP4 es la voz más la muestra desde el 44,0: se mira donde suena el grito y donde vuelve la voz. Devuelve cuánto se aparta, en dB."""
    heard = array.array("i", subprocess.run(["ffmpeg", "-v", "error", "-i", str(mp4), "-map", "0:a:0", "-f", "s32le", "-ac", "2", "-ar", str(RATE), "-"],
                                            capture_output=True, check=True).stdout)
    if sys.byteorder == "big":
        heard.byteswap()
    wanted, added = eco.samples_of(eco.read_pcm(voice)), eco.samples_of(eco.read_pcm(mix))
    at = 2 * round((START - CLIP[0]) * RATE)
    for i, value in enumerate(added):
        wanted[at + i] = max(-2 ** 31, min(2 ** 31 - 1, wanted[at + i] + value))
    apart = {}
    for what, start, end in (("el grito", START, QUIET[1]), ("la voz", QUIET[1], CLIP[1])):
        a, b = (2 * round((s - CLIP[0]) * RATE) for s in (start, end))
        energy = sum(x * x for x in wanted[a:b])
        error = sum((x - y) * (x - y) for x, y in zip(wanted[a:b], heard[a:b])) + sum(x * x for x in wanted[a:b][len(heard[a:b]):])
        apart[what] = round(10 * math.log10(max(error, 1) / max(energy, 1)), 1)
        if not energy or apart[what] > MP4_DB:
            raise SystemExit(f"{Path(mp4).name}: entre {start:g} y {end:g} s no lleva {what} como voz + muestra (se aparta {apart[what]} dB y como mucho {MP4_DB})")
    return apart


def tracks_of(name):
    """Los WAV sueltos de una versión, en el orden de `SOUNDS`."""
    return [name if kind == "mezcla" else f"{name}-{kind}" for kind in SOUNDS]


def check_folder(out, redo=False):
    ours = sonidos_tribu.outputs({name: tracks_of(name) for name in VERSIONS})
    sonidos_tribu.only_ours(out, redo, ours, "eco_grito.py")


def make(out, banks=sonido.BASE, redo=False):
    check_score()
    check_folder(out, redo)
    out, banks, catalogue = Path(out).resolve(), Path(banks).resolve(), procedencia.load()
    entry = catalogue["fuentes"][SOURCE]
    recording = procedencia.BASE / entry["archivo"]
    check_file(recording, entry["sha256"], f"la grabación del catálogo ({SOURCE})")
    check_file(VOICE, VOICE_SHA256, "la voz cerrada del vídeo")
    if not PICTURE.is_file():
        raise SystemExit(f"falta el dibujo: {PICTURE}")
    voice_peak = check_voice(VOICE)
    out.parent.mkdir(parents=True, exist_ok=True)
    with eco.temporary(banks / "trabajo", "eco-grito-") as work, eco.temporary(out.parent, ".nueva-") as new:
        shutil.copyfile(recording, work / f"{SOURCE}.wav")
        clip = work / "voz.wav"
        arreglos.ffmpeg("-i", VOICE, "-af", f"atrim={CLIP[0]}:{CLIP[1]},asetpts=PTS-STARTPTS", "-c:a", "pcm_s24le", clip)
        subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{work}:{work}", "-v", f"{Path(__file__).resolve().parent}:/p:ro",
                        sonido.IMAGE, "python3", "-I", "/p/eco_grito.py", "dentro", "--trabajo", str(work)], check=True)
        reports, pieces, tracks = json.loads((work / "medidas.json").read_text()), {}, new / "pistas"
        tracks.mkdir()
        for name, report in reports.items():
            paths = []
            for kind, track in zip(SOUNDS, tracks_of(name)):
                wav = tracks / f"{track}.wav"
                arreglos.ffmpeg("-i", work / f"{name}-{kind}.f64.wav", "-ar", RATE, "-c:a", "pcm_s24le", wav)
                paths.append(wav)
                pieces[track] = {"sha256": procedencia.file_hash(wav), "fuentes": [SOURCE], "composicion": procedencia.OWN}
            report["suma_se_aparta_pasos"] = check_sum(*paths)
            mp4 = new / f"{name}.mp4"
            over = work / f"{name}-sobre-voz.wav"
            arreglos.ffmpeg("-i", work / f"{name}-sobre-voz.f64.wav", "-ar", RATE, "-c:a", "pcm_s24le", over)
            video(name, over, work, mp4)
            report["mp4_se_aparta_db"] = check_mp4(mp4, clip, paths[0])
            found, _ = defectos.defect_problems(paths[0], {"silencios": [], "final": "cola"}, eco.read_pcm(paths[0]), None)
            report.update(mezcla=sonido.loudness(paths[0]), mp4=sonido.loudness(mp4), defectos=found, voz_pico_41p8_49p5_dbfs=voice_peak)
            if found:
                raise SystemExit(f"{name}: " + "; ".join(found))
            if max(report["mezcla"]["pico"], report["mp4"]["pico"]) > apertura.MIX_PEAK:
                raise SystemExit(f"{name}: {report['mezcla']} y en el mp4 {report['mp4']}; el pico, como mucho {apertura.MIX_PEAK} dBTP")
        card = {"piezas": pieces, "creditos": procedencia.credits({SOURCE}, catalogue),
                "licencias": {SOURCE: {k: entry[k] for k in ("nombre", "autor", "licencia", "url")}}}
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
    parser.add_argument("--salida")
    parser.add_argument("--trabajo")
    parser.add_argument("--rehacer", action="store_true", help="sustituye lo que ya haya en --salida")
    args = parser.parse_args(argv)
    if args.orden == "dentro":
        inside(args.trabajo)
        return 0
    if not args.salida:
        parser.error("hacer necesita --salida")
    for name, report in make(args.salida, redo=args.rehacer).items():
        print(name, json.dumps(report, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
