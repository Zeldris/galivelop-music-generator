# `P-knz35d` — Música de fondo para el vídeo de GVTerm (GVMG-99)

Petición de `galivelop-social-manage`, aceptada por la persona el 2026-12-30 (Q-99). Texto completo: `gvsd show P-knz35d`. **El vídeo no ha salido:** el
guion está en el repo del Origen (`content/marca/youtube/guion-gvterm.md`) y no se copia aquí.

## Qué piden

- Base instrumental de 60 a 70 s para narración, que no compita con la voz: sobria, de taller, con pulso ligero y final limpio.
- **Para el 15 de enero de 2027**, detrás de lo ya pedido. El vídeo sale en español y en inglés.
- La Entrega: WAV, tempo, licencia o crédito y ruta, en el hilo.

## Dirección de partida (del agente; la persona la confirma de oído)

| | |
|---|---|
| Función | Acompaña una explicación tranquila: anda, no llama la atención |
| Sonido | El de `taller-1-piano`, que la persona ya eligió (Q-74): piano de cola en registro medio, contrabajo pellizcado y arpa que contesta |
| Pulso | Unos 96 golpes por minuto, en mayor, marcado por el contrabajo; sin batería |
| Bajo la voz | Frases cortas con aire, sin melodía seguida, y sitio de 1 a 4 kHz (lo mide `montaje.py`) |
| Forma | Entrada corta, tres partes que cambian con las tres vistas, un momento casi solo para la cifra de memoria, y cierre que resuelve |

- **No:** melodía aguda de xilófono (Q-66), ritmo lento y lúgubre, tono de anuncio, tambores de Tarkor.
- **Encargo:** familia `camara`, uso `bajo-voz`.
- El piano es Salamander, CC BY 3.0: crédito obligatorio en cada publicación. Avisado en el hilo.

## Pasos

1. [x] Dos muestras cortas y distintas, montadas sobre una guía visual con el texto en pantalla (2026-12-30).
   - `python3 prototipo/gvterm.py hacer --salida ~/.local/share/galivelop-audio/escuchas/gvterm` (32 s en la Deck). Duran 25 s, diez compases: las escenas 1
     a 3 del guion, que cambian en 10 y 17,5 s (tiempos estimados), y un cierre. Se escuchan en `escucha/`. Hoja: `encargos/P-knz35d.direccion.json`.
   - `gvterm-1-paso`: el contrabajo anda, el piano canta en frases cortas y el arpa contesta. `gvterm-2-trama`: chelos y violas pellizcados llevan el pulso y
     el piano pone notas largas. Las dos, a 96 y en do mayor; el motivo de la entrada de marca abre la escena del panel.
   - Las dos: −19,6 LUFS, pico de −4,4 y −3,2 dBTP, de 1 a 4 kHz a −16,4 y −17,6 dB del total, sin clics ni huecos. **Sin probar con una voz:** el sitio
     para ella lo mide `montaje.py` cuando llegue la locución.
   - El texto de la guía está fuera del repo, en `~/.local/share/galivelop-audio/textos/P-knz35d.json`. El código (`gvterm.py` y `gvterm_entera.py`), revisado el 2026-12-31; lo leve, en `docs/records/pending.md`.
2. [x] Escucha de la persona: eligió **`gvterm-2-trama`** (Q-100, 2026-12-31: «nos quedamos con gvterm-2-trama»).
3. [x] Pieza entera con tiempos estimados; test y comprobador (2026-12-31). Escuchada: «perfecto» (Q-101, 2026-12-31).
   - `python3 prototipo/gvterm_entera.py hacer --salida ~/.local/share/galivelop-audio/escuchas/gvterm-entera` (39 s en la Deck). 65 s, 26 compases, ocho
     escenas que empiezan en 0, 10, 17,5, 25, 32,5, 40, 47,5 y 55 s. Cada una se escribe desde su pulso 0, para alargarla o acortarla por compases.
   - Los cuatro primeros compases son los de la muestra. La trama cambia con las tres vistas; en la cifra de memoria (40 s) calla y queda el piano casi solo,
     con el motivo despacio; el motivo de marca abre la vista General y la pregunta final.
   - −20,4 LUFS, pico de −3,2 dBTP. El comprobador (`encargos/P-knz35d.encargo.json`) solo echa en falta la voz y la entrega.
   - **Con una voz suplente** (el borrador de `P-h7jkhy`, no la locución): a 15 LU, 7,3 dB de sitio de 1 a 4 kHz en el peor tramo; a 18 LU, 10,3. Sin fallos.
     Los 15 LU del Encargo son una suposición, tomada de la Q-22: se confirma con la locución.
   - El texto de la guía, fuera del repo: `~/.local/share/galivelop-audio/textos/P-knz35d-entera.json`.
   - **Se generó sin pasar la Puerta de Dirección:** pide tres muestras y había dos; `check_choice` solo miraba la elección. Lo vio la revisión del 2026-12-31.
     Ya pasa por `direccion.sheet_problems`. La persona decidió ese día que bastan dos, también en adelante (Q-102, a), y la Puerta la deja pasar.
     El audio hecho no se ha tocado.
4. [x] Ajuste a la locución (`P-tzyh4v`) (2027-01-01). **Falta la Escucha de la persona.** El guion y el Origen no fijan tiempos de montaje.
   - `python3 prototipo/gvterm_entera.py locucion --salida ~/.local/share/galivelop-audio/escuchas/gvterm-locucion` (2 min 24 s en la Deck). La aprobada (`hacer`) sigue saliendo con la misma huella, `d137b40d…`.
   - **Una sola pieza no vale:** con la frase más larga de cada escena dura 70 s, pero en español quedan sin voz 3,2 s en la escena 2 y en la 4 (se admitían 2,5 por escena). Hay dos versiones: es, 65 s, compases 5-2-4-3-3-4-2-3; en, 70 s, 5-3-4-4-3-4-2-3.
   - Instrumentos, tempo, tono, motivos y mezcla, sin cambios; solo compases (`VARIANTS`). Cada frase entra 0,25 a 0,5 s tras empezar su escena (se corta su silencio de los extremos) y acaba al menos 0,4 s antes de la siguiente; en la última, antes del compás de cierre.
   - En la carpeta: música sola (−20,5 LUFS), voz montada, mezcla (música fija 15 LU bajo la voz; las dos juntas a −16 LUFS), un MP4 por idioma y `tiempos.json` para vídeo.
   - Comprobador: las dos, «vale» (sin `--entrega`). De 1 a 4 kHz, en el peor tramo, la voz saca a la música 9,6 dB (es) y 9,5 (en) a 15 LU; 12,6 y 12,5 a 18 LU. Los 15 LU siguen siendo una suposición.
   - El texto en inglés de la guía, fuera del repo: `~/.local/share/galivelop-audio/textos/P-knz35d-entera-en.json`.
5. [ ] Escucha final, revisión del código, sello con `prototipo/sellar.py` y `gvsd deliver`.
