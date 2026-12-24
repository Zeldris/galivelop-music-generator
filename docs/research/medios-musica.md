# Medios para producir la música (consultado el 2026-12-23)

Marcas: **[O]** oficial (doc, código, licencia) · **[E]** estudio · **[Op]** opinión o prensa/blog · **[C]** juicio propio, sin probar.
Nada se ha instalado, generado ni escuchado. No repite `docs/research/compositor-productor.md`.
AC = `~/.local/share/galivelop-audio/src/acestep.cpp` (commit dea01b4, 2026-12-14; es también el último del repo hoy).

## 0. Lo que cambia el cuadro
- Las Tomas de ACE-Step no tienen Escucha apuntada (`docs/tasks/P-nqezbg.md`, paso 4 sin marcar). El rechazo fue a la síntesis por código.
- En un banco reciente, expertos pusieron ACE-Step 1.5 **último de 6 en instrumental** (2,42/5; Stable Audio 3 Medium 3,02; los
  comerciales ~3,9) [E] https://arxiv.org/abs/2612.11348 . No dice qué variante de ACE-Step, ni trata música acústica aparte.
- Hay un modelo nuevo que **sigue una partitura** (ACE Music v1 Flash, §4). Es lo más parecido a «componer con marcas» y sonar tocado.

## 1. ACE-Step 1.5 y este acestep.cpp
| Modo | Aquí | Modelo | Nota [O: AC/docs/ARCHITECTURE.md] |
|---|---|---|---|
| text2music | sí | turbo (montado) | duración aproximada y BPM como «ancla» [O: Tutorial] |
| cover | sí, `--src-audio` | turbo | pasa por códigos a 5 Hz: pierde microtiempo, reinterpreta libre; duración = la de la fuente |
| cover-nofsq | sí | turbo | se queda cerca de estructura, melodía y timbre; `--ref-audio` = fuente; fuerza 0,2-0,5 |
| repaint / outpaint | sí | turbo | `repainting_start/end` en s; fuera se copian los latentes, corte duro sin fundido; la doc oficial da 3-90 s |
| audio de referencia | sí, `--ref-audio` | turbo | guía timbre y mezcla, no el momento [O: Tutorial] |
| lego / extract / complete | sí, por JSON | **solo base** (2,55 GB Q8, sin bajar) | instrumentos: guitar, strings, woodwinds, keyboard... |
| audio_codes | sí | - | salta el LM; 5 códigos/s. [C] se podrían cortar y pegar, sin probar |
| LM 1.7B / 4B | sí | 1,98 / 4,46 GB Q8 | más «conocimiento», mismos datos de entrenamiento [O: Tutorial] |
| SFT / base | sí | 2,55 GB Q8; 50 pasos | HF puntúa turbo «Very High» y SFT «High»: SFT no es mejor por sí |
| XL turbo/sft/base | sí | 5,31 Q8 / 2,99 Q4_K_M | [C] Q8 muy justo en la Deck (turbo 2B ya ocupó 4,2 GB de GTT); probar Q4 |

Pesos MIT. Tamaños: https://huggingface.co/Serveurperso/ACE-Step-1.5-GGUF (mod. 2026-09-12). Modelos: https://huggingface.co/ACE-Step/Ace-Step1.5
- El LM usa semilla aleatoria [O]: para repetir una Toma hay que guardar la petición que sale de `ace-lm` (con los códigos).
- **Captions** [O] https://github.com/ace-step/ACE-Step-1.5/blob/main/docs/en/Tutorial.md : estilo, instrumentos concretos, emoción,
  timbre, producción; «concreto gana a vago»; BPM, tono y compás en sus campos. Estructura en `lyrics` con etiquetas (`[Intro - ...]`).
  Ejemplo [C]: «instrumental chamber folk waltz, fingerpicked nylon-string guitar, solo cello melody, wooden recorder replies,
  close small-room recording, warm, unhurried, no drums, no synths».
- **Debilidades:** no hay sección oficial. Declaradas: BPM extremos y tonos raros inestables; piezas largas se repiten [O]. Brillo
  metálico en sostenidos y platillos [Op] https://www.it-jim.com/blog/best-open-source-ai-music-generator/ ; un usuario dice que no
  puede con la guitarra y que cover salió sin relación con la fuente [Op] https://github.com/ace-step/ACE-Step-1.5/discussions/235
- No encontré método de terceros fiable para que siga una estructura con tiempos; lo oficial son etiquetas, varias semillas y repaint.

**Para clavar marcas** [C]:
1. **Generar por secciones y unir: la mejor.** Los dos silencios ya cortan la pieza en 0-42,4 · 44,8-58,8 · 59,9-70,4: las costuras
   caen en silencio. Mismo BPM, tono y caption; recorte a compás y estirado ≤ 3 %; los silencios se imponen al editar (no pedírselos al modelo).
2. **cover-nofsq sobre una guía hecha por código:** conserva duración y marcas; riesgo: conservar también lo «de niño» de la guía.
3. **repaint:** para rehacer un tramo que falle; no fija golpes dentro del tramo.

## 2. Instrumentos muestreados libres
| Banco | Licencia [O] | Tamaño | Sirve para | URL |
|---|---|---|---|---|
| VSCO 2 CE | CC0 | ~3 GB | violín y contrabajo solo, secciones, flauta, oboe, clarinete, fagot, arpa, marimba, glock | https://versilian-studios.com/vsco-community/ · https://github.com/sgossner/VSCO-2-CE |
| VCSL | CC0 | ~6 GB el repo | flautas de pico, arpas, salterio, strumstick, dan tranh, pianos, claves | https://github.com/sgossner/VCSL |
| FreePats guitarra española | CC0 | no visto | nylon; según un listado, 1 capa de fuerza [Op] | https://freepats.zenvoid.org/Guitar/acoustic-guitar.html |
| Karoryfer Bigcat Cello | CC0 | no visto | chelo solo (Merciful/Vengeful son de pago) | https://sfzinstruments.github.io/strings/ |
| Salamander Grand | **CC BY 3.0** (acreditar) | 296 MB SF2 - 1,18 GB | piano | https://freepats.zenvoid.org/Piano/acoustic-grand-piano.html |
| FluidR3 GM | MIT [Op: foros y Debian] | no visto | todo GM, calidad básica | https://musescore.org/en/node/269801 |
| Sonatina SO | **CC Sampling Plus 1.0: evitar** | - | prohíbe usar la obra para promocionar otra cosa | https://github.com/peastman/sso · https://creativecommons.org/licenses/sampling+/1.0/ |

- **No encontré** laúd ni zanfona libres, ni viola solista libre.
- Render: `sfizz_render --sfz X --midi Y --wav Z -s 48000 --use-eot` (BSD-2; varios instrumentos con `--channel-sfz`)
  [O] https://github.com/sfztools/sfizz/blob/develop/clients/sfizz_render.cpp . FluidSynth (LGPL), solo SF2; `-F` para archivo
  [C, no verificado]. Ninguno está instalado; haría falta imagen de podman (quizá compilar sfizz).
- **Naturalidad:** el violín VSCO 2 «usable pero no muy realista», sin legato ni round robin [Op] https://plugins4free.com/plugin/2540 ;
  VSCO 2 CE solo trae sostenidos, staccato, pizz, trémolo [O: carpetas]. [C] Lo pulsado y percutido (guitarra, arpa, piano, marimba)
  convence a nivel de frase; arco y viento solista cantando, no. No hallé opiniones sobre Bigcat ni FreePats.

## 3. Juzgar sin oír
| Modelo | Licencia [O: HF/GitHub] | Tamaño | CPU | Relación con humanos |
|---|---|---|---|---|
| Audiobox Aesthetics | CC BY 4.0 | 0,83 GB | [C] sí | r=0,20 en preferencia musical [E, citado en arXiv 2603.22677]; mide más producción |
| SongEval (usa MuQ) | código: LICENSE Apache-2.0, README dice CC BY-NC-SA; MuQ: **CC BY-NC** | MuQ 2,7 GB repo | sí, `--use_cpu True`, lento [O] | pensado para canciones; fuera de su banco, en voz: SRCC 0,49 por pista y 0,60 por sistema; sin dato instrumental [E] arXiv 2612.11348 |
| CLAP larger_clap_music | Apache-2.0 | 0,78 GB | [C] sí | texto-audio, no calidad |
| MuQ-Eval | pesos no comprobados (base NC) | ~310 M parám. | sin dato | SRCC 0,84 por clip, 0,96 por sistema (MusicEval); flojo con tono y tempo [E] https://arxiv.org/html/2603.22677 |
| GroovaScore (2026-12-17) | **solo investigación no comercial: no usar** | 4 cabezas de 0,1 GB + MuQ | sin dato | SRCC 0,89 instrumental IA [E, sus autores] |

- Sesgo: los evaluadores tipo SongEval sobrepuntúan el pop y castigan otros géneros [E] https://arxiv.org/abs/2607.13903 . Un vals de
  cámara es justo ese caso.
- [C] **Uso admisible:** descartar la peor mitad de N tomas *del mismo encargo*, nunca elegir ni comparar código con modelo. Audiobox
  (licencia limpia) + CLAP (¿suena a lo pedido?). Calibrar: apuntar cada Escucha y ver si la nota habría acertado; si no, quitarlo.
  Con modelos NC, preguntar a la persona (filtro interno para un vídeo comercial: zona gris).
- Sirven más, y son gratis [C]: repetición de compases, recortes, silencios, huecos, duración, onsets en marcas.

## 4. Otros modelos locales
| Modelo (fecha) | Licencia de pesos | Aquí | Para nosotros |
|---|---|---|---|
| **ACE Music v1 Flash** (~2026-12-11 [Op]) | propia [O]: comercial hasta 500 000 USD/año; salidas sin atribución; no ofrecerlo como servicio | C++ Vulkan/CPU; LM 4,3 GB (4 bit) + DiT/decoder 5,2 GB, medido en M5 Max; APU AMD **sin medir**; ~13 GB de disco | instrumental; `--score song.abc` sigue melodía, acordes, tempo y compás; `retake --at`; etiquetas de sección |
| **Stable Audio 3 small-music** (2026-05) | Stability Community [O]: < 1 M USD, registro para uso comercial; descarga con cuenta | **CPU**, ≤ 120 s, ~3,5 GB | inpaint de varias regiones y audio a audio; calidad del small sin dato (el banco midió Medium, que pide CUDA) |
| YuE2 (2026-09) | CC BY-NC + permiso a creadores [Op] | sin comprobar | licencia dudosa |
| DiffRhythm 2 / HeartMuLa | Apache-2.0 | 5 / 16 GB repo | canciones; DiffRhythm 2 quedó último en vocal: no |

URLs: https://github.com/ACE-Music/ACE-Music-V1-Flash (docs/PROMPTING.md, INSTALL.md) · https://huggingface.co/ACE-Music/ACE-Music-V1-Flash/raw/main/LICENSE ·
https://github.com/Stability-AI/stable-audio-3 · https://stability.ai/community-license-agreement
- Flash se compara muy por encima de ACE-Step 1.5 en su propio README de resultados (casi todo canciones con voz; autoevaluado). Cuánto
  respeta los tiempos de la partitura **no está documentado**.
- YouTube (2026-12-04): la música 100 % IA deja de cobrar del reparto de suscripciones; no es prohibición ni habla de fondos de vídeo
  [Op] https://www.tubefilter.com/2026/12/07/youtube-demonetizing-ai-music/ . Revisar la ayuda oficial antes de publicar.

## 5. Rutas, por orden [C]
| # | Ruta | Esfuerzo | Riesgo |
|---|---|---|---|
| 1 | **Híbrida por secciones:** el modelo toca, el código edita a marcas (secciones, corte a compás, estirado leve, silencios, acento muestreado en marcas clave) | medio | tono/timbre distintos entre secciones; compás irregular del modelo al cortar |
| 2 | **Partitura propia → Flash `--score`**, luego medir deriva y ajustar | medio-alto (instalar, ~13 GB) | no cabe o no corre en la APU; no respeta tiempos |
| 3 | **Muestreada:** partitura mejor + CC0 pulsados (guitarra, arpa, piano) | medio | marcas exactas y derechos limpios, pero puede volver a sonar a alumno; el fallo señalado fue la elección |
| 4 | **Guía → cover-nofsq** | bajo | o suena a la guía o se separa de las marcas |
| 5 | **Stable Audio 3 small** con inpaint | medio | calidad desconocida; licencia y registro |

Antes de cualquier ruta: acordar **qué música pide el vídeo** (referencia de carácter en palabras); fue la causa apuntada del rechazo.

**Experimento mínimo (sin descargar nada; necesita GPU y su candado):**
- A: 6 semillas turbo del tramo 0-42,4 con caption acústico (la Toma de 60 s costó ~1-2,5 min) y quedarse 2 por medidas.
- B: cover-nofsq (fuerzas 0,2 y 0,5) del vals por código ya existente.
- Escucha ciega: A, B y el original, al mismo LUFS. Si gusta A: ruta 1. Si gusta B: ruta 4 (marcas gratis). Si ninguna: el turbo 2B no
  basta; segunda ronda **con permiso para descargar**, una variable cada vez: XL Q4 + LM 1.7B, y Flash con una partitura de 8 compases
  (mirar de paso si cabe en la Deck y cuánto se desvían los tiempos). Ruta 3 solo como tercera ronda, con guitarra + arpa CC0.

## Sin comprobar
Memoria y velocidad de XL, SFT, base, Flash y SA3 en la Deck; cuánto respetan tiempos cover-nofsq y `--score`; si lego/complete
devuelven pista suelta o mezcla; licencia de YuE2 en su ficha; fecha exacta de Flash; tamaños de FreePats y Bigcat; Content ID.
