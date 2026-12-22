# Sistema para música, efectos y onomatopeyas (lectura del 2026-12-22)

Pedido por la persona: un sistema con un mínimo de calidad, no retoques a ciegas. Leído: README, licencia y ficha de cada modelo. **No se ha instalado ni
probado nada**; ningún repo se ha escuchado.

**Conclusión:** dejar de sintetizar música con código. Música con un modelo local (ACE-Step 1.5), efectos con sonidos grabados CC0 y otros hechos por
código ya escuchados, y una puerta de calidad: medidas automáticas y el oído de la persona. Lo aprobado va a una biblioteca y se reutiliza.

## Por tipo de sonido

| Sonido | Primera opción | Licencia | En la Deck | Reserva |
|---|---|---|---|---|
| Música | [acestep.cpp](https://github.com/ServeurpersoCom/acestep.cpp) con [ACE-Step 1.5](https://github.com/ace-step/ACE-Step-1.5) | MIT código y [pesos GGUF](https://huggingface.co/Serveurperso/ACE-Step-1.5-GGUF) | Vulkan; unos 4,4 GB de archivos (turbo Q8 2,55; texto 0,78; LM 0,6B 0,71; VAE 0,34). Sin medir | [VCSL](https://github.com/sgossner/VCSL) (CC0, instrumentos grabados) con [sfizz](https://github.com/sfztools/sfizz) (BSD-2) |
| Efectos (golpes, barridos, clics) | [la-sfx-skill](https://github.com/latentastronaut/la-sfx-skill): 392 sonidos que, según su README, alguien escuchó y eligió | MIT | Python con numpy y scipy, sin GPU | Packs CC0 (Kenney), con la licencia apuntada por archivo |
| Ambientes y efectos raros | Packs CC0 | por archivo | nada que ejecutar | [MOSS-SoundEffect v2.0](https://huggingface.co/OpenMOSS-Team/MOSS-SoundEffect-v2.0): Apache-2.0, pero su ejemplo es solo CUDA |
| Onomatopeyas con voz | `gvoice` (galivelop-voice-generator), sin probar para esto | la de cada voz | ya funciona para voz | los de estilo cómic de la-sfx-skill |

## Descartado o en duda

- Stable Audio 3 Small (música y efectos, CPU): licencia propia de Stability y descarga con registro. Es la reserva si ACE-Step no cabe.
- SoundDirector: 260 audios listos, pero hechos en buena parte con ElevenLabs; sus condiciones para redistribuirlos no están comprobadas.
- audiogen: ElevenLabs, de pago. sound-designer-skill y Clipwing/skills: sin licencia detectada en GitHub; solo leer el método.
- music-gen-skill (MIDI y SoundFont, MIT): dos estrellas; vale la idea. jRhodes3d: las fuentes no coinciden en su licencia.
- claude-add-sound-skill (MIT): baja de Openverse con autores que citar; mezcla licencias.

## Lo que ya tenemos (leído por un subagente)

- `gvoice fx apply`: cadenas con ffmpeg y volumen en dos pasadas. `gvoice/checks.py`: saturación, volumen bajo y silencios, sin bloquear.
- Escucha y comparación A/B con ficha, en la web de gvoice. Todo pensado para voz. Sin nada de música en ningún repo.
- voice-generator reclama los efectos (fauna, CC0) y dejó el audio generativo fuera «hasta verificar su licencia»; la música no la reclama nadie.

## Puerta de calidad propuesta

1. Tres tomas por encargo, nunca una; el mismo encargo y semilla se guardan para repetirla.
2. Medidas que bloquean: −14 LUFS, pico −1 dBTP, estéreo a 48 kHz, sin saturación, sin silencios ni cortes al principio y al final.
3. La persona escucha y elige, con los cascos en A2DP: el agente no puede oír, y las medidas no dicen si algo gusta.
4. Lo elegido va a la biblioteca con origen, licencia, encargo y semilla. Un vídeo nuevo busca ahí antes de generar.

## Riesgos

- Rendimiento y calidad en la Deck: sin medir. ACE-Step pide declarar que hay IA y comprobar que lo generado es original.
- La licencia MIT de los pesos no garantiza que YouTube no reclame una pieza: se sube primero en privado y se mira.
- Compilar acestep.cpp pide cmake y g++: no están en el sistema; se haría en un contenedor (hay podman y distrobox).
