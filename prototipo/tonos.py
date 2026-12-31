#!/usr/bin/env python3
"""Busca en una grabación de viento los tonos estrechos que se sostienen o se deslizan: lo que la persona oyó como gaviotas en la tormenta de P-hfva98.

  python3 tonos.py <wav>        segundos y Hz de cada tono; sale en 1 si hay alguno y en 2 si es demasiado corto para medirlo

Un tono es un pico de 400 a 4000 Hz que sobresale más de `PROMINENCE_DB` de la mediana de lo que tiene alrededor durante más de `HOLD_S` seguidos. El viento
ancho no tiene ninguno; la tormenta rechazada, decenas. No dice si el viento es bueno: solo que no silba. Necesita numpy y scipy; si este Python no los
tiene, corre con el de los tests (`correr_tests.py`).
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

LOW_HZ, HIGH_HZ = 400, 4000
PROMINENCE_DB, HOLD_S = 10.0, 0.15
SLIDE = 1.06                         # más de un semitono entre lo más grave y lo más agudo: se desliza, y es peor
FLOOR_DBFS = -95.0                   # por debajo no se oye; absoluto, para que un principio fuerte no esconda un silbido en lo más callado
WORK_RATE = 12000                    # basta para 4 kHz
WINDOW, HOP, PADDED = 768, 120, 1536       # 64 ms cada 10 ms
AROUND_HZ = 250                      # la mediana local, a cada lado
STEP_HZ, HOLES = 128, 1              # lo que puede moverse un tono de una trama a otra (una gaviota recorre 900 Hz en 0,15 s), y las tramas que puede faltar
SHORTEST_S = 2 * WINDOW / WORK_RATE
RELAUNCHED = "GVMG_TONOS_RELANZADO"


def spectrum(x, rate):
    """(segundos, Hz, dBFS) de la potencia de los canales juntos, a `WORK_RATE`."""
    import numpy as np
    from math import gcd
    from scipy.signal import resample_poly, stft
    x = np.asarray(x, dtype=float)
    x = x[:, None] if x.ndim == 1 else x
    shared = gcd(int(rate), WORK_RATE)
    x = resample_poly(x, WORK_RATE // shared, int(rate) // shared, axis=0)
    freqs, seconds, bins = stft(x, WORK_RATE, nperseg=WINDOW, noverlap=WINDOW - HOP, nfft=PADDED, axis=0, boundary=None)
    return seconds, freqs, 10 * np.log10((np.abs(bins) ** 2).sum(1) + 1e-20)


def local_floor(power, bins):
    """La mediana de `bins` frecuencias alrededor de cada una, con las tramas de cuatro en cuatro para no tardar."""
    import numpy as np
    from scipy.ndimage import median_filter
    blocks = np.stack([power[:, i:i + 4].mean(1) for i in range(0, power.shape[1], 4)], 1)
    return np.repeat(median_filter(blocks, size=(bins, 1)), 4, axis=1)[:, :power.shape[1]]


def find(x, rate):
    """Los tonos, del más largo al más corto: [{segundos, hz, dura_s, prominencia_db, desliza}]."""
    import numpy as np
    if len(x) < rate * SHORTEST_S:
        raise ValueError(f"dura {len(x) / rate * 1000:.0f} ms y hacen falta {SHORTEST_S * 1000:.0f} para buscar tonos")
    seconds, freqs, power = spectrum(x, rate)
    width = freqs[1]
    keep = freqs <= HIGH_HZ + AROUND_HZ
    above = power[keep] - local_floor(power[keep], 2 * round(AROUND_HZ / width) + 1)
    power = power[keep]
    first, last, near = round(LOW_HZ / width), round(HIGH_HZ / width), round(STEP_HZ / width)
    done, active = [], []
    for frame in range(power.shape[1]):
        column = power[:, frame]
        loud = first + np.flatnonzero((above[first:last, frame] > PROMINENCE_DB) & (column[first:last] > FLOOR_DBFS))
        peaks = [int(i) for i in loud if column[i] == column[max(i - near, 0):i + near + 1].max()]
        going = []
        for track in active:
            close = [i for i in peaks if abs(i - track[-1][1]) <= near]
            if close:
                peak = min(close, key=lambda i: abs(i - track[-1][1]))
                peaks.remove(peak)
                track.append((frame, peak, above[peak, frame]))
                going.append(track)
            elif frame - track[-1][0] <= HOLES:
                going.append(track)
            else:
                done.append(track)
        active = going + [[(frame, i, above[i, frame])] for i in peaks]
    found = []
    for track in done + active:
        lasts = (track[-1][0] - track[0][0]) * HOP / WORK_RATE
        if lasts <= HOLD_S:
            continue
        low, high = (float(freqs[pick(i for _, i, _ in track)]) for pick in (min, max))
        found.append({"segundos": [round(float(seconds[track[i][0]]), 2) for i in (0, -1)], "hz": [round(low), round(high)], "dura_s": round(lasts, 2),
                      "prominencia_db": round(float(np.mean([p for *_, p in track])), 1), "desliza": high / low > SLIDE})
    return sorted(found, key=lambda tone: -tone["dura_s"])


def line(tone):
    (start, end), (low, high) = tone["segundos"], tone["hz"]
    return f"{start:.2f}-{end:.2f} s, {low}-{high} Hz, {tone['prominencia_db']} dB sobre lo de alrededor" + (", se desliza" if tone["desliza"] else "")


def summary(tones):
    """Lo que se guarda en una ficha de medidas."""
    return {"cuantos": len(tones), "se_deslizan": sum(t["desliza"] for t in tones), "segundos_en_total": round(sum(t["dura_s"] for t in tones), 2),
            "peores": tones[:5]}


def read(path):
    """(muestras, frecuencia) de un WAV de 16, 24 o 32 bits."""
    from scipy.io import wavfile
    rate, x = wavfile.read(path)
    return (x / float(2 ** (8 * x.dtype.itemsize - 1)) if x.dtype.kind == "i" else x), rate


def relaunch(args):
    """Corre con el Python de los tests, una sola vez, y devuelve su código."""
    import correr_tests
    python, complete = correr_tests.interpreter()
    if not complete or os.environ.get(RELAUNCHED):
        raise SystemExit("tonos.py necesita numpy y scipy: cómo se instalan, al principio de correr_tests.py")
    command = [python, str(Path(__file__).resolve()), args.wav, *(["--json"] if args.json else [])]
    return subprocess.run(command, env={**os.environ, RELAUNCHED: "1"}).returncode


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("wav")
    parser.add_argument("--json", action="store_true", help="el resumen, para una ficha")
    args = parser.parse_args(argv)
    try:
        import numpy, scipy  # noqa: F401, E401
    except ImportError:
        return relaunch(args)
    try:
        tones = find(*read(args.wav))
    except ValueError as error:
        parser.error(f"{args.wav}: {error}")
    if args.json:
        print(json.dumps(summary(tones), ensure_ascii=False, indent=1))
    else:
        print("\n".join(map(line, tones)) or "Sin tonos.")
        if tones:
            print(f"{len(tones)} tonos, {sum(t['desliza'] for t in tones)} se deslizan: suena a silbido.")
    return 1 if tones else 0


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.exit(main())
