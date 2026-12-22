<!-- galivelop-workflow v0.11.0 -->
# Bitácora (traspaso)

> Léela entera al empezar cualquier sesión. Lo que no está subido no existe: commit + push en cada punto estable,
> con esta bitácora actualizada en el mismo commit. El flujo nunca la sobrescribe una vez creada.

## Estado actual

| Campo | Valor |
|---|---|
| **Rama** | `docs/investigacion` (sale de `gw/init`, PR #1 sin fusionar) |
| **Fase / tarea** | Instalación de Galivelop-workflow v0.11.0; después, revisión del DDD |
| **Último punto estable** | Investigación en `docs/research/` (mejoras, encaje, gvoice); gvsd activo; avisos `A-xv44en` (gvoice) y `A-kpvxcz` (WMF) |
| **Siguiente paso** | La persona acepta o rechaza `P-nqezbg` (música del vídeo de apertura) y decide qué entra en `docs/ddd.md`; después, Ficha reproducible en `prototipo/tomas.py` antes de la primera Toma |
| **Check** | `node --check prototipo/lofi.mjs && node --check prototipo/muestras.mjs && node --check prototipo/synth.mjs`, `python3 -c "import ast,pathlib; ast.parse(pathlib.Path('prototipo/tomas.py').read_text())"`: verde (solo sintaxis; no hay tests) |

## Para la próxima publicación

El workflow (PR de `gw/init`).

## Hecho (5 últimas)

1. 2026-12-22 — Instalado el workflow y creado el repo público.

## Pendiente

Lo pendiente está en [`docs/records/pending.md`](records/pending.md); se añade y se quita allí.

## Comprobar el estado

- Últimos commits: `git fetch origin <rama> && git log --oneline -5 origin/<rama>`.
- El check: `node --check prototipo/lofi.mjs && node --check prototipo/muestras.mjs && node --check prototipo/synth.mjs`, `python3 -c "import ast,pathlib; ast.parse(pathlib.Path('prototipo/tomas.py').read_text())"`.
- Flujo bien montado: `python3 .claude/gw/scripts/doctor.py`.
- Estado de la bitácora tal como lo recibe una sesión nueva: `python3 .claude/gw/scripts/recover.py --state`.
