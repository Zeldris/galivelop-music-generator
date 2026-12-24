# Por qué P-ghffwg suena a principiante, y qué hacer

Marcas: [O] tratado o manual abierto · [E] estudio con datos · [Op] opinión de practicante · [C] juicio propio.
«Leído/medido» es comprobable en el código o el audio; que eso sea la *causa* de lo que oyó el cliente es siempre [C].
Rutas: rama `agent/GVMG-5-plan-musical`, `prototipo/`.

## 1. Diagnóstico (por peso estimado [C])

1. **El motivo ha perdido su ritmo.** `ghffwg.mjs:45-46, 51-53, 68-69, 88` colocan cada nota en `k*B`: una por pulso. La C3, que gustó,
   usa las MISMAS alturas (mi sol la sol do) con duraciones .75 .75 1 .5 1.6 y swing (`lofi.mjs:15`). En la caja, ~70 % de las
   distancias entre ataques son de un pulso (medido en la ficha). El plan guarda el motivo sin duraciones (`motivo.notas`): el origen.
2. **La frase no encaja con el compás.** Ciclo de 7 pulsos (5 notas + 2) y espejo en el pulso 7, sobre un vals de 3 (`:45-46, :52`).
   El motivo entra en los pulsos 0, 7 y 13: cada vez en un tiempo distinto. El do final cae en tiempo 2 (compás de Am) y el
   espejo acaba en mi sobre sol mayor, nota ajena al acorde. Melodía y acordes se escribieron por separado.
3. **La «armonía» casi no cambia.** `:40`: `C` y `Am` tienen las mismas notas arriba `[55,60,64]`; solo cambia el bajo. Todo en posición
   cerrada entre sol3 y mi4, sin tensiones ni conducción pensada; progresión C-Am-F-G reiniciada en cada tramo (`:44, :50, :67`).
   La C3 usa acordes con séptima y novena sin fundamental que se mueven por grados (`lofi.mjs:16`).
4. **Un solo patrón de acompañamiento.** `:35`, arpegio `[0,1,2,1,2,1]` en corcheas, idéntico en todos los compases (unos 17). No hay
   «um-pa-pa»: el bajo da una nota larga (`:37`) y el vals no se siente como vals.
5. **No hay capas independientes.** El colchón repite las notas del arpegio (`:37`); el piano dobla la melodía a la octava el 100 % del
   tiempo (`:32`); el bajo solo da fundamentales. Son melodía + un acorde: sin contramelodía, respuesta ni línea de bajo. El arpegio llega
   a mi4, donde está la nota grave de la melodía doblada: se pisan. La caja va en mi5-do6, con un hueco por encima del acompañamiento.
6. **«Espejo» = retrogradación literal** (`:46, :69`): mi sol la sol do / do sol la sol mi. En pentatónica suena a subir y bajar, como
   un ejercicio. No hay secuencia, fragmentación, respuesta ni clímax: el do6 aparece en cada vuelta.
7. **Las notas «torcidas»** (`:54-55`) bajan un semitono (re#5 contra el mi del acompañamiento) y dos de ellas además mueven el ataque
   (hasta 0,25 s). Sin ver el vídeo, se oye como un niño que se equivoca de tecla. Es intencionado; el efecto es [C].
8. **Un tercio sin melodía.** No hay caja entre 35,8 y 59,9 s; el nivel baja de unos -15 a -25/-35 dB (medido). Las «notas sueltas» de
   `:78-79` son una lista fija sin dirección.
9. **Resolución coja.** `:86-87`: el sol dura 4 pulsos pero `bar` solo toca 3 (un pulso casi vacío), y la tónica llega en tiempo 2 de compás.
10. **Instrumentos.** FM de dos operadores (`instrumentos.mjs:35-43`), caja casi senoidal (`prueba.mjs:57-60`), colchón de senos
    (`:62-68`): tres timbres de la misma familia, sin ataque ni resonancia reales. Azar de ±12 % en intensidad en vez de fraseo.
    Que «piano + caja en octavas» suene a juguete es [C], el más plausible para «elección de instrumentos».

### Medidas (ffmpeg y FFT propia)

| | P-ghffwg (70 s) | C3 (23 s, con batería) |
|---|---|---|
| 20-60 Hz (relativo al total) | -41 dB | -15 dB |
| 2-4 kHz / 4-8 kHz | -32 / -36 dB | -25 / -23 dB |
| 8-16 kHz | -100 dB (no hay nada) | -24 dB |
| lado/medio; correlación L-R | -11 dB; 0,86 | -15 dB; 0,94 |
| LRA / cresta | 15,9 LU / 16 dB | 7,3 LU / 15 dB |
| ataques por segundo (estimados) | 2,7 | 2,5 |

[C] La anchura y la densidad NO son el problema. Sí: sin aire ni subgrave (filtros `lp` en `prueba.mjs:77-78, 207`, `ghffwg.mjs:98`) y
nivel muy desigual. La comparación mezcla la batería, que aquí está prohibida: parte de la diferencia es inevitable.

## 2. Qué separa la escritura de oficio

- **Frase.** Frase de tipo oración o periodo: idea básica, repetición o respuesta, continuación y cadencia; antecedente con cadencia débil
  y consecuente que cierra. [O] [Open Music Theory, forma](https://viva.pressbooks.pub/openmusictheory/part/form/) (leído solo en resumen de buscador).
  Schoenberg: motivo básico, repetición complementaria, reducción y «liquidación» hacia la cadencia. [O] secundaria,
  [Wikipedia](https://en.wikipedia.org/wiki/Sentence_(music)).
- **Contorno.** Un único clímax por línea, sin acabar en él; arco; movimiento contrario entre voces para que sean independientes. [O]
  [OMT, contrapunto](https://viva.pressbooks.pub/openmusictheory/chapter/species-counterpoint/) (solo resumen de buscador).
- **Orquestación** [O] [Rimsky-Korsakov](https://gutenberg.org/files/33900/33900-h/33900-h.htm): la melodía debe destacar por contraste de timbre o
  refuerzo; la armonía se distingue «not only in fullness and intensity of tone, but also in colour»; intervalos amplios abajo y cerrados
  arriba; sin huecos en el centro; ningún timbre arregla una mala conducción de voces («faulty progression of parts»).
- **Arreglo** [Op] [Sound on Sound, Arranging Pop](https://www.soundonsound.com/techniques/arranging-pop): unas cinco partes como mucho, simples
  e interactuando; usar registros distintos a lo largo de la pieza; contramelodías que se sostengan solas; repetición equilibrada con
  novedad; el bajo rellena huecos; decidir el final antes; dejar sitio a la voz.
- [C] Aplicado aquí: primer plano (una melodía con ritmo propio), segundo (una respuesta o contramelodía en otro timbre que se mueve
  cuando la melodía para), fondo (acordes que conducen voces con nota común y grado) y bajo que camina hacia el acorde siguiente.
  La contención es quitar el doblaje permanente, no quitar la melodía 24 s.

## 3. ¿Componen bien los modelos de lenguaje nota a nota?

No todavía, sin ayuda.
- [E] [Zhou et al., jul 2024](https://arxiv.org/html/2407.21531v1): razonamiento musical multipaso pobre; GPT-4 «generates repetitive and
  simple rhythm without enough progression and variation». Es exactamente nuestro fallo.
- [E] [ComposerX, abr 2024](https://arxiv.org/pdf/2404.18081): varios agentes (GPT-4) ganan a uno solo; solo 18,4 % de piezas «buenas» según
  expertos; en prueba de Turing 32,2 % pasan por humanas frente a 55,4 % de las humanas. Declaran falta de matiz, fraseo, dinámica,
  alineación de voces y cadencias sin cierre.
- [E] [ABC-Eval, sep 2025](https://arxiv.org/abs/2509.23350): limitaciones notables en comprensión simbólica. [E]
  [LilyBench, jun 2026](https://arxiv.org/pdf/2606.08722) (modelos abiertos pequeños): compilan, pero fallan en estructura.
- [E] [Libretto, jun 2026](https://arxiv.org/pdf/2606.22708): representación por compases y voces + medir + revisar: relleno de huecos 12→39 %,
  pieza entera 62→94 % de «aprobados»; recuperar ejemplos reales: 25→75 %. Aprueban *filtros estructurales*, no un oyente.
- [E] parcial: elegir la mejor de N mejora con techo, en audio y con juez automático
  ([CMI-RewardBench, 2026](https://arxiv.org/pdf/2603.00610), visto solo en resumen de buscador).
- Ninguno de estos estudios mide modelos actuales de Claude. No encontré ninguno sobre arreglar melodías de dominio público con LLM.

**JavaScript:** como formato de salida vale (es una lista de tiempo y altura). Como lugar donde *componer*, no [C]: bucles y tablas de
acordes invitan a repetir, no se ven las voces por compás y ya se perdió el ritmo del motivo. Además el sintetizador casero limita el
timbre aunque las notas fueran buenas. Camino sensato [C], en este orden:
1. Partitura aparte del código (ABC o JSON por compás y voz, con duraciones), que el `.mjs` solo interprete.
2. Partir de material que ya es bueno: un vals o tonada de dominio público y arreglarlo (la mejora con ejemplos tiene apoyo [E]; que
   sirva para nosotros es [C]). Choca quizá con «no imitar canción» de `AGENTS.md`: lo decide la persona, y hay que verificar la licencia de la edición.
3. Instrumentos grabados libres (VCSL con sfizz, el plan B de `docs/ddd.md`); piano o guitarra de verdad como primer plano.
4. Plan → 4-6 bocetos de 8 compases distintos en ritmo y timbre → la persona elige → desarrollar solo ese → crítica con la lista.
5. Si tras dos rondas no supera a la C3, el problema es el método: pedir a un músico la melodía y el arreglo, o usar el Motor.

## 4. Lista de comprobación de un boceto

**Lo mide un script** (sobre la partitura; umbrales [C], avisos y no aprobado):
- [ ] Ningún valor de duración ocupa más del 60 % de las notas de la melodía; al menos 3 valores; hay algún silencio dentro de la frase.
- [ ] Frases en compases enteros (salvo anacrusa); las repeticiones del motivo entran en la misma posición métrica o se declara por qué.
- [ ] En tiempo fuerte, nota del acorde o disonancia que resuelve por grado.
- [ ] Un solo punto más alto por frase; ámbito entre una 6.ª y una 12.ª; los saltos grandes se compensan en sentido contrario.
- [ ] Dos acordes seguidos no tienen las mismas voces; las voces se mueven poco; sin octavas o quintas paralelas entre voces independientes.
- [ ] El bajo no es solo fundamentales largas; llega al acorde siguiente por grado al menos a veces.
- [ ] El acompañamiento no repite el mismo patrón más de 4 compases sin variar.
- [ ] Ninguna voz dobla a otra más de la mitad de la pieza; melodía y acompañamiento no comparten registro; sin hueco central.
- [ ] Ningún tramo de más de 8 s sin melodía ni respuesta que no esté en el plan.
- [ ] La cadencia final cae en tiempo fuerte sobre tónica, sin compás cojo.
- [ ] Audio: espectro por bandas, LRA, sonoridad y pico frente a la referencia.

**Solo lo oye la persona:** si la melodía se recuerda y se puede tararear; si los timbres suenan a instrumento o a juguete; si empastan;
si respira (rubato, fraseo); si las notas «fuera de sitio» se entienden como intención; si va con las imágenes y deja sitio a la voz;
si el final cierra; si gusta más que la C3. Pasar el script no dice nada de esto.

## No verificado
- No he oído nada: el vínculo entre medidas y «suena a niño» es inferencia.
- Open Music Theory, Geneseo y el espejo de Nebraska dieron 403: OMT va por resúmenes de buscador. De Rimsky-Korsakov leí solo parte.
- Las citas de las páginas web pasan por un modelo de extracción; cotejar antes de citar textualmente. Los tres PDF de arXiv sí se leyeron en texto.
- Los ataques por segundo salen de un detector casero; la C3 es un bucle corto con batería.
