<!-- galivelop-workflow v0.11.0 -->
# Bitácora (traspaso)

> Léela entera al empezar cualquier sesión. Lo que no está subido no existe: commit + push en cada punto estable,
> con esta bitácora actualizada en el mismo commit. El flujo nunca la sobrescribe una vez creada.

## Estado actual

| Campo | Valor |
|---|---|
| **Rama** | `claude/tras-GVMG-90`, desde `version/0.2.0`; vuelve a ella por PR |
| **Fase / tarea** | 0.2.0 «Comprobador»: GVMG-9, 28, 10, 30, 31, 32 y 33, hechas. Quedan GVMG-13, 7 y 82 |
| **Último punto estable** | 0.1.0 «Primeras Piezas» en `main` (PR #6, `255669d`, 2026-12-24) |
| **Siguiente paso** | Vídeo (`A-dcrmtp`): 1) Tarkor `P-nqezbg` antes del 8 de enero: pieza entera (`entera.py`) con visto de la persona y enviada con tiempos estimados (`A-c8qchg`); la Entrega espera la locución entera. `P-a3dayv` entregada (`viento-2`), sin cerrar por el Origen. `P-xdmjw5` entregada, sin cerrar por el Origen; tampoco `P-qazc24`. GVMG-83 (**2 de enero**): `marcha-B2`, falta locución, Encargo y sello. Luego GVMG-13 y 87 (Q-83, Q-84). **En curso GVMG-91** (`P-1qyg5z`, Gorhorn): tambores `latido` y `hoguera` en `agent/GVMG-91-tambores` (`1495e1d`, solo local, revisado); arreglos, viento, efectos y mezcla de 9 s en `agent/GVMG-91-ambiente`; falta revisar, fusionar y la Escucha (`escuchas/gorhorn/`). Después GVMG-92 (`P-nza5wd`, intro del faro, sin fecha). Sin decidir: GVMG-39. `P-ghffwg`, no rehacer sin su visto. `escuchas`, `trabajo` y `models`, en la SD. Avisos `A-qhzpb7`, `A-56zcr8`, `A-5aqvbv`, `A-mnc2sz` (la entrega final de vídeos es de `video-generator`). Presupuesto de compactaciones: 2 |
| **Check** | `node --check prototipo/lofi.mjs && node --check prototipo/muestras.mjs && node --check prototipo/synth.mjs`, `python3 -c "import ast,pathlib; ast.parse(pathlib.Path('prototipo/tomas.py').read_text())"`, `python3 prototipo/correr_tests.py`, `python3 .claude/gw/scripts/ci-local.py --validate`: verde |

## Para la próxima publicación

0.2.0: el comprobador, y los cuatro encargos con tarea (GVMG-83 a 86).

## Hecho (5 últimas)

1. 2026-12-29 — GVMG-87: `P-a3dayv` entregada: `viento-2` (solo viento, sin percusión), elegida por la persona. Para no mezclar temáticas, fuera de Tarkor no van sus tambores.
2. 2026-12-29 — GVMG-89: `P-xdmjw5` entregada (`roce-1`, `encaje-1`); el comprobador mide las piezas de menos de 0,4 s sin LUFS con el tramo de 50 ms.
3. 2026-12-29 — GVMG-89: revisión del bloque desde `caf5abc`, 3 medios arreglados: `efectos.py` rechaza carpetas ajenas y cambia la salida entera al final; la exención del sello va por huella, y los dos cierres nuevos de `P-afnkdj`, sellados.
4. 2026-12-28 — GVMG-5: cierres de marca (`P-afnkdj`) rehechos como continuación de la entrada, aprobados por la persona, «vale» en el comprobador y avisado el Origen (`A-kff4qj`).
5. 2026-12-28 — GVMG-86 y 88: `P-bmtc0n` (la candidata 1, que sustituye a la 2 elegida antes) y sus notas (`P-qazc24`), entregadas.

## Pendiente

Lo pendiente está en [`docs/records/pending.md`](records/pending.md); se añade y se quita allí.

## Comprobar el estado

- Últimos commits: `git fetch origin <rama> && git log --oneline -5 origin/<rama>`.
- El check: `node --check prototipo/lofi.mjs && node --check prototipo/muestras.mjs && node --check prototipo/synth.mjs`, `python3 -c "import ast,pathlib; ast.parse(pathlib.Path('prototipo/tomas.py').read_text())"`, `python3 prototipo/correr_tests.py`, `python3 .claude/gw/scripts/ci-local.py --validate`.
- Flujo bien montado: `python3 .claude/gw/scripts/doctor.py`.
- Sin `gvrun` en la máquina, vaciar `checkWrapper` en `.claude/gw.json`.
- Estado de la bitácora tal como lo recibe una sesión nueva: `python3 .claude/gw/scripts/recover.py --state`.
