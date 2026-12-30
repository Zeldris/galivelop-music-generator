<!-- galivelop-workflow v0.11.0 -->
# gw-opt-tokens — notas del proyecto

Las lee la skill `gw-opt-tokens` antes de proponer nada, y se actualizan cuando la persona aprueba un cambio. El flujo
las crea una vez; desde entonces son del proyecto.

## Herramientas que ya ahorran

<!-- Una línea cada una, con cómo se corre. -->
- `python3 .claude/gw/scripts/recover.py --state` y `--search "<texto>"`: recuperar lo que se llevó una
  compactación.
- `gw-orchestrate-dealer`: el trabajo de más de un paso, repartido a subagentes de contexto limpio.
- Leer otros repos: con `gw-worker` o `Explore`, no con `general-purpose` (arranque medido el 2026-12-22: 7,6k tokens frente a 26k).

## Costes conocidos

<!-- Lo que se ha visto que cuesta mucho en este proyecto (archivos grandes leídos enteros, salidas largas...). -->
- Los scripts de `prototipo/`, leídos enteros en la sesión principal: `sonido.py` 13 veces (25k tokens), `marca.py` 15 (22k), `voz.py` 12 (18k) en la
  0.1.0. Se busca la función con `grep -n "def "` y se lee ese tramo, o los lee un `gw-worker`.

- `docs/handoff.md`, `P-nqezbg.md` y `roadmap.md` son lo que más arrastró en la 0.2.0 (1,6, 1,3 y 1,0 M de tokens): el estado se lee con
  `recover.py --state` y una fila con `roadmap.py show <id>`, no el archivo.

## Ajustes en vigor

- Ventana de compactación automática: `CLAUDE_CODE_AUTO_COMPACT_WINDOW` en `.claude/settings.json`.

## Referencias medidas

<!-- Cifras medidas con las que comparar: fecha, sesión, contexto medio, llamadas, total. -->
- 0.1.0 (2026-12-22 a 2026-12-24), 13 sesiones: sesión principal, 857 llamadas, 113k de contexto medio, 96,8 M de entrada y 20 compactaciones;
  subagentes, unos 74 M más.
- 0.2.0 (2026-12-24 a 2026-12-30), 33 sesiones: sesión principal, 1.687 llamadas, 115k de contexto medio, 193,6 M de entrada y 33 compactaciones;
  subagentes, 169 M más (revisiones, 62 M).
