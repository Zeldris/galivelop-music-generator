# `P-hfva98` — Tarkor: tormenta, eco del grito y música de la apertura (GVMG-94)

Petición de `galivelop-video-generator`, aceptada por la persona el 2026-12-30 (Q-95). El guion y la tabla de imágenes están en
`gvsd show P-hfva98`; no se copian aquí.

## Qué piden

- Viento de tormenta de arena muy fuerte, que afloja un instante en «los Maktor».
- El eco del grito del niño, con la voz callada. El grito lo hace `galivelop-voice-generator`; aquí, solo el eco.
- Música por debajo. Los tiempos se ajustan cuando estén la voz y la animación.

## Tiempos (vídeo, 2026-12-31)

**Vigentes para el grito y su eco** (cambio de vídeo del 2026-12-31, en el hilo de `gvsd`; sustituye a los de abajo y a los de `apertura_tiempos.py`): la voz dura
176,0 s; el grito entra en 44,0, el eco acaba como tope en 49,0 y la voz vuelve en 49,5. En `prototipo/eco_grito.py`.

La voz está cerrada (cuatro WAV; la ruta, en el hilo) y sus momentos no se mueven. Sustituye a las escenas 3 y 4 de `P-nqezbg` y dura lo mismo, 36,6 s: la
escena 5 sigue en el 60,6. La caída y el grito son topes: faltan el clip y la grabación. Todo, en `prototipo/apertura_tiempos.py`. La música, hacia el
**10 de enero de 2027**; el vídeo sale el 14.

**Cambio del 31-12, aún sin pasar a `apertura_tiempos.py`:** el vídeo dura 176,0 s y la apertura va del 24 al 64,6 (40,6 s, no 36,6): la Hondonada se ve limpia y en
calma de 29,2 a 32,2, sin voz y solo con viento. Grito, de 44,0 a 45,45; eco, hasta 49,0 como tope; la voz vuelve en 49,5. La tabla completa, en el hilo. Cambiarlo
al componer: con 40,6 s, una muestra puede durar 20,3.

## Dirección (2026-12-31, tras el rechazo)

**Intención:** la música hace que quien mira sienta que Gorhorn cuenta una leyenda, no un recuerdo: le contesta en las pausas y estalla al final. Pulso 110, en re
menor, para entrar en la escena 5 sin salto. Los segundos de cada frase, en `PHRASES` de `apertura_tiempos.py` (medidos en los WAV de la voz).

| Tramo (s) | Manda · energía | A «La hueste»: manda el tambor | B «La leyenda»: manda el tema |
|---|---|---|---|
| 0-1,5 hondonada | Ambiente · 6 | Golpe enorme en 0, con gong y metal grave | Las trompas lanzan el tema sobre trémolo |
| 1,5-5,3 | Voz · 3 | Pedal grave; contesta la pausa 2,45-3,50 con dos golpes de corro | Pedal y agudos tenidos; la cabeza del tema contesta en la pausa |
| 5,3-7 | Música · 7 | Metales y redoble hacia el corte | El tema, completo |
| 7-13,5 niño | Voz · 4 | Tambores graves que crecen; respuestas en 9,81-10,62 y 12,00-12,58 | Ostinato corto de cuerda, suave; la armonía se oscurece |
| 13,5-16 caída | Música · 8 | Subida, golpe de rodillas en 15,18 y corte | Igual, con timbal y metal |
| 16-21,5 grito y eco | Efecto · 1 | Silencio | Silencio, o una nota aguda que se apaga antes del grito |
| 21,5-28,1 hoy | Voz · 5 | Vuelve la marcha, firme; metal en las pausas 22,76-23,82 y 25,54-26,01 | El tema en chelos y trompas, solo en las pausas |
| 28,1-29 | Música · 7 | Redoble y un grito orco | Metales a mayor |
| 29-35,1 promesa | Voz · 7 | Corro entero; gritos en la pausa 31,13-32,09 | El tema crece; tutti en la pausa |
| 35,1-36,6 | Música · 10 | Tutti y grito de la tribu, que empujan a la escena 5 | Tema en tutti y platos, que empujan a la escena 5 |

- **A** nace de la marcha aprobada (`marcha.py`). **B**, orquesta: trompas dobladas, trompetas, cuerdas y timbales, sin gritos. Las dos, con la misma tormenta.
- **Paleta:** el 2026-12-31 se bajaron de los mismos bancos CC0 y commits (`prototipo/fuentes.json`) 579 muestras que faltaban: cuerdas con arco, trémolo y ataque
  corto, trompeta, timbales, platos, gong, tambores tenores, didyeridú y tambor de freno.
- **No:** el motivo de tres golpes (Q-54), gritos bajo la voz o en 16-21, lento o lúgubre, viento con silbidos, contrabajo que anda.

## Contratos entre los trozos (2026-12-31)

- **La tormenta** cede ella misma bajo cada frase (y en «los Maktor»; en el grito, un hilo); el montaje solo la baja más si pasa de lo suyo. Su curva por fotograma
  dice, por tanto, cuánto viento se oye.
- **Cada música** es un WAV de 48 kHz, 24 bits, estéreo y 1.756.800 muestras, sin bajar bajo la voz, con su `fuentes.json` al lado (como la tormenta) y sin limitador.
- **El montaje** (`apertura.py`) baja la música por frases (`PHRASES`) y por bandas, y mide contra las cifras del método (`docs/ddd.md`, § 4, paso 8).
- **La orquesta** (`orquesta.py`) solo da instrumentos, tambores y secciones; no lleva notas de ninguna pieza.

## Pasos

1. [x] Respuesta del Origen: tiempos, duración y fecha (2026-12-31).
2. [x] Tormenta (`prototipo/tormenta.py`), desde los soplidos de `gorhorn.py`, con su curva por fotograma para vídeo.
3. [x] Las dos músicas y el montaje con voz y dibujos (`prototipo/apertura.py`).
4. [x] Escucha del 2026-12-31: **rechazadas las dos, y la tormenta** (Registro; hoja `encargos/P-hfva98.direccion.json`). «No es nada épico», el viento «parecen gaviotas»
   y «ensucia la voz, no la acompaña».
   - Gaviotas: los silbidos de `viento-ulula`, tonos de 1 a 1,75 kHz que suben y bajan. Esa grabación no vuelve a usarse aquí.
   - La dirección de abajo escondía la música bajo la voz, respetaba un veto a la épica que la persona ha levantado y se compuso sin hoja.
   - [x] Investigar cómo combinan música y escena los juegos de rol épicos: `docs/research/musica-y-escena.md` (2026-12-31, sin revisar por la sesión principal).
     Límite: ninguna fuente abierta dice qué suena bajo el narrador en esos juegos, y nadie ha oído ni medido ninguna referencia.
   - [x] **Método** para toda pieza futura: `docs/ddd.md`, § 4 (los 11 pasos del informe, revisados y en 10). Falta enseñárselo a la persona con las muestras.
   - [x] La hoja de escenas, comprobada por `direccion.py`.
   - [x] Orquesta (`prototipo/orquesta.py`): los instrumentos nuevos, y secciones a partir de tomas distintas.
   - [x] Tormenta sin silbidos, y una comprobación de tonos que se deslizan.
   - [x] Montaje (`apertura.py`): recibe cada música como WAV, y la baja por frases y por bandas.
   - [x] Las dos músicas: `prototipo/hueste.py` y `prototipo/leyenda.py`, revisadas y fusionadas.
   - [x] Escucha del 2026-12-31, en `escuchas/tarkor-apertura-3/`: **rechazadas las dos** (Q-103, Registro). Mejoran la idea, pero es un orco: tribu, tambores, sonidos
     tribales, quizá respiraciones. La música **no se corta** para dejar paso a nada: baja de volumen (el silencio de 16-21 s lo pusimos nosotros en la hoja y en el
     contrato; hay que darle la vuelta, también en las comprobaciones). Los defectos del grito los camufla este repo con efectos.
   - **Parada:** no se compone otra pieza entera hasta tener la caída animada y el grito definitivos (Q-104 a Q-106, las tres con un sí, 2026-12-31).
   - [x] Aviso a vídeo en el hilo: qué falta, fecha de cada cosa y un guion con imágenes mientras tanto (2026-12-31). Espera respuesta.
   - [x] Método en tres fases en `docs/ddd.md` y en la Puerta (2026-12-31, revisada y arreglada el 2027-01-01, 10 hallazgos): sin imagen, voz y efectos cerrados,
     o sin elección de la persona, no hay pieza entera; una muestra dura como mucho la mitad de la pieza, que dice `pieza_s` en su encargo.
   - [x] Prueba de sonidos de tribu (`prototipo/sonidos_tribu.py`), Escucha del 2027-01-01 (Q-107, Registro): valen la idea y los sonidos limpios (bombo, maza, maderas);
     fuera pasos y respiración, que suenan artificiales; cinco ritmos distintos a la vez son un batido, y los sonidos de ataque lento entraban de 50 a 106 ms tarde.
   - [x] Base de dos instrumentos (`prototipo/base_tribu.py`), elegida la 1, tambor y maderas (Q-108, 2027-01-01). Dos vídeos de 15,5 s en `~/.local/share/galivelop-audio/escuchas/tarkor-base-tribu/`;
     una sola frase de dos compases, y todos los golpes medidos a 12 ms o menos de su pulso. Sin pasar por revisión de código.
   - [x] Tercer instrumento: un cuerno, pedido por la persona (Q-108). Hecho el 2027-01-01 (`prototipo/cuerno_tribu.py`); **elegida la 2, `2-cuerno-de-fondo`** (Q-109). Dos
     vídeos de 16,6 s en `~/.local/share/galivelop-audio/escuchas/tarkor-cuerno/`: `1-cuerno-que-llama` y `2-cuerno-de-fondo`. Es una grabación CC0 de un cuerno
     vikingo (`cuerno-vikingo` en `fuentes.json`). Da un la#; toca re#, fa# y la#, porque las maderas suenan en re# y fa# (medido). Suena un 38 % del tiempo desde que entra.
   - [x] Capa de fondo: un coro grave de orcos sobre la base y el cuerno, sin tocarlos (D-27). Hecho el 2027-01-01 (`prototipo/coro_tribu.py`); **elegida la 2, `2-coro-de-hombres`** (Q-116).
     Dos vídeos de 16,6 s en `~/.local/share/galivelop-audio/escuchas/tarkor-coro/` (revisado, con 6 hallazgos arreglados el 2027-01-01), con las mismas notas:
     `1-coro-de-garganta` (CC0: freesound 816640, y 696463 por debajo, sin su siseo) y `2-coro-de-hombres` (VocalSet, CC BY 4.0, m3 y m7, bajados de tono).
     Seis cantantes en fa#2 y la#2, desde el pulso 16 hasta apagarse tras el golpe del 24; en ese golpe vuelven a atacar los tres de la#2 y los de fa#2 siguen sin
     soltar (antes del 24, el coro suelto cae como mucho 2,3 dB en la 1 y 1,8 en la 2, en ventanas de 150 ms contra el segundo anterior). De los pulsos 16 a 24, 6 LU
     por debajo de la nota más fuerte que da el cuerno antes del 24; con el golpe final (24,5-26,5), a 1,8 LU del cuerno en la 1 y a 2,7 en la 2. Los dos vídeos llevan
     la misma ganancia común (0,66 dB menos que el cuerno elegido) y miden -16,6 LUFS. Sin re#2: las voces de hombre tendrían que bajar 8,5 semitonos, y el tope es 7.
   - [x] Capa de efectos (tormenta, grito y eco 2) sobre tambor, maderas, cuerno y coro de hombres: **elegida la 1, el tambor lejano** (Q-118, 2027-01-02). «Capa de efectos», abajo.
   - [x] Capa de la voz (`prototipo/voz_tribu.py`), hecha y revisada el 2027-01-02: **elegida la 1, `1-contesta`** (Q-119, 2027-01-02). «Capa de la voz», abajo.
   - [ ] Al componer: cambiar en `apertura.py` el cero de 16-21 s por una bajada sin corte, y sus tests.
   Las músicas (2026-12-31): las pistas sueltas, en `~/.local/share/galivelop-audio/trabajo/apertura/`. En «La leyenda», la primera parte va a 108,5 pulsos, para que el golpe de 15,18 caiga en pulso; desde 21,3 s, a 110: el cambio cae en el silencio y la escena 5 entra sin salto.
   Estado de la tanda (2026-12-31): orquesta, tormenta y montaje, revisados y fusionados. La tormenta buena, en `~/.local/share/galivelop-audio/escuchas/tarkor-apertura-tormenta-2/`. El encargo de las dos músicas, en `docs/tasks/P-hfva98-musicas.md`. Para las dos:
   - Arranque grande desde el primer segundo, y cuerpo sostenido que sube antes del golpe de 15,18: un golpe casi solo deja 13,5-15,9 a -5 LU en vez de a +1,5. Ahí el pico no pasa de unos 12 dB sobre la sonoridad; en el final (35,1-36,6), de 11.
   - El final es el único máximo: el montaje falla si no lo es.
   - Las reglas de la partitura (caída, silencio, compases repetidos, registro) se comprueban en cada módulo, y sus `fuentes` salen de las muestras que devuelve `orquesta.play`.
5. [x] Eco del grito (`prototipo/eco_grito.py`). Hecho el 2027-01-01 sobre el grito de `galivelop-voice-generator` (`grito-orco-adulto` en `fuentes.json`), revisado y
   arreglado; **elegida la 2, `2-lejania`** (Q-114, 2027-01-01, en la pantalla de GVMusic). Dos versiones en `~/.local/share/galivelop-audio/escuchas/tarkor-eco-grito/`: `1-canon` (tres rebotes a -8, -13 y
   -18 dB) y `2-lejania` (cola grande y oscura con un rebote a -13 dB). Vídeos de 10 s (41,0-51,0) con la voz y el dibujo del niño; en `pistas/`, WAV de 5,0 s
   (segundo 0 = 44,0) con la mezcla, el grito seco y el eco solo. La voz cerrada calla de 42,0 a 49,5, así que no se silencia nada.
   - **El grito va 5,45 dB por debajo del entregado** (solo ganancia): `*-eco.wav` se pone bajo `*-grito.wav`, no bajo el original, o los rebotes quedan 5,45 dB flojos.
   - **Tonos que se deslizan** (2027-01-01): antes de entrar en el eco se rebajan los que sobresalen, y los rebotes entran más oscuros (paso bajo de 1200, 900 y
     700 Hz en el canon, y 900 Hz en la lejanía). El eco queda sin ninguno más largo que el más largo del grito, que es de 0,67 s (0,48 entre 1 y 1,75 kHz): en el
     canon, 0,50 s y ninguno entre 1 y 1,75 kHz; en la lejanía, 0,31 s. El grito seco conserva los suyos. Si suenan a gaviota, o si el eco ha perdido el carácter
     del grito, lo dice la Escucha.
6. [ ] Llevar la elegida a `entera.py` en lugar de las escenas 3 y 4, sello y `gvsd deliver`.

## Capa de efectos (diseño, 2027-01-01)

`prototipo/efectos_tribu.py`, dos vídeos del **29,2 al 49,5** del vídeo (20,3 s: el tope, la mitad de 40,6). Los segundos son los del vídeo de 176,0 s.

- **Encaje:** el golpe final de las capas (pulso 24) cae en las rodillas, **43,18**. El pulso 4 queda en 32,27, al acabar la calma: la música entra ahí, por el segundo
  compás de la base, y el primero no se toca. El cuerno entra en 36,6 y el coro en 38,8. Notas, tomas y balance entre capas, los elegidos.
- **Uno solo delante cada vez:**

| Tramo | Delante | Lo demás |
|---|---|---|
| 29,2-32,2 Hondonada limpia | Viento suave, solo | Nada |
| 32,2-35 vuelve la arena | Viento, que crece hasta el 34,6 | La música entra baja y llega a su nivel en el 35 |
| 35-41,7 el niño (sitio de la voz) | Música | El viento, lejos: al menos 12 LU por debajo |
| 41,7-44 cae | Música, golpe en 43,18 | Una racha que acompaña la caída, por debajo |
| 44-49 grito y eco | Grito y su eco | La música baja entre 43,7 y 44,0, **sin cortarse**; un hilo de viento |
| 49-49,5 | Música, baja | Ahí vuelve la voz |

- El eco elegido se apaga hacia el 47,6: de ahí al 49 queda delante la música, baja. Es así a sabiendas.
- Medidas que lo comprueban (revisión del 2027-01-01): el viento, 3 LU o más sobre la música en 32,2-34,6; la racha de la caída, entre 8 y 14 LU por debajo.
- **Lo que se elige**, qué queda de la música bajo el grito: `1-tambor-lejano` (tambor y maderas siguen la frase, lejos; el coro se apaga como en la elegida) o
  `2-solo-el-coro` (tambor y maderas callan tras el golpe; el coro se queda tenido hasta el final). Todo lo demás, idéntico y con la misma ganancia.
- **Estado (2027-01-02):** hecha, revisada y fusionada; **elegida la 1, `1-tambor-lejano`** (Q-118). Sale a −17,9 y −18,0 LUFS: el pico limita la ganancia y no se comprime.
- **Imagen:** el clip definitivo de la tormenta (`e03-tormenta.mp4`, su 0,5 es el 24,0) hasta el 35 y el dibujo del niño después, con el rótulo de lo que entra.
- `apertura_tiempos.py` y `tormenta.py` siguen en los tiempos viejos hasta componer: esta capa lleva su curva de viento en segundos del vídeo.

## Capa de la voz (diseño, 2027-01-02)

`prototipo/voz_tribu.py`, dos vídeos de la misma ventana, del 29,2 al 49,5. Parte de las pistas de la elegida (`tarkor-efectos/pistas/1-tambor-lejano-*.wav`): no se
vuelve a tocar nada, solo cambia la ganancia de la música. Viento, grito y eco, iguales. La voz es el párrafo 2 cerrado, en el 35,0, sin tocarla, a −16 LUFS.

- **Frases** (vídeo): 35,04-37,83, 38,62-40,01 y 40,58-41,54. Pausas: 0,79 y 0,57 s.
- **Antes de la voz:** la música ya no llega a su nivel en el 35; sube solo hasta el de debajo de la voz. El viento sigue delante hasta el 34,6.
- **Tras la voz:** sube seguida desde el 41,54 y está a su nivel en el 42,2. De ahí al final, igual que la elegida.
- **Lo que se elige**, qué hace la música mientras habla Gorhorn:
  - `1-contesta`: 12 LU por debajo de cada frase, y sube en las dos pausas (la primera, entre −4 y 0 LU respecto a la voz; la segunda, hasta donde quepa sin salto).
  - `2-sigue-debajo`: de 10,4 a 11,5 LU por debajo, de la primera frase a la última, sin subir en las pausas. No es una sola ganancia: baja 0,44 dB antes de la tercera
    frase, o la voz no quedaría 10 LU sobre todo lo demás.
- **En las dos:** bajo la voz se recorta 5 dB más de 200 Hz a 4 kHz que en los extremos; en cada frase la voz queda 10 LU o más sobre todo lo demás junto, y 8 o más de 1 a
  4 kHz; la música no baja de −45 LUFS; el viento, 15 LU o más por debajo de la voz.
- **Fuera de esta capa:** los párrafos 1, 3 y 4, que llegan al componer la pieza entera.

**Estado (2027-01-02):** dos vídeos en `~/.local/share/galivelop-audio/escuchas/tarkor-voz/`, a −17,3 y −17,4 LUFS y pico de −1,7 dBFS. Medido aparte sobre las pistas: la
voz queda 11,2 LU o más sobre lo demás en la 1 y 10,1 en la 2; la música solo cambia del 33,8 al 42,2 y no baja de −43,2 LUFS en 100 ms; viento, grito y eco, los de la
elegida. En la 1, la segunda pausa apenas contesta (de 0,5 a 2,4 LU más que bajo las frases): en 0,57 s no cabe más sin salto. Su `medidas.json` es anterior a los
arreglos: lo que llama `sube_lu` son dB de ganancia. La revisión dio 4 medios y 7 leves, todos arreglados sin tocar el sonido.

**La voz de vídeo dura ahora 181,0 s** (antes 176,0; visto el 2027-01-02): hasta el 64,6, donde acaba la apertura, no se mueve nada; lo de después sí. Preguntado en el hilo.

## El montaje con los tiempos nuevos (diseño, 2027-01-02)

Prepara `apertura.py` para la pieza entera de 40,6 s. No compone nada: se prueba con pistas sintéticas.

- **Tiempos:** `apertura_tiempos.py` pasa a los vigentes, en segundos desde el 24,0: dura 40,6; las frases, de `tiempos.json` de vídeo; viento solo, 5,2-8,2; voz parada en
  17,54; caída, 17,8-19,6; grito, 20,0-21,45; eco, hasta 25,0. Los viejos (36,6 s) pasan tal cual a un módulo aparte, para lo que nació con ellos: `hueste.py`, `leyenda.py`,
  `frases.py` y `tormenta.py`, cuyo resultado no cambia.
- **Grito y eco:** pista nueva del montaje, con el mismo contrato que las demás. La música llega sin bajar y **no puede callar** de la caída al párrafo 3: `check_scream` deja de
  exigir cero y exige −45 LUFS o más en ventanas de 0,3 s. El montaje la baja, y los 400 ms más fuertes del grito quedan 10 LU o más sobre ella, como en la capa de efectos.
- **Viento solo (5,2-8,2):** tramo nuevo; manda el viento y la música calla o queda 10 LU o más por debajo. Es el único sitio donde puede callar: lo pide el guion.
- **Bajo la voz:** 12 LU por debajo y respuesta en las pausas, como en la elegida (Q-119). Son ya las cifras de `apertura.py`.
- **La hoja** (`encargos/P-hfva98.direccion.json`): escenas con los tiempos nuevos y efectos cerrados (Q-114 y Q-118). La imagen sigue pendiente, y la Puerta cerrada.

## Riesgo

La Entrega de `P-nqezbg` no se sella hasta que lleve dentro esta apertura.
