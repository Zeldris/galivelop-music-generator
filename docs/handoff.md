<!-- galivelop-workflow v0.11.0 -->
# Bitácora (traspaso)

> Léela entera al empezar cualquier sesión. Lo que no está subido no existe: commit + push en cada punto estable,
> con esta bitácora actualizada en el mismo commit. El flujo nunca la sobrescribe una vez creada.

## Estado actual

| Campo | Valor |
|---|---|
| **Rama** | `docs/GVMG-83-peticiones`, desde `version/0.1.0` (`9ce1efd`); va a `version/0.2.0` |
| **Fase / tarea** | Tres Peticiones aceptadas por la persona y con tarea: GVMG-83, 84 y 85 |
| **Último punto estable** | 0.1.0 «Primeras Piezas» en `main` (PR #6, `255669d`, 2026-12-24) |
| **Siguiente paso** | GVMG-83 (`P-nqezbg`, 2 de enero): marcha de guerra; plan en «Marcha de guerra» de `docs/tasks/P-nqezbg.md`. La persona eligió 4 voces (`trabajo/gritos/elegidas/`), base de `P-2fqf5g` al generador de voces. Trozo de 15 s hecho (`prototipo/marcha.py`, en `escuchas/marcha/`), sin Escucha: que la persona lo oiga. Varias palabras, orcas y en castellano, ya pedidas en `P-2fqf5g` (hacia el 29). Luego GVMG-85 (A antes del 7; B, el 18) y GVMG-84. La 0.2.0 «Comprobador» sigue alrededor de ellas. Falta decidir qué Encargo lleva la familia lo-fi (GVMG-39). `P-ghffwg` (Tarkor) **entregada**, sin cerrar: no rehacer nada hasta que la persona diga si la toma sirve. `escuchas`, `trabajo` y `models` de `~/.local/share/galivelop-audio` pasan a `/run/media/deck/SD128/galivelop/galivelop-music-generator/`, con un enlace en la ruta antigua: sin la SD montada no se leen. CPU pesada: `gvrun hold cpu --app gvmg -- <orden>`. Presupuesto de compactaciones: 2 |
| **Check** | `node --check prototipo/lofi.mjs && node --check prototipo/muestras.mjs && node --check prototipo/synth.mjs`, `python3 -c "import ast,pathlib; ast.parse(pathlib.Path('prototipo/tomas.py').read_text())"`, `python3 prototipo/correr_tests.py`, `python3 .claude/gw/scripts/ci-local.py --validate`: verde |

## Para la próxima publicación

0.2.0: el comprobador, y los tres encargos con tarea (GVMG-83 a 85).

## Hecho (5 últimas)

1. 2026-12-24 — GVMG-29: retro de la 0.1.0 aplicada y 0.1.0 en `main` (PR #6), confirmado por la persona y con el CI en verde.
2. 2026-12-24 — Roadmap hasta la 1.0.0 aprobado (Q-32 a Q-50, D-12 a D-24); 5,2 GB de este repo, en la SD.
3. 2026-12-24 — GVMG-5: música de Tarkor (`P-ghffwg`): `pieza-1` aprobada (Q-30) y con su volumen aceptado (Q-31); código en `prototipo/tarkor.py`.
4. 2026-12-24 — GVMG-5: cierres de 6 s y 8 s del sonido de marca (`P-afnkdj`) sobre `entrada-1`; aprobados (Q-26).
5. 2026-12-23 — GVMG-5: revisión de bloque de `prototipo/`; arreglados los 2 hallazgos medios, los 3 leves en pendientes.

## Pendiente

Lo pendiente está en [`docs/records/pending.md`](records/pending.md); se añade y se quita allí.

## Comprobar el estado

- Últimos commits: `git fetch origin <rama> && git log --oneline -5 origin/<rama>`.
- El check: `node --check prototipo/lofi.mjs && node --check prototipo/muestras.mjs && node --check prototipo/synth.mjs`, `python3 -c "import ast,pathlib; ast.parse(pathlib.Path('prototipo/tomas.py').read_text())"`, `python3 prototipo/correr_tests.py`, `python3 .claude/gw/scripts/ci-local.py --validate`.
- Flujo bien montado: `python3 .claude/gw/scripts/doctor.py`.
- Sin `gvrun` en la máquina, vaciar `checkWrapper` en `.claude/gw.json`.
- Estado de la bitácora tal como lo recibe una sesión nueva: `python3 .claude/gw/scripts/recover.py --state`.
