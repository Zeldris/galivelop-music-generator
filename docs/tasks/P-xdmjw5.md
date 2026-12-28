# P-xdmjw5: los dos efectos del cartón de «Solo cambia la música»

Petición de `galivelop-video-generator`, para antes del 18 de enero de 2027 (GVMG-89). Texto completo: `gvsd show P-xdmjw5`. Van con las
músicas de [P-bmtc0n](P-bmtc0n.md).

## Pasos

1. [x] Dos candidatas de cada efecto, con grabaciones reales CC0 (`prototipo/efectos.py`, 2026-12-28).
2. [x] Escucha de la persona (2026-12-28): «nos quedamos la 1», es decir, `roce-1` y `encaje-1`.
3. [ ] Con lo elegido: Encargo, sello y entrega (WAV de cada efecto, con su fuente y licencia). Encargo y sello, hechos (2026-12-29); falta `gvsd deliver`.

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

Las grabaciones se eligieron por sus medidas y por lo que dice su página, no de oído; la elección de oído es la de los pasos.

```
gvrun hold cpu --app gvmg -- python3 prototipo/efectos.py hacer --salida ~/.local/share/galivelop-audio/escuchas/efectos
```

## Comprobador (2026-12-28)

Con un Encargo de prueba sin subir (familia `foley`, sin calibrar; `solo`, `cola`, sin LUFS, pico -9 dBTP):

- `roce-1`: «pide cola y acaba sonando, a -35 dB del volumen (tiene que bajar de −50)». Con `final` `corte` sale «vale»; la Petición no pide
  ni cola ni corte, y no se ha cambiado sin decidirlo.
- `encaje-1`: «volumen: no se puede medir (dura menos de 0,4 s o casi no suena)». La Petición pide menos de 0,3 s: tal como está, el
  comprobador no puede dar «vale» a este efecto, diga lo que diga el Encargo.

Sin Encargo, sello ni entrega hasta decidir cómo se comprueban las piezas de menos de 0,4 s.

Decidido por la persona (2026-12-29, «si»): el comprobador mide las piezas de menos de 0,4 s, cuando no se piden LUFS, con el nivel del tramo
de 50 ms más fuerte (como `efectos.py`), y el Encargo de `roce-1` declara `final` `corte`. El audio no se ha tocado.

## Encargo y sello (2026-12-29)

`encargos/P-xdmjw5.encargo.json` y `.entrega.json`; las dos, «vale» y selladas. Familia `foley`, sin calibrar (umbrales comunes); pico -9 dBTP.

| Pieza | Duración | `final` | Pico | Tramo de 50 ms | sha256 |
|---|---|---|---|---|---|
| `roce-1` | 0,86 s | corte | -14,3 dBTP | -31 dBFS | `24c6d24f58bf3e8e1e467874b2c5a40eb6ca98717e33eecac6d73e6b53a26f36` |
| `encaje-1` | 0,25 s | cola | -11,6 dBTP | -24 dBFS | `9db8508f2d9b0b8f41c99fe358634b59ad7b98393fa59b9ce0d2ebe0197d4a63` |
