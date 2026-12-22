<!-- galivelop-workflow v0.11.0 -->
# Bitácora (traspaso)

> Léela entera al empezar cualquier sesión. Lo que no está subido no existe: commit + push en cada punto estable,
> con esta bitácora actualizada en el mismo commit. El flujo nunca la sobrescribe una vez creada.

## Estado actual

| Campo | Valor |
|---|---|
| **Rama** | `feat/GVMG-4-primera-toma` (sale de `version/0.1.0`) → PR → `version/0.1.0` |
| **Fase / tarea** | Versión 0.1.0 «Primera Pieza» (`docs/roadmap.md`): `P-nqezbg` (`docs/tasks/P-nqezbg.md`) |
| **Último punto estable** | 0.0.0 en `main` (PR #1, `e6bea2d`); Ficha reproducible y roadmap en `version/0.1.0` (PR #2, `71fa16c`) |
| **Siguiente paso** | Esperar en el hilo de `P-nqezbg` el guion completo del vídeo (historia, tono, escenas, textos y duraciones), no solo tiempos: la música se compone para él, como en una película. La persona quiere música adaptada al vídeo con golpes y efectos, sin repetir la muestra en bucle; oye bien la C4 y la Toma 2 de ACE-Step no se le parece. Propuesta por confirmar: componer por código (`prototipo/lofi.mjs`), que coloca cada golpe en su instante |
| **Check** | `node --check prototipo/lofi.mjs && node --check prototipo/muestras.mjs && node --check prototipo/synth.mjs`, `python3 -c "import ast,pathlib; ast.parse(pathlib.Path('prototipo/tomas.py').read_text())"`, `python3 -m unittest discover -s prototipo`, `python3 .claude/gw/scripts/ci-local.py --validate`: verde |

## Para la próxima publicación

0.1.0: la primera Pieza y el roadmap por versiones.

## Hecho (5 últimas)

1. 2026-12-22 — GVMG-5: Tomas 2 y 3 (la 2 pasa las medidas, la 3 no) y las descartadas, aparte.
2. 2026-12-22 — GVMG-4: el Motor real genera en la GPU; Toma 1 en 4 min 34 s, descartada por acabar en 53,4 s.
3. 2026-12-22 — PR #2 fusionado en `version/0.1.0`: Ficha reproducible (GVMG-2) y tests en el check y el CI (GVMG-3).
4. 2026-12-22 — PR #1 fusionado en `main` como 0.0.0, con confirmación de la persona; creada `version/0.1.0`.
5. 2026-12-22 — Instalado el workflow y creado el repo público.

## Pendiente

Lo pendiente está en [`docs/records/pending.md`](records/pending.md); se añade y se quita allí.

## Comprobar el estado

- Últimos commits: `git fetch origin <rama> && git log --oneline -5 origin/<rama>`.
- El check: `node --check prototipo/lofi.mjs && node --check prototipo/muestras.mjs && node --check prototipo/synth.mjs`, `python3 -c "import ast,pathlib; ast.parse(pathlib.Path('prototipo/tomas.py').read_text())"`, `python3 -m unittest discover -s prototipo`, `python3 .claude/gw/scripts/ci-local.py --validate`.
- Flujo bien montado: `python3 .claude/gw/scripts/doctor.py`.
- Estado de la bitácora tal como lo recibe una sesión nueva: `python3 .claude/gw/scripts/recover.py --state`.
