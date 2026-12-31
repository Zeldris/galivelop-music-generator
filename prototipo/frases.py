"""Lo que sirve para escribir música debajo de la voz de la apertura de Tarkor (P-hfva98, GVMG-94): la rejilla, los golpes y lo que se comprueba de lo escrito.

Los pulsos se cuentan desde el principio de su tramo; los segundos, desde el principio de la apertura. Los tiempos de la voz salen de `apertura_tiempos.py`.
Notas ya en segundos: (nota, segundo, duración, fuerza). Golpes: (tambor, fuerza, pulso o segundo, posición, distancia).
"""
import entera
from apertura_tiempos import IMAGES, PHRASES, SECONDS

BEAT = entera.BEAT
# La rejilla: dos tramos, cada uno con su principio. El primero nace con la voz del párrafo 2; el segundo cuenta hacia atrás desde la escena 5.
FIRST_AT = IMAGES["nino"]
BLOW = 15                                           # pulso del primer tramo en el que las rodillas tocan el suelo: 15,18 s
BARS = 7
SECOND_AT = SECONDS - BARS * 4 * BEAT               # 21,33 s: el primer pulso no se toca, que aún es del eco
SILENCE = (15.92, IMAGES["hoy"])                    # el sitio del grito y su eco


def second_of(beat, start):
    return start + beat * BEAT


def hands(strokes, level=0):
    """Golpes de mano a partir de [(pulso, fuerza)], a dos manos: se turnan."""
    return [("mano", force + level, beat, -0.3 if i % 2 else 0.3, 0.0) for i, (beat, force) in enumerate(strokes)]


def drum(name, strokes, pan=0.0):
    return [(name, force, beat, pan, 0.0) for beat, force in strokes]


def roll(start, end, each, low, high):
    """[(pulso, fuerza)] cada `each` pulsos, creciendo; `end` ya no suena."""
    count = round((end - start) / each)
    return [(start + i * each, round(low + (high - low) * i / max(1, count - 1))) for i in range(count)]


def shapes(entry, start):
    """{compás: qué suena y en qué sitio}, sin mirar notas ni fuerzas: con las mismas entradas, el oído oye el mismo compás.

    `entry` es un bloque como los de `entera.py` ("golpes" y "notas"), en segundos."""
    bars = {}
    events = [(h[0], h[2]) for h in entry["golpes"]] + [(v, n[1]) for v, ns in entry["notas"].items() for n in ns]
    for what, at in events:
        beat = round((at - start) / BEAT, 3)
        bars.setdefault(int(beat // 4), set()).add((what, round(beat % 4, 2)))
    return bars


def longest_repeat(bars):
    """Cuántos compases iguales seguidos hay como mucho."""
    longest = run = 1
    for bar in sorted(bars):
        run = run + 1 if bars[bar] == bars.get(bar - 1) else 1
        longest = max(longest, run)
    return longest


LOW = ("bombo", "maza", "tenor grave", "freno", "gong", "marco")     # los golpes con los que se oiría el motivo; los de `tribu.py` y `orquesta.py`


def has_motif(hits, timpani=()):
    """Tres golpes graves seguidos a la distancia del motivo de la escena 10, mirando todos juntos y cada tambor por su lado, y todos o solo los más fuertes.

    Los golpes, en segundos; `timpani`, las notas de timbal, también: (nota, segundo, duración, fuerza)."""
    struck = [(h[0], h[1], h[2]) for h in hits if h[0] in LOW] + [("timbal", n[3], n[1]) for n in timpani]
    for softest in (0, 80, 90, 100):
        for drums in ({*LOW, "timbal"}, *({name} for name in sorted({h[0] for h in struck}))):
            times = sorted({round(at, 3) for name, force, at in struck if name in drums and force >= softest})
            if any(abs(b - a - entera.MOTIF_GAP) < 0.06 and abs(c - b - entera.MOTIF_GAP) < 0.06 for a, b, c in zip(times, times[1:], times[2:])):
                return True
    return False


def gaps():
    """[(segundo en que calla la voz, segundo en que vuelve)] entre cada frase y la siguiente. La de la caída llega hasta el 21,5: dentro está `SILENCE`.

    No están ni la entrada, de 0 a 1,5 s, ni el final, de 34,94 a 36,6 s: ahí la voz no viene de otra frase o ya no vuelve."""
    return [(end, start) for (_, end), (start, _) in zip(PHRASES, PHRASES[1:])]


def melody_under_voice(notes, slack=0.0):
    """Las notas de una voz melódica que suenan bajo una frase más de `slack` segundos; `notes`, en segundos: (nota, segundo, duración, fuerza)."""
    return [n for n in notes if any(min(n[1] + n[2], end) - max(n[1], start) > slack + 1e-6 for start, end in PHRASES)]
