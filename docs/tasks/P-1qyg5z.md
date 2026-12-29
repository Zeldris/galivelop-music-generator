# P-1qyg5z: el sonido de Gorhorn (Ecos de Tarkor, capítulo 1)

Petición de `galivelop-video-generator`, GVMG-91. Texto completo: `gvsd show P-1qyg5z`. Aceptada. Cuatro cosas en WAV y por separado: base de tambores graves
(unos 20 s, repetible), ambiente de desierto con viento, efectos sueltos (ráfaga con arena, roce de plumas y cuero) y una mezcla de referencia de 9 s sobre
`muestra-escena-3.mp4`. Encima irá una voz.

## Pasos

1. [x] Dos candidatas de la base de tambores (`prototipo/gorhorn.py`, 2026-12-29).
2. [x] Ambiente con viento y efectos sueltos (las capas que se repiten son circulares; los efectos sueltos no: su cola no vuelve al principio).
3. [x] Mezcla de 9 s sobre el vídeo, una por candidata de tambores.
4. [ ] Escucha de la persona, encargo y entrega.

## Primera escucha de la persona (2026-12-29): ninguna de las dos

- El problema es el viento, no los tambores: no suena a viento ni a tormenta de arena, parece algo que se arrastra. Es la ráfaga (`rafaga-duna`, arena que corre) con el
  cuero encima, entre 3,5 y 6,5 s; los dos son roces largos.
- El viento es estático y la animación también: si suena un soplido, tiene que notarse en la tormenta. Sonido y animación, coordinados; el orden lo deja a nuestra elección.
- Decidido: primero el sonido, con soplidos en segundos fijos (provisional: uno suave con el máximo en 2,5 s; uno grande de 3,6 a 7,2 s con el máximo en 5,2 s). Con su visto,
  a `galivelop-video-generator` por el hilo: el WAV y un JSON con la fuerza del viento por fotograma. El cuero sale de la mezcla (como pista suelta, un crujido corto) y las plumas bajan.

## Dirección (tambores)

Un orco descansa tras una tormenta: tambores tribales graves, de fondo y contenidos, no de batalla, pero con pulso vivo. Sin melodía, voces ni platillos. 96 pulsos
por minuto y 32 pulsos (20 s). Tambores grabados de `tribu.py` (VSCO 2 CE y VCSL, CC0), con variación de mano y semilla fija. Bucle circular, sin fundido.

- `latido`: bombo en los pulsos 1 y 2,5 de cada compás, como un corazón (con la maza muy suave debajo); el pandero de marco contesta en algunos compases.
- `hoguera`: el mismo corazón y un tambor de mano en corcheas suaves con acentos que cambian cada compás.
- En el último compás de las dos, tres golpes lejanos, el motivo de la escena 2 de `entera.py`, en los pulsos 2, 3 y 4 (en Tarkor van más separados, a 1,6 s,
  y aquí no caben en un compás); el segundo latido de ese compás se calla.

## Viento y efectos

Grabaciones CC0 de `fuentes.json`, con la huella comprobada. Tramos y filtros, en `EFFECTS` y `AMBIENT` de `gorhorn.py`.

- `ambiente-viento`: `viento-desierto`, segundos 10-34, en bucle de 20 s con fundido de potencia constante de 4 s. Se igualan las subidas lentas, se corta en 45 Hz y 4,5 kHz,
  se baja 4 dB en 2,2 kHz (hueco para la voz), va en mono por debajo de 150 Hz y se sube a -28 LUFS. Lo que queda por encima de 4 kHz es soplido constante de la
  grabación (no sigue al viento), unos 30 dB bajo el cuerpo; no sobresale ningún tono (2,4 dB como mucho sobre su entorno). Sin trueno. No hizo falta `viento-llano`.
- `rafaga-arena` (`rafaga-duna` con `viento-llano` a -14 dB, 4 s), `plumas` (`pluma-roce`, 1,9 s), `cuero` (`cuero-tension`, 3,3 s), `trueno-lejano` (16 s, sin nada sobre 450 Hz).

## Mezcla de 9 s

Los tambores se leen desde el segundo 12,47 del bucle (compás 6; 30 ms antes, para no cortar el primer golpe), así que los tres golpes lejanos caen en 5,7-6,9 s y la
vuelta en 7,5 s. El viento, 3 dB por debajo de su pista. Los segundos de los efectos salen de mirar la imagen (diferencia entre fotogramas por zonas):

| Segundo | Efecto | Por qué |
|---|---|---|
| 0,6 | trueno (-7 dB) | la nube de arriba a la izquierda se mueve al empezar, y queda lejos de los golpes y de la ráfaga |
| 1,15 | plumas (-13 dB) | lo más fuerte del roce llega 1,1 s después de entrar: cae en 2,1-2,4 s, cuando más se mueven pelo y plumas |
| 3,2 | ráfaga (-6 dB) | su cresta cae hacia 5,6 s, cuando el banco de polvo cruza la llanura y sube al pie de la roca (5,0-6,2 s) |
| 3,4 | cuero (-10 dB) | el pie y sus correas se mueven hacia 3,6 s |

## Candidatas (2026-12-29)

En `~/.local/share/galivelop-audio/escuchas/gorhorn/`: en la raíz, `1-latido.mp4` y `2-hoguera.mp4` (el vídeo copiado sin recodificar, AAC a 320k); en `pistas/`,
las bases, el viento, los efectos, las dos mezclas en WAV, fichas, `medidas.json`, `fuentes.json` y `licencia.txt`. Todos los WAV, 48 kHz y 24 bits. Bandas, en dB sobre el total.

| Pista | LUFS / dBTP | 20-80 / 80-250 / 250-1000 / 1000-4000 / 4000-12000 Hz | Pérdida en mono |
|---|---|---|---|
| tambores `latido` (20 s) | -24,0 / -4,0 | -6,0 / -2,3 / -8,1 / -34,3 / -80,7 | 0,5 dB |
| tambores `hoguera` (20 s) | -24,0 / -3,6 | -7,3 / -2,0 / -7,6 / -33,0 / -73,5 | 0,7 dB |
| `ambiente-viento` (20 s) | -28,0 / -15,8 | -11,9 / -2,2 / -5,0 / -18,2 / -25,0 | 0,5 dB |
| mezcla `latido` (9 s) | -24,0 / -4,9 | -8,0 / -4,4 / -9,6 / -20,0 / -22,3 | 0,5 dB |
| mezcla `hoguera` (9 s) | -24,0 / -6,2 | -8,7 / -4,3 / -9,2 / -20,1 / -22,5 | 0,6 dB |

| Efecto | LUFS / dBTP | 20-80 / 80-250 / 250-1000 / 1000-4000 / 4000-12000 Hz | Pérdida en mono |
|---|---|---|---|
| `rafaga-arena` | -23,7 / -12,9 | -35,5 / -7,9 / -3,4 / -6,4 / -8,1 | 0,1 dB |
| `plumas` | -22,2 / -9,2 | -68,1 / -41,7 / -21,2 / -7,5 / -1,3 | 0,0 dB |
| `cuero` | -27,4 / -5,9 | -25,9 / -15,6 / -8,9 / -1,4 / -9,1 | 0,0 dB |
| `trueno-lejano` | -37,4 / -13,1 | -7,0 / -1,5 / -10,5 / -40,2 / -96,3 | 0,2 dB |

En la mezcla el viento queda 8,3 dB (`latido`) y 8,2 dB (`hoguera`) bajo los tambores. Tambores y viento, dos vueltas seguidas sin fallos de `defectos.py`; efectos y
mezclas, también sin fallos. El vídeo de origen no cambia (misma huella antes y después).

Sin comprobar: nadie las ha escuchado, ni en cascos ni en la tele. Que el viento se note en la tele y que los efectos casen con la imagen lo decide la persona.
