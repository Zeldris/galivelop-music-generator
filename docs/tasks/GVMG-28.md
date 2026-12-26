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

| Medida | Falla si |
|---|---|
| Formato | No es WAV `pcm_s24le`, 48 kHz, estéreo |
| Duración | Se aparta de `segundos` más de `margen_s`; con 0, una sola muestra de más o de menos |
| Volumen | Fuera de `lufs` ± `tolerancia_lu`. Con `aceptado.lufs`, vale también lo que haya entre lo pedido y `valor`, con 0,3 LU de holgura |
| Pico | Pico real por encima de `pico_dbtp`; dice el segundo del primero |
| Huecos | 0,5 s o más por debajo de L − 36, fuera de `silencios`. Con `final` cola, 1 s como mucho al final |
| Silencio `cero` | Alguna muestra distinta de 0, con 0,02 s de holgura en cada borde |
| Silencio `cola` | Empieza algo dentro, o sus últimos 0,1 s pasan de L − 50 |
| Marca `ataque` | No hay un ataque a `margen_s` o menos; dice dónde está el más cercano |
| Marca `cambio` | No hay ni un ataque, aunque sea leve, ni un cambio de nivel o de timbre a `margen_s` o menos. Si ahí empieza un silencio, basta el silencio |
| Marca `sigue` | El nivel de los 3 s de después se aparta más de 1,5 dB del de los 3 s de antes |
| `final` | `cola`: los últimos 0,1 s pasan de L − 50. `corte` y `bucle`: el final (y en `bucle`, el principio) no suena |
| Distancia con la voz | Mientras se habla, la música no queda a `lu_bajo_la_voz` (o al `valor` aceptado), de 1 LU menos a 2 más; o se habla menos de 0,4 s, que no se puede medir |
| Desfase | La voz o la música de la mezcla se apartan más de 0,02 s de su sitio, falta un trozo de una de ellas o una frase va a otra ganancia, la mezcla lleva algo que no es ninguna de las dos, o acaba más de 0,1 s antes o después que la música |
| Imagen | El vídeo entregado no lleva los fotogramas del borrador, a su hora y del derecho, o alguno no se descodifica; dice el primero distinto. Recodificado vale si no se nota |
| Huellas | El audio no es el de `--huella-audio`, o las marcas vigentes no son las de `huella_marcas` |
| Borrador vigente | El borrador de ahora no es el de `--huella-borrador`, con el que se hizo la pieza |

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
- Imagen: un fotograma es distinto si su SSIM baja de 0,98 o algún trozo de 8x8 (a 480 de ancho) difiere en más de 16 niveles. Recodificado: SSIM 0,991
  el peor (0,995 en las dos entregadas) y 3 niveles; corrido un fotograma, hasta 0,45 y 202; el borrador del otro idioma, 204. Cada uno se ve a su hora con 0,75 fotogramas
  de margen: menos de uno, y más que los 21 ms de relleno del AAC. Se compara el tamaño con el que se ve, con el giro y la proporción de los metadatos.
- Borrador vigente: la huella es exacta, sin umbral.

La ventana de una marca se recorta con los silencios como dice `GVMG-9.md`. Que haya un ataque no dice **qué** nota suena: en un arpegio seguido siempre
hay uno cerca. Eso lo saben los eventos de cada script y lo mirará GVMG-31.

La huella de las marcas la calcula el Origen con sus tiempos; aquí se compara la vigente, no se calcula.

Fuera: umbrales por familia (GVMG-10), clics, fase, mono y costura del bucle (GVMG-30), coherencia (GVMG-31) y obligar a pasarlo en cada Entrega (se hace al
cerrar la batería, GVMG-33).

## Pasos

1. [ ] `comprobador.py`: el audio solo, con sus tests.
2. [ ] `montaje.py`: voz, imagen y borrador, con sus tests.
3. [ ] Unirlos en la orden y pasar las piezas entregadas.

## Hecho cuando

- [ ] Las siete piezas de los cuatro Encargos salen «vale» con sus archivos reales.
- [ ] Cada fila de la tabla tiene un audio o vídeo sintético que la rompe y un test que comprueba el motivo y el segundo.
- [ ] Revisado.
- [ ] En `version/0.2.0` con el CI en verde.
