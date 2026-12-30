#!/usr/bin/env python3
"""La mezcla de la intro de cine del faro (P-nza5wd, GVMG-92): el agua con cada una de las dos músicas, montadas sobre el vídeo aprobado.

  python3 intro_faro.py comprobar [--agua <carpeta>] [--musica <carpeta>] [--video <mp4>]
  python3 intro_faro.py hacer --salida <carpeta> [--agua <carpeta>] [--musica <carpeta>] [--video <mp4>] [--rehacer]

Lee lo que dejaron `intro_agua.py` (`--agua`, con sus `pistas/`) e `intro_musica.py` (`--musica`) y comprueba sus huellas; las pistas por grupo de la
música no la llevan en su ficha: tienen que sumar la mezcla, que sí. En la raíz de `--salida`, fuera
del repo, solo `1-orquesta.mp4` y `2-piano.mp4` (el vídeo copiado sin recodificar); en `pistas/`, las mezclas, el agua (la misma en las dos), la música de
cada una como entra en la mezcla, `medidas.json`, `fuentes.json` y `licencia.txt`. Sin limitador: si no caben los LUFS y el pico, baja el volumen y
`medidas.json` lo dice en `cedido_db`. La señal (numpy y scipy) corre en la imagen del taller. Dirección: `docs/tasks/P-nza5wd.md`.
"""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))     # dentro de la imagen se corre con -I
import efectos  # noqa: E402
import arreglos  # noqa: E402
import gorhorn  # noqa: E402
import intro_agua  # noqa: E402
import intro_musica  # noqa: E402
import procedencia  # noqa: E402
import sonido  # noqa: E402
import tribu  # noqa: E402

RATE, SIZE, SECONDS = intro_musica.RATE, intro_musica.SIZE, intro_musica.SECONDS
FRAMES, FPS, LETTERS = intro_musica.FRAMES, intro_musica.FPS, intro_musica.LETTERS
NAMES = tuple(intro_musica.CANDIDATES)
LUFS, PEAK = -18.0, -1.0
CEILING = PEAK - 0.2                  # el pico real que se busca en el WAV; el del mp4 se comprueba aparte
LUFS_TOLERANCE = 0.3
AUDIO = procedencia.BASE / "escuchas/intro-faro"
VIDEO = Path("/run/media/deck/SD128/galivelop/galivelop-anime-generator/gvag-36/final-v1/intro-v1.mp4")
WHAT = "mezcla de la intro del faro (P-nza5wd)"
BAND = (80, 4000)                     # donde el agua de cada rotura queda por encima de la música
BREAK_S = 0.25                        # desde cada marca
MARGIN_DB = 0.5
DUCK_MAX_DB = 4.0
# La curva de la música: (segundo, parte de la bajada). Entre puntos, en línea recta en dB. Una sola meseta para las nueve letras: no hay bombeo.
DUCK = ((7.0, 0.0), (7.75, 1.0), (12.40, 1.0), (13.2, 0.0))
RISE_S, FALL_S = 0.02, 0.5            # entrada y fundido final, los mismos para el agua y la música
NOTE_S = (0.25, 0.6)                  # donde se busca la nota de cada letra, ya pasada la rotura
NOTE_DB = 0.0                         # lo que su mejor parcial tiene que sacarle al agua
# La nota está si, en la pista del grupo solista (`intro_musica.LETTER_VOICE`: el arpa o el piano), alguno de sus parciales sube tras la marca respecto a
# justo antes. En la mezcla entera no se puede saber: otras voces suenan en las mismas frecuencias. El grupo lleva también sus acordes: que la melodía
# sola ataque en cada marca lo comprueba `intro_musica.check_measured`.
RISE_WINDOW_S = 0.25                  # lo que se mira a cada lado de la marca
NOTE_RISE_DB = intro_musica.MIN_RISE_DB
STEM_SUM = 8 / 2 ** 23                # lo que las pistas por grupo, sumadas, pueden separarse de la mezcla por el redondeo a 24 bits
SPANS = {"0-3": (0, 3), "4-6": (4, 6), "6-7.4": (6, 7.4), "7.8-12.5": (7.8, 12.5), "12.7-15": (12.7, 15), "15-17": (15, 17), "17-19": (17, 19),
         "19-20.5": (19, 20.5), "20.5-22.4": (20.5, 22.4)}
STEMS = ("mar", "letras", "ola")
TRACKS = ("agua", *(f"{n}-musica" for n in NAMES), *NAMES)
KWEIGHT = (((1.53512485958697, -2.69169618940638, 1.19839281085285), (1.0, -1.69065929318241, 0.73248077421585)),
           ((1.0, -2.0, 1.0), (1.0, -1.99004745483398, 0.99007225036621)))          # BS.1770 a 48 kHz


# --- Señal (numpy y scipy) -------------------------------------------------------------------------------------------------------------------

def loudness(x):
    """LUFS integrados (BS.1770, con sus dos puertas) de un estéreo a 48 kHz."""
    import numpy as np
    from scipy.signal import lfilter
    for b, a in KWEIGHT:
        x = lfilter(b, a, x, axis=0)
    block, hop = round(0.4 * RATE), round(0.1 * RATE)
    power = np.concatenate([[0.0], np.cumsum((x ** 2).sum(1))])
    z = (power[block::hop] - power[:-block:hop][:len(power[block::hop])]) / block
    heard = z[z > 10 ** ((-70 + 0.691) / 10)]
    if not len(heard):
        return -200.0
    heard = heard[heard > heard.mean() / 10]
    return float(-0.691 + 10 * np.log10(heard.mean()))


def true_peak(x):
    """El pico real en dBTP, sobremuestreando por 4."""
    import numpy as np
    from scipy.signal import resample_poly
    return float(20 * np.log10(np.abs(resample_poly(x, 4, 1, axis=0)).max() + 1e-12))


def ruling_peak(mixes):
    """Qué mezcla y en qué segundo topa con `CEILING`, y por eso baja las dos; None si a todas les sobra sitio."""
    import numpy as np
    peak, name = max((true_peak(x), name) for name, x in mixes.items())
    if peak < CEILING - 0.05:
        return None
    return {"candidata": name, "s": round(int(np.abs(mixes[name]).max(1).argmax()) / RATE, 2), "pico": round(peak, 1)}


def part(x, a, b):
    return x[round(a * RATE):round(b * RATE)]


def db(x):
    import numpy as np
    return float(10 * np.log10(np.mean(x ** 2) + 1e-20))


def banded(x):
    from scipy.signal import butter, sosfiltfilt
    return sosfiltfilt(butter(4, BAND, "band", fs=RATE, output="sos"), x, axis=0)


def ducking(depth, size=None):
    """La ganancia muestra a muestra de la música: `depth` dB de bajada con la forma de `DUCK`."""
    import numpy as np
    at, share = zip(*DUCK)
    return 10 ** (-depth * np.interp(np.arange(SIZE if size is None else size) / RATE, at, share) / 20)


def loudest(water, music):
    """(dB de la música sobre el agua, índice de la letra) en la rotura más tapada: la que manda en el volumen."""
    water_b, music_b = banded(water), banded(music)
    return max((db(part(music_b, at, at + BREAK_S)) - db(part(water_b, at, at + BREAK_S)), i) for i, (_, at) in enumerate(LETTERS))


def solve(water, musics):
    """(ganancia del agua, {nombre: (ganancia de la música, bajada)}), en dB. El agua es la misma en las dos; cada música entra lo más fuerte que deja
    la rotura más tapada (con `DUCK_MAX_DB` como mucho) sin pasar de `LUFS`. Si el pico no cabe, baja todo."""
    deficit = {name: loudest(water, music)[0] for name, music in musics.items()}

    def depth(name, gw, gm):
        return float(min(max(deficit[name] - (gw - gm) + MARGIN_DB, 0.0), DUCK_MAX_DB))

    def mixed(name, gw, gm):
        return water * 10 ** (gw / 20) + musics[name] * ducking(depth(name, gw, gm), len(water))[:, None] * 10 ** (gm / 20)

    def top(name, gw):
        return gw - deficit[name] - MARGIN_DB + DUCK_MAX_DB

    def music_gain(name, gw):
        high = top(name, gw)
        if loudness(mixed(name, gw, high)) <= LUFS + 0.01:
            return high
        low = high - 12
        for _ in range(12):
            mid = (low + high) / 2
            low, high = (low, mid) if loudness(mixed(name, gw, mid)) > LUFS else (mid, high)
        return low

    gw = max(LUFS - loudness(mixed(name, 0.0, top(name, 0.0))) for name in musics)
    for _ in range(12):
        gains = {name: music_gain(name, gw) for name in musics}
        made = [mixed(name, gw, gm) for name, gm in gains.items()]
        # El volumen cede si el pico no cabe, o si el agua sola ya pasa de `LUFS` con alguna música (la puerta de BS.1770 no es monótona).
        over = max(max(true_peak(x) - CEILING, loudness(x) - LUFS - 0.05) for x in made)
        if over <= 0.005:
            return gw, {name: (gm, depth(name, gw, gm)) for name, gm in gains.items()}
        gw -= over
    raise SystemExit("no hay ganancia con la que quepan el pico y el volumen")


def partials(x, a, b, pitch):
    """La energía de los tres primeros parciales de la nota entre los segundos `a` y `b`."""
    import numpy as np
    piece = part(x, a, b).mean(1)
    power = np.abs(np.fft.rfft(piece * np.hanning(len(piece)), 1 << 16)) ** 2
    freqs = np.fft.rfftfreq(1 << 16, 1 / RATE)
    f0 = 440 * 2 ** ((pitch - 69) / 12)
    return np.array([power[(freqs > f0 * k * 0.97) & (freqs < f0 * k * 1.03)].sum() for k in (1, 2, 3)])


def best_db(x, y):
    """Los dB que el parcial de `x` que más destaca le saca al mismo de `y`."""
    import numpy as np
    return float(max(10 * np.log10((x + 1e-20) / (y + 1e-20))))


def note_over(music, water, at, pitch):
    """Los dB que el mejor de los tres primeros parciales de la nota le saca al agua, pasada la rotura."""
    return best_db(*(partials(x, at + NOTE_S[0], at + NOTE_S[1], pitch) for x in (music, water)))


def note_rise(lead, at, pitch):
    """Los dB que sube, en la pista del grupo solista, el parcial que más sube en la marca."""
    return best_db(partials(lead, at, at + RISE_WINDOW_S, pitch), partials(lead, at - RISE_WINDOW_S, at, pitch))


def pitches(name):
    """La nota que suena en cada marca, de lo escrito en `intro_musica`."""
    voice = intro_musica.CANDIDATES[name]["voces"][intro_musica.LETTER_VOICE[name]]["notas"]
    return [next(n for n, at, *_ in voice if abs(at - mark) < 1e-6) for _, mark in LETTERS]


def measures(water, music, lead, notes, plain):
    """Lo que se mide de una mezcla, del agua, la música y la pista del grupo solista tal como entran en ella, y de la música sin agachar (`plain`)."""
    import numpy as np
    from scipy.signal import butter, sosfiltfilt
    mix = water + music
    water_b, music_b = banded(water), banded(music)
    over = lambda a, b: round(db(part(water_b, a, b)) - db(part(music_b, a, b)), 1)     # noqa: E731
    spectrum = (np.abs(np.fft.rfft(mix, axis=0)) ** 2).sum(1)
    low = np.fft.rfftfreq(len(mix), 1 / RATE) < 150
    high = sosfiltfilt(butter(4, 150, "high", fs=RATE, output="sos"), mix, axis=0)
    return {**gorhorn.measure(mix),
            "roturas": [{"letra": letter, "marca": at, "agua_sobre_musica_db": over(at, at + BREAK_S),
                         "nota_sobre_agua_db": round(note_over(music, water, at, note), 1), "nota_sube_db": round(note_rise(lead, at, note), 1)}
                        for (letter, at), note in zip(LETTERS, notes)],
            "tramos_agua_sobre_musica_db": {key: over(*span) for key, span in SPANS.items()},
            # Solo la música: en la mezcla manda el agua y el hueco parece estar aunque la música no calle. Y sin agachar: la bajada de las letras lo achica.
            "hueco_bajo_letras_db": round(db(part(plain, *SPANS["7.8-12.5"])) - db(part(plain, *intro_musica.GAP)), 1),
            "bajo_150_hz": {"energia_respecto_al_total_db": round(float(10 * np.log10(spectrum[low].sum() / spectrum.sum() + 1e-20)), 1),
                            "lo_que_pierde_sin_ello_db": round(db(mix) - db(high), 1)},
            "primera_muestra": float(np.abs(mix[0]).max()), "ultima_muestra": float(np.abs(mix[-1]).max())}


def problems(name, got):
    """Lo que no cumple la mezcla, de lo medido."""
    found = []
    for hit in got["roturas"]:
        where = f"{name}, {hit['letra']} ({hit['marca']} s)"
        if hit["agua_sobre_musica_db"] <= 0:
            found.append(f"{where}: la rotura queda a {hit['agua_sobre_musica_db']} dB de la música y tiene que quedar por encima")
        if hit["nota_sube_db"] < NOTE_RISE_DB:
            found.append(f"{where}: la nota no está en su grupo solista: sube {hit['nota_sube_db']} dB en la marca y tiene que subir {NOTE_RISE_DB}")
        if hit["nota_sobre_agua_db"] < NOTE_DB:
            found.append(f"{where}: la nota no se nota después: {hit['nota_sobre_agua_db']} dB sobre el agua")
    spans = got["tramos_agua_sobre_musica_db"]
    if spans["12.7-15"] >= 0:
        found.append(f"{name}: de 12,7 a 15 s no manda la música ({spans['12.7-15']} dB el agua sobre ella)")
    if spans["19-20.5"] <= 0:
        found.append(f"{name}: desde 19 s no manda la ola ({spans['19-20.5']} dB el agua sobre la música)")
    if got["hueco_bajo_letras_db"] < intro_musica.GAP_UNDER_DB:
        found.append(f"{name}: de 6 a 7,8 s la música queda solo {got['hueco_bajo_letras_db']} dB bajo las letras y tiene que quedar "
                     f"{intro_musica.GAP_UNDER_DB}")
    return found


# --- Dentro de la imagen ---------------------------------------------------------------------------------------------------------------------

def read(path):
    """Un WAV de 24 bits como float64."""
    import numpy as np
    from scipy.io import wavfile
    return wavfile.read(path)[1].astype(np.float64) / 2 ** 31


def inside(work):
    import numpy as np
    from scipy.io import wavfile
    work = Path(work)
    water = sum(read(work / f"agua-{stem}.wav") for stem in STEMS)
    if np.abs(water - read(work / "agua-agua.wav")).max() > 4 / 2 ** 23:
        raise SystemExit("`agua.wav` no es la suma de `mar`, `letras` y `ola`: las pistas del agua no son de la misma vez")
    water = gorhorn.faded(water, RISE_S, FALL_S)
    musics, leads = {}, {}
    for name in NAMES:
        music = read(work / f"musica-{name}.wav")
        stems = {g: read(work / f"pista-{name}-{g}.wav") for g in intro_musica.GROUPS[name]}
        if np.abs(sum(stems.values()) - music).max() > STEM_SUM:
            raise SystemExit(f"{name}: las pistas por grupo no suman su música: no son de la misma vez")
        musics[name] = gorhorn.faded(music, RISE_S, FALL_S)
        leads[name] = gorhorn.faded(stems[intro_musica.LETTER_VOICE[name]], RISE_S, FALL_S)
    gw, gains = solve(water, musics)
    ruling = {name: loudest(water, music) for name, music in musics.items()}
    water = water * 10 ** (gw / 20)
    wavfile.write(work / "agua.f64.wav", RATE, water)
    report, mixes = {"ganancia_agua_db": round(gw, 4), "candidatas": {}}, {}
    for name, (gm, depth) in gains.items():
        gain = ducking(depth, len(water))[:, None] * 10 ** (gm / 20)
        music, lead = musics[name] * gain, leads[name] * gain
        over, letter = ruling[name]
        wavfile.write(work / f"{name}-musica.f64.wav", RATE, music)
        mixes[name] = water + music
        wavfile.write(work / f"{name}.f64.wav", RATE, mixes[name])
        report["candidatas"][name] = {
            "ganancia_musica_db": round(gm, 4), "agachado_db": round(depth, 4),
            "curva_agachado": [[at, round(-depth * share, 2)] for at, share in DUCK],
            # Lo que limita la música: la rotura que, sin bajar y a la misma ganancia que el agua, más tapa. Al volumen entero lo limita `pico_que_manda`.
            "letra_que_manda": {"letra": LETTERS[letter][0], "marca": LETTERS[letter][1], "musica_sobre_agua_sin_ajustar_db": round(over, 1)},
            "lufs_calculado": round(loudness(mixes[name]), 2), **measures(water, music, lead, pitches(name), musics[name])}
    report["pico_que_manda"] = ruling_peak(mixes)
    (work / "medidas.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))


# --- En el anfitrión -------------------------------------------------------------------------------------------------------------------------

def read_card(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise SystemExit(f"{path}: no se puede leer: {error}") from None


def inputs(water, music):
    """({nombre en `work`: ruta}, fichas, fallos) de las pistas del agua y las dos músicas, comprobadas contra sus fichas."""
    water, music = Path(water) / "pistas", Path(music)
    report, sources, cards = (read_card(water / "medidas.json"), read_card(water / "fuentes.json"), read_card(music / "medidas.json"))
    wrong, found = [], {}
    if report.get("que") != intro_agua.WHAT:
        wrong.append(f"{water / 'medidas.json'}: no es la ficha del agua de intro_agua.py")
    marks = [(r.get("letra"), r.get("marca")) for r in report.get("roturas", [])]
    if marks != list(LETTERS):
        wrong.append(f"{water / 'medidas.json'}: las roturas no caen en las marcas de las letras")
    stamps = {f"agua-{s}": (water / f"{s}.wav", sources.get("piezas", {}).get(s, {}).get("sha256")) for s in (*STEMS, "agua")}
    stamps.update({f"musica-{n}": (music / f"{n}.wav", cards.get("candidatas", {}).get(n, {}).get("sha256")) for n in NAMES})
    unstamped = object()                 # las pistas por grupo: `inside` comprueba que suman la música
    stamps.update({f"pista-{n}-{g}": (music / "pistas" / f"{n}-{g}.wav", unstamped) for n in NAMES for g in intro_musica.GROUPS[n]})
    for key, (path, stamp) in stamps.items():
        if not path.is_file():
            wrong.append(f"{path}: falta")
        elif stamp is not unstamped and procedencia.file_hash(path) != stamp:
            wrong.append(f"{path}: la huella no es la de su ficha")
        elif intro_musica.frames_of(path) != (SIZE, RATE, 2, 24):
            wrong.append(f"{path}: {intro_musica.frames_of(path)} y tiene que ser {(SIZE, RATE, 2, 24)}")
        else:
            found[key] = path
    used = {name: list(piece.get("fuentes", [])) for name, piece in sources.get("piezas", {}).items() if name == "agua"}
    used.update({name: list(cards.get("candidatas", {}).get(name, {}).get("fuentes", [])) for name in NAMES})
    if not all(used.get(k) for k in ("agua", *NAMES)):
        wrong.append("a alguna ficha le faltan las fuentes")
    return found, used, wrong


def stream(path, *what):
    return subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", f"stream={','.join(what)}", "-of", "csv=p=0",
                           str(path)], capture_output=True, text=True, check=True).stdout.strip()


def video_problems(video):
    if not Path(video).is_file():
        return [f"falta el vídeo: {video}"]
    got = stream(video, "r_frame_rate", "nb_frames")
    return [] if got == f"{FPS}/1,{FRAMES}" else [f"{video}: {got} y tiene que ser {FPS}/1,{FRAMES}"]


def outputs():
    """Lo que este módulo deja en `--salida`: lo único que `--rehacer` puede sustituir."""
    return {"pistas", *(f"{n}.mp4" for n in NAMES), *(f"pistas/{n}" for n in (*(f"{t}.wav" for t in TRACKS), "medidas.json", "fuentes.json",
                                                                             "licencia.txt"))}


def own(out):
    try:
        return read_card(out / "pistas" / "medidas.json").get("que") == WHAT
    except (SystemExit, AttributeError):
        return False


def check_folder(out, redo=False):
    """La carpeta de salida: fuera del repo y, si ya tiene algo, solo lo de aquí y con `--rehacer`."""
    sonido.check_outside_repo(out)
    out = Path(out).resolve()
    old = tribu.old_copy(out)
    if old.exists():
        raise SystemExit(f"quedó una copia de un intento anterior en {old}: mírala antes de seguir")
    if not out.exists():
        return out
    if not out.is_dir():
        raise SystemExit(f"{out} existe y no es una carpeta")
    there = {str(p.relative_to(out)): p for p in out.rglob("*")}
    strange = sorted(k for k, p in there.items() if k not in outputs() or p.is_symlink() or not (p.is_dir() if k == "pistas" else p.is_file()))
    if not strange and set(there) - {"pistas"} and not own(out):
        strange = ["pistas/medidas.json"]
    if strange:
        raise SystemExit(f"{out} tiene cosas que no son de intro_faro.py: {', '.join(strange)}")
    if there and not redo:
        raise SystemExit(f"{out} ya tiene la mezcla: con --rehacer se sustituye")
    return out


def run_inside(work):
    subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{work}:{work}", "-v", f"{Path(__file__).resolve().parent}:/p:ro",
                    sonido.IMAGE, "python3", "-I", "/p/intro_faro.py", "dentro", "--trabajo", str(work)], check=True)


def video_md5(path):
    return subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:v:0", "-c", "copy", "-f", "md5", "-"],
                          capture_output=True, text=True, check=True).stdout.strip()


def fill(work, new, used, catalogue, video):
    """Escribe en `new` los vídeos y `pistas/`, con lo que dejó el contenedor en `work`."""
    tracks = new / "pistas"
    tracks.mkdir()
    report = json.loads((work / "medidas.json").read_text())
    wrong = [line for name, got in report["candidatas"].items() for line in problems(name, got)]
    if wrong:
        raise SystemExit("no cumple la ficha:\n- " + "\n- ".join(wrong))
    for track in TRACKS:
        wav = tracks / f"{track}.wav"
        gorhorn.write24(work / f"{track}.f64.wav", wav, 0.0)
        if intro_musica.frames_of(wav) != (SIZE, RATE, 2, 24):
            raise SystemExit(f"{track}: {intro_musica.frames_of(wav)} y tiene que ser {(SIZE, RATE, 2, 24)}")
    card = {"que": WHAT, "limitador": "no hay", "escucha": "sin juzgar de oído", "objetivo_lufs": LUFS, "pico_maximo_dbtp": PEAK,
            "ganancia_agua_db": report["ganancia_agua_db"], "pico_que_manda": report["pico_que_manda"],
            "agua": sonido.loudness(tracks / "agua.wav"), "candidatas": {}}
    video_stamp, pieces = video_md5(video), {}
    for name in NAMES:
        got, wav, out = report["candidatas"][name], tracks / f"{name}.wav", new / f"{name}.mp4"
        arreglos.ffmpeg("-i", video, "-i", wav, "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "320k",
                        "-movflags", "+faststart", out)
        final, aac = sonido.loudness(wav), sonido.loudness(out)
        if final["pico"] > PEAK or aac["pico"] > PEAK:
            raise SystemExit(f"{name}: pico {final['pico']} dBTP y en el mp4 {aac['pico']}; tiene que ser {PEAK} o menos, sin limitador")
        if abs(final["lufs"] - got["lufs_calculado"]) > LUFS_TOLERANCE or final["lufs"] > LUFS + LUFS_TOLERANCE:
            raise SystemExit(f"{name}: {final['lufs']} LUFS, se esperaban {got['lufs_calculado']} y como mucho {LUFS}")
        if video_md5(out) != video_stamp:
            raise SystemExit(f"{out.name}: el vídeo no es el mismo")
        short = round(LUFS - final["lufs"], 1)
        card["candidatas"][name] = {**final, "pico_mp4": aac["pico"], "cedido_db": short if short > LUFS_TOLERANCE else 0.0,
                                    "sha256": procedencia.file_hash(wav), "muestras": SIZE, **got}
        pieces[name] = {"sha256": hashlib.sha256(wav.read_bytes()).hexdigest(), "composicion": procedencia.OWN,
                        "fuentes": list(dict.fromkeys(used["agua"] + used[name]))}
    every = {s for p in pieces.values() for s in p["fuentes"]}
    credit = procedencia.credits(every, catalogue)
    delivery = {"piezas": pieces, "creditos": credit}
    found, _ = procedencia.delivery_problems(delivery, catalogue)
    if found:
        raise SystemExit("procedencia:\n- " + "\n- ".join(found))
    card["creditos"] = credit
    (tracks / "fuentes.json").write_text(json.dumps(delivery, ensure_ascii=False, indent=1) + "\n")
    (tracks / "medidas.json").write_text(json.dumps(card, ensure_ascii=False, indent=1) + "\n")
    listed = efectos.licence(pieces, catalogue).split("\n", 2)[2]
    head = f"Crédito obligatorio: {credit}" if credit else "Sin crédito obligatorio."
    (tracks / "licencia.txt").write_text(f"Intro del faro: agua y música montadas en el taller.\n{head}\n\n{listed}", encoding="utf-8")
    return card


def make(out, redo=False, water=AUDIO / "agua", music=AUDIO / "musica", video=VIDEO, catalogue=None):
    out = check_folder(out, redo)
    video = Path(video).resolve()
    catalogue = catalogue or procedencia.load()
    paths, used, wrong = inputs(water, music)
    wrong += video_problems(video)
    if wrong:
        raise SystemExit("No se puede mezclar:\n- " + "\n- ".join(wrong))
    stamps = {path: procedencia.file_hash(path) for path in (*paths.values(), video)}
    out.parent.mkdir(parents=True, exist_ok=True)
    work, new = Path(tempfile.mkdtemp(dir=out.parent, prefix=".trabajo-")), Path(tempfile.mkdtemp(dir=out.parent, prefix=".nuevas-"))
    try:
        for name, path in paths.items():
            shutil.copyfile(path, work / f"{name}.wav")
            if procedencia.file_hash(work / f"{name}.wav") != stamps[path]:
                raise SystemExit(f"{path} ha cambiado durante la mezcla")
        run_inside(work)
        card = fill(work, new, used, catalogue, video)
        changed = [str(path) for path, stamp in stamps.items() if procedencia.file_hash(path) != stamp]
        if changed:
            raise SystemExit(f"han cambiado durante la mezcla: {', '.join(changed)}")
        new.chmod(0o755)
        check_folder(out, redo)          # otra vez: mientras se montaba puede haber llegado algo ajeno
        tribu.swap(new, out)
        return card
    finally:
        shutil.rmtree(work, ignore_errors=True)
        shutil.rmtree(new, ignore_errors=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("orden", choices=("comprobar", "hacer", "dentro"))
    parser.add_argument("--salida")
    parser.add_argument("--agua", default=str(AUDIO / "agua"))
    parser.add_argument("--musica", default=str(AUDIO / "musica"))
    parser.add_argument("--video", default=str(VIDEO))
    parser.add_argument("--trabajo")
    parser.add_argument("--rehacer", action="store_true", help="sustituye lo que ya haya en --salida")
    args = parser.parse_args(argv)
    if args.orden == "dentro":
        inside(args.trabajo)
        return 0
    if args.orden == "comprobar":
        wrong = inputs(args.agua, args.musica)[2] + video_problems(args.video)
        print("\n".join(wrong) or "Está todo: el agua, las dos músicas y el vídeo.")
        return 1 if wrong else 0
    if not args.salida:
        parser.error("hacer necesita --salida")
    card = make(args.salida, args.rehacer, args.agua, args.musica, args.video)
    for name, got in card["candidatas"].items():
        print(name, json.dumps({k: got[k] for k in ("lufs", "pico", "pico_mp4", "lra", "cedido_db", "ganancia_musica_db", "agachado_db")}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
