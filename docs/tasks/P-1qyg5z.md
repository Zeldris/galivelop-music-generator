# P-1qyg5z: el sonido de Gorhorn (Ecos de Tarkor, capítulo 1)

Petición de `galivelop-video-generator`, GVMG-91. Texto completo: `gvsd show P-1qyg5z`. Aceptada. Cuatro cosas en WAV y por separado: base de tambores graves
(unos 20 s, repetible), ambiente de desierto con viento, efectos sueltos (ráfaga con arena, roce de plumas y cuero) y una mezcla de referencia de 9 s sobre
`muestra-escena-3.mp4`. Encima irá una voz.

## Pasos

1. [x] Dos candidatas de la base de tambores (`prototipo/gorhorn.py`, 2026-12-29).
2. [x] Ambiente con viento y efectos sueltos (las capas que se repiten son circulares; los efectos sueltos no: su cola no vuelve al principio).
3. [x] Mezcla de 9 s sobre el vídeo, una por candidata de tambores.
4. [x] Segunda Escucha (2026-12-29), con el viento rehecho; la persona, literal: «me quedo con el 2»: `2-hoguera`.
5. [x] La mezcla y la curva del viento, por el hilo a `galivelop-video-generator`, para que anime la tormenta a la par.
6. [x] Encargo y entrega en `encargos/`, ocho pistas selladas (`vale`). `uso` es `solo` y no `bajo-voz`: la voz aún no existe y los volúmenes los mezcla vídeo.
   La mezcla se pide con final `corte`: es un trozo de una escena que sigue y acaba con un fundido de 0,6 s.

## Primera escucha de la persona (2026-12-29): ninguna de las dos

- El problema es el viento, no los tambores: no suena a viento ni a tormenta de arena, parece algo que se arrastra. Es la ráfaga (`rafaga-duna`, arena que corre) con el
  cuero encima, entre 3,5 y 6,5 s; los dos son roces largos.
- El viento es estático y la animación también: si suena un soplido, tiene que notarse en la tormenta. Sonido y animación, coordinados; el orden lo deja a nuestra elección.
- Decidido: primero el sonido, con soplidos en segundos fijos (provisional: uno suave con el máximo en 2,5 s; uno grande de 3,6 a 7,2 s con el máximo en 5,2 s). Con su visto,
  a `galivelop-video-generator` por el hilo: el WAV y un JSON con la fuerza del viento por fotograma. El cuero sale de la mezcla (como pista suelta, un crujido corto) y las plumas también: son otro roce y entraban de golpe.

## Dirección (tambores)

Un orco descansa tras una tormenta: tambores tribales graves, de fondo y contenidos, no de batalla, pero con pulso vivo. Sin melodía, voces ni platillos. 96 pulsos
por minuto y 32 pulsos (20 s). Tambores grabados de `tribu.py` (VSCO 2 CE y VCSL, CC0), con variación de mano y semilla fija. Bucle circular, sin fundido.

- `latido`: bombo en los pulsos 1 y 2,5 de cada compás, como un corazón (con la maza muy suave debajo); el pandero de marco contesta en algunos compases.
- `hoguera`: el mismo corazón y un tambor de mano en corcheas suaves con acentos que cambian cada compás.
- En el último compás de las dos, tres golpes lejanos, el motivo de la escena 2 de `entera.py`, en los pulsos 2, 3 y 4 (en Tarkor van más separados, a 1,6 s,
  y aquí no caben en un compás); el segundo latido de ese compás se calla.

## Viento y efectos

Grabaciones CC0 de `fuentes.json`, con la huella comprobada. Tramos, máximos y filtros, en `AMBIENT`, `GUSTS` y `EFFECTS` de `gorhorn.py`. Rehecho tras la primera
escucha (2026-12-29).

- `ambiente-viento`: `viento-ulula`, en bucle de 20 s con fundido de 4 s y su ondulación natural; paso alto en 90 Hz, bajo en 4,5 kHz, -4 dB en 2,2 kHz, -5 dB en 1050 Hz, mono por
  debajo de 150 Hz y -28 LUFS. El ulular se mueve entre 960 y 1260 Hz, en la zona de la voz; por eso se rebaja, y para que no parezca un pitido.
- `rafaga-suave` (2,3 s) y `rafaga-arena` (3,6 s): cuerpo de `soplido-grave` (dos tramos distintos) y silbido de `soplido-silbido` a -12 y -10 dB, con los máximos
  medidos a la vez; entran por la izquierda y acaban en el centro.
- `plumas` y `cuero` (crujido de 0,6 s), solo como pistas sueltas, y `trueno-lejano`.

## Mezcla de 9 s

Los tambores se leen desde el segundo 12,47 del bucle, así que los tres golpes lejanos caen en 5,7-6,9 s. El fondo, desde el segundo 5,5 de su vuelta, 6 dB por
debajo de su pista, sube 3 y 4 dB con los soplidos. La entrada de cada soplido sale del máximo medido en su pista. Una sola ganancia para las dos mezclas.

| Soplido o efecto | Segundos (entra, máximo, acaba) | Nivel | Sobre el fondo en su máximo |
|---|---|---|---|
| `rafaga-suave` | 1,5 / 2,5 / 3,8 | -3 dB | 4,8 dB |
| `rafaga-arena` | 3,6 / 5,2 / 7,2 | +1 dB | 10,2 dB |
| trueno | 0,6 | -7 dB | |

`pistas/viento-por-fotograma.json` es para el equipo de vídeo: `fps` 30, 270 valores de 0 a 1 (fuerza del fondo más los soplidos, sin tambores ni trueno,
en ventanas de 0,4 s) y los segundos de cada soplido. La curva marca 0,72 en 2,5 s y 1,0 en 5,2 s; en calma, alrededor de 0,2 antes y entre los soplidos;
después baja a 0,1 y, en los últimos 0,6 s, casi a 0 por el fundido de salida (a vídeo se le pide que ahí mantenga la calma).

## Candidatas (2026-12-29)

En `~/.local/share/galivelop-audio/escuchas/gorhorn/`: en la raíz, `1-latido.mp4` y `2-hoguera.mp4` (el vídeo copiado sin recodificar, AAC a 320k); en `pistas/`,
las bases, el viento, los soplidos y efectos, las dos mezclas en WAV, fichas, la curva, `medidas.json`, `fuentes.json` y `licencia.txt`. Todos los WAV, 48 kHz y
24 bits. Bandas, en dB sobre el total.

| Pista | LUFS / dBTP | 20-80 / 80-250 / 250-1000 / 1000-4000 / 4000-12000 Hz | Pérdida en mono |
|---|---|---|---|
| tambores `latido` (20 s) | -24,0 / -4,0 | -6,0 / -2,3 / -8,1 / -34,3 / -80,7 | 0,5 dB |
| tambores `hoguera` (20 s) | -24,0 / -3,6 | -7,3 / -2,0 / -7,6 / -33,0 / -73,5 | 0,7 dB |
| `ambiente-viento` (20 s) | -28,0 / -11,6 | -15,9 / -8,1 / -2,8 / -5,3 / -49,4 | 0,4 dB |
| mezcla `latido` (9 s) | -24,2 / -4,4 | -8,0 / -4,5 / -9,3 / -18,4 / -42,9 | 0,5 dB |
| mezcla `hoguera` (9 s) | -23,8 / -4,7 | -8,6 / -4,4 / -8,9 / -18,5 / -43,1 | 0,6 dB |

| Soplido o efecto | dBFS de pico | 20-80 / 80-250 / 250-1000 / 1000-4000 / 4000-12000 Hz | Pérdida en mono |
|---|---|---|---|
| `rafaga-suave` | -13,5 | -12,8 / -2,2 / -6,7 / -9,1 / -37,5 | 0,2 dB |
| `rafaga-arena` | -14,1 | -10,9 / -3,5 / -5,3 / -7,7 / -32,6 | 0,2 dB |
| `plumas` | -9,3 | -68,1 / -41,7 / -21,2 / -7,5 / -1,3 | 0,0 dB |
| `cuero` | -6,0 | -25,6 / -17,0 / -9,9 / -1,0 / -10,8 | 0,0 dB |
| `trueno-lejano` | -13,1 | -7,0 / -1,5 / -10,5 / -40,2 / -96,3 | 0,2 dB |

Planitud espectral (100-8000 Hz; 1 sería ruido blanco): soplidos 0,004 y 0,009; la ráfaga rechazada, 0,53. En la mezcla el viento queda 6,6 dB (`latido`) y 6,5 dB
(`hoguera`) bajo los tambores. Los tambores no cambian (mismas huellas) y el vídeo de origen tampoco.

Sin comprobar: la persona no ha dicho si la oyó en cascos o en la tele.
