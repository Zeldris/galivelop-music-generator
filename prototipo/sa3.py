#!/usr/bin/env python3
"""Genera tomas crudas con Stable Audio 3 Medium (sa3.cpp) en local, para comparar su sonido. No descarga nada.

  python3 sa3.py <encargo.json> [semilla ...]

El encargo es una muestra (`"tipo": "muestra"`, 45 s o menos y como mucho la mitad de la pieza, que dura lo que diga `pieza_s`) con `nombre`,
`semillas` y `peticion` (`prompt`, `duration` y, si se quiere, `steps`). Sin los pesos, o con uno que no tenga la huella fijada aquí, se para y dice cuáles (motor/sa3.md). Cada toma deja en
`~/.local/share/galivelop-audio/sa3/crudo/<nombre>/` el WAV tal como sale del motor (44,1 kHz, 16 bits), su registro y su ficha, con el
tiempo y la memoria. No masteriza ni descarta: ni las medidas ni este script dicen si la música gusta.
"""
import fcntl
import json
import os
import re
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

import direccion
import tomas

BASE = Path.home() / ".local/share/galivelop-audio"
SOURCE = BASE / "sa3/sa3.cpp"
MODELS = BASE / "models-sa3"
RAW = BASE / "sa3/crudo"
IMAGE = "localhost/galivelop-sa3:1"
COMMIT = "37b91ddc7416b127111f313593347da5ddd6fffa"
TIMEOUT = 1500
STEPS = 8  # el modelo está destilado para 8 pasos; es también el valor del motor
# Opción de sa3-generate: archivo, bytes y sha256 publicados por Hugging Face en las revisiones de motor/sa3.md.
WEIGHTS = {
    "--tok": ("t5gemma-b-b-ul2-v1.0-vocab.gguf", 13838496,
              "d58ef75568789d5d394a67231c853803bd24778d136aa0d1990210bcdd485d32"),
    "--t5": ("t5gemma-b-b-ul2-encoder-0.3B-v1.0-F16.gguf", 563243808,
             "26d7da5bdbe78b1bd11ac5e4b9b7a20ed43295bdd9eb3c1159b2cee004d9de43"),
    "--cond": ("stable-audio-3-medium-conditioner-v1.0-F32.gguf", 793184,
               "8482cc42559f665db517fd469e0dd073de36071ebbdbe0ef4d38b5392fe6c724"),
    "--dit": ("stable-audio-3-medium-dit-1.5B-v1.0-Q8_0.gguf", 1555418432,
              "12f3d1c0e12bbfe0cb966a0b45538ab8410a50092c1593c9b7617649882b0e5a"),
    "--same": ("stable-audio-3-medium-same-l-v1.0-Q8_0.gguf", 906647296,
               "435bd3c38f964a453e32beab4670699139c23ea013ffc75491fcc7e740e1fc4a"),
}
# De serie, el motor sube el pico a +2 dB y lo aplasta con un limitador. Aquí solo una ganancia fija, para que el WAV de 16 bits no recorte.
OUTPUT_LEVEL = ("--peak-normalize-db", "-3", "--no-limiter")


def read_order(path):
    order = json.loads(Path(path).read_text(encoding="utf-8"))
    request, whole = order.get("peticion") or {}, order.get("pieza_s")
    if not direccion.is_sample(order.get("tipo"), request.get("duration")):
        sys.exit(f'{path}: sa3.py solo hace muestras: `"tipo": "muestra"` y `duration` de {direccion.sample_limit(whole if direccion.is_length(whole) else None)}')
    refused = direccion.whole_problem(path, Path(path).stem, request["duration"])
    if refused:
        sys.exit(refused)
    if not re.fullmatch(r"[\w-]+", str(order.get("nombre", ""))):
        sys.exit(f"{path}: `nombre` solo admite letras, números, guiones y guiones bajos")
    if not isinstance(request.get("prompt"), str) or not request["prompt"].strip():
        sys.exit(f"{path}: falta `prompt` en `peticion`")
    unknown = sorted(set(request) - {"prompt", "duration", "steps"})
    if unknown:
        sys.exit(f"{path}: `peticion` lleva campos que sa3.py no pasa al motor: {', '.join(unknown)}")
    return order


def check_weights():
    """Se para si falta un archivo o no es el publicado. El tamaño va antes que la huella: una descarga a medias se ve al momento."""
    missing = [name for name, _, _ in WEIGHTS.values() if not (MODELS / name).is_file()]
    if missing:
        sys.exit("\n".join([f"Faltan pesos en {MODELS}:", *(f"- {name}" for name in missing),
                            "No se descargan solos: antes, la persona acepta la licencia (motor/sa3.md)."]))
    wrong = [name for name, size, digest in WEIGHTS.values()
             if (MODELS / name).stat().st_size != size or tomas.sha256(MODELS / name) != digest]
    if wrong:
        sys.exit(f"El tamaño o la huella no son los publicados: {', '.join(wrong)}")


def environment():
    check_weights()
    commit = tomas.output("git", "-C", str(SOURCE), "rev-parse", "HEAD")
    if commit != COMMIT:
        sys.exit(f"{SOURCE} está en {commit}, no en {COMMIT}")
    changed = tomas.output("git", "-C", str(SOURCE), "status", "--porcelain", "--untracked-files=no")
    if changed:
        sys.exit(f"{SOURCE} tiene cambios sin commit, y el commit de la ficha no sería lo compilado:\n{changed}")
    build = SOURCE / "build-vulkan"
    binaries = [build / "bin/sa3-generate", *sorted(lib for lib in build.rglob("lib*.so*") if not lib.is_symlink())]
    return {"motor": "Stable Audio 3 Medium (sa3.cpp, Vulkan)",
            "licencias": {"motor": "MIT (sa3.cpp)", "pesos": "Stability AI Community License; codificador, Gemma Terms of Use (motor/sa3.md)"},
            "modelos": {name: digest for name, _, digest in WEIGHTS.values()},
            "commit_sa3_cpp": commit,
            "binarios": {str(path.relative_to(SOURCE)): tomas.sha256(path) for path in binaries},
            "imagen_podman": {"nombre": IMAGE, "id": tomas.output("podman", "image", "inspect", "--format", "{{.Id}}", IMAGE)}}


def command(name, work, request, seed, wav):
    paths = [part for option, (file, _, _) in WEIGHTS.items() for part in (option, f"/m/{file}")]
    return ["podman", "run", "--rm", "--name", name, "--timeout", str(TIMEOUT), "--network", "none", "--device", "/dev/dri",
            "--memory", "7g", "--security-opt", "label=disable",
            "-v", f"{SOURCE}:/w:ro", "-v", f"{MODELS}:/m:ro", "-v", f"{work}:/o", "-w", "/o", IMAGE,
            "/w/build-vulkan/bin/sa3-generate", *paths, "--prompt", request["prompt"], "--duration", str(request["duration"]),
            "--steps", str(request.get("steps", STEPS)), "--seed", str(seed), *OUTPUT_LEVEL, "--out", wav]


def generate(work, request, seed, wav, log):
    """Corre el motor en su contenedor, sin red, y lo quita pase lo que pase. Devuelve los segundos y la memoria."""
    name = f"galivelop-sa3-{uuid.uuid4().hex[:12]}"
    # La GPU usa la memoria del sistema y no cuenta en el contenedor: se mide cuánto baja la libre en toda la máquina.
    before = lowest = tomas.free_gb()
    done = threading.Event()

    def watch():
        nonlocal lowest
        while not done.wait(0.5):
            lowest = min(lowest, tomas.free_gb())
    watcher = threading.Thread(target=watch, daemon=True)
    watcher.start()
    start = time.time()
    try:
        with open(work / log, "w") as file:
            subprocess.run(command(name, work, request, seed, wav), stdout=file, stderr=subprocess.STDOUT, check=True, timeout=TIMEOUT)
    finally:
        seconds = round(time.time() - start, 1)
        done.set()
        watcher.join()
        # Al vencer el plazo o con Ctrl+C muere el cliente de podman, no el contenedor, que seguiría con la GPU.
        removal = subprocess.run(["podman", "rm", "-f", "-t", "0", name], capture_output=True, text=True)
        if removal.returncode:
            failed = sys.exc_info()[1]
            earlier = f"\nAntes había fallado el motor: {failed!r}" if failed else ""
            sys.exit(f"No se ha podido quitar el contenedor {name}, que puede seguir con la GPU: {removal.stderr.strip()}{earlier}")
    return seconds, {"libre_antes": round(before, 2), "libre_minima": round(lowest, 2), "bajada": round(before - lowest, 2)}


def backends(log):
    """En qué se ha calculado. Sin GPU, sa3.cpp sigue en CPU: esa toma no vale para medir ni comparar."""
    lines = sorted(set(re.findall(r"^\[sa3\] backend: .*$", log.read_text(errors="replace"), re.M)))
    if not lines or any("Vulkan" not in line for line in lines):
        sys.exit(f"{log} no dice que se haya calculado con Vulkan: {lines}")
    return lines


def main(argv):
    if not argv:
        sys.exit(__doc__)
    order = read_order(argv[0])
    request = order["peticion"]
    seeds = [int(x) for x in argv[1:]] or order.get("semillas") or [1, 2]
    setup = environment()
    work = RAW / order["nombre"]
    work.mkdir(parents=True, exist_ok=True)
    tomas.LOCK.parent.mkdir(parents=True, exist_ok=True)
    with open(tomas.LOCK, "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        for seed in seeds:
            name = f"{order['nombre']}-{seed}"
            wav, card_path = work / f"{name}.wav", work / f"{name}.ficha.json"
            if card_path.exists() and json.loads(card_path.read_text())["peticion"] != request:
                sys.exit(f"{card_path} es de otra petición: el encargo ha cambiado. Usa otro `nombre`")
            if card_path.exists() and wav.exists():
                print(f"{name}: ya existe, no se repite", flush=True)
                continue
            if tomas.free_gb() < tomas.MIN_FREE_GB:
                sys.exit(f"Solo hay {tomas.free_gb():.1f} GB de memoria libre; hacen falta {tomas.MIN_FREE_GB}")
            new, log = work / f"{name}.nuevo.wav", f"{name}.log"
            new.unlink(missing_ok=True)
            seconds, memory = generate(work, request, seed, new.name, log)
            used = backends(work / log)
            if not new.is_file():
                sys.exit(f"El motor ha acabado sin dejar {new}; mira {work / log}")
            card = {**setup, "semilla": seed, "peticion": request, "pasos": request.get("steps", STEPS), "nivel_de_salida": OUTPUT_LEVEL,
                    "huella_wav": tomas.sha256(new), "backends": used, "segundos_de_calculo": seconds, "memoria_gb": memory}
            # La ficha va la última: un corte no deja ninguna sin su audio.
            card_path.unlink(missing_ok=True)
            os.replace(new, wav)
            tomas.write_atomic(card_path, json.dumps(card, ensure_ascii=False, indent=2))
            print(f"{name}: {seconds} s | memoria {memory} | {wav}", flush=True)


if __name__ == "__main__":
    os.umask(0o022)
    main(sys.argv[1:])
