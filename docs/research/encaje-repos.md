# Encaje con los repos hermanos (2026-12-22)

Hecho por un subagente leyendo archivos; no se cambió nada en otros repos. Los detalles de repos privados o sin publicar no se copian aquí.
Las propuestas no están aceptadas.

## Lo que el DDD no recoge
1. El cliente directo de la música de vídeo es `galivelop-video-generator`; `galivelop-social-manage` queda como cliente indirecto.
2. `gvsd deliver` exige un commit con los archivos (`galivelop-shared-dealer/docs/adr/0007*`): choca con dejar todo el audio fuera de git.
3. `prototipo/tomas.py` escribe la Ficha en la carpeta de trabajo, no junto a la Toma (invariante 2), y sin commit del motor ni hashes.
4. La medida de silencios ignora los últimos 4 s y no mira cortes al inicio.
5. Términos que chocan: «Pieza» significa otra cosa en gvsd; «Ficha», en gvoice.

## Reutilizable
- GPU: `tomas.py` usa `flock` sobre el mismo `gpu.lock` (compatible, sin escribir titular). `gvrun hold gpu` de `galivelop-runtime`; `gvrun` está instalado desde el 2026-12-23 (aviso `A-d92qvf`; antes no lo estaba) y `~/.local/bin/grun` está roto.
- Escucha A/B: `galivelop-voice-generator/gvoice/ui/js/compare-view.js` y `compare-model.js`; criterios sí/no en `gvoice/listening.py`.
- Medidas: `gvoice/checks.py` sirve de idea (solo WAV PCM16; aquí se generan 24 bits).
- Entregas: carpeta `entregas/<repo>/`, como `galivelop-image-generator`.
- Cola: `gvrun`, núcleo común de gimg y gvoice.

## Otros clientes posibles
- `World-Maker-Fantasy`: sonido de interfaz, dados, combate, ambiente y música (`docs/producto/roadmap-front.md`), origen sin decidir.
- `galivelop-voice-generator`: deja el audio generativo fuera hasta verificar su licencia (`docs/plan.md`).

## Alta en gvsd (sin ejecutar; este repo no está registrado)
1. `"gvsd": {"enabled": true}` en `.claude/gw.json`.
2. `gvsd repo add` desde el checkout (nombre corto `music-generator`).
3. `python3 .claude/gw/scripts/gvsd.py skills-install`.
4. `gvsd inbox --json`.

Flujo: el origen envía `gvsd send music-generator --type activo …`; la persona acepta; `gvsd deliver <id> --commit <sha> --piece clave=ruta` (o `--candidate`); el origen hace `gvsd fetch` y `close` o `return`.

## Propuestas, por orden
1. Generar la primera Toma contra la C3: el motor aún no ha producido audio.
2. Ficha junto a cada Toma, con hashes, commit del motor y licencia.
3. Actualizar el DDD: clientes y términos.
4. Entregar en `entregas/<repo>/` un MP3 320k y la Ficha; WAV y Tomas fuera de git.
5. Alta en gvsd.
6. `gvrun hold` ya; vendorizar `gvrun` cuando haya cola.
7. Encargo con esquema versionado: duración exacta, cola o bucle, colchón para cartela, nivel bajo voz, Motivo.
8. Escucha: página local mínima a partir de `compare-*.js`.
9. Pregunta 1 del DDD: música y efectos aquí, onomatopeyas habladas en gvoice, fauna CC0 donde está; antes, confirmar la licencia del audio generativo.
10. Después: Motivo como audio de partida y ambientes para juegos.
