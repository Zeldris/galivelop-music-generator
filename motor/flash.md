# Motor en prueba: ACE Music v1 Flash (C++ con Vulkan)

Probado el 2026-12-23 para `P-ghffwg`. No sustituye a ACE-Step (`README.md`) sin una Escucha de la persona.

## Qué se usa

| Pieza | Versión fijada |
|---|---|
| Código | [ACE-Music/ACE-Music-V1-Flash](https://github.com/ACE-Music/ACE-Music-V1-Flash), commit `afebd8e1a46378b3cf661849b1fb47bd37fe2d14`; llama.cpp `ed2153e708de813c35559102aed43b3085179c27` con su parche |
| Pesos | [Hugging Face oficial](https://huggingface.co/ACE-Music/ACE-Music-V1-Flash), revisión `24af681c6be59f85cca8213a898de2e0b854ea04`, safetensors, sin cuenta ni token |
| Imagen | `localhost/galivelop-flash:1`: la de `README.md` más `ninja`, `python` y un entorno en `/opt/v`; versiones exactas en `~/.local/share/galivelop-audio/image-flash/pip-freeze.txt` |

Huellas SHA-256 de lo descargado:

- `lm/model.safetensors` `f0349b60748138c2fb4cfade8c14ef9bfb6cb42336664b50470fef64fd213f88`
- `lm/loop/weights.safetensors` `c89242cc2f040dc5c845f7c200cc2eb699a5158362968727b1d09ee0beb42c75`
- `dit/weights.safetensors` `338b34787ac0dd4b35310de62f6025bd0a1fd4a33e89daf0aa602cc2f1252db9`
- `decoder/weights.safetensors` `e36eb8810b8eb80ab82de01996c911a3633eeb4b7ddb0c54c7ca469219790d77`

El borrador (`drafter/`, 3,1 GB) no se baja: solo acelera.

## Licencia (leída el 2026-12-23)

Código: Apache-2.0. Pesos: *ACE Music v1 Flash Community License Agreement*, de TimeDomain, Inc.
(<https://huggingface.co/ACE-Music/ACE-Music-V1-Flash/raw/main/LICENSE>). Se acepta al usarlo; no pide registro.
Lo que toca a un vídeo de YouTube:

- Uso comercial permitido hasta 500 000 USD de ingresos brutos al año, sumando todas las fuentes y empresas del grupo (4.2). Al pasarlo, avisar
  por escrito en 30 días y pedir otra licencia; lo que ya esté en marcha puede seguir 90 días.
- No reclaman derechos sobre las salidas (6.2) y el enlace a «ACE Music» no hace falta en un audio suelto (3). Etiquetarlo como hecho con IA es
  recomendado, no obligatorio (4.3).
- No garantizan que la salida se pueda registrar ni que no infrinja a terceros: responde quien la usa, y además **les indemniza** ante reclamaciones (6.2, 6.5).
- Prohibido imitar a un artista real, presentar la salida como obra de una persona que no la hizo, y entrenar otros modelos con ella (5.3, anexo A).
- Un servicio de generar música para otros necesita licencia aparte (4.3). Rige la ley de California (9).
- No se ha revisado aquí la política de YouTube sobre música hecha con IA.

## Instalar

```bash
D=~/.local/share/galivelop-audio; W=$D/src/ACE-Music-V1-Flash; M=$D/models-flash
git clone https://github.com/ACE-Music/ACE-Music-V1-Flash.git $W && git -C $W checkout afebd8e1a46378b3cf661849b1fb47bd37fe2d14
podman build -t localhost/galivelop-flash:1 $D/image-flash          # Containerfile, abajo
P="podman run --rm --memory 5g --security-opt label=disable -v $W:/w -v $M:/m -w /w"
$P localhost/galivelop-audio:1 cmake -S src/cpp -B src/cpp/build -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF \
  -DLLAMA_BUILD_TOOLS=ON -DGGML_VULKAN=ON -DGGML_NATIVE=ON -DLLAMA_OPENSSL=OFF      # con red: baja llama.cpp
H="gvrun hold cpu --app gvmg --"; Q="$P --network none localhost/galivelop-flash:1"; mkdir -p $M/gguf
$H $P --network none localhost/galivelop-audio:1 cmake --build src/cpp/build -j 3 --target acemusic-lm acemusic-audio llama-quantize
$H $Q /opt/v/bin/python src/cpp/build/_deps/llama-src/convert_hf_to_gguf.py /m/lm --outfile /m/lm-24.gguf --outtype f16
$H $Q /opt/v/bin/python src/cpp/convert/convert_lm.py --gguf /m/lm-24.gguf --lm /m/lm --out /m/gguf/lm-f16.gguf
$H $Q bash -c '$(find src/cpp/build -name llama-quantize -type f | head -1) /m/gguf/lm-f16.gguf /m/gguf/lm-Q8_0.gguf Q8_0'
ln -sf lm-Q8_0.gguf $M/gguf/lm.gguf                                 # el proceso de audio lo lee por su vocabulario
$H $Q /opt/v/bin/python src/cpp/convert/convert_audio_decoder.py --decoder /m/decoder --out /m/gguf/decoder.gguf --f16
$H $P --network none -v <carpeta>:/s:ro localhost/galivelop-flash:1 /opt/v/bin/python /s/dit_dos_pasadas.py --dit /m/dit --out /m/gguf/dit.gguf
```

Los pesos se bajan antes con `curl` de `https://huggingface.co/ACE-Music/ACE-Music-V1-Flash/resolve/<revisión>/<archivo>`: los cuatro de arriba, más los
`config.json`, los tokenizadores y las plantillas de `lm/`, `dit/` y `decoder/`. Los safetensors y los GGUF intermedios (`lm-24`, `lm-f16`) se borran en
cuanto se convierte cada uno, para no bajar de 15 GB libres.

```dockerfile
FROM localhost/galivelop-audio:1
RUN pacman -Sy --noconfirm --needed ninja python python-pip && pacman -Scc --noconfirm
RUN python -m venv /opt/v && /opt/v/bin/pip install --no-cache-dir "numpy>=2.3" "scipy>=1.18" "pyyaml>=6" soundfile tinytag loguru "transformers>=5.20" "safetensors>=0.8" "py3langid>=0.3,<0.4" gguf sentencepiece && /opt/v/bin/pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu
```

`convert_dit.py` guarda los 5,9 GB en memoria: con el tope de 5 GB acaba con código 137. `dit_dos_pasadas.py` usa ese mismo conversor, pero escribe
tensor a tensor; comprueba el número de tensores (1002) y el contenido de tres:

```python
"""convert_dit.py oficial en dos pasadas: primero la tabla de tensores, luego los datos uno a uno (sin 6 GB en memoria)."""
import sys, runpy, numpy as np, gguf
sys.path.insert(0, "/w/src/cpp/convert"); sys.path.insert(0, "/w")
Real = gguf.GGUFWriter; real = None; n = 0
class Tabla(Real):
    def add_tensor(self, name, t, *a, **k): self.add_tensor_info(name, t.shape, t.dtype, t.nbytes)
    def write_tensors_to_file(self, *a, **k): self.write_ti_data_to_file()
    def close(self): global real; real = self
class Datos:
    def __init__(self, *a, **k): pass
    def __getattr__(self, _): return lambda *a, **k: None
    def add_tensor(self, name, t, *a, **k): global n; n += 1; real.write_tensor_data(np.ascontiguousarray(t))
    def close(self): Real.close(real)
import convert_dit
gguf.GGUFWriter = Tabla; convert_dit.main()
gguf.GGUFWriter = Datos; convert_dit.main()
r = gguf.GGUFReader(sys.argv[sys.argv.index("--out") + 1])
get, _ = convert_dit.open_safetensors("/m/dit/weights.safetensors")
T = {t.name: t for t in r.tensors}; assert len(T) == n
for g, s in (("flow_head.weight", "model.flow_head.weight"), ("proj_out.bias", "model.proj_out.bias"), ("lyric.embed", "lyrics_encoder.embed_tokens.weight")):
    v = get(s); assert np.array_equal(np.asarray(T[g].data).reshape(v.shape), v.astype(T[g].data.dtype)), g
print("tensores", n, "comprobado")
```

SHA-256 de los GGUF (en `models-flash/gguf/`):

- `lm-Q8_0.gguf` `6d2de2f25131140895d00844fb821999c41b15871abba887f6d06c5da02c239a`
- `dit.gguf` `a19ba7c26667d0d0046e96777841cf5aec7bb13b1e500980a9a7d80fa564996a`
- `decoder.gguf` `084bc05be3790bc7331104c9a826e98eded162091c18c59bef93eacbf7cedbc2`

## Generar

`gen.py` y el encargo se montan de solo lectura; sin red, con el candado de la GPU y al menos 4 GB disponibles antes de empezar:

```bash
gvrun hold gpu --app gvmg -- podman run --rm --network none --device /dev/dri --memory 9g --security-opt label=disable \
  -e PYTHONPATH=/w -e HOME=/tmp -w /tmp -v $W:/w:ro -v $M:/m:ro -v <carpeta>:/s:ro -v $PWD/encargos:/e:ro -v <salida>:/o \
  localhost/galivelop-flash:1 /opt/v/bin/python /s/gen.py /e/P-ghffwg-sonido-flash-1.json /o 11
```

```python
"""gen.py encargo.json salida semilla... : una carga del LM por semilla (staged), sin red."""
import argparse, json, shutil, sys, time
from pathlib import Path
from acemusic.backend import add_model_arguments, worker_commands
from acemusic.audio_output import committed_pcm, write_wav
from acemusic.options import validate_options
from acemusic.pipeline import Pipeline
from acemusic.session import Session
req, out = json.loads(Path(sys.argv[1]).read_text()), Path(sys.argv[2])
p = argparse.ArgumentParser(); add_model_arguments(p)
args = p.parse_args(["--models", "/m", "--backend", "cpp", "--lm-backend", "cpp", "--bits", "8", "--staged", "--draft-text", "0", "--draft-music", "0"])
for seed in sys.argv[3:]:
    t = time.time()
    s = Session(out, validate_options({**req["peticion"], "seed": int(seed), "fixed_window": True}))
    pipe = Pipeline(worker_commands(args), s.directory / "logs", staged=True, quiet=False)
    try: pipe.run(s)
    finally: pipe.close()
    if s.status != "complete": print("FALLO", s.status, s.events[-3:]); sys.exit(1)
    a = committed_pcm(s.pcm); n = f"{req['nombre']}-s{seed}"
    g = write_wav(a, out / f"{n}.wav")
    (out / f"{n}.json").write_text(json.dumps(dict(segundos=len(a)/48000, reloj_s=round(time.time()-t,1), ganancia=g, opciones=s.options, plan=s.state.get("plan"), abc=s.state.get("abc")), ensure_ascii=False, indent=1, default=str))
    print("HECHO", n, len(a)/48000, round(time.time()-t,1), flush=True)
```

## Medido en la Steam Deck (2026-12-23)

Funciona en la GPU (Vulkan, RADV VANGOGH): modelo de lenguaje en Q8_0, DiT y decodificador en F16, 16 pasos `midpoint`. Dos tomas, una por encargo, las
dos terminadas a la primera:

| Toma | Audio | Tiempo total, con cargas | Pico de GPU (GTT + VRAM, todo el sistema) | Mínimo de RAM disponible | Mínimo de swap libre |
|---|---|---|---|---|---|
| `flash-1`, semilla 11 | 28 s | 274 s | 8,39 GB | 435 MB | 467 MB |
| `flash-2`, semilla 11 | 28 s | 265 s | 8,14 GB | 858 MB | 1218 MB |

Sale a unos 285-295 s por cada 30 s de audio (regla de tres). La memoria queda al límite: cabe, pero con otros programas pesados abiertos puede fallar. No hay un
DiT oficial en C++ más pequeño que F16.

Salida cruda, sin máster. Son medidas, no calidad: **nadie la ha escuchado**.

| Toma | LUFS | LRA | Pico real (dBTP) | Pérdida en mono, total / 80-250 Hz (dB) | <60 | 60-150 | 150-2k | 2-5k | 5-10k | >10k |
|---|---|---|---|---|---|---|---|---|---|---|
| `flash-1` | -16,0 | 3,4 | -3,6 | -0,04 / -0,02 | -18,8 | -3,4 | -2,7 | -32,6 | -42,8 | -43,3 |
| `flash-2` | -16,0 | 2,3 | -1,6 | -0,35 / -0,05 | -22,7 | -3,0 | -3,1 | -38,9 | -43,9 | -44,9 |

Las bandas van en dB respecto al total. Ninguna satura, se corta antes de tiempo ni tiene silencios largos.

Disco: 8,1 GB de pesos, 0,9 GB de código compilado y una imagen de 3,15 GB (parte de sus capas es de la imagen base).

Fallos: el 137 del DiT y una cola de conversión que murió esperando la CPU, sin causa conocida; se repitió solo ese paso.

Sin probar: `flash-3` (partitura ABC) y, con ella, si respeta las notas; más semillas; y el máster. La prueba se paró el 2026-12-23 porque la persona dio por bueno
el sonido de otra ruta (instrumentos grabados). Pesos e imagen siguen instalados: borrarlos lo decide la persona.
