<!-- galivelop-workflow v0.11.0 -->
# Bitácora (traspaso)

> Léela entera al empezar cualquier sesión. Lo que no está subido no existe: commit + push en cada punto estable,
> con esta bitácora actualizada en el mismo commit. El flujo nunca la sobrescribe una vez creada.

## Estado actual

| Campo | Valor |
|---|---|
| **Rama** | `claude/GVMG-99-gvterm`; vuelve por PR a `version/0.3.0` (creada desde `main`, `b2793e0`) |
| **Fase / tarea** | 0.3.0 «Taller»: GVMG-99, música del vídeo de GVTerm (`docs/tasks/P-knz35d.md`): elegida `gvterm-2-trama` (Q-100); hecha la pieza entera de 65 s con tiempos estimados (`prototipo/gvterm_entera.py`), falta su Escucha |
| **Último punto estable** | 0.2.0 «Comprobador» en `main` (PR #19, `b2793e0`, 2026-12-30; confirmado por la persona, Q-98) |
| **Siguiente paso** | GVMG-99: la Escucha de `escuchas/gvterm-entera/escucha/gvterm.mp4` (Q-101) y qué hacer con la Puerta, que pide tres muestras y había dos (Q-102; hasta entonces `hacer` se niega); luego, el paso 4, ajustarla a la locución (`P-tzyh4v`) cuando llegue; entrega antes del 15 de enero. Esperan, en la 0.3.0: GVMG-83 (marcha, 2 de enero; pieza entera, antes del 8), la locución, sin fecha; su Entrega nombra `qwen3-tts` en `fuentes`; GVMG-93 (18 de enero), los tiempos de vídeo; GVMG-94, voz y animación, y saber si cambia las escenas 3 y 4 de `P-nqezbg`. Entregadas, sin cerrar por el Origen: `P-1qyg5z`, `P-nza5wd`. `P-ghffwg`, no rehacer sin su visto. `escuchas`, `trabajo` y `models`, en la SD. Presupuesto de compactaciones: 4 |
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
