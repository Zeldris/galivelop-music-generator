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
$H $Q /opt/v/bin/python src/cpp/convert/convert_dit.py --dit /m/dit --out /m/gguf/dit.gguf
```

Los pesos se bajan antes con `curl` de `https://huggingface.co/ACE-Music/ACE-Music-V1-Flash/resolve/<revisión>/<archivo>`: los cuatro de arriba, más los
`config.json`, los tokenizadores y las plantillas de `lm/`, `dit/` y `decoder/`. Los safetensors y los GGUF intermedios (`lm-24`, `lm-f16`) se borran en
cuanto se convierte cada uno, para no bajar de 15 GB libres.

```dockerfile
FROM localhost/galivelop-audio:1
RUN pacman -Sy --noconfirm --needed ninja python python-pip && pacman -Scc --noconfirm
RUN python -m venv /opt/v && /opt/v/bin/pip install --no-cache-dir "numpy>=2.3" "scipy>=1.18" "pyyaml>=6" soundfile tinytag loguru "transformers>=5.20" "safetensors>=0.8" "py3langid>=0.3,<0.4" gguf sentencepiece && /opt/v/bin/pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu
```
