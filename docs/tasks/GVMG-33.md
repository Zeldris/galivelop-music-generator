# GVMG-33: batería de pruebas

Última tarea de medir de la 0.2.0. Cada comprobación tiene un caso roto que falla **por ese motivo** y uno sano que pasa, y ninguna Entrega sale sin pasar el comprobador
(lo dejó GVMG-28 para cuando se cerrara la batería).

## Los huecos (inventario del 2026-12-27)

Todas las comprobaciones tienen su caso sano. Sin caso roto:

| Módulo | Falta |
|---|---|
| comprobador | sin muestras; las dos «no se ha podido mirar»; el montaje ausente |
| defectos | los que no se pueden mirar; y recorte, microcorte, fase, graves en mono, canal mudo y borde, que solo se prueban sobre la función: cada uno, con un WAV por el comprobador |
| coherencia | menos de 8 ataques; pocos ataques |
| montaje | menos de 0,1 s; sin tiempos de fotograma; ningún fotograma desde el corte |
| familias | nombre de pieza, aprobadas, umbrales, anidado |
| procedencia | ficha anidada, archivo ilegible |

El caso roto de un audio es un archivo que pasa por la orden o por `audio_problems`; el de `encargo`, `familias` y `procedencia`, que validan datos, son datos. Cada test
compara **el mensaje**, no solo que haya un fallo.

## El sello de la Entrega

- `python3 prototipo/sellar.py <P-id> <pieza> [opciones del comprobador]` comprueba el `archivo` de esa pieza de `encargos/<P-id>.entrega.json` contra su Encargo, con
  `--entrega`, y **solo si sale «vale»** escribe en la pieza `comprobado`: `{"sha256": …, "encargo_sha256": …}`. Si falla, no toca el archivo y sale con 1.
- Un test recorre `encargos/*.entrega.json`: cada pieza lleva `comprobado`, su `sha256` es el de la pieza y `encargo_sha256` el del Encargo de hoy. Si el audio o el Encargo
  cambian, hay que sellar otra vez. Los audios entregados antes
  del sello (en `P-afnkdj`, `P-ghffwg`, `P-h7jkhy` y `P-rcq2hn`) quedan en una lista de excepciones por huella, que no crece: si una de esas piezas cambia de audio, se sella.
- El audio no está en git: el CI no puede repetir la comprobación, solo exigir el sello. Se entrega (`gvsd deliver`) después de subir la `entrega.json` sellada.

## Fuera

Comprobaciones nuevas, cambiar umbrales y juzgar el gusto. Que una comprobación futura traiga sus dos casos lo mira la revisión.

## Pasos

1. [x] Huecos de `comprobador` y `defectos`.
2. [x] Huecos de `coherencia`, `montaje`, `familias` y `procedencia`.
3. [x] `sellar.py`, su test y la regla en `AGENTS.md`.

## Hecho cuando

Los huecos de la tabla tienen su test, cada uno rojo sin la comprobación que prueba; una `entrega.json` nueva sin sello pone el check en rojo; el check pasa.

## Repaso antes de cerrar la 0.2.0 (2026-12-30)

Las cinco piezas entregadas antes del sello (`P-afnkdj`, `P-ghffwg`, `P-h7jkhy` en español e inglés y `P-rcq2hn`), pasadas otra vez con el comprobador de hoy y sus archivos
reales: las cinco, «vale» y con la misma huella. Las dos de `P-h7jkhy`, también con voz (el `voice.wav` del proyecto de vídeo), mezcla e imagen: 15,1 LU bajo la voz, sin
desfase, y ningún fotograma distinto del borrador. Las demás entregadas llevan su sello.
