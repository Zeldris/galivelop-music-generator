#!/usr/bin/env python3
"""Genera tomas de música con ACE-Step 1.5 en local, las iguala de volumen y descarta las que no pasan las medidas.

  python3 tomas.py <encargo.json> <carpeta de salida> [semilla ...]

El encargo lleva `nombre` y `peticion` (el JSON de acestep.cpp). Cada toma deja su WAV, su MP3 y su ficha: lo necesario para repetirla
(modelos, motor, peticiones, semillas y masterizado), sus licencias, las huellas de los audios y las medidas. Sin ficha, la toma se rehace.
Las medidas no dicen si la música gusta: eso lo decide quien escucha.
"""
import fcntl
import hashlib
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
SUMS = Path(__file__).resolve().parent.parent / "motor/SHA256SUMS"
MP3_RATE = "320k"
WEIGHTS_LICENSE = ("MIT, según la ficha de https://huggingface.co/Serveurperso/ACE-Step-1.5-GGUF "
                   "(leída el 2026-12-22, docs/research/audio-sistema.md)")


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


def output(*cmd):
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout.strip()


def sha256(path):
    with open(path, "rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def environment():
    """Con qué se genera: va en cada ficha, y se lee antes de calcular nada."""
    source = BASE / "src/acestep.cpp"
    sums = {name: digest for digest, name in (line.split() for line in SUMS.read_text().splitlines() if line.strip())}
    present = sorted(path.name for path in (BASE / "models").glob("*.gguf"))
    if sorted(sums) != present:
        sys.exit(f"Los modelos de {BASE / 'models'} no son los de {SUMS}: {sorted(set(sums) ^ set(present))}")
    return {"motor": "ACE-Step 1.5 (acestep.cpp)",
            "licencias": {"motor": f"{(source / 'LICENSE').read_text().splitlines()[0]} (acestep.cpp)", "pesos": WEIGHTS_LICENSE},
            "modelos": sums,
            "commit_acestep_cpp": output("git", "-C", str(source), "rev-parse", "HEAD"),
            "imagen_podman": {"nombre": IMAGE, "id": output("podman", "image", "inspect", "--format", "{{.Id}}", IMAGE)},
            "ffmpeg": output("ffmpeg", "-version").splitlines()[0]}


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
    """Ganancia fija y limitador: un volumen variable movería la mezcla. Devuelve el filtro aplicado."""
    gain = LUFS - loudness(source)["lufs"]
    chain = f"volume={gain:.2f}dB,aresample=192000,alimiter=limit=0.84:level=false:attack=5:release=80,aresample=48000"
    ffmpeg("-i", source, "-af", chain, "-c:a", "pcm_s24le", target)
    return chain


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
        setup = environment()
        for seed in seeds:
            name = f"{order['nombre']}-{seed}"
            if (out / f"{name}.ficha.json").exists():
                print(f"{name}: ya existe, no se repite", flush=True)
                continue
            if free_gb() < MIN_FREE_GB:
                sys.exit(f"Solo hay {free_gb():.1f} GB de memoria libre; hacen falta {MIN_FREE_GB}")
            # `seed` solo fija el DiT; sin `lm_seed`, ace-lm se inventa una y los códigos cambian.
            request = {"lm_seed": seed, **order["peticion"], "seed": seed}
            (work / f"{name}-.json").write_text(json.dumps(request, ensure_ascii=False))
            planned, source = work / f"{name}-0.json", work / f"{name}-00.wav"
            planned.unlink(missing_ok=True)
            source.unlink(missing_ok=True)
            times = {"plan": engine("ace-lm", work, f"{name}-.json"), "audio": engine("ace-synth", work, planned.name)}
            wav, mp3 = out / f"{name}.wav", out / f"{name}.mp3"
            chain = master(source, wav)
            ffmpeg("-i", wav, "-b:a", MP3_RATE, mp3)
            raw, final = measure(source, seconds), measure(wav, seconds)
            bad = problems(raw, final, seconds)
            card = {**setup, "semilla": seed, "peticion": request, "peticion_de_ace_lm": json.loads(planned.read_text()),
                    "masterizado": {"filtro": chain, "codec": "pcm_s24le", "mp3": MP3_RATE},
                    "huellas_audio": {"original": sha256(source), "wav": sha256(wav), "mp3": sha256(mp3)},
                    "segundos_de_calculo": times, "original": raw, "final": final, "descartada_por": bad}
            text = json.dumps(card, ensure_ascii=False, indent=2)
            (work / f"{name}.ficha.json").write_text(text)
            (out / f"{name}.ficha.json").write_text(text)
            print(f"{name}: {'DESCARTADA: ' + '; '.join(bad) if bad else 'pasa las medidas'} | {times} | {final}", flush=True)


if __name__ == "__main__":
    os.umask(0o022)
    main(sys.argv[1:])
