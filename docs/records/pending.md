# Pendiente

Lo que queda abierto; la bitácora solo apunta aquí. Se añade y se quita en este archivo.

## Pendiente

- DDD: licencia del modelo de efectos sin confirmar (D-4).
- Imagen de podman: el `Containerfile` parte de `archlinux:latest`, así que no se puede rehacer igual. Guardar un `podman save` o la lista de paquetes (GVMG-24).
- Lista de nombres privados (`.claude/gw.local.json`, no se sube): creada el 2026-12-22 solo con el usuario del correo; si hay más nombres (clientes, personas, proyectos), los pone la persona.
- `prototipo/tomas.py`: con SIGTERM o al cerrar la terminal no se quita el contenedor; solo lo corta `--timeout` (1500 s).
- `prototipo/tomas.py`: podman y el Motor solo se prueban con un doble; el CI no tiene GPU ni modelos. La primera Toma (GVMG-4) salió bien con el Motor real; falta decidir cómo dejar una prueba de humo.
- `prototipo/tomas.py`: una Toma ya hecha se salta aunque hayan cambiado los modelos, el Motor o la imagen (solo se compara la petición).
- `prototipo/tomas.py`: un corte entre las sustituciones finales deja audio sin Ficha; la siguiente pasada lo rehace, y en ese estado un encargo cambiado no para.
- CI: `Install` (`apt-get` de `ffmpeg`) se quedó parado casi 10 minutos el 2026-12-22 en el PR #2; repetido, pasó. Si vuelve a pasar, plazo y reintentos en `ciInstall`.
- Flujo (para Galivelop-workflow): `agent-signatures.py` lee la ruta de `--body-file` con el `;` pegado y rechaza la orden; mientras, `gh pr create` va sin nada detrás.
- `prototipo/lofi.mjs`: ningún test lo ejecuta tras mover sus instrumentos a `instrumentos.mjs`.
- `.claude/gw.json`: el patrón `related` de `.mjs` solo lanza `node --check` de `lofi`, `muestras` y `synth`; faltan `prueba`, `prueba2` e `instrumentos`.
- `prototipo/prueba.mjs`: en la Ficha de las pruebas, el `.strip()` de `tomas.output()` come el espacio inicial de la primera línea de `git status --porcelain`.
- GVMG-5: en las versiones para voz, sin melodía continua ni el realce de 2,4 kHz de `finishBase`, y con un recorte ancho de 2-4 dB entre 1 y 5 kHz (comprometido con voice-generator en `P-b6ap4x`, 2026-12-23).
- `prototipo/tomas.py`: el masterizado no llega a -14 LUFS con material percutivo o de cuerda pulsada y descarta Tomas solo por volumen (las 3 de la muestra E de `P-ghffwg` y 2 de la A, 2026-12-23).
- `prototipo/tomas.py`: el Motor entrega cerca de 1 s menos de lo pedido (42,4 s daba 41,2); las muestras piden 45 s y se recortan.
