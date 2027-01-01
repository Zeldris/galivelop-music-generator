<!-- galivelop-workflow v0.11.0 -->
# Bitácora (traspaso)

> Léela entera al empezar cualquier sesión. Lo que no está subido no existe: commit + push en cada punto estable,
> con esta bitácora actualizada en el mismo commit. El flujo nunca la sobrescribe una vez creada.

## Estado actual

| Campo | Valor |
|---|---|
| **Rama** | `claude/GVMG-94-apertura` (ya contiene `claude/GVMG-94-tanda`, que no se usa más), que sale de `claude/GVMG-99-gvterm` (sin fusionar); vuelven juntas, en un solo PR a `version/0.3.0` |
| **Fase / tarea** | 0.3.0 «Taller» (el producto es `gvmg`, instalable y usable con agentes, sin ellos o con locales: D-26): GVMG-94, tormenta y música de la apertura de Tarkor (`docs/tasks/P-hfva98.md`), para el 10 de enero: voz cerrada el 2026-12-31. GVMG-99 (GVTerm), pieza entera aprobada (Q-101), en ajuste a la locución |
| **Último punto estable** | 0.2.0 «Comprobador» en `main` (PR #19, `b2793e0`, 2026-12-30; confirmado por la persona, Q-98) |
| **Siguiente paso** | GVMG-94 (`docs/tasks/P-hfva98.md`): el eco del grito está hecho en la rama `agent/GVMG-94-eco-grito` (worktree, dos versiones), revisado, con sus arreglos en marcha en la misma rama (4 medios y un tono que se desliza); luego, fusionar y pedir su Escucha. En paralelo, `agent/GVMG-96-carpetas`: `--rehacer` sin borrar archivos ajenos. Falta la caída animada (sin fecha; objetivo, 6 de enero): hasta entonces no se compone. Espera Q-109 (qué cuerno vale). GVMG-99: el ajuste a la locución está revisado y fusionado; falta su Escucha (Q-112, español e inglés). Con las dos dentro: check completo, subida y CI. GVMG-96: borrador en `docs/plans/app.md`, espera Q-110 y Q-111. GVMG-83 y GVMG-8: la locución de `P-y9gw47`, el 4 de enero; su Entrega nombra `qwen3-tts`. GVMG-93 (18 de enero): los tiempos de vídeo. `P-ghffwg`, no rehacer sin su visto. Presupuesto de compactaciones: 3 |
| **Check** | `node --check prototipo/lofi.mjs && node --check prototipo/muestras.mjs && node --check prototipo/synth.mjs`, `python3 -c "import ast,pathlib; ast.parse(pathlib.Path('prototipo/tomas.py').read_text())"`, `python3 prototipo/correr_tests.py`, `python3 .claude/gw/scripts/ci-local.py --validate`: verde |

## Para la próxima publicación

0.3.0: la orden `gvmg`, las otras dos validaciones y los encargos GVMG-83, 93, 94 y 99.

## Hecho (5 últimas)

1. 2026-12-30 — GVMG-33: 0.2.0 «Comprobador» cerrada y fusionada en `main` (PR #18 y #19), con el CI en verde: 1027 tests.
2. 2026-12-30 — GVMG-13: cada rechazo nuevo lleva sus causas (comprobación que lo cubre, o por qué no se mide) y el comprobador avisa de una pieza demasiado aguda (más de 0,47 de la potencia por encima de 600 Hz); no bloquea.
3. 2026-12-30 — GVMG-7: ACE-Step (MIT) y Qwen3-TTS (Apache-2.0), en el catálogo con sus pesos; unos gritos piden un modelo de voz. Stable Audio 3, fuera: pide más que citar (D-17).
4. 2026-12-30 — GVMG-92: `P-nza5wd` entregada: música y agua de la intro del faro, versión de piano elegida por la persona (`2-piano`), sin gaviotas y sin limitador (−21,3 LUFS).
5. 2026-12-29 — GVMG-91: `P-1qyg5z` entregada: tambores `hoguera`, elegidos por la persona tras rehacer el viento con soplidos; vídeo tiene la curva por fotograma para animar la tormenta a la par.

## Pendiente

Lo pendiente está en [`docs/records/pending.md`](records/pending.md); se añade y se quita allí.

## Comprobar el estado

- Últimos commits: `git fetch origin <rama> && git log --oneline -5 origin/<rama>`.
- El check: `node --check prototipo/lofi.mjs && node --check prototipo/muestras.mjs && node --check prototipo/synth.mjs`, `python3 -c "import ast,pathlib; ast.parse(pathlib.Path('prototipo/tomas.py').read_text())"`, `python3 prototipo/correr_tests.py`, `python3 .claude/gw/scripts/ci-local.py --validate`.
- Flujo bien montado: `python3 .claude/gw/scripts/doctor.py`.
- Sin `gvrun` en la máquina, vaciar `checkWrapper` en `.claude/gw.json`.
- Estado de la bitácora tal como lo recibe una sesión nueva: `python3 .claude/gw/scripts/recover.py --state`.
