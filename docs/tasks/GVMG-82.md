# GVMG-82: barrido de `prototipo/sonido.py`

Leves que la retro de la 0.1.0 dejó en la prueba de sonido y en las funciones que comparten los demás scripts.

## Qué fallaba

- `hacer` borraba `muestreado/trabajo/` entera, también lo que otros scripts tenían dentro.
- `--referencias` se anunciaba como carpeta y pedía archivos; un MP3 pasaba el filtro y rompía al final, dentro de la imagen.
- Si fallaba un extracto, en `--salida` quedaban audios nuevos junto al `fuentes.json` anterior.
- `MAX_S` repite `direccion.MAX_SAMPLE_S` y nada los comparaba.
- En el arpa, fa sostenido 4 y sol 4 alternan dos tomas que salen a unos 5 dB (picos de 7,5 y 15,9 dB en `mf`).
- sfizz, ffmpeg y podman solo se probaban con dobles.

## Qué cambia

- Cada `hacer` usa una carpeta propia en `trabajo/`; `temporary` pasa de `eco.py` a `sonido.py`.
- Los resultados se escriben aparte y pasan a `--salida` al final, con `fuentes.json` el último. La carpeta no se sustituye.
- Las referencias se comprueban antes de crear nada y se convierten a WAV con ffmpeg antes de tocar. Dos con el mismo nombre se rechazan.
- `--extractos` toca solo algunos; se niega si en `--salida` hay otros, que se quedarían sin ficha.
- `sfz` y `mix_parts` aceptan `even`, apagado: las piezas aprobadas suenan igual. `voz.py` no cambia.
- `MAX_S` no puede importarse (`sonido.py` va solo en la imagen): un test los compara.

## Hecho cuando

1. [x] Lo ajeno en `trabajo/` sobrevive, salga bien o mal.
2. [x] Un extracto fallido deja `--salida` como estaba, también si no existía.
3. [x] Un MP3 sirve de referencia y una ilegible para antes de podman.
4. [x] Con `even`, las dos tomas salen iguales; sin él, el SFZ no cambia.
5. [x] Prueba de humo con podman, sfizz y ffmpeg reales, pasada en el Deck (sin ellos, sale saltada; también en el CI, que no tiene la imagen ni las muestras: excepción a la regla de `REVIEW.md`, «Tests»).

Queda `prototipo/sa3.py`, probado solo con dobles (`docs/records/pending.md`).
