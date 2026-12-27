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
- **Órdenes:** `procedencia.py catalogo` · `procedencia.py creditos <id>…` · `procedencia.py disco` · `procedencia.py entrega <P-…|archivo> [--ficha <json>]`.
  Salen con 0 o con 1 y todos los fallos.
- **Comprobador:** `--entrega <archivo>` y `--ficha <json>`. Con `--entrega`, los fallos de procedencia cuentan en el veredicto y sus medidas salen en `procedencia`. Sin ella, un
  aviso («procedencia: sin mirar: falta --entrega») que no cambia el veredicto: una Toma todavía no tiene entrega.

### El catálogo

- `tipo`: `banco`, `modelo`, `programa` (piden `commit`, 40 hexadecimales, y `licencia_sha256`), `grabacion` o `partitura` (piden `archivo` y `sha256`).
- Siempre: `nombre`, `autor`, `url` (https), `licencia`, `licencia_en` (dónde se leyó, https) y `comprobada` (fecha real, no futura). Un campo desconocido es un fallo.
- `cambios`: qué se le ha hecho; obligatorio si la licencia pide crédito.
- **Licencias admitidas**, en el código y no en el JSON, para que añadir una pase por revisión: `CC0-1.0`, `PDM-1.0`, `dominio-publico`, `CC-BY-3.0`, `CC-BY-4.0`, `MIT`,
  `Apache-2.0` y `BSD-2-Clause`. Piden crédito las dos CC BY. Las que prohíben el uso comercial o derivar, o que obligan a compartir igual, no entran: piden más que citar. El fallo
  dice cuál es y que D-17 no la admite.
- **Fuera de aquí:** los pesos de ACE-Step, Stable Audio 3 y Qwen3-TTS son GVMG-7; sin su fila, una entrega que los nombre falla («no está en el catálogo»).

### La entrega

En cada pieza de `encargos/P-….entrega.json`: `"fuentes": ["vsco2", "vcsl"]` y `"composicion": "propia"` o el id de una partitura. Falla si:

- falta alguno de los dos, la lista está vacía, repite un id o lleva uno que no está en el catálogo; o `composicion` no es `propia` ni una partitura;
- ningún audio de la pieza (ella misma o su `mezcla`) tiene la huella del que se comprueba;
- `creditos` de la entrega no es, letra por letra, el que sale de las fuentes de todas sus piezas (`null` si no hay);
- con `--ficha`: el audio no está en la ficha, o la ficha usa un banco que la entrega no nombra, o al revés. Se busca el nodo más hondo cuyo `sha256` (texto o tabla) lleva la huella, y
  en él las rutas `banco/…`. Es lo que caza un piano sin acreditar. Las grabaciones no salen en las fichas como rutas: no se cruzan, y se dice en las medidas.

## Comprobado en su fuente (2026-12-27)

- Los `LICENSE` de los tres bancos, en su commit, son los instalados (misma huella). El README de Salamander y [su original](https://archive.org/details/SalamanderGrandPianoV3), CC BY 3.0.
- Olas y gaviota: `licenseurl` de archive.org, Public Domain Mark 1.0; el sha1 del original publicado es el de nuestro archivo.
- Mutopia: Dowland, Rameau, Schumann y Bach (BWV 846), «Public Domain» en su página; Satie, en el `.ly` publicado (no sale en su buscador).
- Las cuatro entregas citan bien: `entrada-1` y los cierres no usan el piano, y sus fichas de trabajo lo confirman.

## Hecho cuando

1. [ ] `procedencia.py`, con un test por cada fallo de arriba que mira el motivo, y uno sano.
2. [ ] Los datos de `sonido.BANKS`, `marca.SOURCES`, las partituras y `arreglos.CREDIT` coinciden con el catálogo, comprobado por un test.
3. [ ] Las cuatro entregas declaran `fuentes` y `composicion`, y un test las comprueba sin el audio.
4. [ ] `--entrega` y `--ficha` en el comprobador.
5. [ ] Las siete piezas entregadas dan «vale» con su entrega y su ficha, y quitar `salamander` de `P-rcq2hn` falla por ese motivo.
6. [ ] Revisado, con el check en verde y en `version/0.2.0`.
