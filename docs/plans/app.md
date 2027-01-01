# `gvmg`, la app (GVMG-96)

> **Estado:** idea base aprobada por la persona el 2027-01-01 (Q-110, Q-111, D-28): se llama GVMusic, la orden es `gvmg` y se empieza por escuchar y decidir.
> El resto es propuesta. No hay nada programado. Es la respuesta a `P-0j9ae4`, de vídeo.

## La idea base, común a los generadores

Son los seis puntos de la persona (2026-12-31), los mismos que en vídeo (`docs/plans/app.md` de galivelop-video-generator):

1. **Un ecosistema:** cada app hace su parte y se comunican entre sí.
2. **Desacoplada:** se instala y se usa sola. Si falta otra, lo dice claro y lo demás sigue funcionando.
3. **Tres formas de uso:** con agentes, sin ellos y con agentes locales (D-26).
4. **Peticiones a la vista:** las que llegan y las que se hacen, y en qué punto está cada una.
5. **Trabajo en la propia app:** editar el Encargo, escuchar, rechazar y pedir cambios.
6. **Validar con nota:** cuánto cumple la pieza lo que se pidió.

### Cómo se aplica cada punto aquí

| Punto | En GVMusic |
|---|---|
| 1. Ecosistema | Recibe de vídeo la imagen, los tiempos y los efectos; de voces, la locución; entrega pistas, tiempos y créditos |
| 2. Desacoplada | Se crea el Encargo en la app y el resultado sale a una carpeta. Sin vídeo ni voz cerrados se llega hasta la Muestra, no a la pieza entera |
| 3. Tres formas de uso | La misma función por pantalla, por orden y por agente. Componer sin agente es lo que más falta: pide la Receta |
| 4. Peticiones | Lista con la fase de cada una (guion, muestras, pieza) y qué espera de quién |
| 5. Trabajo en la app | Escuchar sobre la imagen, elegir, rechazar o pedir un cambio en un segundo concreto, capa a capa |
| 6. Nota | Lo medible, un script; una propuesta, el agente; la que vale, la de la persona |

### Qué es solo de música

- **Componer por capas** (D-27): cada capa se escucha y se cierra antes de la siguiente, y se compara con ella y sin ella.
- **El agente no oye.** Puede medir, pero no decir si suena bien.
- **Comparar exige el mismo volumen:** si no, gana la versión más fuerte.
- **Los sonidos tienen licencia y autor,** y la app lleva la cuenta de los créditos de cada pieza.

### En qué no encaja la base

- **La nota no basta para validar.** Aquí decide la Escucha: sin ella no hay pieza, aunque todo lo medible esté bien.
- **Editar el encargo no rehace siempre la pieza:** un cambio de tiempos obliga a volver a la fase que toca, y la app tiene que avisarlo.

## Qué hace alguien con ella

El recorrido es el de `docs/ddd.md`, § 3. Cada paso se puede hacer en la pantalla, con una orden o por un agente; los tres llaman a la misma función.

| Paso | En la pantalla | Si no hay agente | Qué hay hoy |
|---|---|---|---|
| Pedir | Formulario del Encargo: uso, duración, tempo, ánimo, vetos, voz e imagen | Se rellena a mano, desde una plantilla de familia | `encargo.py` lo valida; se escribe a mano en JSON |
| Dirigir | La hoja por tramos: qué se ve, qué se siente, qué suena | Se elige entre direcciones ya hechas de la familia | `direccion.py` y su Puerta |
| Componer por capas | Base de dos instrumentos; luego se añade uno y se escucha | Se eligen instrumentos y patrones de una lista | Un script distinto por pieza |
| Escuchar | Dos versiones como mucho, a igual volumen y sobre su imagen | Igual: esto siempre es de la persona | Vídeos sueltos en carpetas |
| Decidir | Vale, no vale o pedir un cambio en un segundo concreto, con sus palabras | Igual | `direccion.py escucha`, por orden |
| Comprobar | Qué falla y en qué segundo, marcado sobre la onda | Igual: es un script | `comprobador.py` |
| Entregar | WAV, pistas sueltas, créditos y licencia, a quien lo pidió o a una carpeta | Igual | `sellar.py`, `procedencia.py` y `gvsd` a mano |

El hueco grande es **componer**: hoy cada pieza es un programa que escribe un agente. Sin agente no se puede hacer música nueva. Hace falta que una pieza
sea un archivo de datos (la Receta, GVMG-12) que la app sepa tocar y editar, no código.

## La nota

- **Un script** comprueba lo medible: duración, volumen, sitio para la voz, defectos, tempo, tonalidad, licencia y cada punto del Encargo.
- **Un agente, si lo hay,** propone una nota con sus motivos, y avisa de que no ha oído la pieza.
- **La que vale es la de la persona.** Una nota alta nunca aprueba nada (D-20 y D-21). Ya hubo música que pasaba todas las medidas y se rechazó de oído (Q-103).

## Cómo se hace (propuesta)

- **Una sola capa por debajo** de pantalla, órdenes y agentes: lo que hace un agente se puede hacer a mano, y al revés.
- **Una bandeja de propuestas:** el agente propone y la persona confirma. Un agente local usa la misma bandeja.
- **La app no sabe de nuestros encargos.** Tarkor, GVTerm o el faro son datos de un proyecto, en la carpeta de quien la usa. Nuestros vetos («no el motivo de
  tres golpes») también; los comunes (sin defectos, sin sonidos de licencia dudosa) van en la app.
- **Sin `gvsd` funciona igual:** se crea el Encargo en la app y se guarda el resultado en una carpeta.
- **Instalación en la carpeta de la persona,** con un `doctor` que dice qué falta. Los bancos de sonidos se bajan a demanda, con lo que ocupan a la vista.
- **Textos en inglés y español** desde el primer día.
- **Estado legible por las demás apps,** en un formato con versión, para que vídeo vea en qué punto está su música sin preguntar.

## Qué estorba hoy

- **Rutas de este equipo:** la carpeta de audio está escrita en varios módulos (`procedencia.py`, `sonido.py`, `tomas.py` y `sa3.py`), y algunos scripts de
  piezas apuntan a la SD o a la carpeta de voces. Lo primero lo cubre GVMG-38.
- **Lo común, mezclado con las piezas:** módulos que usan muchas (`tarkor.py`, `marcha.py`, `eco.py`) llevan dentro música de un encargo.
- **Una herramienta por gesto:** hay que saber qué script toca en cada paso.

## Orden propuesto

1. **Escuchar y decidir** (GVMG-17 y 18): una página que enseña las versiones pendientes, a igual volumen y con su imagen, y guarda lo que dice la persona.
   Es lo que más se usa, sirve ya mañana y no depende de lo demás.
2. **Peticiones y estado:** la lista de encargos, en qué punto está cada uno y qué espera.
3. **La orden `gvmg` y las carpetas configurables** (GVMG-21 y 38), sobre la misma capa.
4. **La Receta** (GVMG-12 y 34): la pieza como datos, y con ella componer por capas desde la pantalla.
5. **Instalador y cara pública** (GVMG-95).

## Qué se aprende de la app de voces

La persona pidió el 2027-01-01 fijarse en `galivelop-voice-generator`. Leído ese día, en su commit `61029a8`, sin arrancarla. Lo de abajo es propuesta.

**Qué tiene:** `gvoice ui`, una página local con tomas, comparador A/B, forma de onda, cola, español e inglés, teclado y mando. Hoy solo funciona con datos
simulados; la conexión real está prevista para su 0.8.0. Las voces se deciden aún con listas de reproducción y por el chat.

- **Copiar:** el manejo con mando y teclado (`ui/js/components/shortcuts.js`); la ayuda de atajos con `?` y poder apagar los de una tecla; el estado legible por
  otras apps, con la forma de `gvoice.status/1`; los recordatorios de escucha con fecha (lo que la persona ya rechazó, para no repetirlo).
- **Adaptar:** deshacer la elección (`decisiones.jsonl` ya lo guarda todo, falta el botón); la forma de onda con marcas por segundo, para pedir cambios; la ficha
  de sí, no o sin oír, como causas opcionales de un rechazo, nunca obligatorias.
- **No copiar:** la pantalla con datos simulados antes que los reales; comparar sin igualar el volumen; guardar una decisión sin decir quién la tomó.
- **Igual en las dos:** los nombres de los botones, las teclas y el formato de la decisión. Hoy chocan las flechas: allí cambian de toma y aquí saltan 5 segundos.
  Pedido a ese repo en `P-e2sdy4`.
- **Error suyo a evitar:** unos cascos Bluetooth se comían los 3 primeros segundos, y parecía un fallo del audio.

**Orden:** 1. mando y botón de deshacer; 2. forma de onda con marcas; 3. tabla común de botones, teclas y decisión; 4. estado legible.

## Decidido y por decidir

- **Decidido** (2027-01-01): la idea base, el nombre y por dónde se empieza.
- **Decidido** (2027-01-01, Q-113): todas las apps viven en una ventana propia con Freya, GVMusic también, y su AppImage va a la carpeta común `galivelop-apps` del
  escritorio. La página local de ahora es lo que esa ventana enseña por dentro; abrirla en el navegador es solo para probar mientras no haya ventana.
- **Pedido a `galivelop-voice-generator`** (2027-01-01): `P-e4b617`, pasar su app a Freya y dejarla en esa carpeta; `P-e2sdy4`, acordar botones, teclas y formato de la
  decisión. Hasta que contesten, la tabla común es propuesta.
