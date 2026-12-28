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
| **Siguiente paso** | `P-xdmjw5` (GVMG-89): elegida la candidata 1; decidir cómo se comprueba (`encaje-1` dura menos de 0,4 s y no da «vale»; `docs/tasks/P-xdmjw5.md`), luego Encargo, sello y entrega. Vídeo (`A-dcrmtp`): 1) Tarkor `P-nqezbg` antes del 8 de enero (locución pedida a `social-manage`), 2) `P-xdmjw5`, 3) `P-a3dayv`. `P-bmtc0n` y `P-qazc24` sin cerrar por el Origen. Abierta Q-92. GVMG-83 (**2 de enero**): `marcha-B2`, falta locución, Encargo y sello. Luego GVMG-13 y 87 (Q-83, Q-84). Sin decidir: GVMG-39. `P-ghffwg`, no rehacer sin su visto. `escuchas`, `trabajo` y `models`, en la SD. Avisos `A-qhzpb7`, `A-56zcr8`, `A-5aqvbv`, `A-mnc2sz` (la entrega final de vídeos es de `video-generator`). Presupuesto de compactaciones: 2 |
| **Check** | `node --check prototipo/lofi.mjs && node --check prototipo/muestras.mjs && node --check prototipo/synth.mjs`, `python3 -c "import ast,pathlib; ast.parse(pathlib.Path('prototipo/tomas.py').read_text())"`, `python3 prototipo/correr_tests.py`, `python3 .claude/gw/scripts/ci-local.py --validate`: verde |

## Para la próxima publicación

0.2.0: el comprobador, y los cuatro encargos con tarea (GVMG-83 a 86).

## Hecho (5 últimas)

1. 2026-12-28 — GVMG-89: la persona elige la candidata 1 de los efectos de `P-xdmjw5` (`roce-1`, `encaje-1`); Encargo y entrega parados: el comprobador no mide piezas de menos de 0,4 s.
2. 2026-12-28 — GVMG-5: cierres de marca (`P-afnkdj`) rehechos como continuación de la entrada, aprobados por la persona, «vale» en el comprobador y avisado el Origen (`A-kff4qj`).
3. 2026-12-28 — GVMG-86: la persona elige la candidata 2 de `P-bmtc0n`; `inquietante-2` deja sitio a la frase y su chelo llega a lo escrito (traviesa y triste, idénticas).
4. 2026-12-27 — GVMG-32: procedencia (`prototipo/procedencia.py` y `fuentes.json`): licencia, autor, fecha y huella de cada fuente, créditos escritos solos y cruce con la ficha; dos revisiones, 12 hallazgos arreglados; las siete piezas, «vale».
5. 2026-12-27 — GVMG-31: coherencia (`prototipo/coherencia.py` y `pulso.py`): tonalidad, tempo, Motivo, nota en la marca, repetición y sitio para la voz; revisada por bloques y al cierre, con las siete piezas en «vale».

## Pendiente

Lo pendiente está en [`docs/records/pending.md`](records/pending.md); se añade y se quita allí.

## Comprobar el estado

- Últimos commits: `git fetch origin <rama> && git log --oneline -5 origin/<rama>`.
- El check: `node --check prototipo/lofi.mjs && node --check prototipo/muestras.mjs && node --check prototipo/synth.mjs`, `python3 -c "import ast,pathlib; ast.parse(pathlib.Path('prototipo/tomas.py').read_text())"`, `python3 prototipo/correr_tests.py`, `python3 .claude/gw/scripts/ci-local.py --validate`.
- Flujo bien montado: `python3 .claude/gw/scripts/doctor.py`.
- Sin `gvrun` en la máquina, vaciar `checkWrapper` en `.claude/gw.json`.
- Estado de la bitácora tal como lo recibe una sesión nueva: `python3 .claude/gw/scripts/recover.py --state`.
