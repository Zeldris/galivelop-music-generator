<!-- galivelop-workflow v0.11.0 -->
# Bitácora (traspaso)

> Léela entera al empezar cualquier sesión. Lo que no está subido no existe: commit + push en cada punto estable,
> con esta bitácora actualizada en el mismo commit. El flujo nunca la sobrescribe una vez creada.

## Estado actual

| Campo | Valor |
|---|---|
| **Rama** | `feat/GVMG-4-primera-toma` → PR #3 → `version/0.1.0`. La siguiente tarea va en una rama nueva, `docs/roadmap-1.0`, desde `origin/version/0.1.0` con el PR #3 ya fusionado |
| **Fase / tarea** | Sesión de diseño del roadmap de la 0.0.0 a la 1.0.0 (`docs/tasks/roadmap-1.0.md`) |
| **Último punto estable** | 0.0.0 en `main` (PR #1, `e6bea2d`); Ficha reproducible y roadmap en `version/0.1.0` (PR #2, `71fa16c`) |
| **Siguiente paso** | Comprobar que el PR #3 está fusionado (`gh pr view 3`); si no, fusionarlo con el CI en verde. Después, en **Opus con esfuerzo alto**, la sesión de diseño del **roadmap** que pidió la persona: `docs/tasks/roadmap-1.0.md`, con la skill `grilling`. `P-ghffwg` (Tarkor) está **entregada** (`ecbe425`); el vídeo va a cambiar y la persona dirá si la toma sirve: no rehacer nada hasta entonces. Sin `gvrun` en la máquina, vaciar `checkWrapper` en `.claude/gw.json`. CPU pesada: `gvrun hold cpu --app gvmg -- <orden>`. Presupuesto de compactaciones: 2 |
| **Check** | `node --check prototipo/lofi.mjs && node --check prototipo/muestras.mjs && node --check prototipo/synth.mjs`, `python3 -c "import ast,pathlib; ast.parse(pathlib.Path('prototipo/tomas.py').read_text())"`, `python3 -m unittest discover -s prototipo`, `python3 .claude/gw/scripts/ci-local.py --validate`: verde |

## Para la próxima publicación

0.1.0: la primera Pieza y el roadmap por versiones.

## Hecho (5 últimas)

1. 2026-12-24 — GVMG-5: música de Tarkor (`P-ghffwg`): `pieza-1` aprobada (Q-30) y con su volumen aceptado (Q-31); código en `prototipo/tarkor.py`.
2. 2026-12-24 — GVMG-5: cierres de 6 s y 8 s del sonido de marca (`P-afnkdj`) sobre `entrada-1`; aprobados (Q-26).
3. 2026-12-23 — GVMG-5: revisión de bloque de `prototipo/`; arreglados los 2 hallazgos medios, los 3 leves en pendientes.
4. 2026-12-23 — GVMG-5: prueba de las escenas 5 a 7 del guion aprobado, en el estilo de la B, con y sin golpe; pasa las medidas, sin Escucha.
5. 2026-12-23 — GVMG-5: escena de prueba (escenas 8 a 10) por código, propuestas A y B, con y sin golpes; pasan las medidas, sin Escucha.

## Pendiente

Lo pendiente está en [`docs/records/pending.md`](records/pending.md); se añade y se quita allí.

## Comprobar el estado

- Últimos commits: `git fetch origin <rama> && git log --oneline -5 origin/<rama>`.
- El check: `node --check prototipo/lofi.mjs && node --check prototipo/muestras.mjs && node --check prototipo/synth.mjs`, `python3 -c "import ast,pathlib; ast.parse(pathlib.Path('prototipo/tomas.py').read_text())"`, `python3 -m unittest discover -s prototipo`, `python3 .claude/gw/scripts/ci-local.py --validate`.
- Flujo bien montado: `python3 .claude/gw/scripts/doctor.py`.
- Estado de la bitácora tal como lo recibe una sesión nueva: `python3 .claude/gw/scripts/recover.py --state`.
