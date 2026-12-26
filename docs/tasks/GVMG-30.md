# GVMG-30: defectos de sonido

Cuarta tarea del comprobador (0.2.0). Lo que está roto en la onda aunque el Encargo se cumpla: clics, recortes, microcortes, bordes, fase, graves en mono,
un canal mudo y la costura del bucle. Bloquea, igual para todas las familias. No abre ninguna decisión de la persona.

## Qué se hace

- `prototipo/defectos.py`: `defect_problems(path, piece, raw, levels) -> (fallos, medidas)`. Lo llama `audio_problems` de `prototipo/comprobador.py`, al final;
  las medidas salen en `defectos`. Solo biblioteca estándar y `ffmpeg`; no importa nada de lo que compone.
- El comprobador no pasa a tardar más de 10 s más en la pieza más larga (77 s): lo que va muestra a muestra lo hace `ffmpeg` o una función en C.
- Cada fallo dice el segundo del primero, el canal si es de uno solo y, si hay varios, cuántos.
- Sirve igual para la mezcla con la voz: con `--con-voz`, se le pasan clics, recortes, microcortes, fase y canal mudo (sitio `la mezcla`,
  medidas en `defectos_mezcla`). Se lee a la mitad de volumen: los picos con que el AAC pasa de 0 dBFS no son un recorte.

## Qué mira

`T` es el nivel medio de todo el audio (los dos canales). Los umbrales viven aquí y en las constantes de `defectos.py`.

| Medida | Falla si | En las 10 aprobadas |
|---|---|---|
| Clic | La tercera diferencia de un canal, en un trozo de 8 muestras, pasa en 32 dB o más de la mayor de los 2 ms de cada lado (sin contar los trozos pegados), y de T − 60 | 28,8 el peor (`taller-1-piano`) |
| Recorte | 5 o más muestras seguidas iguales (±2 del bit 24) por encima de la mitad del pico de su canal | 2 |
| Microcorte | 48 o más muestras seguidas iguales (1 ms), con sonido por encima de T − 30 en los 2 ms de antes y en los de después. Un silencio `cero` declarado no cuenta | 19 (`marcha-B2`, 22,1 s) |
| Borde | La primera muestra pasa de T − 20 o, salvo en `bucle`, la última: empieza o acaba con un chasquido. En `corte` basta un fundido de unos ms | −34,5 la primera; 0 la última |
| Fase | Al sumar a mono se pierden más de 2,5 dB en todo el audio, o más de 6 en 1 s (solo donde suena por encima de T − 20) | 1,0 y 3,0 |
| Graves | Lo mismo por debajo de 120 Hz: más de 1 dB en todo, o más de 3 en 1 s (solo donde esos graves suenan por encima de T − 20) | 0,2 y 1,3 |
| Canal mudo | 0,2 s o más con un canal por debajo de T − 36 y el otro por encima de T − 25 | nunca |
| Costura (solo `bucle`) | Con el final pegado al principio: hay un clic a 5 ms o menos de la unión; alguna banda que se oye cae 12 dB o más de los 50 ms de antes a los de después; o los 0,1 s de la unión quedan 20 dB o más por debajo de lo que suena de 0,3 a 1 s a cada lado. No se mira si un silencio declarado cubre un borde | no hay ningún bucle aprobado |

## Lo medido (2026-12-26)

Sobre las diez piezas de `familias.json`, y de contraste una toma de ACE-Step rechazada, `P-ghffwg-muestra-A-1`.

- **Recortes:** la toma rechazada tiene 10 muestras planas; recortando a propósito 0,5 dB las aprobadas dan de 4 a 19, y con 1 dB, de 5 a 24. **Se escapa** un recorte
  de 0,5 dB en `entrada-1` (4).
- **Clics:** en un empalme a pelo de 10 ms, la mediana está en 34-49 dB en siete piezas y en 22-28 en las tres de `marca`, que tienen más agudos. **Se escapan** más o
  menos la mitad de los de `marca` y los que quedan muy por debajo de la música. No se baja el umbral común: las notas de piano llegan a 28,8.
- **Costura:** cortando un trozo al azar, la caída pasa de 12 dB del 3 % al 55 % de las veces según la pieza; lo demás lo tiene que ver el clic, o nada. En la
  música las caídas de 12 a 16 dB existen (`taller-1-piano`, `A-5`) y los bajones de más de 20 también, pero no justo en la unión. Son provisionales hasta que
  la persona apruebe un bucle (GVMG-53): **la Escucha de tres vueltas seguidas manda**.
- **Con `defectos.py`** (2026-12-26) salen los mismos números, salvo los graves en 1 s: 1,1 como mucho, porque el corte es un filtro de `ffmpeg`.
- **Tonos puros muy bajos:** un seno de 30 Hz por debajo de unos −40 dBFS repite muestras en la cresta y puede dar recorte; en música no se ha visto.
- **La mezcla:** en las dos entregadas de P-h7jkhy (AAC), clic 20,2 y 22,6 dB, 2 muestras planas, 3 quietas, 0 dB en mono (1,3 el peor segundo) y ningún canal
  mudo; mirarlas cuesta unos 6 s más. Lo que ya falla por otra cosa puede salir dos veces: un canal apagado es ajeno, pierde en mono y es un canal mudo.
- **Canal mudo:** cierra lo que GVMG-28 dejó aquí («huecos por canal»). El canal derecho de P-ghffwg antes de los 58,8 s no falla: el otro también se está apagando.

Fuera: el sonido del `--video` y la música dejada en mono dentro de la mezcla (son del montaje; siguen en `docs/records/pending.md`), y la aspereza o los agudos
que chirrían, que GVMG-10 vio que no se separan de lo aprobado.

## Pasos

1. [x] `defectos.py` con clics, recortes, microcortes, bordes, fase, graves y canal mudo; unido al comprobador, con sus tests.
2. [x] La costura del bucle, con sus tests.
3. [x] La mezcla con la voz, con sus tests.
4. [x] Las siete piezas entregadas, otra vez «vale» con las mismas medidas de antes; y las otras tres aprobadas, sin defectos (2026-12-26; las dos de
   P-h7jkhy, también con voz, mezcla e imagen).

## Hecho cuando

- [x] Cada fila de la tabla tiene un audio sintético que la rompe, con el motivo y el segundo, y uno sano parecido que pasa.
- [x] Las diez aprobadas pasan los defectos con sus archivos reales, y `P-ghffwg-muestra-A-1` falla por recorte.
- [x] Un bucle sintético con fundido cruzado pasa; cortado a pelo, no.
- [ ] Revisado, y en `version/0.2.0` con el CI en verde.
