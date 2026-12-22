# P-nqezbg: música del vídeo de apertura

Petición de `galivelop-social-manage` (SM-127), aceptada por la persona el 2026-12-22. Texto completo: `gvsd show P-nqezbg`.

## Qué se pide

Lo-fi instrumental, 74 BPM, unos 60 s, final cerrado; el carácter de `referencias/C3-lo-fi-74-limpia.mp3` con mejor audio; sin voz, vinilo, soplo ni
eco marcado. WAV 48 kHz 24 bits y MP3, en torno a -14 LUFS sin saturar. Con modelo, licencia y semilla.

## Pasos

1. [ ] Ficha reproducible en `prototipo/tomas.py`, antes de la primera Toma.
2. [ ] Toma con la semilla 1: tiempo y memoria en la Deck.
3. [ ] Tomas 2 y 3.
4. [ ] Escucha de la persona frente a la C3 (antes, comprobar que los cascos no están en modo llamada).
5. [ ] Entrega por `gvsd deliver`, con commit, rutas, medidas y licencia.

## Criterios del paso 1

La Ficha lleva lo necesario para volver a generar la Toma y para saber si salió igual: huella de cada modelo, commit de acestep.cpp, imagen de podman,
petición con su semilla, petición que sale de `ace-lm`, filtro de masterizado, versión de ffmpeg y huella de los audios. Lleva la licencia del motor y
de los pesos, y una copia queda junto al audio.
