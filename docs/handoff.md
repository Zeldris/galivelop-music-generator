<!-- galivelop-workflow v0.11.0 -->
# Bitácora (traspaso)

> Léela entera al empezar cualquier sesión. Lo que no está subido no existe: commit + push en cada punto estable,
> con esta bitácora actualizada en el mismo commit. El flujo nunca la sobrescribe una vez creada.

## Estado actual

| Campo | Valor |
|---|---|
| **Rama** | `feat/GVMG-4-primera-toma` (sale de `version/0.1.0`) → PR → `version/0.1.0` |
| **Fase / tarea** | Versión 0.1.0 «Primera Pieza» (`docs/roadmap.md`): `P-nqezbg` (`docs/tasks/P-nqezbg.md`) |
| **Último punto estable** | 0.0.0 en `main` (PR #1, `e6bea2d`); Ficha reproducible y roadmap en `version/0.1.0` (PR #2, `71fa16c`) |
| **Siguiente paso** | `P-ghffwg`: el sonido ya vale (Escucha del 2026-12-23): el mejor, `sonido-4` (piano, arpa y contrabajo; `prototipo/sonido.py`). Falta la música: preparar (Q-16, aprobada) tres muestras de dirección sobre el vídeo a partir de obras de dominio público arregladas; la puerta sigue cerrada. Detalle: `docs/tasks/P-ghffwg.md`, última sección. Lo oyó con cascos y en la tele. Abierta: Q-14 (explicada otra vez el 2026-12-23, falta su respuesta). El check pide turno de CPU con `gvrun` (Q-12): en una máquina sin `gvrun`, vaciar `checkWrapper` en `.claude/gw.json`. Rama `agent/GVMG-5-flash`: funciona, sin revisar ni fusionar; no hace falta. Se fusionó desde un worktree: `git merge --ff-only origin/feat/GVMG-4-primera-toma` en la carpeta principal. CPU pesada: `gvrun hold cpu --app gvmg -- <orden>`. Presupuesto de compactaciones: 2 |
| **Check** | `node --check prototipo/lofi.mjs && node --check prototipo/muestras.mjs && node --check prototipo/synth.mjs`, `python3 -c "import ast,pathlib; ast.parse(pathlib.Path('prototipo/tomas.py').read_text())"`, `python3 -m unittest discover -s prototipo`, `python3 .claude/gw/scripts/ci-local.py --validate`: verde |

## Para la próxima publicación

0.1.0: la primera Pieza y el roadmap por versiones.

## Hecho (5 últimas)

1. 2026-12-23 — GVMG-5: revisión de bloque de `prototipo/`; arreglados los 2 hallazgos medios, los 3 leves en pendientes.
2. 2026-12-23 — GVMG-5: prueba de las escenas 5 a 7 del guion aprobado, en el estilo de la B, con y sin golpe; pasa las medidas, sin Escucha.
3. 2026-12-23 — GVMG-5: escena de prueba (escenas 8 a 10) por código, propuestas A y B, con y sin golpes; pasan las medidas, sin Escucha.
4. 2026-12-22 — GVMG-5: Tomas 2 y 3 (la 2 pasa las medidas, la 3 no) y las descartadas, aparte.
5. 2026-12-22 — GVMG-4: el Motor real genera en la GPU; Toma 1 en 4 min 34 s, descartada por acabar en 53,4 s.

## Pendiente

Lo pendiente está en [`docs/records/pending.md`](records/pending.md); se añade y se quita allí.

## Comprobar el estado

- Últimos commits: `git fetch origin <rama> && git log --oneline -5 origin/<rama>`.
- El check: `node --check prototipo/lofi.mjs && node --check prototipo/muestras.mjs && node --check prototipo/synth.mjs`, `python3 -c "import ast,pathlib; ast.parse(pathlib.Path('prototipo/tomas.py').read_text())"`, `python3 -m unittest discover -s prototipo`, `python3 .claude/gw/scripts/ci-local.py --validate`.
- Flujo bien montado: `python3 .claude/gw/scripts/doctor.py`.
- Estado de la bitácora tal como lo recibe una sesión nueva: `python3 .claude/gw/scripts/recover.py --state`.
