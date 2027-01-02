# Pendiente

Lo que queda abierto; la bitácora solo apunta aquí. Se añade y se quita en este archivo.

## Pendiente

- Los scripts de `prototipo/` no comprueban si la SD está montada; sin ella, `escuchas`, `trabajo` y `models` fallan por el enlace roto (GVMG-38).
- Imagen de podman: el `Containerfile` parte de `archlinux:latest`, así que no se puede rehacer igual. Guardar un `podman save` o la lista de paquetes (GVMG-24).
- Lista de nombres privados (`.claude/gw.local.json`, no se sube): creada el 2026-12-22 solo con el usuario del correo; si hay más nombres (clientes, personas, proyectos), los pone la persona.
- `prototipo/tomas.py`: con SIGTERM o al cerrar la terminal no se quita el contenedor; solo lo corta `--timeout` (1500 s).
- `prototipo/tomas.py`: podman y el Motor solo se prueban con un doble; el CI no tiene GPU ni modelos. La primera Toma (GVMG-4) salió bien con el Motor real; falta decidir cómo dejar una prueba de humo.
- `prototipo/tomas.py`: una Toma ya hecha se salta aunque hayan cambiado los modelos, el Motor o la imagen (solo se compara la petición).
- `prototipo/tomas.py`: un corte entre las sustituciones finales deja audio sin Ficha; la siguiente pasada lo rehace, y en ese estado un encargo cambiado no para.
- CI: `Install` (`apt-get` de `ffmpeg`) se quedó parado casi 10 minutos el 2026-12-22 en el PR #2; repetido, pasó. Si vuelve a pasar, plazo y reintentos en `ciInstall`.
- Flujo (para Galivelop-workflow): `agent-signatures.py` lee la ruta de `--body-file` con el `;` pegado y rechaza la orden; mientras, `gh pr create` va sin nada detrás.
- Flujo (para Galivelop-workflow): con `core.hooksPath` en la carpeta principal, el `pre-commit` de un worktree mete en el commit el ledger de la principal, y el del worktree sale luego con
  líneas de menos. No se pierde nada: `git restore docs/metrics/ledger.jsonl` en el worktree (2027-01-02).
- `prototipo/lofi.mjs`: ningún test lo ejecuta tras mover sus instrumentos a `instrumentos.mjs`.
- `.claude/gw.json`: el patrón `related` de `.mjs` solo lanza `node --check` de `lofi`, `muestras` y `synth`; faltan `prueba`, `prueba2` e `instrumentos`.
- `prototipo/prueba.mjs`: en la Ficha de las pruebas, el `.strip()` de `tomas.output()` come el espacio inicial de la primera línea de `git status --porcelain`.
- GVMG-5: en las versiones para voz, sin melodía continua ni el realce de 2,4 kHz de `finishBase`, y con un recorte ancho de 2-4 dB entre 1 y 5 kHz (comprometido con voice-generator en `P-b6ap4x`, 2026-12-23).
- `prototipo/tomas.py`: el masterizado no llega a -14 LUFS con material percutivo o de cuerda pulsada y descarta Tomas solo por volumen (las 3 de la muestra E de `P-ghffwg` y 2 de la A, 2026-12-23).
- `prototipo/tomas.py`: el Motor entrega cerca de 1 s menos de lo pedido (42,4 s daba 41,2); las muestras piden 45 s y se recortan.
- `prototipo/sonido.py` (revisión del 2026-12-30, leves): el paso final son varios `os.replace` sin vuelta atrás, y una carpeta llamada como un resultado lo corta a medias. En `test_sonido.py`, la prueba de humo
  falla sin motivo si otro `sonido.py hacer` empieza mientras corre, y toca sin pedir turno con `gvrun hold cpu`.
- `prototipo/sa3.py`: podman y `sa3-generate` solo se prueban con dobles; una prueba de humo necesita la GPU y su candado.
- `motor/muestreado.md`: licencias y versiones sin fecha de comprobación; no explica de dónde sale `gvrun`; la imagen parte de `ubuntu:22.04` con apt sin fijar.
- `motor/sa3.md`: «Compilar» no crea `image-sa3` ni su `Containerfile`, ni enlaza la imagen base de `motor/README.md`.
- `prototipo/sa3.py`: su ficha no lleva `final.segundos` ni `huellas_audio.wav`, así que la puerta la rechaza (las muestras SA3 van solo con `huella`); `environment()` corre antes de tomar el candado.
- `prototipo/marca.py` (revisión del 2026-12-24, leves): `check_audio` no mira códec, Hz ni canales, y ninguna prueba fija los valores del encargo (3,2, 6 y 8 s; -1 dBTP); `check_motifs` no comprueba `antes` (que
  empiece antes del apoyo y no deje un bajo que no sea do); `--video` más corto que la forma no avisa; `--sobre` con dos vídeos del mismo nombre deja uno, y con `entrada` no hace nada.
- `prototipo/test_marca.py`: la parte de numpy (`background`, `fades`, `inside`) y `on_picture` no se ejecutan en ninguna prueba; ningún cierre prueba los tiempos desordenados.
- `motor/muestreado.md`, «El sonido de marca»: las descargas no crean `~/.local/share/galivelop-audio/ambiente`; si el `cd` falla, caen en la carpeta actual (`mkdir -p` y `&&`).
- `prototipo/presentacion.py`: si `make` falla al sustituir los movimientos, quedan mezclados viejos y nuevos y sin ficha; `marca.swap` ya lo resuelve para el sonido de marca.
- `prototipo/tarkor.py` (revisión del 2026-12-24, observaciones): `lejos_de_un_golpe` prueba poco (su ventana cubre el 55 % del tiempo hasta 42,65 s) y si sale algo no para; el ataque de una marca se busca en una
  ventana y, lejos de toda marca, 140 de 716 puntos de `pieza-1` encuentran otro ataque cerca: una marca sin golpe podría pasar por uno vecino.
- `prototipo/tribu.py` (observaciones): `comprobar` exige el piano Salamander sin usarlo; `cola_desde_44_1_db` siempre da -180.
- Flujo (para Galivelop-workflow): `doctor.py` avisa de que ninguna orden de `check` corre los tests de `prototipo/`; solo reconoce `unittest` y `pytest`, no `prototipo/correr_tests.py`. Es un aviso falso; `doctorTestDirsIgnore` lo callaría, pero también si un día se quita el script del check.
- `prototipo/correr_tests.py`: al cortar la suite, no sale hasta que acaban los nietos (ffmpeg) que heredan sus tuberías; con uno colgado no saldría.
- `prototipo/bases.py` (revisión del 2026-12-25, leve): `strike`, `hush`, `perform` e `inside` no tienen tests, y `make` no comprueba que golpe y música sumen la mezcla. (GVMG-85)
- `prototipo/relevo.py` (revisión del 2026-12-26, observaciones): `takes` e `inside` solo se prueban al tocar de verdad; el arpa, con fuerza 72, cruza la frontera entre dos capas de grabación. (GVMG-85)
- `prototipo/taller.py` (revisión del 2026-12-25, leves): `check_folder` acepta como suyos nombres de `bases.py` que `taller.py` nunca escribe (`tiempos.json`, `-musica.wav`, `-golpe.wav`), y `--rehacer` los sustituiría;
  los archivos de marca están escritos en `make` y en `on_picture`; ningún test ejecuta `inside`, `on_picture` ni el rechazo por pico o volumen. (GVMG-84)
- GVMG-28 (revisión del conjunto, 2026-12-26, leve): ningún test pasa por `main` del comprobador con el `montaje.py` real; falta uno de punta a punta con voz, mezcla, vídeo y borrador cortos.
- GVMG-28 (revisión del conjunto, 2026-12-26, leve): los fallos de volumen, duración, formato, huellas y opciones que faltan no dicen el segundo; decirlo en la ficha o ponerlo.
- GVMG-28 (revisión del conjunto, 2026-12-26): el comprobador no mira el sonido del `--video` ni avisa de ello. Una mezcla que deja en mono una música casi mono (lateral a −16 dB) pasa: decidir si toca aquí o a GVMG-30.
- GVMG-10 (revisión del 2026-12-26, leves), **antes de que una familia escriba su primer umbral propio**: `familias.py` no rechaza `leve_db` mayor que `ataque_db` (el mismo golpe pasa como `ataque` y falla como `cambio`),
  no pone tope a los umbrales (`hueco_db: 200` deja pasar 3 s de silencio) y admite cualquier texto en `fuente`, no solo una de las `aprobadas`.
- GVMG-10 (revisión del 2026-12-26, leve): un `timbre` mal escrito en `familias.json`, que solo usa la Puntuación, hace fallar el comprobador en todas las familias y calla los demás fallos del audio.
- GVMG-10 (revisión del 2026-12-26, leves), en `prototipo/puntuacion.py`: si muere un proceso del grupo (unos 270 MB por minuto de audio, cuatro a la vez), `ordenar` acaba en un traceback y pierde todas las candidatas;
  de un WAV truncado no da el motivo exacto, y descodifica dos veces cada candidata. En los tests, con Python 3.14 (`forkserver`) el `familias.PATH` cambiado no llega a los trabajadores.
- GVMG-30 (revisión del 2026-12-26, leve): en `events` de `prototipo/defectos.py`, los clics encadenados a menos de 10 ms cuentan como uno, y los recortes de los dos canales desfasados se suman.
- GVMG-30 (revisión del 2026-12-26, leve): un canal mudo de 0,200 s justos que no empieza en la rejilla de 10 ms da 0,19 y pasa (`mute`, en `prototipo/defectos.py`).
- GVMG-30 (revisión del 2026-12-26): el pico de memoria del comprobador en la pieza de 77 s sube de 326 MB a 1,27 GB, porque `Sound` guarda enteras las muestras y dos diferencias de cada canal.
- GVMG-30 (segunda revisión del 2026-12-26; de antes de ella): el audio muy flojo da recortes y microcortes falsos, porque «iguales» (`SAME`, en `prototipo/defectos.py`) es una diferencia fija: `B-1-chelo-4-voces` a 16 bits y 0,05 de volumen da 110 recortes; a 24 bits y 0,004, 2.
- GVMG-31 (revisión del 2026-12-26, leve): una nota sostenida que crece después de entrar se fecha a mitad de la subida (`starts`, en `prototipo/coherencia.py`).
- GVMG-31 (medido el 2026-12-27): en un golpe de tambor, `nota` en una marca deja pasar notas falsas (de 12 a 26 de 64 semitonos «empiezan» a la vez). Ningún Encargo la usa; arreglarlo antes de pedirla en una pieza con percusión.
- GVMG-31 (revisión del 2026-12-26, leve): con 8 ataques al azar en un solo trozo, el fallo del tempo nombra a veces un paso inventado (`best_pace`, en `prototipo/pulso.py`).
- GVMG-31 (revisión de cierre del 2026-12-27, leve): `distancia_lu` usa una ganancia de la voz para toda la pieza, así que una frase hasta 3 dB más floja en la mezcla no cambia la distancia (`voice_checks`, en `prototipo/montaje.py`); el sitio para la voz ya va por trozos.
- GVMG-31 (revisión de cierre del 2026-12-27, leve): `encargo.py` acepta sin avisar `aceptado.repetido_pct` en una pieza de menos de 8 s, donde la repetición no se mide.
- GVMG-31 (2026-12-27): en `P-ghffwg` quedan sin tempo declarado, sin contarlo la ficha, el tramo de 15,8 a 21,2 s (9 ataques que pasan a 100 ppm) y lo que sigue a 59,9 s.
- GVMG-32 (revisión del 2026-12-27, leve): `procedencia.py disco` da por limpio un banco con un archivo que `.gitignore` tapa, uno nuevo con `status.showUntrackedFiles=no` o una muestra cambiada con `assume-unchanged` (`disk_problems`). Los tres bancos instalados no están en ninguno de esos casos.
- GVMG-32 (revisión del 2026-12-27, leve): `source_problems` acaba en `RecursionError` si se le pasa desde código un `creditos` o un id muy anidado; desde un archivo lo para antes `read_json`.
- GVMG-32 (revisión del 2026-12-27, leve): la fecha «no futura» del catálogo se mira con la hora local: una fuente fechada hoy a las 00:30 en España es futura en un CI en UTC. Bastaría un día de margen.
- GVMG-32 (segunda revisión, 2026-12-27, observación): una pista suelta hereda en la ficha lo de su mezcla (`marcha-B2-musica.wav` falla por `gritos`; `entrada-1-motivo.wav`, por las olas y la gaviota). Solo importa si algún día se entregan pistas sueltas.
- GVMG-32 (segunda revisión, 2026-12-27, observación): `voz.py` escribe la partitura de `voz-1` en `fuente` sin `sha256` (las de `voz-2` a `voz-4` sí lo llevan), así que no se cruza y `propia` pasaría. Ninguna entregada sale de ahí.
- GVMG-32 (tercera revisión, 2026-12-27, leve): `procedencia.py` compara la lista `fuentes` entera con cada huella por separado; si la pieza y su `mezcla` no usan los mismos bancos, ninguna lista pasa. Falla cerrado; las entregas actuales pasan.
- GVMG-83 (revisión de `marcha-B3`, 2026-12-27, leve): ningún test ejecuta el volumen calculado con `patron` (`marcha.py`, `inside`).
- GVMG-83 (revisión de `marcha-B3`, 2026-12-27, leve): `test_the_brass_leaves_room_to_each_single_shout` solo mira gritos a 0 dB y en `marcha-B3` no hay ninguno.
- GVMG-33 (revisión, 2026-12-27, leve): el sello no guarda el nombre de la pieza: copiar uno a otra pieza del mismo Encargo y con el mismo audio pasa; y `seal_problems` no avisa si la entrega omite una pieza que el Encargo pide.
- GVMG-33 (2026-12-27, leve): la rama «en 1 s» de D05 (`defectos.py`) sigue probada solo sobre la función, no con un WAV.
- GVMG-33 (2026-12-27): la skill `gvsd-inbox` no nombra el sello (`prototipo/sellar.py`); solo `AGENTS.md`. `sellar.py` pide `archivo` y `sha256` en la pieza, así que una Entrega nueva no usa `mezcla.archivo`.
- GVMG-90 (Q-86, 2026-12-28): `coherencia.py` oye sol mayor (0,77) en `faro-5`, que está en do (0,65): no distingue una tonalidad de su quinta, y con las colas más largas que en `entrada-1` pasa del límite de 0,10. El Encargo de P-tdb30k no declara tonalidad.
- GVMG-90 (revisión del 2026-12-28, observación): ningún test ejecuta `make("faro", ...)`: la clave `FAMILIES["faro"]`, la ficha y el montaje sobre vídeo solo se han probado en la pasada real.
- GVMG-89 (revisión del 2026-12-29, leve): el render de `efectos.py` (`render`) no se reproduce byte a byte: rehacerlo da otra huella que la sellada.
- GVMG-5 (revisión del 2026-12-29, leve): `on_picture` y `make` de `taller.py` montan aún el cierre rechazado (`cierre/cierre-6`), no el de `cierre-2/`.
- GVMG-5 (revisión del 2026-12-29, leve): `familias.json` conserva como aprobadas las huellas de los cierres viejos (`cierre-6` y `cierre-8`, Q-26), no las de `cierre-2/`.
- GVMG-86 (revisión del 2026-12-29, leve): el docstring de `cambia.py` dice que la candidata elegida es la 2; es la 1.
- GVMG-86 (revisión del 2026-12-29, leve): ninguna prueba mira el efecto de `regions`, `levels` y `extra` en el audio (`mix_parts`, en `sonido.py`).
- GVMG-89 (revisión del 2026-12-29, leve): los tests nunca montan el vídeo de `efectos.py` (`video`): todos van con `videos=False`.
- GVMG-8 (revisión del 2026-12-29, leve): `entera.py` reutiliza `marcha.check_folder`, y con algo ajeno en `--salida` el error nombra `marcha.py`.
- GVMG-91 (revisión del 2026-12-29, leve): `test_gorhorn.py` no caza que el vídeo se recodifique (el de prueba sale idéntico), que `ambient()` pierda el fundido, los segundos del trueno y las plumas que `fill` pasa a `mix`, la segunda `check_folder` ni el `clean()` de los efectos.
- GVMG-91 (revisión del 2026-12-29, leve): `gorhorn.py --rehacer` toma por suya una carpeta que solo tenga `medidas.json` o `fuentes.json`; que mire lo que dicen, como `efectos.py`.
- GVMG-91 (revisión del 2026-12-29, leve): `test_gorhorn.py` no comprueba el silbido de `gust()` (que esté, su máximo, sus dB) ni los tramos de `cuts()`, que `swell()` suba en rampa y no a saltos, ni con qué capas se monta la curva de viento.
- Aviso `A-9w1f4e` (2026-12-29, leve): monograma GV/MG del proyecto, SVG en `galivelop-video-generator` (commit `8531993`, `docs/research/monogramas/galivelop-music-generator.svg`). Aquí aún no se muestra ninguno: ponerlo en la página local de Escucha (0.3.0) y en el README cuando lo haya.
- GVMG-92 (revisión del 2026-12-30, leve): `recordings` de `intro_agua.py` es copia de la de `gorhorn.py`, y su `check_folder` repite buena parte; que sea una función común que reciba los recortes.
- GVMG-92 (revisión del 2026-12-30, leve): `intro_faro.py` busca cada nota de la música en su grupo solista, que también lleva acordes; que `intro_musica.py` exporte la voz solista sola, con su huella.
- GVMG-13 (revisión del 2026-12-30, leve): `relatedTests` de `.claude/gw.json` no cubre `docs/records/escuchas.jsonl`: un rechazo sin causas escrito a mano pasa el push a una rama de trabajo y solo falla en el CI o al subir a `main`.
- GVMG-13 (revisión del 2026-12-30, leve): si se renombra una función que cita la `comprobacion` de un rechazo, el test del Registro real se queda en rojo, y el Registro solo crece: decidir cómo se apunta el nombre nuevo cuando pase.
- GVMG-99 (revisión del 2026-12-31, leve): ningún test ejecuta `finish`, `render`, `inside` ni `make` de `gvterm.py`, ni `make` y `dentro` de `gvterm_entera.py`.
- GVMG-99 (revisión del 2026-12-31, leve): los tests de la guía de GVTerm se saltan sin `eco.FONT`, una ruta de Arch: en el CI puede que no corran nunca. Instalar la letra en `ciInstall` y buscarla también en su ruta de Debian.
- GVMG-99 (revisión del 2026-12-31, leve): las figuras `a`, `b` y `c` de `gvterm_entera.py` repiten las de `gvterm.weave`, y `TOP` repite el de `taller.py`.
- GVMG-94 (2026-12-31, leve): `testMap.rules` está vacío en `.claude/gw.json`: `tests-for.py` no elige ningún test.
- GVMG-94 (2026-12-31, leve): `gorhorn.check_folder` acepta una carpeta vacía con el nombre de una salida, y `tormenta.py` toma por suya la que solo tenga `medidas.json` o `fuentes.json`.
- GVMG-94 (2026-12-31, leve): `test_tormenta.py` y `test_apertura.py` tardan unos 100 s cada uno con la máquina cargada; que compartan un solo montaje.
- GVMG-94 (2026-12-31, media): el `amix` de ffmpeg pierde pistas a veces en el CI (ffmpeg 8.0.1): en `test_apertura`, de cuatro párrafos solo suena el primero, en 2 de 3 ejecuciones con el mismo código. En la Steam Deck (8.1.2), 0 de 160. `apertura.py` ya suma en numpy; falta en `gorhorn.py`, `efectos.py`, `voz.py` y `marca.py`: sumar igual o comprobar que cada pista suena.
- GVMG-94 (2026-12-31, leve): `tonos.py` puede perder una gaviota de 0,15 s tapada por viento fuerte (tono 9 dB por debajo). `AROUND_HZ=400` mejora las de 0,2 s; con 500, un falso positivo.
- GVMG-94 (2026-12-31, leve): en la tormenta, `pausa-1`, `pausa-3` y `pausa-5` superan a la frase vecina por solo 1 dB; subirlas si en la Escucha no se notan.
- GVMG-94 (2026-12-31, leve): en `orquesta.py`, un músico suelto baja hasta 15,6 dB al enlazar en trompas 65 y violas trémolo 68: evitar notas largas ahí.
- GVMG-96 (2026-12-31, media): los caminos anteriores a la Puerta hacen audio sin consultarla: `entera.py` el primero, y `cambia.py`, `relevo.py`, `bases.py`, `taller.py`, `gvterm.py`, `gorhorn.py` y `marcha.py`, entre otros. Al separar la aplicación, que toda pieza entera pase por `direccion.py`.
- GVMG-94 (2027-01-01, leves de la revisión de las pruebas de tribu): sin control de volumen final (el cuerno sale a −16,9 y −16,5 LUFS); la huella de la voz no se compara con `SHA256SUMS`; el motivo de tres golpes (Q-54) no se mira en los graves sueltos ni en la suma; «toca poco» cuenta lo escrito (38 %), y a −12 dB se oye un 44-46 %; `produce` e `inside`, repetidos entre `base_tribu.py` y `sonidos_tribu.py`; faltan tests de `stems`, `mix`, `together` e `inside`, y de varios rechazos.
- GVMG-94 (2027-01-01, leve): en `efectos_tribu.py`, los cortes de escena (32,2, 35,0, 41,7, 43,7 y 44,0) están copiados a mano en varias constantes: si se mueve un corte, parte se queda atrás. Unirlos al componer, con los de `apertura_tiempos.py`.
- GVMG-17 (2027-01-01, leve): `prototipo/gvmusic.js:328`: si la decisión se guarda y falla la lectura posterior, la pantalla dice que no se ha guardado nada.
- GVMG-17 (2027-01-01, leve): `prototipo/gvmusic.js:325`: una respuesta lenta puede pintar una pantalla que ya no es la de la dirección; numerar cada `route()`.
- GVMG-17 (2027-01-01, leve): `prototipo/gvmusic.js:318`: una dirección con `%` mal formado lanza `URIError` y deja la página en blanco.
- GVMG-17 (2027-01-01, leve): `prototipo/gvmusic.css:29`: `.audio-only` anula `hidden` y «solo tiene sonido» se ve mientras el vídeo carga o si falla.
- GVMG-17 (2027-01-01, leve): `prototipo/gvmusic.py:303` y `:418`: `Range` o `Content-Length` de miles de cifras (o `²`) cortan la conexión en vez de dar 416, 400 o 413.
- GVMG-17 (2027-01-01, leve): `prototipo/gvmusic.py:43`: falta `Cross-Origin-Resource-Policy: same-origin`; otra web puede cargar `/media` si acierta los ids.
- GVMG-17 (2027-01-01, leve): `prototipo/gvmusic.py:466`: `listar --json` con la carpeta sin montar da una lista vacía y sale con 0.
- GVMG-17 (2027-01-01, leve): `prototipo/gvmusic.py:434`: un cuerpo que tarda más de 60 s sale como error genérico (`otro`), no como plazo agotado.
- GVMG-17 (2027-01-01, leve): `prototipo/gvmusic.py:151`: la huella no incluye el `nombre` de cada versión; cambiarlos no devuelve la Escucha a pendiente.
- GVMG-17 (2027-01-01, leve): `prototipo/gvmusic_textos.json:25`: con una sola versión el botón dice «Ninguna me vale».
- GVMG-17 (2027-01-01, leve): `prototipo/gvmusic.js:185`: el tope de 2000 letras repite `MAX_WORDS`; devolverlo en la API.
- GVMG-17 (2027-01-01, leve): `prototipo/test_gvmusic.py:341`: ningún test pide `/`, `/gvmusic.js` ni `/textos.json`, y el comportamiento de la página en un navegador se comprobó a mano, sin test.
- GVMG-17 (2027-01-01, leve): `prototipo/gvmusic.js` (`keyStands`): si Steam Input asigna la barra espaciadora al botón X y el foco está en un botón, X lo pulsa y además suena o para. Mirarlo en la prueba con el mando real.
