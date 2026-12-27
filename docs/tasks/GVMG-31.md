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
- Solo se miran notas de `la1` a `do7`.
- `tempo`: tramos que no se pisan, cada uno con su paso (de 30 a 300 ppm) y al menos 8 pulsos; `partes`, en cuántas se divide el pulso (2, 3 o 4). Un silencio, un
  rubato o un cambio de paso se quedan fuera de los tramos, y uno que pisa un silencio declarado no vale.
- `motivo`: las notas con el tiempo de cada una, en pulsos o en segundos, solo cuentan las proporciones; tres notas como poco, y la primera en 0. `veces`, cuántas tiene que sonar como poco.
- `nota` solo va con `pide` ataque. `repetido_pct`, más de 0 y hasta 100; `voz_1a4k_db`, cualquier número, solo con `bajo-voz`.

## Qué mira

| Medida | Falla si | Cuándo |
|---|---|---|
| Tonalidad | la declarada queda más de 0,10 de correlación por debajo de la mejor de las 24, o el audio no tiene altura clara | declarada |
| Tempo | en un tramo no hay pulso claro (menos de tres de cada cuatro trozos de 8 s casan), el paso es otro, o el que mejor alinea todos los ataques se aparta más de un 0,35 % y 50 ms | declarado |
| Motivo | las notas, en orden, con sus proporciones (cada una a 50 ms) y sin otra más fuerte en medio, no suenan `veces` veces | declarado |
| Nota en la marca | en la ventana (con 50 ms de holgura) no **empieza** esa nota: sube 6 dB, es pico entre sus vecinas, se oye y no es un armónico | declarada |
| Repetición | más del 30 % de las ventanas de 4 s es casi un calco (0,98) de otra a 1 s o más; lo tenido (con o sin vibrato) y el silencio no cuentan | siempre, desde 8 s |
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

## Lo medido en el paso 1 (2026-12-26)

Sobre las diez aprobadas, con `prototipo/coherencia.py`.

- **Tonalidad:** la verdadera queda a 0,05 como mucho de la mejor y pasa en las diez; con el límite en 0,10 pasan 11 de 230 tonalidades falsas (sobre todo la
  quinta). Altura clara (fuerza en picos que aguantan 0,1 s y sacan 6 dB a los de a dos semitonos): 13 a 59 % en las diez, 2 % o menos en ruido y percusión
  sintéticos; mínimo, 5 %. Notas secas de 0,1 s, 34 %. Límite: un golpe de altura fija repetido cada 0,125 s puede tener tonalidad.
- **Nota en la marca:** se ven las 16 de marca y 36 de las 37 de la melodía del taller, a 37 ms como mucho de su sitio. La floja verdadera, 23 dB bajo el instante más
  fuerte (límite 35). Es armónico (2.º a 5.º) si la nota grave empieza a la vez, 5 dB más fuerte, y la pedida no pasa de lo que daría un timbre corriente
  comparado con otro armónico de la grave: así no se descarta una nota tocada sobre un bajo de pocos armónicos. La octava de arriba: en los sonidos de marca salen
  0 a 3 de más, y **36 de 37 en el piano: ahí no se distingue**. Tampoco un armónico más fuerte que su fundamental (graves de piano).
- **En un golpe de tambor casi no discrimina:** en las marcas de ataque de `pieza-1` de `P-ghffwg` «empiezan» a la vez de 12 a 26 de los 64 semitonos (3 en `cita`), y una nota
  falsa puede pasar (`do#4` en el segundo 0). `nota` solo dice algo donde la nota suena sin percusión.
- **Nota repetida:** si vuelve a tocarse mientras aún suena (caída de 1,5 s o más, o a 0,25 s), no sube 6 dB y **no cuenta**; el fallo dice que ya sonaba. No se
  separa con los ataques del comprobador: en 24 de 27 casos no ve ninguno, y una nota tenida sube hasta 9 dB cuando empieza otra.
- **Motivo:** `sol3-do4-si3-mi4` suena 2 veces en `taller-1-piano`, de 3 escritas (la primera tiene la nota que falta); los tres de marca, una vez, **una octava
  arriba** (`sol4-do5-si4-mi5`). Trozos de la melodía: 33 de 34 de 4 notas, 32 de 33 de 5 y 31 de 32 de 6. Se busca con 0,1 a 6 s entre las dos notas más juntas.
- **La intrusa** solo cuenta si es 2,5 dB más fuerte que las dos notas del Motivo que la rodean (a más de 2 s, desde 3 dB más floja). Falsos: 18 de 450 pares de
  Motivo y pieza (4 %: otra nota 8 de 160, otro orden 10 de 230, otro ritmo 0 de 60). Con acompañamiento `mi3 sol3 la3 sol3` a 0 y −3 dB, 0 rechazos de 24.
- **Límites del Motivo:** pasa `sol sol do do si si mi mi` por `sol do si mi` (las vecinas igual de fuertes no cuentan); con un acompañamiento que toca las
  mismas notas del Motivo (`do4 mi4 sol3`) se rechaza en 10 de 12 a 0 dB y 6 de 12 a −3 dB (la nota repetida de arriba).
- **Sin arreglar:** una nota sostenida que crece después de entrar se fecha a mitad de la subida.
- **Tiempo:** con la tonalidad, un Motivo y diez marcas con nota, 5,9 s en `entera-en` (carga 9).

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
- La voz y la música van cada una con la ganancia de cada trozo donde se oye lo bastante para estimarla, y con la de toda la pieza donde no. Con la voz a la
  ganancia global, una frase hasta 3 dB más floja en la mezcla salía con más sitio del que tiene: sintética, 2 dB más floja, daba 3,5 dB y «vale»; da 1,5 y falla,
  como con esa voz sola ya bajada. En `entera-es` y `entera-en`, con su mezcla en AAC, el peor tramo sigue en 7,1 y 6,6.
- La excepción es `aceptado.voz_1a4k_db` y solo puede bajar el límite.
- **Límite conocido:** un tramo suma las energías, así que una palabra tapada dentro de 2 s de habla seguida puede pasar.

## Lo medido en el paso 2 (2026-12-27)

Sobre las diez aprobadas y las cuatro tomas de contraste, con `prototipo/pulso.py`.

- **Tempo:** se miran los ataques leves del comprobador (con los comienzos de nota de cada semitono, que son demasiados, `taller-1-piano` da 0,44 en su paso, y con
  los claros `B-1-chelo-4-voces` se queda sin ataques). `taller-1-piano`, ajuste 0,99 a 96: pasa a 96 y falla a 93 y a 99 («lo que casa cerca son 96»). `A-5` pasa a
  105 (mide 104,8). `B-1` pasa a 104 de 0 a 26 s y desde los 11,7 s: tras una pausa de más de 3 s el pulso puede volver en otra fase.
- **Se corre:** el paso se estima con todos los ataques del tramo a la vez (a un 4 % del declarado, la fase libre tras cada pausa; una parte de menos de 3 ataques
  no cuenta). Se ve un 0,5 % en `taller-1-piano` (115 ms) y en `A-5` (88 ms), y un 1 % en `B-1`. Sintéticos a 96, de 5 a 40 s, de −3 a +3 %, exactos o con los
  ataques desviados 8 ms (100 sorteos por caso): ninguno de los pasos que se pasan de 0,7 % y 100 ms pasa, y ningún paso exacto falla.
- **Ataques muy separados:** con una nota cada 2 s, otro paso a un 3 % los alinea casi igual. Entre los máximos a menos de un 2 % del mejor vale el más
  cercano al declarado: ataques cada 1,6 a 2,3 s con 4 ms de desvío, en 40 s, a su paso o corridos de un 0,7 a un 1,5 % (3840 corridos), no pasa ningún corrido;
  los exactos rechazados bajan de 323 a 161 de 640 (el resto es por los trozos de 8 s: música lenta). En los sintéticos densos de arriba no cambia nada. Si el
  otro paso cae casi en el declarado (corrido cerca de un 3 %), los ataques no lo distinguen y pasa.
- **Límites del tempo:** **las frases cortas con pausas largas** y otra fase en cada una se rechazan a veces aun a su paso: con frases de 2 s y pausas de 3,3 s o
  más, 8 de 40, porque un trozo de 8 s mezcla dos frases. **El doble del paso pasa** (los ataques caen en una de cada dos líneas), y con más `partes` de las que suenan, igual; la mitad solo se
  distingue si suenan las subdivisiones. Con menos de 50 ms de error en lo mirado no se ve que se corra. No dice dónde cae el primer pulso.
  **Música lenta:** hacen falta 4 ataques en cada trozo de 8 s, así que a 40 o 50 ppm con una nota cada 2 pulsos falla siempre por pocos ataques.
- **Repetición:** ventanas de 4 s con gemela de parecido 0,98 o más: toma 1 de la muestra E, **95 %**; `entera-es`, 5 %; `entera-en`, 1 %; las otras ocho aprobadas
  y las otras tres tomas, 0 % (`entrada-1` y `cierre-6` no llegan a 8 s). **Límite, 30 %**, entre las dos cosas; no sale de ninguna Escucha.
- Cada instante se compara frente a su propio máximo (un acorde que se apaga sigue siendo el mismo) y una ventana con todos sus instantes iguales (0,985) no
  cuenta; para decidirlo, cada instante es la media de 0,2 s: una nota tenida con vibrato (±0,1 a ±0,5 semitonos, 4,7 a 6 Hz) queda en 0,986 o más y 0 %, y un
  ostinato de 0,5 s, en 0,89 o menos. Con instantes de 100 ms, un trozo de 7,777 s de `entera-en` puesto tres veces daba 0 %; con distancias cada 50 ms, 39 %.
- **Límite de la repetición:** una copia que cae a medio instante y se oye pocas veces se escapa (8 pulsos secos a 105 ppm, sintéticos: tres veces, 14 %; seis, más
  del 30 %). Solo ve la copia casi literal, al mismo tono.
- **Tiempo:** en `entera-en` (77 s): 4,6 s la base, 1,3 la repetición y 0,02 el tempo. Sin nada declarado, desde 8 s se calcula la base solo para la repetición.

## Pasos

1. [x] La base por semitonos, la tonalidad, la nota en la marca y el Motivo, con su parte del esquema y sus tests.
2. [x] El tempo y la repetición, con lo mismo, en `prototipo/pulso.py`.
3. [x] El sitio para la voz, en `montaje.py`.
4. [x] Los cuatro Encargos entregados declaran su tonalidad, el Motivo (`P-afnkdj` y `P-rcq2hn`) y el tempo donde hay pulso, y las siete piezas siguen en «vale» con las
   mismas medidas de antes. Sin tempo: `P-afnkdj` (demasiado corto), `P-ghffwg` de 21,2 a 28,2 y de 37,8 a 42,4 s (1 y 4 ataques; hacen falta 8) y `P-h7jkhy` desde que el
   paso cede (56,6 s en español, 57,2 en inglés).
5. [x] Revisión de cada bloque y de cierre, y sus arreglos.

## Hecho cuando

- [x] Cada fila de la tabla tiene un audio sintético que la rompe, con su motivo, y uno sano parecido que pasa.
- [x] Las siete piezas entregadas, «vale» con lo declarado; declarando otra cosa (tonalidad lejana, otro paso, otro Motivo u otra nota), fallan por eso, salvo la nota en un
  golpe de tambor (el límite de arriba).
- [x] `P-ghffwg-muestra-E-1` falla por repetición, y ninguna de las diez aprobadas.
- [x] Un Encargo sin `coherencia` da el mismo veredicto que antes, salvo por la repetición y el sitio para la voz: idéntico al de `802bc86` en las siete piezas y en la
  mezcla con voz de `entera-es` y `entera-en`, tal cual y con variantes (floja, en mono, cortada, tarde): 42 casos.
- [ ] Revisado, y en `version/0.2.0` con el CI en verde.
