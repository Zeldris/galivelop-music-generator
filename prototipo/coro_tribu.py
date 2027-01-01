#!/usr/bin/env python3
"""La capa de fondo de Tarkor (GVMG-94): un coro grave de orcos sobre la base y el cuerno que eligió la persona (Q-108 y Q-109). No es una pieza.

  python3 coro_tribu.py hacer --salida <carpeta fuera del repo> [--rehacer]

Deja dos vídeos con las mismas notas y distintas voces, canto de garganta o voces de hombre bajadas de tono, y `pistas/`. La base y el cuerno son los de
`cuerno_tribu.py`, sin tocarlos: a la mezcla solo le cambia una ganancia común, la misma en los dos vídeos. Cada cantante del coro es una fila de `SINGERS`:
canta tomas grabadas, que se encadenan sin repetir ninguna dentro de una misma respiración, y respira en un pulso distinto del de los demás. En el golpe final
unos vuelven a atacar y los demás siguen cantando: nunca callan más de la mitad a la vez. Se comprueban las notas, la entrada, la afinación de cada toma,
cuánto resbala, el ataque en su pulso, que el coro no se vacíe y que crezca hasta el golpe final.
"""
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))     # dentro de la imagen se corre con -I
import apertura  # noqa: E402
import base_tribu as base  # noqa: E402
import cuerno_tribu as horn  # noqa: E402
import eco  # noqa: E402
import orquesta  # noqa: E402
import sonido  # noqa: E402
import sonidos_tribu as tribe  # noqa: E402

RATE, SECONDS = sonido.RATE, horn.SECONDS
LINE = "2-cuerno-de-fondo"                                   # el cuerno elegido
LABEL = "coro"
ENTRY, FINAL, LAST = base.PHRASE * 2, base.end(), base.end() + 4       # pulsos: la tercera frase, el golpe final y donde se apaga
FAR = 7                                                      # semitonos que se puede llevar una toma de su nota
HORN_NOTES = 50                                              # de aquí arriba es el sitio del cuerno
DETUNE, CENTS, SLIDE = 8, horn.CENTS, horn.SLIDE             # lo que se desafina a propósito cada cantante, lo que puede fallar y resbalar
LATE_MS = 80                                                 # un coro que sube a la mitad de su fuerza a menos de esto de su pulso entra en él (criterio propio)
CORO_LU = -6.0                                               # el coro, respecto al cuerno: de fondo
ROOM_DB = -14.0                                              # sala corta: es guerra, no iglesia
GROW = (-7.0, -1.0, 2.0)                                     # dB al entrar, justo antes del golpe final y con él
ENTER_S, BREATH_S, STRIKE_S = 0.5, 0.3, 0.25                 # lo que tarda en subir al entrar, tras respirar y con el golpe final
RELEASE_S, DYING_S, BREAK_S = 0.2, 1.4, 0.12                 # lo que tarda en soltar, al final, y el hueco antes de volver a entrar
JOIN_S = 0.3                                                 # lo que se funde una toma con la siguiente
SAME_S = 0.4                                                 # dos que cantan a la vez la misma toma en la misma nota la leen a esta distancia, o suena a peine
DROP_DB, WINDOW_S, BEFORE_S = 6.0, 0.15, 1.0                 # lo que puede caer el coro en una ventana respecto a lo que traía en el segundo anterior

# Grabación del catálogo: (nota MIDI medida, desde, hasta) de cada toma que mantiene la nota.
TAKES = {
    "coro-garganta-cueva": ((43.27, 10.1, 11.36), (43.04, 11.52, 15.2), (42.32, 30.75, 32.6)),          # se recorta donde la voz se va de la nota
    "coro-garganta-tubo": ((43.86, 3.75, 5.5), (43.9, 5.7, 8.9), (43.89, 9.3, 11.05)),
    "vocalset-m3-a": ((47.47, 0.67, 3.39),),
    "vocalset-m3-o": ((47.52, 0.67, 3.42),),
    "vocalset-m3-u": ((47.59, 0.42, 2.94),),
    "vocalset-m7-u": ((47.62, 0.58, 3.26),),
}
NOISY = ("coro-garganta-tubo",)                              # grabada con un teléfono: se le quita el siseo, que entraría y saldría con cada toma
TOP_HZ = {name: 3000 if name.startswith("coro-") else 5000 for name in TAKES}


def takes_of(*names):
    return tuple((name, i) for name in names for i in range(len(TAKES[name])))


# Las voces de cada versión: las principales («A») y las que van por debajo («B»).
MEN_A = takes_of("vocalset-m3-a", "vocalset-m3-o", "vocalset-m3-u")
VERSIONS = {
    "1-coro-de-garganta": {"rótulo": "coro de garganta", "A": takes_of("coro-garganta-cueva"), "B": takes_of("coro-garganta-tubo")},
    "2-coro-de-hombres": {"rótulo": "coro de hombres", "A": MEN_A, "B": takes_of("vocalset-m7-u") + MEN_A},
}
# Cantante: nota MIDI (42, fa#2; 46, la#2), voces, dB, posición, centésimas, ms de adelanto o retraso, pulso en que respira, toma por la que empieza,
# segundos que se salta de ella y si vuelve a atacar en el golpe final (si no, lo canta sin soltar). No baja a re#2 (39): las voces de hombre tendrían que
# bajar 8,5 semitonos.
SINGERS = (
    (46, "A", 0, -.25, -5, -25, 19.5, 0, 0.2, True),
    (46, "A", -1, .3, 4, 15, 20.0, 2, 0.3, True),
    (42, "B", -4, .65, 7, 30, 20.5, 0, 0.2, False),
    (46, "B", -5, -.65, -6, -10, 18.5, 2, 0.2, True),
    (42, "A", -2, .1, 3, 5, 21.25, 1, 0.6, False),
    (42, "B", -5, -.5, -3, -15, 21.0, 1, 0.4, False),
)


def spans(breath, strikes, more=(), last=LAST):
    """Los trozos que canta un cantante: (pulso en que empieza, pulso en que acaba, segundos de subida, de caída y de hueco al acabar).
    Para dejar el coro tenido: se apaga en `last` en vez de en `LAST`, y su último trozo se parte en las respiraciones `more`, posteriores al golpe final."""
    if more or last != LAST:
        *head, (begin, _, attack, release, gap) = spans(breath, strikes)
        beats = (begin, *more, last)
        return (*head, *((a, b, attack if a == begin else BREATH_S, release if b == last else RELEASE_S, gap if b == last else BREAK_S) for a, b in zip(beats, beats[1:])))
    first = (ENTRY, breath, ENTER_S, RELEASE_S, BREAK_S)
    if not strikes:
        return first, (breath, LAST, BREATH_S, DYING_S, 0.0)
    return first, (breath, FINAL, BREATH_S, RELEASE_S, BREAK_S), (FINAL, LAST, STRIKE_S, DYING_S, 0.0)


def length(span):
    """Los segundos de voz de un trozo."""
    begin, stop, attack, _, gap = span
    return base.second(stop) - base.second(begin) - gap + attack / 2


def most_silent(more=None):
    """(cuántos cantantes callan a la vez, como mucho, y en qué segundo), según la partitura: desde que sueltan hasta que vuelven a subir.
    `more`: las respiraciones de más de cada cantante, si el coro se queda tenido."""
    quiet = []
    for i, (*_, late, breath, _, _, strikes) in enumerate(SINGERS):
        for beat, rise in ((breath, BREATH_S), *(((FINAL, STRIKE_S),) if strikes else ()), *((b, BREATH_S) for b in (more[i] if more else ()))):
            at = base.second(beat) + late / 1000
            quiet.append((at - BREAK_S - RELEASE_S, at + rise))
    return max((sum(a <= at < b for a, b in quiet), at) for at, _ in quiet)


def check_score():
    for note, voices, _, _, cents, late, breath, _, _, strikes in SINGERS:
        if note % 12 not in horn.CHORD:
            raise ValueError(f"el coro canta una nota, la {note}, que no es del acorde de la base")
        if note >= HORN_NOTES:
            raise ValueError(f"la nota {note} es del sitio del cuerno: el coro canta por debajo de la {HORN_NOTES}")
        if not ENTRY < breath < FINAL:
            raise ValueError(f"el coro entra en el pulso {ENTRY} y respira antes del golpe final, no en el {breath:g}")
        if abs(cents) > DETUNE or abs(late) >= LATE_MS:
            raise ValueError(f"un cantante se aparta {cents} centésimas y {late} ms de los demás: es demasiado")
        for span in spans(breath, strikes):
            if length(span) <= span[2] + span[3]:
                raise ValueError(f"el trozo del pulso {span[0]:g} al {span[1]:g} dura {length(span):.2f} s, y solo subir y caer son {span[2] + span[3]:.2f} s")
        for version in VERSIONS.values():
            far = [round(note - TAKES[name][i][0], 1) for name, i in version[voices] if abs(note - TAKES[name][i][0]) > FAR]
            if far:
                raise ValueError(f"{version['rótulo']}: la nota {note} está a {far[0]} semitonos de su toma; como mucho {FAR}")
    if len({singer[6] for singer in SINGERS}) != len(SINGERS):
        raise ValueError("el coro respira a la vez: cada cantante, en su pulso")
    if not any(singer[9] for singer in SINGERS):
        raise ValueError(f"nadie ataca el golpe final, el pulso {FINAL}")
    silent, at = most_silent()
    if silent > len(SINGERS) // 2:
        raise ValueError(f"el coro se vacía: {silent} de {len(SINGERS)} callan a la vez en el segundo {at:.2f}; como mucho, la mitad")


def labels():
    first, joins = horn.enters(LINE), base.second(ENTRY)
    return {name: [(0.0, first, "tambor grande + maderas"), (first, joins, "+ cuerno"), (joins, SECONDS, f"+ {version['rótulo']}")] for name, version in VERSIONS.items()}


# --- Dentro de la imagen --------------------------------------------------------------------------------------------------------------------------

def denoised(x):
    """`x` sin su ruido de fondo, que se mide en sus tramos más callados (resta espectral, sin quitar nunca más de 20 dB)."""
    import numpy as np
    from scipy.ndimage import uniform_filter
    from scipy.signal import istft, stft
    _, _, z = stft(x, RATE, nperseg=2048)
    power = np.abs(z) ** 2
    energy = power.sum(0)
    noise = power[:, energy <= np.percentile(energy, 8)].mean(1)
    gain = np.sqrt(np.clip(1 - 3 * noise[:, None] / (uniform_filter(power, (1, 5)) + 1e-20), 0.01, 1))
    return istft(z * gain, RATE, nperseg=2048)[1][:len(x)]


def recording(folder, name):
    """La grabación, en mono y a 48 kHz."""
    from scipy.signal import resample_poly
    rate, x = sonido.load(Path(folder) / f"{name}.wav")
    x = x.mean(1)
    if rate != RATE:
        ratio = Fraction(RATE, rate)
        x = resample_poly(x, ratio.numerator, ratio.denominator)
    return denoised(x) if name in NOISY else x


def tuned(x, take, note, skip, top=5000):
    """(la toma `take` = (nota, desde, hasta) llevada a `note` y a nivel 1, desafinación, resbalón), afinada por la fundamental."""
    import numpy as np
    from scipy.signal import butter, sosfiltfilt
    own, start, end = take
    cut = x[round((start + skip) * RATE):round(end * RATE)]
    ratio = 440 * 2 ** ((note - 69) / 12) / horn.pitch(cut, own)
    if abs(12 * np.log2(ratio)) > FAR + DETUNE / 100:
        raise SystemExit(f"una toma de la nota {own:g} se lleva {12 * np.log2(ratio):.1f} semitonos hasta la {note:g}: como mucho {FAR}")
    for _ in range(4):
        y = np.interp(np.arange(0, len(cut) - 1, ratio), np.arange(len(cut)), cut)
        y = sosfiltfilt(butter(4, [55, top], "band", fs=RATE, output="sos"), y)
        wrong = horn.cents(horn.pitch(y, note), note)
        ratio *= 2 ** (-wrong / 1200)
    return y / np.sqrt((y ** 2).mean()), wrong, horn.glide(y, note)


def ramp(n):
    import numpy as np
    return np.sin(np.linspace(0, np.pi / 2, n)) ** 2


def phrase(sound, pool, note, first, skip, long_s):
    """(`long_s` segundos de voz, las tomas usadas como (grabación, toma, desde, hasta, salto)): encadena tomas distintas, nunca una en bucle.
    `sound(grabación, toma, salto)` da la toma ya afinada."""
    import numpy as np
    out, used, join = np.zeros(0), [], round(JOIN_S * RATE)
    for k in range(len(pool)):
        name, i = pool[(first + k) % len(pool)]
        y = sound(name, i, skip)
        if len(y) < join:
            raise SystemExit(f"la toma {i} de {name} dura {len(y) / RATE:.2f} s en la nota {note}: no llega a los {JOIN_S:g} s que se funde con la siguiente")
        at = max(0, len(out) - join)
        if k:
            turn = np.linspace(0, np.pi / 2, join)
            out[at:] *= np.cos(turn)
            y = y.copy()
            y[:join] *= np.sin(turn)
        out = np.pad(out, (0, at + len(y) - len(out)))
        out[at:] += y
        used.append((name, i, at / RATE, min(len(out) / RATE, long_s), skip))
        if len(out) >= round(long_s * RATE):
            return out[:round(long_s * RATE)], used
    raise SystemExit(f"las {len(pool)} tomas no dan para {long_s:.1f} s de la nota {note} sin repetir ninguna")


def swelled(x, attack_s, release_s):
    """(`x` con su subida y su caída, segundos hasta la mitad de su fuerza habitual)."""
    import numpy as np
    x = x.copy()
    up, down = round(attack_s * RATE), round(release_s * RATE)
    x[:up] *= ramp(up)
    x[-down:] *= ramp(down)[::-1]
    power = np.sqrt(np.convolve(x ** 2, np.ones(960) / 960, "same"))
    return x, int(np.argmax(power > np.median(power) / 2)) / RATE


def arrival(x, beat):
    """Cuántos ms después de su pulso sube el coro a la mitad de la fuerza que tiene poco después, contando desde su punto más flojo junto al pulso;
    None si ni ahí baja de esa mitad: no hay ataque."""
    import numpy as np
    at = round(base.second(beat) * RATE)
    wide = round(0.05 * RATE)
    start = at - round(0.2 * RATE)
    part = x[start - wide:at + round(1.2 * RATE) + wide]
    total = np.concatenate([[0], np.cumsum((part ** 2).sum(1))])
    power = np.sqrt(np.maximum(total[wide:] - total[:-wide], 0) / wide)[wide // 2:][:round(1.4 * RATE)]
    half = np.median(power[round(0.5 * RATE):]) / 2
    low = int(power[:round(0.35 * RATE)].argmin())
    if power[low] >= half:
        return None
    return round((start + low + int(np.argmax(power[low:] >= half)) - at) / RATE * 1000)


def drop(x):
    """(dB, segundo) de la mayor bajada del coro hasta el golpe final: una ventana corta contra lo que traía en el segundo anterior."""
    import numpy as np
    total = np.concatenate([[0], np.cumsum((x ** 2).sum(1))])
    wide, before = round(WINDOW_S * RATE), round(BEFORE_S * RATE)
    at = np.arange(round(base.second(ENTRY) * RATE) + before, round(base.second(FINAL) * RATE), RATE // 100)
    now, had = (total[at + wide] - total[at]) / wide, (total[at] - total[at - before]) / before
    fall = 10 * np.log10((had + 1e-20) / (now + 1e-20))
    worst = int(fall.argmax())
    return float(fall[worst]), float(at[worst] / RATE)


def choir(name, folder, frames, hold=None):
    """(coro, medidas) de una versión, sin nivelar. `hold` = (respiraciones de más de cada cantante, pulso en que se apaga): el coro se queda tenido y,
    hasta el golpe final, suena muestra a muestra igual."""
    import numpy as np
    version, sounds, found, off, slides, heard = VERSIONS[name], {}, {}, [], [], []
    dry, struck = np.zeros((frames, 2)), np.zeros((frames, 2))       # `struck`: solo los que atacan en el golpe final
    for singer, (note, voices, db, pan, cents, late, breath, first, skip, strikes) in enumerate(SINGERS):
        def sound(source, i, jump, target=note + cents / 100):
            key = (source, i, jump, target)
            if key not in sounds:
                if source not in found:
                    found[source] = recording(folder, source)
                y, wrong, slide = tuned(found[source], TAKES[source][i], target, jump, TOP_HZ[source])
                off.append(round(wrong + cents, 1))                # respecto a la nota del acorde
                slides.append(round(slide))
                sounds[key] = y
            return sounds[key]
        usual = spans(breath, strikes)
        for turn, span in enumerate(spans(breath, strikes, hold[0][singer], hold[1]) if hold else usual):
            begin, _, attack, release, _ = span
            x, used = phrase(sound, version[voices], note, first + turn, skip, length(span))
            x, before = swelled(x, attack, release)
            if hold and turn < len(usual) and span != usual[turn]:       # se coloca como en la partitura sin alargar: así no se mueve ni una muestra
                before = swelled(phrase(sound, version[voices], note, first + turn, skip, length(usual[turn]))[0], *usual[turn][2:4])[1]
            at = base.second(begin) + late / 1000 - before
            for out in (dry, struck) if strikes else (dry,):
                horn.place(out, x, round(at * RATE), pan, db)
            heard += [(note, source, i, at + a, at + b, jump) for source, i, a, b, jump in used]
    for k, (note, source, i, a, b, jump) in enumerate(heard):
        twin = [h for h in heard[k + 1:] if h[:3] == (note, source, i) and min(b, h[4]) - max(a, h[3]) > JOIN_S and abs((a - jump) - (h[3] - h[5])) < SAME_S]
        if twin:
            raise SystemExit(f"{name}: dos cantantes leen a la vez el mismo trozo de {source} en la nota {note}: suena a una voz doblada")
    if max(map(abs, off)) > CENTS:
        raise SystemExit(f"{name}: el coro queda desafinado: {max(off, key=abs)} centésimas de semitono")
    if max(slides) > SLIDE:
        raise SystemExit(f"{name}: alguna toma del coro resbala demasiado: {max(slides)} centésimas de semitono")
    t = np.arange(frames) / RATE
    gain = np.interp(t, (base.second(ENTRY), base.second(FINAL) - 0.15, base.second(FINAL)), GROW)
    dry *= 10 ** (gain / 20)[:, None]
    struck *= 10 ** (gain / 20)[:, None]
    arrivals = {ENTRY: arrival(dry, ENTRY), FINAL: arrival(struck, FINAL)}       # en la suma, los que no sueltan taparían el ataque
    bad = [f"{beat} ({ms} ms)" for beat, ms in arrivals.items() if ms is None or abs(ms) > LATE_MS]
    if bad:
        raise SystemExit(f"{name}: el coro no entra en su pulso: {', '.join(bad)}")
    out = dry + eco.wet(dry, orquesta.rooms()["corta"]) * 10 ** (ROOM_DB / 20)
    fall, at = drop(out)
    if fall > DROP_DB:
        raise SystemExit(f"{name}: el coro se vacía: cae {fall:.1f} dB en el segundo {at:.2f}; como mucho {DROP_DB:g}")
    return out, {"mayor_bajada_db": round(fall, 1), "desafinacion_centesimas": max(off, key=abs), "resbala_centesimas": max(slides), "ataque_ms": arrivals, "notas": sorted({s[0] for s in SINGERS}),
                 "cantantes": len(SINGERS), "muestras": sorted(found)}


def grows(x):
    """LUFS del coro al entrar, antes del golpe final y con él. Tiene que crecer en ese orden."""
    blocks = apertura.powers(apertura.weighted(x))
    starts = (ENTRY + 1, FINAL - 2, FINAL + 0.5)
    levels = [round(apertura.level(blocks, (base.second(b), base.second(b + 2))), 1) for b in starts]
    if not levels[0] < levels[1] < levels[2]:
        raise SystemExit(f"el coro no crece hasta el golpe final: {levels} LUFS")
    return levels


def change(with_it, without):
    """Lo que sube cada banda al sumar el coro, en dB."""
    import numpy as np
    freqs = np.fft.rfftfreq(len(without), 1 / RATE)
    one, two = ((np.abs(np.fft.rfft(x, axis=0)) ** 2).sum(1) for x in (with_it, without))
    return {f"{a}-{b}": round(float(10 * np.log10(one[(freqs >= a) & (freqs < b)].sum() / two[(freqs >= a) & (freqs < b)].sum())), 1) for a, b in sonido.BANDS}


def mix(name, folder, banks, gains=None):
    """En `gains`, si se da, quedan {rótulo: factor} de las cuatro capas antes de la ganancia común."""
    import numpy as np
    tracks, report = horn.layers(LINE, folder, banks, gains=gains)
    x, facts = choir(name, folder, round(SECONDS * RATE))
    span = (base.second(ENTRY), base.second(FINAL))
    level = lambda y, s=span: apertura.level(apertura.powers(apertura.weighted(y)), s)      # noqa: E731
    notes = [(base.second(beat), base.second(beat + long)) for _, beat, long, *_ in horn.LINES[LINE] if beat < FINAL]
    horn_lufs = max(level(tracks[horn.LABEL], s) for s in notes)
    gain = 10 ** ((horn_lufs + CORO_LU - level(x)) / 20)
    x *= gain
    if gains is not None:
        gains[LABEL] = gain
    under = np.sum(list(tracks.values()), axis=0)
    facts.update(entra_en_s=round(span[0], 2), crece_lufs=grows(x),
                 respecto_al_cuerno_lu=round(level(x) - horn_lufs, 1),
                 respecto_a_la_base_lu=round(level(x) - level(under - tracks[horn.LABEL]), 1))
    tracks[LABEL] = x
    report["sonidos"][LABEL] = facts
    drum = next(iter(tracks))
    unscaled = np.abs(eco.faded(tracks[drum], (SECONDS - 1.0, SECONDS))).max()
    whole, tracks = base.together(tracks, SECONDS)
    report["ganancia_db"] = float(20 * np.log10(np.abs(tracks[drum]).max() / unscaled))
    part = slice(round(span[0] * RATE), round(base.second(LAST) * RATE))
    report["bandas"] = sonido.shares(whole[part], RATE)
    report["cambio_por_bandas_db"] = change(whole[part], (whole - tracks[LABEL])[part])
    return whole, tracks, report


def same_gain(made):
    """{nombre: (mezcla, sueltos, medidas)} con la misma ganancia común en todas, la menor: la base y el cuerno suenan igual en los dos vídeos."""
    low = min(report["ganancia_db"] for _, _, report in made.values())
    out = {}
    for name, (whole, tracks, report) in made.items():
        turn = 10 ** ((low - report["ganancia_db"]) / 20)
        out[name] = (whole * turn, {label: x * turn for label, x in tracks.items()}, {**report, "ganancia_db": round(low, 2)})
    return out


def inside(banks, folder):
    made = same_gain({name: mix(name, folder, banks) for name in VERSIONS})
    base.inside(banks, folder, tuple(VERSIONS), lambda name, *_: made[name])


def make(out, banks=sonido.BASE, redo=False):
    base.check_score(0)
    horn.check_line()
    check_score()
    return base.produce(out, banks, redo, __file__, labels(), SECONDS, (horn.HORN, *TAKES), len(base.BASES[horn.BASE]) + 2)


if __name__ == "__main__":
    sys.exit(base.main(doc=__doc__, inside=inside, make=make))
