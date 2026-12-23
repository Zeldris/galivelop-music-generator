# P-ghffwg: música sin voz de las escenas 5 a 7 (70,4 s)

Petición de `galivelop-video-generator`, aceptada por la persona el 2026-12-23. Prioridad baja: antes va la música de presentación del canal.
Texto completo, con la tabla de marcas: `gvsd show P-ghffwg`.

## Qué se pide

El vals de la B (92 BPM, arpegio y caja de música), sin batería, golpes ni efectos. 70,4 s exactos, WAV estéreo 48 kHz, -14 LUFS y pico de -1 dBTP o
menos, con ficha JSON y las marcas usadas. Silencios solo de 42,4 a 44,8 y de 58,8 a 59,9; las marcas pueden moverse hasta 0,3 s.
Preguntan si se puede generar desde un JSON con duración, marcas y silencios.

## Cómo se hace (Q-9, 2026-12-23)

La persona aprueba el rol de compositor y productor en pequeño: un plan musical en JSON (plantilla en `docs/research/compositor-productor.md`) con su
comprobador, estrenado aquí. La skill del rol, después de una Escucha que lo confirme.

## Pasos

1. [ ] Plan musical en JSON, `encargos/P-ghffwg.plan.json`, y su comprobador (`prototipo/plan.mjs`), con un test por regla.
2. [ ] Música desde ese plan, partiendo de `prototipo/prueba2.mjs`, con las comprobaciones del audio (duración, silencios, huecos, cola, medidas).
3. [ ] Escucha de la persona.
4. [ ] Entrega por `gvsd deliver`.

## Escucha (2026-12-23): rechazada

La persona: suena a niño que está aprendiendo a tocar. El fallo está en lo elegido (instrumentos y cómo se combinan), no en la ejecución, y en no
haber definido antes qué música pide el vídeo. No se entrega. El plan y sus comprobadores miden tiempos, silencios y nivel, no si es buena música.
