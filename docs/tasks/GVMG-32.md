# GVMG-32: procedencia

Sexta tarea del comprobador (0.2.0). De dónde sale lo que suena en una pieza, si se puede usar (D-17) y a quién hay que citar. Bloquea. No abre ninguna
decisión de la persona.

Hoy la licencia, el commit y el crédito están copiados a mano en cada script y en cada `encargos/P-….entrega.json`, sin la fecha en que se comprobaron, y nada avisa
si una pieza usa el piano y su entrega olvida el crédito.

## Qué se hace

- **Catálogo**, `prototipo/fuentes.json`: una sola lista de fuentes, con su `id`. Ya escrito: 3 bancos, 2 grabaciones y 5 partituras, comprobados en su fuente el 2026-12-27.
- **`prototipo/procedencia.py`**, solo biblioteca estándar; no importa nada de lo que compone. Funciones:
  - `load(path=PATH) -> dict`: el catálogo validado; `ValueError` con todos los fallos, uno por línea.
  - `credits(ids, catalogue) -> str | None`: los créditos, escritos solos; `None` si ninguna fuente lo pide.
  - `source_problems(delivery, piece, sha256, catalogue, card=None) -> (fallos, medidas)`: lo que mira de una entrega.
  - `disk_problems(catalogue, base) -> fallos`: lo instalado es lo del catálogo.
- **Órdenes:** `procedencia.py catalogo` · `procedencia.py creditos <id>…` · `procedencia.py disco` · `procedencia.py entrega <P-…|archivo> [--ficha <json>]…`.
  `entrega` admite varias `--ficha`; el comprobador, una. Salen con 0 o con 1 y todos los fallos.
- **Comprobador:** `--entrega <archivo>` y `--ficha <json>`. Con `--entrega`, los fallos de procedencia cuentan en el veredicto y sus medidas salen en `procedencia`. Sin ella, un
  aviso («procedencia: sin mirar: falta --entrega») que no cambia el veredicto: una Toma todavía no tiene entrega.

### El catálogo

- `tipo`: `banco`, `modelo`, `programa` (piden `commit`, 40 hexadecimales, y `licencia_sha256`), `grabacion` o `partitura` (piden `archivo` y `sha256`). Un `modelo` pide además `para` y `pesos`, y admite `carpeta` (GVMG-7).
- Siempre: `nombre`, `autor`, `url` (https), `licencia`, `licencia_en` (dónde se leyó, https) y `comprobada` (fecha real, no futura). Un campo desconocido es un fallo.
- `cambios`: qué se le ha hecho; obligatorio si la licencia pide crédito.
- **Licencias admitidas**, en el código y no en el JSON, para que añadir una pase por revisión: `CC0-1.0`, `PDM-1.0`, `dominio-publico`, `CC-BY-3.0`, `CC-BY-4.0`, `MIT`,
  `Apache-2.0` y `BSD-2-Clause`. Piden crédito las dos CC BY. Las que prohíben el uso comercial o derivar, o que obligan a compartir igual, no entran: piden más que citar. El fallo
  dice cuál es y que D-17 no la admite.
- **Modelos** (GVMG-7, `docs/tasks/GVMG-7.md`): ACE-Step y Qwen3-TTS tienen su fila; Stable Audio 3 no, y una entrega que lo nombre falla («no está en el catálogo»).

### La entrega

En cada pieza de `encargos/P-….entrega.json`: `"fuentes": ["vsco2", "vcsl"]` y `"composicion": "propia"` o el id de una partitura. Falla si:

- falta alguno de los dos, la lista está vacía, repite un id o lleva uno que no está en el catálogo; o `composicion` no es `propia` ni una partitura;
- ningún audio de la pieza (ella misma o su `mezcla`) tiene la huella del que se comprueba;
- `sha256` o `mezcla.sha256` no son 64 cifras hexadecimales, `mezcla` no es un objeto o la pieza no lleva ninguna de las dos huellas, con audio o sin él;
- `creditos` de la entrega no es, letra por letra, el que sale de las fuentes de todas sus piezas (`null` si no hay).

### La ficha (`--ficha`)

Se buscan los nodos más hondos cuyo `sha256` (texto o tabla) lleva la huella; si no hay ninguno, falla. De cada uno se mira su cadena hasta la raíz:

- **Bancos:** las rutas del nodo más cercano de la cadena que tenga alguna (`banco/…`, o `…/bancos/<id>/…` en una ruta absoluta, con `~` o con separadores de Windows). De un
  antecesor no cuentan las de otra candidata (un hermano que lleva su `sha256`), y a las del nodo elegido se suman siempre las de `golpe` de sus antecesores, el golpe común que `bases.py` apunta en la raíz. Falla si
  usa un banco que la entrega no nombra o al revés, si el banco no está en el catálogo, o si ningún nodo tiene rutas («no dice qué muestras usa la pieza»).
- **Grabaciones, partitura y voces generadas:** en todo el nodo de la huella y, de sus antecesores, solo en sus claves directas (nunca en un hermano: una ficha lleva varias candidatas).
  - `fondo`: cada objeto con `sha256` es una grabación. Falla si no está en el catálogo, si la entrega no la nombra, o si la entrega nombra una cuya huella no está.
  - `fuente` u `obra` (así la escribe `sonido.py`): un objeto con `sha256` es una partitura. Falla si no está en el catálogo, si no es la de `composicion` (tampoco vale `propia`), o si `composicion` es una partitura y la ficha no la trae.
  - `gritos` no vacío: falla salvo que `fuentes` nombre un `modelo` con `para` `voz` (`qwen3-tts`).
  - Un `fondo`, un `fuente` o un `obra` de otra forma (texto, lista, booleano, `null`, objeto sin `sha256`) no cuenta; lo que la entrega nombra se sigue exigiendo.
- **Lo que no se cruza**, y se dice en las medidas (`cruzado` y `sin_cruzar`): la voz de la narración, que pone otro, y lo que la ficha no enumera.

Con varias `--ficha` (`entrega`), cada pieza tiene que estar en alguna (se cruza con todas las que la lleven, y con la huella de la pieza y la de su `mezcla` si están las dos) y cada ficha tiene que llevar alguna pieza.

## Comprobado en su fuente (2026-12-27)

- Los `LICENSE` de los tres bancos, en su commit, son los instalados (misma huella). El README de Salamander y [su original](https://archive.org/details/SalamanderGrandPianoV3), CC BY 3.0.
- Olas y gaviota: `licenseurl` de archive.org, Public Domain Mark 1.0; el sha1 del original publicado es el de nuestro archivo.
- Mutopia: Dowland, Rameau, Schumann y Bach (BWV 846), «Public Domain» en su página; Satie, en el `.ly` publicado (no sale en su buscador).
- Las cuatro entregas citan bien: `entrada-1` y los cierres no usan el piano, y sus fichas de trabajo lo confirman.

## Hecho cuando

1. [x] `procedencia.py`, con un test por cada fallo de arriba que mira el motivo, y uno sano.
2. [x] Los datos de `sonido.BANKS`, `marca.SOURCES`, las partituras y `arreglos.CREDIT` coinciden con el catálogo, comprobado por un test.
3. [x] Las cuatro entregas declaran `fuentes` y `composicion`, y un test las comprueba sin el audio.
4. [x] `--entrega` y `--ficha` en el comprobador.
5. [x] Las siete piezas entregadas dan «vale» con su entrega y su ficha, y quitar `salamander` de `P-rcq2hn` falla por ese motivo.
6. [x] Revisado, con el check en verde y en `version/0.2.0`.

## Medido (2026-12-27)

- Las siete piezas salen «vale» con `--entrega` y `--ficha`. Las fichas: `marca/fuentes.json` (entrada-1), `marca/cierre/fuentes.json` (cierres), `taller/fuentes.json`,
  `presentacion/entera-es/` y `entera-en/fuentes.json` y `tarkor-pieza/ficha.json`, en `~/.local/share/galivelop-audio/escuchas/`. P-rcq2hn pide además
  `--huella-marcas c4b9baf6`; las de P-h7jkhy, `473df50c` (es) y `45b2f6b6` (en), la voz (`video/voice.wav` del proyecto de vídeo), la mezcla y la imagen
  (`…-con-voz.mp4`) y el borrador de la ficha con `--borrador-desde 3.2` (está en la tarjeta, en `escuchas/presentacion/borrador/`, no en el proyecto de vídeo).
- `procedencia.py entrega` da «vale» en las cuatro entregas con sus fichas (P-afnkdj y P-h7jkhy, con dos cada una), sin el audio.
- Con las fichas de verdad fallan: `marcha-B2` sin modelo de voz, P-afnkdj sin `olas` ni `gaviota`, P-h7jkhy como `propia`, `social-2027-01/b` sin el piano, y P-afnkdj con solo la ficha de `entrada-1`.
- Quitando `salamander` de una copia de la entrega de P-rcq2hn falla por dos motivos: `creditos` tendría que ser `null`, y la ficha usa el banco y la pieza no lo nombra.
- Sin `--entrega`, el veredicto es el de antes y sale «procedencia: sin mirar: falta --entrega» (sin «aviso:» delante: `test_familias.py` cuenta con que una familia calibrada no dé ninguno).
- `procedencia.py disco` sale «vale» en el Deck: los tres bancos, en su commit, limpios y con su licencia, y los siete archivos con su huella.
- El crédito incluye la partitura si su licencia lo pide; hoy las cinco son de dominio público.
