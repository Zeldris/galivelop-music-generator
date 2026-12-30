# GVMG-7: licencia de los modelos ya montados

Comprobar en su fuente la licencia de cada modelo y ponerla donde la procedencia (GVMG-32) la mira. Sin ella, una pieza con voces generadas no pasa el
comprobador: era lo que le faltaba a `P-nqezbg` (Tarkor) por nuestra parte, además de la locución.

## Comprobado en su fuente (2026-12-30)

| Modelo | Licencia | Dónde se leyó | En el catálogo |
|---|---|---|---|
| ACE-Step 1.5 turbo (GGUF de Serveurperso) | MIT; su codificador de texto, Qwen3-Embedding 0.6B, Apache-2.0 | `LICENSE` del repo de los GGUF y fichas de los dos originales | `ace-step`, para música |
| Qwen3-TTS 1.7B VoiceDesign y Base (GGUF de Serveurperso) | Apache-2.0 | ficha del repo de los GGUF y de los dos originales | `qwen3-tts`, para voz |
| Stable Audio 3 Medium | Stability AI Community License | `motor/sa3.md` | no: pide más que citar (D-17) |

- Las huellas publicadas son las de `motor/SHA256SUMS` y las de `models/SHA256SUMS` de voice-generator.
- Es una lectura nuestra, no asesoría legal.

## Qué cambia

- Un `modelo` del catálogo lleva `para` (`voz` o `musica`) y `pesos` (huella de cada archivo). `carpeta`, si los pesos están en la carpeta del audio.
- `licencia_sha256` es la huella del archivo de `licencia_en`: en Qwen3-TTS, la ficha, porque el repo no trae `LICENSE`.
- **Unos gritos piden un modelo de voz.** Antes valía cualquier `modelo`: con ACE-Step en el catálogo, la guarda se habría aflojado.
- `procedencia.py disco` mira los pesos de ACE-Step. De los de Qwen3-TTS avisa que los tiene otro repo.

## Hecho cuando

1. [x] Las dos filas en `prototipo/fuentes.json`, y un test que las compara con `motor/SHA256SUMS`.
2. [x] Un test por cada fallo nuevo, que mira el motivo.
3. [x] La ficha de `tarkor-entera` pasa la procedencia con `qwen3-tts` y falla sin él.
4. [x] `procedencia.py disco` da «vale» en el Deck.
5. [x] Revisado (tres leves, arreglados) y con el check en verde.
