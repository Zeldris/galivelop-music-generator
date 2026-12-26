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
| Distancia con la voz | Mientras se habla, la música no queda a `lu_bajo_la_voz` (o al `valor` aceptado), de 1 LU menos a 2 más |
| Desfase | La voz o la música de la mezcla se apartan más de 0,02 s de su sitio, o la mezcla lleva algo que no es ninguna de las dos |
| Imagen | El vídeo entregado no lleva los fotogramas del borrador; dice el primero distinto. Recodificado vale si no se nota |
| Huellas | El audio no es el de `--huella-audio`, o las marcas vigentes no son las de `huella_marcas` |
| Borrador vigente | El borrador de ahora no es el de `--huella-borrador`, con el que se hizo la pieza |

Umbrales del montaje (`montaje.py`), medidos el 2026-12-26 sobre `entera-es` y `entera-en` de `P-h7jkhy`:

- Distancia: 15,06 y 15,07 LU con 15 aceptado. Con `aceptado`, vale de 1 LU menos que el menor de lo pedido y lo aceptado a 2 más que el mayor.
- Desfase: 0 s la voz y la música en las dos. Lo ajeno falla si, en ventanas de 0,5 s, lo que sobra pasa de −8 dB respecto de la música (mediana de trozos
  de 0,1 s, para que no cuente un pico recortado por el limitador); el peor de las piezas, −16,7 y −24,7 dB.
- Imagen: un fotograma es distinto si su SSIM baja de 0,98 o algún trozo de 8x8 (a 480 de ancho) difiere en más de 16 niveles. Recodificado: SSIM 0,991
  el peor y 3 niveles; corrido un fotograma, hasta 0,45 y 202; el borrador del otro idioma, 204.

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
