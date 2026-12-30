# Motor: ACE-Step 1.5 con acestep.cpp

Ya montado en esta máquina, en `~/.local/share/galivelop-audio/` (fuera de git):

- `src/acestep.cpp`: [repo](https://github.com/ServeurpersoCom/acestep.cpp) en el commit `dea01b490beb0a58dfd6d4b8d37bfb8392236176`, compilado con Vulkan
  el 2026-12-22 (`build/ace-lm` y `build/ace-synth`).
- `models/`: cuatro archivos GGUF (4,4 GB) de [Serveurperso/ACE-Step-1.5-GGUF](https://huggingface.co/Serveurperso/ACE-Step-1.5-GGUF), con la huella
  comprobada contra `SHA256SUMS`. Desde el 2026-12-24 es un enlace a la SD (`/run/media/deck/SD128/galivelop/galivelop-music-generator/models`), que tiene que estar montada.
- Imagen de podman `localhost/galivelop-audio:1`, hecha con el `Containerfile` de esta carpeta.

**Licencia de los pesos** (comprobada en su fuente el 2026-12-30, GVMG-7): MIT, con su `LICENSE` en el repo de los GGUF y en la ficha del
[modelo original](https://huggingface.co/ACE-Step/Ace-Step1.5). El codificador de texto, [Qwen3-Embedding 0.6B](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B),
es Apache-2.0. Commit y huellas: `ace-step` en `prototipo/fuentes.json`; `python3 prototipo/procedencia.py disco` mira que los pesos instalados sean esos.

Para rehacerlo:

```bash
D=~/.local/share/galivelop-audio
podman build -t localhost/galivelop-audio:1 motor/
git clone --recurse-submodules https://github.com/ServeurpersoCom/acestep.cpp $D/src/acestep.cpp   # y el commit de arriba
podman run --rm --network none --memory 4g --security-opt label=disable -v $D/src/acestep.cpp:/w -w /w localhost/galivelop-audio:1 \
  bash -c 'cmake -S . -B build -DGGML_VULKAN=ON -DCMAKE_BUILD_TYPE=Release && cmake --build build -j 3 --target ace-lm ace-synth'
```

El `server.sh` del proyecto escucha en `0.0.0.0`, o sea, en toda la red: aquí se usan las dos órdenes sueltas, sin red.
