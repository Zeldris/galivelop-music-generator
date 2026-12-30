# Motor de prueba: Stable Audio 3 Medium con sa3.cpp

Prueba de la ruta 2 de `docs/research/herramientas-musica.md`, para comparar su sonido con el de ACE-Step. Todo está en `~/.local/share/galivelop-audio/`,
fuera de git:

- `sa3/sa3.cpp`: [repo](https://github.com/betweentwomidnights/sa3.cpp) (MIT) en el commit `37b91ddc7416b127111f313593347da5ddd6fffa`, con el submódulo `ggml` en
  `b0281cbeb8a696aef5fef18965663d8aee7ca0d2`.
- `image-sa3/Containerfile`: una sola línea, `FROM localhost/galivelop-audio:1`; la imagen `localhost/galivelop-sa3:1` no ocupa disco de más.
- `models-sa3/`: los pesos. `sa3/crudo/<encargo>/`: las tomas tal como salen del motor, con su registro y su ficha.

## Compilar

```bash
D=~/.local/share/galivelop-audio
podman build -t localhost/galivelop-sa3:1 $D/image-sa3
git clone https://github.com/betweentwomidnights/sa3.cpp $D/sa3/sa3.cpp && git -C $D/sa3/sa3.cpp checkout 37b91ddc7416b127111f313593347da5ddd6fffa
git -C $D/sa3/sa3.cpp submodule update --init --recursive
gvrun hold cpu --app gvmg -- podman run --rm --network none --memory 4g --security-opt label=disable -v $D/sa3/sa3.cpp:/w -w /w localhost/galivelop-sa3:1 \
  bash -c 'git config --global --add safe.directory "*"; cmake -S . -B build-vulkan -DSA3_VULKAN=ON -DCMAKE_BUILD_TYPE=Release && cmake --build build-vulkan -j 3 --target sa3-generate sa3-smoke'
gvrun hold gpu --app gvmg -- podman run --rm --network none --device /dev/dri --security-opt label=disable -v $D/sa3/sa3.cpp:/w:ro \
  localhost/galivelop-sa3:1 /w/build-vulkan/bin/sa3-smoke   # lista los dispositivos; no necesita pesos
```

No se usan `models.sh` ni `tools/download_models.py` del proyecto: bajan más archivos y sin revisión fijada.

## Pesos

Tamaño y sha256 publicados en los metadatos de la API de Hugging Face, leídos el 2026-12-23. `prototipo/sa3.py` los lleva fijados y se para si no casan.

| Archivo | Bytes | sha256 |
|---|---|---|
| `stable-audio-3-medium-dit-1.5B-v1.0-Q8_0.gguf` | 1555418432 | `12f3d1c0e12bbfe0cb966a0b45538ab8410a50092c1593c9b7617649882b0e5a` |
| `stable-audio-3-medium-same-l-v1.0-Q8_0.gguf` | 906647296 | `435bd3c38f964a453e32beab4670699139c23ea013ffc75491fcc7e740e1fc4a` |
| `stable-audio-3-medium-conditioner-v1.0-F32.gguf` | 793184 | `8482cc42559f665db517fd469e0dd073de36071ebbdbe0ef4d38b5392fe6c724` |
| `t5gemma-b-b-ul2-encoder-0.3B-v1.0-F16.gguf` | 563243808 | `26d7da5bdbe78b1bd11ac5e4b9b7a20ed43295bdd9eb3c1159b2cee004d9de43` |
| `t5gemma-b-b-ul2-v1.0-vocab.gguf` | 13838496 | `d58ef75568789d5d394a67231c853803bd24778d136aa0d1990210bcdd485d32` |

- Los tres primeros, de [thepatch/stable-audio-3-medium-GGUF](https://huggingface.co/thepatch/stable-audio-3-medium-GGUF) en `380a7b25ba6b3b12563b01193227580a9ae7dac0`; los otros dos, de
  [thepatch/t5gemma-b-b-ul2-GGUF](https://huggingface.co/thepatch/t5gemma-b-b-ul2-GGUF) en `26caadf5cb1b6523370caff61f6a32337f46625e`. En total, 3,04 GB.
- **Codificador F16, no F32:** en F32 (1,13 GB) los pesos suman 3,6 GB y casi agotan los 4 GB libres que se exigen. Según `docs/DISTRIBUTION.md` de sa3.cpp, medido
  por sus autores con small-music, F16 da el mismo condicionamiento que F32 (coseno 1,000000000; audio 0,99997).
- **SAME-L Q8_0 es la parte discutible para el sonido:** es la última red por la que pasa el audio, y ese mismo documento recomienda dejarla en F32 (3,41 GB) o F16
  (1,71 GB). Si la prueba interesa pero suena áspera, es lo primero que cambiar.

## Cómo se genera

`python3 prototipo/sa3.py encargos/<id>.json`: sin red, con el candado de la GPU y 4 GB libres. Da 44,1 kHz y 16 bits.

- **Sin el limitador del motor:** de serie sube el pico a +2 dB y lo aplasta con un limitador (`docs/LOUDNESS.md` de sa3.cpp). Aquí, ganancia fija a -3 dBFS.
- **Peticiones** según la [guía oficial](https://github.com/Stability-AI/stable-audio-3/blob/main/docs/guides/prompting.md): etiquetas `TrackType`, `VocalType`, `Genre` e
  `Instruments`, luego instrumentos, ambiente, grabación y BPM. El modelo destilado va sin CFG, así que no hay petición negativa: no se nombra lo que no se quiere.

## Acabado de los extractos

De la toma cruda al WAV de 48 kHz y 24 bits, y de ahí al MP3. Solo un paso alto de 4 polos a 30 Hz y una ganancia fija: ni limitador ni compresor.

```bash
HP="highpass=f=30:p=2:precision=f64,highpass=f=30:p=2:precision=f64"
ffmpeg -i <toma>.wav -af "aformat=sample_fmts=dblp,$HP,volume=<G>dB:precision=double,aresample=48000" -map_metadata -1 -c:a pcm_s24le <extracto>.wav
ffmpeg -i <extracto>.wav -map_metadata -1 -b:a 320k <extracto>.mp3
```

- **Objetivo:** -18 LUFS ±0,3 y pico máximo de -3 dBTP. Si chocan, manda el pico: por eso el extracto 1 se queda en -18,36.
- **Ganancia `<G>`:** el objetivo menos el `input_i` que da `loudnorm=print_format=json` sobre la toma ya filtrada con `$HP`.

| Extracto | Semilla | Ganancia | Por qué esa toma y no la otra |
|---|---|---|---|
| `sa3-1` | 2 | +0,26 dB | la semilla 1 no pasa de -18,50 LUFS con el pico a -3 dBTP |
| `sa3-2` | 1 | +0,13 dB | la semilla 2 pasa de -3 dBTP al nivel pedido |
| `sa3-3` | 1 | -0,50 dB | las dos valían; la 2 tiene más rango (11,8 LU frente a 6,0) y menos energía de 2 a 5 kHz, que una tele puede perder |

La elección es por medidas, no de oído.

## Medido en la Steam Deck (2026-12-23)

- `sa3-smoke` ve `Vulkan0 AMD Custom GPU 0405 (RADV VANGOGH)` y su cálculo de prueba sale correcto; las tomas usan ese dispositivo.
- Seis tomas de 30 s, 8 pasos: entre 30 y 47 s cada una, con la carga de los pesos.
- La memoria libre del equipo bajó entre 1,4 y 4,1 GB por toma, con un mínimo de 3,5 GB libres. Se mide en todo el equipo cada 0,5 s: incluye lo que hagan otros programas.
- Los picos obligan a elegir: sin limitador, dos de las seis tomas no llegan a -18,3 LUFS con el pico a -3 dBTP, y una tercera se queda en -18,34.
- Son cifras, no calidad: falta la Escucha de la persona.

## Licencias (leídas el 2026-12-23; lectura nuestra, no asesoría legal)

**Pesos:** [Stability AI Community License](https://stability.ai/community-license-agreement), del 5 de julio de 2024. La persona confirmó el 2026-12-23 que se había registrado y
la había aceptado ella misma.

- **Registro:** «If You are using or distributing the Stability AI Materials for a Commercial Purpose, You must register with Stability AI». Probar y evaluar cuenta
  como no comercial («evaluation and testing»).
- **Límite:** si se generan «more than USD $1,000,000 in annual revenue», venga o no del modelo, la licencia termina y hay que pedir otra.
- **Salidas:** «As between You and Stability AI, You own any outputs generated from the Models or Derivative Works to the extent permitted by applicable law».
- **Atribución:** «Powered by Stability AI» se pide al distribuir «the Stability AI Materials or a Derivative Work [...] or a product or service that uses any portion of
  them», y las obras derivadas «do not include the output of any Model». Publicar solo el audio no parece exigirla; repartir los pesos o un servicio, sí.
- **Usos vetados:** no usar las salidas para crear o mejorar otro modelo fundacional. La [política de uso](https://stability.ai/use-policy) prohíbe engañar sobre su origen («such
  as pretending it was made by a human»): no se presenta como grabada por músicos.
- Medium figura en los [Core Models](https://stability.ai/core-models) como «Stable Audio 3.0 Medium» (vuelto a mirar el 2026-12-30), los que cubre la licencia;
  Stability puede quitar modelos de esa lista.
- **No está en el catálogo** (`prototipo/fuentes.json`): registro, límite de ingresos y usos vetados son más que citar, que es lo máximo que admite D-17. Una entrega
  que lo nombre no pasa. Hoy ninguna pieza entregada lo usa.

**Codificador de texto (T5Gemma):** [Gemma Terms of Use](https://ai.google.dev/gemma/terms), del 1 de abril de 2026; T5Gemma está en su apéndice.

- **Salidas:** «Google claims no rights in Outputs you generate using Gemma. You and your users are solely responsible for Outputs and their subsequent uses». No piden
  atribución por ellas.
- **Uso comercial:** ni lo prohíben, ni piden registro, ni ponen un límite de ingresos. Obligan a cumplir la política de usos prohibidos (`gemma.ai/resources/prohibited_use_policy`) y la ley.
- **Se aceptan con el uso** («including acceptance by your use»), sin botón. Repartir los pesos, que aquí no se hace, exige copia de los términos y un aviso.

**Motor:** sa3.cpp, MIT.
