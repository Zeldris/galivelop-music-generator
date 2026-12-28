# P-afnkdj: sonido de marca, entrada (3,2 s) y cierre (6 s)

Petición de `galivelop-video-generator`, aceptada por la persona el 2026-12-24 (Q-18), **detrás de la elección de dirección de `P-h7jkhy`**.
Texto completo, con la muestra y los tiempos: `gvsd show P-afnkdj`. **No ha salido:** aquí, que es público, no se cuenta ni se cita.

## Qué se pide

- Dos WAV estéreo de 48 kHz y 24 bits, de la duración exacta con la cola incluida, sin limitador, pico de -1 dBTP o menos.
- Un motivo propio de tres o cuatro notas, siempre el mismo; el cierre es ese motivo más largo y resuelto. Sin golpes, batería ni tono de tráiler.
- Si se puede, el motivo y el ambiente en pistas separadas. De cada sonido, su origen y su licencia (uso público y continuado).
- Decir la tonalidad: convive con la música de `P-h7jkhy`.

## Pasos

1. [x] Q-19 (2026-12-24): cada tipo de vídeo tendrá su propia melodía; esta es la del taller, y puede ir ligada a su ambiente. Los demás tipos se piden aparte.
2. [x] Grabaciones de ambiente, de dominio público según sus fichas: olas de Malpica y gaviotas de noche (`motor/muestreado.md`, «El sonido de marca»). Descartadas: las del
   NPS (mono y con poca calidad) y BigSoundBank (no admite descargas por programa).
3. [x] Tres candidatas de la entrada en do mayor (`prototipo/marca.py`), montadas sobre la muestra: `~/.local/share/galivelop-audio/escuchas/marca/`. Mismo fondo en las tres.
   `entrada-1`, arpa, sube y se abre; `entrada-2`, piano, va y vuelve; `entrada-3`, arpa celta, baja y se posa. Falta revisar el código antes de fusionar a versión.
4. [x] Elegida por la persona el 2026-12-24 (Q-25): **`entrada-1`**, sin cambios y con su mar de Malpica (pidió el de `aporee_44997_51127` y lo retiró: no se cambia).
5. [x] El cierre sobre `entrada-1` (arpa y contrabajo; sol4, do5, si4, mi5), en do mayor, y su Escucha. Es el mismo motivo, más largo y resuelto en do. Mismas fuentes de mar y gaviota.
   - **6 s:** la ola baja en 0-0,8; de día, con gaviotas, hasta 2,6; apoyo hacia el 3,9; se apaga en 5,3-5,9.
   - **8 s:** sin ola al principio; apoyo en el 4,1; se apaga en 7,3-7,9. Se prueba sobre el final de `entera-es` y `entera-en` (`escuchas/presentacion/`).
   - **Hechos** `cierre-6` y `cierre-8` en `~/.local/share/galivelop-audio/escuchas/marca/cierre/` (`marca.py hacer cierre`): las cuatro notas de la entrada, más lentas, y re y do.
     Apoyo en 3,9 y 4,1. Van a -20,5 y -20 LUFS y no a los -18 de la entrada: a -18 las mismas notas sonaban más fuertes que en ella. Pico de -5,7 y -3,3 dBTP.
   - Prueba sobre los últimos 16 s de `entera-es` y `entera-en`: pico de -0,8 y -1,9 dBTP (sin el cierre, -1,5 y -1,9). Quien haga la mezcla final en español
     tiene que bajarla un poco si pide -1 dBTP.
   - Los tiempos ya son datos de cada forma (`FORMS`); el audio de `entrada-1` no ha cambiado (sha256 `cc900aaf…6a05`).
   - Aprobados por la persona, sin cambios (Q-26, 2026-12-24: «perfecto»).
6. [x] Entregada con `gvsd deliver` (`b155197`) y la ficha `encargos/P-afnkdj.entrega.json`, por la carpeta local como en Q-23; cerrada por el Origen el 2026-12-24.
7. [x] Revisados `marca.py` y `test_marca.py`: 4 hallazgos medios, arreglados sin cambiar el audio; los 7 leves, en `docs/records/pending.md`.

8. [x] Rehechos los dos cierres (la persona, 2026-12-28: `cierre-6` y `cierre-8` no armonizaban con como acaba la entrada y sonaban tropezados): la frase de la entrada a su
   mismo pulso (0,3 s), sin nada debajo y entrando más floja, y re y do más anchos; en el de 8 s el mi sigue en 3,1 s. «Más bajo» entendido como más flojo.
   En `escuchas/marca/cierre-2/`; los entregados, sin tocar. Aprobados por la persona el 2026-12-28 («todo bien»). Comprobador: los dos «vale». Avisado el Origen (`gvsd notify`).

## Mensaje del Origen (2026-12-24, 09:03 UTC)

La persona cambió y aprobó la imagen (`P-gh7ncq`). Duraciones iguales, 3,2 s y 6 s, y la muestra en la misma ruta.

- **Entrada:** mismas marcas.
- **Cierre** (sustituye a los tiempos del encargo): 0-0,8 igual; 0,8-2,6 de día, ya sin el nombre; 2,6-3,7 anochece; **el momento del cierre es hacia el 3,9** (2,9-4,3) y ahí se apoya el motivo;
  5,3-5,9 se apaga.
- **Tonalidad: do mayor**, la de `voz-4` de `P-h7jkhy`. Dicha al Origen por el hilo.

## Mensaje del Origen (2026-12-24, 10:24 UTC): el cierre de la presentación dura 8 s

Medido por ellos, contado desde que acaba la voz, igual en es y en: 1,2-2,7 anochece; **el momento del cierre es el 4,1**; 7,3-7,9 se apaga; acaba en 8,0. La entrada no cambia. Debajo sigue la música de
`P-h7jkhy`, cuyo acorde final (do mayor) entra a los 3,16 s de acabar la voz, en los dos idiomas.

**Contestado:** habrá dos cierres con el mismo motivo, el de 6 s (vídeos del taller, apoyo hacia el 3,9) y el de 8 s (presentación, apoyo en el 4,1), este probado sobre el final de `entera-es` y `entera-en`.
Motivo y ambiente en pistas separadas, solo si salen bien. **Primero, dos o tres candidatas de la entrada, sin esperar al cierre:** ellos las montan en el vídeo para que la persona elija de oído.
