# P-h7jkhy: música bajo la voz, en dos idiomas (76,2 s y 77,1 s)

Petición de `galivelop-video-generator`, aceptada por la persona el 2026-12-24 (Q-17) con prioridad: «si la hay, dale prioridad a eso».
Texto completo, con marcas y huellas: `gvsd show P-h7jkhy`. **El vídeo no ha salido:** aquí, que es público, no se cuenta ni se cita.

## Qué se pide

Dos pistas de la misma pieza, 76,2 s (es) y 77,1 s (en) exactos, WAV estéreo de 48 kHz y 24 bits, sin limitador, pico de -1 dBTP o menos.
Tranquila, lenta y limpia; sin golpes, batería, efectos ni remates. Va debajo de una voz casi todo el tiempo: poca cosa entre 300 Hz y 3 kHz y
ninguna melodía que compita. Se oye sola los últimos 8 s.

| Marca (±0,2 s) | es | en |
|---|---|---|
| Entra, baja (antes, silencio) | 4,72 | 5,34 |
| Sigue igual, sin subir | 11,64 | 11,73 |
| Se abre un poco, sin golpe | 59,52 | 60,18 |
| La voz ha acabado: sostiene y se apaga hasta el final | 68,14 | 69,05 |

Se rechaza cualquier otro hueco de 0,5 s o más.

## Pasos

1. [ ] (vídeo mirado el 2026-12-24) Mirar el vídeo y escribir la hoja de dirección, con lo que tiene que hacer sentir la música y los vetos.
2. [ ] Tres muestras de dirección de 45 s como mucho, con la voz encima, en español (la Puerta pide tres).
3. [ ] Escucha y elección de la persona, con cascos y en la tele.
4. [ ] La pieza entera en español, su Escucha y, con el sí, la inglesa.
5. [ ] Entrega con `gvsd deliver`: los dos WAV y sus huellas. El audio aún no entra en git (repo público): decidir antes cómo se entrega.

## Tres muestras de dirección: el plan (2026-12-24)

Las tres cubren el mismo tramo del borrador en español, de 31,2 a 76,2 s (45 s): voz, la marca en que se abre (59,52), el final de la voz (68,14) y la cola.
Cada una se da en dos versiones, con la voz encima (la música 18 LU por debajo, y sube cuando la voz calla, como mezcla el vídeo) y la música sola.
Mismo sonido que `sonido-4` (instrumentos grabados), sin limitador. No se añaden notas; los cortes se dicen aquí.

| Id | Dirección | Obra | Cómo encaja |
|---|---|---|---|
| `voz-1` | La canción del mar de aquí (fuera de lo conocido): una melodía gallega de hace casi 800 años, desnuda y sin compás marcado | Martin Codax, «Ondas do mar de Vigo», cantiga I (s. XIII) | Bajo la voz, notas sueltas y graves de arpa y contrabajo; la melodía se reconoce al callar la voz. **Falta confirmar las notas** con dos fuentes |
| `voz-2` | Agua que no para: movimiento continuo y suave, sin melodía | Bach, preludio en do mayor, BWV 846, compases 24-35 | Ocho compases sobre un sol grave; el paso a do (compás 32) cae en 59,52, y el acorde final, hacia 71 s. Manda el arpa |
| `voz-3` | Aire quieto: acordes sueltos con mucho hueco y una ironía suave | Satie, «Gymnopédie n.º 3» (1888), compases 39-52 y 59 | Unos 2,83 s por compás; la llegada a do (compás 49) cae en 59,52; del 52 se salta al acorde final (59), hacia 70,8 s. Manda el piano |

- **Fuentes:** Bach, Mutopia-2011/09/12-5, dominio público, edición de origen sin declarar (`https://www.mutopiaproject.org/ftp/BachJS/BWV846/wtk1-prelude1/`; MIDI `874e07d0…`).
  Satie, Mutopia-2012/12/23-39, dominio público, sobre Dover (`https://www.mutopiaproject.org/ftp/SatieE/gymnopedie_3/`; MIDI `fd1dceff…`).
- **Lo malo de cada una, dicho antes de oírlas:** Bach y Satie son muy conocidas y se han usado mucho debajo de voces; Codax es la menos vista y la más nuestra, pero también la más arriesgada.
- **Depende de** `agent/GVMG-5-direcciones`: el nivelado del piano se está arreglando ahí y estas muestras usan el mismo código.

## Cómo retomarlo tras un `/clear` (2026-12-24)

Dos encargos estaban en marcha al cerrar la sesión. Antes de repetir nada, mirar si acabaron:

- **Arreglos de `arreglos.py`** (`gw-worker`, `sonnet medium`): worktree `.claude/worktrees/agent-a4ecb1242d2ca0895`, rama `agent/GVMG-5-direcciones`, sin subir. Partía de `6e12ecc`;
  si hay un commit `fix(GVMG-5)` encima, acabó. Si no, `git status` y `git diff` allí. Los 9 puntos: `.git/review-GVMG-5-direcciones.md` (solo en este equipo).
  Después: comprobar las medidas, revisión corta del arreglo, `merge-branch.sh`, y apuntar `muestra-5..7` con sus huellas en `encargos/P-ghffwg.direccion.json`.
- **Notas de Codax:** resultado en `/tmp/claude-1000/s/629257468527/scratchpad/P-h7jkhy-codax/melodia.json` (temporal). Si no está o las notas no se confirman con dos fuentes,
  `voz-1` se cambia por otra obra y se dice a la persona. Wikimedia limitó las peticiones: no insistir con su API.
- **MIDI de Bach y Satie:** en `~/.local/share/galivelop-audio/muestreado/obra/` (`BachBWV846Preludio.mid`, `Gymnopedie3.mid`).
- **Falta:** `voz-1..3` con el código ya arreglado, `encargos/P-h7jkhy.direccion.json` y la Escucha. Las `muestra-5..7` anteriores al arreglo no se dan a escuchar.
