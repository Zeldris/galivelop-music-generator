# GVMG-10: umbrales por familia, y la Puntuación aparte

Tercera tarea del comprobador (0.2.0). Separa lo que **bloquea** (un fallo objetivo, con umbrales que una familia puede cambiar) de lo que **solo ordena**
(cuánto se parece el timbre a lo que la persona ya aprobó). Sale de D-20 y Q-44; no abre ninguna decisión nueva de la persona.

## Qué se hace

- `prototipo/familias.json`: por familia, sus `umbrales` propios y las piezas `aprobadas` con su timbre medido. `prototipo/familias.py` lo lee y lo valida.
- `prototipo/comprobador.py` toma los umbrales de la familia del Encargo en lugar de los suyos, y dice si esa familia está calibrada.
- `prototipo/puntuacion.py`: ordena varias candidatas del mismo Encargo. No la llama el comprobador, ni ella dice «vale» ni «FALLA».

### Lo que bloquea

- Una familia solo puede cambiar lo que depende del tipo de música:

  | Umbral | Común | Qué es |
  |---|---|---|
  | `hueco_s` | 0,5 | desde cuánto dura un hueco |
  | `hueco_db` | 36 | cuánto por debajo del volumen deja de oírse algo |
  | `ataque_db` | 9 | cuánto sube un ataque |
  | `leve_db` | 5 | cuánto sube uno leve, para `cambio` |
  | `cambio_db` | 3 | cuánto cambia el nivel, para `cambio` |
  | `sigue_db` | 1,5 | cuánto puede moverse el nivel en `sigue` |

- Lo demás (formato, duración, volumen, pico, bordes, colas, cortes, huellas, montaje) es igual para todas y no se puede poner en `umbrales`: es un fallo.
- Cada umbral propio es `{"valor": n, "fuente": "…"}`: la `fuente` dice en qué pieza aprobada se midió. Sin ella, o en una familia sin `aprobadas`, es un fallo:
  un umbral no se afloja a ojo para que algo pase.
- Hoy **ninguna familia lleva umbrales propios**: los comunes se midieron en `marca`, `tambores`, `clasica` y `camara`, y sus siete piezas pasan. Las otras
  usan los comunes y el comprobador lo dice con una línea, `aviso: la familia … no está calibrada: umbrales comunes`, sin cambiar el veredicto. Cada familia
  escribe los suyos al cerrar su Receta (`docs/roadmap.md`, paso 4).

### Lo que solo ordena

```
python3 prototipo/puntuacion.py ordenar <encargo> <pieza> <audio.wav>...
python3 prototipo/puntuacion.py medir <audio>...          el timbre, para apuntarlo en familias.json
```

- **Timbre:** el nivel de cada banda de `BANDS` respecto del total, en dB; lo que baja de −40 cuenta como −40.
- **Distancia:** la media cuadrática de las diferencias por banda con la pieza aprobada **más cercana** de su familia. Con menos de dos aprobadas en la
  familia, se compara con las de todas y lo dice.
- `ordenar` pasa antes lo que bloquea del audio solo (`audio_problems`). Lo que falla no se ordena: sale aparte, con «no pasa las Medidas».
- Escribe, por candidata: puesto, distancia, la aprobada más cercana y la banda que más se aparta y hacia dónde. Y siempre la línea que recuerda que ordena por
  parecido y que elige la persona.
- Sale con 0 si ha podido ordenar, aunque ninguna pase las Medidas; con 1, solo si no ha podido mirar (Encargo que no vale, archivo que no se lee).

## Lo medido (2026-12-26)

Nivel de cada banda respecto del total, en dB, de 36 audios de `escuchas` y `trabajo`. De ahí sale que el timbre no bloquea:

| Audios | 40-150 | 600-1200 | 1200-2400 | 2400-4800 |
|---|---|---|---|---|
| Aprobados o elegidos | −13,6 a −3,0 | −12,0 a −5,6 | −17,2 a −9,7 | −24,9 a −12,9 |
| ACE-Step, «los agudos chirrían y los graves vibran» (P-ghffwg) | −5,0 a −1,2 | −26,4 a −9,0 | −38,4 a −11,1 | −50,5 a −16,7 |
| Bases A-1 a A-3, «demasiado agudas» | −8,9 a −8,5 | −4,9 a −4,1 | −9,3 a −8,3 | −17,8 a −14,2 |
| `eco`, «lentas, lúgubres» | −5,2 a −4,1 | −11,4 a −10,4 | −17,1 a −14,8 | −24,7 a −21,8 |
| C3, la referencia que gusta | −2,2 | −13,2 | −19,7 | −24,7 |

- Los graves de lo rechazado se solapan con los de lo aprobado, y la C3 está entre lo rechazado: un tope de graves tiraría música buena.
- Las 12 tomas de ACE-Step son las del Motor, antes de masterizar; la persona oyó cuatro, ya masterizadas.
- Dentro de `camara` sí ordena: sin contarse a sí misma, la A-5 elegida queda a 1,0 dB de `taller-1-piano`; las tres descartadas por agudas, a 3,9, 4,0 y 6,4.
- **No ve por qué se rechazaron las `eco`:** su timbre es el de lo aprobado. Tampoco el número de ataques por segundo las separa (0,6 a 1,6; lo aprobado, 0,4 a 1,6).

Fuera: medir sonidos de menos de 0,4 s, que hoy fallan siempre por volumen (GVMG-56); defectos (GVMG-30); tempo y repetición (GVMG-31); calibrar un juez con
las Escuchas (GVMG-37).

## Pasos

1. [x] `familias.json`, `familias.py` y el comprobador con los umbrales de la familia, con sus tests.
2. [x] `puntuacion.py`, con sus tests.
3. [x] Las siete piezas entregadas, otra vez «vale» con las mismas medidas; y el orden de las candidatas reales de `camara`.

## Hecho cuando

- [x] Las siete piezas de los cuatro Encargos salen «vale» con sus archivos reales y las mismas medidas que antes.
- [x] Un umbral propio cambia el veredicto de un audio sintético en su familia y no en otra; uno sin `fuente`, desconocido o en una familia sin aprobadas, falla
  diciendo por qué.
- [x] Ninguna Puntuación cambia el veredicto ni la salida del comprobador: no se importa desde él, y un test lo mira.
- [x] Sin la A-5 entre las aprobadas, la A-5 queda por delante de A-1, A-2 y A-3.
- [x] Revisado, y en `version/0.2.0` con el CI en verde (PR #10, 2026-12-26).
