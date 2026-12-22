<!-- galivelop-workflow v0.11.0 -->
# Bitácora (traspaso)

> Léela entera al empezar cualquier sesión. Lo que no está subido no existe: commit + push en cada punto estable,
> con esta bitácora actualizada en el mismo commit. El flujo nunca la sobrescribe una vez creada.

## Estado actual

| Campo | Valor |
|---|---|
| **Rama** | `docs/investigacion` (sale de `gw/init`, PR #1 sin fusionar) |
| **Fase / tarea** | `P-nqezbg`: música del vídeo de apertura (`docs/tasks/P-nqezbg.md`) |
| **Último punto estable** | Ficha reproducible (GVMG-2), con los 8 hallazgos de su revisión arreglados; roadmap por versiones en `docs/roadmap.md` (borrador), con el test en el check y en el CI |
| **Siguiente paso** | Arreglar lo que diga la revisión de `dbb08f2`; retro de la 0.0.0 presentada a la persona y fusión del PR #1; crear `version/0.1.0` desde `main` y PR de esta rama a ella; después, GVMG-4 |
| **Check** | `node --check prototipo/lofi.mjs && node --check prototipo/muestras.mjs && node --check prototipo/synth.mjs`, `python3 -c "import ast,pathlib; ast.parse(pathlib.Path('prototipo/tomas.py').read_text())"`, `python3 -m unittest discover -s prototipo`: verde |

## Para la próxima publicación

El workflow (PR de `gw/init`).

## Hecho (5 últimas)

1. 2026-12-22 — Instalado el workflow y creado el repo público.

## Pendiente

Lo pendiente está en [`docs/records/pending.md`](records/pending.md); se añade y se quita allí.

## Comprobar el estado

- Últimos commits: `git fetch origin <rama> && git log --oneline -5 origin/<rama>`.
- El check: `node --check prototipo/lofi.mjs && node --check prototipo/muestras.mjs && node --check prototipo/synth.mjs`, `python3 -c "import ast,pathlib; ast.parse(pathlib.Path('prototipo/tomas.py').read_text())"`, `python3 -m unittest discover -s prototipo`.
- Flujo bien montado: `python3 .claude/gw/scripts/doctor.py`.
- Estado de la bitácora tal como lo recibe una sesión nueva: `python3 .claude/gw/scripts/recover.py --state`.
