# GVMG-5: herramientas y modelos para componer con calidad (2026-12-23)

Marcas: [O] fuente oficial o de los autores, [E] estudio independiente, [Op] opinión de usuarios o blogs, [C] juicio mío.
No se ha oído, descargado ni instalado nada. Complementa `docs/research/medios-musica.md` y no lo repite.
Máquina: `df` da 37 GB libres en /home (el encargo decía ~20) y `free`, 14 GB de RAM con ~7 disponibles.

## 0. Respuesta corta [C]

- Para un vídeo de 70 s, una pista hecha por personas con licencia clara ganará muy probablemente en sonido a todo lo local.
- En local hay dos cosas nuevas que probar: Stable Audio 3 **Medium** sin CUDA, y componer en MIDI o ABC para tocarlo con un buen instrumento.
- «Agudos que chirrían, graves que vibran»: antes de cambiar de modelo, saber en qué altavoz se escucha (sigue sin respuesta).

## 1. Qué se puede copiar del repo de voces

Rutas relativas al repo `galivelop-voice-generator`.
- Candidatos filtrados primero por licencia; descartados los no comerciales: `docs/investigacion/2026-11-17-motores-via1-deck.md`.
- Retador contra control (Chatterbox contra Qwen3), mismas referencias, frases y semilla; se cambia solo si suena claramente mejor: mismo archivo §7, `docs/questions.md` Q-3.
- Medir en la propia Deck (velocidad, Vulkan frente a CPU): `docs/investigacion/2026-10-25-banco-deck.md`.
- Descartes automáticos: las tomas de Chatterbox se aceptaron por duración y eran un pitido: `docs/records/pending.md` (entrada del 2026-11-17).
- Igualar nivel antes de puntuar (-23 LUFS): `verif/nisqa_eval.py`.
- Ficha de escucha con criterios sí / no / sin oír y eliminatorios: `gvoice/listening.py`, `docs/plan.md`.
- Ajustar de una variable en una; con pocas tomas las diferencias pequeñas no dicen nada: `docs/investigacion/2026-12-23-tono-y-castellano.md`.
- **No encontré escucha a ciegas formal** en ese repo. Aquí conviene añadirla [C].

Ficha propuesta para música [C]: nombres al azar, mismo LUFS y mismo altavoz; eliminatorios: chirrido, grave que vibra, ruido, ritmo repetitivo.

## 2. Modelos

### 2.1 Audio

| Modelo | Licencia | Tamaño | Sin CUDA | Calidad, evidencia |
|---|---|---|---|---|
| Stable Audio 3 Medium | [Community](https://stability.ai/community-license-agreement) [O]: comercial gratis < 1 M USD/año, con registro; las salidas son de quien las genera | [GGUF](https://huggingface.co/thepatch/stable-audio-3-medium-GGUF): Q8 2,35 GB, Q5 1,67, Q4 1,53, más codificador de texto (T5Gemma, términos Gemma) | Vulkan en [sa3.cpp](https://github.com/betweentwomidnights/sa3.cpp) (MIT); sin medidas en APU | Ver abajo |
| Stable Audio 3 small-music | igual | [GGUF](https://huggingface.co/thepatch/stable-audio-3-small-music-GGUF) | CPU | Bastante peor que Medium |
| MiniMax Music 3.0 (pesos 2026-08) | **Sin confirmar**: se cita [licencia propia con atribución](https://rits.shanghai.nyu.edu/ai/minimax-opens-music-3-0-weights-no-territorial-carve-out-this-time/) [Op]; una [copia GGUF](https://huggingface.co/molbal/Minimax-Music3-GGUF) dice otra | Q4: 1,39 + 5,38 GB | [ComfyUI o audio.cpp](https://huggingface.co/audio-cpp/MiniMax-Music3-GGUF); Vulkan sin verificar | Muy justo para la Deck [C] |

- Banco [GroovaScore](https://arxiv.org/html/2612.11348) [E], instrumental juzgado por expertos: Mureka 4,17, Suno V6 3,92, Lyria 3 Pro 3,90, **Stable Audio 3 3,02**, MiniMax 2.5 2,92, ACE-Step 1.5 2,42 (variante sin precisar).
- [Artículo de Stable Audio 3](https://arxiv.org/html/2605.17991v1) [O, de los autores; 14 oyentes]: musicalidad Medium 4,15; small-music 3,15; ACE-Step 1.5 XL turbo 3,15. Tiempos medidos en GPU H200, no trasladables.
- Por tanto, Medium es el mejor candidato local nuevo; small-music no merece la prueba como sustituto [C].

### 2.2 Variantes de ACE-Step

- [Versiones](https://github.com/ace-step/ACE-Step-1.5/releases) [O]: la serie XL pide 12 GB de VRAM; la 0.1.7 activó una corrección del muestreador (DCW). No he comprobado si acestep.cpp la incluye.
- [ScragVAE](https://huggingface.co/scragnog/Ace-Step-1.5-ScragVAE) (tercero, MIT, GGUF 322 MB): decodificador que realza agudos, sin pruebas de escucha. Puede empeorar el chirrido [C].
- No encontré otro modelo local nuevo solo instrumental. MusicGen es no comercial; YuE2 también y es vocal.

### 2.3 Partitura (MIDI o ABC)

| Modelo | Licencia | Qué da | Evidencia |
|---|---|---|---|
| [Text2midi](https://github.com/AMAAI-Lab/Text2midi) | código MIT; pesos sin confirmar; CPU | texto a MIDI multiinstrumento | [11 oyentes](https://arxiv.org/html/2412.16526) [O]: 4,62/7; MuseCoco 4,40; MIDI real 5,79 |
| [midi-model tv2o](https://huggingface.co/skytnt/midi-model-tv2o-medium) | Apache-2.0; ONNX | multiinstrumento, ~0,2 B | sin escuchas; datos recogidos de la red |
| [Aria](https://huggingface.co/loubb/aria-medium-base) | Apache-2.0 | solo piano, 0,7 B | no verificada |
| [NotaGen](https://github.com/ElectricAlexis/NotaGen) | código MIT; pesos sin declarar | ABC clásico, ~8 GB el grande | [artículo](https://arxiv.org/pdf/2502.18008) no revisado a fondo; se le pide «compositor», choca con no imitar |
| [Moonbeam](https://github.com/guozixunnicolas/Moonbeam-MIDI-Foundation-Model) | Apache-2.0 | base MIDI | ajustes condicionales pendientes |
| [MIDI-RWKV](https://arxiv.org/pdf/2506.13001) | sin revisar | rellenar huecos | escucha de los autores |

- El propio agente escribiendo ABC es lo más barato; no encontré comparación fiable de su calidad musical ([aquí](https://arxiv.org/html/2601.22764), solo métricas automáticas). La música ya rechazada era código escrito por un agente [C].
- Ninguno de estos modelos tiene prueba independiente de fraseo y contrapunto a nivel profesional.

## 3. Instrumentos

| Instrumento | Licencia y precio | Linux sin pantalla | Nota |
|---|---|---|---|
| Pianoteq (modelado físico) | [139 / 269 / 399 EUR](https://www.modartt.com/buy) [O, 2026-12-23]; paquetes [guitarra clásica y arpa](https://www.modartt.com/harp), 49 EUR cada uno | Sí: `--headless --midi --wav`, según el [foro](https://forum.modartt.com/viewtopic.php?id=11200) [Op] | La [prueba gratis](https://www.modartt.com/pianoteq) silencia teclas y se corta. **Licencia para grabaciones comerciales sin verificar** |
| [Decent Sampler](https://www.decentsamples.com/product/decent-sampler-plugin/) | gratis; cada biblioteca, su licencia | Sin orden de render; quizá con [pedalboard](https://spotify.github.io/pedalboard/) (GPL-3), sin probar | No prometer |
| [Guitarras SFZ](https://sfzinstruments.github.io/guitars/) y [bajos](https://sfzinstruments.github.io/basses) | varios CC0 (Karoryfer) | sfizz | eléctricas sobre todo; no hay nailon |
| [Arpa FreePats](https://freepats.zenvoid.org/OrchestralStrings/harp.html), [guitarra de acero](https://freepats.zenvoid.org/Guitar/steel-acoustic-guitar.html) | CC0; GPLv3 con excepción | sfizz / FluidSynth | pequeñas |
| [GeneralUser GS](https://simplesoundbank.com/guides/best-free-soundfonts/) | gratis para uso comercial [Op] | FluidSynth | solo boceto |
| [Spitfire LABS](https://support.spitfireaudio.com/en/articles/12247087-what-is-happening-to-labs) | pasó a Splice INSTRUMENT [O] | sin Linux | descartado |
| [Muse Sounds](https://musescore.org/en/node/344132) | términos sin leer [Op] | [CLI de MuseScore](https://musescore.org/en/print/book/export/html/329209?toc=1), sin probar | no usar sin leer el EULA |

- No encontré biblioteca gratuita claramente mejor que VSCO 2 / VCSL con evidencia independiente. El salto probable es Pianoteq, y solo en piano y pulsados (no en viela ni clarinete bajo) [C].
- No verificados: percusión de mano CC0, contrabajo Meatbass, SWAM, Virtual Playing Orchestra, muestras de Iowa.

## 4. Que suene tocado y producido

- [Pianist Transformer](https://github.com/yhj137/PianistTransformer) ([artículo](https://arxiv.org/abs/2512.02652)): MIDI plano a MIDI interpretado, CPU, ~270 MB, código Apache-2.0; solo piano; licencia de pesos sin verificar. SyMuPe queda fuera por pesos no comerciales ([panorama RenCon](https://arxiv.org/pdf/2605.02059)).
- [ffmpeg](https://ffmpeg.org/ffmpeg-filters.html): `adynamicequalizer` (recorta solo cuando un agudo se pasa), `afir` (reverberación por convolución), `deesser`, `loudnorm`. Añadir un paso alto contra el grave que vibra [C].
- Respuestas al impulso: [EchoThief](http://www.echothief.com/) permite usarlas para crear obra derivada como reverberación [O]; [OpenAIR](https://www.openair.hosted.york.ac.uk), licencia por cada respuesta; [MAIR](https://zenodo.org/records/2639677), CC BY 4.0 (contenido sin revisar).
- Reparar audio de IA: [SonicMaster](https://github.com/AMAAI-Lab/SonicMaster) existe, sin velocidad en CPU conocida; no hay evidencia de que arregle la aspereza de un modelo. AudioSR añadiría agudos: no [C].
- Orden [C]: ecualización y nivel primero; si el defecto sigue, es de la toma y se tira.

## 5. Fuera de la máquina (solo información: la regla prohíbe enviar encargos fuera)

| Servicio | Precio y condiciones (2026-12-23) |
|---|---|
| [Suno](https://suno.com/pricing) [O] | gratis sin descarga ni uso comercial; Pro 10 USD/mes (8 anual), 20 descargas, comercial sí |
| [ElevenLabs Music](https://elevenlabs.io/music-terms) [O, 2026-10-09] | uso comercial en línea (gratis, con atribución); el plan gratis no descarga; hay que declarar la IA. Starter ~6 USD/mes [Op] |
| Udio | cerró las descargas tras el acuerdo de 2025 ([prensa](https://www.timesfreepress.com/news/2025/nov/03/ai-song-generator-udio-offers-brief-window-for-downloads-after-universal-settlement-upsets-users/)); estado en 2026 sin verificar |
| Lyria 3 Pro | ~0,08 USD por canción, **sin verificar** en la [página oficial](https://ai.google.dev/gemini-api/docs/pricing) |
| [RunPod](https://www.runpod.io/pricing) [O] | GPU por hora: A5000 0,27, RTX 4090 0,89 USD. También es sacar el encargo fuera [C]. Vast.ai: precios no visibles |
| [Biblioteca de audio de YouTube](https://support.google.com/youtube/answer/3376882) [O] | gratis, monetizable, sin reclamaciones de Content ID; algunas piden crédito |
| [Incompetech](https://incompetech.com/music/royalty-free/licenses/) [O] | CC BY con crédito, o licencia de pago sin crédito |
| [Pixabay](https://pixabay.com/service/terms/) [O] | gratis y comercial; no redistribuir suelta; no dice nada de Content ID |
| Epidemic ([oficial](https://www.epidemicsound.com/pricing/)) y Artlist | ~10 USD/mes anual [Op](https://photutorial.com/artlist-vs-epidemic-sound/); precio oficial no legible, ni qué pasa con lo publicado al darse de baja |
| FreePD | se anuncia CC0 ([copia](https://a.ocv.me/pub/stuff/music/freepd/README.md)) [Op]; estado actual sin verificar |

YouTube y la música de IA [O]:
- [2026-12-04](https://blog.youtube/news-and-events/youtube-ai-music-artist-protections/): empieza a excluir las pistas «totalmente de IA» del reparto de suscripciones; no define el término ni habla de anuncios.
- [Monetización](https://support.google.com/youtube/answer/1311392): no vi regla propia para música de IA; sí contra contenido repetitivo, masivo o reutilizado.
- [Content ID](https://support.google.com/youtube/answer/2605065): exige derechos exclusivos; CC, dominio público y bibliotecas no valen para registrar. Una pista de IA sin exclusividad probablemente tampoco [C].
- Si la música de fondo generada obliga a marcar [contenido sintético](https://blog.youtube/news-and-events/disclosing-ai-generated-content/): sin verificar.

## 6. Recomendación [C]

**Ruta 1: pista hecha por personas, ajustada a las marcas.**
- Primera prueba: 3 pistas de la Biblioteca de YouTube montadas sobre el vídeo con `video.mjs mix`; los silencios de 42,4-44,8 y 58,8-59,9 se hacen editando.
- Se abandona si ninguna encaja con el carácter o la persona quiere música propia.
- Coste 0 y una hora o dos de la persona y del agente. Riesgo bajo; poco original y otros la usan.

**Ruta 2: Stable Audio 3 Medium en la Deck (sa3.cpp, Vulkan).**
- Antes: saber el altavoz y que la persona apruebe el registro en Stability (una cuenta) y la descarga (~2,3 GB más codificador).
- Primera prueba: 6 tomas del mismo encargo, a ciegas contra ACE turbo y Flash, mismo LUFS.
- Se abandona si no cabe en memoria, tarda más de ~15 min por toma o vuelve la misma queja.
- Coste 0 EUR. Riesgo medio: nadie lo ha medido en esta APU.
- Aparte y barato, sobre tomas ya hechas: ecualización dinámica y paso alto; ScragVAE solo si sigue la queja de sonido.

**Ruta 3: partitura, interpretación y buen instrumento.**
- Primera prueba: 8 compases (agente, Text2midi o dominio público), interpretados y tocados por Pianoteq de prueba y por sfizz; solo sonido y fraseo.
- Se abandona si la composición propia vuelve a sonar a principiante aun con el mejor instrumento (con una obra de dominio público se separa sonido de composición).
- Coste 0 para probar; 139-269 EUR si se queda Pianoteq (leer antes su licencia). Riesgo alto en composición, bajo en ruido y agudos.

**¿Gana una pista hecha?** Sí, para este vídeo es lo más probable. Las rutas 2 y 3 valen la pena para los siguientes, si la persona quiere música propia.
