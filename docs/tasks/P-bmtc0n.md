# P-bmtc0n: tres músicas de 8 s para «Solo cambia la música»

Petición de `galivelop-social-manage`, para el 18 de enero de 2027 (GVMG-86). Texto completo: `gvsd show P-bmtc0n`.
Con ella van las notas con su tiempo (`P-qazc24`, GVMG-88) y los efectos de cartón (`P-xdmjw5`, GVMG-89).

## Pasos

1. [x] Dirección musical: melodía corta común (Q-90: «si») e instrumentos decididos por el agente a partir de lo que se usa (Q-91: «investiga que se usa, no me preguntes a mi»).
2. [ ] Candidatas, Escucha (dos vídeos como mucho, con guía visual) y entrega, con las notas de cada una. Candidatas hechas el 2026-12-28 (`prototipo/cambia.py`); la persona eligió la candidata 2 y, tras escuchar de nuevo, la **candidata 1** (2026-12-28). La persona la escuchó con `traviesa-1` arreglada y vale; Encargo y entrega en `encargos/`, sellada. Falta entregar.
3. [ ] Los dos efectos.

## Dirección (2026-12-28)

| Música | Qué suena | Por qué |
|---|---|---|
| Traviesa | Cuerdas en pizzicato y fagot picado, contrabajo pellizcado; paso ligero, unos 100 a 110 por minuto | Es el timbre habitual de la comedia de puntillas ([Splice](https://splice.com/blog/?p=40993)); el fagot la acompaña en las descripciones de bancos de música |
| Inquietante | Nota grave de contrabajo y chelo con arco que no resuelve, con un semitono de roce, y dos o tres notas sueltas de piano | [The Conversation](https://theconversation.com/what-makes-a-film-score-frightening-expert-explains-the-techniques-that-build-tension-and-make-us-jump-216121), [Soundfly](https://flypaper.soundfly.com/write/how-scary-film-music-actually-comes-across-as-scary/) |
| Triste | Piano solo, menor, muy lento (50 a 60 por minuto), registro medio | El tempo lento es la pista más fuerte, con el modo menor y el timbre solo ([PMC4629484](https://pmc.ncbi.nlm.nih.gov/articles/PMC4629484), [Frontiers 2015](https://www.frontiersin.org/articles/10.3389/fpsyg.2015.01419/pdf)) |

Las tres, al mismo volumen: la sonoridad cambia la lectura de una escena más que la pieza (estudio de Music Perception, 2017, citado en la búsqueda).

## Candidatas (2026-12-28)

En `~/.local/share/galivelop-audio/escuchas/social-2027-01/solo-cambia-la-musica/`; para elegir, `escucha/candidatas-1.mp4` y `escucha/candidatas-2.mp4` (traviesa, inquietante y triste seguidas, 24 s). Las seis, 8,0 s y -20,1 LUFS.

| | Candidata 1 | Candidata 2 |
|---|---|---|
| Melodía común | la, re, do sostenido, la, si bemol, la: salta y suspira | re, fa, mi, do sostenido, re: da la vuelta al re |
| Traviesa | la lleva el fagot picado; 108 por minuto | la llevan las violas en pizzicato y el fagot contesta; 100 |
| Inquietante | pedal en re, roce de mi bemol; el piano no termina en la tónica | pedal en la, roce de si bemol; cuarta nota que no llega a casa |
| Triste | piano con acordes en la izquierda; 54 | piano con notas sueltas en la izquierda; 50 |

Sin comprobar: nadie las ha escuchado, y la frase (3,4 a 6,2 s) es provisional hasta que se mida la voz. Dos muestras de banco (contrabajo en pizzicato, la1) salen con la afinación dudosa en la medida (`medidas.json`, `dudosas`).

## Elección (2026-12-28)

La persona escuchó los dos vídeos y elige la **candidata 2**, las tres músicas. Arreglado después, sin cambiar notas: en `inquietante-2`, chelos, roce y piano bajan 3,5 dB bajo la frase (el contrabajo no) y el chelo se sostiene hasta lo escrito (su toma se repite en el tramo sostenido). Traviesa y triste, idénticas. Lo que sonaba al aprobar está en `solo-cambia-la-musica-aprobada-20261228/`, junto a la carpeta.

## Nueva elección (2026-12-28)

Sustituye a la anterior. La persona, literal: «nos quedamos con canditata 1, que has conseguido hacerlo mejor ahi». Son `traviesa-1`, `inquietante-1` y `triste-1`, sin tocar el audio.

## Sello (2026-12-28): las tres selladas, falta entregar

Criterio propio del Encargo, donde la Petición no da cifra: -20,1 LUFS ±0,3 («al mismo volumen»; es el margen de `cambia.py`), pico -1 dBTP, marca `entra` en el primer segundo y medio, `uso` `solo` (se entrega la música sola; la voz llega el 12 de enero, así que el sello no mira el sitio para la frase) y sin `coherencia` (tonalidad y melodía eran libres).

- Las tres de la candidata 1: «vale» con el borrador, sin excepciones.
- `traviesa-1` tenía un hueco de 0,55 s en 5,06 s (límite 0,5), el silencio escrito entre dos notas del contrabajo bajo la frase. La nota de contrabajo de 4,49 s pasa de 0,8 a 1,6 pulsos; las otras cinco músicas salen idénticas (misma huella).
- La persona, literal (2026-12-28): «1.si 2. yo lo veo bien, pero sino pide que deje sitio». Sí a alargar la nota; `inquietante-1` se queda como está.
- `inquietante-1` bajo la frase: 0,1 dB frente al resto por encima de 500 Hz (no se aparta; el arreglo de sitio se hizo solo en `inquietante-2`). **Al entregar, decir a `social-manage` que se puede dejar sitio si lo pide.** El chelo llega a lo escrito: escrito hasta 7,35 s, se apaga en 7,78 s.
- Escucha de `escucha/candidatas-1.mp4` con la nota larga, la persona, literal (2026-12-28): «me valen». Lo que sonaba al elegir está en `solo-cambia-la-musica-elegida-20261228/`, junto a la carpeta.

Encargo y entrega: `encargos/P-bmtc0n.{encargo,entrega}.json`, las tres selladas. Queda entregar `P-bmtc0n` y `P-qazc24` (las notas, un JSON junto a cada WAV). Los efectos de `P-xdmjw5` (GVMG-89), sin hacer.

Entregadas `P-bmtc0n` y `P-qazc24` con `gvsd deliver` y avisadas en sus hilos (2026-12-28).
