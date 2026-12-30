# GVMG-13: cada rechazo, con su causa y, si se puede medir, con su comprobación

Decidido por la persona en Q-87 (los rechazos nuevos llevan sus causas) y Q-88 (una comprobación nacida de un rechazo avisa; solo bloquea si deja pasar todo lo
aprobado y falla lo rechazado).

## 1. Las causas de un rechazo (`prototipo/direccion.py`)

- Una entrada `rechazada` nueva lleva `causas`, una lista no vacía. Cada causa es `{"que": "…"}` más **una** de estas dos:
  - `"comprobacion": "<módulo>.<función>"`: la comprobación que lo cubre, una función de primer nivel de `prototipo/<módulo>.py`. Se mira al apuntarla, sin
    importar el módulo; si no existe, no se apunta.
  - `"sin_medir": "…"`: por qué no se puede medir. También vale para una descartada sin fallo («se eligió otra»).
- Órdenes: `--causa-medida "<qué falló>" <módulo.función>` y `--causa-sin-medir "<qué falló>" "<por qué no se mide>"`, repetibles y combinables, en `escucha`.
- `causas` solo va en una `rechazada`; en otro veredicto es un fallo.
- `append_listening` las exige. `read_log` no, porque el Registro solo crece y los 16 rechazos anteriores se quedan como están; si están, valida su forma.
- `consultar` las enseña y `--texto` busca en ellas.
- Un test sobre el Registro real: los rechazos sin `causas` son esos 16, y cada `comprobacion` citada existe.

## 2. La comprobación nueva: demasiado aguda (`prototipo/comprobador.py`)

De los rechazos que hay, uno se puede medir y no tenía comprobación: «creo que todas estan demasiado agudas» (A-1 a A-3 de `P-b9n7r3`).

Parte de la potencia que hay por encima de 600 Hz, medida el 2026-12-30 en todo el archivo (`Levels.mean`: la suma de las bandas desde 600 Hz entre el total):

| Audios | Parte por encima de 600 Hz |
|---|---|
| Rechazadas por agudas: A-1, A-2, A-3 | 0,514, 0,524 y 0,518 |
| Marca aprobada: `faro-5`, `entrada-1`, `cierre-6`, `cierre-8` | 0,424, 0,415, 0,406 y 0,399 |
| Orquestal entregada: `2-piano-musica`, `viento-2` | 0,328 y 0,365 |
| Las demás músicas aprobadas (cámara, clásica, tambores, comedia, terror) | 0,022 a 0,266 |
| No son música: `ambiente-viento`, `plumas` | 0,562 y 1,012 |

- **Avisa por encima de 0,47**, la mitad del hueco entre 0,424 y 0,514. Solo en las familias con música aprobada y medida: `marca`, `clasica`, `tambores`, `camara`, `orquestal`,
  `comedia` y `terror`. Un viento o unas plumas son agudos porque tienen que serlo, y de las demás familias no hay nada medido.
- **No bloquea**, aunque hoy separe todo: las tres rechazadas son la misma base con los mismos instrumentos, y no basta para tirar música sola.
- Sale en el comprobador como `aviso: aguda: …`, con la parte medida, el tope y de dónde sale, sin cambiar el veredicto ni el código de salida. La medida va en `medidas` (`agudos`)
  en esas familias.

## Lo que no se puede medir hoy

- «los agudos chirrian y los graves vibran» (ACE-Step): sus bandas se solapan con lo aprobado (`docs/tasks/GVMG-10.md`).
- «muy lentas, lúgubres» (`eco`): ni el timbre ni los ataques por segundo las separan de lo aprobado.
- «suena a niño que está aprendiendo»: los avisos sobre las notas de `direccion.py` cubren el ritmo plano, los compases iguales y las voces dobladas; lo demás es criterio.

## Hecho cuando

1. [x] Un rechazo sin causas, con una causa a medias o con una comprobación que no existe no se apunta, y el mensaje dice por qué.
2. [x] El Registro actual se lee igual, y un test falla si se le añade a mano un rechazo sin causas.
3. [ ] Con los audios reales, A-1, A-2 y A-3 dan el aviso y ninguna pieza entregada lo da.
4. [x] `docs/ddd.md` y la tabla de `docs/tasks/GVMG-28.md` lo cuentan.
5. [ ] Revisado y con el check en verde.
