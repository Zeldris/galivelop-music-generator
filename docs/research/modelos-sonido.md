# Modelos de efectos, ambientes, vídeo a sonido y apoyo (consultado el 2026-12-24)

Marcas: [O] oficial o de los autores · [E] estudio independiente · [Op] opinión, blog o prueba de una persona · [C] juicio mío.
Todo se leyó el 2026-12-24; la fecha junto a un dato es la de su publicación. [Sn] apunta a «Fuentes». Nada se ha descargado ni oído.

## 0. Lo que cambia decisiones [C]

- Para efectos ya hay en disco un candidato: **Stable Audio 3 Medium** [S2][S3]. Probarlo no cuesta descargas.
- El siguiente es **SA3 small-sfx** (unos 0,6 GB en Q8): el motor montado, sa3.cpp, lo admite [S4][S5].
- Vídeo a sonido: **no encontré ninguno con licencia comercial clara que quepa aquí**.
- **audio.cpp** (ggml, Vulkan y CPU; Apache-2.0) reúne efectos, separación y restauración [S8][S9]. Sin medidas en esta APU.

## 1. Texto a efecto y ambiente

| Modelo (fecha) | Licencia de pesos; ¿comercial? | Tamaño | Salida | Sin CUDA |
|---|---|---|---|---|
| SA3 Medium (2026-05) | Stability Community: sí, < 1 M USD y con registro [S6] | ya en disco | estéreo 44,1 kHz, 6 min 20 s [S2] | Vulkan, medido |
| SA3 small-sfx (2026-05) | la misma [S1][S4] | DiT+SAME-S: F16 1,14 GB; Q8 0,61 [S4] | estéreo, 120 s [S1][S2] | sa3.cpp [S5] |
| MOSS-SoundEffect v2 (2026-05) | Apache-2.0: sí [S7][S9] | Q8 4,00 GB; BF16 6,63 [S10] | 48 kHz, 30 s [S7]; mono [Op] [S11] | audio.cpp [S8] |
| MiDashengLM-Gen (2026-08) | Apache-2.0 con usos vetados: sí [S12] | ~3.000 M parám. [S12] | 16 kHz mono [S12] | audio.cpp [S8] |

- SA3 usa además el codificador T5Gemma (términos Gemma), ya montado (`motor/sa3.md`). sa3.cpp es MIT.
- audio.cpp dice que SA3 obliga a mostrar «Powered by Stability AI» [S9]; `motor/sa3.md` lee que no, si solo se publica audio. Releer.

Calidad:
- [O] Artículo de SA3 (2026-05, 14 oyentes, tomas de 5 s del banco BBC) [S2]. Nota general (OVL) / ajuste al texto (REL), sobre 5:
  Medium 3,65 / 3,95 · small-sfx 3,35 / 3,25 · Woosh Flow 3,45 / 3,80 · TangoFlux 2,35 / 3,25. FAD: Medium 0,369, small-sfx 0,395.
- [O] La guía oficial da SFX por válidos en Medium y en small: `TrackType: SFX` y duración corta. No trata ambientes ni bucles [S3].
- [Op] Prueba de una persona (2026-10-07, 30 tomas por modelo; buenas / usables / malas) [S13]: **small-sfx 21/5/4**, Medium 14/7/9,
  MOSS v2 11/10/9, Woosh-DFlow 3/10/17. No mide ambientes y no dice qué calidad tenían las peticiones para cada modelo.
- [Op] Un creador da por usables en producción pasos, golpes y barridos de small-sfx [S14]. De ambientes casi no hay evidencia.
- MOSS en memoria: pico de 5,2-5,5 GiB publicado para 10 s [Op] [S15]. [C] Con 4 GB libres obligatorios va muy justo; y es mono.
- MiDashengLM: sin notas de efectos en su ficha ni en el resumen de su artículo [S12]. [C] 16 kHz no basta para vídeo.

## 2. Vídeo a sonido (foley)

| Modelo (fecha) | Licencia de pesos | Salida y tamaño | Aquí |
|---|---|---|---|
| HunyuanVideo-Foley (2025-08) | Tencent: comercial sí, **pero no rige en la UE, Reino Unido ni Corea** [S16] | 48 kHz [S17] | pide CUDA [S17] |
| Foley-Omni (2026-06) | etiqueta MIT, pero incluye pesos de MMAudio, que son NC [S18][S19] | 16 kHz, 5.500 M [S18] | sin dato |

- **Dentro de la UE, HunyuanVideo-Foley queda sin licencia.** Fuera: hasta 100 M de usuarios al mes; no reclama las salidas [S16].
- **Foley-Omni:** [C] dudoso hasta aclarar las piezas heredadas. Sin evidencia independiente.
- [C] Camino útil sin modelo de vídeo: el agente mira el clip, apunta tiempos, genera cada efecto por texto y lo coloca con ffmpeg.

## 3. Música instrumental: novedades desde octubre de 2026

- **Magenta RealTime 3** (2026-12-08 [Op] [S20]): pesos CC BY 4.0, con términos añadidos; Google no reclama las salidas [O] [S21].
  Estéreo 48 kHz, 2.300 M, entrenado sobre todo con instrumental [S21]. Está en audio.cpp [S8]; en directo pide un Mac Pro o Max [Op] [S20].
  Sin velocidad por Vulkan ni CPU, ni prueba de calidad fuera de su autor. [C] Pensado para acompañar en directo, no para piezas cerradas.
- audio.cpp 0.9.9 (2026-12-21) mejora Vulkan en equipos de memoria compartida, como este [S22].
- No encontré otro modelo instrumental nuevo con licencia comercial desde octubre (búsqueda corta, no exhaustiva).

## 4. Herramientas de apoyo
| Para | Herramienta | Licencia de pesos | Nota |
|---|---|---|---|
| Separar pistas | Mel-Band RoFormer | MIT [S9] | en audio.cpp; comprobar qué pistas saca cada peso |
| Separar pistas | DBS | Apache-2.0 [S9] | en audio.cpp (2026-12-21) |
| Separar pistas | HTDemucs (62-84 MB [S10]) | **sin aclarar** [S23][S24] | código MIT; CPU ~1,5 veces la duración [S23] |
| Reparar MP3 | Apollo | CC BY-SA 4.0 [S25] | arregla compresión, no aspereza de un modelo [C] |
| Subir agudos | AudioSR; UniverSR | Apache-2.0; CC BY 4.0 [S9] | [C] inventa agudos: no, dada la queja de chirrido |
| Quitar ruido | DeepFilterNet | MIT o Apache-2.0 [S26] | 48 kHz, pensado para voz |
| Audio a MIDI | Basic Pitch | Apache-2.0 (repo) [S27] | ONNX y TFLite, CPU; mejor con un instrumento |
| Piano a MIDI | Transkun | repo MIT [S28] | CPU por defecto; F1 0,98 en notas [O] |

- HTDemucs: su autor dice que no puede dar licencia a los pesos (datos MusDB solo para investigar) [S23]; la etiqueta `mit` de
  Hugging Face está preguntada y sin respuesta [S24]. No usarlo en algo comercial.

## 5. Medidas automáticas (efectos, ambientes, bucles)
Las medidas descartan tomas; no dicen si algo suena bien (ver `medios-musica.md`, apartado 3).

| Medida | Para qué | Licencia |
|---|---|---|
| ffmpeg `adeclick` / `adeclip` | detectar y reparar clics y recortes; [C] comparar con el original y contar cambios [S29] | la de ffmpeg |
| Essentia `ClickDetector`, `DiscontinuityDetector` | clics y cortes por predicción lineal [S30] | **AGPL-3.0** [S31] |
| CLAP `larger_clap_general` | ¿suena a lo pedido? [S32] | Apache-2.0 |
| CED / AST (clases de AudioSet) | ¿hay voz o música donde se pidió ambiente? [S9][S33] | Apache-2.0 / BSD-3 |
| `fadtk` (FAD) | distancia de un lote a un banco de referencia; no juzga una toma [S34] | MIT (código) |
| «Seam perplexity» de LoopGen | costura del bucle; validada con escucha (2025) [S35] | artículo CC BY-NC-SA; usa MusicGen (NC) |

Costura del bucle, sin modelo [C], con código propio:
1. Salto entre la última y la primera muestra, frente al percentil 99,9 de los saltos entre muestras seguidas.
2. Diferencia de nivel y de espectro entre los 100 ms finales y los 100 ms iniciales.
3. Escuchar la pieza puesta tres veces seguidas: la Escucha manda.
- Para fabricar el bucle [C]: fundido cruzado de la cola sobre el principio; o girar la toma por la mitad y regenerar la costura con
  `--inpaint-start/--inpaint-end` de sa3.cpp, con `mask_overlap 0` (la opción existe en el motor montado [S5]). Sin probar.

## Descartado por no comercial

- Woosh (Sony, 2026-03): CC BY-NC [S36]. TangoFlux: solo investigación [S37]. AudioGen: CC BY-NC [S38]. AudioLDM2: CC BY-NC-SA [S39].
- MMAudio: CC BY-NC [S19]. ControlFoley (2026-04): CC BY-NC [S9]. PrismAudio: etiqueta MIT, pero «solo investigación y educación» [S40].
- MuScriptor (audio a MIDI, 2026-07): CC BY-NC [S41]. DeFormer, RE-USE (NVIDIA NC) y MuLaCover: no comerciales [S9].

## Sin comprobar

- Memoria, velocidad y que funcione en esta APU todo lo de audio.cpp; small-sfx con el sa3.cpp montado.
- Calidad de ambientes largos de cualquier modelo. No encontré estudio independiente que compare los modelos de efectos.
- Licencias aparte de los pesos de Basic Pitch y Transkun, y los datos con que se entrenó Transkun. YourMT3+: licencia no leída.
- Licencia de ffmpeg y detalle de `astats`, `ebur128` y `silencedetect` (la página se cortó). PANNs: licencia de pesos.
- MOSS v2 mono: solo lo dicen terceros. LTX-2 (vídeo y audio juntos): no revisado.

## Qué probaría primero en esta máquina

1. **SA3 Medium para efectos y ambientes:** ya instalado. 6 encargos (3 efectos, 3 ambientes), 3 semillas, `TrackType: SFX`; Escucha.
2. **SA3 small-sfx (Q8 o F16)** con los mismos encargos, a ciegas: ~0,6-1,1 GB, misma licencia y motor; en [S13] ganó a Medium.
3. **Medidas de costura y clics** con ffmpeg y código propio sobre esas tomas: gratis y sirven para cualquier modelo.
4. **Bucle por regeneración de la costura** en sa3.cpp frente a fundido cruzado, con un ambiente que haya gustado.
5. **MOSS v2 Q8 en audio.cpp**, solo si 1 y 2 no bastan: única alternativa Apache a 48 kHz; 4 GB de descarga y memoria justa.

## Fuentes

S1 https://huggingface.co/stabilityai/stable-audio-3-small-sfx · S2 https://arxiv.org/html/2605.17991v1
S3 https://github.com/Stability-AI/stable-audio-3/blob/main/docs/guides/prompting.md
S4 https://huggingface.co/thepatch/stable-audio-3-small-sfx-GGUF · S5 https://github.com/betweentwomidnights/sa3.cpp (README de models y docs)
S6 https://stability.ai/license · S7 https://huggingface.co/OpenMOSS-Team/MOSS-SoundEffect-v2.0 · S8 https://github.com/0xShug0/audio.cpp
S9 https://github.com/0xShug0/audio.cpp/blob/main/docs/model_licenses.md · S10 https://huggingface.co/audio-cpp/audio.cpp-gguf
S11 https://ai-game.dev/packages/aigd.audio-moss-soundeffect-v2 · S12 https://huggingface.co/mispeech/midashenglm-gen (artículo arXiv 2608.11804)
S13 https://github.com/alfre2v/zombie-radio/pull/33 · S14 https://note.com/ai_creative_log/n/n7d5d472f482e
S15 https://github.com/0xShug0/audio.cpp/blob/main/docs/reports/webgpu_browser_validation.md
S16 https://huggingface.co/tencent/HunyuanVideo-Foley/blob/main/LICENSE · S17 https://huggingface.co/tencent/HunyuanVideo-Foley
S18 https://huggingface.co/CocoBro/Foley-Omni · S19 https://github.com/hkchengrex/MMAudio
S20 https://ai-tldr.dev/releases/google-magenta-realtime-3/ · S21 https://huggingface.co/google/magenta-realtime-3
S22 https://github.com/0xShug0/audio.cpp/releases · S23 https://github.com/adefossez/demucs
S24 https://huggingface.co/adefossez/HTDemucs/discussions/1 · S25 https://huggingface.co/JusperLee/Apollo
S26 https://github.com/Rikorose/DeepFilterNet · S27 https://github.com/spotify/basic-pitch · S28 https://github.com/Yujia-Yan/Transkun
S29 https://ffmpeg.org/ffmpeg-filters.html · S30 https://essentia.upf.edu/reference/std_ClickDetector.html · S31 https://github.com/MTG/essentia
S32 https://huggingface.co/laion/larger_clap_general · S33 https://huggingface.co/mispeech/ced-base · S34 https://github.com/microsoft/fadtk
S35 https://arxiv.org/html/2504.04466 · S36 https://github.com/SonyResearch/Woosh · S37 https://huggingface.co/declare-lab/TangoFlux
S38 https://huggingface.co/facebook/audiogen-medium · S39 https://huggingface.co/cvssp/audioldm2 · S40 https://huggingface.co/FunAudioLLM/PrismAudio
S41 https://huggingface.co/MuScriptor/muscriptor-large
