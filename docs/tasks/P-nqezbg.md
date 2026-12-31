# P-nqezbg: música del vídeo de apertura

Petición de `galivelop-social-manage` (SM-127), aceptada por la persona el 2026-12-22. Texto completo: `gvsd show P-nqezbg`.

## Qué se pide

Lo-fi instrumental, 74 BPM, unos 60 s, final cerrado; el carácter de `referencias/C3-lo-fi-74-limpia.mp3` con mejor audio; sin voz, vinilo, soplo ni
eco marcado. WAV 48 kHz 24 bits y MP3, en torno a -14 LUFS sin saturar. Con modelo, licencia y semilla.

## Cambio del 2026-12-22 (guion, borrador 2, sin aprobar)

Manda sobre «Qué se pide»; texto completo en `gvsd show P-nqezbg`.

- Unos 2 min (los fija la locución), con final cerrado. Habrá voz: la música acompaña y deja hueco; la persona aún comparará con y sin voz.
- Carácter de la C3/C4 sin bucle; 74 BPM es punto de partida. Sin crujido, soplo ni eco marcado.
- Primero la prueba, escenas 8 a 10 (unos 30 s): dos propuestas distintas, y además la pista sin golpes.
- Los archivos van a `galivelop-video-generator`, avisando en el hilo.

## Guion aprobado el 2026-12-23

Sustituye al borrador 2 (y con él a las escenas 8 a 10 de la primera prueba). Texto en el hilo (`gvsd show P-nqezbg`); la escena 4 se corrigió después.

- Primero, solo la prueba de las escenas 5, 6 y 7, en español, para comparar con voz y sin ella. Unos 35 s hasta tener la locución.
- Música lo justo bajo la voz, con una versión que se sostenga sin ella. El motivo no suena entero hasta la escena 10.
- Unos 2 min y medio en total; el resto, cuando la persona vea la prueba.
- Escena 4 sin golpes. El golpe de la escena 7 sigue en el guion; si suena mal, se mandan las dos versiones y elige la persona (`social-manage`, 2026-12-23).

## Pasos

1. [x] Ficha reproducible en `prototipo/tomas.py`, antes de la primera Toma.
2. [x] Toma con la semilla 1: tiempo y memoria en la Deck.
3. [x] Tomas 2 y 3.
4. [ ] Escucha de la persona frente a la C3 (antes, comprobar que los cascos no están en modo llamada).
5. [ ] Entrega por `gvsd deliver`, con commit, rutas, medidas y licencia.

## Criterios del paso 1

La Ficha lleva lo necesario para volver a generar la Toma y para saber si salió igual: huella de cada modelo, commit de acestep.cpp, imagen de podman,
petición con su semilla, petición que sale de `ace-lm`, filtro de masterizado, versión de ffmpeg y huella de los audios. Lleva la licencia del motor y
de los pesos, y una copia queda junto al audio.

## Resultados

Encargo `encargos/D-lofi.json`, 2026-12-22. Todo el cálculo en `Vulkan0`.

| Semilla | Resultado | `ace-lm` | `ace-synth` | LUFS / pico / LRA |
|---|---|---|---|---|
| 1 | Descartada: acaba en 53,4 s y sigue en silencio hasta 60 | 78,9 s | 152,9 s | −14,2 / −1,5 / 20,4 |
| 2 | Pasa las medidas; pendiente de Escucha. Suena hasta 57,5 s de 59,8 | 31,5 s | 58,7 s | −14,3 / −1,5 / 5,3 |
| 3 | Descartada: acaba en 47,4 s y sigue en silencio hasta 60 | 26,8 s | 52,2 s | −14,6 / −1,5 / 2,9 |

- **Tiempo:** 4 min 34 s la Toma 1, con las huellas de los modelos y el masterizado.
- **Memoria de la Toma 1:** la disponible bajó de 5,1 a 2,6 GB y el swap subió de 4,2 a 7,6 GB de 8,2, con otros tres contenedores en marcha. La GPU llegó a
  4,2 GB de memoria compartida (GTT) y 1,1 GB propia. Cabe, pero justo.
- **La Toma 1 por dentro:** entrada unos 20 dB por debajo del cuerpo durante 8 s, y apagado desde el segundo 44. De ahí el LRA de 20 (la C3, 7,3).
- **Tomas 2 y 3:** 3 min 27 s las dos. La memoria disponible bajó de 10,3 a 5,1 GB, el swap casi no se movió (de 3,9 a 4,0 GB) y la GTT llegó a 4,2 GB.
- **La Toma 2 por dentro:** el nivel sube unos 3 dB desde el segundo 36.
- **Dónde están:** las descartadas, en `descartadas/` dentro de la carpeta de salida.

### Prueba, escenas 8 a 10 (2026-12-23)

Por código: `node prototipo/prueba.mjs <carpeta>`, 32 s. Audios y Ficha en `~/Desktop/images-social/galivelop/youtube/musica/prueba-8-10/`. Escuchada: ver
abajo.

| Pista | LUFS / pico / LRA | Cómo es |
|---|---|---|
| A | −14,3 / −1,4 / 9,3 | Grupo lo-fi con batería, 74 BPM: un latido que se aprieta; golpe grave con acorde en la moneda |
| A-sin-golpes | −14,6 / −1,5 / 9,5 | La misma, sin los golpes |
| B | −14,2 / −1,5 / 6,6 | Vals sin batería, 92 BPM: arpegio que se acelera y sube; la moneda tintinea y rebota; caja de música |
| B-sin-golpes | −14,6 / −1,5 / 6,9 | La misma, sin los golpes |

- **Tiempos:** todos en la tabla `MARCAS` de `prueba.mjs`, estimados hasta tener la locución. Los golpes caen en 10,3 s («Fuera») y 19,0 s («una moneda»),
  con 5 ms de retraso del limitador. En los dos sitios la música sin golpes también se para.
- **Con y sin golpes** llevan la misma ganancia: en la moneda, la música vuelve en 19,0 s aunque el golpe se mueva en el montaje.
- **El motivo** solo suena entero desde el segundo 23; antes hay notas sueltas.

**Escucha (2026-12-23), prueba 8-10:** a la persona le parece que las versiones sin golpes se oyen mejor. Elige la B; la que mejor le suena es sin golpes. La A queda descartada.

### Prueba, escenas 5 a 7 (2026-12-23)

Por código, en el estilo de la B: `node prototipo/prueba2.mjs <carpeta>`, 35 s. Audios y Ficha en
`~/Desktop/images-social/galivelop/youtube/musica/prueba-5-7/`. Escuchada: ver abajo.

| Pista | LUFS / pico / LRA | Cómo es |
|---|---|---|
| B-5-7-sin-golpes | −14,2 / −1,7 / 4,4 | Vals recto que cojea con las tres balanzas, sube y se corta; búsqueda tranquila, pausa y cierre suave |
| B-5-7 | −14,0 / −1,5 / 4,1 | La misma, con un golpe suave en la cita |

- **Tiempos:** en la tabla `MARCAS` de `prueba2.mjs`, estimados. Balanzas en 7,2, 9,6 y 10,8 s; corte al ver la moneda en 19,1; pausa en 27,6; cita en 28,4.
- **Cortes:** los instrumentos callan en 30 ms y queda la cola natural de la sala, unos 20 dB por debajo en el corte y 27 en la pausa; se apaga antes de que vuelva la música.
- **El motivo** se queda siempre en la cuarta nota; las notas de la melodía están en la Ficha y un test lo comprueba.

**Escucha (2026-12-23), prueba 5-7:** la persona prefiere la versión sin golpes (`B-5-7-sin-golpes`).

### Escenas 5 a 7 ajustadas a la voz definitiva (2026-12-23)

`node prototipo/prueba2.mjs <carpeta>`, 46,5 s (la voz, 43,7). Audios y Ficha en `~/Desktop/images-social/galivelop/youtube/musica/prueba-5-7-voz/`.

| Pista | LUFS / pico / LRA |
|---|---|
| B-5-7-sin-golpes | −14,2 / −1,5 / 5,0 |
| B-5-7 | −14,0 / −1,5 / 4,4 |

- Marca nueva `mancha` (13,0 s): la música queda en el aire hasta la escena 6. Corte en 25,7; el colchón vuelve a los 26,6 (0,9 s después); escena 7 en 27,6.
**Escucha (2026-12-23):** la persona da por buena `B-5-7-sin-golpes`. Avisados los repos con la ruta.

## Encargo nuevo (2026-12-24, 18:14): sustituye a todo lo anterior

El Origen anula lo pedido hasta ahora, también la lo-fi a 74 BPM: el vídeo es otro, de unos 2:46, y propone que el carácter lo pongamos nosotros. Escenas y
textos: `gvsd show P-nqezbg`. **No ha salido:** aquí no se cuentan ni se citan.

1. [ ] **Para el 2 de enero de 2027 (GVMG-83):** dos bocetos distintos de las escenas 7 y 8 seguidas, unos 40 s; la persona elige de oído.
2. [ ] La pieza entera (GVMG-8), con el boceto elegido y la voz definitiva: las escenas 8 a 10 pueden cambiar de texto.

- Un motivo corto de tres golpes que vuelve a lo largo del vídeo; un silencio de verdad en la escena 7, sin cola que lo tape; siempre bajo la voz.
- No: épica de tráiler, coros, vinilo, soplo ni un golpe en cada corte. Licencia para publicar en YouTube.

## Dirección de los dos bocetos (Q-51 a Q-55, 2026-12-25)

La persona: «seguimos tus recomendaciones». La música va en serio y la gracia la pone el silencio; el sonido de base es el de la `pieza-1` de Tarkor; el
motivo de tres golpes no suena aquí; los pasos, en pista aparte; los dados, del montaje, con un hueco sin ataques en la música.

- **Tres muestras de 43 s**, `eco-A`, `eco-B` y `eco-C`. Partituras: `encargos/P-nqezbg.partituras.json`; las toca `prototipo/eco.py`. La persona elige las dos
  que se mandan. Hoja: `encargos/P-nqezbg.direccion.json`.
- **Tiempos estimados** a unas 2,5 palabras por segundo: no hay locución ni vídeo. La escucha se hace sobre un vídeo con el texto, que se lee de un archivo local
  (`~/.local/share/galivelop-audio/textos/P-nqezbg.json`) porque el guion no ha salido y el repo es público.
- **Silencio:** de 14,0 a 18,0 s, cero de verdad, sala incluida. **Huecos de los dados:** de 30,4 a 31,6 y de 34,4 a 35,6 no empieza nada.

Pasos: [x] partituras · [x] `prototipo/eco.py` y sus tests · [x] muestras y hoja · [x] Escucha: las tres rechazadas · [ ] aviso con los dos bocetos.

**Escucha (2026-12-25):** ninguna le gusta: «son muy lentas...lugubres...no ameniza con la lectura del texto». Pide «mas tampbor y bombo», alguna palabra en
idioma orco (del diccionario de Tarkor) con voces toscas, masculina y femenina, y «algo mas animad, como la marcha a la guerra». Nombra los orcos de dos obras
conocidas como ejemplo de carácter: sirven de energía, no para copiar melodías ni ritmos.

- [ ] Dirección nueva acordada con la persona. Veto de coros levantado (Q-56): gritos cortos, al nivel de la música y solo cuando la voz no narra.
- [ ] Un trozo de unos 15 s para oírlo antes de terminar ninguna muestra.

## Marcha de guerra (2026-12-25)

Q-56 contestada (veto levantado, avisado en el hilo de gvsd). Q-57, contestada (más palabras); Q-59 sigue abierta: para la prueba se sigue lo recomendado y la persona decide de oído.

1. [x] **Voces de prueba**, escuchadas por la persona (abajo, «Voces elegidas»): tomas de los gritos, masculinas, femeninas y en grupo, en `~/.local/share/galivelop-audio/trabajo/gritos/`; acaba cuando
   están `escucha.mp3`, `indice.txt` y `notas.md`. Ataque blando (el golpe fuerte pasa de 50 ms en 13 de 17 cortes): al montarlas, se
   adelantan para que caigan con el bombo. Palabras: `~/.local/share/galivelop-audio/textos/P-nqezbg-gritos.json` (no se citan aquí).
   - [ ] Petición **`P-2fqf5g`** a `galivelop-voice-generator` (vista, sin aceptar): que las valore y las mejore (Q-58). Las siguientes se piden siempre allí. Al
     llegar: `gvsd fetch`, la persona elige y se cambian en su pista. La licencia, en el paso 6.
   - **Voces elegidas** (2026-12-25), con sus palabras: «la mejor es la que suena en el segundo 13, en el 15 y la del 21 y 23...esos 4 (2 macho y 2 hembra) son lo
     que quiero y que quiero que le transmitas al generador de voces para teenrlo de base». Son `orco-1`, `orco-2`, `orca-1` y `orca-2` en `trabajo/gritos/elegidas/`
     (versión `-grave`), mandadas en el hilo de `P-2fqf5g`. Las cuatro dicen el grito de todos; del gruñido corto no eligió ninguna: en el trozo solo suenan estas
     cuatro. No va a `escuchas.jsonl`: son voces sueltas, no una Muestra, y una `elegida` abriría la puerta de la Pieza.
2. [x] **Trozo de 15 s** (`prototipo/marcha.py`, en `escuchas/marcha/`; la persona, 2026-12-25: «me encanta!») a unos 110 golpes por minuto: `bombo`, `maza`, `mano` y `palos` de `prototipo/tribu.py`, trombones roncos y gritos; crece y se corta en
   seco. Gritos en pista aparte, sin limitador, al nivel de la música. Que lo oiga la persona antes de seguir.
   - **Palabras** (la persona, 2026-12-25): no siempre la misma; la idea era usar palabras del diccionario de Tarkor, «pero se pueden mezclar con otras o palabras
     en castellano/ingles», que sería la lengua común. Las voces son cosa del generador («lo que veas se lo pides a el»): pedidas en `P-2fqf5g`, con lista
     propuesta por nosotros. Al llegar, se cambian `SHOUTS` y `CALLS` en `marcha.py`: el segundo en el que rompe cada toma hay que medirlo.
3. [x] Con su sí, las muestras enteras: marcha, corte a silencio de verdad, tambores que se acercan, golpe en el fallo y marcha en triunfo en la salida.
   **Elegida `marcha-B`** (la persona, 2026-12-25: «me gusta mucho mas la marcha b») (`marcha.py hacer --obra marcha-A` y `marcha-B --lufs -22.5`, 44,6 s, silencio de 15,8 a 21,0 s):
   - `marcha-A`: el ritmo del trozo aprobado; tras el silencio vuelve la misma marcha desde lejos; acaba en mayor, con los trombones.
   - `marcha-B`: los mismos tambores y gritos a galope de tresillos, casi sin melodía; tras el silencio, pasos que se aceleran; acaba en menor.
   - Las dos usan tiempos de texto nuevos, con pausas para los gritos (`textos/P-nqezbg-marcha.json`, fuera de git): el paso 4 sale de ahí cuando elija.
4. [x] (2026-12-25, en el hilo de `P-nqezbg`; contestado el 2026-12-30: las tres pausas de la escena 7 valen, la locución sigue sin fecha) Decir a social-manage dónde necesita la locución pausas de 1 a 1,5 s: con los tiempos estimados, la voz casi no calla mientras suena la marcha.
5. [ ] Con las palabras nuevas de `P-2fqf5g`: medir en qué segundo rompe cada toma, cambiar `SHOUTS` y los `gritos` de `march_b`, y que la persona lo oiga.
   - [x] (2026-12-25) «Tugh» y «Rokthar»: 16 tomas aprobadas por la persona en el repo de voces, copiadas a `trabajo/gritos/elegidas/`. Obra `marcha-B2`: la
     música de `marcha-B` sin tocar, con llamada y respuesta (la larga llama, todos contestan con la corta; en el corte y el final, todos la larga).
   - [x] **Elegida `marcha-B2`** frente a `marcha-B` (la persona, 2026-12-25, Q-60: «ok» a lo recomendado).
   - [x] (2026-12-27) Kort'ikar, ¡En marcha!, Sek'tar, Veku y ¡Colmillo!: 60 tomas aprobadas de oído por la persona en el repo de voces y entregadas; `P-2fqf5g` cerrada.
     En `~/.local/share/galivelop-voice/proyectos/tarkor/gritos-2026-12-25-2/escucha/`; `INFORME.md` dice en qué segundo rompe cada una. Salen de
     `qwen-talker-1.7b-base-Q8_0.gguf` (sha256 `4b9a33a2…`) y `qwen-tokenizer-12hz-Q8_0.gguf` (`1883beee…`), iguales a los publicados en
     [Serveurperso/Qwen3-TTS-GGUF](https://huggingface.co/Serveurperso/Qwen3-TTS-GGUF); modelo de origen
     [Qwen3-TTS 1.7B Base](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-Base), Apache-2.0 (comprobado el 2026-12-27).
   - [x] (2026-12-27) Obra `marcha-B3` con las cinco palabras, (`0e50f03`, revisada: dos leves en `docs/records/pending.md`). Las tomas las eligió el agente:
     la persona aprobó las palabras y las tomas en bruto, no este reparto. Las nuevas sustituyen los `Rokthar` de los pulsos 2, 4 y 21 y el `Tugh` de 22.
   - [x] (2026-12-27) Escucha de la persona: se queda con la de dos palabras (`marcha-B2`, `1-dos-palabras.mp4`). `marcha-B3` queda en el código, sin usar:
     la locución y la entrega van sobre `marcha-B2`.
6. [ ] Con la locución definitiva: ajustar `SCENES` a sus tiempos y hacer la entrega.
   - [x] Licencia de las voces, comprobada en su fuente el 2026-12-25: modelo [Qwen3-TTS 1.7B VoiceDesign](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign)
     y pesos convertidos [Serveurperso/Qwen3-TTS-GGUF](https://huggingface.co/Serveurperso/Qwen3-TTS-GGUF), Apache-2.0 (el sha256 de las cuatro voces base,
     `575610ab…`, es el publicado); motor [qwentts.cpp](https://github.com/ServeurpersoCom/qwentts.cpp/blob/master/LICENSE), MIT. Voces de una descripción
     escrita, sin clonar a nadie, según voice-generator. Las tomas nuevas salen del modelo Base (ver el paso 5).

## Dirección de la pieza entera (2026-12-29, GVMG-8; aprobada, Q-93)

Se monta con tiempos estimados (unos 3 min; el Origen calculaba 2:46). La locución de «Grito mi nombre» (`P-y9gw47`) cubre solo las escenas 3 a 5: esas van con
su duración real y las demás, a unas 2,5 palabras por segundo. La letra del guion no se copia aquí.

| Escenas | Música | Fuerza (1-5) |
|---|---|---|
| 1 | Solo viento y teclas | 1 |
| 2 | Tres golpes de bombo, cada uno más lejos (el motivo, sin melodía) | 2 |
| 3 y 4 | Base grave que anda: mano y contrabajo, sin lamento lento; un hueco antes del remate de la 4 | 2 |
| 5 y 6 | Arranca el ritmo, ligero y con humor; hueco para los dados | 3 |
| 7 y 8 | `marcha-B2`, con la 8 reajustada a su texto nuevo (más largo) | 5 |
| 9 | Los tambores se apartan; un solo golpe del motivo | 2 |
| 10 | El motivo entero por primera vez: tres golpes y los trombones, en grande | 5 |
| 11 | Viento, un último eco y cola | 1 |

Los gritos, solo en 7 y 8. Para oírla: un montaje con el texto en pantalla (dos como mucho).

## Pieza entera montada (2026-12-29, GVMG-8; sin escuchar)

`prototipo/entera.py hacer --salida ~/.local/share/galivelop-audio/escuchas/tarkor-entera`: `entera.wav` (48 kHz, con su versión de solo música y de solo gritos),
`entera.mp3`, `entera.mp4` con el texto y el número de escena, y la Ficha `fuentes.json`. El texto cronometrado está fuera del repo (`textos/P-nqezbg-entera.json`).

- **Dura 211,3 s** (3:31, no los 3 min previstos: el texto nuevo alarga). Empiezan las escenas 1-11 en 0; 8; 24; 40,6; 60,6; 69,8; 88,3; 109,3; 139,7;
  165,3 y 191,3 s. Silencio a cero de la 7: 104,1-109,3 s.
- Solo las escenas 3-5 usan la duración de su locución; las demás son estimadas y habrá que reajustarlas cuando llegue la voz.
- **Escenas 7 y 8:** `marcha-B2`, que no cambia, con tres compases más en la 8 (más pasos, una carga, redoble) y un hueco seco antes de la broma.
- **Volumen:** -25,0 LUFS en total y pico -3,2 dBTP, sin limitador. No llega a -22,5 porque las escenas bajo narración van muy por debajo de la marcha
  y el pico lo marca ella; las 7 y 8 quedan en -21,4 LUFS (`marcha-B2` sola: -22,7, mismo pico).
- Sin juzgar de oído: el viento y las teclas (sintetizados), si las escenas suaves se oyen en la tele y si el motivo de la 10 se reconoce como el de la 2.

**Escucha (2026-12-29), pieza entera (`escuchas/tarkor-entera/`):** la persona: «lo veo genial!». Con su sí, enviada como versión con tiempos estimados, no como
Entrega: respuesta en el hilo de `P-nqezbg` y aviso `A-c8qchg` a `video-generator`. Falta: ajustar a la locución entera, sellar y `gvsd deliver`.

## Tiempos cerrados del vídeo (Buzón, 2026-12-31)

Llegaron por el hilo de `P-hfva98` (`gvsd show P-hfva98`, respuesta de las 09:50 UTC) y sustituyen a los estimados de `entera.py`. El vídeo entero en español dura
**172,0 s**, no 211,3. La voz completa (`voz-entera.wav`, con su sha256 en el hilo) y los segundos de cada frase (`tiempos.json`) ya están en `galivelop-video-generator`, así que el
ajuste no tiene que esperar al 4 de enero; falta comprobar si esa voz es la definitiva de `P-y9gw47`.

- Las escenas empiezan en 0, 8, 24, 44,8, 60,6, 69,8, 82,9, 102, 121,9, 140,4 y 155. La apertura (24 a 60,6) no cambia.
- Escena 7: todos gritando en 95,3-98,2, **corte en seco antes de 98,2 y silencio total, sin cola, hasta 103,8** (decisión de la persona del 2026-12-31, según el Origen).
- Lo demás que hay que clavar (golpes de la escena 2, dados, gritos, pasos, eco y motivo final), segundo a segundo, en el hilo.
- [ ] Rehacer los tiempos de `entera.py` con ellos y pasarla otra vez a la Escucha.
