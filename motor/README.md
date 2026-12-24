# Motor: ACE-Step 1.5 con acestep.cpp

Ya montado en esta máquina, en `~/.local/share/galivelop-audio/` (fuera de git):

- `src/acestep.cpp`: [repo](https://github.com/ServeurpersoCom/acestep.cpp) en el commit `dea01b490beb0a58dfd6d4b8d37bfb8392236176`, compilado con Vulkan
  el 2026-12-22 (`build/ace-lm` y `build/ace-synth`).
- `models/`: cuatro archivos GGUF (4,4 GB) de [Serveurperso/ACE-Step-1.5-GGUF](https://huggingface.co/Serveurperso/ACE-Step-1.5-GGUF), con la huella
  comprobada contra `SHA256SUMS`. Desde el 2026-12-24 es un enlace a la SD (`/run/media/deck/SD128/galivelop/galivelop-music-generator/models`), que tiene que estar montada.
- Imagen de podman `localhost/galivelop-audio:1`, hecha con el `Containerfile` de esta carpeta.

Para rehacerlo:

```bash
D=~/.local/share/galivelop-audio
podman build -t localhost/galivelop-audio:1 motor/
git clone --recurse-submodules https://github.com/ServeurpersoCom/acestep.cpp $D/src/acestep.cpp   # y el commit de arriba
podman run --rm --network none --memory 4g --security-opt label=disable -v $D/src/acestep.cpp:/w -w /w localhost/galivelop-audio:1 \
  bash -c 'cmake -S . -B build -DGGML_VULKAN=ON -DCMAKE_BUILD_TYPE=Release && cmake --build build -j 3 --target ace-lm ace-synth'
```

El `server.sh` del proyecto escucha en `0.0.0.0`, o sea, en toda la red: aquí se usan las dos órdenes sueltas, sin red.
