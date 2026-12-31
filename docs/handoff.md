<!-- galivelop-workflow v0.11.0 -->
# Bitácora (traspaso)

> Léela entera al empezar cualquier sesión. Lo que no está subido no existe: commit + push en cada punto estable,
> con esta bitácora actualizada en el mismo commit. El flujo nunca la sobrescribe una vez creada.

## Estado actual

| Campo | Valor |
|---|---|
| **Rama** | `claude/GVMG-94-tanda` (contiene `claude/GVMG-94-apertura`; en `.claude/worktrees/agent-a119e96ac78f5db65`), que sale de `claude/GVMG-99-gvterm` (sin fusionar); vuelven juntas, en un solo PR a `version/0.3.0` |
| **Fase / tarea** | 0.3.0 «Taller»: GVMG-94, tormenta y música de la apertura de Tarkor (`docs/tasks/P-hfva98.md`), para el 10 de enero: voz cerrada el 2026-12-31. GVMG-99 (GVTerm), parada: pieza entera aprobada (Q-101), espera la locución |
| **Último punto estable** | 0.2.0 «Comprobador» en `main` (PR #19, `b2793e0`, 2026-12-30; confirmado por la persona, Q-98) |
| **Siguiente paso** | GVMG-94: la persona rechazó las dos muestras y la tormenta (2026-12-31); pide épica de juego de rol y un método para siempre. Método, en `docs/ddd.md`; dirección y lo que falta, en `docs/tasks/P-hfva98.md`, paso 4: orquesta, tormenta y montaje, fusionados; faltan `hueste.py` y `leyenda.py` (encargo, en `docs/tasks/P-hfva98-musicas.md`). GVMG-99: ajuste a la locución (`P-tzyh4v`) y entrega antes del 15 de enero. GVMG-83 y GVMG-8: tiempos del vídeo entero cerrados (172,0 s) y su voz, ya disponibles (`docs/tasks/P-nqezbg.md`, final); la locución de `P-y9gw47`, el 4 de enero; su Entrega nombra `qwen3-tts` en `fuentes`. GVMG-93 (18 de enero): los tiempos de vídeo. Entregadas, sin cerrar por el Origen: `P-1qyg5z`, `P-nza5wd`. `P-ghffwg`, no rehacer sin su visto. `escuchas`, `trabajo` y `models`, en la SD. Presupuesto de compactaciones: 2 (gastado) |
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
