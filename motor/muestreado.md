# Instrumentos grabados: instalación

Segunda fuente de sonido, para la prueba de sonido de GVMG-5 (`prototipo/sonido.py`): muestras de instrumentos reales tocadas con sfizz. Todo vive
en `~/.local/share/galivelop-audio/muestreado/`, sin tocar el sistema: `img/` (imagen), `bancos/` (muestras), `obra/` (partitura) y `trabajo/` (se
puede borrar). Nada de eso entra en git.

Antes de nada, las carpetas:

```bash
mkdir -p ~/.local/share/galivelop-audio/muestreado/{img,bancos,obra}
```

## Imagen

sfizz 1.2.3 (BSD-2), del código oficial: `https://github.com/sfztools/sfizz/releases/download/1.2.3/sfizz-1.2.3.tar.gz` (etiqueta 1.2.3, commit
`4e70dc0bef53b41f2853ed46e26f5911114c92d0`), sha256 `a9339eac7620d7f0f6b44bdfe860680fab73e66efad4b5f15b21198dd9436822`. Compiló a la primera.
El `.tar.gz` y este `Containerfile` van en `img/`:

```dockerfile
FROM docker.io/library/ubuntu:22.04
RUN apt-get update && apt-get install -y --no-install-recommends build-essential cmake pkg-config libsndfile1-dev python3 python3-numpy python3-scipy
COPY sfizz-1.2.3.tar.gz /src/
RUN cd /src && tar xzf sfizz-1.2.3.tar.gz --no-same-owner && cmake -S /src/sfizz-1.2.3 -B /build -DCMAKE_BUILD_TYPE=Release -DSFIZZ_RENDER=ON -DSFIZZ_JACK=OFF -DSFIZZ_SHARED=OFF -DSFIZZ_LV2=OFF -DSFIZZ_VST=OFF -DSFIZZ_AU=OFF -DSFIZZ_TESTS=OFF -DSFIZZ_BENCHMARKS=OFF -DSFIZZ_DEMOS=OFF && cmake --build /build -j6 --target sfizz_render && install "$(find /build -name sfizz_render -type f | head -1)" /usr/local/bin/ && rm -rf /build
RUN apt-get install -y --no-install-recommends sndfile-programs
```

```bash
gvrun hold cpu --app gvmg -- podman build -t localhost/galivelop-muestreado:1 ~/.local/share/galivelop-audio/muestreado/img
```

Construir necesita red; tocar no: `sonido.py` corre la imagen con `--network none`.

## Muestras

La lista de fuentes, con su licencia y la fecha en que se comprobó, es `prototipo/fuentes.json`; `python3 prototipo/procedencia.py disco` mira que lo instalado sea eso (GVMG-32).

| Banco (`bancos/…`) | Commit | Licencia | Qué se bajó |
|---|---|---|---|
| `vsco2`: https://github.com/sgossner/VSCO-2-CE | `440300901dfe9275fd84e0b7763af1f8443ae62e` | CC0 1.0 | contrabajo, chelos, violas, violines y violín solo, en pizzicato; chelos y contrabajo con arco, tuba, trombón tenor, tambor grande étnico y tronco (*log drum*); fagot picado y sostenido; trompa (sostenida y corta), trombón y tuba cortos, clarinete (largo y corto), oboe y flauta cortos |
| `vcsl`: https://github.com/sgossner/VCSL | `c1ea7bcc3c7309650ab0da9d15c9cd1fbc4a4c7e` | CC0 1.0 | arpa de concierto, arpa celta, strumstick con dedo, marimba, salterio pulsado, tambor de marco, bombo, campanas tubulares, campanillas nepalíes, gong y yunques |
| `salamander`: https://github.com/sfzinstruments/SalamanderGrandPiano | `3382bf9496bba2486f5ab0de55a264d1dfc38404` | **CC BY 3.0** | octavas 1 a 6, capas de fuerza 2 a 12 |

**Crédito obligatorio si se publica algo con el piano:** «Salamander Grand Piano, Alexander Holm, CC BY 3.0
(https://creativecommons.org/licenses/by/3.0/), modificado: ecualizado y mezclado».

Clon parcial, solo con las carpetas necesarias:

```bash
mkdir -p ~/.local/share/galivelop-audio/muestreado/bancos && cd ~/.local/share/galivelop-audio/muestreado/bancos
git clone --filter=blob:none --no-checkout https://github.com/sgossner/VSCO-2-CE vsco2
git -C vsco2 sparse-checkout set --no-cone /LICENSE /README.md /Readme.txt '/Strings/Solo Contrabass/Pizz/' '/Strings/Cello Section/pizzT/' '/Strings/Viola Section/pizz/' '/Strings/Violin Section/Pizz/' '/Strings/Solo Violin/Pizz/' '/Strings/Cello Section/susvib/' '/Strings/Solo Contrabass/SusVib/' '/Brass/Tuba/sus/' '/Brass/Tenor Trombone/sus/' '/VSCO 1 Percussion/drums/other/ethnic/giant/' '/VSCO 1 Percussion/varWood/log_drum/' '/Woodwinds/Bassoon/stac/' '/Brass/F Horn/sus/' '/Brass/F Horn/stac/' '/Brass/Tenor Trombone/stac/' '/Brass/Tuba/stac/' '/Woodwinds/Clarinet/stac/' '/Woodwinds/Clarinet/susLong/' '/Woodwinds/Bassoon/sus/' '/Woodwinds/Oboe/Stacc/' '/Woodwinds/Flute/stac/'
git -C vsco2 checkout 440300901dfe9275fd84e0b7763af1f8443ae62e
git clone --filter=blob:none --no-checkout https://github.com/sgossner/VCSL vcsl
git -C vcsl sparse-checkout set --no-cone /LICENSE /README.md '/Chordophones/Composite Chordophones/Concert Harp/' '/Chordophones/Composite Chordophones/Folk Harp/' '/Chordophones/Composite Chordophones/Strumstick/Finger/' '/Idiophones/Struck Idiophones/Marimba/' '/Idiophones/Struck Idiophones/Gong 2/' '/Idiophones/Struck Idiophones/Anvil/' '/Chordophones/Zithers/Psaltery, Bowed and Plucked/Pluck/' '/Membranophones/Struck Membranophones/Frame Drum/' '/Membranophones/Struck Membranophones/Bass Drum 2/' '/Idiophones/Struck Idiophones/Tubular Bells 1/' '/Idiophones/Struck Idiophones/Hand Bells, Nepalese/' '/Idiophones/Struck Idiophones/Claves/' '/Idiophones/Struck Idiophones/Woodblock/' '/Idiophones/Struck Idiophones/Ratchet/' '/Idiophones/Struck Idiophones/Shaker, Large/' '/Idiophones/Struck Idiophones/Guiro/' '/Idiophones/Struck Idiophones/Slapstick/' '/Idiophones/Struck Idiophones/Slit Drum/' '/Idiophones/Struck Idiophones/Cabasa/' '/Idiophones/Struck Idiophones/Brake Drum/' '/Aerophones/Lip Aerophones/Didgeridoo/'
git -C vcsl checkout c1ea7bcc3c7309650ab0da9d15c9cd1fbc4a4c7e
git clone --filter=blob:none --no-checkout https://github.com/sfzinstruments/SalamanderGrandPiano salamander
git -C salamander sparse-checkout set --no-cone /LICENSE /README.md '/Salamander Grand Piano V3.sfz' '/Samples/*[ACF#D]*[1-6]v[2-9].flac' '/Samples/*[1-6]v1[0-2].flac'
git -C salamander checkout 3382bf9496bba2486f5ab0de55a264d1dfc38404
```

- El banco es común a todos los trabajos: una carpeta nueva se añade con `sparse-checkout add`, nunca con `set`, que quita del disco las demás.
- Los SFZ los escribe `sonido.py`, con la afinación, el nivel y el arranque medidos en cada muestra. En VCSL y VSCO 2 el do central se llama C3
  (salvo en el arpa de concierto); en Salamander, C4. Si la octava no cuadra con lo que suena, el script se para.
- Arpa, marimba, strumstick y piano traen una sola toma por nota y fuerza: se alterna con la nota vecina. Las cuerdas traen dos tomas.
- Una pieza nueva pasa `even=True` a `mix_parts` para que las tomas que se alternan suenen al mismo nivel (en el arpa se separaban 5 dB); las aprobadas no lo pasan, para seguir sonando igual.

## Obra

«Come Again», de John Dowland (1597), a cuatro voces: https://www.mutopiaproject.org/cgibin/piece-info.cgi?id=1691 (edición de Peter Chubb, dominio
público). `obra/ComeAgain.mid`, sha256 `4cc353989108ac40a7b74a40b170d331f783d7c6e4dfc9ed12f1e33e4dee59a8`:

```bash
curl -o ~/.local/share/galivelop-audio/muestreado/obra/ComeAgain.mid https://www.mutopiaproject.org/ftp/DowlandJ/ALS17/ComeAgain/ComeAgain.mid
```

## Usar

```bash
python3 prototipo/sonido.py comprobar
gvrun hold cpu --app gvmg -- python3 prototipo/sonido.py hacer --salida <carpeta> [--referencias <audio>...] [--extractos <nombre>...]
```

`comprobar` falla y dice qué notas quedan sin muestra cercana si una descarga está a medias. `--salida` va fuera del repo (es público y el audio no
entra en git): dentro, `hacer` se niega.

Entre los cuatro cambian los instrumentos y la sala, y además cómo se toca: en `sonido-2` y `sonido-4` (piano en la melodía) los acordes no van
desplegados y la cola de cada nota es más corta. `fuentes.json` lo apunta en cada extracto.

Escribe `sonido-1..4` (o los de `--extractos`) en WAV y MP3 y `fuentes.json`, y solo pasan a `--salida` si salen todos: si algo falla, queda lo que había.
Con `--extractos`, se niega si en `--salida` ya hay otros: la ficha nueva no los llevaría y el volumen sale solo de los pedidos.
Las referencias pueden venir en cualquier formato que lea ffmpeg. Solo sirve para extractos de hasta 45 s; una pieza entera pasa por la puerta de `direccion.py`.
El volumen es el mismo en los cuatro y no hay limitador: si a un extracto no le caben los picos a -18 LUFS, bajan los cuatro.

## Las tres muestras de dirección (`prototipo/arreglos.py`)

Usa los mismos bancos e imagen, y dos obras de Mutopia (dominio público; el canon de Bach va escrito en el script):

| Archivo en `obra/` | sha256 |
|---|---|
| `LesSauvages.mid` | `2e68b87d0bc57e72baf8681f86f42b72bc16c66b7752851b236d434d65e13157` |
| `SchumannOp15No01.mid` | `e58e708afe8b31c634a0e9f3354a4ed94670e929d82926f7ff49dea3ebe146c2` |

```bash
cd ~/.local/share/galivelop-audio/muestreado/obra
curl -o LesSauvages.mid https://www.mutopiaproject.org/ftp/RameauJP/sauvages/sauvages.mid
curl -o SchumannOp15No01.mid https://www.mutopiaproject.org/ftp/SchumannR/O15/SchumannOp15No01/SchumannOp15No01.mid
```

```bash
python3 prototipo/arreglos.py comprobar
gvrun hold cpu --app gvmg -- python3 prototipo/arreglos.py hacer --salida <carpeta> --video <mp4>
```

`--video` es el vídeo montado sobre el que se escuchan (44,8 s o más; se usa su imagen, no su sonido). `--salida` va fuera del repo. Escribe
`muestra-5..7` en WAV, MP3 y MP4 y `fuentes.json`, todas a -20 LUFS y sin limitador; si algo falla, en la carpeta queda lo que había.

Las pruebas de `test_sonido.py` que miden audio necesitan numpy y scipy (el CI los instala); sin ellos salen saltadas. Se corren en la imagen:

```bash
podman run --rm --network none -v "$PWD":/repo:ro localhost/galivelop-muestreado:1 python3 -B -m unittest discover -s /repo/prototipo -p test_sonido.py -k Audio
```

## Las muestras que van debajo de una voz (`prototipo/voz.py`)

Para `P-h7jkhy` (`docs/tasks/P-h7jkhy.md`). Mismos bancos e imagen; `voz-4` es el preludio de Bach por sus compases claros. Las obras: las notas de la cantiga de Codax van escritas en el script
(`CODAX`; el ritmo es nuestro y sale de una regla que cuenta `codax_voices`) y las otras dos son MIDI de Mutopia (dominio público):

| Archivo en `obra/` | sha256 |
|---|---|
| `BachBWV846Preludio.mid` | `874e07d0479542971bfceaf420d6117da8d602d89d26eea4610e7dd1ef58bf26` |
| `Gymnopedie3.mid` | `fd1dceff4da08e997b083acc5b571bebe980bc89421b75b052dbb93ecf06ca23` |

```bash
cd ~/.local/share/galivelop-audio/muestreado/obra
curl -o BachBWV846Preludio.mid https://www.mutopiaproject.org/ftp/BachJS/BWV846/wtk1-prelude1/wtk1-prelude1.mid
curl -o Gymnopedie3.mid https://www.mutopiaproject.org/ftp/SatieE/gymnopedie_3/gymnopedie_3.mid
```

```bash
python3 prototipo/voz.py comprobar
gvrun hold cpu --app gvmg -- python3 prototipo/voz.py hacer --salida <carpeta> --video <borrador.mp4>
```

Alrededor de un minuto por muestra; `--muestra voz-1` hace solo esa, al mismo volumen, y conserva lo apuntado de las otras. `--salida` va fuera del repo, y
se niega si en ella hay un `fuentes.json` de otro script.
Escribe, por muestra, WAV y MP3 (la música sola, -20 LUFS, sin limitador), `-con-voz.mp4` (mezclada como la mezcla el vídeo: la música por debajo
de la voz, y sube al callar) y `-sola.mp4`, además de `fuentes.json` con las marcas y los niveles medidos y la huella del borrador usado.

`--margen` son los LU que la música queda bajo la voz mientras hay voz: 18 sin él, de 6 a 40; menos es música más alta. La ficha apunta el de cada
muestra (`con_voz.margen_lu`).

`LEAD` son los segundos que el borrador lleva delante y `VIDEO_S`, lo que dura. Si el borrador cambia de duración o la voz no acaba donde se
espera, el script se para: se miran esos dos datos antes de seguir. También se para con un hueco de 0,5 s o una parte cortada en seco; con una
marca a más de 0,2 s en las notas, sin un ataque claro en el audio o con él a más de 0,06 s; y si la mezcla con la voz no queda en -14 ±1 LUFS, pasa
de -1 dBTP o deja la música a más de 1 LU por encima de lo pedido o 2 por debajo. En un arpegio seguido el audio pasa con cualquier nota, y en las
notas de las muestras vale una que caiga a menos de 0,03 s: que sea la escrita no lo comprueba ninguna de las dos. Cada toma se nivela por lo que suena tras el filtro: en el arpa, dos tomas de la misma nota se separaban 5 dB.

## Disco

2,2 GB en la carpeta (1,9 GB los bancos y su historial de git; `trabajo/`, que se puede borrar, 0,26 GB) y 1,02 GB la imagen, a 2026-12-24 (`du -sh` y
`podman images`).

## La pieza entera (`presentacion.py`)

`voz-4`, la elegida, a lo largo de todo el vídeo (76,2 s en español, 77,1 en inglés; `--idioma en`, sin él `es`): mismos instrumentos, sala, partes y pesos; las duraciones, marcas y margen, en `encargos/P-h7jkhy.json`.
Antes de tocar pasa la puerta de `direccion.py`. Cada idioma, hasta que la persona lo escuche, sin aprobar; el español lo está (2026-12-24).

```
python3 prototipo/presentacion.py comprobar
gvrun hold cpu --app gvmg -- python3 prototipo/presentacion.py hacer --salida <carpeta de fuera del repo> --video <borrador>
```

- Compases 1-3, 1-11 y 15-19 hasta la marca, 1-4 desde ella y el 35 de acorde final; no se añaden notas.
- Para que la marca suba 1 LU, la ganancia de la mezcla sube despacio desde 1,5 s antes y durante 3 s; los dB van en `fuentes.json`.
- Antes de la entrada se borra el arranque del filtro (unos -57 dB al principio del archivo): ahí no hay notas. Si había más de -50 dB, se para.
- `hacer` sobre una carpeta con la pieza ya hecha se para; para sustituirla, `--rehacer`.
- Se para si fallan la duración, el formato, el volumen, el pico, el silencio inicial, las marcas, la que no sube, los huecos, la subida o la
  distancia a la voz (de 1 LU de menos a 2 de más).
- La entrada viene del silencio y el audio la sitúa (0,06 s). En las marcas de dentro del arpegio, los eventos dicen que la nota de las negras 76 y
  88 cae donde se pide; el audio solo, que hay un ataque ahí, sin decir de qué nota.

## La tribu, con tambores graves (`tribu.py`)

Las muestras 8 y 9 de `P-ghffwg`: música propia sobre el vídeo. Las notas pasan por `sonido.py`; los tambores se colocan uno a uno, con tomas que se alternan.

```bash
python3 prototipo/tribu.py comprobar
podman run --rm --network none -v "$PWD":/repo:ro localhost/galivelop-muestreado:1 python3 -B -m unittest discover -s /repo/prototipo -p test_tribu.py -k Drums
gvrun hold cpu --app gvmg -- python3 prototipo/tribu.py hacer --salida <carpeta> --video <mp4> [--rehacer]
```

- **La carpeta de `--salida` se sustituye entera**: con otras cosas dentro se niega, y si ya hay muestras pide `--rehacer`.
- **Cada golpe se redondea** (`ROUND`). Sin eso, los picos del tambor dejaban la mezcla en -27 LUFS; los armónicos que añade son parte de lo que se oye en la tele.
- El tambor grande suena en 66 y 131 Hz, dentro de lo que da un altavoz de tele; el bombo, en 43 Hz, casi solo en cascos: refuerza, nunca lleva el ritmo solo.
- Los yunques de VCSL se midieron y se descartaron para los tambores de `tribu.py`: casi toda su energía está entre 1 y 10 kHz.

## El sonido de marca (`marca.py`)

Para `P-afnkdj` (`docs/tasks/P-afnkdj.md`): un motivo propio de cuatro notas en do mayor sobre un fondo grabado. Tres candidatas de la entrada, con el mismo
fondo, y el cierre de la elegida (`entrada-1`) en 6 s y en 8 s. Los tiempos y niveles de cada forma están en `FORMS`; las notas, en `MOTIFS`.
El fondo va en `~/.local/share/galivelop-audio/ambiente`, fuera de git. Las dos fichas declaran Public Domain Mark 1.0, puesta por quien la subió; `marca.py` comprueba la huella:

| Archivo | Grabación | Autor | sha256 |
|---|---|---|---|
| `aporee_45977_52245.wav` | [olas en la playa de Seaia, Malpica](https://archive.org/details/aporee_45977_52245) | Nicolas Germain | `ed0aedbeafa3437e64b11134bf47c3de4283ce9cc67becc52a0b6c087c81381e` |
| `aporee_53971_61695.mp3` | [gaviotas de noche, Aldeburgh](https://archive.org/details/aporee_53971_61695) | david.j.pitt | `a36c6c5ad3e7c584e9d53610454a6c4006301d210030e44c0bfcb9e189bf8e44` |

```bash
cd ~/.local/share/galivelop-audio/ambiente
curl -fLo aporee_45977_52245.wav https://archive.org/download/aporee_45977_52245/PraiaDeSeaia1808191758.WAV
curl -fLo aporee_53971_61695.mp3 https://archive.org/download/aporee_53971_61695/SEAGULLSKINGSTREET.mp3
```

```bash
python3 prototipo/marca.py comprobar
gvrun hold cpu --app gvmg -- python3 prototipo/marca.py hacer entrada --salida <carpeta> [--video <muestra muda.mp4>]
gvrun hold cpu --app gvmg -- python3 prototipo/marca.py hacer cierre --salida <otra carpeta> [--video <muestra muda.mp4>] [--sobre <vídeo con su sonido.mp4> ...]
```

Medio minuto cada una. Escribe, por pieza, la mezcla (duración exacta, 48 kHz, 24 bits, sin limitador), `-motivo.wav` y `-fondo.wav`, que sumados dan la
mezcla, y con `--video` el MP4 de las que van sobre la muestra; `fuentes.json` lleva notas, medidas, huellas y fuentes. Con `--sobre`, el cierre de 8 s se suma
al final de cada vídeo (los últimos 16 s). Si en `--salida` ya hay `fuentes.json` o salidas de esa familia, se para; con `--rehacer` las sustituye todas, sin
tocar lo demás. Quien publique algo con el piano pone la frase de `creditos`; `entrada-1` y los cierres no lo llevan.

La entrada va a -18 LUFS y los cierres a -20,5 (6 s) y -20 (8 s): son más largos y con más tramos callados, y a -18 las mismas notas sonaban más fuertes
que en la entrada.

## La pieza entera de Tarkor (`tarkor.py`)

`P-ghffwg` entera, 70,4 s: `muestra-9` sin cambiar nada hasta 44,8 s y una segunda parte con su reloj. Partitura y porqué: `docs/tasks/P-ghffwg.md`; marcas,
silencios y duración: `encargos/P-ghffwg.json`. Antes de tocar pasa la puerta de `direccion.py`. Sin aprobar hasta que la persona la escuche.

```bash
python3 prototipo/tarkor.py comprobar
podman run --rm --network none -v "$PWD":/repo:ro localhost/galivelop-muestreado:1 python3 -B -m unittest discover -s /repo/prototipo -p test_tarkor.py -k Signal
gvrun hold cpu --app gvmg -- python3 prototipo/tarkor.py hacer --salida <carpeta de fuera del repo> --video <mp4> [--rehacer]
```

- **Se compara con el WAV elegido** (`--muestra`, con la huella de la hoja de dirección): salvo una ganancia constante, tiene que quedar en -130 dB o menos.
- **Un freno de picos**, solo en esta pieza: empieza unos 10 ms antes de la punta y suelta en unos 50 ms. Prueba a -15 LUFS y baja de uno en uno si en algún punto
  hay que frenar más de 4 dB. Cuánto, cuándo y durante cuánto frena va en `ficha.json`.
- Toca la pieza dos veces y se para si no sale lo mismo, o si fallan la duración, el volumen, el pico, las marcas, los silencios o el nivel de un tramo.
- **El volumen y el pico son los del encargo** (`medidas`). Fuera de `lufs` ± `tolerancia_lufs` se para, salvo que la persona lo haya aceptado y el encargo lo
  diga: `"lufs_aceptado": {"lufs": <medido>, "fuente": "<pregunta>"}`; solo vale lo medido a 0,1 o menos de ese número, y la ficha lo apunta en
  `excepcion_de_volumen`.
- **Una marca tiene su ataque** si entre 40 y 200 Hz la energía sube 9 dB o más (80 ms antes y después) a `margen_s` o menos de su segundo.
- La carpeta de `--salida` se sustituye entera: con otras cosas dentro se niega, también si aparecen mientras toca.

## Las tres muestras de eco (`eco.py`)

Las muestras de dirección de `P-nqezbg`: toca las partituras de `encargos/P-nqezbg.partituras.json` con las notas de `sonido.py` y los tambores de `tribu.py`.

```bash
python3 prototipo/eco.py comprobar
podman run --rm --network none -v "$PWD":/repo:ro localhost/galivelop-muestreado:1 python3 -B -m unittest discover -s /repo/prototipo -p test_eco.py -k Signal
gvrun hold cpu --app gvmg -- python3 prototipo/eco.py hacer --salida <carpeta de fuera del repo> [--texto <json>] [--rehacer]
```

- Por muestra: la mezcla, `-musica` (sin los pasos) y `-pasos` en WAV con la misma ganancia, MP3 y un MP4 con el texto de las escenas; `fuentes.json` con las medidas.
- El texto (`[[desde, hasta, "texto"], …]`) se lee de un archivo de fuera del repo: el guion no ha salido.
- Se para si fallan la duración, el volumen, el pico, el silencio a cero, la suma de las pistas o si algo empieza en el silencio o en un hueco (esto se mira en la partitura ya humanizada, no en el audio).
- El cero exacto del silencio es el de los WAV: el MP3 y el MP4, al comprimir, no quedan a cero en los bordes.
- Las anclas de una partitura pueden acabar antes que la muestra: pasada la última, sigue el tempo del último tramo.

## Las tres músicas de «Solo cambia la música» (`cambia.py`)

`P-bmtc0n` y `P-qazc24` (`docs/tasks/P-bmtc0n.md`): dos candidatas, cada una con la versión traviesa, inquietante y triste de una melodía corta, 8 s cada una, sin voz.

```bash
python3 prototipo/cambia.py comprobar
podman run --rm --network none -v "$PWD":/repo:ro localhost/galivelop-muestreado:1 python3 -B -m unittest discover -s /repo/prototipo -p test_cambia.py -k Signal
gvrun hold cpu --app gvmg -- python3 prototipo/cambia.py hacer --salida <carpeta de fuera del repo> [--texto <json>] [--rehacer]
```

- Los rótulos y la frase de la guía no están en el repo: se leen de `~/.local/share/galivelop-audio/textos/P-bmtc0n.json` (o `--texto`).
- Con `--rehacer` se niega si en `escucha/` hay algo que no sea `candidatas-<n>.mp4`.

- Por música: WAV 48 kHz 24 bits, MP3 y un JSON con el mismo nombre (inicio, duración, altura y voz de cada nota); además `medidas.json`, `fuentes.json`,
  `licencia.txt` y `escucha/candidatas-1.mp4` y `-2.mp4` (las tres seguidas sobre una guía visual).
- Los tiempos del JSON salen de la partitura; la duración de las notas de 1,8 s o más, de tocarlas solas y ver dónde se apagan.
- La frase hablada cae en `VOICE` (3,4 a 6,2 s), provisional hasta que se mida la voz.
- Se para si algo suena pasados los 7,5 s en la partitura, si bajo la frase hay más de la mitad de notas que antes, si no se apaga solo al final, si una nota de arco se apaga antes de lo escrito, si una música con `hueco` no cae 4 dB bajo la frase, o si las seis
  no quedan a menos de 0,3 LU del mismo volumen.

## Los vientos de la muestra del faro (`faro_trailer.py`)

`P-a3dayv` (`docs/tasks/P-a3dayv.md`): dos candidatas de 18 s solo con viento grabado. Los instrumentos cortos y sostenidos están en `WINDS`, en el script.
Las carpetas de viento son de `vsco2`; con un clon anterior se añaden con `git -C vsco2 sparse-checkout add` y las mismas rutas.

```bash
python3 prototipo/faro_trailer.py comprobar
gvrun hold cpu --app gvmg -- python3 prototipo/faro_trailer.py hacer --salida <carpeta de fuera del repo> [--rehacer]
```
