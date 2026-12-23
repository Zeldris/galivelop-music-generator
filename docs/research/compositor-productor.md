# El rol de compositor y productor de música para vídeo (lectura del 2026-12-23)

Marcas: **[O]** oficial o norma · **[E]** estudio · **[Op]** opinión de oficio · **[C]** criterio nuestro, sin fuente.
Método copiado de `galivelop-video-generator` (maquetador): investigación marcada y, después, funciones con orden, archivo de
entrada y una comprobación que falla sola. La receta de mezcla y los niveles ya están en su `docs/research/sonido-y-mezcla.md`
(−14 LUFS ±1, pico ≤ −1 dBTP, música 18 LU bajo la voz) y no se repiten aquí.

## Lo que cambiaría primero

1. **Plan musical en un archivo, antes de generar** (JSON de abajo), en vez de tablas `MARCAS` dentro del código. Ya se le dijo a
   `video-generator` qué campos vendrían bien (hilo de P-ghffwg).
2. **`tomas.py` rechaza silencios que se han pedido:** `problems()` descarta cualquier hueco (bajo −50 dB) de 1 s o más antes de los últimos 4 s, y
   P-ghffwg declara dos (2,4 y 1,1 s). Además admite ±3 s de duración; para un vídeo tiene que ser exacta.
3. **Bajo la voz, quitar el realce de 2,4 kHz** de la melodía (`finishBase`: `eq(lead, 'pk', 2400, …, 1.5)`): sube justo donde
   está la voz. Que sea opción de las versiones sin voz.
4. **Que la nota cambie de timbre, no solo de volumen:** en `rhodes` la fuerza mueve el volumen pero no el índice FM; caja de
   música, bajo y golpes suenan idénticos cada vez.
5. **Con marcas, componer por código.** ACE-Step no ofrece control preciso del momento de cada sección.

## 1. Cómo trabaja un compositor de imagen

| Paso del oficio | Qué se hace | Fuente |
|---|---|---|
| Briefing | La historia manda: la música sirve a lo que se cuenta | [Op] [1] |
| Spotting | Ver el vídeo y marcar dónde entra y sale la música, qué momentos hay que «clavar», y cuáles solo se comentan | [Op] [1] |
| Hoja de marcas | Cada punto con su tiempo exacto; la música no puede acabar antes del último suceso | [Op] [2] (artículo de 1988) |
| Tempo | Primero a ojo (dar palmas), después se ajusta para que las marcas caigan en pulso; las importantes pesan más | [Op] [1] |
| Si no cae | Cambiar tempo, meter un compás de 2 o 5, ritardando o acelerando; no todo tiene que caer en el primer tiempo | [Op] [2] |
| Silencio | Un silencio súbito puede ser el golpe más fuerte; usarlo con cuidado y sin adelantar información | [Op] [1] |

**Aritmética** (definición, no opinión): pulso = 60 / BPM s. Entre dos marcas caben `n` compases de `p` pulsos con
`BPM = 60 × n × p / (t2 − t1)`. Ejemplo: de 0 a 9,9 s, 5 compases de 3/4 piden 90,9 BPM (base 92).

- [C] Un tempo por tramo, a ±6 % del base (umbral sin probar de oído). A 92 BPM, una marca cae como mucho a 0,33 s de un pulso:
  con `margen_s` 0,3 casi siempre basta colocar, sin estirar.
- [C] **Motivo y desarrollo:** un motivo de 3 a 5 notas, que cambia en una cosa cada vez (nota final, ritmo, instrumento, registro,
  armonía). Ningún compás de melodía se repite igual más de una vez seguida. El motivo entero se reserva para el momento que lo pida.
- [C] **Finales:** se cuenta hacia atrás. Acorde final en una marca, sobre la tónica, y cola que baje de −50 dB antes del último
  segundo. Sin fundido forzado; un corte seco es una decisión, no un accidente.

## 2. Dejar sitio a la voz

| Dato | Clase |
|---|---|
| Voz sobre música ≥ 10 LU; el margen elegido aquí, 18, lo supera (ver `sonido-y-mezcla.md`) | [E] |
| La letra cantada empeora el reconocimiento de palabras a relación señal-ruido de +5 y 0 dB; a +15 dB no hubo diferencia. La complejidad no anuló el efecto; la canción de ritmo más denso enmascaró más (hipótesis de los autores). 20 oyentes, palabras sueltas en neerlandés | [E] [3] |
| Lo que más sostiene la inteligibilidad del habla son las variaciones de amplitud de **1 a 7 Hz** (frases en inglés, con ruido) | [E] [4] |
| Ritmo medio de habla en 17 idiomas: 6,63 sílabas/s; el español está entre los rápidos. **Su cifra no la obtuve** | [E] [5] |
| Escribir fuera del registro principal de la voz (el autor lo pone en 500-1000 Hz); textura contenida; sin melodías cantables grandes; el tema, en fragmentos de uno o dos compases; preguntarse si hace falta música | [Op] [6] |

Reglas de partida para un tramo con voz, todas **[C]**, a confirmar en Escucha:

- **Registro:** colchón y bajo por debajo de unos 500 Hz; adornos sueltos por encima; melodía continua, ninguna. La zona de
  1-4 kHz (consonantes; cifra habitual, no verificada en norma) queda libre: 2-4 dB de recorte ancho.
- **Densidad:** como mucho dos capas moviéndose y unos 2 ataques por segundo. A 92 BPM las corcheas son 3,1 Hz y las semicorcheas
  6,1 Hz: caen dentro de la franja 1-7 Hz del habla, así que sin semicorcheas bajo la voz. Es una inferencia: el estudio no usa música.
- **Ritmo:** no seguir las sílabas. La música se mueve en las **pausas** (una respuesta de dos o tres notas en un hueco de más de
  0,8 s) y sostiene mientras se habla. El acorde cambia en los giros de la frase, no a mitad de palabra.
- **Instrumentos:** ataques suaves; nada de percusión brillante ni timbres que parezcan voz (solista sostenido en registro medio).
- **Ducking:** se calcula de los tramos de voz conocidos (ya resuelto en el montaje). La música se **arregla** para la voz y además
  baja; bajar el volumen no arregla un arreglo denso. El montaje nivela: aquí se entregan pistas separadas.

## 3. Producción: que la síntesis no suene pobre ni repetitiva

| Síntoma | Causa en nuestro código | Remedio aplicable | Clase |
|---|---|---|---|
| «De juguete», plano | La fuerza solo cambia el volumen | Ligarla al brillo: índice FM en `rhodes`, parciales en `musicBox`, corte del filtro | [Op] [7][8] |
| Quieto, sin vida | Espectro fijo en colchón y bajo | LFO lento (0,05-0,3 Hz) sobre filtro o mezcla de parciales; vibrato que entra tarde en notas largas; desafinar capas | [Op] [7][8] |
| Máquina | `rnd()*0.012`: retraso blanco, siempre tarde | No añadir azar como arreglo. Si se humaniza, desviación con correlación larga (1/f), pequeña, y **nunca en las marcas** | [E] [9][10] |
| Repetido | Cada nota de caja, bajo o batería es idéntica | Variar por nota ataque, caída y brillo con la semilla; no repetir forma de arpegio más de 2 compases | [C] |
| Clics | Ataque o caída a cero | Rampas mínimas (ya las pone `put`); subir ataque si chasquea | [Op] [8] |
| Sala metálica o lejana | Una sola red de 8 retardos fijos, sin difusión | Probar pasa-todo en serie (Freeverb usa 8 peines y 4 pasa-todo, y desplaza el canal derecho) y 2-4 reflexiones tempranas | [O] [11] + [C] |
| Sin fondo ni frente | Todo con la misma sala | Bajo seco y al centro; colchón más ancho y mojado; melodía delante con más predelay | [C] |
| Áspero al añadir sierra o cuadrada | Hoy no hay (senos y FM) | Si se añaden, antialias (PolyBLEP o sobremuestreo); no comprobado en fuente primaria | [C] |

- **Antecedente propio:** en la C4 se quitaron a la vez reverberación y saturación de cinta y sonó bastante peor. Cambiar **una**
  cosa por Escucha.
- **Arreglo [C]:** cada tramo dice qué capas suenan; la intensidad sube añadiendo capa o registro antes que volumen. Entre dos
  tramos seguidos cambia al menos una cosa.
- **Mezcla [C]:** un papel por registro (bajo, acordes, melodía, brillo), paso alto a lo que no sea bajo, saturación suave solo
  donde aporte (hoy `tanh` pasa por toda la mezcla), y masterizado con ganancia fija y limitador como hace `tomas.py`.
- **ACE-Step** [O] [12]: con `[Instrumental]` o etiquetas de sección (`[Intro - ambient]`, `[Build]`, `[Silence]`, `[Outro - fade out]`);
  la duración es orientativa, BPM y tonalidad van en sus campos, `repaint` rehace 3-90 s, y las piezas largas pueden repetirse.
  [C] Sirve para camas sin marcas exactas; con marcas, código, o probar `cover` sobre un esqueleto hecho por código (sin probar).

## 4. Cómo escucha y revisa

- [O] [13] MUSHRA (ITU-R BS.1534-3, pensada para calidad de codificación, no para gusto): comparación ciega, referencia oculta,
  sonoridad igualada antes, entrenamiento previo y no más de 12 señales por tanda.
- [C] Adaptado a una sola persona: 2 o 3 Tomas y la referencia (C3 o la última elegida), al mismo LUFS, con nombres neutros.
  Tres pasadas: **con el vídeo y la voz** (¿se entiende?, ¿acompaña?), **sin voz** (¿se sostiene?) y **en altavoz de móvil**
  (¿queda algo?). Antes, comprobar que los cascos no están en modo llamada. El veredicto apunta segundo y motivo.

| Medible por script | Solo de oído |
|---|---|
| Duración, formato, LUFS, pico, huecos sin declarar, silencios cumplidos, cola | Si gusta y si pega con la emoción |
| Nota colocada en cada marca (lista de notas), tempo dentro del margen | Si la marca **se percibe** |
| Ataques por segundo y notas de melodía en tramos con voz; energía 1-4 kHz | Si la voz se entiende sin esfuerzo |
| Compases idénticos seguidos; motivo completo antes de tiempo | Si cansa o suena a bucle |
| Mismas entradas, mismo archivo; las pistas suman la mezcla | Si el timbre suena pobre y si el final cierra |

## 5. La petición y las preguntas al cliente

Lo técnico de la petición ya está en `sonido-y-mezcla.md` §6. El compositor necesita además **para qué** es cada cosa. Preguntas,
solo las que la petición no conteste:

1. ¿Qué tiene que sentir o entender quien lo ve? En tres palabras, y qué no.
2. ¿Qué momento es el más importante? ¿Cuál puede quedarse sin música?
3. ¿Habrá voz? Audio o tramos en segundos; si no está grabada, guion y duración estimada (las marcas serán provisionales).
4. ¿Qué marcas son exactas y cuáles admiten `margen_s`?
5. ¿Golpes, percusión o efectos: sí, no, o las dos versiones?
6. ¿Se publica sola, con voz, o ambas? ¿Vertical o corto aparte que necesite otro corte?
7. ¿Hay motivo de marca y dónde suena entero?
8. ¿Qué Pieza de la Biblioteca se parece a lo que quieres y qué le cambiarías? (no artistas ni canciones ajenas).

## Propuesta de rol operativo

| Paso | Qué hace | Hecho cuando |
|---|---|---|
| 1. Encargo | Lee la petición y pregunta lo que falte, de una vez | Hay duración, marcas, silencios, voz (o «sin voz») y carácter |
| 2. Spotting | Ve el vídeo o el guion; a cada marca le da tipo e intención y decide dónde no hay música | Cada tramo tiene función y capas; la persona no ha vetado ninguno |
| 3. Plan musical | Motivo, compás, BPM por tramo, registro libre para la voz, final | El JSON pasa la comprobación del plan antes de generar audio |
| 4. Composición | Genera 2 variantes que cambien en una cosa declarada | Salen audio, pistas separadas y lista de notas con semilla |
| 5. Medidas | Script | Todo en verde; lo que falla no se ofrece |
| 6. Autorrevisión | Compara lista de notas y espectrograma con el plan; **no puede oír y lo dice** | Cada marca y silencio tiene su comprobación anotada |
| 7. Escucha | La persona, ciega y con vídeo | Elige o rechaza, con segundo y motivo |
| 8. Entrega | WAV, pistas, Ficha y marcas usadas, por `gvsd` | El cliente puede regenerarla e identificar la versión de marcas |

### Plantilla de plan musical

`duracion_s`, `marcas`, `silencios`, `margen_s` y `medidas` son lo que manda el cliente; `voz` y `plan` se añaden aquí.

```json
{
  "id": "P-ghffwg", "version_marcas": "1",
  "duracion_s": 70.4, "margen_s": 0.3,
  "marcas": [
    {"id": "balanza1", "segundo": 9.9, "intencion": "primera balanza, torcida", "tipo": "giro", "exacta": false}
  ],
  "silencios": [{"desde_s": 42.4, "hasta_s": 44.8, "entrada": "cola"}, {"desde_s": 58.8, "hasta_s": 59.9, "entrada": "cola"}],
  "voz": [],
  "caracter": {"estilo": "vals lento y limpio", "instrumentos": ["arpegio", "caja de música"], "prohibido": ["batería", "golpes", "efectos"]},
  "medidas": {"lufs": -14, "tolerancia_lufs": 1, "pico_dbtp": -1, "hz": 48000, "canales": 2, "cola_db": -50},
  "plan": {
    "compas": "3/4", "bpm_base": 92, "tonalidad": "Do mayor", "semilla": 1,
    "motivo": {"notas": ["mi", "sol", "la", "sol", "do"], "entero_desde": "resolucion"},
    "tramos": [
      {"desde_s": 0, "hasta_s": 9.9, "compases": 5, "bpm": 90.9, "funcion": "frase y espejo", "capas": ["arpegio", "caja", "bajo"]}
    ]
  }
}
```

(Ejemplo recortado: falta el resto de marcas y tramos, incluida la marca `resolucion`.)

### Qué comprueba un script

Del **plan**: marcas en orden y dentro de la duración; silencios sin solaparse; tramos que cubren todo sin huecos; cada marca con
un tramo o un pulso a menos de `margen_s` (0,05 s si es `exacta`); `60 × compases × pulsos / duración del tramo` coincide con
`bpm`, y este a ±6 % del base.
Del **resultado**: duración a ±0,05 s; medidas; cada silencio declarado por debajo de −50 dB (con `entrada: cola`, sin ataques
nuevos y bajando) y ningún otro hueco; cola final; sin ataques de melodía dentro de `voz`; como mucho 2 ataques por segundo
ahí; aviso si hay compases de melodía iguales seguidos; suma de pistas igual a la mezcla; `version_marcas` en la Ficha.
Cada regla, con un test que falle sin ella. Los umbrales son [C] y se ajustan con las Escuchas.

## No encontrado y sin comprobar (2026-12-23)

- Cifra de sílabas por segundo del español; estudio sobre música instrumental y comprensión de locución **en español**.
- Norma de importancia de bandas del habla (ANSI S3.5): no abierta. Las bandas en Hz de la sección 2 son de partida.
- Fuente de oficio sobre motivos, desarrollo sin bucle y finales: solo resultados de buscador; lo escrito es [C].
- Guía de NPR sobre música bajo narración (no respondió) y una de R. Hoffmann sobre mezcla bajo diálogo (404).
- Nada de esto se ha oído ni probado en el código; no hay estudio sobre qué hace «pobre» a una síntesis, solo oficio.

## Fuentes (abiertas el 2026-12-23)

1. [Art of Composing: how to spot a film](https://artofcomposing.com/how-to-spot-a-film)
2. [C. Many, Picture Scoring, Music Technology, 1988](https://www.muzines.co.uk/articles/picture-scoring/2220)
3. [Scharenborg y Larson, música, letra y reconocimiento de palabras](https://arxiv.org/pdf/1803.05058)
4. [Elliott y Theunissen, modulaciones e inteligibilidad](https://pmc.ncbi.nlm.nih.gov/articles/PMC2639724)
5. [Coupé y otros, Science Advances 2019](https://pmc.ncbi.nlm.nih.gov/articles/PMC6984970/)
6. [ThinkSpace: how to underscore](https://thinkspace.ac.uk/blog/blog-how-to-underscore/)
7. [Sound On Sound: 20 tips on synth programming](https://www.soundonsound.com/sound-advice/20-tips-synth-programming)
8. [MusicRadar: consejos de síntesis](https://www.musicradar.com/news/celebrating-60-years-of-the-synth-the70s)
9. [Hennig y otros, fluctuaciones rítmicas, PLOS ONE 2011](https://pmc.ncbi.nlm.nih.gov/articles/PMC3202537/)
10. [Senn y otros, microtiming y groove](https://pmc.ncbi.nlm.nih.gov/articles/PMC5050221/): cuantizado y original puntúan parecido; exagerado, peor
11. [J. O. Smith, CCRMA: Freeverb](https://ccrma.stanford.edu/~jos/pasp/Freeverb.html)
12. [ACE-Step 1.5, Tutorial](https://raw.githubusercontent.com/ace-step/ACE-Step-1.5/HEAD/docs/en/Tutorial.md)
13. [ITU-R BS.1534-3](https://www.itu.int/dms_pubrec/itu-r/rec/bs/R-REC-BS.1534-3-201510-I!!PDF-E.pdf)
