<!-- galivelop-workflow v0.11.0 -->
# Bitácora (traspaso)

> Léela entera al empezar cualquier sesión. Lo que no está subido no existe: commit + push en cada punto estable,
> con esta bitácora actualizada en el mismo commit. El flujo nunca la sobrescribe una vez creada.

## Estado actual

| Campo | Valor |
|---|---|
| **Rama** | `feat/GVMG-32-procedencia`, desde `version/0.2.0` (`cf9943f`); vuelve a ella por PR |
| **Fase / tarea** | 0.2.0 «Comprobador»: GVMG-9, GVMG-28, GVMG-10, GVMG-30 y GVMG-31, hechas y en `version/0.2.0`. En curso, GVMG-32 (procedencia y créditos): ficha, catálogo y código escritos; revisión del 2026-12-27 con 10 hallazgos (uno grave): 7 se arreglan en `agent/GVMG-32-procedencia` y 3 leves van a pendientes. Después, GVMG-33, 13, 7 y 82 |
| **Último punto estable** | 0.1.0 «Primeras Piezas» en `main` (PR #6, `255669d`, 2026-12-24) |
| **Siguiente paso** | GVMG-32: revisar los arreglos de `agent/GVMG-32-procedencia` (solo su diff desde `edbce34`), fusionarla y abrir el PR a `version/0.2.0`. Aceptada `P-bmtc0n` (Q-83; GVMG-86, antes del 18 de enero, después de Tarkor), sin ficha. Aceptadas el 2026-12-27 `P-a3dayv` (Q-84; GVMG-87, después de Tarkor, a la vez que GVMG-86) y `P-qazc24` (GVMG-88: las notas de las tres músicas, con GVMG-86), sin ficha; también `P-xdmjw5` (GVMG-89: los dos efectos de cartón, con GVMG-86). Aviso `A-56zcr8`: los ejecutables van en `~/Desktop/galivelop-apps/`; este repo no tiene aplicación, vale si la hay. **Espera a la persona:** GVMG-83 (`P-nqezbg`, 2 de enero), la Escucha de las cinco palabras en el repo de voces; falta también la locución (pasos 5 y 6 de su ficha). Sin decidir: Encargo de lo-fi (GVMG-39). No rehacer `P-ghffwg` hasta que la persona diga si sirve. `escuchas`, `trabajo` y `models`, en la SD (`/run/media/deck/SD128/galivelop/galivelop-music-generator/`). CPU pesada: `gvrun hold cpu --app gvmg -- <orden>` (no delante de `check.sh`). Aviso `A-qhzpb7`: Fable, permitido en trabajo creativo. Presupuesto de compactaciones: 2 |
| **Check** | `node --check prototipo/lofi.mjs && node --check prototipo/muestras.mjs && node --check prototipo/synth.mjs`, `python3 -c "import ast,pathlib; ast.parse(pathlib.Path('prototipo/tomas.py').read_text())"`, `python3 prototipo/correr_tests.py`, `python3 .claude/gw/scripts/ci-local.py --validate`: verde |

## Para la próxima publicación

0.2.0: el comprobador, y los cuatro encargos con tarea (GVMG-83 a 86).

## Hecho (5 últimas)

1. 2026-12-27 — GVMG-31: coherencia (`prototipo/coherencia.py` y `pulso.py`): tonalidad, tempo, Motivo, nota en la marca, repetición y sitio para la voz; revisada por bloques y al cierre, con las siete piezas en «vale».
2. 2026-12-26 — GVMG-30: defectos de sonido (`prototipo/defectos.py`), también en la mezcla con la voz; dos revisiones, 12 hallazgos arreglados; las siete entregadas, «vale».
3. 2026-12-26 — GVMG-10: umbrales por familia (`prototipo/familias.json`) y la Puntuación aparte (`prototipo/puntuacion.py`), que solo ordena; revisado, con las siete piezas en «vale» y las mismas medidas.
4. 2026-12-26 — GVMG-28: el comprobador único del audio terminado (`prototipo/comprobador.py` y `montaje.py`), revisado; las siete piezas entregadas, «vale».
5. 2026-12-26 — GVMG-9: el Encargo, con esquema versionado (`prototipo/encargo.py`), y los de cuatro Peticiones; revisado.

## Pendiente

Lo pendiente está en [`docs/records/pending.md`](records/pending.md); se añade y se quita allí.

## Comprobar el estado

- Últimos commits: `git fetch origin <rama> && git log --oneline -5 origin/<rama>`.
- El check: `node --check prototipo/lofi.mjs && node --check prototipo/muestras.mjs && node --check prototipo/synth.mjs`, `python3 -c "import ast,pathlib; ast.parse(pathlib.Path('prototipo/tomas.py').read_text())"`, `python3 prototipo/correr_tests.py`, `python3 .claude/gw/scripts/ci-local.py --validate`.
- Flujo bien montado: `python3 .claude/gw/scripts/doctor.py`.
- Sin `gvrun` en la máquina, vaciar `checkWrapper` en `.claude/gw.json`.
- Estado de la bitácora tal como lo recibe una sesión nueva: `python3 .claude/gw/scripts/recover.py --state`.
