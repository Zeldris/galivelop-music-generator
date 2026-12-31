#!/usr/bin/env python3
"""La orquesta épica muestreada de GVMG-94: secciones de metal, cuerdas, timbales, platos, gong y tambores, para `hueste.py` y `leyenda.py`.

  python3 orquesta.py comprobar [--base <carpeta>]
  python3 orquesta.py demo --salida <carpeta> [--base <carpeta>]

Cómo se usa, dentro de la imagen (hace falta `sfizz_render`; se monta la carpeta `prototipo` entera, como en `apertura.make`):

    voces = {"tema": {"instrumento": "trompas", "notas": [(62, 0.0, 1.5, 104)], "db": 0, "posicion": -0.3, "niveles": [(0, -6), (1.5, 0)]}}
    golpes = [("gong", 100, 0.0, 0.0, 0.0), ("platos en crescendo", 96, 4.0, 0.3, 0.0)]
    estereo, usadas = orquesta.play(base, carpeta, voces, golpes, frames)

- **Voz:** `notas` son `(nota, segundo, duración, fuerza)`; la nota es la que suena, en MIDI (do central = 60), y la fuerza va de 1 a 127. `db`, `posicion`
  (-1 izquierda, 1 derecha) y `niveles` ([(segundo, dB)], en línea recta) son opcionales. Los nombres y su registro útil, en `INSTRUMENTS`.
- **Golpe:** `(tambor, fuerza, segundo, posición, distancia)`, con la distancia de 0 (aquí) a 1 (lejos). Los nombres, en `HITS`. En los que se llaman «en crescendo»
  el segundo es el de la **llegada**: la subida empieza antes, y lo que caiga antes de 0 se corta con una entrada suave.
- **Timbales:** son voces (tienen nota). El golpe suena entero, dure lo que dure la nota; el redoble dura lo escrito.
- **Notas largas:** cada músico respira (enlaza otra toma) cuando se acaba la suya, y no todos a la vez: no hay duración máxima. Al enlazar, dos músicos pueden
  coincidir en una toma, cada uno por un sitio de ella; al atacar la nota, no.
- **Ataques:** en las cortas (stac, spiccato y el golpe de timbal) cada toma se adelanta lo que tarda en subir, y el golpe se oye en el segundo escrito, con ±15 ms y los
  5-25 ms que se retrasan los músicos que siguen al primero. Una nota a menos de unos 0,15 s del principio puede llegar tarde: nadie entra antes de 0. Las sostenidas **no**
  se adelantan: llegan a la mitad de su nivel unos 35-70 ms después de lo escrito (metales, chelos y contrabajos), 100-140 (violas y los trémolos de violín, viola y chelo) o
  220 (violines), y alguna toma suave de violín o viola, hasta 600.
- **Sección entera:** en todo su registro, menos trompas 63-65 (3 músicos de 6), trompetas 52 y 86 y trombones 34 y 55 (2 de 4): ahí no hay más tomas cerca.
- **Bancos:** si falta alguna muestra de lo pedido, `play` no toca y dice cuál.
- **Devuelve** `estereo`, float64 de `(frames, 2)` a 48 kHz, sin normalizar ni limitar: puede pasar de 1, y el nivel final lo pone quien la usa. Lo que siga sonando en
  `frames` queda cortado: el fundido, también. `usadas` es {nombre: ["<id del banco>/…"]}, como en `eco.py`; lo cruza `procedencia.py`.
- `play` se puede llamar varias veces (voces por un lado, golpes por otro): la escala es siempre la misma. Con la misma `facts` no se vuelve a medir nada.

La afinación de cada muestra se mide al usarla (`measure`) y se corrige; la octava es la medida, no la del nombre del archivo.
"""
import argparse
import contextlib
import json
import os
import random
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))     # dentro de la imagen se corre con -I
import eco  # noqa: E402
import sonido  # noqa: E402
import tribu  # noqa: E402

RATE = sonido.RATE
NOTE = r"_(?P<nota>[A-G]#?\d)_v(?P<capa>\d)"
HORNS, TROMBONES = [("campana", 350, -1.5, 0.8)], [("campana", 2800, -3.0, 0.8), ("agudos", 6000, -4.0, 0.7)]
TRUMPETS, BOWS = [("campana", 3200, -3.0, 0.8), ("agudos", 7000, -2.0, 0.7)], [("campana", 3200, -2.0, 0.8), ("agudos", 8000, -3.0, 0.7)]


def tool(folder, pattern, layers, reach, notes, players, spread, attack, release, cut, eq, hall, end=r"[_.].*wav$", **more):
    """Una fila de la tabla. `players`: músicos que se superponen; `spread`: cuánto se abren a cada lado; `attack` y `release`, en segundos."""
    return {"banco": "vsco2", "carpeta": folder, "patron": pattern + end, "capas": layers, "octava": 12, "lejos": reach, "registro": notes, "musicos": players,
            "apertura": spread, "ataque": attack, "caida": release, "corte": cut, "eq": eq, "sala": hall, "corta": False, **more}


# La octava (+12: el banco llama C3 al do central), medida el 2026-12-31 en las 598 muestras con nota; el registro, hasta donde hay músicos distintos a `lejos` semitonos o menos.
# sala: (cuál, dB). corta: la nota no se sostiene.
SHORT = {"corta": True}
INSTRUMENTS = {
    "trompas": tool("Brass/F Horn/sus", NOTE, ["1", "2", "3"], 5, (34, 65), 6, 0.35, 0.012, 0.35, 60, HORNS, ("grande", -9)),
    "trompas cortas": tool("Brass/F Horn/stac", NOTE, ["1", "2", "3"], 4, (34, 64), 6, 0.35, 0.004, 0.2, 60, HORNS, ("grande", -9), **SHORT),
    "trompetas": tool("Brass/Trumpet/sus", NOTE, ["1", "3"], 4, (52, 86), 4, 0.25, 0.01, 0.3, 140, TRUMPETS, ("grande", -10)),
    "trompetas cortas": tool("Brass/Trumpet/stac", NOTE, ["1", "2", "3"], 4, (52, 86), 4, 0.25, 0.003, 0.2, 140, TRUMPETS, ("grande", -10), **SHORT),
    "trombones": tool("Brass/Tenor Trombone/sus", NOTE, ["2", "3"], 4, (34, 67), 4, 0.3, 0.012, 0.35, 70, TROMBONES, ("grande", -9)),
    "trombones cortos": tool("Brass/Tenor Trombone/stac", NOTE, ["1", "2", "3", "4"], 4, (34, 67), 4, 0.3, 0.004, 0.2, 70, TROMBONES, ("grande", -9), **SHORT),
    "tuba": tool("Brass/Tuba/sus", NOTE, ["2", "3"], 5, (29, 58), 2, 0.12, 0.012, 0.35, 38, [("campana", 220, -2.0, 0.8)], ("grande", -11)),
    "tuba corta": tool("Brass/Tuba/stac", NOTE, ["1", "2"], 5, (29, 58), 2, 0.12, 0.004, 0.2, 38, [("campana", 220, -2.0, 0.8)], ("grande", -11), **SHORT),
    "violines": tool("Strings/Violin Section/susVib", NOTE, ["1", "2"], 3, (55, 88), 2, 0.3, 0.07, 0.4, 160, BOWS, ("corta", -12)),
    "violines trémolo": tool("Strings/Violin Section/Trem", NOTE, ["1", "2"], 4, (55, 88), 2, 0.3, 0.05, 0.3, 160, BOWS, ("corta", -12)),
    "violines spiccato": tool("Strings/Violin Section/Spic", NOTE, ["1", "2"], 3, (55, 88), 2, 0.3, 0.003, 0.25, 160, BOWS, ("corta", -12), **SHORT),
    "violas": tool("Strings/Viola Section/susvib", NOTE, ["1", "2"], 3, (48, 84), 2, 0.3, 0.07, 0.4, 110, BOWS, ("corta", -12)),
    "violas trémolo": tool("Strings/Viola Section/trem", NOTE, ["1", "2"], 4, (48, 84), 2, 0.3, 0.05, 0.3, 110, BOWS, ("corta", -12)),
    "violas spiccato": tool("Strings/Viola Section/spic", NOTE, ["1", "2"], 3, (48, 84), 2, 0.3, 0.003, 0.25, 110, BOWS, ("corta", -12), **SHORT),
    "chelos": tool("Strings/Cello Section/susvib", NOTE, ["1", "3"], 4, (36, 76), 2, 0.25, 0.05, 0.4, 60, BOWS, ("corta", -12)),
    "chelos trémolo": tool("Strings/Cello Section/trem", NOTE, ["1", "2"], 4, (36, 76), 2, 0.25, 0.04, 0.3, 60, BOWS, ("corta", -12)),
    "chelos spiccato": tool("Strings/Cello Section/spic", NOTE, ["1", "2"], 4, (36, 76), 2, 0.25, 0.003, 0.25, 60, BOWS, ("corta", -12), **SHORT),
    "contrabajos": tool("Strings/Solo Contrabass/SusVib", NOTE, ["1", "3"], 4, (28, 57), 3, 0.12, 0.05, 0.4, 36, [("bajos", 90, -2.0, 0.7)], ("corta", -15)),
    "contrabajos trémolo": tool("Strings/Solo Contrabass/Trem", NOTE, ["1", "2"], 5, (28, 57), 2, 0.12, 0.04, 0.3, 36, [], ("corta", -15)),
    "contrabajos spiccato": tool("Strings/Solo Contrabass/Spic", NOTE, ["1", "3"], 4, (28, 57), 3, 0.12, 0.003, 0.3, 36, [], ("corta", -15), **SHORT),
    # Sin nota en el nombre: la altura medida de cada parche es su modo principal (los otros están a 1,5 y 2 veces: 6,5-7,5 y 11-12 semitonos por encima).
    "timbales": tool("Percussion/Timpani", r"^(?P<cual>Timpani\d_Hit)_v(?P<capa>\d)_rr\d", ["3", "4"], 4, (38, 57), 1, 0, 0.002, 0.5, 45, [], ("grande", -9),
                     raices={"Timpani1_Hit": 41.46, "Timpani2_Hit": 46.82, "Timpani3_Hit": 49.50, "Timpani4_Hit": 52.45, "Timpani5_Hit": 54.60}, armonicos=0, entera=True, corta=True),
    "redoble de timbales": tool("Percussion/Timpani/Rolls", r"^(?P<cual>Timpani\d_Roll_v(?P<capa>\d))", ["3", "5"], 4, (38, 56), 1, 0, 0.03, 0.35, 45, [], ("grande", -9),
                                raices={"Timpani1_Roll_v3": 41.62, "Timpani2_Roll_v3": 47.49, "Timpani2_Roll_v5": 47.55, "Timpani3_Roll_v3": 49.44, "Timpani3_Roll_v5": 49.36,
                                        "Timpani4_Roll_v3": 52.08}, armonicos=0),        # los otros dos (T1 y T4, v5) se van 30-50 cents a mitad del redoble
    "didyeridú": tool("Aerophones/Lip Aerophones/Didgeridoo", r"^Didgeridoo1_(?P<cual>Sus(?P<capa>[28]))_Main", ["2", "8"], 5, (33, 42), 2, 0.2, 0.15, 0.5, 45,
                      [("campana", 1200, -3.0, 0.7)], ("corta", -14), raices={"Sus2": 37.10, "Sus8": 37.42}, banco="vcsl"),
}
# Tomas que tiene cada uno con los bancos enteros (los commits de `sonido.BANKS`): con menos, una sección saldría con menos músicos sin que nadie lo dijera.
TAKES = {"trompas": 27, "trompas cortas": 53, "trompetas": 20, "trompetas cortas": 65, "trombones": 20, "trombones cortos": 56, "tuba": 14, "tuba corta": 61,
         "violines": 22, "violines trémolo": 21, "violines spiccato": 35, "violas": 26, "violas trémolo": 24, "violas spiccato": 48, "chelos": 27,
         "chelos trémolo": 25, "chelos spiccato": 50, "contrabajos": 26, "contrabajos trémolo": 15, "contrabajos spiccato": 38, "timbales": 18,
         "redoble de timbales": 6, "didyeridú": 2}
# Tomas sin una altura clara (los dos métodos con que se midieron no coinciden, o se salen de los 60 cents): no se tocan.
AVOID = {"Tuba3_stac_A#0_v2_rr3_Sum.wav", "Tuba3_stac_A#1_v1_rr1_Sum.wav", "Tuba3_stac_F1_v1_rr1_Sum.wav", "BKCtbss_Trem_E0_v1_rr1.wav"}
# Cortas que suben en dos golpes o con un escalón a media subida: no hay un instante del ataque, y se irían de 16 a 71 ms del segundo escrito.
AVOID |= {"MOHorn_stac_D2_v1_rr1.wav", "Sum_SHTrumpet_stac_A2_v3_rr2.wav", "VlnEns_Spic_C4_v1_rr1.wav", "VlnEns_Spic_B4_v1_rr1.wav", "VlnEns_Spic_D3_v2_rr1.wav",
          "VlnEns_Spic_G2_v1_rr2.wav", "VlnEns_Spic_G2_v2_rr1.wav", "spic_E3_v2_RR2.wav", "spic_B3_v2_RR2.wav", "BKCtbss_Spic_G0_v3_rr2.wav",
          "BKCtbss_Spic_G0_v1_rr1.wav", "BKCtbss_Spic_F#0_v3_rr1.wav", "BKCtbss_Spic_C1_v3_rr1.wav", "VlnEns_Spic_D3_v1_rr1.wav", "VlnEns_Spic_F#3_v1_rr1.wav",
          "VlnEns_Spic_G4_v1_rr1.wav", "VlnEns_Spic_A3_v2_rr1.wav"}
MISNAMED = {"trem_B2_v2_1.wav": -12}                # chelos: suena un si una octava más abajo de lo que dice (y falta el `B1_v2`)
DETUNE = (4, -5, 8, -8, 12, -11)                    # cents de cada músico: entre 4 y 12, y la media se queda en la nota
ENTRY = (0.005, 0.025)                              # s que tardan en entrar los que siguen al primero
JOIN_S, DEEP_S = 0.5, 0.3                           # al respirar: lo que se cruzan las dos tomas y lo que se salta del ataque de la nueva
LAYER_COST = 2.5                                    # semitonos que vale coger la toma de otra capa en vez de una nota vecina
BODY_DB, VOICE_DB, HIT_DB = -32.0, 14.0, -13.0      # cada nota suena en sfizz a BODY_DB (sin saturar) y luego sube; los golpes salen con cuerpo 1
KEYS = 120                                          # parches por pasada de sfizz: cada uno ocupa una tecla

TENOR = "vsco2/VSCO 1 Percussion/drums/tenor/"
TENOR_LAYERS = (("ppp", "pp", "p"), ("mp", "mf"), ("f", "ff"), ("fff",))
DRUMS = {**tribu.DRUMS,
         "tenor agudo": (TENOR + "tenor_higher", "tenorH_", TENOR_LAYERS, -3, 6000), "tenor grave": (TENOR + "tenor_lower", "tenor_", TENOR_LAYERS, -2, 6000),
         "freno": ("vcsl/Idiophones/Struck Idiophones/Brake Drum", "BrakeDrum1_Hammer_", (("v1",), ("v2",), ("v3",)), -9, 9000)}
CYMBALS, GONG = "vsco2/VSCO 1 Percussion/varMetal/Cymbals/", "vsco2/VSCO 1 Percussion/varMetal/Gong"
# Metal que se deja sonar: carpeta, tomas de cada capa (de suave a fuerte), dB, paso alto en Hz, segundos desde el golpe (o la llegada) y si crece hasta llegar.
METAL = {
    "platos": (CYMBALS + "clash", (("crash_hit_mp_loose",), ("crash_hit_ff_loose",), ("crash_hit_fff_loose", "crash_hit_fff_loose_2")), -4, 200, 6.5, False),
    "platos cortos": (CYMBALS + "clash", (("crash_hit_ff_tight", "crash_hit_ff_verytight"),), -5, 200, 2.5, False),
    "plato suspendido": (CYMBALS + "susp", (("susp_hit_softmall_mp",), ("susp_hit_softmall_f",), ("susp_hit_softmall_ff",)), -7, 150, 5.0, False),
    "platos en crescendo": (CYMBALS + "susp", (("susp_hit_softmall_roll2_cresc",), ("susp_hit_softmall_roll3_ff",)), -6, 150, 4.0, True),
    "gong": (GONG, (("gong_hit_mp", "gong_hit_mp-mf"), ("gong_hit_f", "gong_hit_mf"), ("gong_hit_ff",), ("gong_hit_fff",)), -2, 35, 12.0, False),
    "gong en crescendo": (GONG, (("gong_roll_medium_f",), ("gong_roll_medium_ff",)), -4, 35, 8.0, True),
}
HITS = (*DRUMS, *METAL)


@contextlib.contextmanager
def own_tables():
    """La tabla y los tambores de aquí, en `sonido` y `tribu` solo mientras se usan. «trombones» y «tuba» no son los de `tribu.py`."""
    instruments, drums = dict(sonido.INSTRUMENTS), dict(tribu.DRUMS)
    sonido.INSTRUMENTS.update(INSTRUMENTS)
    tribu.DRUMS.update(DRUMS)
    try:
        yield
    finally:
        for table, before in ((sonido.INSTRUMENTS, instruments), (tribu.DRUMS, drums)):
            table.clear()
            table.update(before)


# --- Qué toma toca cada músico -------------------------------------------------------------------------------------------------------------------

def takes(base, name):
    """[(altura real, capa, archivo)] del instrumento."""
    spec = INSTRUMENTS[name]
    if "raices" not in spec:
        with own_tables():
            return [(root + MISNAMED.get(path.name, 0), layer, path) for root, layer, path in sonido.samples(base, name) if path.name not in AVOID]
    found, layers = [], spec["capas"]
    for path in sorted((Path(base) / "bancos" / spec["banco"] / spec["carpeta"]).glob("*.wav")):
        m = re.search(spec["patron"], path.name)
        if m and m["cual"] in spec["raices"] and m["capa"] in layers:
            found.append((spec["raices"][m["cual"]], layers.index(m["capa"]), path))
    return found


def layer_of(spec, velocity):
    """La capa de una fuerza, con los mismos cortes que `sonido.sfz`: hasta 40, la más suave."""
    layers = len(spec["capas"])
    return sum(velocity >= round(40 + 60 * i / layers) for i in range(1, layers))


def ranked(found, note, layer, reach):
    """Las tomas a `reach` semitonos o menos, de la más parecida a la menos: cuenta lo que se transporta y si es de otra capa."""
    near = [t for t in found if abs(t[0] - note) <= reach]
    return sorted(near, key=lambda t: (abs(t[0] - note) + LAYER_COST * abs(t[1] - layer), t[0], str(t[2])))


def seats(count, position, spread):
    """Dónde se sienta cada músico: repartidos a lo ancho y con los dos primeros (las tomas más parecidas a la nota) a lados distintos."""
    if count == 1:
        return [position]
    even = [position + spread * (2 * i / (count - 1) - 1) for i in range(count)]
    order = [i for pair in zip(range(count), reversed(range(count))) for i in pair][:count]
    return [min(max(even[i], -1), 1) for i in order]


def shift(note, root, detune, cents):
    """Semitonos que se transporta una toma: hasta la nota, con lo que desafina el músico y sin lo que desafina ella."""
    return note - root + (detune - cents) / 100


def score(name, found, notes, facts_of, position=0.0, seed=sonido.SEED):
    """Lo que toca cada músico: [{archivo, altura, nota, cents, posicion, musicos, fuerza, desde, hasta, enlace}].

    `facts_of(archivo, altura)`: lo que da `measure`. Al entrar en una nota cada músico lleva una toma distinta (a la vez, la misma haría efecto de peine); al repetir la
    nota, las tomas cambian de músico. Si la nota dura más que la toma, que se acorta al subirla, el músico enlaza con la siguiente, y entonces puede coincidir con otro en
    una toma, pero en sitios distintos de ella. `enlace`: 0 al entrar; al respirar, 1 y 2 alternados, para que una toma enlazada consigo misma vaya en otra tecla."""
    spec, turns, out = INSTRUMENTS[name], {}, []
    for index, (note, start, length, velocity) in enumerate(sorted(notes, key=lambda n: (n[1], n[0]))):
        pool = ranked(found, note, layer_of(spec, velocity), spec["lejos"])
        if not pool:
            raise ValueError(f"«{name}» no tiene ninguna toma a {spec['lejos']} semitonos o menos de {sonido.note_name(note)}")
        count = min(spec["musicos"], len(pool))
        pool = pool[:2 * count if spec["corta"] else max(count, 2)]
        turn = turns[note] = turns.get(note, -1) + 1
        rng = random.Random(f"{seed}-{name}-{index}")
        for i, seat in enumerate(seats(count, position, spec["apertura"])):
            at = i + turn * (count if len(pool) > count else 1)
            detune, joined = DETUNE[i] if count > 1 else 0, 0
            begin = start + (rng.uniform(*ENTRY) if i else 0)
            stop = max(start + length + (rng.uniform(0, 0.02) if i else 0), begin + 0.05)
            while True:
                root, _, path = pool[at % len(pool)]
                fact = facts_of(path, root)
                speed = 2 ** (shift(note, root, detune, fact["cents"]) / 12)            # una toma transportada hacia arriba se gasta antes
                if spec["corta"]:
                    begin = max(begin - fact["golpe"] / speed, 0)
                left = (fact["dura"] - (DEEP_S if joined else 0)) / speed
                whole = spec["corta"] or stop - begin <= left
                if not whole and left < 2 * JOIN_S:                     # lo justo para que no se pisen tres tomas
                    raise ValueError(f"«{name}»: {path.name} solo dura {left:.1f} s, no da para enlazar")
                end = stop if whole else begin + left * (1 if joined else rng.uniform(0.7, 1))      # la primera respiración, cada uno cuando le toca
                out.append({"archivo": path, "altura": root, "nota": note, "cents": detune, "posicion": seat, "musicos": count,
                            "fuerza": int(velocity), "desde": begin, "hasta": end, "enlace": joined})
                if whole or stop - (end - JOIN_S) < 0.1:
                    break
                begin, joined, at = end - JOIN_S, joined % 2 + 1, at + 1
    return out


def patches(played, facts, spec, folder):
    """[(texto SFZ, [(tecla, fuerza, inicio, fin)])]: cada toma, con su transporte y su sitio, es una tecla; con más de `KEYS`, otra pasada."""
    rows, passes = {}, []
    for event in played:
        rows.setdefault((str(event["archivo"]), event["nota"], event["cents"], event["posicion"], event["musicos"], event["enlace"]), []).append(event)
    whole = "loop_mode=one_shot " if spec.get("entera") else ""
    for at in range(0, len(rows), KEYS):
        text, notes = [f"<global> amp_veltrack=70 width={round(100 * sonido.WIDTH)} ampeg_release={spec['caida']} {whole}"], []
        for key, ((path, note, detune, seat, count, joined), events) in enumerate(list(rows.items())[at:at + KEYS], 1):
            fact = facts[path]
            by = shift(note, events[0]["altura"], detune, fact["cents"])
            volume = min(BODY_DB - fact["rms"] - count_db(count), 48)
            offset = fact["offset"] + (round(DEEP_S * fact["rate"]) if joined else 0)
            text.append(f"<region> key={key} pitch_keycenter={key} transpose={round(by)} tune={round((by - round(by)) * 100)} volume={volume:.1f} offset={offset} "
                        f"ampeg_attack={JOIN_S if joined else spec['ataque']} pan={round(100 * seat)} sample={os.path.relpath(path, folder)}")
            notes += [(key, e["fuerza"], e["desde"], e["hasta"]) for e in events]
        passes.append(("\n".join(text) + "\n", sonido.damped(sorted(notes, key=lambda n: n[2]))))
    return passes


def count_db(count):
    """Lo que suman `count` músicos distintos: van sin fase común, así que crece la potencia."""
    from math import log10
    return 10 * log10(count)


# --- Dentro de la imagen -------------------------------------------------------------------------------------------------------------------------

def tuning(mono, rate, root, harmonics=12):
    """Cents de una nota respecto a `root`, con 60 de margen, por sus primeros armónicos hasta 4500 Hz: en las graves y cortas, la fundamental sola no basta."""
    import numpy as np
    size = 2 ** 20
    spectrum = np.sqrt(np.abs(np.fft.rfft(mono * np.hanning(len(mono)), size)))       # la raíz, para que no mande un solo armónico
    cents = np.arange(-60, 60.5, 0.5)
    base = 440 * 2 ** ((root - 69 + cents / 100) / 12) * size / rate
    total = sum(np.interp(base * h, np.arange(len(spectrum)), spectrum) for h in range(1, harmonics + 1) if h == 1 or base[-1] * h < 4500 * size / rate)
    return float(cents[int(np.argmax(total))])


def toned(spec, x):
    """El timbre del instrumento en la mezcla: su paso alto y su ecualización."""
    from scipy.signal import butter, sosfilt
    x = sosfilt(butter(2, spec["corte"], "high", fs=RATE, output="sos"), x, axis=0)
    for eq in spec["eq"]:
        x = sosfilt(sonido.biquad(*eq), x, axis=0)
    return x


def measure(path, root, harmonics=12, spec=None):
    """De una toma: `cents` (desafinación), `rms` de su cuerpo (estrechado como en la mezcla), `offset` (dónde empieza a sonar de verdad), `dura`, sus segundos
    útiles desde ahí, y `golpe`, los que tarda en llegar a la mitad de su pico, que es cuando se oye el ataque (con el timbre de
    `spec`, si se da). Los tres, a la velocidad del archivo.

    `harmonics`: cuántos armónicos dan la altura; 0, no se mide (un timbal no los tiene: su altura va en `raices`). Los arcos suaves tardan hasta medio segundo en llegar a su nivel: se entra cuando están a 6 dB de él, y el ataque lo pone el SFZ."""
    import numpy as np
    rate, x = sonido.load(path)
    x = x if x.shape[1] == 2 else np.repeat(x[:, :1], 2, 1)
    middle, side = x.mean(1), (x[:, 0] - x[:, 1]) / 2 * sonido.WIDTH
    power, window = middle ** 2 + side ** 2, int(0.02 * rate)
    total = np.concatenate([[0], np.cumsum(power)])
    smooth = (total[window:] - total[:-window]) / window
    onset = int(np.argmax(np.abs(middle) > 0.02 * np.abs(middle).max()))
    usual = np.median(smooth[onset:onset + 2 * rate])
    late = int(np.argmax(smooth[onset:] > usual / 4)) if len(x) > 3 * rate else 0
    start = max(onset - int(0.002 * rate), 0) if late < 0.06 * rate else onset + min(late, rate // 2)
    body = power[start:start + int(0.4 * rate)]
    level = float(body[:max(len(body), 1)].mean())
    loud = np.nonzero(smooth[start:] > level / 10 ** 0.8)[0]
    dura = (loud[-1] if len(loud) else 0) / rate
    near = max(int(0.01 * rate), 1)
    first = np.stack([middle + side, middle - side], 1)[start:start + rate]
    first = np.concatenate([[0], np.cumsum(((toned(spec, first) if spec else first) ** 2).mean(1))])
    attack = first[near:] - first[:-near]
    strike = (int(np.argmax(attack > attack.max() / 4)) + near // 2) / rate
    cents = 0.0
    if harmonics:
        part = middle[start + int(0.05 * rate):start + int(min(max(dura, 0.25), 1.5) * rate)]
        cents = tuning(part, rate, root, harmonics)
    return {"cents": cents, "rms": round(float(10 * np.log10(level + 1e-12)), 2), "offset": start, "dura": round(float(dura), 3), "golpe": round(strike, 4), "rate": rate}


def voice(base, folder, tag, name, notes, frames, facts, used, position=0.0, seed=sonido.SEED):
    """Una voz seca, float64 y a la escala de la orquesta."""
    import numpy as np
    spec, folder = INSTRUMENTS[name], Path(folder)

    def facts_of(path, root):
        if str(path) not in facts:
            facts[str(path)] = measure(path, root, spec.get("armonicos", 12), spec)
        return facts[str(path)]
    found = takes(base, name)
    played = score(name, found, notes, facts_of, position, seed)
    out = np.zeros((frames, 2))
    for event in played:
        used.setdefault(name, set()).add(str(event["archivo"].relative_to(Path(base) / "bancos")))
    for turn, (text, events) in enumerate(patches(played, facts, spec, folder)):
        stem = folder / f"{tag}-{turn}"
        files = {kind: stem.with_name(f"{stem.name}.{kind}") for kind in ("sfz", "mid", "wav")}
        files["sfz"].write_text(text)
        files["mid"].write_bytes(sonido.write_midi(events))
        subprocess.run(["sfizz_render", "--sfz", files["sfz"], "--midi", files["mid"], "--wav", files["wav"], "-s", str(RATE), "-q", "10", "-p", "256"],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        _, x = sonido.load(files["wav"])
        files["wav"].unlink()
        top = np.abs(x).max()
        if not 1e-4 < top < 0.99:
            raise SystemExit(f"«{name}» ({tag}) {'satura en sfizz' if top >= 0.99 else 'no suena'}")
        out[:len(x)] += x[:frames]
    return toned(spec, out) * 10 ** (VOICE_DB / 20)


def hall():
    """La sala grande: 35 ms de prerretardo, unos reflejos y una cola de unos 2,5 s que se oscurece. Nada por debajo de 150 Hz, y energía 1: su nivel es el que se pide."""
    import numpy as np
    from scipy.signal import butter, sosfilt
    rng, n = np.random.default_rng(sonido.SEED + 1), int(3.6 * RATE)
    t, ir, wait = np.arange(n) / RATE, np.zeros((n, 2)), 0.035
    for low, high, seconds in ((150, 500, 2.6), (500, 2000, 2.5), (2000, 6000, 1.7)):
        ir += sosfilt(butter(2, [low, high], "band", fs=RATE, output="sos"), rng.standard_normal((n, 2)), axis=0) * (10 ** (-3 * t / seconds))[:, None]
    ir *= np.clip((t - wait) / 0.05, 0, 1)[:, None]
    ir /= np.sqrt((ir ** 2).sum(0))
    for side, times in enumerate(((0.0353, 0.0487, 0.0641, 0.0823), (0.0379, 0.0523, 0.0677, 0.0871))):
        for k, at in enumerate(times):
            ir[int(at * RATE), side] += 0.22 * 0.8 ** k * (-1) ** k
    ir = sosfilt(butter(6, 190, "high", fs=RATE, output="sos"), sosfilt(butter(1, 5500, "low", fs=RATE, output="sos"), ir, axis=0), axis=0)
    return ir / np.sqrt((ir ** 2).sum(0))


def rooms():
    import numpy as np
    small = sonido.room()
    return {"grande": hall(), "corta": small / np.sqrt((small ** 2).sum(0))}


def metal_hit(path, cut, seconds, rising):
    """(toma a 48 kHz con el pico de su nivel a 1, muestra del golpe o de la llegada). Sin redondear: un plato no aguanta la saturación de `tribu.one_hit`."""
    import numpy as np
    from scipy.signal import butter, resample_poly, sosfilt
    rate, x = sonido.load(path)
    x = resample_poly(x, RATE // 100, rate // 100, axis=0) if rate != RATE else x
    x = sosfilt(butter(2, cut, "high", fs=RATE, output="sos"), x, axis=0)
    window = int((0.1 if rising else 0.05) * RATE)
    total = np.concatenate([[0], np.cumsum((x ** 2).mean(1))])
    smooth = np.sqrt((total[window:] - total[:-window]) / window)
    x = x / smooth.max()
    peak = int(np.nonzero(smooth > 0.89 * smooth.max())[0][-1])         # un redoble se queda arriba un rato: llega cuando deja de estar a 1 dB de su máximo
    level = np.abs(x).max(1)
    start = max(int(np.argmax(level > (0.05 if rising else 0.15))) - int(0.004 * RATE), 0)
    landing = peak + window // 2 - start if rising else int(0.004 * RATE)
    x = x[start:start + landing + int(seconds * RATE)].copy()
    ramp, tail = int((0.05 if rising else 0.003) * RATE), min(int(seconds * RATE / 2), (len(x) - landing) // 2)      # nunca antes de la llegada
    x[:ramp] *= np.linspace(0, 1, ramp)[:, None]
    x[-tail:] *= np.cos(np.linspace(0, np.pi / 2, tail))[:, None] ** 2
    return x, landing


def hits_bus(base, hits, frames, used, seed=sonido.SEED):
    """(seco, envío a la sala grande) de los golpes. Los tambores, por `eco.hit_buses`; el metal, aquí, con la misma regla de fuerza y distancia."""
    import numpy as np
    from scipy.signal import butter, sosfilt
    mine, dry, send = {}, np.zeros((frames, 2)), np.zeros((frames, 2))
    drums = [h for h in hits if h[0] in DRUMS]
    if drums:
        with own_tables():
            (dry, send), _ = eco.hit_buses(Path(base), drums, frames, float("inf"), mine, seed)
    rng, last, cache = random.Random(seed), {}, {}
    for which, velocity, second, pan, distance in sorted((h for h in hits if h[0] in METAL), key=lambda h: h[2]):
        folder, layers, gain, cut, seconds, rising = METAL[which]
        layer = layers[min(int(max(velocity - 40, 0) / 60 * len(layers)), len(layers) - 1)]
        name = rng.choice([n for n in layer if n != last.get(which)] or layer)
        last[which] = name
        path = Path(base) / "bancos" / folder / f"{name}.wav"
        mine.setdefault(which, set()).add(str(path.relative_to(Path(base) / "bancos")))
        if path not in cache:
            cache[path] = metal_hit(path, cut, seconds, rising)
        x, landing = cache[path]
        if distance:
            x = sosfilt(butter(2, eco.cutoff(distance), "low", fs=RATE, output="sos"), x, axis=0)
        at = round(second * RATE) - landing
        if at < 0:                                      # empieza antes que la música: se entra a mitad, sin clic
            x, ramp = x[-at:].copy(), min(int(0.02 * RATE), len(x) + at)
            x[:ramp] *= np.linspace(0, 1, ramp)[:, None]
            at = 0
        x = x[:max(frames - at, 0)] * np.array([min(1, 1 - pan), min(1, 1 + pan)])
        level = gain + (velocity - 100) * 0.25 + eco.FAR_DB * distance
        dry[at:at + len(x)] += x * 10 ** ((level - eco.SPLIT_DB * distance) / 20)
        send[at:at + len(x)] += x * 10 ** ((level + eco.SPLIT_DB * distance) / 20)
    for which, paths in mine.items():
        used.setdefault(which, set()).update(paths)
    return dry * 10 ** (HIT_DB / 20), send * 10 ** (HIT_DB / 20)


HIT_ROOM_DB = -9.0


def lacking(base, names=None):
    """Las muestras que faltan para tocar `names` (instrumentos y golpes; sin decir nada, todos), en frases. Solo mira los archivos: sirve dentro de la imagen, sin git."""
    out, base = [], Path(base)
    for name in INSTRUMENTS if names is None else [n for n in names if n in INSTRUMENTS]:
        spec, found = INSTRUMENTS[name], len(takes(base, name))
        if found < TAKES[name]:
            out.append(f"faltan tomas de «{name}», hay {found} de {TAKES[name]}: {base / 'bancos' / spec['banco'] / spec['carpeta']}")
    with own_tables():
        for name in DRUMS if names is None else [n for n in names if n in DRUMS]:
            out += [f"faltan golpes de «{name}», capa {'/'.join(DRUMS[name][2][i])}: {base / 'bancos' / DRUMS[name][0]}"
                    for i, layer in enumerate(tribu.takes(base, name)) if not layer]
    for name in METAL if names is None else [n for n in names if n in METAL]:
        out += [f"falta «{name}»: {path}" for layer in METAL[name][1] for path in [base / "bancos" / METAL[name][0] / f"{n}.wav" for n in layer] if not path.is_file()]
    return out


def refuse(found):
    if found:
        raise SystemExit("No se puede tocar; instálalo como dice motor/muestreado.md:\n- " + "\n- ".join(found))


def check(voices, hits, frames):
    """Lo que está mal en lo escrito, antes de tocar nada."""
    seconds = frames / RATE
    for tag, part in voices.items():
        def stop(why, tag=tag):
            raise ValueError(f"voz «{tag}»: {why}")
        if not re.fullmatch(r"[\w ()-]+", tag):
            stop("el nombre va en archivos: solo letras, números, espacios y guiones")
        if part["instrumento"] not in INSTRUMENTS:
            stop(f"instrumento desconocido: {part['instrumento']}")
        low, high = INSTRUMENTS[part["instrumento"]]["registro"]
        for note in part["notas"]:
            pitch, start, length, velocity = note
            if not low <= pitch <= high:
                stop(f"{note}: {part['instrumento']} va de {sonido.note_name(low)} ({low}) a {sonido.note_name(high)} ({high})")
            if not (0 <= start < seconds and length > 0 and 1 <= velocity <= 127):
                stop(f"{note}: el segundo, la duración o la fuerza no valen")
        if not -1 <= part.get("posicion", 0) <= 1:
            stop("la posición va de -1 a 1")
        if [at for at, _ in part.get("niveles", [])] != sorted(at for at, _ in part.get("niveles", [])):
            stop("los niveles van en orden de tiempo")
    for hit in hits:
        which, velocity, second, pan, distance = hit
        if which not in HITS:
            raise ValueError(f"golpe desconocido: {hit}")
        if not (1 <= velocity <= 127 and 0 <= second < seconds and -1 <= pan <= 1 and 0 <= distance <= 1):
            raise ValueError(f"fuerza, segundo, posición o distancia fuera de margen: {hit}")


def play(base, folder, voices, hits, frames, facts=None, seed=sonido.SEED):
    """(estéreo float64 de `frames` muestras, {nombre: [muestras de banco]}). El formato de `voices` y `hits`, al principio del archivo. `folder`: para los temporales."""
    import numpy as np
    check(voices, hits, frames)
    refuse(lacking(base, dict.fromkeys([part["instrumento"] for part in voices.values() if part["notas"]] + [hit[0] for hit in hits])))
    facts, used, halls = {} if facts is None else facts, {}, rooms()
    out, sends = np.zeros((frames, 2)), {name: np.zeros((frames, 2)) for name in halls}
    for index, (tag, part) in enumerate(voices.items()):
        if not part["notas"]:
            continue
        x = voice(base, folder, f"v{index}-{tag}", part["instrumento"], part["notas"], frames, facts, used, part.get("posicion", 0.0), seed + index)
        x *= 10 ** (part.get("db", 0) / 20)
        if part.get("niveles"):
            at, db = zip(*part["niveles"])
            x *= 10 ** (np.interp(np.arange(frames) / RATE, at, db) / 20)[:, None]
        which, db = INSTRUMENTS[part["instrumento"]]["sala"]
        out += x
        sends[which] += x * 10 ** (db / 20)
    if hits:
        dry, send = hits_bus(base, hits, frames, used, seed)
        out += dry
        sends["grande"] += send * 10 ** (HIT_ROOM_DB / 20)
    for name, send in sends.items():
        if send.any():
            out += eco.wet(send, halls[name])
    return out, {name: sorted(paths) for name, paths in used.items()}


# --- La demo -------------------------------------------------------------------------------------------------------------------------------------

DEMO_S, DEMO_FADE = 15.0, (13.2, 15.0)
BEAT = 60 / 110


def demo_score():
    """Los timbres por familias, en re menor a 110, y un tutti. No es música para nadie: es para medir y oír los instrumentos."""
    b = BEAT

    def line(name, notes, db=0.0, position=0.0, **more):
        return {"instrumento": name, "notas": [(n, at * b, length * b, v) for n, at, length, v in notes], "db": db, "posicion": position, **more}

    def runs(cell, start, beats, v):
        return [(cell[i % len(cell)], start + i / 2, 0.4, v + (8 if i % 4 == 0 else 0)) for i in range(beats * 2)]
    end = 20
    voices = {
        "trompas": line("trompas", [(50, 0, 1.4, 104), (57, 1.5, 0.5, 100), (62, 2, 2, 108), (57, end, 4, 112), (62, end, 4, 112)], 1, -0.3),
        "trompas cortas": line("trompas cortas", [(50, 18, 0.4, 96), (50, 18.5, 0.4, 100), (57, 19, 0.4, 104), (57, 19.5, 0.4, 108)], 0, -0.3),
        "trombones": line("trombones", [(45, 2, 2, 96), (50, 2, 2, 96), (45, end, 4, 110), (50, end, 4, 110), (53, end, 4, 108)], -2, 0.3),
        "trombones cortos": line("trombones cortos", [(50, 4, 0.4, 104), (50, 4.75, 0.3, 96), (53, 5, 0.4, 104)], -1, 0.3),
        "trompetas": line("trompetas", [(69, 6, 1.8, 100), (69, end, 4, 108), (74, end, 4, 110)], -3, 0.2),
        "trompetas cortas": line("trompetas cortas", [(62, 5, 0.3, 100), (65, 5.5, 0.3, 104)], -3, 0.2),
        "tuba": line("tuba", [(38, 2, 2, 100), (38, end, 4, 112)], -3),
        "tuba corta": line("tuba corta", [(38, 4, 0.4, 104), (38, 4.75, 0.3, 96), (41, 5, 0.4, 104)], -3),
        "spiccato de chelos": line("chelos spiccato", runs((50, 50, 53, 50, 57, 50, 53, 52), 8, 4, 92), -2, 0.25),
        "spiccato de contrabajos": line("contrabajos spiccato", [(38, 8, 0.5, 100), (38, 10, 0.5, 100), (38, 11, 0.5, 96)], -3, 0.1),
        "spiccato de violas": line("violas spiccato", runs((62, 62, 65, 62), 10, 2, 92), -4, 0.15),
        "spiccato de violines": line("violines spiccato", runs((74, 77, 74, 69), 10, 2, 92), -4, -0.25),
        "arco de violines": line("violines", [(69, 12, 2, 96), (77, 14, 2, 100), (74, end, 4, 112), (81, end, 4, 108)], -2, -0.3),
        "arco de violas": line("violas", [(65, 12, 2, 92), (69, 14, 2, 96), (65, end, 4, 108)], -4, 0.15),
        "arco de chelos": line("chelos", [(50, 12, 2, 96), (57, 14, 2, 100), (50, end, 4, 110)], -3, 0.25),
        "arco de contrabajos": line("contrabajos", [(38, 12, 4, 96), (38, end, 4, 112)], -4, 0.1),
        "tremolo de violines": line("violines trémolo", [(74, 16, 4, 92)], -6, -0.3, niveles=[(16 * b, -10), (end * b, 0)]),
        "tremolo de violas": line("violas trémolo", [(65, 16, 4, 92)], -7, 0.15, niveles=[(16 * b, -10), (end * b, 0)]),
        "tremolo de chelos": line("chelos trémolo", [(57, 16, 4, 92)], -7, 0.25, niveles=[(16 * b, -10), (end * b, 0)]),
        "tremolo de contrabajos": line("contrabajos trémolo", [(38, 16, 4, 92)], -7, 0.1, niveles=[(16 * b, -10), (end * b, 0)]),
        "timbales": line("timbales", [(38, 0, 1, 108), (45, 7, 1, 96), (45, 7.5, 1, 100), (38, end, 1, 116), (45, end + 1, 1, 100), (38, end + 2, 1, 112)], 0, 0.1),
        "redoble": line("redoble de timbales", [(38, 17, 3, 104)], -3, 0.1, niveles=[(17 * b, -12), (end * b, 0)]),
        "pedal": line("didyeridú", [(38, 8, 8, 90)], -8),
    }
    hits = [("gong", 96, 0, 0, 0), ("maza", 100, 0, 0, 0), ("tenor grave", 96, 6, -0.3, 0), ("tenor grave", 84, 6.5, -0.3, 0), ("tenor agudo", 96, 7, 0.3, 0),
            ("tenor agudo", 104, 7.5, 0.3, 0), ("freno", 92, 8, 0.4, 0), ("freno", 88, 10, 0.4, 0), ("platos cortos", 92, 12, 0.2, 0), ("plato suspendido", 84, 14, -0.3, 0.2),
            ("gong en crescendo", 80, 16, 0, 0.3), ("platos en crescendo", 100, end, 0.2, 0), ("platos", 108, end, -0.2, 0), ("gong", 110, end, 0, 0), ("maza", 116, end, 0, 0),
            ("bombo", 112, end, 0, 0), ("tenor grave", 100, end + 2, -0.3, 0), ("tenor agudo", 100, end + 2.5, 0.3, 0)]
    return voices, [(which, v, at * b, pan, far) for which, v, at, pan, far in hits]


def inside(base, folder):
    """La demo, dentro de la imagen: el WAV en coma flotante, con el pico a -3 dBFS, y sus medidas."""
    import numpy as np
    from scipy.io import wavfile
    voices, hits = demo_score()
    facts, folder = {}, Path(folder)
    x, used = play(Path(base), folder, voices, hits, round(DEMO_S * RATE), facts)
    peak = float(np.abs(x).max())
    x = eco.faded(x, DEMO_FADE) * 10 ** (sonido.PEAK / 20) / peak
    wavfile.write(folder / "demo.f64.wav", RATE, x)
    report = {"pico_antes_db": round(20 * np.log10(peak), 1), "bandas": sonido.shares(x, RATE),
              "perdida_en_mono_db": round(float(10 * np.log10(np.mean(x ** 2) / np.mean(x.mean(1) ** 2))), 1), "muestras_de_banco": used,
              "tomas": {str(Path(p).relative_to(Path(base) / "bancos")): f for p, f in facts.items()}}
    (folder / "medidas.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))


# --- En el anfitrión -----------------------------------------------------------------------------------------------------------------------------

def problems(base, names=None):
    """Lo que falta en los bancos, y si están en su commit, en frases."""
    return sonido.missing(base, works=[], reach={}) + lacking(base, names)


def make_demo(base, out):
    sonido.check_outside_repo(out)
    refuse(problems(base))
    base, out = Path(base).resolve(), Path(out).resolve()
    (base / "trabajo").mkdir(exist_ok=True)
    with eco.temporary(base / "trabajo", "orquesta-") as work, sonido.output_folder(out):
        subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{base}:{base}:ro", "-v", f"{work}:{work}", "-v", f"{Path(__file__).resolve().parent}:/p:ro",
                        sonido.IMAGE, "python3", "-I", "/p/orquesta.py", "dentro", "--base", str(base), "--trabajo", str(work)], check=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(work / "demo.f64.wav"), "-c:a", "pcm_s24le", str(out / "orquesta-demo.wav")], check=True)
        report = json.loads((work / "medidas.json").read_text())
        report.update(sonido.loudness(out / "orquesta-demo.wav"))
        (out / "orquesta-demo.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n")
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("orden", choices=("comprobar", "demo", "dentro"))
    parser.add_argument("--base", default=str(sonido.BASE))
    parser.add_argument("--salida")
    parser.add_argument("--trabajo")
    args = parser.parse_args(argv)
    if args.orden == "dentro":
        inside(args.base, args.trabajo)
        return 0
    if args.orden == "comprobar":
        found = problems(args.base)
        print("\n".join(found) or "Están todas las muestras de la orquesta.")
        return 1 if found else 0
    if not args.salida:
        parser.error("demo necesita --salida")
    report = make_demo(args.base, args.salida)
    print(json.dumps({k: v for k, v in report.items() if k not in ("muestras_de_banco", "tomas")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
