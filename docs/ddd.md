# DDD: galivelop-music-generator

> **Estado:** borrador 1 (2026-12-22), escrito desde `galivelop-social-manage` (SM-127). Lo decidido por la persona está en «Decisiones»; el resto
> es propuesta y se revisa aquí.

## 1. Propósito

Generar en local la música de los proyectos Galivelop **con un mínimo de calidad garantizado**, y entregarla a los repos que la piden.

Nace de un problema concreto: la música del vídeo de apertura de YouTube se hacía con código, nota a nota, y cada retoque era una lotería (cuatro
versiones, y la última peor que la anterior). Hace falta un proceso repetible, no más retoques a ciegas.

**Hecho cuando** otro repo pide una música por `gvsd` y recibe un audio que ha pasado las medidas y que la persona ha elegido, con su licencia y
con lo necesario para volver a generarlo.

## 2. Lenguaje del dominio

| Término | Qué es |
|---|---|
| **Encargo** | Lo que se pide: uso, estilo, duración, tempo y qué evitar. Llega de otro repo por `gvsd` |
| **Toma** | Un audio generado para un Encargo, con su semilla. Siempre varias por Encargo |
| **Motor** | Lo que genera las Tomas. El primero, ACE-Step 1.5 |
| **Medidas** | Control automático que descarta una Toma: volumen, picos, formato, silencios y duración. No dice si gusta |
| **Escucha** | La persona oye las Tomas que pasan y elige. El agente no puede oír |
| **Pieza** | La Toma elegida, terminada y guardada |
| **Ficha** | Lo que acompaña a cada Toma: motor, licencia, petición, semilla y medidas |
| **Biblioteca** | Las Piezas ya aprobadas. Se mira antes de generar |
| **Motivo** | Melodía corta común a los vídeos de la marca |
| **Dirección** | La hoja de un Encargo (`encargos/<id>.direccion.json`): vídeo mirado, qué tiene que hacer sentir la música, vetos y quién los pidió, `materiales`, Muestras y elección |
| **Muestra** | Un audio de 45 s o menos, y como mucho la mitad de la pieza, que prueba una Dirección posible. No pide hoja ni admite `audio_codes` |
| **Puerta** | Control que niega generar la pieza entera mientras la Dirección no esté elegida por la persona y la imagen, la voz y los efectos no sean definitivos |
| **Registro de Escuchas** | `docs/records/escuchas.jsonl`: lo elegido, aprobado y rechazado, con `palabras` (cita literal) o `resumen` (si no lo es), la fuente y el caso al que se aplica. Un rechazo nuevo lleva sus `causas` |

## 3. Recorrido

Encargo → buscar en la Biblioteca → Tomas → Medidas → Escucha → Pieza con su Ficha → Entrega por `gvsd`

## 4. Invariantes

1. Ninguna Pieza sin Escucha de la persona: las Medidas solo descartan.
2. Ninguna Pieza sin Ficha: origen, licencia, petición y semilla.
3. Una Toma que no pasa las Medidas no se ofrece a la persona.
4. Se genera en local: ningún encargo sale a un servicio externo.
5. Se usa la GPU con el candado común, `~/.local/state/galivelop/gpu.lock`, y no se empieza con menos de 4 GB de memoria libre.
6. No se imita a un artista ni una canción concreta.

Medidas de partida, las de `prototipo/tomas.py`: −14 LUFS (±1), pico de −1 dBTP (margen de 0,2), 48 kHz estéreo, sin huecos de silencio antes del
final y duración pedida ±3 s.

### Dirección musical (Q-10, `prototipo/direccion.py`)

Se obliga el proceso, no el gusto: ningún script mira ni lista géneros, instrumentos, tempo, armonía ni medio.

- La Puerta pide una hoja válida, dos Muestras o más con direcciones distintas (Q-102), al menos una fuera de lo conocido y una elección de la persona
  que conste en el Registro de Escuchas. La aplican `tomas.py` y `ghffwg.mjs`. Para una Muestra, el encargo lleva `"tipo": "muestra"` y
  `pieza_s`, los segundos de la pieza entera.
- La pieza entera nace de la Muestra elegida: su encargo o plan lleva en `muestra` el id de esa Muestra. Sin él, o con otro, no se genera. El plan
  `encargos/P-ghffwg.plan.json` es el vals rechazado, no nace de ninguna y queda negado.
- **Materiales cerrados (Q-103 y Q-104):** la hoja lleva `materiales`, con `imagen`, `voz` y `efectos`, cada uno `cerrado` (`fecha` y `fuente`),
  `pendiente` (`falta`) o `no lleva` (`motivo`). Con uno pendiente no hay pieza entera. Se consulta con
  `direccion.py puerta` (sale en 3 si se niega); lo aplican también `apertura.py`, `hueste.py` y `leyenda.py`, sin opción para saltárselo y con la Puerta entera, también
  la elección. Lo `cerrado` no lleva `falta`, y ni él ni la elección llevan una fecha posterior a hoy.
- Las seis hojas elegidas antes de la regla (`EARLIER_SHEETS`, una lista fija por id) valen sin `materiales`, sin `escenas` y sin `segundos`.
- Una Muestra dura 45 s o menos, y como mucho la mitad de la pieza (de una de 60 s, 30 s): una que dura casi lo mismo es la pieza entera. Al generarla,
  lo que dura la pieza sale de `pieza_s` de su encargo, y sin ese dato no hay Muestra; en la hoja, de `escenas`, y solo se le mira a la elegida. Los encargos
  de Muestra anteriores (`EARLIER_SAMPLES`) valen mientras no cambien.
- En la hoja, cada Muestra lleva `ficha` (la de `tomas.py`; absoluta, con `~` o desde la carpeta de la hoja), que tiene que existir y ser de 45 s o
  menos; la elegida, además, como mucho la mitad de la pieza. Si no está en la máquina, `huella` (el sha256 del WAV) con sus `segundos`. Dos Muestras no pueden ser el mismo audio.
- La elección solo la apunta `direccion.py elegir`, con las palabras literales de la persona. Manda la última Muestra elegida del
  Registro: la hoja tiene que coincidir con ella en muestra, palabras y fecha, y un rechazo posterior de esa Muestra cierra la Puerta.
- El Registro es uno, el de este repo; solo crece (`direccion.py escucha`) y se lee antes de proponer (`direccion.py consultar`). Un rechazo vale para su caso, no como veto. Cada rechazo nuevo lleva sus causas (GVMG-13): la comprobación que las cubre o por qué no se miden.
- Los avisos (ritmo plano, compases iguales, voces dobladas) no bloquean; se aceptan con un motivo en `avisos_aceptados` del plan.
- Excepción: `encargos/D-lofi.json`, decidido antes de la Puerta, mientras no cambie. `lofi.mjs`, `prueba.mjs` y
  `prueba2.mjs` son historia y no la aplican.

### Método para poner música a una escena (GVMG-94, 2026-12-31)

Lo pidió la persona tras rechazar la primera apertura de Tarkor. Vale para cualquier vídeo y género; sus fuentes, en `docs/research/musica-y-escena.md`.
**Regla de fondo:** la fuerza se pone en los huecos de la voz, no debajo de ella. La voz dice, la música contesta.

**Tres fases (Q-104).** Valen para quien encarga la música y quien la hace, sean personas o agentes. No se pasa a la siguiente sin cerrar la anterior; los pasos son los de la lista de abajo.

- **Fase 1, guion con imágenes** (pasos 1 a 4, con tiempos aproximados si la voz o la imagen no están). Quien pide sin diseño final manda, por escena: imagen o
  boceto, qué se ve, qué se siente, qué se oye y segundos aproximados, y dice qué es definitivo. Si el Origen (una persona, otra herramienta o, por
  ejemplo, un pedido por `gvsd`) pide música sin el diseño final ni ese guion, se le contesta pidiéndolo. Salen la dirección, los instrumentos que se proponen y la hoja de escenas, con sus `materiales`.
- **Fase 2, prueba de sonidos y Muestras** (paso 5): primero, unos segundos de cada sonido de la paleta, rotulados y sin componer. Quien va a decidir la
  música los escucha y dice si es ese mundo: ahí se confirman los instrumentos. Después, con ellos, las Muestras (dos como mucho, trozos cortos) y la
  elección de una, que se apunta en la hoja.
  Después se construye por capas (Q-107): una base de **dos** instrumentos sobre una sola frase que se repite; cuando quien decide la da por buena, entra un tercero,
  y luego como mucho otro, cada uno para cambiar algo (ritmo, tempo, carácter). Nunca se juntan de golpe los sonidos que han gustado sueltos.
  El orden, en «Orden de capas», abajo.
- **Fase 3, la pieza** (pasos 6 a 10): nace de la Muestra elegida, y solo con la imagen, la voz y los efectos cerrados; la Puerta lo impide si falta algo. Antes se repiten los pasos 1 y 3 con
  los tiempos definitivos.

**Orden de capas (D-27).** Con cada capa cerrada en la Escucha se pasa a la siguiente; lo ya cerrado no se cambia para que quepa lo nuevo.

0. **Boceto**, sin sonido: los tiempos de la voz, el plan entero (dónde crece, dónde baja, el único máximo), el tempo, el tono y el motivo.
1. **Primer plano y pulso:** la base de dos instrumentos.
2. **Segundo plano:** uno o dos que contestan o armonizan en los huecos de la base.
3. **Fondo:** coros y notas tenidas, que dan tamaño.
4. **Efectos:** tormenta, grito, golpes. Con su segundo exacto desde el boceto.
5. **Voz:** se coloca y se mezcla al final, pero su sitio se reserva en el paso 0. Si se deja para el final de verdad, obliga a rehacer las capas.

El plano es un papel, no un instrumento: cambia a lo largo de la pieza, y **solo uno va delante a la vez**. Cuando habla la voz, la voz es el primer plano.
No todos tocan todo el rato. Cada capa nueva se prueba con ella y sin ella: si no cambia nada, sobra.

**Del rechazo de la apertura (Q-103):**

- La música baja de volumen y no se corta para dejar paso a nada, salvo que la persona pida silencio. `apertura.py` todavía exige
  cero entre 16 y 21 s; se cambia al componer la música nueva (`docs/tasks/P-hfva98.md`).
- Los defectos de sonido de un efecto se disimulan aquí (distancia, ambiente, eco, un tambor encima). Una interpretación que no convence se repite.

1. **Medir la voz y la imagen**: cuándo habla, cada pausa de más de 0,4 s, los cortes. Las pausas son el sitio de la música.
2. **Intención en una frase** («la música hace que … sienta …»), el género y sus rasgos. Un veto heredado se confirma o se suelta antes de componer.
3. **Hoja de escenas** (`escenas` en la hoja de Dirección): por tramo, qué pasa, quién manda (voz, música, ambiente, efecto o silencio; **uno solo**), energía de
   0 a 10 y qué hace la música. Un único máximo.
4. **Referencias del género**: tres o más obras; se copian funciones y proporciones, nunca melodías ni timbres. Lo que no se haya oído ni medido se dice.
5. **Paleta antes que notas**: qué instrumentos pide el género y cuáles faltan en disco; se buscan (libres, D-17) antes de componer con lo que haya.
6. **Tema y arreglo**: un motivo propio de 3 a 5 notas que vuelve más grande; melodía y golpes en los huecos; bajo la voz, solo graves tenidos o agudos suaves.
7. **Ambiente**: establece el sitio y cede. Sin tonos que se deslicen: el oído los toma por animales.
8. **Mezcla por tiempos conocidos**: baja antes de cada frase y vuelve tras ella, más entre 200 Hz y 4 kHz que en los extremos. De partida, respecto a la voz:
   música debajo −10 a −13 LU, ambiente −15 a −20, música en los huecos −4 a +2.
9. **Tres pasadas antes de enseñar**: con voz (¿se entiende?), sin voz (¿es por sí sola lo que se pidió?) y tramo a tramo contra la hoja. El agente no oye: mide y
   mira espectrogramas, y lo dice.
10. **Versiones enteras y veredicto**: dos como mucho, sobre la imagen, a igual sonoridad. Lo rechazado se apunta con su causa y, si se puede medir, pasa a comprobación.

## 5. Alcance

- **Dentro:** toda clase de música y de sonido (las 30 familias de `docs/roadmap.md`), su control de calidad, su Biblioteca y su entrega; y el estudio de voz: mejorar, ajustar y montar la que da
  `galivelop-voice-generator` (D-13, D-14).
- **Fuera:** montar el vídeo y publicar (el repo que pide); generar la voz, hablada o cantada (`galivelop-voice-generator`).
- Las onomatopeyas habladas son de `galivelop-voice-generator` y los sonidos de fauna CC0 se quedan donde están.

## 6. Relación con otros repos

- `galivelop-social-manage`: primer cliente. Pide la música de sus vídeos y recibe la Pieza.
- `galivelop-video-generator`: cliente (decidido por la persona el 2026-12-22). Hace y monta los vídeos; puede pedir música. Los archivos de `P-nqezbg` van a
  `video-generator` (`gvsd notify video-generator`, con las rutas) y se avisa en el hilo a `social-manage`, que la pidió.
- `galivelop-voice-generator`: tiene avisos de saturación y silencios, y escucha A/B en su web. Su plan reclama los efectos de fauna y deja fuera el
  audio generativo «hasta verificar su licencia».
- `galivelop-runtime`: cola y candado de GPU para los generadores.
- `gvsd`: Peticiones y Entregas. Dado de alta y activo en este repo.

## 7. Lo que se ha traído

| Ruta | Qué es | Estado |
|---|---|---|
| `prototipo/tomas.py` | Genera Tomas, iguala el volumen, mide y escribe la Ficha | Ejecutado con el Motor real el 2026-12-22 |
| `encargos/D-lofi.json` | Primer Encargo: lo-fi, 74 BPM, 60 s | Medidas en `docs/tasks/P-nqezbg.md` |
| `motor/` | Cómo está montado ACE-Step en esta máquina y cómo rehacerlo | Genera en la GPU de la Deck (`Vulkan0`) |
| `prototipo/lofi.mjs`, `muestras.mjs`, `synth.mjs` | El método anterior, por código. `synth.mjs` es copia de la skill `gw-media-video` | Funcionan; se guardan como referencia y por el Motivo |
| `referencias/C3-lo-fi-74-limpia.mp3` | La mejor versión hasta ahora según la persona: **la que hay que superar** | — |
| `docs/research/audio-sistema.md` | Repos y modelos mirados, con licencia y descartes | Solo lectura de documentación |

Las demás muestras (A, B, C, C2 y C4) siguen en `~/Desktop/images-social/galivelop/youtube/musica/`.

## 8. Primer hito: tres Tomas contra la C3

```bash
python3 prototipo/tomas.py encargos/D-lofi.json ~/Desktop/images-social/galivelop/youtube/musica 1
```

1. Una sola Toma (la semilla `1`): ver si la Deck puede con ella, y cuánto tarda y ocupa.
2. Las otras dos, con las semillas `2` y `3`.
3. Escucha de la persona frente a la C3. Antes, mirar que los cascos no estén en modo llamada (mono a 16 kHz): ya hizo que todo sonara mal. La
   persona pidió que lo compruebe el agente cuando avise de que va a escuchar.
4. Si ninguna supera a la C3: probar el modelo de lenguaje mayor (1.7B) o el plan B, instrumentos grabados libres (VCSL con sfizz).

Lo que la persona ha dicho de cómo debe sonar: lo-fi, limpio, sin ruido de fondo ni crujido de vinilo. En la C4 se quitaron a la vez la
reverberación y la saturación de cinta, y le sonó bastante peor.

## 9. Riesgos

- Memoria justa en la Deck (14 GB compartidos con la GPU): la primera Toma dejó 2,6 GB disponibles y casi llenó el swap. La calidad, sin Escucha.
- La licencia MIT de los pesos no impide que YouTube reclame una pieza: se sube antes en privado y se mira.
- ACE-Step pide declarar el uso de IA y comprobar que lo generado es original.
- El Motivo se pierde si el Motor inventa la melodía. ACE-Step admite un audio de partida (versión o retoque): sin probar.

## 10. Preguntas abiertas

Ninguna. El repo es público, con licencia MIT.

## Decisiones

- **D-1** (persona, 2026-12-22): la generación de música vive en su propio repo y se comunica con los demás por `gvsd`.
- **D-2** (persona, 2026-12-22): se prueba ACE-Step 1.5 en local con tres Tomas lo-fi.
- **D-3** (persona, 2026-12-22): el estilo del vídeo de apertura es lo-fi a 74 BPM; la C3 es la mejor versión hasta ahora.
- **D-4** (persona, 2026-12-22): música y efectos van aquí; las onomatopeyas habladas, en `galivelop-voice-generator`; la fauna CC0, donde está.
- **D-5** (persona, 2026-12-22): la Biblioteca guarda en git solo la Ficha; el audio va aparte.
- **D-6** (persona, 2026-12-22): el Motivo común se mantiene, sin exigirlo en el vídeo de apertura mientras ACE-Step no esté probado con él.
- **D-7** (persona, 2026-12-22): el roadmap se divide en versiones, una rama por versión menor (`version/0.1.0`); de la 0.0.0 a la última 0.x son beta.
- **D-8** (persona, 2026-12-22): rama de trabajo → PR → rama de versión → PR → `main`. El agente fusiona en la rama de versión con el CI en verde y
  el código revisado; a `main`, solo con la confirmación de la persona.
- **D-9** (persona, 2026-12-22): la 1.0.0 es la final estable y tiene el recorrido completo de la música; los efectos van después.
- **D-10** (persona, 2026-12-22): el PR #1 es la 0.0.0 y va directo a `main`, antes de crear `version/0.1.0`.
- **D-11** (persona, 2026-12-22): el audio de una Pieza se entrega en una release de GitHub (WAV y MP3); en git queda la Ficha, con el enlace y la huella.
- **D-12** (persona, 2026-12-24, Q-32): la 1.0.0 sirve a todos los proyectos Galivelop y a más: se apunta lo más alto posible.
- **D-13** (persona, 2026-12-24, Q-33): los sonidos entran antes de la 1.0.0, salvo los que hace una voz, que son de `galivelop-voice-generator`. Cambia D-4 y
  la parte de D-9 que los dejaba para después.
- **D-14** (persona, 2026-12-24, Q-34): la voz cantada y su entonación las da `galivelop-voice-generator`; este repo es el estudio que la mejora, la ajusta y la monta.
- **D-15** (persona, 2026-12-24, Q-36): tres validaciones como mínimo: determinista, agéntica y humana. La determinista es la más importante y la que más se trabaja.
- **D-16** (persona, 2026-12-24, Q-37): no hay motor fijo; se queda el que dé mejor resultado, en calidad y en coherencia.
- **D-17** (persona, 2026-12-24, Q-39 y Q-40): presupuesto 0. Bancos, modelos y herramientas, gratuitos y que como máximo pidan citarlos en los créditos.
- **D-18** (persona, 2026-12-24, Q-41): la 0.1.0 se cierra con `P-h7jkhy`, `P-ghffwg` y `P-afnkdj`; `P-nqezbg` pasa a la versión del lo-fi.
- **D-19** (persona, 2026-12-24, Q-42 y Q-43): catálogo de 30 familias (las 28 propuestas, más sonidos guturales y música de fantasía; los tambores van con la percusión épica).
  Se intentan todas y la persona valora cada una; no hay un mínimo.
- **D-20** (persona, 2026-12-24, Q-44 y Q-45): la determinista bloquea lo técnico y la coherencia que se pueda medir; la agéntica rechaza o avisa, y nunca aprueba.
- **D-21** (persona, 2026-12-24, Q-46): la validación humana es la aprobación de una persona, sin más requisitos.
- **D-22** (persona, 2026-12-24, Q-47 y Q-48): la vía de cada familia sale de un torneo; el estudio de voz es trabajo conjunto con `galivelop-voice-generator`.
- **D-23** (persona, 2026-12-24, Q-49 y Q-50): escuchas, trabajo y pesos de ACE-Step, en la SD; tope de 20 GB en el disco interno. La herramienta se llama `gvmg`.
- **D-24** (persona, 2026-12-24): aprobado el roadmap de `docs/roadmap.md` hasta la 1.0.0, y su fusión en `version/0.1.0`.
- **D-25** (persona, 2026-12-30): `gvmg` acaba siendo, como `gvig`, una aplicación que cualquiera pueda instalar y usar, aunque se use sobre todo aquí. Lo público en
  GitHub va primero en inglés y luego en español, como en los demás repos. Amplía D-12.
- **D-26** (persona, 2026-12-31): los contenidos de Galivelop son el primer uso, no el objetivo. El producto es `gvmg`, instalable y usable de tres maneras:
  con agentes, sin ellos y con agentes locales. Todo paso se puede hacer desde la propia aplicación; un agente ayuda, nunca es requisito. Amplía D-25.
- **D-27** (persona, 2027-01-01): la música se hace siempre por capas, de los instrumentos principales a los secundarios, coros, efectos y voz, cerrando cada una antes
  de la siguiente; lo decidió al oír el cuerno de Tarkor (Q-109) y lo confirmó con el coro (Q-116). Contrastado con fuentes, se añade un boceto previo que reserva el sitio de la voz (§ 4, «Orden de capas»).
- **D-28** (persona, 2027-01-01): la app se llama GVMusic, con la orden `gvmg`, y se empieza por la página de escuchar y decidir (Q-110 y Q-111). Plan: `docs/plans/app.md`.
