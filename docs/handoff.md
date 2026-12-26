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
| **Siguiente paso** | GVMG-84 (`P-rcq2hn`) y GVMG-85 (`P-b9n7r3`) **entregadas**: no rehacer. Aviso `A-qhzpb7`: según él, la persona permite Fable en trabajo creativo si hace falta. GVMG-83 (`P-nqezbg`, 2 de enero): elegida `marcha-B2`; las cinco palabras de `P-2fqf5g` están generadas (60 tomas) y esperan la Escucha de la persona en el repo de voces; falta también la locución (pasos 5 y 6 de su ficha). Mientras: esta rama, por PR a `version/0.2.0`, y luego GVMG-9 en una rama nueva. Sin decidir: Encargo de la familia lo-fi (GVMG-39). `P-ghffwg` **entregada**: no rehacer hasta que la persona diga si sirve. `escuchas`, `trabajo` y `models`, en la SD (`/run/media/deck/SD128/galivelop/galivelop-music-generator/`). CPU pesada: `gvrun hold cpu --app gvmg -- <orden>` (nunca delante de `check.sh`, que ya lo pide: se bloquea). Presupuesto de compactaciones: 2 |
| **Check** | `node --check prototipo/lofi.mjs && node --check prototipo/muestras.mjs && node --check prototipo/synth.mjs`, `python3 -c "import ast,pathlib; ast.parse(pathlib.Path('prototipo/tomas.py').read_text())"`, `python3 prototipo/correr_tests.py`, `python3 .claude/gw/scripts/ci-local.py --validate`: verde |

## Para la próxima publicación

0.2.0: el comprobador, y los tres encargos con tarea (GVMG-83 a 85).

## Hecho (5 últimas)

1. 2026-12-26 — GVMG-85: dos bases para clips (`P-b9n7r3`), `A-5` y `B-1-chelo`, elegidas por la persona, revisadas y entregadas.
2. 2026-12-25 — GVMG-84: música del taller (`P-rcq2hn`), `taller-1-piano`, elegida por la persona (Q-74), revisada y entregada.
3. 2026-12-24 — GVMG-29: retro de la 0.1.0 aplicada y 0.1.0 en `main` (PR #6), confirmado por la persona y con el CI en verde.
4. 2026-12-24 — Roadmap hasta la 1.0.0 aprobado (Q-32 a Q-50, D-12 a D-24); 5,2 GB de este repo, en la SD.
5. 2026-12-24 — GVMG-5: música de Tarkor (`P-ghffwg`): `pieza-1` aprobada (Q-30) y con su volumen aceptado (Q-31); código en `prototipo/tarkor.py`.

## Pendiente

Lo pendiente está en [`docs/records/pending.md`](records/pending.md); se añade y se quita allí.

## Comprobar el estado

- Últimos commits: `git fetch origin <rama> && git log --oneline -5 origin/<rama>`.
- El check: `node --check prototipo/lofi.mjs && node --check prototipo/muestras.mjs && node --check prototipo/synth.mjs`, `python3 -c "import ast,pathlib; ast.parse(pathlib.Path('prototipo/tomas.py').read_text())"`, `python3 prototipo/correr_tests.py`, `python3 .claude/gw/scripts/ci-local.py --validate`.
- Flujo bien montado: `python3 .claude/gw/scripts/doctor.py`.
- Sin `gvrun` en la máquina, vaciar `checkWrapper` en `.claude/gw.json`.
- Estado de la bitácora tal como lo recibe una sesión nueva: `python3 .claude/gw/scripts/recover.py --state`.
