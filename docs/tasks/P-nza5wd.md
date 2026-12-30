# P-nza5wd: música y sonido de la intro de cine del faro

Petición de `galivelop-anime-generator` (GVAG-36), GVMG-92. Texto completo y tiempos: `gvsd show P-nza5wd`. Aceptada en Q-94. Vídeo mudo ya aprobado, que no se
toca: 1920×1080, 24 fps, 539 fotogramas, 22,458 s (`intro-v1.mp4`, en la SD). Las pruebas con sonido que hay junto a él están rechazadas: no se usan.

## Pasos

1. [x] Agua: grabaciones CC0 o de dominio público en `fuentes.json` y las capas de efectos (`prototipo/intro_agua.py`).
2. [x] Música: dos candidatas (`prototipo/intro_musica.py`).
3. [x] Mezcla de las dos sobre el vídeo y Escucha (2026-12-30). La persona, literal: «piano»: `2-piano`, sin pedir cambios. No ha dicho si en cascos o en la tele.
4. [x] `prototipo/intro_faro.py`, que hace la mezcla, fusionado tras dos revisiones; rehecha da los mismos sha256.
5. [x] Encargo y entrega en `encargos/`, tres piezas selladas (`vale`): la mezcla y sus dos partes. `gvsd deliver` el 2026-12-30 (`458d656`); dice que va sin gaviotas y por qué.
   Las marcas se piden a la mezcla con un fotograma de margen (0,042 s a 24 fps): con 0,03 s fallaban la I y la segunda L, que rompen 0,04 s antes.
   A `musica` se le declara en silencio 6,7-7,8 s, el hueco buscado antes de la G.

## Lo que ya dijo la persona de la prueba del Origen

Cada letra necesita fuerza y un sonido de agua bien casado; nada de fondos raros (una risa de gaviota o un crujido sonaban «como una gallina»).

## Dirección (2026-12-29)

Decidida por el agente. La consulta web solo dio catálogos (capas habituales de algo que sale del agua: arrastre, salpicadura, cascada, goteo y un grave que da
peso; en las cabeceras de cine, cuerda, trompas y arpa), así que no hay fuente que mande: manda la Escucha. Sin tambores ni percusión (eso es de Tarkor), sin voces.
Sin gaviotas y sin crujidos de barca, aunque se vean aves. Do mayor, con el motivo de la marca del faro (sol, do, si, mi: `entrada-1` de `marca.py`).

| Segundos | Se ve | Agua | Música |
|---|---|---|---|
| 0-3,3 | Mar de noche desde la barca | Mar en calma y agua contra el casco, cerca | Una nota grave tenida y dos o tres notas sueltas |
| 3,3-4 | El haz ciega | El mar casi desaparece | Sube hasta el blanco y se queda en el aire, sin golpe |
| 4-6 | Se recupera la vista | El mar vuelve apagado y se va abriendo | Igual: suena velada y se abre |
| 6-7,8 | Mar vacío, el haz se para | Calma; un burbujeo grave que empieza a notarse en 7,4 | Casi nada: hueco antes de la primera letra |
| 7,81-12,13 | Nueve letras | Por letra: burbujeo que crece unos 0,4 s antes, rotura con peso en su marca, cascada y goteo después | Una nota por letra, en su marca exacta; la línea sube y el acorde se llena |
| 12,5-15 | El nombre entero; el GV se enciende | Goteo y mar abierto | El motivo entero, en grande; el mi cae cuando se enciende el GV (hacia 14,2: medirlo) |
| 15-20,5 | La ola crece, tapa las letras y el faro | Un grave que sube poco a poco, la cresta desde 18 y el rompiente en 19-20,5 | Se oscurece y crece por debajo de la ola, sin taparla |
| 20,5-22,46 | Todo espuma | Rompiente, y la espuma que se apaga | Se rinde a la ola; queda una nota lejana y acaba a la vez que el vídeo |

Marcas: G 7,81 · A 8,37 · L 8,93 · I (con el GV) 9,68 · V 10,03 · E 10,57 · L 11,11 · O 11,63 · P 12,13. Sitio en pantalla al salir, de 0 (izquierda) a 1:
0,43 · 0,49 · 0,53 · 0,56 · 0,59 · 0,65 · 0,67 · 0,72 · 0,75. No suenan nueve veces igual: cambian el tramo, el peso (la G y la I, las más grandes) y la posición.

Mirado fotograma a fotograma (2026-12-30): el agua salpica en cada marca y la piedra asoma 0-0,15 s después; la P sale tapada por las rocas y se ve entera hacia
12,54. Se mantienen las marcas de la petición; se dice en la Escucha, porque moverlas es fácil.

Candidatas, con el agua idéntica: `1-orquesta` (cuerda con arco, trompas y arpa: ancha, de cine) y `2-piano` (piano de cola en registro medio, arpa, contrabajo y
un chelo: más íntima, con más sitio para el agua).

Formato: estéreo, 48 kHz y 24 bits, 22,458 s exactos, −18 LUFS (como la entrada de la marca), pico de −1 dBTP o menos, sin limitador. Tiene que aguantar en cascos y
en los altavoces de la tele: los graves con cuerpo por encima de 80 Hz y sin perderse en mono.
