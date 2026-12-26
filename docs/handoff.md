<!-- galivelop-workflow v0.11.0 -->
# Bitácora (traspaso)

> Léela entera al empezar cualquier sesión. Lo que no está subido no existe: commit + push en cada punto estable,
> con esta bitácora actualizada en el mismo commit. El flujo nunca la sobrescribe una vez creada.

## Estado actual

| Campo | Valor |
|---|---|
| **Rama** | `feat/GVMG-28-comprobador`, desde `version/0.2.0` (`c2cef0d`); vuelve a ella por PR |
| **Fase / tarea** | 0.2.0 «Comprobador»: GVMG-28, el comprobador único del audio terminado; los tres pasos de su ficha (`docs/tasks/GVMG-28.md`), hechos y unidos, con los hallazgos de las dos revisiones de rama arreglados; las siete piezas entregadas dan «vale». Falta lo del siguiente paso |
| **Último punto estable** | 0.1.0 «Primeras Piezas» en `main` (PR #6, `255669d`, 2026-12-24) |
| **Siguiente paso** | GVMG-28, en este orden: (1) ver en verde el check entero sobre la fusión (`bash .claude/gw/scripts/check.sh`; estaba corriendo al cerrar) y, si queda, quitar el worktree y la rama `agent/GVMG-28-montaje`, ya fusionada; (2) `silence_problems` de `comprobador.py`: una música cortada en seco donde empieza una `cola` intermedia da «vale»; aplicarle lo del corte de `ending_problems` (los 0,1 s de antes de callar, por debajo de L − 20), con su test y midiendo las dos colas de `P-ghffwg`; (3) una revisión del conjunto en limpio (`c2cef0d...feat/GVMG-28-comprobador`); (4) `test_montaje_voz.py` tarda 80-87 s con carga 15: medirlo con la máquina libre; (5) PR a `version/0.2.0` y fila `hecho` en `docs/roadmap.md`. **Espera a la persona:** GVMG-83 (`P-nqezbg`, 2 de enero), la Escucha de las cinco palabras en el repo de voces; falta también la locución (pasos 5 y 6 de su ficha). Sin decidir: Encargo de lo-fi (GVMG-39). No rehacer `P-ghffwg` hasta que la persona diga si sirve. `escuchas`, `trabajo` y `models`, en la SD (`/run/media/deck/SD128/galivelop/galivelop-music-generator/`). CPU pesada: `gvrun hold cpu --app gvmg -- <orden>` (nunca delante de `check.sh`: se bloquea). Aviso `A-qhzpb7`: Fable, permitido en trabajo creativo. Presupuesto de compactaciones: 2 |
| **Check** | `node --check prototipo/lofi.mjs && node --check prototipo/muestras.mjs && node --check prototipo/synth.mjs`, `python3 -c "import ast,pathlib; ast.parse(pathlib.Path('prototipo/tomas.py').read_text())"`, `python3 prototipo/correr_tests.py`, `python3 .claude/gw/scripts/ci-local.py --validate`: verde |

## Para la próxima publicación

0.2.0: el comprobador, y los tres encargos con tarea (GVMG-83 a 85).

## Hecho (5 últimas)

1. 2026-12-26 — GVMG-9: el Encargo, con esquema versionado (`prototipo/encargo.py`), y los de cuatro Peticiones; revisado.
2. 2026-12-26 — GVMG-85: dos bases para clips (`P-b9n7r3`), `A-5` y `B-1-chelo`, elegidas por la persona, revisadas y entregadas.
3. 2026-12-25 — GVMG-84: música del taller (`P-rcq2hn`), `taller-1-piano`, elegida por la persona (Q-74), revisada y entregada.
4. 2026-12-24 — GVMG-29: retro de la 0.1.0 aplicada y 0.1.0 en `main` (PR #6), confirmado por la persona y con el CI en verde.
5. 2026-12-24 — Roadmap hasta la 1.0.0 aprobado (Q-32 a Q-50, D-12 a D-24); 5,2 GB de este repo, en la SD.

## Pendiente

Lo pendiente está en [`docs/records/pending.md`](records/pending.md); se añade y se quita allí.

## Comprobar el estado

- Últimos commits: `git fetch origin <rama> && git log --oneline -5 origin/<rama>`.
- El check: `node --check prototipo/lofi.mjs && node --check prototipo/muestras.mjs && node --check prototipo/synth.mjs`, `python3 -c "import ast,pathlib; ast.parse(pathlib.Path('prototipo/tomas.py').read_text())"`, `python3 prototipo/correr_tests.py`, `python3 .claude/gw/scripts/ci-local.py --validate`.
- Flujo bien montado: `python3 .claude/gw/scripts/doctor.py`.
- Sin `gvrun` en la máquina, vaciar `checkWrapper` en `.claude/gw.json`.
- Estado de la bitácora tal como lo recibe una sesión nueva: `python3 .claude/gw/scripts/recover.py --state`.
