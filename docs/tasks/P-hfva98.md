# `P-hfva98` — Tarkor: tormenta, eco del grito y música de la apertura (GVMG-94)

Petición de `galivelop-video-generator`, aceptada por la persona el 2026-12-30 (Q-95). El guion y la tabla de imágenes están en
`gvsd show P-hfva98`; no se copian aquí.

## Qué piden

- Viento de tormenta de arena muy fuerte, que afloja un instante en «los Maktor».
- El eco del grito del niño, con la voz callada. El grito lo hace `galivelop-voice-generator`; aquí, solo el eco.
- Música por debajo. Los tiempos se ajustan cuando estén la voz y la animación.

## Tiempos (vídeo, 2026-12-31)

La voz está cerrada (cuatro WAV; la ruta, en el hilo) y sus momentos no se mueven. Sustituye a las escenas 3 y 4 de `P-nqezbg` y dura lo mismo, 36,6 s: la
escena 5 sigue en el 60,6. La caída y el grito son topes: faltan el clip y la grabación. Todo, en `prototipo/apertura_tiempos.py`. La música, hacia el
**10 de enero de 2027**; el vídeo sale el 14.

## Dirección rechazada (del agente, 2026-12-31): no repetir

| Tramo (s) | Tormenta | Música |
|---|---|---|
| 0-7, hondonada | Muy fuerte; cede para la voz, casi desaparece en 4,5-5,1 y vuelve con un soplido grande | Nada, o un latido grave muy lejos |
| 7-13,7, niño | Lejos, baja | Entra el pulso, tenso; crece hasta el final de la frase |
| 13,8-21, caída, grito y eco | Un hilo | Un golpe seco en la caída y silencio: el sitio es del grito |
| 21,5-28,1, Gorhorn hoy | Suave | Vuelve el pulso, firme: anda, no se lamenta |
| 29-36,6, promesa | Suave | Crece con bombo y metal grave, y empuja hacia el ritmo de la escena 5 |

- **Pulso:** 110, el de la pieza entera, para que la escena 5 entre sin salto. **No:** lento o lúgubre, el arrastre de arena rechazado en `P-1qyg5z`, los gritos
  de la marcha ni el motivo de tres golpes, que se guarda para la escena 10.
- **Dos muestras** con la misma tormenta, montadas con la voz y los dibujos aprobados: `apertura-1-anda` (contrabajo y mano, la base de las escenas 3 y 4 que
  gustó) y `apertura-2-hoguera` (tambores graves en corro, desde los que la persona eligió en `P-1qyg5z`, y sin contrabajo).

## Pasos

1. [x] Respuesta del Origen: tiempos, duración y fecha (2026-12-31).
2. [x] Tormenta (`prototipo/tormenta.py`), desde los soplidos de `gorhorn.py`, con su curva por fotograma para vídeo.
3. [x] Las dos músicas y el montaje con voz y dibujos (`prototipo/apertura.py`).
4. [x] Escucha del 2026-12-31: **rechazadas las dos, y la tormenta** (Registro; hoja `encargos/P-hfva98.direccion.json`). «No es nada épico», el viento «parecen gaviotas»
   y «ensucia la voz, no la acompaña».
   - Gaviotas: los silbidos de `viento-ulula`, tonos de 1 a 1,75 kHz que suben y bajan. Esa grabación no vuelve a usarse aquí.
   - La dirección de abajo escondía la música bajo la voz, respetaba un veto a la épica que la persona ha levantado y se compuso sin hoja.
   - [x] Investigar cómo combinan música y escena los juegos de rol épicos: `docs/research/musica-y-escena.md` (2026-12-31, sin revisar por la sesión principal).
     Límite: ninguna fuente abierta dice qué suena bajo el narrador en esos juegos, y nadie ha oído ni medido ninguna referencia.
   - [ ] **Método** para toda pieza futura (lo pide la persona): revisar los 11 pasos del informe, llevarlos a `docs/ddd.md` (la hoja de escenas, dentro de la hoja
     de Dirección) y enseñárselo en corto. Aplicarlo aquí con las direcciones A «La hueste» (manda el tambor, desde la marcha) y B «La leyenda» (manda el tema,
     trompas y cuerdas). Los gritos orcos valen cuando la voz calla (Q-56), fuera del sitio del grito del niño; el motivo de tres golpes sigue guardado (Q-54).
   - [ ] Tormenta sin silbidos y dos muestras nuevas, épicas; Escucha.
     Punto de partida: la marcha que le encantó (`marcha.py`), no el contrabajo. En disco hay trompas, trombón, tuba, secciones de violín, viola y chelo,
     timbales y las voces orcas aprobadas (`trabajo/gritos/elegidas/`); no hay coro sin letra. Aprovechables: el montaje y los controles de `apertura.py`.
     Una comprobación nueva: tonos que se deslizan en el viento.
5. [ ] Eco del grito, cuando llegue limpio.
6. [ ] Llevar la elegida a `entera.py` en lugar de las escenas 3 y 4, sello y `gvsd deliver`.

## Riesgo

La Entrega de `P-nqezbg` no se sella hasta que lleve dentro esta apertura.
