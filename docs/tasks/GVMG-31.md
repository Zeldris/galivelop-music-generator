# GVMG-31: coherencia

Quinta tarea del comprobador (0.2.0). Lo que se puede medir de si la música es la que se dijo: tonalidad, tempo, Motivo, qué nota suena en cada marca,
repetición y sitio para la voz. Bloquea (D-20). No abre ninguna decisión de la persona.

**No juzga el gusto.** `docs/ddd.md` (Q-10) prohíbe que un script opine de tempo o armonía: aquí solo se compara el audio con lo que **el propio Encargo declara**, y lo
que no declara no se mira. Las dos medidas que van siempre, la repetición y el sitio para la voz, admiten la excepción de la persona, como el volumen.

## Qué se hace

- `prototipo/coherencia.py`: `coherence_problems(path, piece, levels, attacks, light) -> (fallos, medidas)`. Lo llama `audio_problems` de `prototipo/comprobador.py`, al
  final; las medidas salen en `coherencia`. Solo biblioteca estándar y `ffmpeg`; no importa nada de lo que compone.
- El sitio para la voz necesita la voz: va en `voice_problems` de `prototipo/montaje.py`, con su medida en `voz`.
- La base es la energía de cada semitono (33 a 96 en MIDI) cada 50 ms, a 8 kHz en mono: `math.sumprod` contra una senoide con ventana.
- El comprobador no pasa a tardar más de 10 s más en la pieza más larga (77 s), medido sin otra carga.
- Cada fallo dice qué se pidió, qué hay y, si lo tiene, el segundo. Lo que no se puede mirar es un fallo con su motivo y no calla los demás.

### Lo que declara el Encargo (todo opcional; el esquema sigue siendo `gvmg.encargo/1`, y los de antes valen igual)

```json
"coherencia": {
  "tonalidad": "do mayor",
  "tempo": [{"desde_s": 0, "hasta_s": 25, "ppm": 96, "partes": 2}],
  "motivo": {"notas": [["sol3", 0], ["do4", 0.5], ["si3", 1], ["mi4", 1.5]], "veces": 2}
},
"marcas": {"cambio-1": {"s": 1.88, "margen_s": 0.2, "pide": "ataque", "nota": "mi4"}},
"aceptado": {"repetido_pct": {"valor": 70, "fuente": "Q-n"}, "voz_1a4k_db": {"valor": 1, "fuente": "Q-n"}}
```

- Notas en español, con sostenidos o bemoles y octava (`la4` = 440 Hz; `do4` = MIDI 60).
- `tempo`: tramos que no se pisan, cada uno con su paso; `partes`, en cuántas se divide el pulso (2, 3 o 4). Un silencio, un rubato o un cambio de paso se quedan
  fuera de los tramos.
- `motivo`: las notas con el tiempo de cada una, en pulsos o en segundos, solo cuentan las proporciones. `veces`, cuántas tiene que sonar como poco.
- `nota` solo va con `pide` ataque.

## Qué mira

| Medida | Falla si | Cuándo |
|---|---|---|
| Tonalidad | la declarada se parece bastante menos que la mejor de las 24 (diferencia de correlación; límite por medir, de partida 0,15) | declarada |
| Tempo | en un tramo no hay pulso claro, su paso se aparta del declarado, o se corre a lo largo del tramo | declarado |
| Motivo | las notas, en orden y con sus proporciones, no suenan `veces` veces | declarado |
| Nota en la marca | en la ventana de la marca no **empieza** esa nota: tiene que subir, ser más que sus semitonos vecinos y oírse | declarada |
| Repetición | demasiada parte de la pieza (4 s seguidos) es casi un calco de otra, a 1 s o más | siempre, desde 8 s |
| Sitio para la voz | mientras se habla, de 1 a 4 kHz la voz saca a la música menos de 3 dB en el peor tramo de 2 s hablados (`voz.voz_1a4k_db`) | `bajo-voz` |

## Lo medido en el tanteo (2026-12-26)

Sobre las diez aprobadas de `familias.json` y, de contraste, cuatro tomas de ACE-Step de `P-ghffwg` (`trabajo/`, la 1 de cada muestra). Los umbrales definitivos los fija cada paso.

- **Tonalidad:** la verdadera es la mejor en siete de las diez; en `entrada-1`, `cierre-6` y `A-5` gana su quinta por 0,05, 0,04 y 0,03. **No distingue una tonalidad de su quinta** (do y
  sol); de la relativa menor sí: do mayor 0,87 a 0,90, la menor 0,58 y 0,59.
- **Nota en la marca:** con 6 dB de subida se ven todas las de los tres sonidos de marca (16) y 36 de las 37 de la melodía de `taller-1-piano`. La que falta repite una que aún
  sonaba en el acorde. Pidiendo la nota a 1 semitono, 0 % de aciertos falsos; a 2, 0 % (12 en `entrada-1`); a 3, 8 a 12 %.
- **Tempo** (ajuste de los ataques a media parte del pulso; 1 es exacto): `taller-1-piano`, 0,99 en 96,0; `A-5`, 0,85 en 104,8 (va a 105, con la segunda corchea tarde);
  `B-1-chelo-4-voces`, 0,58 entera, porque el pulso se para y vuelve a los 11,7 s, y de 0,81 a 0,96 en trozos de 8 s desde ahí. A un ±3 % del paso, 0,15 a 0,22 en las dos primeras.
- **Repetición:** ventanas de 4 s con una gemela de parecido 0,99 o más: **64 % en la toma 1 de la muestra E**, y 0 % en las diez aprobadas y en las otras tres. Con 0,97, 75 % en ella, y 10 y 2 % en
  `entera-es` y `entera-en` (Bach repite compases). La persona rechazó las muestras por «simple, ruidoso y repetitivo»: esto solo ve la copia casi literal, no un
  ritmo pobre.

Fuera: decir si una melodía o un ritmo gustan (la Escucha), el Motivo transportado o variado (GVMG-37 y la Biblioteca), y las listas de audios rotos por comprobación (GVMG-33).

## Lo medido en el paso 3: el sitio para la voz (2026-12-26)

Sobre `entera-es` y `entera-en` (aprobadas) con su mezcla y su voz sola (`borrador-es.mp4` y `borrador-en.mp4` desde el segundo 3,2), y con otra música puesta
en su sitio al mismo volumen integrado mientras se habla (repetida si es más corta; el ruido es blanco, filtrado de 1 a 4 kHz con `ffmpeg`). Cifras en dB que la
voz saca a la música de 1 a 4 kHz, con la ganancia que lleva cada una en la mezcla; en cada celda, español e inglés. Los tramos se cuentan en trozos de 0,1 s
**con voz**, no en reloj.

| Música | Todo lo hablado | Peor tramo de 1 s hablado | de 2 s | de 3 s |
|---|---|---|---|---|
| La aprobada | 14,1 y 13,8 | 3,8 y 2,0 | **7,1 y 6,6** | 7,4 y 8,1 |
| Piano `A-5` | 12,8 y 12,4 | 1,1 y 2,1 | 4,2 y 5,8 | 6,6 y 6,2 |
| `B-1-chelo-4-voces` | 16,7 y 16,5 | 4,4 y 2,5 | 9,2 y 5,6 | 10,9 y 9,4 |
| `pieza-1` (guerra) | 11,0 y 10,2 | -0,7 y -2,6 | 2,4 y 1,4 | 3,3 y 1,7 |
| Ruido de 1 a 4 kHz | 1,8 y 1,4 | -4,4 y -7,9 | -3,5 y -4,4 | -2,9 y -3,0 |

- **Se juzga el peor tramo de 2 s hablados** (la media de toda la pieza esconde una frase que no se entiende): con 1 s las aprobadas bajan según la palabra y el
  idioma, y con 3 s `pieza-1` en español pasa. Una pausa o una palabra corta entre pausas no queda sin juzgar: se junta con los trozos hablados de al lado.
- **Límite, 3 dB:** las aprobadas lo pasan por 3,6 como poco; el ruido falla por 6,5 como poco, y `pieza-1` también falla. No sale de ninguna Escucha: es el
  hueco entre las dos cosas.
- Solo cuentan los trozos en que suena la voz (hasta 20 dB bajo su media) y tiene algo de 1 a 4 kHz (más de 40 dB bajo su total); los que no, una interjección o
  una respiración, se dicen en `voz.voz_1a4k_sin_juzgar_s` (0,5 s en la española, 0 en la inglesa).
- La música va con la ganancia de cada trozo donde se oye lo bastante para fiarse de ella, y con la de toda la pieza donde no.
- La excepción es `aceptado.voz_1a4k_db` y solo puede bajar el límite.
- **Límite conocido:** un tramo suma las energías, así que una palabra tapada dentro de 2 s de habla seguida puede pasar.

## Pasos

1. [ ] La base por semitonos, la tonalidad, la nota en la marca y el Motivo, con su parte del esquema y sus tests.
2. [ ] El tempo y la repetición, con lo mismo.
3. [x] El sitio para la voz, en `montaje.py`.
4. [ ] Los cuatro Encargos entregados declaran lo que ya dice su Entrega (tonalidad, tempo y Motivo), y las siete piezas siguen en «vale» con las mismas medidas de antes.
5. [ ] Revisión y sus arreglos.

## Hecho cuando

- [ ] Cada fila de la tabla tiene un audio sintético que la rompe, con su motivo, y uno sano parecido que pasa.
- [ ] Las siete piezas entregadas, «vale» con lo declarado; declarando otra cosa (tonalidad lejana, otro paso, otro Motivo u otra nota), fallan por eso.
- [ ] `P-ghffwg-muestra-E-1` falla por repetición, y ninguna de las diez aprobadas.
- [ ] Un Encargo sin `coherencia` da el mismo veredicto que antes, salvo por la repetición y el sitio para la voz.
- [ ] Revisado, y en `version/0.2.0` con el CI en verde.
