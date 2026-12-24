# Roadmap

> **Estado:** aprobado por la persona (2026-12-22); decisiones D-7 a D-11 de `docs/ddd.md`. Una fila se mira o se marca con `python3 .claude/gw/scripts/roadmap.py` (`list 0.1.0`, `show ID`, `done ID`).

- De la 0.0.0 a la última 0.x, todas las versiones son **beta**: pueden cambiar formatos y órdenes. La **1.0.0** es la final estable.
- Cada versión tiene su rama, `version/0.x.0`. El trabajo va de rama de trabajo → PR → rama de versión → PR → `main`.
- Una versión se cierra cuando se cumple su «Hecho cuando» y no le quedan filas pendientes; lo que no entra pasa a otra versión.

## `0.0.0` «Base»

**Hecho cuando** el flujo de trabajo está en `main` con el CI en verde.

| ID | Tarea | Estado |
|---|---|---|
| GVMG-1 | Instalar Galivelop-workflow v0.11.0 y gvsd (PR #1) | hecho (2026-12-22) |

## `0.1.0` «Primera Pieza»

**Hecho cuando** `galivelop-social-manage` ha recibido la música del vídeo de apertura, elegida por la persona (`P-nqezbg`).

| ID | Tarea | Estado |
|---|---|---|
| GVMG-2 | Ficha reproducible en `prototipo/tomas.py`, con test (`docs/tasks/P-nqezbg.md`, paso 1) | hecho (2026-12-22) |
| GVMG-3 | El test corre en el check y en el CI | hecho (2026-12-22) |
| GVMG-4 | Primera Toma (semilla 1): tiempo y memoria en la Deck | hecho (2026-12-22) |
| GVMG-5 | Tomas 2 y 3, y Escucha de la persona frente a la C3 | pendiente |
| GVMG-6 | Si ninguna supera a la C3: segunda ronda con el modelo de lenguaje 1.7B; si tampoco, plan B con instrumentos grabados | pendiente |
| GVMG-7 | Licencia de los cuatro modelos comprobada en su fuente y escrita en la Ficha | pendiente |
| GVMG-8 | Entregar la Pieza por `gvsd` con audio, Ficha, medidas y licencia | pendiente |

## `0.2.0` «Calidad repetible»

**Hecho cuando** un Encargo nuevo se genera con parámetros elegidos por comparación, no a ciegas, y cada Escucha deja su veredicto escrito.

| ID | Tarea | Estado |
|---|---|---|
| GVMG-9 | Encargo con esquema versionado: uso (foco o fondo bajo voz), duración exacta, cola o bucle, volumen | pendiente |
| GVMG-10 | Medidas que bloquean, separadas de la Puntuación que solo ordena; cortes al inicio y al final | pendiente |
| GVMG-11 | Comparar 0.6B con 1.7B y turbo con SFT, una variable cada vez, con las mismas semillas | pendiente |
| GVMG-12 | Receta: parámetros probados por estilo, límite de rondas y paso al plan B | pendiente |
| GVMG-13 | Veredicto de la Escucha: elegida o rechazada, y por qué | pendiente |
| GVMG-28 | Comprobador único del audio terminado, aparte del código que lo toca: recibe archivo y Encargo y dice «vale» o qué falla y en qué segundo (formato, duración, volumen, pico, huecos, marcas, colas, distancia y desfase con la voz, imagen intacta, huellas y borrador vigente). Ninguna Entrega sale sin pasarlo; usa los umbrales de GVMG-10 (pedido por la persona, 2026-12-24) | pendiente |

## `0.3.0` «Biblioteca»

**Hecho cuando** se busca una Pieza aprobada antes de generar y se puede recuperar su audio desde otra máquina.

| ID | Tarea | Estado |
|---|---|---|
| GVMG-14 | Índice de Fichas en git, con el audio aparte y su huella (D-5) | pendiente |
| GVMG-15 | Buscar por estilo, tempo, duración y uso | pendiente |
| GVMG-16 | Estados de la Pieza: aprobada, comprobada en privado, publicada, reclamada, retirada | pendiente |

## `0.4.0` «Escucha»

**Hecho cuando** la persona compara Tomas y elige en una página local, sin abrir archivos sueltos.

| ID | Tarea | Estado |
|---|---|---|
| GVMG-17 | Página local de comparación A/B a ciegas, con el volumen igualado y una referencia a batir | pendiente |
| GVMG-18 | La elección hecha en la página guarda el veredicto y crea la Pieza | pendiente |

## `0.5.0` «Motivo»

**Hecho cuando** dos Piezas distintas comparten el Motivo de la marca y la persona lo reconoce.

| ID | Tarea | Estado |
|---|---|---|
| GVMG-19 | Motivo como recurso: audio, tempo, tonalidad y versión | pendiente |
| GVMG-20 | Tomas a partir de un audio (versión, retoque y extensión), con su origen en la Ficha | pendiente |

## `0.6.0` «Varios clientes»

**Hecho cuando** dos repos distintos han pedido y recibido música sin pasos a mano, salvo la aceptación y la Escucha.

| ID | Tarea | Estado |
|---|---|---|
| GVMG-21 | Una sola orden para todo el recorrido, fuera de `prototipo/` | pendiente |
| GVMG-22 | Cola y candado de GPU comunes con `gvrun` | pendiente |
| GVMG-23 | De la Petición de `gvsd` al Encargo, y de la Pieza a la Entrega | pendiente |

## `0.9.0` «Candidata»

**Hecho cuando** el recorrido completo funciona siguiendo solo la documentación y no queda ningún fallo grave abierto.

| ID | Tarea | Estado |
|---|---|---|
| GVMG-24 | Montar el Motor desde cero con `motor/README.md` | pendiente |
| GVMG-25 | Congelar los formatos del Encargo y de la Ficha | pendiente |
| GVMG-26 | Guía de uso para los repos que piden música | pendiente |

## `1.0.0` «Estable»

**Hecho cuando** el recorrido Encargo → Biblioteca → Tomas → Medidas → Escucha → Pieza → Entrega funciona entero y sus formatos ya no cambian sin
una versión mayor.

| ID | Tarea | Estado |
|---|---|---|
| GVMG-27 | Corregir lo que salga de la candidata y publicar | pendiente |

## Después de la 1.0.0

- Efectos de sonido (D-4), con Motor y medidas propios; antes, confirmar la licencia del modelo.
- Ambientes y música para juegos.
