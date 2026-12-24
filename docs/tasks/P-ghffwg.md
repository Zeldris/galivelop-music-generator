# P-ghffwg: música sin voz de las escenas 5 a 7 (70,4 s)

Petición de `galivelop-video-generator`, aceptada por la persona el 2026-12-23. Prioridad baja: antes va la música de presentación del canal.
Texto completo, con la tabla de marcas: `gvsd show P-ghffwg`.

## Qué se pide

El vals de la B (92 BPM, arpegio y caja de música), sin batería, golpes ni efectos. 70,4 s exactos, WAV estéreo 48 kHz, -14 LUFS y pico de -1 dBTP o
menos, con ficha JSON y las marcas usadas. Silencios solo de 42,4 a 44,8 y de 58,8 a 59,9; las marcas pueden moverse hasta 0,3 s.
Preguntan si se puede generar desde un JSON con duración, marcas y silencios.

## Cómo se hace (Q-9, 2026-12-23)

La persona aprueba el rol de compositor y productor en pequeño: un plan musical en JSON (plantilla en `docs/research/compositor-productor.md`) con su
comprobador, estrenado aquí. La skill del rol, después de una Escucha que lo confirme.

## Pasos

1. [ ] Plan musical en JSON, `encargos/P-ghffwg.plan.json`, y su comprobador (`prototipo/plan.mjs`), con un test por regla.
2. [ ] Música desde ese plan, partiendo de `prototipo/prueba2.mjs`, con las comprobaciones del audio (duración, silencios, huecos, cola, medidas).
3. [ ] Escucha de la persona.
4. [ ] Entrega por `gvsd deliver`.

## Escucha (2026-12-23): rechazada

La persona: suena a niño que está aprendiendo a tocar. El fallo está en lo elegido (instrumentos y cómo se combinan), no en la ejecución, y en no
haber definido antes qué música pide el vídeo. No se entrega. El plan y sus comprobadores miden tiempos, silencios y nivel, no si es buena música.

## Dirección musical (en curso, 2026-12-23)

La persona pide investigar en serio cómo decidir qué componer, mirar qué caminos tienen ya los repos de vídeo, `social-manage` y voces, y que las mejoras
vivan de forma determinista sin limitar.

- **El vídeo montado** (visto en fotogramas; no se había mirado antes de componer):
  `galivelop-video-generator/content/proyectos/tarkor/2026-12-23/02-simetria-prueba-5-7/media/video.mp4`, 70,4 s. Madera oscura, oro viejo, balanza
  medieval, un pequeño misterio y humor seco. La caja de música y el vals no pegaban. Elegir la B frente a la A no era aprobar un estilo.
- **Investigaciones hechas:** `docs/research/direccion-musical.md` (cómo se decide y cuatro direcciones para este vídeo), `oficio-composicion.md` (por qué
  suena a principiante) y `medios-musica.md` (ACE-Step, muestras grabadas, evaluadores). Las tres, sin oír nada.
- **Repos hermanos, lo reutilizable:** tres enfoques hechos sin verse y la persona elige con los tres delante
  (`galivelop-video-generator/.claude/skills/gvv-guion-grafico/SKILL.md:14-31`); «un sí a una propuesta única es provisional», dos o tres caminos
  distintos de verdad y muestra barata (`galivelop-social-manage/docs/metodo.md:11-46`); criterios de sí o no, algunos eliminatorios y cambiables por
  proyecto (`galivelop-voice-generator/gvoice/listening.py`); biblia de Tarkor, «la madera sostiene, el oro remata», sin épica de tráiler y sin sección de
  sonido (`galivelop-image-generator/docs/marcas/tarkor/biblia.md`); `video.mjs mix` cambia solo el audio de un vídeo.
- **Ya estaba escrito y no se siguió:** `docs/research/audio-sistema.md` concluía el 2026-12-22 dejar de sintetizar música con código.
- **Idea contada a la persona, sin decidir:** obligar en el proceso, no en el gusto. Un script bloquea la pieza entera sin una dirección elegida por la
  persona entre varias muestras distintas; otro avisa y deja seguir con un motivo; un registro de Escuchas guarda lo elegido y lo rechazado, por caso.
  Género, instrumentos y medio quedan libres, siempre hay una opción fuera de lo conocido y cada regla dice de qué Escucha salió.
- **Después:** propuesta a la persona, muestras cortas sobre este vídeo y su elección.
- **Rama `agent/GVMG-5-plan-musical`** (`50e0812`, en local, revisada y con sus 3 hallazgos arreglados): plan en JSON, comprobadores y el vals rechazado.
  Sin fusionar hasta saber qué parte sirve. Leves sin arreglar: el fundido de 1,2 s de `prueba.mjs` hace casi inútil el control de la cola;
  `capture_output` oculta el error del comprobador; falta el aviso de compases de melodía iguales seguidos.

## Escucha de las cuatro muestras (2026-12-23): rechazadas

Palabras de la persona: «las 4 suenan mal, el tirmo es simple, ruidoso y repetitivo.....prioriza la calidad del sonido....es como que los agudos chirrian y los graves vibran demasiado».

- **Medido, no oído:** energía por debajo de 60 Hz a 10-13 dB del total en las cuatro (aunque la C3, que gustó, está en 13); la banda de 2 a 5 kHz va de -58 a -35 dB según la muestra (C3: -43): unas muy apagadas y otras ásperas. La muestra 2 casi no tiene dinámica (0,9 LU).
- **Parte nuestra, sin demostrar que sea la causa:** los recortes pasaron dos veces por el limitador (ataque 5 ms, caída 80 ms) para llegar a -14 LUFS, y no hay filtro de subgraves.
- **Qué cambia:** primero el sonido, después el estilo. Prueba de sonido corta con instrumentos grabados (CC0), sin vídeo, sin empujar el volumen y con una obra de dominio público escrita por un compositor, para que la composición nuestra no se confunda con el sonido. Es material de prueba, no una entrega.
- ACE-Step turbo no se vuelve a ofrecer para esta petición sin resolver antes su sonido.
- **Dónde escucha la persona** (respuesta del 2026-12-23): «con cascos y por el altavoz de la pantalla (tv)». El defecto no se explica solo por un altavoz pequeño. Cada mezcla se comprueba para los dos: subgraves y aspereza (cascos), graves de 80 a 250 Hz y suma a mono (tele).

## Prueba de sonido en curso (2026-12-23): cómo retomarla

- Tres subagentes, cada uno en su rama y worktree local (`.claude/worktrees/`), sin subir hasta fusionar: `agent/GVMG-5-sonido` (`sonido-1..4`, `fuentes.json`), `agent/GVMG-5-flash` (`flash-1..3`, `flash.json`) y `agent/GVMG-5-stable` (`sa3-1..3`, `sa3.json`; pesos Q8 ya autorizados). Si se cortan: `git log` y `git status` en cada worktree antes de repetir nada.
- Al volver cada uno: comprobar los audios con ffprobe y ebur128 (mismo volumen, sin limitador, suma a mono), revisar su código con un `gw-reviewer`, fusionar con `merge-branch.sh` y subir.
- Después, Escucha de la persona, primero con cascos y luego en la tele: ¿suena limpio?, ¿suena natural? Sin hablar aún de estilo. Sus palabras van a `docs/records/escuchas.jsonl`.
- Dejar al menos 15 GB libres en disco; los pesos de lo que se descarte se borran solo con permiso de la persona.
- Buzón mirado el 2026-12-23 a las 20:29 UTC: sin mensajes nuevos. Video-generator no sabe que las primeras muestras se rechazaron.
- **`sonido-1..4` listos para la Escucha** (revisado y fusionado). Comprobado: 22,6 s, 48 kHz y 24 bits, -20,2 LUFS los cuatro, pico de -3,2 a -5,1 dBTP; en mono pierden de 1,2 a 1,7 LU. Misma obra en los cuatro (Dowland, «Come Again», 1597). El piano de los números 2 y 4 (Salamander) pide crédito. En 2-5 kHz quedan parecidos a la C3 y a dos de las rechazadas: la medida no dice si chirrían.
- **`sa3-1..3`** (Stable Audio 3, revisado y fusionado): 30 s, -18,2 a -18,3 LUFS, pico de -3,0 a -3,5 dBTP; en mono pierden de 0,2 a 0,5 LU. Copias de los siete a -20,2 LUFS en `mismo-volumen/`.
- El `fuentes.json` entregado dice «acordes desplegados» para los cuatro `sonido-*`: en el 2 y el 4 no lo están. El código ya lo apunta bien; el archivo no se ha rehecho.

## Escucha de la prueba de sonido (2026-12-23): el sonido vale

Palabras de la persona: «de todos el que mejor se ecucha creo que es  sonido-4 pero en general todos muy bien».

- **Dónde está apuntada:** en el registro de Escuchas como `P-ghffwg-sonido`, no en la hoja de dirección: son pruebas de sonido y no deben poder abrir la puerta.
- **Qué decide:** el medio, instrumentos grabados con la paleta de `sonido-4` (piano, arpa y contrabajo pizz.), hecho con `prototipo/sonido.py`. El piano (Salamander, CC BY 3.0) pide crédito.
- **Qué no decide:** la música. La obra era de Dowland, no nuestra; no hay dirección elegida y la puerta sigue cerrada. La oyó con cascos y en la tele (respuesta del 2026-12-23: «los dos»).
- **Siguiente (Q-16, aprobada el 2026-12-23):** tres muestras de dirección distintas de verdad, de 45 s como mucho, sobre el vídeo y con ese sonido, a partir de obras de dominio público arregladas (partitura y edición libres, con su fuente). Direcciones: `docs/research/direccion-musical.md`.
- **Flash** funciona, pero ya no hace falta para decidir. Rama `agent/GVMG-5-flash` (`c2efcb4`), sin revisar ni fusionar; medidas en su `motor/flash.md`: unos 285-295 s por cada 30 s de audio, GPU hasta 8,4 GB y RAM disponible hasta 435 MB. Dos tomas de 28 s que nadie ha oído, en `flash-sin-escuchar/` junto a los demás audios. Sin probar: partir de una partitura ABC. Pesos, código e imagen, borrados el 2026-12-23 con permiso de la persona; para volver a montarlo, los pasos y huellas de `motor/flash.md` en esa rama.

## Tres muestras de dirección (Q-16): el plan (2026-12-24)

Las tres van sobre el mismo tramo del vídeo, de 0 a 44,8 s: el final nominal de la música es 42,4 s («DETRÁS.») y la cola se apaga antes de 44,8. Mismo volumen, sin limitador, sin batería, golpes ni efectos. Instrumentos de `sonido-4`. No se añaden notas: se elige el pasaje, quién toca cada voz, la octava del contrabajo y el tempo.

| Id | Dirección | Obra | Cómo encaja con el vídeo |
|---|---|---|---|
| `muestra-5` | El espejo (fuera de lo conocido): dos voces que son la misma línea, una leída del final al principio | Bach, canon cancrizante de la «Ofrenda musical», BWV 1079 (1747), entero: 18 compases de 2/2 | El centro del palíndromo cae en 21,2 s, con las tres balanzas juntas. Piano y arpa en espejo; el contrabajo dobla el tema en blancas una octava abajo |
| `muestra-6` | Danza antigua, viva y de cuerda pulsada | Rameau, «Les Sauvages» (1728), compases 1-32 | 16 compases en sol menor hasta 21,2 s; ahí pasa a si bemol mayor y acaba en el primer tiempo del compás 32, en 42,4 s, sin la bajada de vuelta al tema. Manda el arpa |
| `muestra-7` | Cálida y cercana | Schumann, «Von fremden Ländern und Menschen», op. 15 n.º 1 (1838), sin repeticiones | El tema vuelve en 28,2 s, con la petición reescrita, y cierra en 42,4 s. Manda el piano |

- **Fuentes.** Rameau: Mutopia-2013/02/21-407, dominio público, sobre Durand 1895 (`https://www.mutopiaproject.org/ftp/RameauJP/sauvages/`; MIDI `2e68b87d…`). Schumann: Mutopia-2006/01/01-354, dominio público, sobre «Leichte Stücke», 1900 (`https://www.mutopiaproject.org/ftp/SchumannR/O15/SchumannOp15No01/`; MIDI `e58e708a…`). Bach: notas copiadas a mano de la página 8 de `https://archive.org/details/imslp-opfer-bwv-1079-bach-johann-sebastian` (PDF `bc9053ce…`); esa edición moderna no declara licencia, así que solo se toman las notas de Bach, no la página. Comprobado: la segunda voz de la partitura es la primera al revés, nota por nota.
- **Descartadas:** el saltarello de Galilei (el bajo repite lo mismo 32 compases) y «Fine Knacks for Ladies» de Dowland (sin edición libre a mano).
- Ninguna abre la puerta sin la Escucha y la elección de la persona.

## Sugerencia de la persona: tribu de orcos (2026-12-24)

Sus palabras: «al ser algo de tarkor...creo que le va mas musica tipo rol...es decir....mas algo gutural tipo tribu con tambores...como una tribu de orcos? no se si me explico...pero armonioso...es una sugerencia».

- **Estado:** aceptada («si, y si se te ocurre algo mejor hazme una propuesta», Q-27, 2026-12-24). Hechas `muestra-8`, lo que pidió, y `muestra-9`, la propuesta del taller. **Elegida `muestra-9`** (Q-28); las demás, descartadas (Q-29).
- **Vetos** de la petición: la persona levanta el de golpes solo para estas dos muestras; siguen los de batería y efectos. Apuntado en la hoja de dirección.
- **Material grabado que ya está en los bancos:** tambor grande de mano, maza y baquetas, tambor de tronco, tuba, trombones, chelos y contrabajo con arco (VSCO 2); bombos, tambor de marco y didgeridoo (VCSL).
- **Voces:** ninguna en los tres bancos. Un coro grave pide otra fuente con licencia comprobada, o voces grabadas por la persona.

| Id | Dirección | Cómo encaja con el vídeo |
|---|---|---|
| `muestra-8` | La tribu alrededor de la hoguera: maza y mano, tuba y contrabajo roncos, trombones en coro; cantan los chelos | Empiezan solos los tambores y el bajo; las balanzas torcidas (9,9 a 18,7 s) van en compás de 5, que cojea; golpe y hueco con las tres juntas (21,2); todo vuelve recto, en 4, en 28,2; último golpe en «DETRÁS.» |
| `muestra-9` | La tribu en espejo (fuera de lo conocido): chelos a la izquierda y trombones a la derecha | La respuesta es la llamada leída del final al principio y el ritmo se lee igual en los dos sentidos; con las dos primeras balanzas torcidas sobra un golpe a la derecha (la tercera va en 4 a propósito); en 37,8, con la moneda, todo el peso cae a la derecha; acaban juntos en «DETRÁS.» |

- Música propia del taller, en re menor, a unas 100 negras por minuto. Código: `prototipo/tribu.py`; audio, fuera de git, en `~/.local/share/galivelop-audio/escuchas/tarkor-tribu/`.
- **Medido, no oído (2026-12-24):** -20 LUFS como las otras; pico -4,3 dBTP o menos; los ataques, a 8 ms o menos de cada marca en `muestra-8` y a 6 ms o menos en `muestra-9`; sumadas a mono pierden menos de 1 dB; todas las notas largas del canto se distinguen en la mezcla. No dice si gustan.

## Pieza entera desde `muestra-9` (2026-12-24): el plan

La persona: «nos quedamos con la 9» y «y si, descarta las otras». La muestra cubre de 0 a 44,8 s; la Petición pide 70,4. Encargo: `encargos/P-ghffwg.json` (el
`P-ghffwg.plan.json` es el del vals rechazado). La pieza entera necesita su propia Escucha antes de entregarla.

- **De 0 a 44,8 s, `muestra-9` tal cual**: las mismas notas, golpes, tomas y mezcla; solo puede cambiar el volumen. No se vuelve a componer lo elegido.
- **De 44,8 a 70,4 s, una segunda parte** con su reloj, su fundido y los mismos instrumentos, sala y posiciones (chelos a la izquierda, trombones a la derecha).
  Pulsos de la segunda parte y su segundo: 0 = 44,8; 24 = 58,8; 26 = 59,9; 32 = 63,6; 38 = 67,0. Notas: (nota MIDI, pulso, duración).

| Tramo | Qué suena |
|---|---|
| 44,8 a 58,8, la pregunta | Casi nada. Chelos: (50,0,2) (53,2,1) (55,3,1) (57,4,3), la llamada sin su última nota. Trombones: (58,8,2) (57,10,1) (53,11,1) (55,12,3). Chelos: (52,16,2) (55,18,1) (57,19,3), que se queda preguntando en la. Contrabajo, la fundamental: Dm 0-8, Bb 8-12, Gm 12-16, A5 16-22. Mano muy suave en los tiempos 0 y 1,5 de cada compás de 4 hasta el 20; tronco en el 3, uno a la izquierda y otro a la derecha. Sin tuba ni coro |
| 58,8 a 59,9, la pausa | Nada empieza; lo anterior ya se ha apagado (todo se suelta en el pulso 22) |
| 59,9 a 63,6, la cita | Chelos solos, suaves: (50,26,2) (53,28,1) (55,29,1) (57,30,2). Sin tambores ni bajo |
| 63,6 a 67,0, el motivo entero | Los dos bandos a la vez por primera vez. Chelos: (62,32,2) (65,34,1) (67,35,1) (69,36,1) (72,37,1). Trombones, lo mismo leído del final al principio: (62,32,2) (60,34,1) (57,35,1) (55,36,1) (53,37,1). Dm 32-36, C 36-38; tuba, contrabajo y coro. Golpes que se leen igual en los dos sentidos: maza y bombo en 32, tronco izquierda en 33, mano en 34 y 36, tronco derecha en 37 |
| 67,0 a 70,4, el cierre | Pulso 38: chelos en re (74), trombones en re (50), acorde D5, maza y bombo. Se apaga solo, en silencio antes de 70,4 |

- **Nivel entre partes:** el motivo entero suena como el tramo de 28,2 a 37,8; la pregunta, unos 8 dB por debajo; la cita, unos 10.
- **Volumen:** la Petición pide -14 LUFS (±1) y -1 dBTP; la muestra está a -20 con el pico a -4,3 o menos, así que sin tocar los picos no llega. Se empieza por
  -15 LUFS y se frena solo la punta de los golpes, con el freno medido y apuntado en la ficha: la persona ya rechazó un sonido apretado por el limitador.

**Aprobada (2026-12-24, Q-30):** `pieza-1`, «si, se escucha genial». Mide -15,16 LUFS: 0,16 fuera del margen de ±1 sobre los -14 pedidos; se entrega así, porque es la toma aprobada, y se dice al Origen. Ficha: `encargos/P-ghffwg.entrega.json`.

**Entrega (2026-12-24).** Q-31: la persona acepta entregarla con -15,2 LUFS, 0,2 por debajo del margen (`medidas.lufs_aceptado`
en `encargos/P-ghffwg.json`). Avisa de que el vídeo va a cambiar: la toma puede quedar solo como ejemplo, y lo dirá más
adelante; hasta entonces no se rehace nada. El golpe final va con fuerza 97 y no 102, para no frenar más la punta.
