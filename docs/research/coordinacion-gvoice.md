# Coordinación con gvoice (2026-12-22)

Hecho por un subagente leyendo `galivelop-voice-generator` (0.3.0, sin ejecutar nada). Avisado por gvsd: `A-xv44en`. Propuestas sin aceptar.

## A copiar (`gvoice/`)
- `orders.py`, `queue.py`, `worker.py` y `gvrun`: clave idempotente, tomas, elegida con deshacer, cola persistente. No escribir otra cola.
- `limits.py`, `machine_profiles/steam-deck.json`: 4096 MB para empezar, aborta bajo 1536 MB, tope de 900 s.
- Ficha de toma, `sampling.py`, `replay.py`: semilla, parámetros efectivos, modelo, commit, dispositivo, `sha256`. La misma semilla difiere entre CPU y Vulkan.
- `checks.py` (avisa) separado de `verifier.py` (bloquea, `--force` con motivo); criterios de escucha en `sheet.py` y `listening.py`.
- `outputs.py` (escritura atómica), `schemas/`, `ui/js/compare-model.js` (A/B).

## Arreglar en `prototipo/tomas.py` antes de la primera Toma
- La Ficha queda en la carpeta de trabajo, no junto al audio; las descartadas van a la salida (invariantes 2 y 3).
- Sin commit del motor, hash de modelos, dispositivo, `sha256` ni `lm_seed`.
- «Ya existe» mira solo el nombre, aunque cambie la petición.
- Candado: ruta fija (ignora `GALIVELOP_STATE_HOME`), sin titular ni vigilancia de memoria. Si muere el script, el contenedor podría seguir sin candado (inferido).

## Coordinación propuesta
| Punto | Propuesta |
|---|---|
| GPU | Mismo `gpu.lock`; `gvrun hold gpu --app gvmg`. Probar que podman respeta el candado |
| Efectos | No hablado aquí; onomatopeyas con voz en gvoice. Hoy `sound`/F7 es de gvoice: lo decide la persona |
| D5 | gvoice limita D5 a voz y fauna o remite aquí |
| Cadena de efectos | Reutilizar `schemas/effect-chain.schema.json`; aquí 24 bits, gvoice saca 16 |
| Volumen | Voz −16 LUFS / −1,5 dBTP, música −14 / −1: tabla común |
| Ducking | Lo hace quien monta; la Ficha sugiere nivel bajo voz |
| Licencias | Ficha común: origen, licencia, URL, hash |
| Escucha | Copiar la UI de gvoice y añadir referencia a batir e igualado de volumen |

## Ideas para gvoice
LUFS y pico real como aviso; licencia por modelo; biblioteca consultable antes de generar; puntuar tomas para ordenar.
