# P-rcq2hn: música del vídeo del taller (25 s, sin voz)

Petición de `galivelop-video-generator`, aceptada por la persona el 2026-12-24 (GVMG-84). Texto completo, con las marcas: `gvsd show P-rcq2hn`.
**El vídeo no ha salido:** aquí, que es público, no se cuenta ni se cita.

## Qué se pide

- Un WAV de 25 s exactos, cola incluida: estéreo, 48 kHz, 24 bits, sin limitador, pico de -1 dBTP o menos. Se entrega con la huella de marcas `c4b9baf6`.
- Lenta y limpia, sin golpes, batería ni efectos. Cinco cambios en 1,88, 6,25, 12,5, 17,5 y 21,25 s, a ±0,2 s; ningún hueco de 0,5 s o más.
- Va entre la entrada y el cierre de `P-afnkdj` (do mayor, arpa), sin solaparse: tiene que empezar y acabar bien junto a ellos.
- La persona rechazó la música por código que llevaba. Pueden ir varias candidatas: elige ella, de oído.

## Pasos

1. [x] Dirección musical, decidida con la persona antes de componer.
   - Preguntadas Q-69 a Q-73 el 2026-12-25 y contestadas el mismo día: sí a todo lo recomendado. Visto el borrador mudo: 25 s, 1920x1080, y las marcas coinciden con sus cambios.
   - A 96 golpes por minuto las cinco marcas caen exactas en los golpes 3, 10, 20, 28 y 34 (25 s son 40 golpes).
2. [x] Candidatas con instrumentos grabados, medidas y puestas sobre el borrador mudo.
   - `prototipo/taller.py hacer --salida … --video …`, en `~/.local/share/galivelop-audio/escuchas/taller/` (1 min 23 s en la Deck). `taller-1-piano` y
     `taller-2-arpa`; cada `-montada.mp4` lleva la entrada, el borrador con la música y el cierre (34,2 s). Hoja: `encargos/P-rcq2hn.direccion.json`.
   - Las dos: 25 s exactos, −18,2 LUFS, pico de −3,2 y −3,3 dBTP, sin huecos de 0,5 s (umbral −50 dBFS), en do mayor. **Decirlo en la entrega:** a los −14 LUFS
     del montaje el pico quedaría hacia +1 dBTP; sin limitador caben hasta unos −16,0 LUFS con el pico en −1.
   - El piano (Salamander) obliga a poner su crédito en cada publicación; suena en las dos.
3. [x] Escucha: la persona elige `taller-1-piano` el 2026-12-25 («me quedo con piano», Q-74), sin pedir cambios.
4. [x] Revisión del código (`6da9a5f...5d67958`): cinco hallazgos, ninguno del audio. Arreglados dos (el vídeo que no dura 25 s; el hueco justo antes del fundido); tres leves, en `docs/records/pending.md`.
5. [x] Entregada el 2026-12-25 (commit `b6b6748`, avisado en el Hilo del crédito y del volumen); la cierra el Origen. Con la ficha `encargos/P-rcq2hn.entrega.json`: `gvsd deliver --piece es=…` o `--without es`, como en Q-23 (el audio no entra en git).
