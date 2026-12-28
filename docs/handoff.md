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
| **Siguiente paso** | GVMG-90 (`P-tdb30k`) entregada el 2026-12-28; comprobar que el Origen la cierra. Su código está en `version/0.2.0` (PR #16). Ahora, GVMG-86, 88 y 89 (18 de enero; Q-89): candidatas de `P-bmtc0n` (86 y 88) revisadas, a la espera de la Escucha de los dos vídeos; la persona decide si se reescribe la historia de `249bf20` (llevaba texto del guion); 89, sin empezar. Después, GVMG-13 (Q-87 y Q-88 contestadas), sin empezar. GVMG-83 (`P-nqezbg`, **2 de enero**): la persona se queda con `marcha-B2`; falta la locución (paso 6), y para entregar, su Encargo y el sello (`prototipo/sellar.py`). Después de Tarkor: GVMG-87 (Q-83, Q-84), sin ficha. Sin decidir: GVMG-39. No rehacer `P-ghffwg` hasta que la persona diga si sirve. `escuchas`, `trabajo` y `models`, en la SD. CPU pesada: `gvrun hold cpu --app gvmg -- <orden>`. Avisos `A-qhzpb7` y `A-56zcr8`. Presupuesto de compactaciones: 2 |
| **Check** | `node --check prototipo/lofi.mjs && node --check prototipo/muestras.mjs && node --check prototipo/synth.mjs`, `python3 -c "import ast,pathlib; ast.parse(pathlib.Path('prototipo/tomas.py').read_text())"`, `python3 prototipo/correr_tests.py`, `python3 .claude/gw/scripts/ci-local.py --validate`: verde |

## Para la próxima publicación

0.2.0: el comprobador, y los cuatro encargos con tarea (GVMG-83 a 86).

## Hecho (5 últimas)

1. 2026-12-27 — GVMG-32: procedencia (`prototipo/procedencia.py` y `fuentes.json`): licencia, autor, fecha y huella de cada fuente, créditos escritos solos y cruce con la ficha; dos revisiones, 12 hallazgos arreglados; las siete piezas, «vale».
2. 2026-12-27 — GVMG-31: coherencia (`prototipo/coherencia.py` y `pulso.py`): tonalidad, tempo, Motivo, nota en la marca, repetición y sitio para la voz; revisada por bloques y al cierre, con las siete piezas en «vale».
3. 2026-12-26 — GVMG-30: defectos de sonido (`prototipo/defectos.py`), también en la mezcla con la voz; dos revisiones, 12 hallazgos arreglados; las siete entregadas, «vale».
4. 2026-12-26 — GVMG-10: umbrales por familia (`prototipo/familias.json`) y la Puntuación aparte (`prototipo/puntuacion.py`), que solo ordena; revisado, con las siete piezas en «vale» y las mismas medidas.
5. 2026-12-26 — GVMG-28: el comprobador único del audio terminado (`prototipo/comprobador.py` y `montaje.py`), revisado; las siete piezas entregadas, «vale».

## Pendiente

Lo pendiente está en [`docs/records/pending.md`](records/pending.md); se añade y se quita allí.

## Comprobar el estado

- Últimos commits: `git fetch origin <rama> && git log --oneline -5 origin/<rama>`.
- El check: `node --check prototipo/lofi.mjs && node --check prototipo/muestras.mjs && node --check prototipo/synth.mjs`, `python3 -c "import ast,pathlib; ast.parse(pathlib.Path('prototipo/tomas.py').read_text())"`, `python3 prototipo/correr_tests.py`, `python3 .claude/gw/scripts/ci-local.py --validate`.
- Flujo bien montado: `python3 .claude/gw/scripts/doctor.py`.
- Sin `gvrun` en la máquina, vaciar `checkWrapper` en `.claude/gw.json`.
- Estado de la bitácora tal como lo recibe una sesión nueva: `python3 .claude/gw/scripts/recover.py --state`.
