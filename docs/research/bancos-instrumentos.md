# Bancos de instrumentos, síntesis, efectos, partituras y mezcla (consultado el 2026-12-24)

Marcas: **[O]** fuente oficial o de los autores · **[L]** listado o índice de terceros · **[Op]** opinión o secundaria · **[C]** juicio mío.
Todo dato es de la fecha del título salvo otra. Nada se ha descargado, instalado ni oído. No repite `herramientas-musica.md` ni `medios-musica.md`.
Tamaños de repo (API de GitHub) incluyen historial: orientativos. Capas y tomas, solo donde constan.
Prefijos: `GH:x` = https://github.com/sfzinstruments/x · `KAR:x` = `GH:karoryfer.x` · `SFZI/x` = https://sfzinstruments.github.io/x
`FP/x` = https://freepats.zenvoid.org/x · VCSL = https://github.com/sgossner/VCSL (CC0) [O] · VSCO = https://github.com/sgossner/VSCO-2-CE (CC0) [O]

## 0. Lo que cambia decisiones [C]
- Con CC0 y CC BY se cubren batería, bajo, contrabajo, percusión del mundo, teclados antiguos, viento y sintetizadores.
- Nada libre convence para coros, cuerda con legato real, guitarra de nailon o acero buena, y folclore de arco o zanfona.
- En efectos la licencia decide el producto: Sonniss deja usarlos en juegos y vídeos, pero **no entregarlos como efectos**, ni retocados. Si el
  generador entrega efectos sueltos: solo CC0 (o CC BY con crédito) y dominio público.
## 1. Bancos por familia (de VCSL y VSCO hoy solo tenemos un clon parcial)
### Batería y percusión
- Acústica: `GH:virtuosity_drums`, CC0 [O], SFZ, 1,1 GB (`SFZI/drum_machines/`) [L]; jazz con baquetas, 6 micros; capas sin declarar.
- `KAR:big-rusty-drums` (4466 muestras), `swirly-drums`, `unruly-drums`, `frankensnare`: CC0; SFZ; 2,3 · 1,6 · 2 · 0,9 GB (`SFZI/drums/`) [L].
- En `SFZI/drums/` [L]: Naked Drums CC BY 4.0, 1,3 GB, hasta 5 capas y 10 tomas; DRS Kit y Muldjord (puertos de DrumGizmo) CC BY 4.0, 754 y 347 MB; SM
  Drums «dominio público», >2,2 GB (licencia sin leer en la fuente).
- Electrónica: ningún banco libre claro en `SFZI/drum_machines/` [L]; sintetizarla (§2) [C].
- Mano y mundo: VCSL, CC0, WAV, pocos MB por instrumento [O]: conga, bongó, cajón, darbuka, tambor de marco, balafón, kalimbas, mbiras, gong.
### Bajos y guitarras
- Bajo eléctrico: `KAR:black-and-blue-basses`, CC0 [O], SFZ, 1,07 GB, 2208 muestras. También `growlybass`, `fashionbass`, `pastabass`, `swagbass`,
  CC0, 138-302 MB (`SFZI/basses`) [L].
- Contrabajo: `KAR:meatbass`, CC0, SFZ, repo ~243 MB; arco con 3 o 5 capas y 2 tomas; pizzicato con 4 capas y 4 tomas [O].
- Eléctrica: `KAR:black-and-green-guitars` (Gretsch y Hofner), `shinyguitar`, `emilyguitar`: CC0 [O], SFZ, 500 · 352 · ~120 MB.
  `FP/ElectricGuitar/clean-electric-guitar.html`: CC0 [O], SFZ o SF2, 60-130 MB.
- Nailon: `FP/Guitar/acoustic-guitar.html`, CC0 [O], 5-19 MB, diminuta [C]. Iowa, https://theremin.music.uiowa.edu/mis.html : «sin restricciones» [O],
  nota a nota en pp, mf y ff, anecoico; habría que mapearlo a SFZ [C]. Iowa trae también violín, viola, chelo y contrabajo.
### Cuerda, viento y voces
- VSCO: CC0, WAV, 16-70 MB por articulación [O]: violín solo, violas, chelos, contrabajo; sin carpetas de legato.
- `GH:karoryfer-bigcat.cello`: CC0, SFZ, 134 MB, trae mapas «legato» [O] (si son transiciones grabadas, sin comprobar).
- Madera: VCSL (flautas de pico, ocarina, saxo tenor, saxello) y VSCO (flauta, oboe, clarinete, fagot), CC0.
- `KAR:weresax` (193 MB) y `bear-sax` (136 MB, programas «legato»): CC0 [O]. MTG Solo Sax (110 MB) e Ixox Flute (11 MB): CC BY 4.0 (`SFZI/woodwinds/`)
  [L].
- Metal: VSCO (trompa, trompeta con sordinas, trombón, tuba; sostenido y staccato). `KAR:war-tuba`: CC0, 129 MB, solo, dúo y trío «legato» [O].
- Coros sin letra: VocalSet, https://zenodo.org/records/1193957 , CC BY 4.0 [O], WAV, 2,1 GB: 20 solistas, 5 vocales, notas largas. No es un banco:
  habría que apilar y mapear [C]. `KAR:272-merry-orks` (CC0, 43 MB) son gritos.
### Teclados, medievales y folclóricos
- Piano eléctrico: `GH:jlearman.jRhodes3c`, SFZ FLAC, 16 MB, 5 capas, 67 muestras; libre en obras, CC BY 4.0 al redistribuir [O].
  `GH:GregSullivan.E-Pianos` (CP80, Pianet, Wurlitzer): CC BY 3.0 [O]. VCSL `TX81Z` (FM digital): CC0, 29-64 MB.
- Órgano y clave: VCSL (tubos, renacentista, 5 claves) y VSCO (órgano), CC0, un registro por carpeta; Hammond no.
- VCSL, CC0: salterio, strumstick, dan tranh, arpa celta, dulce, armónica, didgeridoo.
- `FP/Ethnic/bagpipe.html`: gaita CC0 [O], SFZ o SF2, 5-19 MB.
- CC0 en `SFZI/folk/` [L]: ganjo (23 MB), Horse Pulse (180 MB), Etherealwinds Harp II CE (200 MB). `KAR:squidpipes` (CC0, 49 MB).
- `GH:aliexpress-erhu`, `GH:cithara-barbarica`, `GH:hungarian_zither`: CC0 [O], repos de 77 a 660 MB; calidad sin dato.
- https://www.polyphone.io/en/soundfonts/instrument-sets/516-early-european-instruments : zanfona, tagelharpa, jouhikko; SF2 de 15 MB, «dominio
  público» [L], descarga con cuenta y origen «varias grabaciones»: dudoso [C].
### Descartados o con cuidado
- Philharmonia: libre incluso comercial, pero prohíbe redistribuir como muestras o instrumento [O]
  (https://philharmonia.co.uk/resources/sound-samples/).
- https://virtualplaying.com/virtual-playing-orchestra/ mezcla Sampling Plus 1.0 y CC BY-SA [O].
- No comercial: MF Tin Whistle y Rickenbacker 4001 (CC BY-NC-SA). Fuera de CC0/BY: Salamander Drumkit y Sam's Sonor (BY-SA), banjo Kay (GPL).
## 2. Síntesis sin pantalla
La licencia del programa no alcanza al audio que produce [O] (https://www.gnu.org/licenses/gpl-faq.html#WhatCaseIsOutputGPL), salvo que copie
material propio en la salida; cada banco de muestras o presets grabados tiene su licencia.
- Surge XT (GPL-3, https://github.com/surge-synthesizer/surge): **sí tiene módulo de Python**, `surgepy` (`createSurge`, `loadPatch`, `playNote`,
  `processMultiBlock`) [O]; se compila con `-DSURGE_BUILD_PYTHON_BINDINGS=ON`. El `surge-xt-cli` es de tiempo real (no vi opción de render) [C]. Su
  FAQ (https://surge-synth-team.org/surge-xt/faq/) [O]: lo creado, incluso desde presets de fábrica, es del autor y vendible.
- SuperCollider (GPL-3): no realtime con `scsynth -N` o `Score.recordNRT` [O] (https://doc.sccode.org/Guides/Non-Realtime-Synthesis.html).
- Csound (LGPL-2.1): `csound -W -o salida.wav pieza.csd` [O] (https://csound.com/docs/manual/CommandFlags.html); el más simple en contenedor [C].
- Faust: el código generado no hereda la LGPL del compilador; mirar librerías [O] (https://faustdoc.grame.fr/manual/faq/). Render a archivo vía
  DawDreamer (`faust2sndfile` sin comprobar).
- DawDreamer (GPL-3, https://github.com/DBraun/DawDreamer): `render` y `get_audio`, VST3 y Faust en Linux, Python 3.11-3.14 [O].
- pedalboard (GPL-3, https://github.com/spotify/pedalboard): efectos y VST3 desde Python; podría alojar Surge o Dexed [C].
- Dexed (GPL-3, https://github.com/asb2m10/dexed): FM tipo DX7, como VST3 en los dos anteriores (sin probar); origen de cartuchos sin comprobar.
- Furnace (GPL-2+): chiptune, `furnace -output x.wav cancion.fur` [O] (https://tildearrow.org/furnace/doc/latest/8-advanced/command-line.html).
- Orden para probar [C]: Surge XT (sintes, ambient, electrónica), Csound o SuperCollider (efectos), Furnace (chiptune).
## 3. Efectos y ambientes grabados
- Kenney, CC0 [O] (https://kenney.nl/support): comercial, sin crédito, redistribuible. Packs pequeños: impactos 130
  (https://kenney.nl/assets/impact-sounds), interfaz, RPG, ciencia ficción.
- Freesound [O] (https://freesound.org/help/faq/): licencia por sonido. CC0 comercial y redistribuible; CC BY igual con crédito; fuera BY-NC y
  Sampling+.
- NPS [O] (https://www.nps.gov/subjects/sound/gallery.htm): dominio público, pide crédito; MP3 de animales, agua, meteorología.
- radio aporee [O] (https://aporee.org/maps/info/#license): quien sube elige dominio público o una de 6 CC; filtrar una a una (vale PD y CC BY).
- Sonniss GDC, licencia v2.0 de 2026-08-27 [O] (https://sonniss.com/gdc-bundle-license/): juegos y vídeos comerciales sin crédito; **prohíbe
  redistribuir como efectos**, retocados o en paquetes, y entrenar IA. 7,47 GB el de 2026 y >200 GB los 9 anteriores (https://gdc.sonniss.com/).
- Xeno-canto (aves): licencia por grabación, muchas NC; hay CC0 [Op] (https://xeno-canto.org/help/search, visto por buscador). Solo CC0 o BY.
- **Descartado**, BBC: RemArc es solo personal, educativo e investigación; comercial de pago [Op], texto oficial no leído
  (https://www.musicradar.com/news/the-bbc-is-letting-you-download-more-than-16000-free-sound-effect-samples-from-its-archive).
- [C] Nada de Sonniss en el repo público. Ambientes: NPS, Freesound CC0 y síntesis; guardar URL, autor y licencia de cada archivo.
## 4. Partituras y MIDI (además de Mutopia; referencia de oficio, no para copiar)
- OpenScore Lieder, CC0 [O] (https://github.com/OpenScore/Lieder): >1200 canciones del XIX; MSCX convertible a MXL y MIDI.
- OpenScore String Quartets, CC0 [O] (https://github.com/OpenScore/StringQuartets): escritura de cuerda.
- Groove MIDI, CC BY 4.0 [O] (https://magenta.tensorflow.org/datasets/groove): 13,6 h de batería tocada, 1150 MIDI, 3 MB solo MIDI. [C] Lo más útil:
  ritmo con microtiempo real por estilos.
- PDMX, conjunto CC BY 4.0 [O] (https://zenodo.org/records/15571083): >250 000 partituras de MuseScore, 14,4 GB; usar `no_license_conflict` (222 856).
  La etiqueta de origen la puso quien subió cada una [C].
## 5. Reverberación e impulsos, mezcla y masterizado
- Canyon Soundings: 51 impulsos estéreo 48 kHz/24 bits, CC0 según buscador [L], confirmar
  (https://www.kvraudio.com/product/canyon-soundings-by-cthonophonic).
- Voxengo [O] (https://www.voxengo.com/impulses/): uso comercial libre; redistribuir solo completos, gratis y con su aviso; no es CC.
- EchoThief [O] (http://www.echothief.com/): la web solo muestra «Copyright» y contacto comercial; no dar por libre hasta leer la descarga (matiza lo
  anotado en `herramientas-musica.md`).
- OpenAIR (https://www.openair.hosted.york.ac.uk, licencia por impulso; certificado caducado hoy) y MAIR, CC BY 4.0
  (https://zenodo.org/records/2639677).
- ffmpeg [O] (https://ffmpeg.org/ffmpeg-filters.html): `afir`, `loudnorm`, `adynamicequalizer`, `acompressor`, `alimiter`, `highpass`. Basta al
  empezar [C]. pedalboard: convolución, compresor, limitador.
- matchering (GPL-3, https://github.com/sergree/matchering): iguala nivel y espectro a una referencia, que debe ser propia o CC0 [C].
- Sonoridad: pyloudnorm (MIT, https://pypi.org/project/pyloudnorm/), libebur128 (MIT, https://github.com/jiixyj/libebur128), ffmpeg-normalize
  (https://github.com/slhck/ffmpeg-normalize).
- Airwindows (MIT, https://github.com/airwindows/airwindows): efectos; son plugins, necesitan anfitrión.
## Sin comprobar
- Capas y tomas de virtuosity, black-and-blue, guitarras, VCSL y VSCO; calidad oída de todo; qué SFZ faltan en VCSL y VSCO.
- Si el «legato» de Bigcat, bear-sax y war-tuba es grabado o simulado. Bajo y órgano de FreePats.
- Coro KBH, CC BY 4.0 según un foro (https://musescore.org/en/node/285707); su ficha (https://musical-artifacts.com/artifacts/387) dio 403.
- Textos oficiales de BBC y Xeno-canto; si Freesound exige cuenta para descargar; fechas de los packs de Kenney; tamaños de MAIR y Voxengo.
- Compilar `surgepy`; cargar Surge y Dexed en DawDreamer o pedalboard; memoria de sfizz con baterías de 2 GB; ZynAddSubFX (GPL-2) a archivo.
## Hueco → mejor opción [C]
Lo propuesto ronda 8-10 GB de los 25 libres; bajar solo las carpetas que pida cada estilo.
| Hueco | Mejor opción | Tamaño | Licencia |
|---|---|---|---|
| Batería acústica | virtuosity (jazz), big-rusty (rock) | 1,1 y 2,3 GB | CC0 |
| Batería electrónica, sintes, ambient | Surge XT (`surgepy`) | por medir | GPL-3, audio libre |
| Chiptune | Furnace | por medir | GPL-2+, audio libre |
| Percusión de mano y mundo | VCSL | cientos de MB | CC0 |
| Bajo eléctrico, contrabajo | black-and-blue o growly, meatbass | 1,07 GB o 181 MB; ~243 MB | CC0 |
| Guitarra eléctrica | black-and-green, shinyguitar | 500 y 352 MB | CC0 |
| Cuerda solista y sección | VSCO y Bigcat cello | ~2,3 GB y 134 MB | CC0 |
| Madera y metal | VSCO, VCSL, bear-sax, war-tuba | ~130 MB cada añadido | CC0 |
| Piano eléctrico; órgano y clave | jRhodes3c; VCSL | 16 MB; <1 GB | CC BY 4.0 al redistribuir; CC0 |
| Efectos y ambientes | Kenney, Freesound CC0, NPS, síntesis | según selección | CC0 y dominio público |
| Ritmos de referencia | Groove MIDI | 3 MB | CC BY 4.0 |
| Reverberación | Canyon Soundings (confirmar) | por medir | CC0 |
## Familias sin nada libre que convenza [C]
- Coros sin letra (solo montando uno propio con VocalSet).
- Cuerda frotada con legato real, solista o sección, viola solista incluida; metal solista con legato.
- Guitarra de nailon y de acero de calidad, con rasgueos.
- Zanfona, laúd, crumhorn, rabel y otra cuerda antigua o folclórica de procedencia clara.
- Órgano Hammond muestreado; cajas de ritmos clásicas (sintetizar).
