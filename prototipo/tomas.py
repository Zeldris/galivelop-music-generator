#!/usr/bin/env python3
"""Genera tomas de música con ACE-Step 1.5 en local, las iguala de volumen y descarta las que no pasan las medidas.

  python3 tomas.py <encargo.json> <carpeta de salida> [semilla ...]

El encargo lleva `nombre` y `peticion` (el JSON de acestep.cpp). Cada toma deja su WAV, su MP3 y su ficha con petición, semilla y medidas.
Las medidas no dicen si la música gusta: eso lo decide quien escucha.
"""
import fcntl
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

BASE = Path.home() / ".local/share/galivelop-audio"
LOCK = Path.home() / ".local/state/galivelop/gpu.lock"
IMAGE = "localhost/galivelop-audio:1"
LUFS, PEAK = -14.0, -1.0
MIN_FREE_GB = 4.0


def free_gb():
    return int(re.search(r"MemAvailable:\s+(\d+)", Path("/proc/meminfo").read_text())[1]) / 1e6


def engine(tool, work, request):
    """Corre una herramienta de acestep.cpp en su contenedor, sin red."""
    cmd = ["podman", "run", "--rm", "--network", "none", "--device", "/dev/dri", "--memory", "7g", "--security-opt", "label=disable",
           "-v", f"{BASE}/src/acestep.cpp:/w:ro", "-v", f"{BASE}/models:/m:ro", "-v", f"{work}:/o", "-w", "/o", IMAGE,
           f"/w/build/{tool}", "--models", "/m", "--request", request]
    start = time.time()
    with open(work / f"{tool}-{Path(request).stem}.log", "w") as log:
        subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=1500)
    return round(time.time() - start, 1)


def ffmpeg(*args):
    return subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-y", *map(str, args)], capture_output=True, text=True, check=True).stderr


def loudness(path):
    out = ffmpeg("-i", path, "-af", "ebur128=peak=true:framelog=quiet", "-f", "null", "-")
    out = out[out.rindex("Summary:"):]
    get = lambda key: float(re.search(key + r":\s+(-?[\d.]+|-inf)", out)[1])
    return {"lufs": get("I"), "pico": get("Peak"), "rango": get("LRA")}


def measure(path, seconds):
    info = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)], capture_output=True, text=True, check=True).stdout)["streams"][0]
    data = loudness(path)
    silences = ffmpeg("-i", path, "-af", "silencedetect=n=-50dB:d=1", "-f", "null", "-")
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", silences)]
    data.update(hz=int(info["sample_rate"]), canales=info["channels"], segundos=round(float(info["duration"]), 1),
                huecos=[round(x, 1) for x in starts if x < seconds - 4])
    return data


def problems(raw, final, seconds):
    """Motivos para descartar una toma; vacío si pasa."""
    bad = []
    if final["hz"] < 48000 or final["canales"] != 2:
        bad.append(f"formato {final['hz']} Hz, {final['canales']} canales")
    if abs(final["lufs"] - LUFS) > 1:
        bad.append(f"volumen {final['lufs']} LUFS")
    if final["pico"] > PEAK + 0.2:
        bad.append(f"pico {final['pico']} dBTP")
    if raw["pico"] > 1:
        bad.append(f"el original satura ({raw['pico']} dBTP)")
    if final["huecos"]:
        bad.append(f"silencios en {final['huecos']}")
    if abs(final["segundos"] - seconds) > 3:
        bad.append(f"dura {final['segundos']} s y se pidieron {seconds}")
    return bad


def master(source, target):
    """Ganancia fija y limitador: un volumen variable movería la mezcla."""
    gain = LUFS - loudness(source)["lufs"]
    ffmpeg("-i", source, "-af", f"volume={gain:.2f}dB,aresample=192000,alimiter=limit=0.84:level=false:attack=5:release=80,aresample=48000",
           "-c:a", "pcm_s24le", target)


def main(argv):
    order = json.loads(Path(argv[0]).read_text())
    out = Path(argv[1]).expanduser()
    seeds = [int(x) for x in argv[2:]] or [1, 2, 3]
    seconds = order["peticion"]["duration"]
    work = BASE / "trabajo" / order["nombre"]
    work.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    with open(LOCK, "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        for seed in seeds:
            name = f"{order['nombre']}-{seed}"
            if (out / f"{name}.wav").exists():
                print(f"{name}: ya existe, no se repite", flush=True)
                continue
            if free_gb() < MIN_FREE_GB:
                sys.exit(f"Solo hay {free_gb():.1f} GB de memoria libre; hacen falta {MIN_FREE_GB}")
            (work / f"{name}-.json").write_text(json.dumps({**order["peticion"], "seed": seed}, ensure_ascii=False))
            times = {"plan": engine("ace-lm", work, f"{name}-.json"), "audio": engine("ace-synth", work, f"{name}-0.json")}
            source = work / f"{name}-00.wav"
            master(source, out / f"{name}.wav")
            ffmpeg("-i", out / f"{name}.wav", "-b:a", "320k", out / f"{name}.mp3")
            raw, final = measure(source, seconds), measure(out / f"{name}.wav", seconds)
            bad = problems(raw, final, seconds)
            card = {"motor": "ACE-Step 1.5 (acestep.cpp), MIT", "peticion": order["peticion"], "semilla": seed, "segundos_de_calculo": times,
                    "original": raw, "final": final, "descartada_por": bad}
            (work / f"{name}.ficha.json").write_text(json.dumps(card, ensure_ascii=False, indent=2))
            print(f"{name}: {'DESCARTADA: ' + '; '.join(bad) if bad else 'pasa las medidas'} | {times} | {final}", flush=True)


if __name__ == "__main__":
    os.umask(0o022)
    main(sys.argv[1:])
