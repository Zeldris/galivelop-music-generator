#!/usr/bin/env python3
"""El tercer instrumento de Tarkor (GVMG-94): un cuerno sobre la base de tambor y maderas que eligió la persona (Q-108). No es una pieza.

  python3 cuerno_tribu.py hacer --salida <carpeta fuera del repo> [--rehacer]

Deja dos vídeos con la misma base y dos maneras de usar el cuerno, y `pistas/`. El cuerno es una grabación de un cuerno vikingo que da una sola nota, la#;
más lento suena más grave, como un cuerno más grande. Sus notas salen de la base: las maderas suenan en re# y fa# (medido), y con el la# hacen el acorde.
Se comprueba que en la partitura toca poco, que calla mientras se presenta la base y que queda afinado.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))     # dentro de la imagen se corre con -I
import apertura  # noqa: E402
import base_tribu as base  # noqa: E402
import eco  # noqa: E402
import orquesta  # noqa: E402
import sonido  # noqa: E402
import sonidos_tribu as tribe  # noqa: E402

RATE = sonido.RATE
BASE = "1-tambor-y-maderas"
HORN = "cuerno-vikingo"
LABEL = "cuerno"
SECONDS = 16.6
OWN_NOTE = 58                                                # la#3, la que da el cuerno
CHORD = {3, 6, 10}                                           # re#, fa#, la#
TAKES = ((4.95, 7.3), (37.25, 40.0), (46.75, 49.1), (32.55, 35.3))     # soplidos que mantienen nota y fuerza; los de 14,7 y 23,7 s se quiebran
MOST = 0.4                                                   # parte del tiempo escrito (sin arranque, caída ni sala) que toca como mucho desde que entra: «no muy seguido»
CENTS, SLIDE = 12, 90                                        # lo que puede desafinar y lo que puede resbalar una nota, en centésimas de semitono
HORN_LU = 1.0                                                # el cuerno manda cuando suena, pero por poco
RELEASE_S, ROOM_DB = 0.18, -8.0
# Nota MIDI, pulso, pulsos que dura, dB, posición. 51 es re#3; 54, fa#3; 58, la#3; 39 y 46 están fuera de su alcance: no se baja más de siete semitonos.
LINES = {
    "1-cuerno-que-llama": [(51, 8, 1, -2, -.1), (58, 9, 2, 0, -.1),                        # sube una quinta: la llamada
                           (54, 20, 1, -2, -.1), (51, 21, 2, 0, -.1),                      # y baja antes del final: la respuesta
                           (51, 24, 4, 0, -.25), (58, 24, 4, -5, .25)],                    # la quinta entera con el golpe final
    "2-cuerno-de-fondo": [(54, 12, 3, 0, -.1), (51, 20, 3, 0, -.1),                        # una nota larga al final de cada frase
                          (51, 24, 4, 0, -.25), (58, 24, 4, -5, .25)],
}


def check_line():
    for name, notes in LINES.items():
        if {note % 12 for note, *_ in notes} - CHORD:
            raise ValueError(f"{name}: el cuerno toca una nota que no es del acorde de la base")
        if any(not OWN_NOTE - 7 <= note <= OWN_NOTE for note, *_ in notes):
            raise ValueError(f"{name}: el cuerno no llega a esa nota sin sonar falso")
        if min(beat for _, beat, *_ in notes) < base.PHRASE:
            raise ValueError(f"{name}: la primera frase es de la base sola")
        busy = {step for _, beat, long, *_ in notes if beat < base.end() for step in range(round(beat * 4), round((beat + long) * 4))}
        if len(busy) / 4 > MOST * (base.end() - base.PHRASE):
            raise ValueError(f"{name}: el cuerno suena {len(busy) / 4:g} pulsos de {base.end() - base.PHRASE}: demasiado seguido")


def enters(name):
    """El segundo en que entra el cuerno en la línea `name`."""
    return base.second(min(beat for _, beat, *_ in LINES[name]))


def labels():
    return {name: [(0.0, enters(name), "tambor grande + maderas"), (enters(name), SECONDS, "+ cuerno")] for name in LINES}


# --- Dentro de la imagen --------------------------------------------------------------------------------------------------------------------------

def pitch(x, note):
    """La nota de `x` en Hz: la fundamental, a tres semitonos como mucho de la esperada, `note`; así un armónico más fuerte no pasa por ella."""
    import numpy as np
    size = 2 ** 18
    spectrum = np.abs(np.fft.rfft(x * np.hanning(len(x)), size))
    low, high = (round(f * size / RATE) for f in (440 * 2 ** ((note + k - 69) / 12) for k in (-3, 3)))
    at = low + int(spectrum[low:high].argmax())
    a, b, c = np.log(spectrum[at - 1:at + 2] + 1e-12)
    return (at + 0.5 * (a - c) / (a - 2 * b + c)) * RATE / size


def cents(hz, note):
    import numpy as np
    return 1200 * float(np.log2(hz / (440 * 2 ** ((note - 69) / 12))))


def glide(x, note):
    """Cuánto resbala la nota, en centésimas: lo que va del trozo más grave al más agudo, en ventanas de un cuarto de segundo."""
    size = RATE // 4
    found = [cents(pitch(x[i:i + size], note), note) for i in range(0, len(x) - size + 1, size // 2)]
    return max(found) - min(found)


def blow(recording, which, note, long_s):
    """(sonido a nivel 1, segundos hasta la mitad de su fuerza habitual, desafinación, resbalón) de un soplido llevado a `note`, afinado por el trozo que suena."""
    import numpy as np
    from scipy.signal import butter, sosfiltfilt
    start, end = TAKES[which % len(TAKES)]
    take, out = recording[round(start * RATE):round(end * RATE)], round(RELEASE_S * RATE)
    ratio = 440 * 2 ** ((note - 69) / 12) / pitch(take[round(0.5 * RATE):round(1.9 * RATE)], OWN_NOTE)
    for _ in range(4):
        x = np.interp(np.arange(0, len(take) - 1, ratio), np.arange(len(take)), take)
        x = sosfiltfilt(butter(2, [80, 5000], "band", fs=RATE, output="sos"), x)
        power = np.sqrt(np.convolve(x ** 2, np.ones(480) / 480, "same"))
        before = int(np.argmax(power > np.median(power) / 2))
        size = before + round(long_s * RATE) + out
        if size > len(x):
            raise SystemExit(f"un soplido de {len(x) / RATE:.1f} s no da para {long_s:.1f} s de la nota {note}")
        body = x[before:size - out]
        wrong = cents(pitch(body, note), note)
        ratio *= 2 ** (-wrong / 1200)
    x = x[:size] / np.sqrt((body ** 2).mean())
    x[:480] *= np.linspace(0, 1, 480)
    x[-out:] *= np.cos(np.linspace(0, np.pi / 2, out)) ** 2
    return x, before / RATE, wrong, glide(body, note)


def place(out, x, at, pan, db):
    """Suma `x` en `out` desde la muestra `at`, en su sitio del estéreo."""
    import numpy as np
    angle, x = (pan + 1) * np.pi / 4, x[:len(out) - at]
    out[at:at + len(x)] += x[:, None] * np.array([np.cos(angle), np.sin(angle)]) * 2 ** 0.5 * 10 ** (db / 20)


def horn(name, recording, frames):
    import numpy as np
    out, off, slides, starts = np.zeros((frames, 2)), [], [], []
    for i, (note, beat, long, db, pan) in enumerate(LINES[name]):
        x, before, wrong, slide = blow(recording, i, note, long * tribe.BEAT)
        off.append(round(wrong, 1))
        slides.append(round(slide))
        starts.append(round(before, 2))
        place(out, x, round((base.second(beat) - before) * RATE), pan, db)
    if max(map(abs, off)) > CENTS:
        raise SystemExit(f"{name}: el cuerno queda desafinado: {off} centésimas de semitono")
    if max(slides) > SLIDE:
        raise SystemExit(f"{name}: alguna nota del cuerno resbala demasiado: {slides} centésimas de semitono")
    return out + eco.wet(out, orquesta.rooms()["grande"]) * 10 ** (ROOM_DB / 20), off, slides, starts


def layers(name, folder, banks, gains=None):
    """({rótulo: suelto}, medidas): la base y el cuerno a su nivel, antes de la ganancia común de la mezcla.
    En `gains`, si se da, deja {rótulo: factor} de la ganancia de cada uno."""
    tracks, report = base.stems(BASE, folder, banks, SECONDS, alone=0, gains=gains)
    recording = sonido.load(Path(folder) / f"{HORN}.wav")[1].mean(1)
    x, off, slides, starts = horn(name, recording, round(SECONDS * RATE))
    notes = [(base.second(beat), base.second(beat + long)) for _, beat, long, *_ in LINES[name] if beat < base.end()]
    level = lambda y: max(apertura.level(apertura.powers(apertura.weighted(y)), span) for span in notes)     # noqa: E731
    under = max(level(y) for y in tracks.values())
    gain = 10 ** ((under + HORN_LU - level(x)) / 20)
    tracks[LABEL] = x * gain
    if gains is not None:
        gains[LABEL] = gain
    report["sonidos"][LABEL] = {"entra_en_s": round(notes[0][0], 2), "muestras": [HORN], "desafinacion_centesimas": off, "resbala_centesimas": slides, "arranque_s": starts,
                                "suena_s": round(sum(b - a for a, b in notes), 1)}
    return tracks, report


def mix(name, folder, banks):
    tracks, report = layers(name, folder, banks)
    whole, tracks = base.together(tracks, SECONDS)
    report["bandas"] = sonido.shares(whole[round(enters(name) * RATE):round(base.second(base.end()) * RATE)], RATE)
    return whole, tracks, report


def inside(banks, folder):
    base.inside(banks, folder, tuple(LINES), mix)


def make(out, banks=sonido.BASE, redo=False):
    base.check_score(0)
    check_line()
    return base.produce(out, banks, redo, __file__, labels(), SECONDS, (HORN,), len(base.BASES[BASE]) + 1)


if __name__ == "__main__":
    sys.exit(base.main(doc=__doc__, inside=inside, make=make))
