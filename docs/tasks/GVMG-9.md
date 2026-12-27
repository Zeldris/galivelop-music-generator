# GVMG-9: el Encargo con esquema versionado

Primera tarea del comprobador (0.2.0). El comprobador (GVMG-28) necesita saber qué se pidió en un formato único; hoy cada Pieza lo dice a su manera, y
las del taller y la marca solo lo llevan en su código. Sale de D-15 y D-20; no abre ninguna decisión nueva de la persona.

## Qué se hace

- `encargos/<id>.encargo.json`, con `"esquema": "gvmg.encargo/1"`: lo que tiene que cumplir el **audio terminado**, por pieza. Es un archivo nuevo: los
  `encargos/<id>.json` que ya leen los scripts de `prototipo/` no se tocan, porque de ellos salen Piezas aprobadas.
- `prototipo/encargo.py comprobar [archivo…]`: dice «vale» o cada fallo con su sitio. Solo biblioteca estándar.
- Los Encargos de las cuatro Peticiones con ficha de entrega en git: `P-h7jkhy`, `P-afnkdj`, `P-ghffwg` y `P-rcq2hn`.

## El esquema, versión 1

Se escribe lo que **pide la Petición**, no lo que midió la entrega: esas medidas están en `<id>.entrega.json`. Cada pieza de `piezas` lleva todos estos
campos, salvo `lu_bajo_la_voz`, `huella_marcas` y `coherencia` (`GVMG-31.md`); uno desconocido o que falte es un fallo.

| Campo | Qué dice |
|---|---|
| `familia` | Una de las 30 del roadmap (`FAMILIES` en `prototipo/encargo.py`) |
| `uso` | `solo` o `bajo-voz`. Con `bajo-voz`, `lu_bajo_la_voz`: cuántos LU queda la música por debajo |
| `huella_marcas` | Opcional: la huella de las marcas que da el Origen. Si su borrador cambia, cambia ella (la mira GVMG-28) |
| `segundos`, `margen_s` | Duración pedida y cuánto puede desviarse; 0 es exacta |
| `final` | `cola` (se apaga sola), `corte` (en seco) o `bucle` (vuelve a empezar sin costura) |
| `volumen` | `lufs` y `tolerancia_lu`, o `lufs: null` si la Petición no fija volumen; y `pico_dbtp`, el máximo |
| `marcas` | Por nombre: `s`, `margen_s` y `pide`: `ataque` (ahí empieza un sonido que se oye), `cambio` (cambia la música, sin exigir un golpe) o `sigue` (sigue igual: no cambia ni sube). Con `ataque` puede llevar además `nota` (`GVMG-31.md`) |
| `silencios` | `desde_s`, `hasta_s` y `tipo`: `cero` (silencio digital entero) o `cola` (no empieza nada; lo anterior se apaga dentro) |
| `aceptado` | Excepciones de la persona, por medida (`lufs` o `lu_bajo_la_voz`): `valor` y `fuente` (`Q-n` o `D-n`). Los campos de coherencia y sus excepciones, en `GVMG-31.md` |

No se escribe porque vale para todos: WAV estéreo de 48 kHz y 24 bits, y ningún otro hueco fuera de `silencios`. Los umbrales de eso (qué es un
hueco, qué es un ataque) son del comprobador, no del Encargo.

Si el margen de una marca se mete en un silencio, manda el silencio: la ventana de la marca se recorta a lo que queda fuera. La excepción es una marca
justo donde empieza una `cola`: su golpe es el último y vale en toda su ventana. Lo aplica GVMG-28.

Tampoco se comprueba que la `Q-n` o `D-n` de `fuente` exista.

En `P-afnkdj`, los márgenes de `apoyo` de los cierres son criterio propio: el Origen dio el segundo (3,9 y 4,1), no cuánto podía moverse. El de la
entrada sí es suyo: el tramo de 1,65 a 2,4.

En `P-ghffwg`, el ±1 LU es la medida de `docs/ddd.md`; la Petición solo dice −14. La tolerancia de `lu_bajo_la_voz` la pone GVMG-28.

Fuera de la versión 1: umbrales por familia (GVMG-10), costura del bucle (GVMG-30), licencias (GVMG-32) y el motor o la petición al modelo, que son de la Ficha.

## Hecho cuando

- [x] Los cuatro Encargos pasan `encargo.py comprobar`, y sus duraciones, volúmenes y picos cuadran con los de su entrega.
- [x] Cada regla tiene un test que la rompe y comprueba el motivo.
- [x] Revisado (2026-12-26: 7 medias y 6 leves, todas arregladas).
- [x] En `version/0.2.0` con el CI en verde (PR #8, `c2cef0d`).
