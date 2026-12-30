# P-b9n7r3: dos bases cortas para clips

Petición de `galivelop-social-manage`, aceptada por la persona el 2026-12-24 (GVMG-85). Texto completo: `gvsd show P-b9n7r3`.
**Los clips no han salido:** aquí, que es público, no se cuentan ni se citan.

Vale la forma del mensaje del 2026-12-24 a las 17:37, que sustituye a la del texto inicial, y la fecha de la B del mensaje de las 18:16.

## Qué se pide

- **A**, 26 s, antes del 7 de enero de 2027. **B**, 26 s, para el 18 de enero (antes, el 25), con las voces en pistas sueltas: aún no se sabe si serán dos, tres o cuatro.
- Los silencios son parte de la pieza. Si no se clava la forma, partes sueltas que encajen.
- Instrumental, sin vinilo, soplo ni eco marcado, sin saturar, con modelo, licencia y semilla. No se descarta por volumen: se dice cuál tiene.
- Dos o tres candidatas de cada una, con una frase de por qué. Si ninguna es buena, se dice.
- WAV de 48 kHz y 24 bits, MP3 y JSON de tiempos en `~/.local/share/galivelop-audio/escuchas/social-2027-01/{a,b}/`, avisado en el Hilo.

## Pasos

1. [x] Dirección musical de la A, decidida con la persona.
   - [x] Q-61 a Q-64, contestadas el 2026-12-25: dos fragmentos para elegir de oído, unos 105 golpes por minuto sin batería, golpe de metal suave con
     silencio de verdad detrás, y la vez torcida con una nota equivocada, afinada y en serio.
   - [x] Fragmentos `base-A-madera` (marimba, strumstick, contrabajo pellizcado) y `base-A-cuerda` (arpas, salterio, contrabajo pellizcado):
     `prototipo/bases.py`, en `escuchas/base-A/`. La misma música y el mismo golpe; 14,5 s con el golpe y el silencio (de 1,75 a 2,6 s, a cero), −19,2 LUFS.
     Notas del canto a 6 cents o menos de su sitio. El golpe es una campana tubular con una campanilla nepalí, apagadas con la mano.
   - [x] **Elegida `base-A-madera`** (la persona, 2026-12-25, Q-65: «madera»). Del golpe, la nota torcida y el paso no dijo nada.
2. [x] Candidatas de la A, Escucha y entrega.
   - [x] Tres candidatas de 26 s: `python3 prototipo/bases.py hacer --obra A`, en `escuchas/base-A-26/`, con `tiempos.json` y las pistas de música y golpe
     sueltas. −19,4 LUFS las tres. Tiempos pedidos, con menos de 0,5 s de diferencia; a cero de 2,2 a 4,0 y de 19,2 a 20,9 s.
     `A-1`, la del fragmento, con las tres preguntas iguales también por debajo; `A-2`, se suma un instrumento en cada repetición y todos arropan la nota
     equivocada; `A-3`, otra melodía, pregunta el strumstick y la marimba marca el paso.
   - [x] **Rechazadas las tres** (la persona, 2026-12-25, Q-66: «demasiado agudas… parece un xilófono cuando buscamos más piano de cola»). De la forma no
     dijo nada: se conserva. Su código es el de `6448e04`.
   - [x] Dos candidatas con piano de cola, la melodía una octava más abajo y un golpe más grave (solo la campana tubular, en re): `A-4`, piano y contrabajo
     pellizcado; `A-5`, con arpa, se suma algo en cada repetición. En `escuchas/base-A-piano/`, −18,4 LUFS las dos, picos de
     −3,2 y −4,0 dBTP; la banda con más energía baja de 500-2000 Hz a 150-500. Notas del canto a 10 cents o menos, silencios a cero.
   - [x] **Elegida `A-5`** (la persona, 2026-12-25, Q-67: «me quedo con a5»). Le choca un poco el silencio entre el primer golpe y la música, pero entiende
     que tiene sentido. Se queda en 1,8 s, como pide el encargo, salvo que diga otra cosa; la alternativa ofrecida es dejar sonar la campana cerca de un
     segundo más, con la música entrando igual en el segundo 4. Se entrega solo A-5, y se dice que la eligió la persona.
   - Para la entrega: el piano es Salamander, **CC BY 3.0: crédito obligatorio** (`motor/muestreado.md`). Decirlo, y que la persona lo prefirió a la madera.
   - [x] Revisión de `d81db46..d0b4900` (`prototipo/`), 2026-12-25: 1 media y 5 leves, todas aceptadas. El commit de los arreglos lleva `Findings: 6`.
   - [x] Arreglos, los cinco primeros; el sexto queda pendiente:
     1. Media: `inside` llama a `mix_parts` sin `measure_width=sonido.WIDTH`: el piano se nivela mal y la nota equivocada sale unos 1,9 dB más fuerte.
     2. `make` sin test de que llama a `check_folder` y `check_outside_repo`.
     3. `times` tiene que sacar los tiempos de `golpes`, `silencios`, `entradas` y `RINGS`, con el mismo resultado que hoy.
     4. `CREDIT` repetido: usar `arreglos.CREDIT` y la clave `creditos`; el comentario de `TOP` dice sol y es sol sostenido.
     5. `marcha.py`: `gritos.licencia` dice «sin comprobar» y ya lo está (`docs/tasks/P-nqezbg.md`, paso 6).
     6. `strike`, `hush`, `perform` e `inside`, sin tests: pendiente, en `docs/records/pending.md`.
   - [x] Regenerada en `escuchas/base-A-piano-2/` (la que oyó la persona sigue en `base-A-piano/`) y medida: −18,7 LUFS, pico de −4,2 dBTP, los mismos
     tiempos, silencios a cero, canto a 10 cents o menos. En la hoja es `A-5-corregida`.
   - [x] La persona da el sí a entregar la corregida, con el silencio como está (2026-12-25, Q-68: «si»).
   - [x] Copiada a `escuchas/social-2027-01/a/` (mezcla en WAV y MP3, pistas de música y golpe, `tiempos.json`, `fuentes.json`; sha256 comprobados) y
     avisada en el Hilo el 2026-12-25 con `gvsd reply`: `gvsd` no tiene entregas parciales, y la Petición se cierra con la B.
   - [x] **Encaja y está montada**, con el sí de la persona (aviso `A-80y2gp` de video-generator, 2026-12-25). La recortaron con las pistas sueltas: primer
     silencio un pulso más corto, fuera la segunda de las tres frases iguales y el golpe largo también al volver. No hay que rehacer nada.
3. [ ] Lo mismo con la B, para el 18 de enero.
   - El número de voces depende de `P-3r5ybg`, que vence el 20 de enero, después de la fecha de la B: no se espera, y vale con dos, tres o cuatro.
   - [x] Dirección musical: Q-75 a Q-80, contestadas por la persona el 2026-12-25 («seguimos tus recomendaciones»).
   - [x] Dicho en el Hilo el 2026-12-25 que no esperamos al número de voces.
   - [x] Dos candidatas de 26 s con `python3 prototipo/relevo.py hacer --salida …`, en `escuchas/base-B/`: `B-1-chelo` (chelo, piano, arpa, trombón; re mayor)
     y `B-2-piano` (piano, chelo, trombón, arpa; sol mayor). 104 golpes por minuto. Son cuatro frases que se reparten cuatro, tres o dos voces con los mismos
     tiempos (`tiempos.json`); las pistas (`pulso`, `contrapulso`, `brasa` y `voz-<n>-de-<voces>`) suman exactamente cada mezcla.
   - [x] Primera Escucha (Q-81, 2026-12-26), sin elegir: «son muchas y solo con el sonido cuesta mucho saber si los silencios encajan». Todas le suenan claras.
   - [x] **Elegida `B-1-chelo`** (la persona, 2026-12-26, Q-82: «así sí! me quedo con chelo»), en la segunda Escucha: solo dos vídeos, `1-chelo.mp4` y `2-piano.mp4`, con un boceto animado, en `escuchas/base-B-video/` (en `hacer/`, sus scripts).
   - [x] Revisión de `7abd68f..09f17c5` (`prototipo/`), 2026-12-26: 5 leves, todas arregladas; ninguna cambia el audio ni los tiempos.
   - [x] Copiada a `escuchas/social-2027-01/b/` (mezclas de cuatro, tres y dos voces en WAV y MP3, `pistas/`, `tiempos.json`, `fuentes.json`; sha256 y sumas
     comprobados).
   - [x] Entregada el 2026-12-26 (commit `7464ba7`, con rutas, tiempos, volumen y crédito en el Hilo), con el CI en verde. La cierra el Origen.
