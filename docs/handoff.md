<!-- galivelop-workflow v0.11.0 -->
# Bitácora (traspaso)

> Léela entera al empezar cualquier sesión. Lo que no está subido no existe: commit + push en cada punto estable,
> con esta bitácora actualizada en el mismo commit. El flujo nunca la sobrescribe una vez creada.

## Estado actual

| Campo | Valor |
|---|---|
| **Rama** | `docs/roadmap-1.0`, desde `origin/version/0.1.0` con el PR #3 fusionado (2026-12-24, CI en verde) |
| **Fase / tarea** | Roadmap hasta la 1.0.0 aprobado por la persona (2026-12-24, D-24); se fusiona en `version/0.1.0` por PR |
| **Último punto estable** | 0.0.0 en `main` (PR #1, `e6bea2d`); Ficha reproducible y roadmap en `version/0.1.0` (PR #2, `71fa16c`) |
| **Siguiente paso** | Cerrar la 0.1.0 (GVMG-29): con `docs/roadmap-1.0` ya fusionada, revisión de código que falte frente a `origin/main`, `gw-opt-tokens`, retro presentada a la persona, marca de revisión y PR de `version/0.1.0` a `main`, solo con su confirmación. Después, 0.2.0 «Comprobador». `P-ghffwg` (Tarkor) **entregada**, sin cerrar: no rehacer nada hasta que la persona diga si la toma sirve. `escuchas`, `trabajo` y `models` de `~/.local/share/galivelop-audio` pasan a `/run/media/deck/SD128/galivelop/galivelop-music-generator/`, con un enlace en la ruta antigua: sin la SD montada no se leen. Sin `gvrun` en la máquina, vaciar `checkWrapper` en `.claude/gw.json`. CPU pesada: `gvrun hold cpu --app gvmg -- <orden>`. Presupuesto de compactaciones: 2 |
| **Check** | `node --check prototipo/lofi.mjs && node --check prototipo/muestras.mjs && node --check prototipo/synth.mjs`, `python3 -c "import ast,pathlib; ast.parse(pathlib.Path('prototipo/tomas.py').read_text())"`, `python3 -m unittest discover -s prototipo`, `python3 .claude/gw/scripts/ci-local.py --validate`: verde |

## Para la próxima publicación

0.1.0: la primera Pieza y el roadmap por versiones.

## Hecho (5 últimas)

1. 2026-12-24 — Roadmap hasta la 1.0.0 aprobado (Q-32 a Q-50, D-12 a D-24); 5,2 GB de este repo, en la SD.
2. 2026-12-24 — GVMG-5: música de Tarkor (`P-ghffwg`): `pieza-1` aprobada (Q-30) y con su volumen aceptado (Q-31); código en `prototipo/tarkor.py`.
3. 2026-12-24 — GVMG-5: cierres de 6 s y 8 s del sonido de marca (`P-afnkdj`) sobre `entrada-1`; aprobados (Q-26).
4. 2026-12-23 — GVMG-5: revisión de bloque de `prototipo/`; arreglados los 2 hallazgos medios, los 3 leves en pendientes.
5. 2026-12-23 — GVMG-5: prueba de las escenas 5 a 7 del guion aprobado, en el estilo de la B, con y sin golpe; pasa las medidas, sin Escucha.

## Pendiente

Lo pendiente está en [`docs/records/pending.md`](records/pending.md); se añade y se quita allí.

## Comprobar el estado

- Últimos commits: `git fetch origin <rama> && git log --oneline -5 origin/<rama>`.
- El check: `node --check prototipo/lofi.mjs && node --check prototipo/muestras.mjs && node --check prototipo/synth.mjs`, `python3 -c "import ast,pathlib; ast.parse(pathlib.Path('prototipo/tomas.py').read_text())"`, `python3 -m unittest discover -s prototipo`, `python3 .claude/gw/scripts/ci-local.py --validate`.
- Flujo bien montado: `python3 .claude/gw/scripts/doctor.py`.
- Estado de la bitácora tal como lo recibe una sesión nueva: `python3 .claude/gw/scripts/recover.py --state`.
