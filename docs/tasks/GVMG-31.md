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
"aceptado": {"repetido_pct": {"valor": 70, "fuente": "Q-n"}, "voz_1a4k_db": {"valor": 6, "fuente": "Q-n"}}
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
| Tempo | en un tramo no hay pulso claro, su paso se aparta del declarado, o se corre a lo largo del tramo | declarado |
| Motivo | las notas, en orden, con sus proporciones (cada una a 50 ms) y sin otra más fuerte en medio, no suenan `veces` veces | declarado |
| Nota en la marca | en la ventana (con 50 ms de holgura) no **empieza** esa nota: sube 6 dB, es pico entre sus vecinas, se oye y no es un armónico | declarada |
| Repetición | demasiada parte de la pieza (4 s seguidos) es casi un calco de otra, a 1 s o más | siempre, desde 8 s |
| Sitio para la voz | mientras se habla, de 1 a 4 kHz la música queda demasiado cerca de la voz | `bajo-voz` |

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

## Pasos

1. [x] La base por semitonos, la tonalidad, la nota en la marca y el Motivo, con su parte del esquema y sus tests.
2. [ ] El tempo y la repetición, con lo mismo.
3. [ ] El sitio para la voz, en `montaje.py`.
4. [ ] Los cuatro Encargos entregados declaran lo que ya dice su Entrega (tonalidad, tempo y Motivo), y las siete piezas siguen en «vale» con las mismas medidas de antes.
5. [ ] Revisión y sus arreglos.

## Hecho cuando

- [ ] Cada fila de la tabla tiene un audio sintético que la rompe, con su motivo, y uno sano parecido que pasa.
- [ ] Las siete piezas entregadas, «vale» con lo declarado; declarando otra cosa (tonalidad lejana, otro paso, otro Motivo u otra nota), fallan por eso.
- [ ] `P-ghffwg-muestra-E-1` falla por repetición, y ninguna de las diez aprobadas.
- [ ] Un Encargo sin `coherencia` da el mismo veredicto que antes, salvo por la repetición y el sitio para la voz.
- [ ] Revisado, y en `version/0.2.0` con el CI en verde.
