# P-a3dayv: 18 s para la muestra de tráiler del faro

Petición de `galivelop-video-generator` (GVV-32), GVMG-87. Texto completo y marcas: `gvsd show P-a3dayv`. Aceptada en Q-84. 100 por minuto, primer pulso en el 0, sin voz,
WAV 48 kHz y 24 bits, sin limitador, -1 dBTP o menos, huella de las marcas `f9073867`.

## Pasos

1. [x] Dos candidatas de percusión, metal y cuerda (2026-12-29). Descartadas tras la Escucha.
2. [x] Dos candidatas con instrumentos de viento y su vídeo de guía (`prototipo/faro_trailer.py`, 2026-12-29).
3. [x] Escucha (2026-12-29), la persona, literal: «me quedo con candidata 2»: `viento-2`, la luminosa.
4. [x] Encargo y entrega en `encargos/`, sellada (`vale`). Al entregar se dice que va sin percusión, contra lo que pedía la Petición, por decisión de la persona.
   El fondo que se apaga antes de tiempo es de `viento-1`, descartada.

## Lo que dijo la persona (2026-12-29)

«los sonidos son muy tarkor... quiero que no se mezclen las tematicas... probar con algunos instrumentos de viento». Las dos primeras sonaban a Tarkor (el tema de
tambores de guerra de otro proyecto). Fuera tambores, maza, bombo, tronco y yunques; las dos primeras siguen en `.../escuchas/video/faro-trailer/`.

## Dirección (2026-12-29)

Decidida por el agente, sin consulta web. Solo viento grabado (VSCO 2 CE, CC0): tuba, trombón, trompa, fagot, clarinete, oboe y flauta. Los golpes son acordes secos.

| | Candidata `viento-1`: oscura, re menor | Candidata `viento-2`: clara, re mayor |
|---|---|---|
| Fondo (0 s) | sirena de niebla en re (tuba, trombón, trompa); desde 3,6, fagot y clarinete graves | sirena en la (tuba, trombón, trompa); desde 3,6, clarinete |
| 4,8 · 9,6 · 10,8 | acordes secos de tuba, trombón, trompas y fagot, creciendo | lo mismo, con oboe y flauta arriba |
| 7,2 a 13,2 | fagot en cada pulso y clarinete a contratiempo; las trompas crecen | clarinete en corcheas, fagot en cada pulso, oboe a contratiempo al final; las trompas crecen |
| 12 | el acorde más grande, seco y sostenido, con un mi bemol que roza | el más grande, en re mayor, hasta la flauta aguda |
| 14,4 | acorde en re menor que se apaga hasta el 18 | acorde en re mayor que se apaga hasta el 18 |

Silencio del 13,2 al 14,4: cero digital (lo de antes baja en 60 ms y acaba en el 13,2; el final se toca aparte). Desde el 16 el final baja además por un fundido hasta el
18. Golpes y paso van adelantados 22 ms, lo que tarda un viento en hablar, para que el ataque caiga en su marca.

## Candidatas (2026-12-29)

En `~/.local/share/galivelop-audio/escuchas/video/faro-trailer-viento/`: `viento-1.wav` y `viento-2.wav` con su ficha JSON, `stems/` y, para elegir,
`escucha/viento-1.mp4` y `escucha/viento-2.mp4` (la misma guía visual).

| Medido en los WAV | `viento-1` | `viento-2` |
|---|---|---|
| Duración | 18,000 s | 18,000 s |
| Pico real / volumen | -1,30 dBTP / -21,7 LUFS | -1,30 dBTP / -20,0 LUFS |
| Ataques (4,8 · 7,2 · 9,6 · 10,8 · 12 · 14,4) | 4,788 · 7,211 · 9,612 · 10,806 · 12,002 · 14,399 | 4,792 · 7,203 · 9,594 · 10,799 · 12,010 · 14,399 |
| Del 13,2 al 14,4 | cero | cero |
| Cada golpe frente al de 12 (0,4 s) | -11,4 · -8,7 · -5,5 · -4,9 · 0 · -2,0 dB | -10,4 · -8,3 · -5,8 · -4,5 · 0 · -2,0 dB |
| Fondo frente al de 12 (0,5 a 4,5 s) | -17,8 dB | -18,1 dB |

Sin comprobar: nadie las ha escuchado, ni en cascos ni en la tele; `comprobador.py` no se ha pasado. El medidor marca como dudosa la afinación de dos tomas
(tuba F0 y clarinete corto F3).
