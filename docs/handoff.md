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
| **Siguiente paso** | GVMG-85 (`P-b9n7r3`; A antes del 7 de enero, B el 18): rechazadas las tres de madera por agudas (Q-66); elegida `A-5` (Q-67), en `escuchas/base-A-piano/`; revisión hecha, sus arreglos a medias (paso 2 de la ficha); regenerar en `base-A-piano-2/`, que la persona la oiga y entregar solo A-5. GVMG-83 (`P-nqezbg`, 2 de enero): elegida `marcha-B2`; faltan cinco palabras de `P-2fqf5g` (hacia el 29) y la locución, pasos 5 y 6 de su ficha. Luego GVMG-84. Sin decidir: Encargo de la familia lo-fi (GVMG-39). `P-ghffwg` **entregada**: no rehacer hasta que la persona diga si sirve. `escuchas`, `trabajo` y `models` están en la SD (`/run/media/deck/SD128/galivelop/galivelop-music-generator/`): sin montarla no se leen. CPU pesada: `gvrun hold cpu --app gvmg -- <orden>`. Presupuesto de compactaciones: 2 |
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
