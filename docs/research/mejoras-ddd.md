# Investigación de campo: mejoras para el DDD (2026-12-22)

Hecha por un subagente: lectura de fuentes; **no se ejecutó ningún modelo ni script**. [V] leído en la fuente o el código, [I] inferido.
Las propuestas no están aceptadas: se deciden con la persona.

## Afecta ya a `prototipo/tomas.py`
- [V, acestep.cpp `dea01b49`] La Ficha no permite regenerar la Toma: `seed` solo fija el DiT; el LM usa `lm_seed`, aleatoria si no se pasa. Guardar `lm_seed` y el `request0.json` resultante (con `audio_codes`). `src/request.h`, `tools/ace-lm.cpp`.
- [V doc, I efecto] Sin `keyscale` en el encargo, el LM completa metadatos y puede reescribir el caption; `use_cot_caption:false` lo conserva.
- [V] El motor normaliza y recorta el 0,001 % superior (`peak_clip` 10): «el original satura» mira audio ya tratado. Probar `peak_clip:0` o `wav32`.

## Calidad en ACE-Step
- [V] Turbo: 8 pasos, CFG 1, shift 3. SFT/base: 50 pasos (preset del motor CFG 1, shift 1; el proyecto original usa CFG 7). Fuentes: [INFERENCE](https://github.com/ace-step/ACE-Step-1.5/blob/main/docs/en/INFERENCE.md), [ARCHITECTURE](https://github.com/ServeurpersoCom/acestep.cpp/blob/master/docs/ARCHITECTURE.md).
- [V] Caption concreto, sin BPM ni tonalidad (van en sus campos) ([Tutorial](https://github.com/ace-step/ACE-Step-1.5/blob/main/docs/en/Tutorial.md)). [I] Las negaciones («no vinyl crackle») pueden invocar lo negado.
- [V] LM 0.6B copia melodías débilmente, 1.7B media, 4B fuerte; 1.7B es el recomendado (Q8 1,98 GB; 4B 4,46 GB).
- [V] XL: base Q8 5,31 GB, Q5 3,53 GB ([GGUF](https://huggingface.co/Serveurperso/ACE-Step-1.5-GGUF)); el proyecto pide 12 GB de VRAM. [I] Podría caber cuantizado.
- [V] Motivo: `cover-nofsq` con el mismo audio de fuente y referencia es lo más fiel (fuerza 0,2–0,5); `repaint` rehace o alarga un tramo (3–90 s).
- [V] Carga LoRA (PEFT/ComfyUI); [I] entrenarlas no cabe en la Deck.

## Otros modelos
- [V] Stable Audio 3 Small (música y SFX): port [sa3.cpp](https://huggingface.co/thepatch/stable-audio-3-small-music-GGUF) para CPU y Vulkan, música Q8 591 MB; [licencia](https://stability.ai/license) gratis por debajo de 1 M$ anual, con política de uso y términos Gemma. Candidato para SFX.
- [V] MiniMax Music 3 exige CUDA; MOSS-SoundEffect solo muestra CUDA.

## Medidas automáticas (ordenar; descartar solo fallos objetivos)
- [Audiobox Aesthetics](https://github.com/facebookresearch/audiobox-aesthetics) (CC-BY 4.0), [beat_this](https://github.com/CPJKU/beat_this) (MIT), [CLAP](https://huggingface.co/lukewys/laion_clap) (CC0; falta identificar el peso de música). SongEval: licencia contradictoria, evitar.
- [I] Con ffmpeg/numpy: saturación, DC, ancho de banda, correlación estéreo, repeticiones. Calibrar con las muestras A–C4.

## Posproducción
- ffmpeg `loudnorm` en dos pasadas, `afade`, `acrossfade`. [I] Cortar en compás (3,24 s a 74 BPM, 4/4).
- [Demucs](https://github.com/adefossez/demucs): código MIT, licencia de pesos poco clara.

## YouTube
- [V] [Declarar la IA](https://support.google.com/youtube/answer/14328491) cuando la música generada es el foco del vídeo. [I] Declararlo siempre es lo prudente.
- [V] [El contenido producido en serie](https://support.google.com/youtube/answer/1311392) no monetiza.
- [V] [Content ID](https://support.google.com/youtube/answer/2605065) no admite referencias no exclusivas. [I] No registrar las Piezas.

## Cambios propuestos al DDD, por prioridad
1. Ficha reproducible: `seed`, `lm_seed`, petición resuelta y códigos, commit del motor, hash de modelos, solver y posproducción.
2. Licencia e IA en la Ficha y en la Entrega; solo pesos con uso monetizado permitido.
3. El Encargo declara el uso (foco o fondo bajo voz, bucle, cortes); −14 LUFS deja de ser universal.
4. Separar Medidas (bloquean) de Puntuación (solo ordena).
5. Veredicto de la Escucha: elegida o rechazada, motivo y comparación a ciegas con una Referencia (C3).
6. Derivación: Toma nacida de otra (cover, repaint, extensión), con su linaje.
7. Motivo como recurso (audio, BPM, tonalidad, versión).
8. Ronda y Receta: parámetros probados, límite de rondas y paso al plan B.
9. Estados de la Pieza: aprobada, comprobada en privado, publicada, reclamada, retirada.
10. Efectos como tipo de Encargo aparte, con Motor y medidas propios.

Primer experimento [I]: mismas semillas, turbo con LM 0.6B frente a 1.7B, después SFT; una variable cada vez.
