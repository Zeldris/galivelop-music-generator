# GVMG-30: defectos de sonido

Cuarta tarea del comprobador (0.2.0). Lo que está roto en la onda aunque el Encargo se cumpla: clics, recortes, microcortes, bordes, fase, graves en mono,
un canal mudo y la costura del bucle. Bloquea, igual para todas las familias. No abre ninguna decisión de la persona.

## Qué se hace

- `prototipo/defectos.py`: `defect_problems(path, piece, raw, levels) -> (fallos, medidas)`. Lo llama `audio_problems` de `prototipo/comprobador.py`, al final;
  las medidas salen en `defectos`. Solo biblioteca estándar y `ffmpeg`; no importa nada de lo que compone.
- El comprobador no pasa a tardar más de 10 s más en la pieza más larga (77 s): lo que va muestra a muestra lo hace `ffmpeg` o una función en C.
- Cada fallo dice el segundo del primero, el canal si es de uno solo y, si hay varios, cuántos. En fase y graves, el de los primeros 10 ms malos.
- Lo que no se puede mirar es un fallo con su motivo («no se han podido mirar: …») y no calla los demás.
- Sirve igual para la mezcla con la voz: con `--con-voz`, se le pasan clics, recortes, microcortes, fase y canal mudo (sitio `la mezcla`,
  medidas en `defectos_mezcla`). Si va comprimida con pérdidas o no está a 48 kHz, `defectos_mezcla` lleva `sin_mirar` (qué no se puede asegurar y por qué) y la
  salida, un aviso; no es un fallo ni cambia el veredicto. Se lee a la mitad de volumen: los picos con que el AAC pasa de 0 dBFS no son un recorte.

## Qué mira

`T` es el nivel medio de todo el audio (los dos canales). Los umbrales viven aquí y en las constantes de `defectos.py`.

| Medida | Falla si | En las 10 aprobadas |
|---|---|---|
| Clic | La tercera diferencia de un canal, en un trozo de 8 muestras, pasa de T − 60 y, además, en 32 dB o más de la mayor de los 2 ms de cada lado (sin contar los trozos pegados) o en 37 dB o más de la mediana de los 15 ms del lado que más suene. No lo es el arranque de una nota ni, para la mediana, un timbre que se repite: 4 veces de 26 a 100 ms a un lado o, si el pico está solo a 4 ms, a distancia pareja de 10 a 34 ms (los flancos de una sierra) | 28,8 y 33,2 los peores (`taller-1-piano`) |
| Recorte | 5 o más muestras seguidas iguales (±2 del bit 24) por encima de la mitad del pico de su canal | 2 |
| Microcorte | 48 o más muestras seguidas iguales (1 ms), con sonido por encima de T − 30 en los 2 ms de antes y en los de después, y cortado de golpe a los dos lados: un fundido de 2 ms o más, en uno solo, ya no lo es. No cuenta el silencio `cero` declarado: el tramo que cubre el 90 % de él, o el que dentro de él llega a uno de sus bordes (la voz acaba o entra a mitad). Uno corto que cae en medio, sí cuenta | 19 (`marcha-B2`, 22,1 s) |
| Borde | La primera o la última muestra pasa de T − 20: empieza o acaba con un chasquido. En `corte` basta un fundido de unos ms. En `bucle` suenan pegadas, y de esa unión se ocupa «Costura»: solo se juzga, canal a canal, la primera si las 12 últimas muestras callan (no llegan a T − 26), y la última si callan las 12 primeras | −34,5 la primera; 0 la última |
| Fase | Al sumar a mono se pierden más de 2,5 dB en todo el audio, o más de 6 en 1 s (solo donde suena por encima de T − 20) | 1,0 y 3,0 |
| Graves | Lo mismo por debajo de 120 Hz: más de 1 dB en todo, o más de 3 en 1 s (solo donde esos graves suenan por encima de T − 20) | 0,2 y 1,3 |
| Canal mudo | 0,2 s o más con un canal por debajo de T − 36 y el otro por encima de T − 25 | nunca |
| Costura (solo `bucle`) | Con el final pegado al principio: hay un clic a 5 ms o menos de la unión (se mira siempre); alguna banda que se oye cae 12 dB o más de los 50 ms de antes a los de después; o los 0,1 s de la unión quedan 20 dB o más por debajo de lo que suena de 0,3 a 1 s a cada lado. La caída y el hueco no se miran si un silencio declarado cubre un borde | no hay ningún bucle aprobado |

## Lo medido (2026-12-26)

Sobre las diez piezas de `familias.json`, y de contraste una toma de ACE-Step rechazada, `P-ghffwg-muestra-A-1`.

- **Recortes:** la toma rechazada tiene 10 muestras planas; recortando a propósito 0,5 dB las aprobadas dan de 4 a 19, y con 1 dB, de 5 a 24. **Se escapa** un recorte
  de 0,5 dB en `entrada-1` (4).
- **Clics:** en un empalme a pelo de 10 ms, la mediana está en 34-49 dB en siete piezas y en 22-28 en las tres de `marca`, que tienen más agudos. **Se escapan** más o
  menos la mitad de los de `marca` y los que quedan muy por debajo de la música. No se baja el umbral común: las notas de piano llegan a 28,8.
- **Clics juntos (revisión):** dos a 1 ms se tapaban uno a otro, y lo mismo 20 a 1 ms, un ruido de 2 a 5 ms o un hueco a cero de 20 a 47 muestras: por eso la
  mediana de 15 ms. En las aprobadas, frente a los 2 ms / a la mediana (límites, 32 / 37 dB): `entrada-1` 7,9 / 12,8; `cierre-6` 13,9 / 18,7; `cierre-8` 12,2 / 15,8;
  `entera-es` 22,5 / 25,8; `entera-en` 23,2 / 27,8; `pieza-1` 24,1 / 31,3; `marcha-B2` 15,9 / 28,0; `taller-1-piano` 28,8 / 33,2; `A-5` 23,3 / 28,5;
  `B-1-chelo-4-voces` 20,9 / 26,3. Quedan 3,2 y 3,8 dB como poco. Puestos al azar en ocho de ellas (60 sitios en cada una, a 0,1 del fondo de escala), los dos clics a
  1 ms se ven en el 92-100 % (`pieza-1`, 62; `marca`, 42-70) y el hueco de 40 muestras, en el 68-88 % (`marca`, 15-30).
- **Clics que se escapan:** uno suelto de 0,03 en `marca` (0 %); los seguidos durante unos 80 ms o más (40 cada 2 ms, 100 cada 1 ms), que pasan por timbre, como una
  onda cuadrada de 55 Hz (39,9 dB); un ruido añadido de 15 ms o más; los que se tapan en los últimos 36 ms del archivo; y, desde la segunda revisión, tres pares
  de clics a 1 ms repetidos cada 20, 25 o 30 ms justos, que son iguales a los flancos de una sierra (antes se veían; cada 40, 50 o 200 ms se siguen viendo).
- **Bajo de sierra (segunda revisión):** tiene un solo flanco por periodo, y por debajo de unos 50 Hz no cabían los cuatro tramos. Clics falsos, antes y ahora: sostenida 2 s
  a 31, 41,2 y 46 Hz, 42, 49 y 51, y 0; línea Mi1-Sol1 sobre `taller-1-piano`, `eco-A-musica` y `B-1-chelo-4-voces`, 85, 89 y 86, y 0 (hasta 36,9 dB, límite 37: sin
  margen); ocho notas de 60 ms a 55, 65,4 y 82,4 Hz, 26, 30 y 37, y 0. **Siguen dando clics falsos** las notas en que no caben tres flancos: a 41,2 Hz y 60 ms, 10; a 31 Hz,
  15 con 60 ms y 4 con 90; y ocho notas de 60 ms de un pulso al 25 %, a 41,2, 55 y 82,4 Hz, 14, 17 y 2 (antes, 21, 25 y 4).
- **Bombo sintético:** de 150 a 50 Hz, sin ataque o con 0,5 a 2 ms, daba clic (32-40 dB). Se separa: al entrar, la tercera diferencia queda 2,2 dB como mucho sobre la
  pendiente (límite, 4), y en un escalón son 6 y en una muestra suelta 9,5. Bombo de 0,6 sobre un acorde de tonos puros: pasa con el acorde a 0,07 de pico;
  **sigue dando un clic falso** con 0,14 o más, porque ya no destaca de lo que sonaba. También un golpe de ruido que cae en 1, 1,5 o 2 ms (73, 51 y 40 dB) y un
  bombo con 1 ms de ruido en el ataque; desde 3 ms de caída, pasa.
- **Bucle con un solo borde fundido (segunda revisión):** trozos de 1,2 s al azar que acaban fundidos en 0,1 s y empiezan a pelo pasaban sin ningún fallo en 3 de 12
  (`taller-1-piano`), 2 (`pieza-1`) y 4 (`B-1-chelo-4-voces`); ahora, en ninguno, ni con 50, 20 o 5 ms, salvo uno de 5 ms en `pieza-1`. Con un fundido tan corto las
  12 muestras aún pueden sonar. El fundido cruzado, en 46 cortes de cuatro piezas, no falla nunca por el borde.
- **Microcorte tras cambiar de frecuencia:** un hueco de 20 ms pasado por 44,1 kHz se ve en el 80-98 % (a 48 kHz, 90-100); si no, suele verlo el clic. Un charles de ruido con
  la cola cortada a pelo y silencio digital hasta el siguiente golpe es un microcorte: está cortado a los dos lados.
- **Costura:** cortando un trozo al azar, la caída pasa de 12 dB del 3 % al 55 % de las veces según la pieza; lo demás lo tiene que ver el clic, o nada. En la
  música las caídas de 12 a 16 dB existen (`taller-1-piano`, `A-5`) y los bajones de más de 20 también, pero no justo en la unión. Son provisionales hasta que
  la persona apruebe un bucle (GVMG-53): **la Escucha de tres vueltas seguidas manda**.
- **Con `defectos.py`** (2026-12-26) salen los mismos números, salvo los graves en 1 s: 1,1 como mucho, porque el corte es un filtro de `ffmpeg`.
- **Tonos puros muy bajos:** un seno de 30 Hz por debajo de unos −40 dBFS repite muestras en la cresta y puede dar recorte; en música no se ha visto.
- **La mezcla:** en las dos entregadas de P-h7jkhy (AAC), clic 20,2 y 22,6 dB, 2 muestras planas, 3 quietas, 0 dB en mono (1,3 el peor segundo) y ningún canal
  mudo; mirarlas cuesta unos 6 s más. **Esos números no prueban por sí solos que estén sanas:** el AAC borra lo que se busca.
  Lo que ya falla por otra cosa puede salir dos veces: un canal apagado es ajeno, pierde en mono y es un canal mudo.
- **Se escapa en AAC:** un recorte de 3, 6 o 12 dB hecho antes de comprimir no da ningún recorte (en WAV, 398, 1.588 y 5.343 veces); dos clics a 1 ms se quedan en 36,6 dB; un
  hueco de 5 a 60 ms da clic, pero no microcorte. A 44,1 kHz se escapa el recorte de 3 dB. Por eso `sin_mirar`; lo seguro es mirar la mezcla en WAV a 48 kHz antes de comprimir.
- **Lo que cuesta** en la pieza de 77 s: de 5 a 8 s más que sin mirar los defectos (antes de la revisión, de 4 a 4,5, medido a la vez con la máquina ocupada), y 1,26 GB de memoria.
- **Canal mudo:** cierra lo que GVMG-28 dejó aquí («huecos por canal»). El canal derecho de P-ghffwg antes de los 58,8 s no falla: el otro también se está apagando.

Fuera: el sonido del `--video` y la música dejada en mono dentro de la mezcla (son del montaje; siguen en `docs/records/pending.md`), y la aspereza o los agudos
que chirrían, que GVMG-10 vio que no se separan de lo aprobado.

## Pasos

1. [x] `defectos.py` con clics, recortes, microcortes, bordes, fase, graves y canal mudo; unido al comprobador, con sus tests.
2. [x] La costura del bucle, con sus tests.
3. [x] La mezcla con la voz, con sus tests.
4. [x] Las siete piezas entregadas, otra vez «vale» con las mismas medidas de antes; y las otras tres aprobadas, sin defectos (2026-12-26; las dos de
   P-h7jkhy, también con voz, mezcla e imagen).
5. [x] Los hallazgos de las dos revisiones (2026-12-26), cada uno con su test; dos leves, la memoria y el audio muy flojo, en `docs/records/pending.md`.

## Hecho cuando

- [x] Cada fila de la tabla tiene un audio sintético que la rompe, con el motivo y el segundo, y uno sano parecido que pasa.
- [x] Las diez aprobadas pasan los defectos con sus archivos reales, y `P-ghffwg-muestra-A-1` falla por recorte.
- [x] Un bucle sintético con fundido cruzado pasa sin ningún fallo de defectos; cortado a pelo, no.
- [x] Revisado (dos veces, 2026-12-26), y en `version/0.2.0` con el CI en verde.
