# Roadmap

> **Estado:** aprobado por la persona (2026-12-24). Sale de Q-32 a Q-50 y de las decisiones D-12 a D-24 de `docs/ddd.md`. Una fila se mira o se marca con
> `python3 .claude/gw/scripts/roadmap.py` (`list 0.2.0`, `show ID`, `done ID`).

- De la 0.0.0 a la última 0.x, todas las versiones son **beta**: pueden cambiar formatos y órdenes. La **1.0.0** es la final estable.
- Cada versión tiene su rama, `version/0.x.0`. El trabajo va de rama de trabajo → PR → rama de versión → PR → `main`.
- Una versión se cierra cuando se cumple su «Hecho cuando» y no le quedan filas pendientes; lo que no entra pasa a otra versión.

## Reglas para todas las versiones

- **Una familia** (lo-fi, tambores, interfaz…) se hace en cuatro pasos, y su fila se cierra cuando están los cuatro:
  1. **Guía** `docs/guias/<familia>.md`: qué la define, instrumentos, estructura, errores típicos y fuentes, investigado antes de componer.
  2. **Torneo:** el mismo Encargo por cada vía posible (instrumentos grabados, síntesis, modelo local o mezcla de vías).
  3. **Tres validaciones:** la determinista bloquea, la agéntica rechaza o avisa, y la humana aprueba. Basta una Pieza aprobada por la persona.
  4. **Receta:** la vía ganadora, sus parámetros y sus umbrales, para repetirla.
- **Si una familia no llega**, se apunta qué falla y la persona valora: seguir, dejarla en beta o aplazarla. No hay un mínimo de familias.
- **Coste 0:** solo bancos, modelos y herramientas gratuitos que como mucho pidan citarlos en los créditos. La licencia se comprueba en su fuente.
- **Disco:** bancos y modelos en uso, en el disco interno, con tope de 20 GB; lo generado y lo que no se usa, en la SD.

## `0.0.0` «Base»

**Hecho cuando** el flujo de trabajo está en `main` con el CI en verde.

| ID | Tarea | Estado |
|---|---|---|
| GVMG-1 | Instalar Galivelop-workflow v0.11.0 y gvsd (PR #1) | hecho (2026-12-22) |

## `0.1.0` «Primeras Piezas»

**Hecho cuando** tres Piezas aprobadas por la persona están entregadas a quien las pidió (`P-h7jkhy`, `P-ghffwg` y `P-afnkdj`) y la versión está en `main`.

| ID | Tarea | Estado |
|---|---|---|
| GVMG-2 | Ficha reproducible en `prototipo/tomas.py`, con test (`docs/tasks/P-nqezbg.md`, paso 1) | hecho (2026-12-22) |
| GVMG-3 | El test corre en el check y en el CI | hecho (2026-12-22) |
| GVMG-4 | Primera Toma (semilla 1): tiempo y memoria en la Deck | hecho (2026-12-22) |
| GVMG-5 | Tres Piezas aprobadas y entregadas: presentación, Tarkor y sonido de marca | hecho (2026-12-24) |
| GVMG-29 | Cerrar la versión: retro, revisión y PR a `main`, con la confirmación de la persona | hecho (2026-12-24) |

## `0.2.0` «Comprobador»

La validación determinista, que es la más importante. Todo lo demás se apoya en ella.

**Hecho cuando** el comprobador deja pasar las tres Piezas aprobadas, rechaza cada audio roto a propósito diciendo qué falla y en qué segundo, y ninguna Entrega sale sin pasarlo.

| ID | Tarea | Estado |
|---|---|---|
| GVMG-9 | Encargo con esquema versionado: familia, uso (solo o bajo voz), duración exacta, cola o bucle, volumen y marcas | hecho (2026-12-26) |
| GVMG-28 | Comprobador único del audio terminado, aparte del código que lo toca: recibe archivo y Encargo y dice «vale» o qué falla y en qué segundo (formato, duración, volumen, pico, huecos, marcas, colas, distancia y desfase con la voz, imagen intacta, huellas y borrador vigente) (pedido por la persona, 2026-12-24) | hecho (2026-12-26) |
| GVMG-10 | Umbrales por familia; medidas que bloquean, separadas de la Puntuación que solo ordena | hecho (2026-12-26) |
| GVMG-30 | Defectos de sonido: clics, recortes, cortes al inicio y al final, fase, graves en mono y costura del bucle | hecho (2026-12-26) |
| GVMG-31 | Coherencia: tonalidad, tempo estable, Motivo presente, repetición excesiva, golpes en sus marcas y sitio para la voz | hecho (2026-12-27) |
| GVMG-32 | Procedencia: licencia admitida (D-17), autor, enlace, fecha y huella de cada banco, modelo y grabación; créditos escritos solos | hecho (2026-12-27) |
| GVMG-33 | Batería de pruebas: por cada comprobación, un audio roto que tiene que fallar por ese motivo y uno sano que tiene que pasar | hecho (2026-12-27) |
| GVMG-13 | Veredicto de la Escucha con su porqué; si el rechazo se puede medir, se convierte en una comprobación nueva | hecho (2026-12-30) |
| GVMG-7 | Licencia de los modelos ya montados, comprobada en su fuente y escrita en la Ficha | hecho (2026-12-30) |
| GVMG-82 | Barrido de `prototipo/sonido.py`: `hacer` borra `muestreado/trabajo/` entera, `--referencias` y el MP3 que rompe al final, `MAX_S` repetido, el arpa que alterna 5 dB y una prueba de humo con sfizz y ffmpeg reales (retro de la 0.1.0) | hecho (2026-12-30) |
| GVMG-84 | `P-rcq2hn`: música de 25 s sin voz para el vídeo del taller, sin fecha (registro: `docs/tasks/P-rcq2hn.md`) | hecho (2026-12-25) |
| GVMG-85 | `P-b9n7r3`: dos bases cortas para clips, la A **antes del 7 de enero** y la B **para el 18** (registro: `docs/tasks/P-b9n7r3.md`) | hecho (2026-12-26) |
| GVMG-86 | `P-bmtc0n`: tres músicas de 8 s sin voz (traviesa, inquietante y triste) para «Solo cambia la música», **antes del 18 de enero de 2027** y después de Tarkor (GVMG-83) | hecho (2026-12-28) |
| GVMG-87 | `P-a3dayv`: música de 18 s sin voz para la muestra de tráiler del faro (100 pulsos por minuto, golpes en sus marcas), sin fecha, después de Tarkor (GVMG-83) y a la vez que GVMG-86 | hecho (2026-12-29) |
| GVMG-88 | `P-qazc24`: las notas (segundo, duración y altura) de cada música de `P-bmtc0n`, un MIDI o JSON junto a cada WAV, **antes del 18 de enero de 2027** (se entrega con GVMG-86) | hecho (2026-12-28) |
| GVMG-89 | `P-xdmjw5`: dos efectos para «Solo cambia la música» (el cartón del organillo que roza, 0,6 a 1 s, y el que encaja, menos de 0,3 s), **antes del 18 de enero de 2027**, con GVMG-86 | hecho (2026-12-29) |
| GVMG-90 | `P-tdb30k`: el sonido de la entrada del faro en 3D pasa de 3,2 a 5 s, con las mismas fuentes, **para el 29 de diciembre de 2026** (registro: `docs/tasks/P-tdb30k.md`) | hecho (2026-12-28) |
| GVMG-91 | `P-1qyg5z`: sonido de Gorhorn (base de tambores graves y ambiente de desierto repetibles, efectos sueltos y mezcla de 9 s sobre la muestra), sin fecha | hecho (2026-12-29) |
| GVMG-92 | `P-nza5wd`: música y sonido de la intro de cine del faro (22,46 s, nueve letras de piedra que salen del agua), sin fecha, después de GVMG-8 | hecho (2026-12-30) |

## `0.3.0` «Taller»

La orden `gvmg` y las otras dos validaciones.

**Hecho cuando** un Encargo recorre `gvmg` de principio a fin por dos vías distintas, pasa las tres validaciones y la persona elige en la página local sin abrir archivos sueltos.

| ID | Tarea | Estado |
|---|---|---|
| GVMG-21 | Orden `gvmg`, como `gvig` y `gvc`: sustituye poco a poco a los scripts de `prototipo/` | pendiente |
| GVMG-22 | Cola y candado de GPU y CPU comunes, con `gvrun` | pendiente |
| GVMG-34 | Vías intercambiables: instrumentos grabados, síntesis y modelos locales con la misma entrada y la misma salida | pendiente |
| GVMG-35 | Torneo: el mismo Encargo por cada vía, con el volumen igualado y una tabla de resultados | pendiente |
| GVMG-36 | Validación agéntica: un agente que no hizo la pieza juzga partitura, medidas, espectrogramas y modelos de escucha locales contra la Dirección; nunca aprueba | pendiente |
| GVMG-37 | Calibrar la validación agéntica con el Registro de Escuchas: cuánto coincide con lo ya aprobado y rechazado | pendiente |
| GVMG-17 | Página local para escuchar y comparar, con el volumen igualado y, si se quiere, a ciegas | pendiente |
| GVMG-18 | La elección hecha en la página guarda el veredicto y crea la Pieza | pendiente |
| GVMG-12 | Formato de la Receta y de la Guía de familia | pendiente |
| GVMG-14 | Índice de Fichas en git, con el audio aparte y su huella (D-5) | pendiente |
| GVMG-38 | Carpetas configurables, SD comprobada antes de escribir y aviso al pasar de 20 GB en el disco interno | pendiente |
| GVMG-95 | Cara pública en inglés y luego en español, como `gvig` (D-25): `README.md` y `README.es.md` (hoy no hay ninguno), descripción y temas del repo en GitHub, y `languages.public` de `.claude/gw.json` | pendiente |
| GVMG-96 | `gvmg` pensada para cualquiera desde el diseño (D-25 y D-26, antes de GVMG-21): cada paso, usable con agentes, sin ellos y con agentes locales; separar la aplicación de nuestros encargos, que funcione sin `gvsd` ni rutas de esta máquina, y textos en inglés y español | pendiente |
| GVMG-83 | `P-nqezbg`: dos bocetos distintos de unos 40 s para el nuevo vídeo de Tarkor, **para el 2 de enero de 2027** (registro: `docs/tasks/P-nqezbg.md`) | pendiente |
| GVMG-93 | `P-8c2gm9`: música de las caídas (desde `traviesa-1`), final resuelto y efectos de «la cola de la fragua», **antes del 18 de enero de 2027**, después de GVMG-83 y Tarkor; los tiempos exactos los da vídeo por el hilo | pendiente |
| GVMG-94 | `P-hfva98`: apertura nueva de Tarkor (tormenta de arena que afloja, eco del grito y música por debajo), **hacia el 10 de enero de 2027**; faltan el grito y la animación (registro: `docs/tasks/P-hfva98.md`) | pendiente |
| GVMG-99 | `P-knz35d`: música de fondo de 60 a 70 s para el vídeo de GVTerm, bajo la voz, **antes del 15 de enero de 2027** (registro: `docs/tasks/P-knz35d.md`) | hecho (2027-01-01) |
| GVMG-100 | `P-684xy2`: música, efectos y mar para «La voz que se comía los finales» (41,3 s, tres WAV), **para el 15 de enero de 2027**, después de Tarkor (registro: `docs/tasks/P-684xy2.md`) | pendiente |
| GVMG-98 | Barrido de los leves de `defectos.py` (retro de la 0.2.0, P4): clics a menos de 10 ms que cuentan como uno y recortes desfasados que se suman (`events`); canal mudo de 0,200 s justos que pasa (`mute`); recortes y microcortes falsos en audio muy flojo (`SAME`); y D05 «en 1 s» sin un WAV que lo pruebe | pendiente |

## `0.4.0` «Primeras familias»

**Hecho cuando** `galivelop-social-manage` ha recibido la música lo-fi de `P-nqezbg` y las cuatro familias tienen los cuatro pasos o el veredicto de la persona.

| ID | Tarea | Estado |
|---|---|---|
| GVMG-39 | Familia: lo-fi y chill, con el vídeo de apertura como Encargo y la C3 como versión que hay que superar | pendiente |
| GVMG-8 | Entregar `P-nqezbg` por `gvsd` con audio, Ficha, medidas y licencia | pendiente |
| GVMG-40 | Familia: cámara y acústica | pendiente |
| GVMG-41 | Familia: clásica, con partituras de dominio público | pendiente |
| GVMG-42 | Familia: ambient | pendiente |

## `0.5.0` «Estudio de voz»

Trabajo de `galivelop-voice-generator` y este repo juntos: él da la voz; aquí se mejora, se ajusta y se monta.

**Hecho cuando** una voz hablada llega de `voice-generator` y vuelve montada con su música, sin pasos a mano, y la persona la aprueba.

| ID | Tarea | Estado |
|---|---|---|
| GVMG-43 | Acordar con `voice-generator` lo que se pasan: voz limpia, tiempos por palabra, formato y huellas | pendiente |
| GVMG-44 | Mejorar la voz: limpieza, ecualización, nivel y espacio, sin cambiar quién parece hablar | pendiente |
| GVMG-45 | Montar voz y música: la música deja sitio, y el comprobador mide que se entienda | pendiente |
| GVMG-46 | Entregar la mezcla y las pistas sueltas | pendiente |

## `0.6.0` «Tarkor y fantasía»

**Hecho cuando** las cinco familias tienen los cuatro pasos o el veredicto de la persona, y una escena de Tarkor suena entera con ellas.

| ID | Tarea | Estado |
|---|---|---|
| GVMG-47 | Familia: tambores tribales y percusión épica | pendiente |
| GVMG-48 | Familia: sonidos guturales. La voz, de `voice-generator` si puede darla; también compiten grabaciones libres, síntesis y modelo local | pendiente |
| GVMG-49 | Familia: música de fantasía | pendiente |
| GVMG-50 | Familia: magia y ciencia ficción (sonido) | pendiente |
| GVMG-51 | Familia: criaturas (sonido) | pendiente |

## `0.7.0` «Sonidos»

**Hecho cuando** las cinco familias tienen los cuatro pasos o el veredicto de la persona, y un clip corto lleva todos sus sonidos colocados en su sitio.

| ID | Tarea | Estado |
|---|---|---|
| GVMG-52 | Comparar Stable Audio 3 Medium con small-sfx en efectos y ambientes, con los mismos Encargos | pendiente |
| GVMG-53 | Familia: ambientes, en bucle sin costura | pendiente |
| GVMG-54 | Familia: efectos (golpes, barridos, impactos) | pendiente |
| GVMG-55 | Familia: foley (pasos, roces y objetos), colocado sobre la imagen | pendiente |
| GVMG-56 | Familia: interfaz (avisos, botones y confirmaciones), como juegos coherentes | pendiente |
| GVMG-57 | Familia: marca y cortinillas | pendiente |

## `0.8.0` «Biblioteca y clientes»

**Hecho cuando** dos repos distintos han pedido y recibido audio sin pasos a mano, salvo la aceptación y la Escucha, y uno de ellos ha reutilizado una Pieza de la Biblioteca.

| ID | Tarea | Estado |
|---|---|---|
| GVMG-15 | Buscar por familia, tempo, duración y uso antes de generar | pendiente |
| GVMG-16 | Estados de la Pieza: aprobada, comprobada en privado, publicada, reclamada, retirada | pendiente |
| GVMG-23 | De la Petición de `gvsd` al Encargo, y de la Pieza a la Entrega | pendiente |
| GVMG-19 | Motivo como recurso: notas, audio, tempo, tonalidad y versión | pendiente |
| GVMG-20 | Piezas a partir de otra (versión, retoque y extensión), con su origen en la Ficha | pendiente |
| GVMG-26 | Guía de uso para los repos que piden audio | pendiente |

## `0.9.0` «Ritmo y electrónica»

**Hecho cuando** las cinco familias tienen los cuatro pasos o el veredicto de la persona.

| ID | Tarea | Estado |
|---|---|---|
| GVMG-58 | Baterías, bajos y sintetizadores libres montados y comprobados (Surge XT, Csound, Furnace) | pendiente |
| GVMG-59 | Familia: hip-hop y trap | pendiente |
| GVMG-60 | Familia: house y techno | pendiente |
| GVMG-61 | Familia: drum and bass | pendiente |
| GVMG-62 | Familia: synthwave | pendiente |
| GVMG-63 | Familia: chiptune | pendiente |

## `0.10.0` «Banda»

**Hecho cuando** las seis familias tienen los cuatro pasos o el veredicto de la persona.

| ID | Tarea | Estado |
|---|---|---|
| GVMG-64 | Batería acústica, guitarras, bajo y teclados libres montados, con amplificadores simulados | pendiente |
| GVMG-65 | Familia: rock | pendiente |
| GVMG-66 | Familia: metal | pendiente |
| GVMG-67 | Familia: funk y soul | pendiente |
| GVMG-68 | Familia: jazz y blues | pendiente |
| GVMG-69 | Familia: pop | pendiente |
| GVMG-70 | Familia: latina y reggae | pendiente |

## `0.11.0` «Mundo y cine»

La más difícil con coste 0: faltan coros, cuerda y metal con legato, e instrumentos de folk antiguo.

**Hecho cuando** las cinco familias tienen los cuatro pasos o el veredicto de la persona.

| ID | Tarea | Estado |
|---|---|---|
| GVMG-71 | Buscar otra vez lo que falta y probar a construirlo (un coro con VocalSet, CC BY; legato por programación) | pendiente |
| GVMG-72 | Familia: folk y medieval | pendiente |
| GVMG-73 | Familia: músicas del mundo | pendiente |
| GVMG-74 | Familia: orquestal de cine | pendiente |
| GVMG-75 | Familia: terror y tensión | pendiente |
| GVMG-76 | Familia: comedia e infantil | pendiente |

## `0.12.0` «Voz cantada»

Depende de que `galivelop-voice-generator` sepa cantar; hoy sus documentos no lo mencionan. Si no llega a tiempo, la persona decide si la 1.0.0 la espera.

**Hecho cuando** una canción original, con la voz y la entonación de `voice-generator` y montada aquí, está aprobada por la persona.

| ID | Tarea | Estado |
|---|---|---|
| GVMG-77 | Pedir el canto a `voice-generator` por `gvsd`; la Petición sale al empezar la 0.5.0 para darle tiempo | pendiente |
| GVMG-78 | Guía para cantar: melodía, letra, tempo y respiraciones, en un formato acordado entre los dos | pendiente |
| GVMG-79 | Ajustar y montar la voz cantada: afinación, tiempo, dobles, coros y mezcla | pendiente |
| GVMG-80 | Comprobaciones propias del canto: afinación, tiempo y letra entendible | pendiente |

## `0.13.0` «Candidata»

**Hecho cuando** el recorrido completo funciona siguiendo solo la documentación y no queda ningún fallo grave abierto.

| ID | Tarea | Estado |
|---|---|---|
| GVMG-24 | Montar todo desde cero con la documentación: motores, bancos y `gvmg` | pendiente |
| GVMG-25 | Congelar los formatos del Encargo, la Ficha y la Receta | pendiente |
| GVMG-81 | Repasar con la persona las 30 familias: admitida, beta o aplazada, y por qué | pendiente |
| GVMG-97 | Instalarla sin clonar el repo, como `gvig` (D-25): `install.sh`, `gvmg doctor`, `CHANGELOG`, `galivelop-product.json` y qué máquinas valen; la prueba alguien que no sea la persona (con GVMG-24) | pendiente |

## `1.0.0` «Estable»

**Hecho cuando** las 30 familias se han intentado y tienen el veredicto de la persona, el recorrido Encargo → Biblioteca → Tomas → tres validaciones → Pieza → Entrega funciona entero, y sus
formatos ya no cambian sin una versión mayor.

| ID | Tarea | Estado |
|---|---|---|
| GVMG-27 | Corregir lo que salga de la candidata y publicar | pendiente |

## Retiradas

- **GVMG-6** (segunda ronda con el modelo 1.7B y plan B): la sustituye el torneo (GVMG-35).
- **GVMG-11** (comparar los modelos de ACE-Step): se rechazó por áspero; solo compite en un torneo si hay motivo. Sus pesos se guardan en la SD.
