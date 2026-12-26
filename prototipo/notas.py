"""Las notas y tonalidades que nombra un Encargo, en español: `la4` son 440 Hz, y `do4`, el 60 de MIDI (GVMG-31)."""
import re

STEPS = {"do": 0, "re": 2, "mi": 4, "fa": 5, "sol": 7, "la": 9, "si": 11}
ALTER = {"": 0, "#": 1, "b": -1}
HEARD = (33, 96)                             # las notas de MIDI entre las que se mira el audio: de la1 (55 Hz) a do7 (2.093 Hz)
NAME = f"({'|'.join(STEPS)})([#b]?)"
NOTE = re.compile(NAME + "(-1|[0-9])")
KEY = re.compile(NAME + " (mayor|menor)")
SPOKEN = ("do", "do#", "re", "mib", "mi", "fa", "fa#", "sol", "lab", "la", "sib", "si")


def midi(name):
    """El número de MIDI de una nota (`fa#4`, `sib3`), o None si no se entiende o se sale de 0 a 127."""
    match = NOTE.fullmatch(name) if isinstance(name, str) else None
    if not match:
        return None
    value = 12 * (int(match[3]) + 1) + STEPS[match[1]] + ALTER[match[2]]
    return value if 0 <= value <= 127 else None


def key(name):
    """(tónica de 0 a 11, "mayor" o "menor") de una tonalidad (`re menor`, `sib mayor`), o None si no se entiende."""
    match = KEY.fullmatch(name) if isinstance(name, str) else None
    return ((STEPS[match[1]] + ALTER[match[2]]) % 12, match[3]) if match else None


def spoken(value):
    """El nombre de un número de MIDI."""
    return f"{SPOKEN[value % 12]}{value // 12 - 1}"
