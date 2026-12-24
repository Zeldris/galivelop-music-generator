# Retro de la 0.0.0: instalación del flujo (PR #1)

**Estado:** aprobada por la persona el 2026-12-22 y aplicada (P1, P2, P4).

P3 aprobada: la lista espera los nombres, que pone la persona.

Medido con `measure.py` (sesión de instalación, 2026-12-22): 40 llamadas de la sesión principal, 110k de contexto medio, techo de 167k, sin
compactaciones; con los 5 subagentes, 6,7 M de tokens de entrada. Sin desviaciones apuntadas.

## Propuestas de este repo

1. **P1. Validar el CI en el check:** añadir `python3 .claude/gw/scripts/ci-local.py --validate` a `check`. Hoy un workflow roto solo se ve cuando
   GitHub lo ejecuta. Riesgo: ninguno; unos segundos por check.
2. **P2. `relatedTests` para `prototipo/`:** al subir una rama se corren solo los tests de lo que cambia. Hoy cada subida corre el check entero,
   también si solo cambia documentación. Riesgo: ninguno, el CI lo corre entero.
3. **P3. Lista de nombres privados:** crear `.claude/gw.local.json` (no se sube). El repo es público y, sin ella, un push directo a `main` se para.
   Los nombres los pone la persona.
4. **P4. Lecturas con `gw-worker`:** tres subagentes `general-purpose` arrancaron con unos 26k tokens cada uno; el `gw-worker`, con 7,6k. Para leer
   otros repos se usa `gw-worker` o `Explore`; se apunta en `.claude/gw/gw-opt-tokens.md`. Riesgo: ninguno si no hace falta la web.

Ya aplicado por decisión de la persona: los tests en el check (GVMG-3).

## For Galivelop-workflow

- El aviso de `session-start` que pide un `/clear` sale también justo después de un `/clear`, con el peso de la conversación anterior.
- `doctor` pide renombrar `gvsd-inbox` y `gvsd-send`, que instala el propio flujo con `gvsd.py skills-install`.
- Los ganchos exigen la revisión solo en la rama protegida: en un PR hacia `version/*` no la comprueba nadie más que el agente.
