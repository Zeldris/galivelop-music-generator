# P-nqezbg: música del vídeo de apertura

Petición de `galivelop-social-manage` (SM-127), aceptada por la persona el 2026-12-22. Texto completo: `gvsd show P-nqezbg`.

## Qué se pide

Lo-fi instrumental, 74 BPM, unos 60 s, final cerrado; el carácter de `referencias/C3-lo-fi-74-limpia.mp3` con mejor audio; sin voz, vinilo, soplo ni
eco marcado. WAV 48 kHz 24 bits y MP3, en torno a -14 LUFS sin saturar. Con modelo, licencia y semilla.

## Pasos

1. [x] Ficha reproducible en `prototipo/tomas.py`, antes de la primera Toma.
2. [x] Toma con la semilla 1: tiempo y memoria en la Deck.
3. [ ] Tomas 2 y 3.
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

- **Tiempo:** 4 min 34 s la Toma 1, con las huellas de los modelos y el masterizado.
- **Memoria de la Toma 1:** la disponible bajó de 5,1 a 2,6 GB y el swap subió de 4,2 a 7,6 GB de 8,2, con otros tres contenedores en marcha. La GPU llegó a
  4,2 GB de memoria compartida (GTT) y 1,1 GB propia. Cabe, pero justo.
- **La Toma 1 por dentro:** entrada unos 20 dB por debajo del cuerpo durante 8 s, y apagado desde el segundo 44. De ahí el LRA de 20 (la C3, 7,3).
