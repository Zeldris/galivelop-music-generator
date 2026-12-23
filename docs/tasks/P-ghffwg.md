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

## Dirección musical (en curso, 2026-12-23)

La persona pide investigar en serio cómo decidir qué componer, mirar qué caminos tienen ya los repos de vídeo, `social-manage` y voces, y que las mejoras
vivan de forma determinista sin limitar.

- **El vídeo montado** (visto en fotogramas; no se había mirado antes de componer):
  `galivelop-video-generator/content/proyectos/tarkor/2026-12-23/02-simetria-prueba-5-7/media/video.mp4`, 70,4 s. Madera oscura, oro viejo, balanza
  medieval, un pequeño misterio y humor seco. La caja de música y el vals no pegaban. Elegir la B frente a la A no era aprobar un estilo.
- **Cuatro investigaciones en marcha** (subagentes): dirección, oficio, medios y repos hermanos. Salida en
  `/tmp/claude-1000/s/203443841934/scratchpad/inv-{direccion,oficio,medios,repos}.md`; se resumen en `docs/research/`. Si se han perdido, se repiten.
- **Idea contada a la persona, sin decidir:** obligar en el proceso, no en el gusto. Un script bloquea la pieza entera sin una dirección elegida por la
  persona entre varias muestras distintas; otro avisa y deja seguir con un motivo; un registro de Escuchas guarda lo elegido y lo rechazado, por caso.
  Género, instrumentos y medio quedan libres, siempre hay una opción fuera de lo conocido y cada regla dice de qué Escucha salió.
- **Después:** propuesta a la persona, muestras cortas sobre este vídeo y su elección.
- **Rama `agent/GVMG-5-plan-musical`** (`50e0812`, en local, revisada y con sus 3 hallazgos arreglados): plan en JSON, comprobadores y el vals rechazado.
  Sin fusionar hasta saber qué parte sirve. Leves sin arreglar: el fundido de 1,2 s de `prueba.mjs` hace casi inútil el control de la cola;
  `capture_output` oculta el error del comprobador; falta el aviso de compases de melodía iguales seguidos.
