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
| **Siguiente paso** | `P-ghffwg` (Tarkor): **elegida `muestra-9`**, las demás descartadas (Q-28 y Q-29); puerta abierta. Revisión de `prototipo/tribu.py` arreglada y fusionada (`5c3ff27`, CI en verde). **Primera toma de la pieza entera hecha** (70,4 s, -15,1 LUFS, -1,2 dBTP; `~/.local/share/galivelop-audio/escuchas/tarkor-pieza/`), con su código en `agent/GVMG-5-tarkor` (local, `c8dc30f`, en revisión). Toca, en este orden: arreglar lo que salga de esa revisión y fusionar con el check completo; entrega con `gvsd deliver` y la ficha `encargos/P-ghffwg.entrega.json` (la persona **aprobó `pieza-1`**, Q-30: no volver a renderizarla). Después, PR de la rama a `version/0.1.0`. Sin `gvrun` en la máquina, vaciar `checkWrapper` en `.claude/gw.json`. CPU pesada: `gvrun hold cpu --app gvmg -- <orden>`. Presupuesto de compactaciones: 2 |
| **Check** | `node --check prototipo/lofi.mjs && node --check prototipo/muestras.mjs && node --check prototipo/synth.mjs`, `python3 -c "import ast,pathlib; ast.parse(pathlib.Path('prototipo/tomas.py').read_text())"`, `python3 -m unittest discover -s prototipo`, `python3 .claude/gw/scripts/ci-local.py --validate`: verde |

## Para la próxima publicación

0.1.0: la primera Pieza y el roadmap por versiones.

## Hecho (5 últimas)

1. 2026-12-24 — GVMG-5: cierres de 6 s y 8 s del sonido de marca (`P-afnkdj`) sobre `entrada-1`; aprobados (Q-26).
2. 2026-12-23 — GVMG-5: revisión de bloque de `prototipo/`; arreglados los 2 hallazgos medios, los 3 leves en pendientes.
3. 2026-12-23 — GVMG-5: prueba de las escenas 5 a 7 del guion aprobado, en el estilo de la B, con y sin golpe; pasa las medidas, sin Escucha.
4. 2026-12-23 — GVMG-5: escena de prueba (escenas 8 a 10) por código, propuestas A y B, con y sin golpes; pasan las medidas, sin Escucha.
5. 2026-12-22 — GVMG-5: Tomas 2 y 3 (la 2 pasa las medidas, la 3 no) y las descartadas, aparte.

## Pendiente

Lo pendiente está en [`docs/records/pending.md`](records/pending.md); se añade y se quita allí.

## Comprobar el estado

- Últimos commits: `git fetch origin <rama> && git log --oneline -5 origin/<rama>`.
- El check: `node --check prototipo/lofi.mjs && node --check prototipo/muestras.mjs && node --check prototipo/synth.mjs`, `python3 -c "import ast,pathlib; ast.parse(pathlib.Path('prototipo/tomas.py').read_text())"`, `python3 -m unittest discover -s prototipo`, `python3 .claude/gw/scripts/ci-local.py --validate`.
- Flujo bien montado: `python3 .claude/gw/scripts/doctor.py`.
- Estado de la bitácora tal como lo recibe una sesión nueva: `python3 .claude/gw/scripts/recover.py --state`.
