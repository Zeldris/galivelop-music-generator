# GVMG-17 y GVMG-18: GVMusic, escuchar y decidir

Primera pantalla de `gvmg` (`docs/plans/app.md`, «Orden propuesto», punto 1). La usa una persona sin conocimientos técnicos que hoy abre vídeos sueltos en carpetas.

## Qué hace

```
python3 prototipo/gvmusic.py [--puerto N] [--carpeta <raíz de escuchas>]
python3 prototipo/gvmusic.py listar [--json] [--carpeta <raíz>]
python3 prototipo/gvmusic.py decidir <id> --quien persona|agente (--elegir <versión> | --ninguna | --cambio --version <versión> --segundo <s>) [--palabras "…"]
python3 prototipo/gvmusic.py deshacer <id> --quien persona|agente [--carpeta <raíz>]
```

- Sin orden, sirve la página en `127.0.0.1` (puerto 8787; con `--puerto 0`, uno libre) e imprime la dirección. Sin `--carpeta`, la raíz es `~/.local/share/galivelop-audio/escuchas`.
- Solo biblioteca estándar, sin nada de internet. La lógica está en funciones (`listings`, `decide`, `undo`) que llaman la página y las órdenes.
- Lista de Escuchas por decidir y decididas; las versiones sobre su imagen, a igual volumen (se baja la más fuerte, nunca se sube; sin las dos medidas no se toca y se avisa),
  cambio de una a otra en el mismo segundo y decisión: una, ninguna o un cambio en un segundo. Textos en `prototipo/gvmusic_textos.json`, español por defecto e inglés.
- Teclado: tabulador, 1 y 2, barra espaciadora y flechas. Tras un clic de ratón el foco no se queda en el botón. Una tecla mantenida no repite la acción de un botón.
- Un cambio apunta la versión y el segundo del momento en que se pulsa «Quiero pedir un cambio» o «Usar el momento que suena»; se ven escritos en el formulario.
- Lo escrito se conserva al cambiar de opción, de idioma o volver a la lista (no al recargar la página). Si las versiones cambian, la página trae las nuevas y no deja
  guardar hasta haber puesto a sonar cada una.
- Si una versión dura menos, al cambiar pasado su final se recuerda el sitio y se vuelve a él.
- «Deshacer», junto a la decisión guardada (también al abrir una Escucha ya decidida), sin ventana de confirmación. El formulario recupera la opción, las palabras y el
  segundo de lo deshecho; si la persona tenía sin guardar palabras, o un segundo o una versión de un cambio puestos a mano, se queda eso (lo que restauró la página deja
  paso a lo siguiente deshecho). Lo que faltaba por oír de las versiones nuevas sigue faltando. El foco no pasa a otro «Deshacer» ni a «Guardar». Si otra ventana decidió después o las versiones cambiaron, no se deshace nada y se
  enseña cómo está.
- Mando (Gamepad API, mapeo `standard`): cruceta izquierda y derecha, 5 s atrás y adelante; arriba y abajo, mover el foco entre los controles visibles; A, pulsar el
  botón enfocado; B, volver a la lista; X, sonar o parar; LB y RB, versión 1 y 2. Y no hace nada. Con un mando conectado se ve una línea con los botones.

## Formato

Una Escucha es una carpeta, a cualquier profundidad bajo la raíz, con `escucha.json`; su id es la ruta relativa.

```json
{
 "formato": 1,
 "titulo": "…",
 "pregunta": "en lenguaje sencillo",
 "encargo": "P-…",
 "tarea": "…",
 "versiones": [{"id": "…", "nombre": "para la persona", "archivo": "relativo.mp4", "sonoridad_lufs": -23.9}]
}
```

`encargo`, `tarea` y `sonoridad_lufs` son opcionales. Una o dos versiones. `archivo`: relativo, sin `..`, vídeo o audio, y sin salir de la raíz.

`decisiones.jsonl`, en la misma carpeta, de solo añadir y fuera de git: `formato`, `fecha` (con hora y zona), `quien` (`persona` o `agente`), `via` (`pantalla` u `orden`),
`decision` (`elegida`, `ninguna`, `cambio` o `deshecha`), `version`, `palabras` (textuales), `segundo` y `revision` (huella del título, la pregunta y los audios oídos).
Una línea `deshecha` lleva solo `formato`, `fecha`, `quien`, `via`, `decision` y `revision`.
Se lee y se escribe con `flock`; una línea se añade entera o no se añade (disco lleno).

## Reglas

- Solo cuenta la última decisión con `quien: persona` (D-20, D-21). La de un agente se ve como propuesta.
- Deshacer añade una línea y no borra nada. Anula la decisión en vigor del mismo `quien`, y solo si es sobre la revisión actual; queda en vigor la anterior suya de esa revisión y,
  si no la hay, la Escucha vuelve a pendiente (aunque haya decisiones sobre otras versiones). Nadie deshace lo del otro. Sin nada que deshacer se rechaza
  (`nada_que_deshacer`) sin escribir. La página dice qué línea cree estar deshaciendo (`numero`, desde 0); si ya no es la última, `ya_no_es`. La comprobación y la
  escritura van bajo el mismo `flock`. La orden no pide `numero`: deshace la última.
- `POST /api/deshacer` (`id`, `revision`, `numero`) tiene las mismas defensas que `/api/decidir`.
- Mando: una pulsación cuenta una vez; lo que ya estaba pulsado al cambiar de pantalla, volver a la página o conectarse un mando no hace nada hasta soltarlo; sin
  página visible y con foco no se atiende; varios mandos cuentan como uno; la tecla que Steam Input mande a la vez que el botón no cuenta dos veces (200 ms), llegue antes o
  después.
  Ningún botón guarda por sí solo: solo A sobre el botón de guardar enfocado.
- Una Escucha con un valor que no se puede leer o enviar sale como error ella sola; las demás se ven.
- Si cambian los archivos o la pregunta, la Escucha vuelve a pendiente; lo apuntado se queda.
- Escribir pide `Host` propio, `Origin` propio y JSON de 16 KB como mucho; leer, `Host` propio. Solo se sirven los archivos que cita un `escucha.json`.
- **Límite:** `quien` no se puede comprobar. Un programa de este equipo puede escribir `--quien persona`, llamar a la página o editar el archivo. Quien lleve una decisión al
  Registro de Escuchas mira `via` y la confirma.

## Hecho

- [x] Servidor, órdenes, página en dos idiomas y tests (`prototipo/test_gvmusic.py`).
- [x] Mirada en Chromium sin ventana a 1280×800 con dos vídeos reales: lista, escucha, cambio, guardado, corrección e inglés.
- [x] Arreglados los ocho hallazgos medios de la revisión (2027-01-01) y el de la lectura a medias; tests en Python y `switchPlan` con `node`; lo de la página, en Chromium
  sin ventana (antes y después). Los leves, en `docs/records/pending.md`.
- [x] Primera decisión real de la persona, desde la pantalla (2027-01-01): el eco 2 de la apertura de Tarkor.

- [x] «Deshacer» y mando (2027-01-01): 19 tests nuevos, que fallan contra el código anterior. En Chromium sin ventana, sobre una carpeta temporal: decidir, deshacer,
  volver a decidir, abrir ya decidida, y los botones con un mando simulado (`navigator.getGamepads` sustituido), no con uno de verdad.

## El mando de la app hermana

Leído en `galivelop-voice-generator`, `gvoice/ui/js/components/shortcuts.js` (2027-01-01). El reparto común está pedido en `P-e2sdy4`, sin respuesta.

| Botón | gvoice | GVMusic |
|---|---|---|
| A | reproducir o pausar | pulsar lo que tiene el foco |
| B | pausar | volver a la lista |
| X | elegir la toma | sonar o parar |
| Y | deshacer la elección | nada (se deshace con A sobre «Deshacer») |
| LB, RB | cambiar A↔B | versión 1, versión 2 |
| Cruceta | toma anterior o siguiente, las cuatro | 5 s atrás o adelante; foco arriba o abajo |

Además gvoice sondea cada 100 ms (aquí 50), atiende solo el primer mando conectado y sin mirar `mapping` ni si la página está visible, y un botón ya pulsado al
empezar a sondear o tras reconectar cuenta como pulsación. Las dos descartan la acción que llega por tecla y por mando en menos de 200 ms.

## Falta

- La prueba de la persona en la Deck (sonido, mando de verdad o táctil) y en Firefox. Con el mando hay que mirar: que el navegador lo enseñe con mapeo `standard` (la
  primera pulsación con la que aparece no cuenta), que deje sonar sin haber tocado antes la pantalla (si no, sale el aviso `toca_primero`) y que Steam Input no
  duplique botones.
- Que `direccion.py escucha` reciba lo decidido. Propuesta: una orden que lea las decisiones de `persona` por `pantalla` y apunte en `docs/records/escuchas.jsonl` con `palabras`.
  Falta decidir: de `elegida`, la otra versión no se apunta como rechazada sin palabras ni causas; `ninguna` y `cambio` piden `causas`, que las pone quien lo lleva;
  `muestra` o `pieza` tendría que ir en `escucha.json`.
- Que quien prepara una Escucha escriba su `escucha.json`.
- La ventana propia con Freya (Q-113, decidida el 2027-01-01) y la orden `gvmg` (GVMG-21).
