#!/usr/bin/env python3
"""El montaje de la apertura de Tarkor, P-hfva98 (GVMG-94): una o dos músicas de 36,6 s con la voz, la tormenta y los dibujos, para la Escucha.

  python3 apertura.py comprobar --tormenta <wav> --musica <nombre>=<wav> [--musica …] [--voz <carpeta>] [--dibujos <carpeta>]
  python3 apertura.py hacer --salida <carpeta> --tormenta <wav> --musica <nombre>=<wav> [--musica …] [--voz <carpeta>] [--dibujos <carpeta>] [--rehacer]

`hacer` se niega si la imagen, la voz o los efectos no están cerrados en `materiales` de la hoja de Dirección.

No es una entrega: elige la persona. En la raíz de `--salida`, fuera del repo, solo `1-<nombre>.mp4` y `2-<nombre>.mp4`; en `pistas/`, la música ya
automatizada, la mezcla, la mezcla sin voz y las fichas. La tormenta y cada música son WAV de 48 kHz, 24 bits, estéreo y las muestras exactas de la
apertura, con su `fuentes.json` al lado; la música, a cero en el sitio del grito. Los tiempos, en `apertura_tiempos.py`; la dirección, en
`docs/tasks/P-hfva98.md`.

La voz no se toca: la música y la tormenta se bajan antes de cada frase y vuelven tras ella, por los tiempos conocidos y sin compresor. La ganancia de cada
tramo sale de medir, es una sola en todo el tramo (lo que crece dentro sigue creciendo) y bajo la voz recorta más de 200 Hz a 4 kHz que en los extremos.
De un tramo a otro se crece hasta el final, que es el único máximo. Sin limitador: un tramo con un golpe que
no cabe se queda más bajo, y se dice. Aquí no hay ni una frase del guion.
"""
import argparse
import json
import math
import re
import shutil
import subprocess
import sys
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))     # dentro de la imagen se corre con -I
import arreglos  # noqa: E402
import defectos  # noqa: E402
import direccion  # noqa: E402
import eco  # noqa: E402
import procedencia  # noqa: E402
import sonido  # noqa: E402
import tribu  # noqa: E402
from apertura_tiempos import ECHO_END, FALL, IMAGES, PHRASES, SCREAM, SECONDS, VOICE, VOICE_STOPS  # noqa: E402

RATE = sonido.RATE
SHEET = Path(__file__).resolve().parent.parent / "encargos/P-hfva98.direccion.json"
FRAMES = round(SECONDS * RATE)                      # 1.756.800: lo que duran la música, la tormenta y la mezcla
VOICE_SLACK_S = 0.05                                # lo que un WAV de la voz puede pasarse del final de su párrafo
VOICE_FOLDER = Path.home() / ".local/share/galivelop-voice/proyectos/portal/escucha/entrega-2026-12-30-tarkor-apertura/elegida"
PICTURES = Path.home() / "Desktop/images-social/galivelop/Tarkor/2027-01"
PICTURE = {"hondonada": "tarkor-1-hondonada.png", "nino": "tarkor-2-gorhorn-nino.png", "hoy": "tarkor-3-gorhorn-hoy.png"}
LABELS = ((*FALL, "aquí cae de rodillas"), (SCREAM[0], ECHO_END, "aquí van el grito y su eco"))
VIDEO_SIZE, FPS = (1920, 1080), 30
MOST = 2                                            # la persona no quiere escuchar más de dos

# Lo que se busca en cada clase de tramo, en LU respecto a la voz: (menos, más, a lo que se apunta). Bajo una frase, respecto a esa frase; en lo demás,
# respecto a toda la voz. Los márgenes de las frases, las pausas y lo que suena solo son los de `docs/ddd.md`, § 4; los de la entrada, criterio propio.
MUSIC = {"entrada": (-7.0, -2.0, -4.0), "frase": (-13.0, -10.0, -12.0), "pausa": (-4.0, 2.0, None), "pausa corta": (None, None, -4.0), "sola": (0.0, 3.0, None)}
# Las pausas y lo que suena solo crecen a lo largo de la pieza: el único máximo es el último tramo.
AIMS = {"tras la frase 1": -3.0, "tras la frase 2": 0.0, "tras la frase 3": -2.0, "tras la frase 5": 1.5, "tras la frase 6": -0.5, "tras la frase 8": 0.5,
        "tras la frase 9": 1.0, "tras la frase 10": 3.0}
UNDER_END_LU = 0.5                                  # si el final no llega a lo suyo, lo que los demás se quedan por debajo de él
STORM = {"entrada": (-1.0, 1.0, 0.0), "frase": (None, -15.0, -17.0)}        # en la entrada manda ella; luego es algo lejano, sin mínimo
STORM_LOW = {"frase 1": -22.0, "frase 2": -22.0}    # salvo en la escena 1, que es suya
REJECTED = ("viento-ulula", "soplido-silbido")      # el ulular y el silbido con los que la persona rechazó la primera tormenta (2026-12-31)
STORM_ELSEWHERE = {"pausa": -6.0, "pausa corta": -6.0, "sola": -6.0, "grito": -20.0}      # fuera de ahí solo se baja, si pasa de esto
SHORT_S = 0.7                                       # una pausa más corta no tiene objetivo: apenas da tiempo a volver
DOWN_S, UP_S = 0.2, 0.35                            # lo que tarda en bajar antes de una frase y en volver tras ella
TIGHT_DOWN_S, TIGHT_UP_S = 0.15, 0.3                # y donde no cabe lo de arriba
EXTREMES_DB = 5.0                                   # lo que se recorta de menos por debajo de 150 Hz y por encima de 6 kHz bajo la voz
MIDDLE = ((150, 200), (4000, 6000))                 # Hz en los que la banda del medio entra y sale
LIFT_DB = 12.0                                      # lo que se puede levantar un tramo respecto a la música entera igualada a la voz
SHORT_LIFT_DB = 3.0
SLACK_LU = 0.2                                      # entre lo calculado por bloques y lo medido en el audio
# Lo que la voz queda, como poco, por encima de la música y la tormenta juntas en cada frase: criterio propio.
VOICE_OVER_LU = 10.0                                # en todo
VOICE_OVER_PRESENCE_LU = 8.0                        # y de 1 a 4 kHz, donde se entienden las consonantes
FINAL_LUFS, SAME_LU = -16.0, 0.3                    # sonoridad de las dos mezclas, y lo que se pueden separar
MIX_PEAK = -1.5                                     # dBTP como mucho, también en el mp4; si no cabe, bajan las dos a la vez
PEAK_SPARE = 0.2                                    # lo que se deja de más: el medidor redondea a 0,1 y el AAC se mueve un poco
FIT_SPARE = 0.4                                     # y lo que se deja al ajustar cada tramo, que se mide antes de codificar
STORM_IN_S, MUSIC_IN_S, OUT_S = 0.02, 0.002, 0.12   # entradas (la de la música, corta: puede empezar con un golpe) y salida
PRESENCE = ((900, 1100), (3800, 4200))              # Hz en los que entra y sale esa banda
BLOCK = 480                                         # 10 ms: el paso con el que se calculan las ganancias
KINDS = ("musica", "sin-voz", "mezcla")            # las pistas de cada muestra
FLOOR = -70.0                                       # LUFS de lo que no suena


# --- Los tramos --------------------------------------------------------------------------------------------------------------------------------

def stretches():
    """Toda la apertura en tramos seguidos: {nombre, clase, desde, hasta, mide}. `mide`: los segundos en los que se mide.

    Una pausa que lleva dentro un hueco entre párrafos es de la clase «sola» y se mide en ese hueco. Tras la caída, el sitio del grito llega hasta la frase
    siguiente: lo que la música adelante ahí entra ya con la ganancia de la frase."""
    alone = ((VOICE[1][1], VOICE[2][0]), (VOICE_STOPS, SCREAM[0] - 0.1), (VOICE[3][1], VOICE[4][0]), (VOICE[4][1], SECONDS))
    out = [{"nombre": "entrada", "clase": "entrada", "desde": 0.0, "hasta": PHRASES[0][0], "mide": (0.0, PHRASES[0][0])}]
    following = [start for start, _ in PHRASES[1:]] + [SECONDS]
    for number, ((start, end), after) in enumerate(zip(PHRASES, following), 1):
        out.append({"nombre": f"frase {number}", "clase": "frase", "desde": start, "hasta": end, "mide": (start, end)})
        inside = next((span for span in alone if end - 0.05 <= span[0] and span[1] <= after), None)
        stop = SCREAM[0] if end < SCREAM[0] < after else after
        kind = "sola" if inside else "pausa" if after - end > SHORT_S else "pausa corta"
        out.append({"nombre": f"tras la frase {number}", "clase": kind, "desde": end, "hasta": stop, "mide": inside or (end, stop)})
        if stop < after:
            out.append({"nombre": "grito", "clase": "grito", "desde": stop, "hasta": after, "mide": (SCREAM[0], ECHO_END)})
    return out


def ramps(parts):
    """[(empieza, acaba)] de cada paso de un tramo al siguiente: antes de una frase se baja, y tras ella se vuelve."""
    out = []
    for before, after in zip(parts, parts[1:]):
        at, room = after["desde"], (before if after["clase"] == "frase" else after)
        tight = room["hasta"] - room["desde"] < DOWN_S + UP_S
        down, up = (TIGHT_DOWN_S, TIGHT_UP_S) if tight else (DOWN_S, UP_S)
        out.append((at - down, at) if after["clase"] == "frase" else (at, at + up))
    return out


def curve(values, parts, seconds):
    """Los dB en cada uno de esos segundos, que van en orden: un valor fijo por tramo y, entre uno y otro, medio coseno, que no hace clic."""
    import numpy as np
    out = np.full(len(seconds), float(values[0]))
    for (start, end), one, two in zip(ramps(parts), values, values[1:]):
        first, last = np.searchsorted(seconds, (start, end))
        out[first:last] = one + (two - one) * (0.5 - 0.5 * np.cos(np.pi * (seconds[first:last] - start) / (end - start)))
        out[last:] = two
    return out


# --- Señal (numpy y scipy) --------------------------------------------------------------------------------------------------------------------

def banded(x, low, high):
    """Lo de `x` entre esas dos rampas de Hz, sin mover la fase; con `x` menos esto se tiene el resto, y la suma es el original."""
    import numpy as np
    from scipy.fft import irfft, next_fast_len, rfft, rfftfreq
    size = next_fast_len(len(x) + RATE, real=True)            # un segundo de más: lo del final no da la vuelta al principio
    freqs = rfftfreq(size, 1 / RATE)

    def rise(start, end):
        return 0.5 - 0.5 * np.cos(np.pi * np.clip((freqs - start) / (end - start), 0, 1))
    mask = rise(*low) * (1 - rise(*high))
    return irfft(rfft(x, size, axis=0) * mask[:, None], size, axis=0)[:len(x)]


def weighted(x):
    """`x` con la ponderación K de ITU-R BS.1770-4, a 48 kHz."""
    from scipy.signal import lfilter
    x = lfilter((1.53512485958697, -2.69169618940638, 1.19839281085285), (1, -1.69065929318241, 0.73248077421585), x, axis=0)
    return lfilter((1, -2, 1), (1, -1.99004745483398, 0.99007225036621), x, axis=0)


def powers(one, two=None):
    """La energía de cada bloque de 10 ms, sumados los dos canales; con dos señales, la de su producto."""
    import numpy as np
    product = (one * (one if two is None else two)).sum(1)
    return product.reshape(-1, BLOCK).sum(1) / BLOCK


def level(blocks, *spans):
    """LUFS de unos segundos, sin puerta: son tramos cortos. `blocks`, de `powers` sobre lo ya ponderado."""
    import numpy as np
    part = np.concatenate([blocks[round(a * RATE / BLOCK):round(b * RATE / BLOCK)] for a, b in spans])
    mean = float(part.mean())
    return max(FLOOR, -0.691 + 10 * float(np.log10(mean))) if mean > 1e-12 else FLOOR


def integrated(blocks):
    """LUFS de una pista entera con las dos puertas de BS.1770-4: ventanas de 400 ms cada 100."""
    import numpy as np
    total = np.concatenate(([0.0], np.cumsum(blocks)))
    power = np.maximum((total[40:] - total[:-40])[::10] / 40, 1e-12)
    loud = power[-0.691 + 10 * np.log10(power) > FLOOR]
    if not len(loud):
        return FLOOR
    return -0.691 + 10 * float(np.log10(loud[loud > loud.mean() / 10].mean()))


def true_peak(x):
    """dBTP de un trozo: el pico entre muestras se busca alrededor de la más alta de cada canal."""
    import numpy as np
    from scipy.signal import resample_poly
    top = 1e-6
    for side in x.T:
        at = int(np.abs(side).argmax())
        near = side[max(0, at - 512):at + 512]
        top = max(top, float(np.abs(near).max()), float(np.abs(resample_poly(near, 4, 1)).max()))
    return 20 * float(np.log10(top))


def extremes(values, parts):
    """Los dB de los graves y los agudos: bajo una frase se quedan hasta `EXTREMES_DB` por encima del medio, sin pasar de lo que suena a los lados."""
    out = list(values)
    for i, part in enumerate(parts):
        if part["clase"] == "frase":
            around = min(values[j] for j in (i - 1, i + 1) if parts[j]["clase"] != "grito")
            out[i] = max(values[i], min(values[i] + EXTREMES_DB, around))
    return out


class Bands:
    """Una pista partida en el medio y los extremos, con lo que hace falta para saber cuánto sonará con unas ganancias sin volver a tocarla."""

    def __init__(self, x):
        import numpy as np
        self.x, self.middle = x, banded(x, *MIDDLE)
        k = weighted(self.middle), weighted(x - self.middle)
        self.power = powers(k[0]), powers(k[0], k[1]), powers(k[1])
        self.at = (np.arange(len(x) // BLOCK) + 0.5) * BLOCK / RATE
        self.whole = level(self.power[0] + 2 * self.power[1] + self.power[2], (0, SECONDS))

    def blocks(self, values, parts):
        middle, sides = (10 ** (curve(v, parts, self.at) / 20) for v in (values, extremes(values, parts)))
        return middle ** 2 * self.power[0] + 2 * middle * sides * self.power[1] + sides ** 2 * self.power[2]

    def played(self, values, parts, start=0.0, end=SECONDS):
        import numpy as np
        first, last = round(start * RATE), round(end * RATE)
        seconds = np.arange(first, last) / RATE
        middle, sides = (10 ** (curve(v, parts, seconds) / 20)[:, None] for v in (values, extremes(values, parts)))
        return self.middle[first:last] * middle + (self.x[first:last] - self.middle[first:last]) * sides


ROUNDS = 25                                         # cada vuelta corrige lo que aún falta; las rampas atan unos tramos con otros


def music_gains(bands, parts, wanted, limits=None):
    """(dB de cada tramo, nombres de los que no llegan porque están escritos casi mudos). `wanted`: LUFS a los que se apunta, o None; `limits`, los dB que
    cada tramo no puede pasar por su pico."""
    base = max(wanted_level for wanted_level in wanted if wanted_level is not None) - bands.whole
    top = [base + (SHORT_LIFT_DB if part["clase"] == "pausa corta" else LIFT_DB) for part in parts]
    values = [base] * len(parts)
    for _ in range(ROUNDS):
        blocks = bands.blocks(values, parts)
        values = [value if aim is None else min(limit, peak, value + aim - level(blocks, part["mide"]))
                  for value, aim, limit, peak, part in zip(values, wanted, top, limits or [math.inf] * len(parts), parts)]
        for i, part in enumerate(parts):
            if part["clase"] == "grito":
                values[i] = values[i + 1]
    capped = [part["nombre"] for value, limit, part in zip(values, top, parts) if value >= limit - 1e-6 and part["clase"] not in ("pausa corta", "grito")]
    return values, capped


FITS = 12


def fitted(bands, parts, wanted, lows, rest, quiet):
    """(dB de cada tramo, {por qué no llega: tramos}): los de `music_gains`, más lo que hay que bajar para que la mezcla quepa a `FINAL_LUFS` sin limitador.

    `lows`: LUFS de los que no se baja un tramo para dejar el final por encima; `rest`, la voz y la tormenta sumadas; `quiet`, su energía por bloques.
    Bajo una frase no se mira el pico: ahí lo pone la voz."""
    aims, limits, own = list(wanted), [math.inf] * len(parts), [i for i, part in enumerate(parts) if part["clase"] not in ("frase", "grito")]
    peaks, behind = set(), set()
    for _ in range(FITS):
        values, mute = music_gains(bands, parts, aims, limits)
        blocks = bands.blocks(values, parts)
        ceiling, settled = MIX_PEAK - FIT_SPARE - FINAL_LUFS + integrated(blocks + quiet), True
        for i in own:
            start, end = parts[i]["desde"], parts[i]["hasta"]
            over = true_peak(bands.played(values, parts, start, end) + rest[round(start * RATE):round(end * RATE)]) - ceiling
            if over > 0.05:
                limits[i], settled = values[i] - over, False
                peaks.add(i)
        end = level(blocks, parts[-1]["mide"])
        for i in own[:-1]:
            aim = min(wanted[i], max(lows[i], end - UNDER_END_LU))
            if aim < aims[i] - 0.05:
                aims[i], settled = aim, False
                behind.add(i)
        if settled:
            break
    return values, {"casi mudos": mute, "por su pico": [parts[i]["nombre"] for i in sorted(peaks)],
                    "por el final": [parts[i]["nombre"] for i in sorted(behind - peaks)]}


def storm_gains(bands, parts, wanted):
    """dB de cada tramo de la tormenta: su nivel lo fija la entrada, y desde ahí solo se baja donde pasa de lo que toca. Si ya cede sola, no se toca."""
    values = [wanted[0] - level(bands.blocks([0.0] * len(parts), parts), parts[0]["mide"])] * len(parts)
    for _ in range(ROUNDS):
        blocks = bands.blocks(values, parts)
        base = values[0] + wanted[0] - level(blocks, parts[0]["mide"])
        values = [base] + [min(base, value + aim - level(blocks, part["mide"])) for value, aim, part in zip(values[1:], wanted[1:], parts[1:])]
    return values


def edged(x, start, end=OUT_S):
    import numpy as np
    x, into = x.copy(), round(start * RATE)
    x[:into] *= (0.5 - 0.5 * np.cos(np.pi * np.arange(into) / into))[:, None]
    return eco.faded(x, (SECONDS - end, SECONDS))


def speech(layers):
    """La voz entera: cada párrafo en su segundo."""
    import numpy as np
    out = np.zeros((FRAMES, 2))
    for wav, at in layers:
        x, start = sonido.load(wav)[1], round(at * RATE)
        out[start:start + len(x)] += x[:FRAMES - start]
    return out


def rows(parts, said, music, storm, gains, storm_db):
    """La tabla por tramo, medida en lo que de verdad suena. `said`, `music` y `storm`, la energía por bloques."""
    whole, out = level(said, *PHRASES), []
    for i, part in enumerate(parts):
        kind, span = part["clase"], part["mide"]
        voice = level(said, span) if kind == "frase" else whole
        mine, wind = level(music, span), level(storm, span)
        goal = MUSIC.get(kind, (None, None, None))
        air = STORM.get(kind, (None, STORM_ELSEWHERE.get(kind)))
        air = (STORM_LOW.get(part["nombre"], air[0]), air[1])
        out.append({"tramo": part["nombre"], "clase": kind, "desde_s": round(span[0], 2), "hasta_s": round(span[1], 2), "voz_lufs": round(voice, 1),
                    "musica_lufs": round(mine, 1), "musica_respecto_a_la_voz_lu": round(mine - voice, 1) + 0.0, "objetivo_musica_lu": list(goal[:2]),
                    "la_musica_apunta_a_lu": AIMS.get(part["nombre"], goal[2]),
                    "tormenta_lufs": round(wind, 1), "tormenta_respecto_a_la_voz_lu": round(wind - voice, 1), "objetivo_tormenta_lu": list(air[:2]),
                    "ganancia_musica_db": round(gains[i], 1), "ganancia_tormenta_db": round(storm_db[i], 1)})
    return out


def inside(work):
    """Dentro de la imagen: automatiza la tormenta y cada música, y deja en `work` las sumas a 32 bits, sin nivelar, y lo medido."""
    import numpy as np
    from scipy.io import wavfile
    work = Path(work)
    order = json.loads((work / "encargo.json").read_text())
    parts = stretches()
    voice = speech([(work / name, at) for name, at in order["voz"]])
    said, clear = powers(weighted(voice)), powers(weighted(banded(voice, *PRESENCE)))
    whole = level(said, *PHRASES)
    near = [level(said, part["mide"]) if part["clase"] == "frase" else whole for part in parts]
    bands = Bands(sonido.load(work / "tormenta.wav")[1])
    storm_db = storm_gains(bands, parts, [v + (STORM[p["clase"]][2] if p["clase"] in STORM else STORM_ELSEWHERE[p["clase"]]) for v, p in zip(near, parts)])
    storm = edged(bands.played(storm_db, parts), STORM_IN_S)
    wind, rest = powers(weighted(storm)), voice + storm
    wanted = [None if p["clase"] == "grito" else v + AIMS.get(p["nombre"], MUSIC[p["clase"]][2]) for v, p in zip(near, parts)]
    least = [MUSIC.get(p["clase"], (None,))[0] for p in parts]
    lows = [-math.inf if low is None else v + low for v, low in zip(near, least)]

    def one(name):
        bands = Bands(edged(sonido.load(work / f"{name}.wav")[1], MUSIC_IN_S))
        gains, short = fitted(bands, parts, wanted, lows, rest, said + wind)
        music = bands.played(gains, parts)
        music[round(SCREAM[0] * RATE):round(ECHO_END * RATE)] = 0         # ya venía a cero: esto quita lo que deja el filtro, por debajo de los 24 bits
        bed = music + storm
        table = rows(parts, said, powers(weighted(music)), wind, gains, storm_db)
        under, under_clear = powers(weighted(bed)), powers(weighted(banded(bed, *PRESENCE)))
        for row, part in zip(table, parts):
            if part["clase"] == "frase":
                row["voz_sobre_el_lecho_lu"] = round(level(said, part["mide"]) - level(under, part["mide"]), 1)
                row["voz_sobre_el_lecho_1_4khz_lu"] = round(level(clear, part["mide"]) - level(under_clear, part["mide"]), 1)
            peak = np.abs((bed + voice)[round(part["desde"] * RATE):round(part["hasta"] * RATE)]).max()
            row["pico_de_la_mezcla_dbfs"] = round(20 * float(np.log10(max(peak, 1e-6))), 1)
        mix = bed + voice
        for kind, x in (("musica", music), ("sin-voz", bed), ("mezcla", mix)):
            wavfile.write(work / f"{name}-{kind}.f32.wav", RATE, x.astype(np.float32))
        lost = 10 * float(np.log10(np.mean(mix ** 2) / max(np.mean(mix.mean(1) ** 2), 1e-12)))
        return {"tramos": table, "sin_llegar": short, "pierde_en_mono_db": round(lost, 1)}
    with ThreadPoolExecutor(MOST) as pool:
        report = dict(zip(order["musicas"], pool.map(one, order["musicas"])))
    (work / "medidas.json").write_text(json.dumps(report, ensure_ascii=False))


# --- En el anfitrión: lo que llega de fuera -----------------------------------------------------------------------------------------------------

def pcm_of(path, what):
    """Los bytes de un WAV de fuera, o un fallo que dice cuál es y qué le pasa."""
    if not Path(path).is_file():
        raise SystemExit(f"falta {what}: {path}")
    try:
        return eco.read_pcm(Path(path))
    except (wave.Error, EOFError) as error:
        raise SystemExit(f"{what}: {path} no es un WAV que se pueda leer ({error})") from None


def check_track(path, what):
    """El contrato de la tormenta y de cada música: 48 kHz, 24 bits, estéreo y las muestras exactas de la apertura."""
    frames = len(pcm_of(path, what)) // 6
    if frames != FRAMES:
        raise SystemExit(f"{what}: {path} tiene {frames} muestras y tienen que ser {FRAMES} ({SECONDS} s)")


def track_sources(wav, what, catalogue):
    """Las grabaciones que lleva la tormenta o una música, según el `fuentes.json` que está junto a su WAV y que tiene que ser el de ese WAV."""
    card = Path(wav).parent / "fuentes.json"
    if not card.is_file():
        raise SystemExit(f"{what}: falta {card}: sin él no se sabe qué grabaciones lleva")
    stamp = procedencia.file_hash(wav)
    try:
        pieces = [p for p in json.loads(card.read_text())["piezas"].values() if p.get("sha256") == stamp]
        found = [list(p["fuentes"]) for p in pieces]
    except (ValueError, KeyError, TypeError, AttributeError):
        raise SystemExit(f"{what}: {card} no se puede leer como ficha de procedencia") from None
    if not found:
        raise SystemExit(f"{what}: la huella de {card} no es la de {Path(wav).name}")
    if not found[0]:
        raise SystemExit(f"{what}: {card} no dice qué grabaciones lleva")
    works = {str(p.get("composicion")) for p in pieces} - {procedencia.OWN}
    if works:
        raise SystemExit(f"{what}: {card} dice que su composición es «{', '.join(sorted(works))}», y aquí solo se monta música «{procedencia.OWN}»")
    unknown = [str(source) for source in found[0] if source not in catalogue["fuentes"]]
    if unknown:
        raise SystemExit(f"{what}: {card} nombra fuentes que no están en el catálogo: {', '.join(unknown)}")
    return found[0]


def check_storm_sources(sources):
    """La tormenta que la persona rechazó no vuelve a entrar."""
    bad = [source for source in sources if source in REJECTED]
    if bad:
        raise SystemExit(f"la tormenta: lleva {', '.join(bad)}, y la persona rechazó ese ulular o silbido el 2026-12-31: usa la nueva, hecha sin ellos")


def top_between(wav, start, end):
    """El valor más alto de un WAV entre dos segundos, en pasos de 24 bits."""
    data = eco.read_pcm(wav)[round(start * RATE) * 6:round(end * RATE) * 6]
    return max(map(abs, eco.samples_of(data))) // 256


def check_scream(path, what):
    """La música no suena en el sitio del grito y su eco."""
    if top_between(path, SCREAM[0], ECHO_END):
        raise SystemExit(f"{what}: {path} suena entre {SCREAM[0]:g} y {ECHO_END:g} s, el sitio del grito: ahí tiene que estar a cero")


def voice_layers(folder):
    """[(wav, segundo en que entra)] de los párrafos, comprobados con su SHA256SUMS y que cada uno acaba donde acaba su párrafo."""
    folder = Path(folder)
    sums = folder / "SHA256SUMS"
    if not sums.is_file():
        raise SystemExit(f"falta {sums}: sin él no se sabe si la voz es la elegida")
    said = {line.split()[1].lstrip("*"): line.split()[0] for line in sums.read_text().splitlines() if len(line.split()) == 2}
    out = []
    for number, (start, end) in VOICE.items():
        wav = folder / f"{number:02d}.wav"
        seconds = len(pcm_of(wav, "la voz")) / 6 / RATE
        if said.get(wav.name) != procedencia.file_hash(wav):
            raise SystemExit(f"la voz: {wav} no coincide con SHA256SUMS")
        if start + seconds > end + VOICE_SLACK_S:
            raise SystemExit(f"la voz: {wav.name} acaba en {start + seconds:.2f} s y su párrafo acaba en {end:g}")
        out.append((wav, start))
    return out


def named_musics(given):
    """{nombre: ruta} de los `--musica <nombre>=<wav>`: una o dos, y distintas."""
    out = {}
    for text in given:
        name, sign, path = text.partition("=")
        if not sign or not path or not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name):
            raise SystemExit(f"--musica {text}: tiene que ser <nombre>=<wav>, con el nombre en minúsculas, cifras y guiones")
        if name == "tormenta" or name.startswith("voz-"):
            raise SystemExit(f"--musica: «{name}» es el nombre de otra pista del montaje: elige otro")
        if name in out:
            raise SystemExit(f"--musica: «{name}» está dos veces")
        out[name] = Path(path).expanduser()
    if not 1 <= len(out) <= MOST:
        raise SystemExit(f"--musica: se montan de una a {MOST}, y hay {len(out)}")
    return out


def picture_files(folder):
    paths = [(Path(folder) / PICTURE[name], start) for name, start in IMAGES.items()]
    lost = [str(p) for p, _ in paths if not p.is_file()]
    if lost:
        raise SystemExit("faltan dibujos: " + ", ".join(lost))
    return paths


# --- En el anfitrión: el montaje ------------------------------------------------------------------------------------------------------------------

def check_targets(name, measured):
    """Los avisos de una mezcla: lo que se queda fuera por cómo está escrita la música. Lo demás que se salga es un fallo de aquí."""
    warnings, short = [], measured["sin_llegar"]
    why = {**{tramo: f"está escrita casi muda y no se levanta más de {LIFT_DB:g} dB" for tramo in short["casi mudos"]},
           **{tramo: "por su pico, un golpe muy por encima de lo que suena alrededor" for tramo in short["por su pico"]},
           **{tramo: "el final no llega a lo suyo y tiene que quedar por encima" for tramo in short["por el final"]}}
    for row in measured["tramos"]:
        (low, high), got, aim = row["objetivo_musica_lu"], row["musica_respecto_a_la_voz_lu"], row["la_musica_apunta_a_lu"]
        said = f"{name}, {row['tramo']} ({row['desde_s']:g}-{row['hasta_s']:g} s): la música queda a {got:g} LU de la voz"
        if high is not None and got > high + SLACK_LU:
            raise SystemExit(f"{said} y como mucho tiene que quedar a {high:g}")
        if row["tramo"] in why:
            if got < aim - SLACK_LU:
                warnings.append(f"{said} y no a {aim:g}: {why[row['tramo']]}. Es cosa de la partitura")
        elif low is not None and got < low - SLACK_LU:
            raise SystemExit(f"{said} y como poco tiene que quedar a {low:g}")
    *before, end = measured["tramos"]
    top = max(before, key=lambda row: row["musica_lufs"])
    if end["musica_lufs"] <= top["musica_lufs"]:
        raise SystemExit(f"{name}: el final suena a {end['musica_lufs']:g} LUFS y «{top['tramo']}», a {top['musica_lufs']:g}: el máximo de la pieza es el final"
                         + (f" ({why[end['tramo']]})" if end["tramo"] in why else ""))
    return warnings


def check_storm(rows):
    """La tormenta es la misma en todas las mezclas: un solo aviso con todo lo que le falta, y un fallo si pasa de lo suyo."""
    low = []
    for row in rows:
        (least, most), got = row["objetivo_tormenta_lu"], row["tormenta_respecto_a_la_voz_lu"]
        if most is not None and got > most + SLACK_LU:
            raise SystemExit(f"la tormenta, {row['tramo']}: queda a {got:g} LU de la voz y como mucho tiene que quedar a {most:g}")
        if least is not None and got < least - SLACK_LU:
            low.append(f"{row['tramo']}, a {got:g} (como poco, {least:g})")
    return ["la tormenta queda baja respecto a la voz, y no se sube: " + "; ".join(low)] if low else []


def check_voice_over(name, measured):
    """La voz se entiende por encima de la música y la tormenta juntas en cada frase."""
    for row in measured["tramos"]:
        if row["clase"] != "frase":
            continue
        for key, floor, where in (("voz_sobre_el_lecho_lu", VOICE_OVER_LU, "en todo"),
                                  ("voz_sobre_el_lecho_1_4khz_lu", VOICE_OVER_PRESENCE_LU, "de 1 a 4 kHz")):
            if row[key] < floor:
                raise SystemExit(f"{name}, {row['tramo']}: la voz queda {row[key]:g} LU por encima de la música y la tormenta {where} y tienen que ser "
                                 f"{floor:g} o más")


def write24(source, wav, gain):
    """El WAV acabado: comprueba que dura lo exacto."""
    arreglos.ffmpeg("-i", source, "-af", f"volume={gain:.4f}dB:precision=double", "-ar", RATE, "-c:a", "pcm_s24le", wav)
    frames = len(eco.read_pcm(wav)) // 6
    if frames != FRAMES:
        raise SystemExit(f"{wav.name}: {frames} muestras y tienen que ser {FRAMES}")


def clean(wav):
    """Ni clics ni cortes en lo que se ha automatizado y sumado."""
    quiet = [{"desde_s": SCREAM[0], "hasta_s": ECHO_END, "tipo": "cero"}]
    found, _ = defectos.defect_problems(wav, {"silencios": quiet, "final": "cola"}, eco.read_pcm(wav), None)
    if found:
        raise SystemExit(f"{wav.name}: " + "; ".join(found))


def picture(paths, folder, out):
    """Los dibujos, cada uno desde su segundo, y los rótulos de lo que aún falta. Sin sonido, y el mismo para todas."""
    width, height = VIDEO_SIZE
    args, chains = [], []
    ends = [*(start for _, start in paths[1:]), SECONDS]
    for i, ((path, start), end) in enumerate(zip(paths, ends)):
        args += ["-loop", 1, "-framerate", FPS, "-t", round(end - start, 3), "-i", path]
        chains.append(f"[{i}:v]scale={width}:{height}:force_original_aspect_ratio=increase:flags=lanczos,crop={width}:{height},setsar=1,format=yuv420p[v{i}]")
    texts = []
    for i, (start, end, label) in enumerate(LABELS):
        file = Path(folder) / f"rotulo-{i}.txt"
        file.write_text(label, encoding="utf-8")
        texts.append(f"drawtext=fontfile={eco.FONT}:textfile={file}:expansion=none:fontsize=54:fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=24:"
                     f"x=(w-text_w)/2:y=h-190:enable='gte(t,{start})*lt(t,{end})'")
    chains.append("".join(f"[v{i}]" for i in range(len(paths))) + f"concat=n={len(paths)}:v=1:a=0,{','.join(texts)}[v]")
    arreglos.ffmpeg(*args, "-filter_complex", ";".join(chains), "-map", "[v]", "-c:v", "libx264", "-preset", "veryfast", "-crf", 18, "-pix_fmt", "yuv420p",
                    "-r", FPS, "-t", SECONDS, out)


def outputs(names):
    """Todo lo que escribe la orden, desde `--salida`."""
    return {"pistas", "pistas/medidas.json", "pistas/fuentes.json", *(f"{i}-{n}.mp4" for i, n in enumerate(names, 1)),
            *(f"pistas/{n}-{kind}.wav" for n in names for kind in KINDS)}


def check_gate(sample=None):
    """La puerta de `direccion.py` entera (la elección y los materiales) para la apertura y sus músicas. `hueste.py` y `leyenda.py` dicen de qué
    muestra nacen: una rechazada no se rehace porque lleguen la imagen y los efectos."""
    refused = direccion.script_refusal(SHEET, sample)
    if refused:
        raise SystemExit(refused)


def check_folder(out, names, redo=False):
    """`--salida` se sustituye entera: fuera del repo y solo con lo de esta orden."""
    sonido.check_outside_repo(out)
    if Path(out).is_symlink():
        raise SystemExit(f"{out} es un enlace: da la carpeta de verdad en --salida")
    out = Path(out).resolve()
    old = tribu.old_copy(out)
    if old.exists():
        raise SystemExit(f"quedó una copia de un intento anterior en {old}: mírala antes de seguir")
    if not out.exists():
        return
    if not out.is_dir():
        raise SystemExit(f"{out} existe y no es una carpeta: elige otra en --salida")
    there = {str(p.relative_to(out)) for p in out.rglob("*")}
    foreign = sorted(there - outputs(names))
    if foreign:
        raise SystemExit(f"en {out} hay cosas que no son de apertura.py ({', '.join(foreign)}): elige otra carpeta en --salida")
    if there and not redo:
        raise SystemExit(f"en {out} ya hay muestras: para sustituirlas, --rehacer")


def check_inputs(voice, storm, musics, pictures):
    """(párrafos, dibujos, {pista: sus grabaciones}). Todo lo que puede faltar se mira antes de tocar nada."""
    layers, paths, catalogue = voice_layers(voice), picture_files(pictures), procedencia.load()
    tracks = {"tormenta": (storm, "la tormenta"), **{name: (wav, f"la música «{name}»") for name, wav in musics.items()}}
    sources = {}
    for name, (wav, what) in tracks.items():
        check_track(wav, what)
        sources[name] = track_sources(wav, what, catalogue)
        if name in musics:
            check_scream(wav, what)
        else:
            check_storm_sources(sources[name])
    if len({procedencia.file_hash(wav) for wav in musics.values()}) < len(musics):
        raise SystemExit("--musica: las dos son el mismo audio")
    if not eco.FONT.is_file():
        raise SystemExit(f"falta la letra para el vídeo: {eco.FONT}")
    return layers, paths, sources


def make(out, storm, musics, voice=VOICE_FOLDER, pictures=PICTURES, redo=False):
    """Monta `musics` ({nombre: wav}) y sustituye `out` entera."""
    check_gate()
    check_folder(out, musics, redo)
    layers, paths, sources = check_inputs(voice, storm, musics, pictures)
    out = Path(out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    with eco.temporary(out.parent, ".trabajo-") as work, eco.temporary(out.parent, ".nuevas-") as new:
        for wav, name in ((storm, "tormenta"), *((wav, name) for name, wav in musics.items()), *((wav, f"voz-{wav.stem}") for wav, _ in layers)):
            shutil.copyfile(wav, work / f"{name}.wav")
        drawn = [(work / f"dibujo-{i}{path.suffix}", start) for i, (path, start) in enumerate(paths)]
        for (path, _), (copy, _) in zip(paths, drawn):
            shutil.copyfile(path, copy)
        order = {"voz": [(f"voz-{wav.stem}.wav", at) for wav, at in layers], "musicas": list(musics)}
        (work / "encargo.json").write_text(json.dumps(order))
        subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{work}:{work}", "-v", f"{Path(__file__).resolve().parent}:/p:ro",
                        sonido.IMAGE, "python3", "-I", "/p/apertura.py", "dentro", "--trabajo", str(work)], check=True)
        # (qué es, cómo se llama fuera, la copia que se ha montado): la huella es la de lo que suena, aunque el original cambie entretanto
        outside = [("voz", wav.name, work / f"voz-{wav.name}") for wav, _ in layers]
        outside += [("dibujo", path.name, copy) for (path, _), (copy, _) in zip(paths, drawn)] + [("tormenta", Path(storm).name, work / "tormenta.wav")]
        outside += [("musica", wav.name, work / f"{name}.wav") for name, wav in musics.items()]
        card = fill(work, new, list(musics), sources, drawn, outside)
        new.chmod(0o755)
        check_folder(out, musics, redo)        # otra vez: en lo que dura el cálculo puede haber llegado algo ajeno
        tribu.swap(new, out)
    return card


def coded(source, gain, out):
    """El sonido del mp4."""
    arreglos.ffmpeg("-i", source, "-af", f"volume={gain:.4f}dB:precision=double", "-ar", RATE, "-c:a", "aac", "-b:a", "320k", out)


def shared_level(work, names):
    """{nombre: dB} que deja las mezclas igual de fuertes: a `FINAL_LUFS`, o las dos por debajo si el pico de una no cabe, en el WAV o en el mp4."""
    room = []
    raw = {name: sonido.loudness(work / f"{name}-mezcla.f32.wav") for name in names}
    for name in names:
        gain = min(FINAL_LUFS - raw[name]["lufs"], MIX_PEAK - raw[name]["pico"])
        coded(work / f"{name}-mezcla.f32.wav", gain, work / f"{name}-ensayo.m4a")
        peak = max(raw[name]["pico"], sonido.loudness(work / f"{name}-ensayo.m4a")["pico"] - gain)
        room.append(raw[name]["lufs"] + MIX_PEAK - PEAK_SPARE - peak)
    level_of_all = min(FINAL_LUFS, *room)
    return {name: level_of_all - raw[name]["lufs"] for name in names}


def fill(work, new, names, sources, paths, outside):
    """Escribe en `new` las pistas, los vídeos y las fichas, con lo que dejó el contenedor en `work`."""
    tracks = new / "pistas"
    tracks.mkdir()
    report, warnings = json.loads((work / "medidas.json").read_text()), []
    warnings += check_storm(report[names[0]]["tramos"])
    for name in names:
        warnings += check_targets(name, report[name])
        check_voice_over(name, report[name])
    gains, image = shared_level(work, names), work / "imagen.mp4"
    for name in names:
        for kind in KINDS:
            write24(work / f"{name}-{kind}.f32.wav", tracks / f"{name}-{kind}.wav", gains[name])
    with ThreadPoolExecutor(2) as pool:              # dos a la vez: cada una ocupa cientos de MB
        list(pool.map(clean, [tracks / f"{name}-{kind}.wav" for name in names for kind in KINDS]))
    picture(paths, work, image)
    pieces, measured = {}, {}
    for number, name in enumerate(names, 1):
        mix, video = tracks / f"{name}-mezcla.wav", new / f"{number}-{name}.mp4"
        coded(work / f"{name}-mezcla.f32.wav", gains[name], work / f"{name}.m4a")
        arreglos.ffmpeg("-i", image, "-i", work / f"{name}.m4a", "-map", "0:v", "-map", "1:a", "-c", "copy", "-t", SECONDS, "-movflags", "+faststart", video)
        final, video_peak = sonido.loudness(mix), sonido.loudness(video)["pico"]
        if max(final["pico"], video_peak) > MIX_PEAK:
            raise SystemExit(f"{mix.name}: el pico, {final['pico']} dBTP y {video_peak} en el mp4, pasa de {MIX_PEAK}")
        measured[name] = {"mezcla": {**final, "pico_mp4": video_peak}, "sin_voz": sonido.loudness(tracks / f"{name}-sin-voz.wav"),
                          "pierde_en_mono_db": report[name]["pierde_en_mono_db"], "ganancia_final_db": round(gains[name], 2), "tramos": report[name]["tramos"]}
        for kind in KINDS:
            wav = tracks / f"{name}-{kind}.wav"
            carried = [*sources[name], *(s for s in sources["tormenta"] if kind != "musica" and s not in sources[name])]
            pieces[wav.stem] = {"sha256": procedencia.file_hash(wav), "fuentes": carried, "composicion": procedencia.OWN}
    loud = [sample["mezcla"]["lufs"] for sample in measured.values()]
    if max(loud) - min(loud) > SAME_LU:
        raise SystemExit(f"las dos mezclas no suenan igual de fuertes: {loud} LUFS")
    if max(loud) < FINAL_LUFS - SAME_LU:
        tops = {name: max(report[name]["tramos"], key=lambda row: row["pico_de_la_mezcla_dbfs"])["tramo"] for name in names}
        warnings.append(f"las mezclas quedan a {max(loud):g} LUFS y no a {FINAL_LUFS:g}: sin limitador, el pico de {MIX_PEAK:g} dBTP no deja más. Lo más alto: "
                        + ", ".join(f"{name}, {tramo}" for name, tramo in tops.items()))
    delivery = provenance(pieces, outside)
    card = {"que_es": "Muestras para decidir de oído. No es una entrega: las cifras son hechos, no calidad.", "limitador": "no hay", "muestras": FRAMES,
            "lufs_de_los_tramos": "antes de la ganancia final, que mueve todo a la vez", "avisos": warnings, "candidatas": measured}
    (tracks / "fuentes.json").write_text(json.dumps(delivery, ensure_ascii=False, indent=1) + "\n")
    (tracks / "medidas.json").write_text(json.dumps(card, ensure_ascii=False, indent=1) + "\n")
    return card


def provenance(pieces, outside):
    """La ficha de procedencia de lo que se escribe, comprobada."""
    catalogue = procedencia.load()
    used = {source for piece in pieces.values() for source in piece["fuentes"]}
    delivery = {"piezas": pieces, "creditos": procedencia.credits(used, catalogue)}
    found, _ = procedencia.delivery_problems(delivery, catalogue)
    if found:
        raise SystemExit("procedencia:\n- " + "\n- ".join(found))
    delivery["licencias"] = {s: {k: entry[k] for k in ("nombre", "autor", "url", "licencia")} for s, entry in catalogue["fuentes"].items() if s in used}
    delivery["de_fuera"] = [{"que": what, "archivo": name, "sha256": procedencia.file_hash(copy)} for what, name, copy in outside]
    delivery["nota"] = "Las licencias de lo de fuera van en la ficha de quien lo hizo: aquí solo se sabe qué archivo se usó."
    return delivery


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("orden", choices=("comprobar", "hacer", "dentro"))
    parser.add_argument("--salida")
    parser.add_argument("--tormenta", help=f"WAV de 48 kHz, 24 bits, estéreo y {FRAMES} muestras, con su fuentes.json al lado")
    parser.add_argument("--musica", action="append", default=[], metavar="NOMBRE=WAV", help=f"igual que la tormenta; de una a {MOST}")
    parser.add_argument("--voz", default=str(VOICE_FOLDER), help="carpeta con 01.wav a 04.wav y su SHA256SUMS")
    parser.add_argument("--dibujos", default=str(PICTURES))
    parser.add_argument("--trabajo")
    parser.add_argument("--rehacer", action="store_true", help="sustituye lo que ya haya en --salida")
    args = parser.parse_args(argv)
    if args.orden == "dentro":
        inside(args.trabajo)
        return 0
    if not args.tormenta or (args.orden == "hacer" and not args.salida):
        parser.error("hacer necesita --salida y --tormenta" if args.orden == "hacer" else "comprobar necesita --tormenta")
    musics = named_musics(args.musica)
    if args.orden == "comprobar":
        check_inputs(args.voz, args.tormenta, musics, args.dibujos)
        print("Está todo: la música, la tormenta, la voz y los dibujos.")
        return 0
    card = make(args.salida, args.tormenta, musics, args.voz, args.dibujos, args.rehacer)
    for name, sample in card["candidatas"].items():
        print(name, json.dumps({k: v for k, v in sample.items() if k != "tramos"}, ensure_ascii=False))
        for row in sample["tramos"]:
            print(f"  {row['tramo']:<16} pico {row['pico_de_la_mezcla_dbfs']:+5.1f}  "
                  f"voz {row['voz_lufs']:6.1f}  música {row['musica_respecto_a_la_voz_lu']:+6.1f} {row['objetivo_musica_lu']}  "
                  f"tormenta {row['tormenta_respecto_a_la_voz_lu']:+6.1f} {row['objetivo_tormenta_lu']}")
    for warning in card["avisos"]:
        print(f"aviso: {warning}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
