<!-- galivelop-workflow v0.11.0 -->
# Bitácora (traspaso)

> Léela entera al empezar cualquier sesión. Lo que no está subido no existe: commit + push en cada punto estable,
> con esta bitácora actualizada en el mismo commit. El flujo nunca la sobrescribe una vez creada.

## Estado actual

| Campo | Valor |
|---|---|
| **Rama** | `feat/GVMG-30-defectos`, desde `version/0.2.0` (`a4b03d0`); vuelve a ella por PR |
| **Fase / tarea** | 0.2.0 «Comprobador»: GVMG-28 (PR #9) y GVMG-10 (PR #10), en `version/0.2.0`. GVMG-30, defectos de sonido: los cuatro pasos hechos (`prototipo/defectos.py`, también sobre la mezcla con la voz); las siete entregadas, «vale». Revisada: 9 hallazgos arreglados en `65931e1` (CI en verde, 660 tests). La segunda revisión, solo de ese commit, pide arreglar dos medios |
| **Último punto estable** | 0.1.0 «Primeras Piezas» en `main` (PR #6, `255669d`, 2026-12-24) |
| **Siguiente paso** | GVMG-30: los dos medios de la segunda revisión (abajo, «GVMG-30, segunda revisión»), en `prototipo/defectos.py`, y PR a `version/0.2.0`, que se fusiona con el CI en verde. Aceptada `P-bmtc0n` (Q-83; GVMG-86, antes del 18 de enero, después de Tarkor), sin ficha. **Espera a la persona:** GVMG-83 (`P-nqezbg`, 2 de enero), la Escucha de las cinco palabras en el repo de voces; falta también la locución (pasos 5 y 6 de su ficha). Sin decidir: Encargo de lo-fi (GVMG-39). No rehacer `P-ghffwg` hasta que la persona diga si sirve. `escuchas`, `trabajo` y `models`, en la SD (`/run/media/deck/SD128/galivelop/galivelop-music-generator/`). CPU pesada: `gvrun hold cpu --app gvmg -- <orden>` (no delante de `check.sh`). Aviso `A-qhzpb7`: Fable, permitido en trabajo creativo. Presupuesto de compactaciones: 2 |
| **Check** | `node --check prototipo/lofi.mjs && node --check prototipo/muestras.mjs && node --check prototipo/synth.mjs`, `python3 -c "import ast,pathlib; ast.parse(pathlib.Path('prototipo/tomas.py').read_text())"`, `python3 prototipo/correr_tests.py`, `python3 .claude/gw/scripts/ci-local.py --validate`: verde |

### GVMG-30, segunda revisión (2026-12-26, de `65931e1`)

- **Medio, clics falsos en un bajo de sierra** (41,2 Hz: 49 clics; en `65f324c`, ninguno): `is_timbre` pide 4 tramos en 26-100 ms y por debajo de 50 Hz no caben.
  Probado por el revisor: `TRAIN = (13, 50, 2)`. Falta medir otra vez las diez aprobadas y lo que se escapa, y un test con la sierra; las notas de 60 ms a 55 Hz siguen fallando.
- **Medio, bucle que acaba con fundido y empieza a pelo**: puede pasar sin ningún fallo (9 de 48 trozos al azar). Juzgar la primera muestra si los últimos ms están
  casi en silencio, y la última si lo está el principio.
- **Leve, a la ficha:** un golpe de ruido con caída de 2 ms o menos sale como clic. **De antes, a pendientes:** el audio muy flojo da recortes falsos.

## Para la próxima publicación

0.2.0: el comprobador, y los cuatro encargos con tarea (GVMG-83 a 86).

## Hecho (5 últimas)

1. 2026-12-26 — GVMG-10: umbrales por familia (`prototipo/familias.json`) y la Puntuación aparte (`prototipo/puntuacion.py`), que solo ordena; revisado, con las siete piezas en «vale» y las mismas medidas.
2. 2026-12-26 — GVMG-28: el comprobador único del audio terminado (`prototipo/comprobador.py` y `montaje.py`), revisado; las siete piezas entregadas, «vale».
3. 2026-12-26 — GVMG-9: el Encargo, con esquema versionado (`prototipo/encargo.py`), y los de cuatro Peticiones; revisado.
4. 2026-12-26 — GVMG-85: dos bases para clips (`P-b9n7r3`), `A-5` y `B-1-chelo`, elegidas por la persona, revisadas y entregadas.
5. 2026-12-25 — GVMG-84: música del taller (`P-rcq2hn`), `taller-1-piano`, elegida por la persona (Q-74), revisada y entregada.

## Pendiente

Lo pendiente está en [`docs/records/pending.md`](records/pending.md); se añade y se quita allí.

## Comprobar el estado

- Últimos commits: `git fetch origin <rama> && git log --oneline -5 origin/<rama>`.
- El check: `node --check prototipo/lofi.mjs && node --check prototipo/muestras.mjs && node --check prototipo/synth.mjs`, `python3 -c "import ast,pathlib; ast.parse(pathlib.Path('prototipo/tomas.py').read_text())"`, `python3 prototipo/correr_tests.py`, `python3 .claude/gw/scripts/ci-local.py --validate`.
- Flujo bien montado: `python3 .claude/gw/scripts/doctor.py`.
- Sin `gvrun` en la máquina, vaciar `checkWrapper` en `.claude/gw.json`.
- Estado de la bitácora tal como lo recibe una sesión nueva: `python3 .claude/gw/scripts/recover.py --state`.
