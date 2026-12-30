# P-tdb30k: entrada del faro en 3D, a 5 s

Petición de `galivelop-video-generator`, aceptada por la persona el 2026-12-28 (GVMG-90). Texto completo: `gvsd show P-tdb30k`.

## Qué se pide

- El mismo sonido de la entrada aprobada (ola, gaviota lejos y las notas propias) en WAV de 48 kHz y 5,00 s, con licencia y fuentes.
- Actual: `content/marca/faro/sonido/entrada.flac` y `fuentes.json` de `galivelop-video-generator`. El cierre (6 s) no cambia.
- Imagen: la linterna se enciende de 0 a 0,47 s; el haz barre de 0,4 a 2,8 s y se apaga hasta 3,27 s; el nombre queda quieto de 2,83 a 3,8 s
  (ahí se apoyan las notas); la ola sube de 3,8 a 5,0 s.
- **Para el 29 de diciembre de 2026.** Si no llega, usan el actual retrasado 1,4 s. La persona lo aprueba de oído.

## Pasos

1. [x] El actual es `entrada-1`, de aquí (`prototipo/marca.py`, P-afnkdj): arpa y contrabajo (CC0) y olas y gaviota de dominio público.
2. [x] `python3 prototipo/marca.py hacer faro --salida ~/.local/share/galivelop-audio/escuchas/marca/faro --video <entrada-previo.mp4 del faro>`
   (CPU: `gvrun hold cpu --app gvmg --`). `faro-5`: las notas de `entrada-1` 1,18 s más tarde (sol 2,0; do 2,3; si 2,6; mi 2,9), la ola en 4,2.
   5,00 s, −18 LUFS, pico −2,2 dBTP. Las notas, 1,4 dB más fuertes que en la aprobada (mismo LUFS con más mar suave delante); el vídeo vuelve a llevarla a −18.
3. [x] **Aprobada por la persona** el 2026-12-28 (`faro-5.mp4`: «perfecto!»).
   - El sello falla solo en `coherencia.tonalidad` (do 0,65, sol 0,77; límite de diferencia, 0,1). Q-86 contestada: se quita la tonalidad en este Encargo.
     El Encargo y la entrega suben juntos, ya sellados (`test_encargo.py` lo exige, y su lista de ids hay que ampliarla).
     El Encargo es el de `entrada-1` con la pieza `faro-5`, 5 s y la marca `apoyo` en 3,315 ±0,485.
     La `entrega.json` se escribe al sellar, con `archivo` = `escuchas/marca/faro/faro-5.wav` y las fuentes `vsco2`, `vcsl`, `olas` y `gaviota`.
4. [x] Sellada (`6d493b5`), sin tonalidad en el Encargo por Q-86, y **entregada** con `gvsd deliver` el 2026-12-28. Cierra el Origen.
5. [x] Código (`marca.py`) revisado antes del PR a la versión (`dddb876`).
