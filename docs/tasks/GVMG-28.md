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
| Pico | Pico real por encima de `pico_dbtp`, con 0,05 dB de holgura; mira también el último tramo de menos de 0,1 s; dice el segundo del primero |
| Huecos | 0,5 s o más por debajo de L − 36, fuera de `silencios`, sin contar lo que hay por debajo de 20 Hz (se mide cada 10 ms: falla ya desde 0,49 s); en el tramo que se apaga en el último segundo antes de una `cola`, por debajo de L − 63. Con `final` cola, 1 s como mucho al final |
| Silencio `cero` | Alguna muestra distinta de 0, con 0,02 s de holgura en cada borde; o no queda ninguna que mirar |
| Silencio `cola` | Empieza algo dentro, el nivel resube más de 6 dB, o sus últimos 0,1 s pasan de L − 50 (con 0,02 s de holgura al final, salvo si acaba con el audio). Se mira solo lo que cae dentro del audio; si no queda nada, falla |
| Marca `ataque` | No hay un ataque a `margen_s` o menos; dice dónde está el más cercano. No lo es lo que queda tapado ni un fundido de entrada de 0,4 s o más |
| Marca `cambio` | No hay ni un ataque, aunque sea leve, ni un cambio de nivel o de timbre a `margen_s` o menos: el punto donde más cambia tiene que caer dentro. Dentro de una `cola` no se recorta con ella. Si ahí empieza un silencio, basta el silencio |
| Marca `sigue` | El nivel de los 3 s de después se aparta más de 1,5 dB del de los 3 s de antes |
| `final` | `cola`: los últimos 0,01 s pasan de L − 50, o los 0,1 s de antes de callar (de bajar de L − 50 para siempre) pasan de L − 20: es un corte. `corte` y `bucle`: el final (y en `bucle`, el principio) no suena; en `bucle` no se mira el borde que cubre un silencio declarado |
| Distancia con la voz | Mientras se habla, la música no queda a `lu_bajo_la_voz` (o al `valor` aceptado), de 1 LU menos a 2 más |
| Desfase | La voz o la música de la mezcla se apartan más de 0,02 s de su sitio, o la mezcla lleva algo que no es ninguna de las dos |
| Imagen | El vídeo entregado no lleva los fotogramas del borrador; dice el primero distinto. Recodificado vale si no se nota |
| Huellas | El audio no es el de `--huella-audio`, o las marcas vigentes no son las de `huella_marcas` |
| Borrador vigente | El borrador de ahora no es el de `--huella-borrador`, con el que se hizo la pieza |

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
- **Dentro de una `cola`:** las dos de P-ghffwg resuben 0,2 y 0 dB (en 0,1 s, sin contar lo que no llega a L − 45).
- **`final` cola:** los últimos 0,1 s de `entrada-1` y `cierre-8` están a L − 30,8 y L − 45,8; sus últimos 0,01 s, a L − 74 o menos, como los de las demás.
  Los 0,1 s de antes de callar están de L − 27,9 (`entrada-1`) a L − 44,6; en un corte en seco, a unos L − 3.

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
