# P-xdmjw5: los dos efectos del cartón de «Solo cambia la música»

Petición de `galivelop-video-generator`, para antes del 18 de enero de 2027 (GVMG-89). Texto completo: `gvsd show P-xdmjw5`. Van con las
músicas de [P-bmtc0n](P-bmtc0n.md).

## Pasos

1. [x] Dos candidatas de cada efecto, con grabaciones reales CC0 (`prototipo/efectos.py`, 2026-12-28).
2. [ ] Escucha de la persona: dos vídeos.
3. [ ] Con lo elegido: Encargo, sello y entrega (WAV de cada efecto, con su fuente y licencia).

## Fuentes (2026-12-28)

De Freesound; en la página de cada sonido la licencia es CC0 1.0. Se baja la escucha en MP3 de alta calidad (el original pide cuenta), en
`~/.local/share/galivelop-audio/efectos/`; autor, dirección y huella, en `prototipo/fuentes.json`. En esa carpeta quedan además grabaciones
que se miraron y no se usan, y tres carpetas vacías (`kenney/`).

| | Candidata 1 | Candidata 2 |
|---|---|---|
| Roce | `carton-desliza-1` y `carton-desliza-2` (BenDrain): sale uno y entra otro; más claro | `carton-caja` (GrayJoy): dos tramos de una caja de cartón; más oscuro |
| Encaje | `carton-golpe` (newagesoup): palmada en una caja de cartón | `madera-golpe` (WhiteFire43): un objeto que se posa |

Lo hecho al sonido: recorte, fundidos cortos, filtros de graves y agudos y nivel. `roce-2` va en mono (sus graves se anulaban al sumar). Sin
eco, sin limitador y sin nada sintetizado.

Nivel: el tramo de 50 ms más fuerte, a -31 dBFS el roce y -24 dBFS el encaje; el de las músicas va de -17,6 a -14,6. Es el criterio de partida
para «por debajo sin taparlas»; lo decide la Escucha.

## Escucha

En `~/.local/share/galivelop-audio/escuchas/efectos/`: `candidata-1.mp4` y `candidata-2.mp4` (26 s; las tres músicas de la candidata 1 de
P-bmtc0n con los dos cambios de cartón y una guía dibujada), las pistas en `pistas/`, `medidas.json`, `licencia.txt` y `fuentes.json`.
El sitio de los efectos respecto a las músicas (el roce empieza 0,4 s antes de que acabe la anterior) es de la guía: el montaje es de
`video-generator`.

Sin comprobar: nadie los ha escuchado; que suenen a cartón y madera, secos, sin comedia ni tensión, lo dice la persona. Las grabaciones se
eligieron por sus medidas y por lo que dice su página, no de oído.

```
gvrun hold cpu --app gvmg -- python3 prototipo/efectos.py hacer --salida ~/.local/share/galivelop-audio/escuchas/efectos
```
