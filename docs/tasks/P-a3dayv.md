# P-a3dayv: 18 s para la muestra de tráiler del faro

Petición de `galivelop-video-generator` (GVV-32), GVMG-87. Texto completo y marcas: `gvsd show P-a3dayv`. Aceptada en Q-84. 100 por minuto, primer pulso en el 0, sin voz,
WAV 48 kHz y 24 bits, sin limitador, -1 dBTP o menos, huella de las marcas `f9073867`.

## Pasos

1. [x] Dos candidatas con instrumentos grabados y su vídeo de guía (`prototipo/faro_trailer.py`, 2026-12-29).
2. [ ] Escucha de la persona: elige una o pide cambios.
3. [ ] Encargo, sello y entrega de la elegida.

## Dirección (2026-12-29)

Decidida por el agente por convención del género (tráiler de tensión contenida): fondo grave casi inaudible, golpes de percusión grave que ganan capas, un ostinato que
entra y aprieta, el golpe más grande justo antes de un silencio en seco y un último golpe que se deja morir. Sin consulta web: son convenciones de memoria, sin fuentes
comprobadas. Nada agudo lleva la voz principal; el yunque solo marca golpes.

| | Candidata 1: tambores | Candidata 2: metal y cuerda |
|---|---|---|
| Fondo (0 s) | redoble de bombo muy suave; contrabajo con arco en re y chelos en la | redoble más suave; contrabajo en la con un si bemol de chelos que roza |
| 4,8 | maza y bombo | trombones y tuba, bombo y gong suave |
| 7,2 a 13,2 | tambores de mano, marco apagado, maza suave y palos; contrabajo pellizcado | chelos pellizcados en ostinato, marco apagado y bombo |
| 9,6, 10,8 | maza y bombo, creciendo | trombones y tuba que suben, bombo y yunque |
| 12 | maza, bombo, palos, marco y gong | acorde largo que roza, bombo, maza, gong y yunque |
| 14,4 | maza, bombo y gong suave | trombones y tuba en re, bombo y gong |

Silencio del 13,2 al 14,4: cero digital (lo de antes baja en 60 ms y acaba en el 13,2; el final se toca aparte). Desde el 16 el golpe final baja además por un fundido
hasta el 18. Bancos: VSCO 2 CE y VCSL (CC0).

## Candidatas (2026-12-29)

En `~/.local/share/galivelop-audio/escuchas/video/faro-trailer/`: `faro-1.wav` y `faro-2.wav` con su ficha JSON, `stems/` y, para elegir, `escucha/faro-1.mp4` y
`escucha/faro-2.mp4` (faro, niebla y lo que pasa en cada marca).

| Medido | Candidata 1 | Candidata 2 |
|---|---|---|
| Duración | 18,000 s | 18,000 s |
| Pico real / volumen | -1,32 dBTP / -20,5 LUFS | -1,31 dBTP / -19,4 LUFS |
| Ataques (4,8 · 7,2 · 9,6 · 10,8 · 12 · 14,4) | 4,802 · 7,202 · 9,602 · 10,801 · 12,001 · 14,399 | 4,802 · 7,201 · 9,601 · 10,801 · 12,001 · 14,399 |
| Del 13,2 al 14,4 | cero | cero |
| Cada golpe frente al de 12 (0,4 s) | -10,0 · -8,5 · -5,9 · -4,1 · 0 · -3,0 dB | -8,7 · -10,3 · -7,2 · -5,7 · 0 · -4,6 dB |
| Fondo frente al de 12 (0,5 a 4,5 s) | -23,5 dB | -24,7 dB |

`comprobador.py`, con un Encargo provisional (familia `tambores`, seis marcas a ±0,03 s y silencio `cero`; fuera de `encargos/`): «vale» las dos, procedencia sin mirar.

Sin comprobar: nadie las ha escuchado, ni en cascos ni en la tele. El fondo es muy bajo, como pide la Petición; en la tele puede no oírse.
