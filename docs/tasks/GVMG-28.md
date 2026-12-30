# GVMG-28: el comprobador único del audio terminado

Segunda tarea del comprobador (0.2.0). Recibe el archivo terminado y su Encargo (`docs/tasks/GVMG-9.md`) y dice «vale» o qué falla y en qué segundo. Está
aparte del código que hace o toca el audio: no importa nada de los scripts que componen, y mide el archivo desde cero. Sale de D-15 y D-20.

## Qué se hace

```
python3 prototipo/comprobador.py <encargo> <pieza> <audio.wav> [--huella-audio <sha256>] [--huella-marcas <8 hex>]
        [--voz <archivo> [--voz-desde s] --con-voz <archivo>] [--video <mp4> --borrador <mp4> [--borrador-desde s]] [--huella-borrador <sha256>]
```

- `prototipo/comprobador.py`: la orden y lo que se mide en el audio solo. `prototipo/montaje.py`: la voz, la imagen y el borrador.
- Solo biblioteca estándar y `ffmpeg`: en esta máquina no hay numpy fuera de los contenedores, y tiene que correr en cada Entrega.
- Sale con 0 («vale», con la huella del audio y las medidas) o con 1 (todos los fallos, no solo el primero, cada uno con su sitio y su segundo).
- **Lo que no se ha podido mirar es un fallo, no un silencio:** `uso` bajo-voz sin `--voz` y `--con-voz`, o `huella_marcas` en el Encargo sin
  `--huella-marcas`, falla y dice qué falta por dar.

## Qué mira

`L` es el volumen integrado del archivo (LUFS). Los umbrales que se ajusten al medir las piezas aprobadas se corrigen aquí, con lo medido.
Los valores comunes de los umbrales que una familia puede cambiar (GVMG-10) viven ahora en `familias.COMUNES` (`prototipo/familias.py`).

| Medida | Falla si |
|---|---|
| Formato | No es WAV `pcm_s24le`, 48 kHz, estéreo |
| Duración | Se aparta de `segundos` más de `margen_s`; con 0, una sola muestra de más o de menos |
| Volumen | Fuera de `lufs` ± `tolerancia_lu`. Con `aceptado.lufs`, vale también lo que haya entre lo pedido y `valor`, con 0,3 LU de holgura |
| Volumen de piezas cortas | En una pieza de menos de 0,4 s sin `lufs` pedido no hay volumen integrado: se usa el tramo de 50 ms más fuerte (`nivel_50ms_dbfs`). Muda o casi muda, no pasa |
| Pico | Pico real por encima de `pico_dbtp`, con 0,05 dB de holgura; mira también el último tramo de menos de 0,1 s; dice el segundo del primero |
| Huecos | 0,5 s o más por debajo de L − 36, fuera de `silencios`, sin contar lo que hay por debajo de 20 Hz (se mide cada 10 ms: falla ya desde 0,49 s); en el tramo que se apaga en el último segundo antes de una `cola`, por debajo de L − 63. Con `final` cola, 1 s como mucho al final |
| Silencio `cero` | Alguna muestra distinta de 0, con 0,02 s de holgura en cada borde; o no queda ninguna que mirar |
| Silencio `cola` | Empieza algo dentro, el nivel resube más de 6 dB, o sus últimos 0,1 s pasan de L − 50 (con 0,02 s de holgura al final, salvo si acaba con el audio), o lo que suena se corta en seco antes de ella o dentro: el mismo límite que en `final`, sin mirar más atrás del silencio anterior. Se mira solo lo que cae dentro del audio; si no queda nada, falla |
| Marca `ataque` | No hay un ataque a `margen_s` o menos; dice dónde está el más cercano. No lo es lo que queda tapado ni un fundido de entrada de 0,4 s o más |
| Marca `cambio` | No hay ni un ataque, aunque sea leve, ni un cambio de nivel o de timbre a `margen_s` o menos: el punto donde más cambia tiene que caer dentro. Dentro de una `cola` no se recorta con ella. Lo tapado no cuenta, ni como ataque leve. Si ahí empieza un silencio, basta el silencio |
| Marca `sigue` | El nivel de los 3 s de después se aparta más de 1,5 dB del de los 3 s de antes |
| `final` | `cola`: los últimos 0,01 s pasan de L − 50, o los 0,1 s de antes de callar (de bajar de L − 50 para siempre) pasan de L − 20 y los 20 ms anteriores a los últimos 10 también: es un corte. `corte` y `bucle`: el final (y en `bucle`, el principio) no suena; en `bucle` no se mira el borde que cubre un silencio declarado. Un silencio que llega a `segundos` llega hasta el final del audio, aunque dure algo más |
| Distancia con la voz | Mientras se habla, la música no queda a `lu_bajo_la_voz` (o al `valor` aceptado), de 1 LU menos a 2 más; o se habla menos de 0,4 s, que no se puede medir |
| Desfase | La voz o la música de la mezcla se apartan más de 0,02 s de su sitio, falta un trozo de una de ellas o una frase va a otra ganancia, la mezcla lleva algo que no es ninguna de las dos o le faltan agudos que ellas tienen, o acaba más de 0,1 s antes o después que la música |
| Imagen | El vídeo entregado no lleva los fotogramas del borrador, a su hora y del derecho, o alguno no se descodifica; dice el primero distinto. Recodificado vale si no se nota; cambiar solo la etiqueta del rango, sin convertir los píxeles, no |
| Huellas | El audio no es el de `--huella-audio`, o las marcas vigentes no son las de `huella_marcas` |
| Borrador vigente | El borrador de ahora no es el de `--huella-borrador`, con el que se hizo la pieza |
| Demasiado aguda (GVMG-13) | **No falla, avisa:** más de 0,47 de la potencia por encima de 600 Hz, solo en `marca`, `clasica`, `tambores`, `camara`, `orquestal`, `comedia` y `terror` (lo medido, en `docs/tasks/GVMG-13.md`) |

Lo medido en las siete piezas aprobadas (2026-12-26), de donde salen los umbrales:

- **Ataque:** alguna banda (o el total) sube 9 dB o más de los 50 ms de antes a los 50 ms de después, sin contar lo que no llega a L − 45. El más flojo de los
  pedidos sube 10,1 dB (`moneda`, P-ghffwg). Leve, para `cambio`: 5 dB (el más flojo, 6,7 dB, `se_abre` en inglés). Un `cambio` vale también con 3 dB de
  nivel o 0,25 de reparto entre bandas, con 0,3 s a cada lado.
- **Fundido de entrada:** un ataque deja de crecer: ninguno de los cuatro tramos de 50 ms siguientes supera al primero en más de 5 dB (los pedidos, −1,1 o menos)
  o, si es blando, de los 0,2-0,3 s a los 0,3-0,4 s sube 0,4 dB como mucho. Blando solo hay uno, `cita` (P-ghffwg): crece hasta 16,7 dB y en su
  sitio da de −0,4 a −0,9; los fundidos lineales, de seno y de raíz de 0,5 s o más, 1,4 o más. **Siguen pasando** los de 0,1 a 0,25 s de cualquier forma, los de 0,3 s que no son
  lineales y alguno de raíz cuadrada de 0,4 s con ruido. Dentro de una `cola`, un fundido cuenta como algo que empieza.
- **Banda tapada:** la banda que sube no puede quedar más de 15 dB por debajo del total. En los pedidos, la que menos queda está a 6,9 dB (`apoyo` de
  `entrada-1`) y en los demás a 5,1 o menos; el pitido de prueba, a 30.
- **Cuánto distingue `ataque`:** movida a puntos cada 0,05 s de toda la pieza, la marca falla en el 75-76 % (P-h7jkhy, arpegio seguido), el 52-84 %
  (P-afnkdj) y el 73 % (P-ghffwg); movida ±0,5, 1 y 2 s, en 12 de 12, 12 de 17 y 64 de 69. En P-h7jkhy, el límite de lo tapado deja en 50 los 103
  ataques que contaban: los otros son notas suaves a 15-32 dB por debajo de lo que suena. Una marca `ataque` pedida en una nota así fallaría.
- **Sigue:** `no_sube` cambia 0,07 y 0,31 dB.
- **Huecos antes de una `cola`:** en la pausa de P-ghffwg, lo anterior lleva 0,86 s por debajo de L − 36 antes de los 58,8 s; por debajo de L − 60, 0,50 s; por
  debajo de L − 63, 0,43 s.
- **Huecos por canal:** no se miran; los mira GVMG-30. Con los mismos umbrales, P-ghffwg fallaría: su canal derecho lleva 0,55 s por debajo antes de los
  58,8 s (el izquierdo, 0,42 s; los dos juntos, 0,43 s). En las otras seis, 0,45 s como mucho.
- **Dentro de una `cola`:** las dos de P-ghffwg resuben 0,2 y 0 dB (en 0,1 s, sin contar lo que no llega a L − 45), y los 0,1 s de antes de callar están a
  L − 35,9 y L − 44,4.
- **`final` cola:** los últimos 0,1 s de `entrada-1` y `cierre-8` están a L − 30,8 y L − 45,8; sus últimos 0,01 s, a L − 74 o menos, como los de las demás.
  Los 0,1 s de antes de callar están de L − 27,9 (`entrada-1`) a L − 44,6; en un corte en seco, a unos L − 3.

Umbrales del montaje (`montaje.py`), medidos el 2026-12-26 sobre `entera-es` y `entera-en` de `P-h7jkhy`:

- Distancia: 15,1 LU en las dos, con 15 aceptado. Lo pedido es un valor para toda la pieza, no por frase: la voz y la música respiran por su cuenta. Con
  `aceptado`, vale de 1 LU menos que el menor de lo pedido y lo aceptado a 2 más que el mayor.
- Ganancia: lo que no puede cambiar. En trozos de 0,1 s, la de la voz y la de la música se apartan como mucho 3 dB de la de toda la pieza; en las reales,
  1,3 y 0,9. Fuera de la voz, y a menos de 0,3 s de una pausa, la música puede subir (en las reales, 9 dB al callar la voz), pero no bajar.
- Desfase: 0 s la voz y la música en las dos.
- Lo ajeno: lo que sobra, en dB respecto de la música (o de la voz menos 15 dB, si es más: ahí están los picos que recorta el limitador). Se miran la
  suma y la diferencia de los canales y, por su energía, lo que pasa de 4 kHz. Falla con más de:

  | Dura | Límite | `entera-es` | `entera-en` |
  |---|---|---|---|
  | Un trozo de 0,1 s | 0 | −7,1 | −3,6 |
  | Dos seguidos | −5 | −11,8 | −18,0 |
  | Mediana de cinco | −8 | −13,3 | −20,7 |

  Lo que se escapa, medido con pitidos de 2 en 2 dB sobre una mezcla sintética, respecto del nivel medio de la música: uno de 20 ms hasta 10 dB por
  encima (6 bajo la voz), uno de 0,1 s hasta 4 por encima, uno de 0,2 s hasta 2 por debajo y uno de 0,5 s hasta 8 por debajo; de 6 kHz y 0,5 s, hasta 6
  por debajo (2 bajo la voz).
- Agudos que faltan: por encima de 4 kHz, dos trozos seguidos de 0,1 s en que la mezcla queda más de 5 dB por debajo de lo que suman la voz y la
  música; solo se juzga donde eso pasa de 35 dB bajo la música. En las reales, 0,3 (`entera-es`) y 0,4 dB (`entera-en`); recodificadas a AAC de 128 y
  96 kb/s, 0,6 como mucho; con un paso bajo a 8 kHz, 8,4 y 10,2; remuestreadas a 8 kHz, 30,8 y 37,2.
- Imagen: un fotograma es distinto si su SSIM baja de 0,98 o algún trozo de 8x8 (a 480 de ancho) difiere en más de 16 niveles. Recodificado: SSIM 0,991
  el peor (0,995 en las dos entregadas) y 3 niveles; corrido un fotograma, hasta 0,45 y 202; el borrador del otro idioma, 204. Cada uno se ve a su hora con 0,75 fotogramas
  de margen: menos de uno, y más que los 21 ms de relleno del AAC. Se compara el tamaño con el que se ve, con el giro y la proporción de los metadatos; los dos se escalan a ese tamaño (480
  de ancho) y los trozos salen de su altura. Solo se da por intacta si además de los paquetes coincide la cabecera del códec, el formato y el color. Si
  un archivo es de rango completo y el otro no, y sin convertir se parecen más que convertidos, se ha cambiado la etiqueta y no los píxeles.
- Borrador vigente: la huella es exacta, sin umbral.

La ventana de una marca se recorta con los silencios como dice `GVMG-9.md`. Que haya un ataque no dice **qué** nota suena: en un arpegio seguido siempre
hay uno cerca. Eso lo saben los eventos de cada script y lo mirará GVMG-31.

La huella de las marcas la calcula el Origen con sus tiempos; aquí se compara la vigente, no se calcula.

Fuera: umbrales por familia (GVMG-10), clics, fase, mono y costura del bucle (GVMG-30), coherencia (GVMG-31) y obligar a pasarlo en cada Entrega (se hace al
cerrar la batería, GVMG-33).

## Pasos

1. [x] `comprobador.py`: el audio solo, con sus tests.
2. [x] `montaje.py`: voz, imagen y borrador, con sus tests.
3. [x] Unirlos en la orden y pasar las piezas entregadas: las siete, «vale» el 2026-12-26 con su huella; las dos de P-h7jkhy, también con voz, mezcla e imagen.

## Hecho cuando

- [x] Las siete piezas de los cuatro Encargos salen «vale» con sus archivos reales (repetido el 2026-12-26 con los arreglos de la revisión; en las dos de
  P-h7jkhy, la voz es el `voice.wav` del proyecto de vídeo: los borradores han cambiado desde la Entrega, con la misma imagen y otro sonido).
- [x] Cada fila de la tabla tiene un audio o vídeo sintético que la rompe y un test que comprueba el motivo y el segundo. Salvo el segundo en formato,
  duración, volumen y huellas, que hoy no lo dicen (apuntado en `docs/records/pending.md`).
- [x] Revisado: por ramas y en conjunto; de esta última, 11 hallazgos arreglados y 2 leves apuntados como pendientes.
- [x] En `version/0.2.0` con el CI en verde (PR #9, 2026-12-26).
