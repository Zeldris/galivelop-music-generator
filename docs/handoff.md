<!-- galivelop-workflow v0.11.0 -->
# Bitácora (traspaso)

> Léela entera al empezar cualquier sesión. Lo que no está subido no existe: commit + push en cada punto estable,
> con esta bitácora actualizada en el mismo commit. El flujo nunca la sobrescribe una vez creada.

## Estado actual

| Campo | Valor |
|---|---|
| **Rama** | `claude/tras-GVMG-82`, desde `version/0.2.0`; vuelve a ella por PR |
| **Fase / tarea** | 0.2.0 «Comprobador»: GVMG-9, 28, 10, 30, 31, 32, 33, 7, 13 y 82, hechas. Queda lo que espera a otros |
| **Último punto estable** | 0.1.0 «Primeras Piezas» en `main` (PR #6, `255669d`, 2026-12-24) |
| **Siguiente paso** | Q-96 (¿se cierra la 0.2.0?); las cinco piezas de antes del sello, repasadas y «vale» (2026-12-30, `docs/tasks/GVMG-33.md`), y todo el código revisado hasta `3fd2490`. D-25, `gvmg` para cualquiera e inglés primero (GVMG-95 a 97). PR #17 fusionado en `version/0.2.0` (`c45785d`, 2026-12-30). Con un «sí»: mover GVMG-83, 93 y 94 a la 0.3.0 en `docs/roadmap.md` y las tres fases antes de `main`. Esperan: GVMG-83 (**2 de enero**): `marcha-B2`, falta la locución, sin fecha (social-manage, 30-dic; las pausas de la 7 valen), Encargo y sello; Tarkor `P-nqezbg` (antes del 8 de enero): pieza entera con su visto, la Entrega espera la locución (`A-c8qchg`, `A-dcrmtp`); GVMG-93 (`P-8c2gm9`, la cola de la fragua, antes del 18 de enero; sale el 2 de febrero, según el hilo `P-d7sjvz`; espera los tiempos de vídeo); GVMG-94 (`P-hfva98`, apertura de Tarkor: quizá cambia las escenas 3 y 4 de `P-nqezbg`; preguntado en el hilo). La Entrega de `P-nqezbg` nombra `qwen3-tts` en sus `fuentes` (GVMG-7). Entregadas, sin cerrar por el Origen: `P-1qyg5z`, `P-nza5wd`. Sin decidir: GVMG-39. `P-ghffwg`, no rehacer sin su visto. `escuchas`, `trabajo` y `models`, en la SD. Avisos `A-qhzpb7`, `A-56zcr8`, `A-5aqvbv`, `A-mnc2sz` (la entrega final de vídeos es de `video-generator`). Presupuesto de compactaciones: 4 |
| **Check** | `node --check prototipo/lofi.mjs && node --check prototipo/muestras.mjs && node --check prototipo/synth.mjs`, `python3 -c "import ast,pathlib; ast.parse(pathlib.Path('prototipo/tomas.py').read_text())"`, `python3 prototipo/correr_tests.py`, `python3 .claude/gw/scripts/ci-local.py --validate`: verde |

## Para la próxima publicación

0.2.0: el comprobador, y los cuatro encargos con tarea (GVMG-83 a 86).

## Hecho (5 últimas)

1. 2026-12-30 — GVMG-13: cada rechazo nuevo lleva sus causas (comprobación que lo cubre, o por qué no se mide) y el comprobador avisa de una pieza demasiado aguda (más de 0,47 de la potencia por encima de 600 Hz); no bloquea.
2. 2026-12-30 — GVMG-7: ACE-Step (MIT) y Qwen3-TTS (Apache-2.0), en el catálogo con sus pesos; unos gritos piden un modelo de voz. Stable Audio 3, fuera: pide más que citar (D-17).
3. 2026-12-30 — GVMG-92: `P-nza5wd` entregada: música y agua de la intro del faro, versión de piano elegida por la persona (`2-piano`), sin gaviotas y sin limitador (−21,3 LUFS).
4. 2026-12-29 — GVMG-91: `P-1qyg5z` entregada: tambores `hoguera`, elegidos por la persona tras rehacer el viento con soplidos; vídeo tiene la curva por fotograma para animar la tormenta a la par.
5. 2026-12-29 — GVMG-91: sonido de Gorhorn (`gorhorn.py`) listo para la Escucha: dos bases de tambores, viento en bucle, cuatro efectos y dos mezclas de 9 s; revisado, 2 medios arreglados (la sala sumada dos veces y las plumas tarde) y lo leve en `pending.md`.

## Pendiente

Lo pendiente está en [`docs/records/pending.md`](records/pending.md); se añade y se quita allí.

## Comprobar el estado

- Últimos commits: `git fetch origin <rama> && git log --oneline -5 origin/<rama>`.
- El check: `node --check prototipo/lofi.mjs && node --check prototipo/muestras.mjs && node --check prototipo/synth.mjs`, `python3 -c "import ast,pathlib; ast.parse(pathlib.Path('prototipo/tomas.py').read_text())"`, `python3 prototipo/correr_tests.py`, `python3 .claude/gw/scripts/ci-local.py --validate`.
- Flujo bien montado: `python3 .claude/gw/scripts/doctor.py`.
- Sin `gvrun` en la máquina, vaciar `checkWrapper` en `.claude/gw.json`.
- Estado de la bitácora tal como lo recibe una sesión nueva: `python3 .claude/gw/scripts/recover.py --state`.
