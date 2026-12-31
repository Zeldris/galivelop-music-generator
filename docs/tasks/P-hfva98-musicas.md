# Encargo común de `hueste.py` (A) y `leyenda.py` (B) — GVMG-94, `P-hfva98`

Eres quien compone y programa UNA de las dos músicas de la apertura de Tarkor (36,6 s). La persona rechazó las dos anteriores: «no es nada épico», «trabajo bastante pobre»,
«es un juego de rol épico». La vara es una apertura de juego de rol con orquesta: grande desde el primer segundo, un tema o un ritmo que se recuerda, y un final que estalla.
No imites a ningún artista, juego o canción.

## Lee, en este orden
1. `docs/tasks/P-hfva98.md`: «Tiempos», «Dirección» (tu columna de la tabla) y, en el paso 4, los límites para `hueste.py` y `leyenda.py`.
2. `docs/ddd.md`, § 4: el método (10 pasos).
3. `prototipo/orquesta.py`: el docstring entero y `demo`/`inside` (cómo se corre dentro de la imagen). Instrumentos y golpes: `INSTRUMENTS`, `DRUMS`, `METAL`.
4. `prototipo/frases.py` y `prototipo/apertura_tiempos.py`: tiempos en segundos, pausas (`gaps`), `melody_under_voice`, `has_motif`, `longest_repeat`.
5. `prototipo/apertura.py`: el docstring, `AIMS`, `track_sources` y `check_scream`: lo que el montaje exige del WAV y de su `fuentes.json`.
No leas las músicas rechazadas para copiarlas. `REVIEW.md` y `AGENTS.md`, para el código.

## Contrato
- `python3 prototipo/<modulo>.py hacer --salida <carpeta>`: escribe `<modulo>.wav` (48 kHz, 24 bits, estéreo, 1.756.800 muestras, cero exacto de 16 a 21 s, sin
  limitador, pico ≤ -1,5 dBTP), `fuentes.json` con `piezas` y `medidas.json`. La salida, fuera del repo; no pisa una carpeta ajena.
- Las `fuentes` salen de las muestras que devuelve `orquesta.play` (y `tribu.py` o los gritos, si los usas), nunca de una lista escrita a mano. `composicion`: la propia.
- La partitura, en datos legibles (nota, segundo, duración, fuerza), aparte de la mezcla. Todo el tiempo, con las funciones de `frases.py`.
- Al empezar cada `hacer`, la partitura se comprueba y se para con un mensaje claro si: hay un ataque de melodía bajo la voz, tres golpes del motivo (Q-54), algo que suene
  de 16 a 21 s, un compás repetido igual más de dos veces seguidas, o una nota fuera del registro.

## Cómo tiene que sonar
- Pulso 110, re menor. El pulso se siente siempre: nada lento, lúgubre ni en espera. La oscuridad viene del peso, no de la lentitud.
- **Escrito para la mezcla:** el montaje baja la música bajo cada frase; no la escribas tú floja ahí. Bajo la voz, cuerpo grave (por debajo de 200 Hz) y aire agudo, y poco
  de 1 a 4 kHz; movimiento sin melodía. Las respuestas, en las pausas, con el ataque al callar la voz y sitio para apagarse antes de la frase siguiente.
- **Capas:** en cada momento fuerte, grave (tuba, trombones, contrabajos, bombo), medio (trompas, chelos, violas) y brillo (trompetas, violines, platos). Las secciones dobladas
  a la octava. Una voz sola en un tutti suena pobre.
- **Fuerza de verdad:** en los tutti usa las capas fuertes (100-120): el metal cambia de timbre, no solo de volumen. Crescendos con `niveles`, redobles y platos en crescendo.
- **Forma:** las energías de la tabla. Cada tramo tiene que oírse distinto del anterior. Un único máximo, 35,1-36,6 s, y que quede abierto hacia la escena 5.
- **Armonía:** que se mueva. Un pedal fijo durante 36 s suena a relleno.
- **Humano:** fuerza y tiempo varían algo; ningún golpe clonado.

## Tres pasadas medidas, con el montaje
Monta con `apertura.py hacer --tormenta ~/.local/share/galivelop-audio/escuchas/tarkor-apertura-tormenta-2/tormenta.wav --musica <modulo>=<wav>` y lee `avisos` y `tramos`.
En cada pasada, apunta qué medía mal, qué cambiaste en la partitura y qué dio. Mira: la música en cada pausa y tramo solo frente a su objetivo, el final por encima de lo demás
en 1 LU o más, 13,5-15,9 cerca de +1,5 LU, reparto por bandas en los tutti (que ninguna de las tres falte), pico y pérdida en mono. No puedes oír: no digas que suena bien;
di qué mides y qué puede sonar mal.

## Trabajo
- Worktree propio. Primero, `git merge-base --is-ancestor <punta de claude/GVMG-94-apertura> HEAD`; si falla, `git reset --hard <punta de claude/GVMG-94-apertura>`. Rama: `git branch -m agent/GVMG-94-<modulo>`.
- Archivos: solo `prototipo/<modulo>.py` y `prototipo/test_<modulo>.py`. Si necesitas cambiar otro, dilo en QUESTIONS.
- Todo lo temporal, en la carpeta de borradores de la sesión, `GVMG-94-<modulo>/`. La salida final, en `~/.local/share/galivelop-audio/trabajo/apertura/<modulo>/`.
- Los renders usan CPU: hay otro agente haciendo lo mismo. Uno cada vez, y mide `facts` una sola vez guardándolo en tu carpeta. Nada de GPU ni de servicios externos.
- Tests rápidos (menos de 20 s, sin renderizar en el CI) con `~/.local/share/gvmg/venv-tests/bin/python -m unittest test_<modulo>` desde `prototipo/`: uno por cada regla de
  la partitura, que falle por su motivo si la rompes, y el contrato de `fuentes.json`. No corras el check completo.
- Repo público: ni audio ni frases del guion en git. Voces solo las orcas ya aprobadas. Commit en cada punto estable (`WIP:` si está en rojo), en español, `feat(GVMG-94): …`,
  con `Refs: GVMG-94` y `Siguiente: …` juntos al final y sin firmas de agente. No subas ni toques la bitácora, la ficha ni los pendientes.
- A las ~35 llamadas, commit y responde con lo que falte.
Responde en español, máximo 20 líneas: DONE · COMMIT · SALIDA (rutas) · PARTITURA (qué suena en cada tramo, una línea) · PASADAS (qué midió y qué cambiaste) · EVIDENCE ·
MISSING · QUESTIONS · FOUND.
