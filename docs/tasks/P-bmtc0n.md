# P-bmtc0n: tres músicas de 8 s para «Solo cambia la música»

Petición de `galivelop-social-manage`, para el 18 de enero de 2027 (GVMG-86). Texto completo: `gvsd show P-bmtc0n`.
Con ella van las notas con su tiempo (`P-qazc24`, GVMG-88) y los efectos de cartón (`P-xdmjw5`, GVMG-89).

## Pasos

1. [x] Dirección musical: melodía corta común (Q-90: «si») e instrumentos decididos por el agente a partir de lo que se usa (Q-91: «investiga que se usa, no me preguntes a mi»).
2. [ ] Candidatas, Escucha (dos vídeos como mucho, con guía visual) y entrega, con las notas de cada una. Candidatas hechas el 2026-12-28 (`prototipo/cambia.py`); la persona eligió la candidata 2 y, tras escuchar de nuevo, la **candidata 1** (2026-12-28). Encargo escrito (`encargos/P-bmtc0n.encargo.json`). Falta que `traviesa-1` salga «vale» (ver «Sello»), la `entrega.json` sellada y la entrega.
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

## Sello (2026-12-28): parado en `traviesa-1`

Criterio propio del Encargo, donde la Petición no da cifra: -20,1 LUFS ±0,3 («al mismo volumen»; es el margen de `cambia.py`), pico -1 dBTP, marca `entra` en el primer segundo y medio, `uso` `solo` (se entrega la música sola; la voz llega el 12 de enero, así que el sello no mira el sitio para la frase) y sin `coherencia` (tonalidad y melodía eran libres).

- `inquietante-1` y `triste-1`: «vale».
- `traviesa-1`: `hueco: 0.55 s sin nada que se oiga fuera de los silencios, en 5.06 s` (desde 0,5 s es hueco, en todas las familias). Es el silencio escrito entre dos notas del contrabajo, bajo la frase. Sin excepción ni `aceptado`: decide la sesión principal o la persona.
- `inquietante-1` bajo la frase: 0,1 dB frente al resto por encima de 500 Hz (no se aparta; el arreglo de sitio se hizo solo en `inquietante-2`). El chelo llega a lo escrito: escrito hasta 7,35 s, se apaga en 7,78 s.
- Check en rojo: `test_encargo.test_every_order_of_the_repo_is_valid` lleva la lista de Encargos del repo y le falta `P-bmtc0n` (`prototipo/test_encargo.py`, fuera de este encargo).
- La `entrega.json` no está en git: con una pieza sin sello, `test_sellar.py` falla. Al resolverlo se rehace y se sellan las tres.

Borradores del Encargo y la entrega: `docs/tasks/P-bmtc0n.*.borrador.json`. Van a `encargos/` (y `P-bmtc0n` a la lista de `test_encargo.py`) cuando `traviesa-1` salga «vale»: hoy tiene un hueco de 0,55 s en 5,06 s (límite 0,5).
