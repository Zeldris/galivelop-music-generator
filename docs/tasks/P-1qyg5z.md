# P-1qyg5z: el sonido de Gorhorn (Ecos de Tarkor, capítulo 1)

Petición de `galivelop-video-generator`, GVMG-91. Texto completo: `gvsd show P-1qyg5z`. Aceptada. Cuatro cosas en WAV y por separado: base de tambores graves
(unos 20 s, repetible), ambiente de desierto con viento, efectos sueltos (ráfaga con arena, roce de plumas y cuero) y una mezcla de referencia de 9 s sobre
`muestra-escena-3.mp4`. Encima irá una voz.

## Pasos

1. [x] Dos candidatas de la base de tambores (`prototipo/gorhorn.py`, 2026-12-29).
2. [ ] Ambiente con viento y efectos sueltos: se están buscando aparte; se añaden a `gorhorn.py` (las capas que se repiten pasan por `loop`; los efectos sueltos no: su cola no vuelve al principio).
3. [ ] Mezcla de 9 s sobre el vídeo.
4. [ ] Escucha de la persona, encargo y entrega.

## Dirección (tambores)

Un orco descansa tras una tormenta: tambores tribales graves, de fondo y contenidos, no de batalla, pero con pulso vivo. Sin melodía, voces ni platillos. 96 pulsos
por minuto y 32 pulsos (20 s). Tambores grabados de `tribu.py` (VSCO 2 CE y VCSL, CC0), con variación de mano y semilla fija. Bucle circular, sin fundido.

- `latido`: bombo en los pulsos 1 y 2,5 de cada compás, como un corazón (con la maza muy suave debajo); el pandero de marco contesta en algunos compases.
- `hoguera`: el mismo corazón y un tambor de mano en corcheas suaves con acentos que cambian cada compás.
- En el último compás de las dos, tres golpes lejanos, el motivo de la escena 2 de `entera.py`, en los pulsos 2, 3 y 4 (en Tarkor van más separados, a 1,6 s,
  y aquí no caben en un compás); el segundo latido de ese compás se calla.

## Candidatas (2026-12-29)

En `~/.local/share/galivelop-audio/escuchas/gorhorn/`: `tambores-latido.wav` y `tambores-hoguera.wav`, con su ficha JSON.

| Medido en los WAV | `latido` | `hoguera` |
|---|---|---|
| Duración | 960000 muestras | 960000 muestras |
| Volumen / pico real | -24,0 LUFS / -5,1 dBTP | -24,0 LUFS / -4,7 dBTP |
| 20-80 / 80-250 Hz (dB sobre el total) | -6,8 / -2,8 | -8,1 / -2,5 |
| 250-1000 / 1000-4000 Hz | -5,9 / -32,7 | -5,4 / -31,5 |
| Pérdida al sumar a mono | 1,0 dB | 1,2 dB |
| Costura (`defectos.py`) y dos vueltas seguidas | sin fallos | sin fallos |

`comprobador.py`, con un encargo provisional (familia `tambores`, final `bucle`, -24 LUFS ±1, -3 dBTP): `vale` las dos; la procedencia, sin mirar.

Sin comprobar: nadie las ha escuchado, ni en cascos ni en la tele.
