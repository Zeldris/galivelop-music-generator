#!/usr/bin/env python3
"""Genera tomas de música con ACE-Step 1.5 en local, las iguala de volumen y descarta las que no pasan las medidas.

  python3 tomas.py <encargo.json> <carpeta de salida> [semilla ...]

El encargo lleva `nombre` y `peticion` (el JSON de acestep.cpp). Salvo una muestra (`"tipo": "muestra"`, 45 s o menos y como mucho la mitad de la pieza, que dura lo
que diga `pieza_s`), pide su hoja de Dirección y llevar en `muestra` el id de la elegida (`direccion.py`). Cada toma deja su WAV, su MP3 y su ficha: lo necesario para repetirla
(modelos, motor, peticiones, semillas, dispositivo y masterizado), sus licencias, las huellas de los audios y las medidas. Una toma sin
su WAV o su ficha se rehace, y lo que hubiera no se toca hasta tener la nueva; si solo le falta el MP3, se saca del WAV, siempre que este
siga siendo el de la ficha. Las que no pasan las medidas van a `descartadas/`, dentro de la carpeta de salida: no se ofrecen. Si el encargo ha cambiado desde la ficha (la de salida o su copia de trabajo), se para.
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
import uuid
from pathlib import Path

import direccion

BASE = Path.home() / ".local/share/galivelop-audio"
LOCK = Path.home() / ".local/state/galivelop/gpu.lock"
IMAGE = "localhost/galivelop-audio:1"
LUFS, PEAK = -14.0, -1.0
MIN_FREE_GB = 4.0
SUMS = Path(__file__).resolve().parent.parent / "motor/SHA256SUMS"
MP3_RATE = "320k"
DEVICE = "Vulkan0"  # con --device, acestep.cpp falla en vez de calcular en CPU sin avisar
TIMEOUT = 1500
WEIGHTS_LICENSE = ("MIT, https://huggingface.co/Serveurperso/ACE-Step-1.5-GGUF; el codificador de texto, Qwen3-Embedding 0.6B, Apache-2.0 "
                   "(comprobadas el 2026-12-30: `ace-step` en prototipo/fuentes.json y motor/README.md)")


def free_gb():
    return int(re.search(r"MemAvailable:\s+(\d+)", Path("/proc/meminfo").read_text())[1]) / 1e6


def engine(tool, work, request):
    """Corre una herramienta de acestep.cpp en su contenedor, sin red, y lo quita pase lo que pase."""
    # Al vencer el plazo o con Ctrl+C muere el cliente de podman, no el contenedor, que seguiría con la GPU.
    name = f"galivelop-{tool}-{uuid.uuid4().hex[:12]}"
    cmd = ["podman", "run", "--rm", "--name", name, "--timeout", str(TIMEOUT), "--network", "none", "--device", "/dev/dri",
           "--memory", "7g", "--security-opt", "label=disable",
           "-v", f"{BASE}/src/acestep.cpp:/w:ro", "-v", f"{BASE}/models:/m:ro", "-v", f"{work}:/o", "-w", "/o", IMAGE,
           f"/w/build/{tool}", "--models", "/m", "--request", request, "--device", DEVICE]
    start = time.time()
    try:
        with open(log_path(tool, work, request), "w") as log:
            subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=TIMEOUT)
    finally:
        # Con uno que ya se ha quitado solo (`--rm`), `rm -f` sale en 0.
        removal = subprocess.run(["podman", "rm", "-f", "-t", "0", name], capture_output=True, text=True)
        if removal.returncode:
            failed = sys.exc_info()[1]
            before = f"\nAntes había fallado el motor: {failed!r}" if failed else ""
            sys.exit(f"No se ha podido quitar el contenedor {name}, que puede seguir con la GPU: {removal.stderr.strip()}{before}")
    return round(time.time() - start, 1)


def log_path(tool, work, request):
    return work / f"{tool}-{Path(request).stem}.log"


def backends(tool, work, request):
    """Las líneas del registro que dicen en qué se ha calculado."""
    lines = re.findall(r"^\[Load\] .* backend: .*$", log_path(tool, work, request).read_text(errors="replace"), re.M)
    if not lines:
        sys.exit(f"{log_path(tool, work, request)} no dice en qué dispositivo se ha calculado")
    return lines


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
    wrong = [name for name in present if sha256(BASE / "models" / name) != sums[name]]
    if wrong:
        sys.exit(f"La huella no es la de {SUMS}: {', '.join(wrong)}")
    changed = output("git", "-C", str(source), "status", "--porcelain", "--untracked-files=no")
    if changed:
        sys.exit(f"{source} tiene cambios sin commit, y el commit de la ficha no sería lo compilado:\n{changed}")
    build = source / "build"
    binaries = [build / "ace-lm", build / "ace-synth", *sorted(lib for lib in build.glob("libggml*.so*") if not lib.is_symlink())]
    return {"motor": "ACE-Step 1.5 (acestep.cpp)",
            "licencias": {"motor": f"{(source / 'LICENSE').read_text().splitlines()[0]} (acestep.cpp)", "pesos": WEIGHTS_LICENSE},
            "modelos": sums,
            "commit_acestep_cpp": output("git", "-C", str(source), "rev-parse", "HEAD"),
            "binarios": {str(path.relative_to(source)): sha256(path) for path in binaries},
            "dispositivo": DEVICE,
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


def write_atomic(path, text):
    """Un corte no puede dejar un JSON a medias en su sitio."""
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text)
    os.replace(temporary, path)


def main(argv):
    order = json.loads(Path(argv[0]).read_text())
    out = Path(argv[1]).expanduser()
    rejected = out / "descartadas"
    seeds = [int(x) for x in argv[2:]] or [1, 2, 3]
    seconds = order["peticion"]["duration"]
    # Con códigos, el Motor saca de ellos la duración, no de `duration`: una muestra podría salir entera.
    if order.get("tipo") == "muestra" and order["peticion"].get("audio_codes"):
        sys.exit("Una muestra no puede llevar `audio_codes` en `peticion`: el Motor sacaría de ellos la duración, no de `duration`")
    # Antes de crear nada, coger la GPU o escribir audio: sin Dirección elegida por la persona solo se generan muestras.
    refused = direccion.refusal(argv[0], Path(argv[0]).stem, seconds, order.get("tipo"))
    if refused:
        sys.exit(refused)
    work = BASE / "trabajo" / order["nombre"]
    work.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    with open(LOCK, "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        setup = environment()
        for seed in seeds:
            name = f"{order['nombre']}-{seed}"
            files = [f"{name}.{suffix}" for suffix in ("wav", "mp3", "ficha.json")]
            folder = rejected if (rejected / files[2]).exists() else out
            wav, mp3, card_path = (folder / file for file in files)
            # `seed` solo fija el DiT; sin `lm_seed`, ace-lm se inventa una y los códigos cambian. Sin wav24, el motor da MP3.
            request = {"lm_seed": seed, **order["peticion"], "seed": seed, "output_format": "wav24"}
            saved = work / f"{name}.ficha.json"
            # La carpeta de trabajo es la misma para todas las de salida: otra carpeta no salvaría lo que hay en ella.
            for path in (out / files[2], rejected / files[2], saved):
                if path.exists() and json.loads(path.read_text())["peticion"] != request:
                    sys.exit(f"{path} es de otra petición: el encargo ha cambiado. Usa otro `nombre`")
            new_wav, new_mp3 = (out / f"{name}.nuevo.{suffix}" for suffix in ("wav", "mp3"))
            if card_path.exists() and wav.exists():
                if mp3.exists():
                    print(f"{name}: ya existe, no se repite", flush=True)
                    continue
                card = json.loads(card_path.read_text())
                if sha256(wav) != card["huellas_audio"]["wav"]:
                    sys.exit(f"{wav} no casa con su huella de {card_path}: no se pisa. Apártalo para rehacer la toma")
                ffmpeg("-i", wav, "-b:a", MP3_RATE, new_mp3)
                card["huellas_audio"]["mp3"] = sha256(new_mp3)
                text = json.dumps(card, ensure_ascii=False, indent=2)
                # Aquí la Ficha va antes: falta el MP3, y borrarla haría recalcular y pisar el WAV tras un corte.
                write_atomic(saved, text)
                write_atomic(card_path, text)
                os.replace(new_mp3, mp3)
                print(f"{name}: rehecho solo el MP3", flush=True)
                continue
            if free_gb() < MIN_FREE_GB:
                sys.exit(f"Solo hay {free_gb():.1f} GB de memoria libre; hacen falta {MIN_FREE_GB}")
            # El motor nombra sus salidas por la petición: con otro nombre no pisa las de una toma anterior.
            asked, planned, source = (work / f"{name}_nuevo-{end}" for end in (".json", "0.json", "00.wav"))
            asked.write_text(json.dumps(request, ensure_ascii=False))
            planned.unlink(missing_ok=True)
            source.unlink(missing_ok=True)
            times = {"plan": engine("ace-lm", work, asked.name), "audio": engine("ace-synth", work, planned.name)}
            used = {tool: backends(tool, work, req) for tool, req in (("ace-lm", asked.name), ("ace-synth", planned.name))}
            chain = master(source, new_wav)
            ffmpeg("-i", new_wav, "-b:a", MP3_RATE, new_mp3)
            raw, final = measure(source, seconds), measure(new_wav, seconds)
            bad = problems(raw, final, seconds)
            card = {**setup, "semilla": seed, "peticion": request, "peticion_de_ace_lm": json.loads(planned.read_text()),
                    "masterizado": {"filtro": chain, "codec": "pcm_s24le", "mp3": MP3_RATE},
                    "huellas_audio": {"original": sha256(source), "wav": sha256(new_wav), "mp3": sha256(new_mp3)},
                    "backends": used, "segundos_de_calculo": times, "original": raw, "final": final, "descartada_por": bad}
            text = json.dumps(card, ensure_ascii=False, indent=2)
            # Se quitan las Fichas antes de sustituir el audio, y las nuevas van las últimas: un corte no deja ninguna junto a otro audio.
            target, other = (rejected, out) if bad else (out, rejected)
            target.mkdir(exist_ok=True)
            wav, mp3, card_path = (target / file for file in files)
            for path in (out / files[2], rejected / files[2]):
                path.unlink(missing_ok=True)
            saved.unlink(missing_ok=True)
            for new, place in ((asked, work / f"{name}-.json"), (planned, work / f"{name}-0.json"),
                                (source, work / f"{name}-00.wav"), (new_wav, wav), (new_mp3, mp3)):
                os.replace(new, place)
            # Lo que un corte dejó de esta Toma en la otra carpeta ya no es suyo.
            for file in files[:2]:
                (other / file).unlink(missing_ok=True)
            write_atomic(saved, text)
            write_atomic(card_path, text)
            print(f"{name}: {'DESCARTADA: ' + '; '.join(bad) if bad else 'pasa las medidas'} | {times} | {final}", flush=True)


if __name__ == "__main__":
    os.umask(0o022)
    main(sys.argv[1:])
