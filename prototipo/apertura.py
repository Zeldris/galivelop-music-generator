#!/usr/bin/env python3
"""Las dos músicas de muestra de la apertura de Tarkor, P-hfva98 (GVMG-94): 36,6 s bajo la voz, y su montaje con la voz, la tormenta y los dibujos.

  python3 apertura.py comprobar [--base <carpeta>] [--voz <carpeta>] [--tormenta <wav>] [--dibujos <carpeta>]
  python3 apertura.py hacer --salida <carpeta> [--voz <carpeta>] [--tormenta <wav>] [--dibujos <carpeta>] [--base <carpeta>] [--rehacer]

No es una entrega: elige la persona tras la Escucha. En la raíz de `--salida`, fuera del repo, solo `1-anda.mp4` y `2-hoguera.mp4`; lo demás, en `pistas/`.
La elegida irá en `entera.py` en lugar de sus escenas 3 y 4, y por eso va a su pulso. Los tiempos, en `apertura_tiempos.py`; la dirección, en
`docs/tasks/P-hfva98.md`. La tormenta es un WAV hecho aparte; sin ella se monta igual y se avisa. Sin limitador. Aquí no hay ni una frase del guion.
"""
import argparse
import hashlib
import json
import subprocess
import sys
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))     # dentro de la imagen se corre con -I
import arreglos  # noqa: E402
import defectos  # noqa: E402
import eco  # noqa: E402
import entera  # noqa: E402
import marcha  # noqa: E402
import procedencia  # noqa: E402
import sonido  # noqa: E402
import tribu  # noqa: E402
from apertura_tiempos import ECHO_END, FALL, IMAGES, SCREAM, SECONDS, VOICE, VOICE_STOPS  # noqa: E402

RATE, BEAT = sonido.RATE, entera.BEAT
FRAMES = round(SECONDS * RATE)                      # 1.756.800: lo que duran la música, la tormenta y la mezcla
STORM_DB = 0.0                                      # ganancia de la tormenta en la mezcla
UNDER_LU = 15.0                                     # lo que queda la música por debajo de la voz en los párrafos con música
SOLO_LUFS = -24.0                                   # la música sola, medida en esos mismos párrafos
MIX_PEAK = -2.0                                     # dBTP de la mezcla como mucho; si no cabe, baja todo a la vez
VOICE_FOLDER = Path.home() / ".local/share/galivelop-voice/proyectos/portal/escucha/entrega-2026-12-30-tarkor-apertura/elegida"
PICTURES = Path.home() / "Desktop/images-social/galivelop/Tarkor/2027-01"
PICTURE = {"hondonada": "tarkor-1-hondonada.png", "nino": "tarkor-2-gorhorn-nino.png", "hoy": "tarkor-3-gorhorn-hoy.png"}
LABELS = ((*FALL, "aquí cae de rodillas"), (SCREAM[0], ECHO_END, "aquí van el grito y su eco"))
VIDEO_SIZE, FPS = (1920, 1080), 30
BANKS = ("vsco2", "vcsl")

# La rejilla: dos tramos, cada uno con su principio. El primero nace con la voz del párrafo 2; el segundo cuenta hacia atrás desde la escena 5.
FIRST_AT = IMAGES["nino"]
BLOW = 15                                           # pulso del primer tramo en el que las rodillas tocan el suelo: 15,18 s
BARS = 7
SECOND_AT = SECONDS - BARS * 4 * BEAT               # 21,33 s: el primer pulso no se toca, que aún es del eco
FADE = (15.35, 15.92)                               # el golpe se apaga aquí y desde el final todo es cero
SILENCE = (15.92, IMAGES["hoy"])
END_FADE = (SECONDS - 0.12, SECONDS)
EDGE_IN_S = 0.02                                    # y la mezcla entra así: la tormenta puede venir ya fuerte desde la primera muestra
FAR = 0.6                                           # lo que suena antes del primer tramo, al menos a esta distancia
TOP = 57                                            # nota más alta: por encima ya sería melodía
# Lo que sube la música donde la voz calla, y en el párrafo 3, que vuelve firme: (segundo, dB).
RIDE = ((VOICE_STOPS, 0), (FALL[0], 5), (SILENCE[0], 5), (SILENCE[1], 2.5), (28.1, 2.5), (28.35, 4), (28.75, 4), (29.0, 0), (35.1, 0), (35.6, 3), (SECONDS, 3))
SCORED = (2, 3, 4)                                  # párrafos con música debajo


def second_of(beat, start):
    return start + beat * BEAT


# --- Lo escrito ------------------------------------------------------------------------------------------------------------------------------
# Notas: (nota, pulso, duración en pulsos, fuerza). Golpes: (tambor, fuerza, pulso, posición, distancia). Los pulsos, desde el principio de su tramo.

def hands(strokes, level=0):
    """[(pulso, fuerza)] a dos manos: se turnan."""
    return [("mano", force + level, beat, -0.3 if i % 2 else 0.3, 0.0) for i, (beat, force) in enumerate(strokes)]


def drum(name, strokes, pan=0.0):
    return [(name, force, beat, pan, 0.0) for beat, force in strokes]


def roll(start, end, each, low, high):
    """[(pulso, fuerza)] cada `each` pulsos, creciendo."""
    count = round((end - start) / each)
    return [(start + i * each, round(low + (high - low) * i / (count - 1))) for i in range(count)]


def blow():
    """Las rodillas en el suelo: un golpe, y nada más."""
    return drum("bombo", [(BLOW, 114)]) + drum("maza", [(BLOW, 110)])


def walk_first():
    """El contrabajo entra a zancadas, anda cada vez más junto y se queda colgado en la sensible; cae al re con las rodillas."""
    bass = [(38, 0, .9, 82), (41, 2, .8, 72), (40, 3, .8, 74),
            (38, 4, .9, 84), (36, 5.5, .4, 70), (40, 6, .8, 76), (41, 7, .8, 78),
            (43, 8, .8, 86), (41, 9, .8, 80), (45, 10, .8, 90), (46, 11, .45, 92), (49, 11.5, .9, 98),
            (38, BLOW, .5, 112)]
    hits = hands([(1, 66), (3, 60), (5, 70), (6.5, 54), (7, 68), (7.5, 58), (8.5, 62), (9, 76), (9.5, 64), (10.5, 70), (11, 82), (11.5, 78),
                  (12, 84), (12.5, 70), (13, 56)])
    return {"suelo": bass}, hits + drum("bombo", [(8, 74), (10, 80), (11, 86)]) + blow()


def walk_second():
    """Vuelve andando a cada pulso; en el hueco contestan las manos; con la promesa entran el bombo, la tuba y los trombones, en notas largas."""
    bass = [(33, .5, .4, 72), (38, 1, .8, 86), (41, 2, .8, 76), (43, 3, .8, 78),
            (36, 4, .8, 86), (40, 5, .8, 76), (43, 6, .8, 78), (40, 7, .8, 76),
            (34, 8, .8, 86), (38, 9, .8, 76), (41, 9.5, .4, 68), (43, 10, .8, 80), (41, 11, .8, 76),
            (33, 12, .9, 90), (40, 15, .8, 78),
            (38, 16, .8, 90), (45, 17, .8, 78), (43, 18, .8, 82), (41, 19, .8, 80),
            (34, 20, .8, 90), (38, 21, .8, 80), (36, 22, .8, 90), (40, 23, .8, 84),
            (33, 24, .8, 94), (40, 25, .8, 86), (33, 26, .8, 92), (37, 27, .8, 96)]
    tuba = [(38, 16, 3.8, 66), (34, 20, 1.9, 72), (36, 22, 1.9, 78), (33, 24, 3.9, 86)]
    slides = [(n, at, length, force) for at, length, force, chord in
              ((16, 3.8, 58, (45, 50)), (20, 1.9, 64, (46, 53)), (22, 1.9, 70, (48, 52)), (24, 3.9, 80, (45, 49))) for n in chord]
    hits = hands([(1, 72), (3, 66), (3.5, 54), (5, 74), (6.5, 56), (7, 70), (9, 74), (11, 70), (11.5, 58),
                  (12.5, 66), (13, 84), (13.25, 68), (13.5, 78), (13.75, 70), (14, 86), (15, 70),
                  (17, 76), (17 + 2 / 3, 60), (19, 74), (21, 78), (21 + 2 / 3, 64), (23, 78), (23 + 2 / 3, 68), (24 + 2 / 3, 66), (25, 82), (25 + 2 / 3, 70),
                  *roll(26, 28, 1 / 3, 74, 96)])
    hits += drum("bombo", [(4, 76), (8, 78), (10, 72), (12, 84), (14, 80), (16, 88), (18, 82), (19.5, 72), (20, 92), (22, 86), (23, 78), (24, 96), (26, 94),
                           (27, 98), (27 + 2 / 3, 92)])
    hits += drum("maza", [(20, 74), (24, 82), (26, 84), (27, 90)])
    return {"suelo": bass, "ronco": tuba, "canto": slides}, hits


ROUND_PANS = (-0.6, -0.2, 0.2, 0.6, 0.45, 0.15, -0.15, -0.45)       # el corro: la mano pasa de uno a otro


def circle(bar, loud, level=0, skip=()):
    """Un compás de la mano que anda en corcheas suaves de `gorhorn.hoguera`, repartida en corro. `loud`: qué corcheas llevan el acento."""
    return [("mano", (74 if i in loud else 54 if i % 2 == 0 else 48) + level, bar * 4 + i / 2, ROUND_PANS[i], 0.1) for i in range(8) if i not in skip]


def heart(bar, level=0, beats=(0, 1.5)):
    """El corazón de `gorhorn.floor`: bombo y, muy por debajo, la maza que le da cuerpo."""
    force = {0: (80, 66), 1.5: (74, 56)}
    return [(name, f + level, bar * 4 + at, 0.0, 0.0) for at in beats for name, f in zip(("bombo", "maza"), force.get(at, (76, 60)))]


def fire_first():
    """Un latido muy lejos bajo la tormenta, que calla cuando ella afloja; luego el corro se enciende, compás a compás, y se apaga antes del golpe."""
    far = [("bombo", force, beat, 0.0, 0.9) for beat, force in ((-12, 92), (-10.5, 84), (-8, 92), (-6.5, 84), (-2.5, 88))]
    hits = heart(0) + circle(0, (0, 5), -4, skip=(1, 3)) + heart(1, 4) + circle(1, (3, 6), 2)
    hits += heart(2, 9, (0, 1.5, 3)) + circle(2, (2, 5, 7), 9) + [("maza", f, b, p, 0.0) for b, f, p in ((10, 70, -.5), (10.5, 74, .5), (11.5, 82, -.4))]
    hits += drum("bombo", [(12, 90)]) + drum("maza", [(12, 84)]) + drum("maza", [(13, 66)], 0.4)
    return {}, far + hits + blow()


def fire_second():
    """El corro vuelve entero; en el hueco se contestan las mazas; con la promesa crecen los bombos y el metal grave respira con ellos, solo al final."""
    hits = circle(0, (2, 5), skip=(0,)) + heart(0, 0, (1.5, 3))
    hits += heart(1, 2) + circle(1, (0, 3, 6), 2) + heart(2, 3) + circle(2, (2, 5), 3)
    hits += heart(3, 6, (0,)) + [("maza", f, b, p, 0.0) for b, f, p in ((12.5, 74, -.5), (13, 84, .5), (13.25, 72, .2), (13.5, 80, -.5), (14, 88, 0.0))]
    hits += circle(3, (6,), 2, skip=(1, 2, 3))
    hits += heart(4, 8, (0, 1.5, 3)) + circle(4, (1, 4, 6), 5) + heart(5, 13, (0, 1.5, 2.5)) + circle(5, (3, 7), 8)
    hits += heart(6, 18, (0, 1.5, 2, 3, 3.5)) + circle(6, (0, 3, 5, 7), 12)
    hits += [("mano", f, b, -.35 if i % 2 else .35, 0.0) for i, (b, f) in enumerate(roll(26.25, 28.25, .5, 70, 88))]
    puffs = ((20, 1.3, 68, 38, (45, 50)), (21.5, .9, 64, 38, (45, 50)), (22.5, 1.3, 74, 34, (46, 53)), (24, 1.3, 82, 36, (43, 48)),
             (25.5, .45, 78, 33, (45, 49)), (26, .9, 86, 33, (45, 49)), (27, .45, 88, 33, (45, 49)), (27.5, .45, 92, 33, (45, 49)))
    return {"ronco": [(low, at, length, force) for at, length, force, low, _ in puffs],
            "canto": [(n, at, length, force - 8) for at, length, force, _, chord in puffs for n in chord]}, hits


PARTS = {"suelo": entera.PARTS["suelo"], "ronco": entera.PARTS["ronco"], "canto": ("trombones", -5, 0.2)}
# `tambores`: dB de los tambores respecto a las notas, medidos en `ventana`, donde suenan los dos.
SAMPLES = {
    "anda": {"que": "El contrabajo pellizcado anda con las manos; con la promesa crecen el bombo y el metal grave, en notas largas", "tambores": 0.0,
             "ventana": (23.6, 27.8), "tramos": (walk_first, walk_second)},
    "hoguera": {"que": "Tambores graves en corro, sin contrabajo; el metal grave entra solo al final y respira con los golpes", "tambores": 3.0,
                "ventana": (32.3, 36.4), "tramos": (fire_first, fire_second)},
}


def entries(name):
    """Los dos tramos de una muestra, como bloques de `entera.py`, en segundos de la apertura."""
    out = []
    for number, (write, start) in enumerate(zip(SAMPLES[name]["tramos"], (FIRST_AT, SECOND_AT)), 1):
        notes, hits = write()
        entry = entera.block(f"{name}-{number}", 3, 0, SAMPLES[name]["ventana"],
                             {v: [(n, second_of(b, start), d * BEAT, f) for n, b, d, f in ns] for v, ns in notes.items()},
                             [(d, f, second_of(b, start), p, far) for d, f, b, p, far in hits])
        out.append({**entry, "huecos": (SILENCE,)})
    return out


def shapes(entry, start):
    """{compás: qué suena y en qué sitio}, sin mirar notas ni fuerzas: con las mismas entradas, el oído oye el mismo compás."""
    bars = {}
    events = [(h[0], h[2]) for h in entry["golpes"]] + [(v, n[1]) for v, ns in entry["notas"].items() for n in ns]
    for what, at in events:
        beat = round((at - start) / BEAT, 3)
        bars.setdefault(int(beat // 4), set()).add((what, round(beat % 4, 2)))
    return bars


def longest_repeat(bars):
    longest = run = 1
    for bar in sorted(bars):
        run = run + 1 if bars[bar] == bars.get(bar - 1) else 1
        longest = max(longest, run)
    return longest


def has_motif(hits):
    """Tres golpes graves seguidos a la distancia del motivo de la escena 10, mirando todos o solo los más fuertes."""
    for softest in (0, 80, 90, 100):
        times = sorted({round(h[2], 3) for h in hits if h[0] in ("bombo", "maza") and h[1] >= softest})
        if any(abs(b - a - entera.MOTIF_GAP) < 0.06 and abs(c - b - entera.MOTIF_GAP) < 0.06 for a, b, c in zip(times, times[1:], times[2:])):
            return True
    return False


def check_music(name, parts=None):
    """Lo que piden la dirección y el encargo, sobre lo escrito. `parts`: los dos tramos, si no son los de la muestra."""
    first, second = parts or entries(name)
    hits = first["golpes"] + second["golpes"]
    notes = [(voice, *n) for entry in (first, second) for voice, ns in entry["notas"].items() for n in ns]
    for voice, note, at, length, force in notes:
        if voice not in PARTS:
            raise ValueError(f"{name}: voz sin instrumento: {voice}")
        if note > TOP:
            raise ValueError(f"{name}, {voice}: {sonido.note_name(note)} es demasiado aguda")
        if at < FIRST_AT or at + length > SECONDS + 1e-6:
            raise ValueError(f"{name}, {voice}: la nota de {at:.2f} s se sale de la música")
    if not all(1 <= force <= 127 for force in [n[4] for n in notes] + [h[1] for h in hits]):
        raise ValueError(f"{name}: fuerza fuera de margen")
    unknown = sorted({h[0] for h in hits} - set(marcha.DRUM_GAIN))
    if unknown:
        raise ValueError(f"{name}: tambor sin ganancia: {', '.join(unknown)}")
    if any(not 0 <= h[2] < SECONDS for h in hits):
        raise ValueError(f"{name}: un golpe fuera de la apertura")
    if any(h[2] < FIRST_AT - 1e-6 and (h[4] < FAR or h[0] != "bombo") for h in hits):
        raise ValueError(f"{name}: antes de {FIRST_AT:g} s solo cabe un latido lejano")
    fall = second_of(BLOW, FIRST_AT)
    spans = [(at, at + length) for _, _, at, length, _ in notes] + [(h[2], h[2]) for h in hits]
    if any(at < SILENCE[1] - 1e-6 and end > SILENCE[0] for at, end in spans) or any(fall + 0.01 < at < SILENCE[1] - 1e-6 for at, _ in spans):
        raise ValueError(f"{name}: algo suena en el sitio del grito")
    if not any(abs(h[2] - fall) < 0.01 and h[0] == "bombo" for h in hits):
        raise ValueError(f"{name}: falta el golpe de la caída")
    for entry, start in ((first, FIRST_AT), (second, SECOND_AT)):
        if longest_repeat(shapes(entry, start)) > 4:
            raise ValueError(f"{name}: el mismo compás más de cuatro veces seguidas")
    if has_motif(hits):
        raise ValueError(f"{name}: suena el motivo de los tres golpes, que se guarda para la escena 10")


def check_all():
    for name in SAMPLES:
        check_music(name)


def problems(base):
    """Lo que falta en los bancos."""
    reach, drums = {}, set()
    for entry in (e for name in SAMPLES for e in entries(name)):
        drums |= {h[0] for h in entry["golpes"]}
        for voice, notes in entry["notas"].items():
            reach.setdefault(PARTS[voice][0], set()).update(n[0] for n in notes)
    with tribu.own_instruments():
        found = sonido.missing(base, works=[], reach=reach, any_layer=True)
    return found + [f"faltan golpes de «{d}»" for d in sorted(drums) if not all(tribu.takes(base, d))]


# --- Dentro de la imagen ---------------------------------------------------------------------------------------------------------------------

def render(base, folder, name, hall):
    """Toca una: cada tramo por su lado, para que del primero no quede nada en el silencio."""
    import numpy as np
    from scipy.io import wavfile
    facts, used, buses = {}, {}, []
    room = 10 ** (marcha.ROOM_DB / 20)
    for entry in entries(name):
        entry = entera.humanized(entry, sonido.SEED)
        notes, drums = np.zeros((FRAMES, 2)), np.zeros((FRAMES, 2))
        for voice, mine in entry["notas"].items():
            instrument, gain, pan = PARTS[voice]
            events = sonido.damped([(n, force, at, at + d + 0.02) for n, at, d, force in sorted(mine, key=lambda x: (x[1], x[0]))])
            notes += eco.voice_bus(base, folder, f"{entry['nombre']}-{voice}", (voice, instrument, gain, pan), events, facts, used, FRAMES)
        for i, (which, gain) in enumerate(marcha.DRUM_GAIN.items()):
            mine = [h for h in entry["golpes"] if h[0] == which]
            if mine:
                (dry, send), _ = eco.hit_buses(base, mine, FRAMES, SECONDS, used, sonido.SEED + i)
                drums += (dry + eco.wet(send, hall) * room) * 10 ** (gain / 20)
        buses.append((notes + eco.wet(notes, hall) * room, drums))
    a, b = (round(s * RATE) for s in SAMPLES[name]["ventana"])
    balance = 10 ** ((tribu.middle_level(buses[1][0][a:b]) + SAMPLES[name]["tambores"] - tribu.middle_level(buses[1][1][a:b])) / 20)
    first, second = (notes + drums * balance for notes, drums in buses)
    first, back = eco.faded(first, FADE), round(SILENCE[1] * RATE)
    second[:back] = 0
    seconds, decibels = zip(*RIDE)
    mix = (first + second) * 10 ** (np.interp(np.arange(FRAMES) / RATE, seconds, decibels) / 20)[:, None]
    mix = eco.faded(mix, END_FADE)
    wavfile.write(folder / f"{name}.f64.wav", RATE, mix * 0.5 / np.abs(mix).max())
    mono = 10 * np.log10(np.mean(mix ** 2) / np.mean(mix.mean(1) ** 2))
    return {"bandas": sonido.shares(mix, RATE), "perdida_en_mono_db": round(float(mono), 1), "muestras_de_banco": {k: sorted(v) for k, v in used.items()}}


def inside(base, folder):
    hall = sonido.room()
    report = {name: render(Path(base), Path(folder), name, hall) for name in SAMPLES}
    (Path(folder) / "medidas.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))


# --- En el anfitrión: lo que llega de fuera -----------------------------------------------------------------------------------------------------

def pcm_of(path, what):
    """Los bytes de un WAV de fuera, o un fallo que dice cuál es y qué le pasa."""
    if not Path(path).is_file():
        raise SystemExit(f"falta {what}: {path}")
    try:
        return eco.read_pcm(Path(path))
    except (wave.Error, EOFError) as error:
        raise SystemExit(f"{what}: {path} no es un WAV que se pueda leer ({error})") from None


def check_storm(path):
    """El contrato de la tormenta: 48 kHz, 24 bits, estéreo y las muestras exactas de la apertura."""
    frames = len(pcm_of(path, "la tormenta")) // 6
    if frames != FRAMES:
        raise SystemExit(f"la tormenta: {path} tiene {frames} muestras y tienen que ser {FRAMES} ({SECONDS} s)")


def voice_layers(folder):
    """[(wav, segundo en que entra)] de los párrafos, comprobados con su SHA256SUMS y que cada uno acaba antes de que entre el siguiente."""
    folder = Path(folder)
    sums = folder / "SHA256SUMS"
    if not sums.is_file():
        raise SystemExit(f"falta {sums}: sin él no se sabe si la voz es la elegida")
    said = {line.split()[1].lstrip("*"): line.split()[0] for line in sums.read_text().splitlines() if len(line.split()) == 2}
    out = []
    ends = [*(start for start, _ in list(VOICE.values())[1:]), SECONDS]
    for (number, (start, _)), limit in zip(VOICE.items(), ends):
        wav = folder / f"{number:02d}.wav"
        seconds = len(pcm_of(wav, "la voz")) / 6 / RATE
        if said.get(wav.name) != procedencia.file_hash(wav):
            raise SystemExit(f"la voz: {wav} no coincide con SHA256SUMS")
        if start + seconds > limit + 1e-6:
            raise SystemExit(f"la voz: {wav.name} acaba en {start + seconds:.2f} s y pisa lo que entra en {limit:g}")
        out.append((wav, start))
    return out


def picture_files(folder):
    paths = [(Path(folder) / PICTURE[name], start) for name, start in IMAGES.items()]
    lost = [str(p) for p, _ in paths if not p.is_file()]
    if lost:
        raise SystemExit("faltan dibujos: " + ", ".join(lost))
    return paths


# --- En el anfitrión: el montaje ------------------------------------------------------------------------------------------------------------------

def join(layers, out):
    """Suma [(wav, dB, segundo en que entra)] en las muestras exactas de la apertura, a 32 bits, sin normalizar y con los dos bordes fundidos."""
    args, chains = [], []
    for i, (wav, gain, at) in enumerate(layers):
        args += ["-i", wav]
        chains.append(f"[{i}:a]volume={gain:.4f}dB:precision=double,adelay={round(at * RATE)}S:all=1[p{i}]")
    names = "".join(f"[p{i}]" for i in range(len(layers)))
    chains.append(f"{names}amix=inputs={len(layers)}:normalize=0:duration=longest,apad=whole_len={FRAMES},atrim=end_sample={FRAMES},"
                  f"afade=t=in:d={EDGE_IN_S},afade=t=out:st={END_FADE[0]:.3f}:d={END_FADE[1] - END_FADE[0]:.3f}[a]")
    arreglos.ffmpeg(*args, "-filter_complex", ";".join(chains), "-map", "[a]", "-ar", RATE, "-c:a", "pcm_f32le", out)


def level(wav, spans, work, band=""):
    """LUFS de unos tramos pegados, si se pide solo de una banda."""
    piece = work / "tramo.wav"
    keep = "+".join(f"between(t,{a},{b})" for a, b in spans)
    arreglos.ffmpeg("-i", wav, "-af", f"{band}asetnsamples=480,aselect='{keep}',asetpts=N/SR/TB", "-c:a", "pcm_f32le", piece)
    return sonido.loudness(piece)["lufs"]


PRESENCE = "highpass=f=1000,highpass=f=1000,lowpass=f=4000,lowpass=f=4000,"      # donde se entienden las consonantes


def by_paragraph(music, gain, voice, work):
    """Por párrafo: la voz, la música con la ganancia de la mezcla y cuánto queda debajo, en todo y de 1 a 4 kHz."""
    out = {}
    for number, span in VOICE.items():
        if number not in SCORED:
            continue
        got = {f"{what}{tag}": round(level(wav, [span], work, band) + db, 1) for what, wav, db in (("voz", voice, 0.0), ("musica", music, gain))
               for tag, band in (("_lufs", ""), ("_1_4khz_lufs", PRESENCE))}
        out[number] = {**got, "debajo_lu": round(got["voz_lufs"] - got["musica_lufs"], 1),
                       "debajo_1_4khz_lu": round(got["voz_1_4khz_lufs"] - got["musica_1_4khz_lufs"], 1)}
    return out


def top_between(wav, start, end):
    """El valor más alto de un WAV entre dos segundos, en pasos de 24 bits."""
    data = eco.read_pcm(wav)[round(start * RATE) * 6:round(end * RATE) * 6]
    return max(map(abs, eco.samples_of(data))) // 256


def write24(source, wav, gain):
    """El WAV acabado: comprueba que dura lo exacto."""
    arreglos.ffmpeg("-i", source, "-af", f"volume={gain:.4f}dB:precision=double", "-ar", RATE, "-c:a", "pcm_s24le", wav)
    frames = len(eco.read_pcm(wav)) // 6
    if frames != FRAMES:
        raise SystemExit(f"{wav.name}: {frames} muestras y tienen que ser {FRAMES}")


def clean(wav, silences):
    zeros = [{"desde_s": a, "hasta_s": b, "tipo": "cero"} for a, b in silences]
    found, measures = defectos.defect_problems(wav, {"silencios": zeros, "final": "cola"}, eco.read_pcm(wav), None)
    if found:
        raise SystemExit(f"{wav.name}: " + "; ".join(found))
    return measures


def picture(paths, folder, out):
    """Los dibujos, cada uno desde su segundo, y los rótulos de lo que aún falta. Sin sonido, y el mismo para las dos."""
    width, height = VIDEO_SIZE
    args, chains = [], []
    ends = [*(start for _, start in paths[1:]), SECONDS]
    for i, ((path, start), end) in enumerate(zip(paths, ends)):
        args += ["-loop", 1, "-framerate", FPS, "-t", round(end - start, 3), "-i", path]
        chains.append(f"[{i}:v]scale={width}:{height}:force_original_aspect_ratio=increase:flags=lanczos,crop={width}:{height},setsar=1,format=yuv420p[v{i}]")
    texts = []
    for i, (start, end, label) in enumerate(LABELS):
        file = Path(folder) / f"rotulo-{i}.txt"
        file.write_text(label, encoding="utf-8")
        texts.append(f"drawtext=fontfile={eco.FONT}:textfile={file}:expansion=none:fontsize=54:fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=24:"
                     f"x=(w-text_w)/2:y=h-190:enable='gte(t,{start})*lt(t,{end})'")
    chains.append("".join(f"[v{i}]" for i in range(len(paths))) + f"concat=n={len(paths)}:v=1:a=0,{','.join(texts)}[v]")
    arreglos.ffmpeg(*args, "-filter_complex", ";".join(chains), "-map", "[v]", "-c:v", "libx264", "-preset", "veryfast", "-crf", 18, "-pix_fmt", "yuv420p",
                    "-r", FPS, "-t", SECONDS, out)


def outputs():
    """Todo lo que escribe la orden, desde `--salida`."""
    return {"pistas", "pistas/medidas.json", "pistas/fuentes.json", *(f"{i}-{n}.mp4" for i, n in enumerate(SAMPLES, 1)),
            *(f"pistas/{kind}-{n}.wav" for n in SAMPLES for kind in ("musica", "mezcla"))}


def check_folder(out, redo=False):
    """`--salida` se sustituye entera: fuera del repo y solo con lo de esta orden."""
    sonido.check_outside_repo(out)
    if Path(out).is_symlink():
        raise SystemExit(f"{out} es un enlace: da la carpeta de verdad en --salida")
    out = Path(out).resolve()
    old = tribu.old_copy(out)
    if old.exists():
        raise SystemExit(f"quedó una copia de un intento anterior en {old}: mírala antes de seguir")
    if not out.exists():
        return
    if not out.is_dir():
        raise SystemExit(f"{out} existe y no es una carpeta: elige otra en --salida")
    there = {str(p.relative_to(out)) for p in out.rglob("*")}
    foreign = sorted(there - outputs())
    if foreign:
        raise SystemExit(f"en {out} hay cosas que no son de apertura.py ({', '.join(foreign)}): elige otra carpeta en --salida")
    if there and not redo:
        raise SystemExit(f"en {out} ya hay muestras: para sustituirlas, --rehacer")


def check_inputs(base, voice, storm, pictures):
    """(párrafos, dibujos). Todo lo que puede faltar se mira antes de tocar nada."""
    check_all()
    layers, paths = voice_layers(voice), picture_files(pictures)
    if storm is not None:
        check_storm(storm)
    if not eco.FONT.is_file():
        raise SystemExit(f"falta la letra para el vídeo: {eco.FONT}")
    found = problems(base)
    if found:
        raise SystemExit("No se puede tocar; instálalo como dice motor/muestreado.md:\n- " + "\n- ".join(found))
    return layers, paths


def make(base, out, voice=VOICE_FOLDER, storm=None, pictures=PICTURES, redo=False):
    check_folder(out, redo)
    layers, paths = check_inputs(base, voice, storm, pictures)
    if storm is None:
        print("aviso: sin --tormenta, las dos se montan sin ella", file=sys.stderr)
    base, out = Path(base).resolve(), Path(out).resolve()
    (base / "trabajo").mkdir(exist_ok=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    with eco.temporary(base / "trabajo", "apertura-") as work, eco.temporary(out.parent, ".nuevas-") as new:
        subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{base}:{base}:ro", "-v", f"{work}:{work}", "-v",
                        f"{Path(__file__).resolve().parent}:/p:ro", sonido.IMAGE, "python3", "-I", "/p/apertura.py", "dentro", "--base", str(base),
                        "--trabajo", str(work)], check=True)
        card = fill(work, new, layers, storm, paths)
        new.chmod(0o755)
        check_folder(out, redo)        # otra vez: en lo que dura el cálculo puede haber llegado algo ajeno
        tribu.swap(new, out)
    return card


def fill(work, new, layers, storm, paths):
    """Escribe en `new` las músicas, las mezclas, los vídeos y las fichas, con lo que dejó el contenedor en `work`."""
    tracks = new / "pistas"
    tracks.mkdir()
    report = json.loads((work / "medidas.json").read_text())
    spans = [VOICE[n] for n in SCORED]
    speech = work / "voz.wav"
    join([(wav, 0.0, at) for wav, at in layers], speech)
    said = level(speech, spans, work)
    raws = {name: work / f"{name}.f64.wav" for name in SAMPLES}
    # Las dos, igual de fuertes bajo la voz; y desde ahí, la misma ganancia para las dos en la mezcla.
    solo, gains = sonido.shared_gain({n: {"lufs": level(raw, spans, work), "pico": sonido.loudness(raw)["pico"]} for n, raw in raws.items()}, SOLO_LUFS)
    music_db = said - UNDER_LU - solo
    air = [] if storm is None else [(Path(storm), STORM_DB, 0.0)]
    mixes = {}
    for name, raw in raws.items():
        write24(raw, tracks / f"musica-{name}.wav", gains[name])
        mixes[name] = work / f"mezcla-{name}.f32.wav"
        join([(tracks / f"musica-{name}.wav", music_db, 0.0), *((wav, 0.0, at) for wav, at in layers), *air], mixes[name])
    whole = min([0.0] + [MIX_PEAK - 0.3 - sonido.loudness(mix)["pico"] for mix in mixes.values()])      # 0,3: lo que puede subir el AAC
    image = work / "imagen.mp4"
    picture(paths, work, image)
    catalogue = procedencia.load()
    pieces, measured = {}, {}
    for number, name in enumerate(SAMPLES, 1):
        music, mix = tracks / f"musica-{name}.wav", tracks / f"mezcla-{name}.wav"
        write24(mixes[name], mix, whole)
        clean(music, [(0, FIRST_AT), SILENCE])
        clean(mix, [] if storm else [(0, VOICE[1][0]), (VOICE[1][1], VOICE[2][0]), SILENCE])
        if top_between(music, *SILENCE):
            raise SystemExit(f"{music.name}: el sitio del grito no está a cero")
        video = new / f"{number}-{name}.mp4"
        arreglos.ffmpeg("-i", image, "-i", mix, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "320k", "-t", SECONDS,
                        "-movflags", "+faststart", video)
        final, coded = sonido.loudness(mix), sonido.loudness(video)
        if max(final["pico"], coded["pico"]) > MIX_PEAK:
            raise SystemExit(f"{mix.name}: el pico, {final['pico']} dBTP y {coded['pico']} en el mp4, pasa de {MIX_PEAK}")
        measured[name] = {"que": SAMPLES[name]["que"], "musica_sola": sonido.loudness(music), "mezcla": {**final, "pico_mp4": coded["pico"]},
                          "parrafos": by_paragraph(music, music_db, speech, work),
                          "musica_en_el_grito_pasos_de_24_bits": top_between(music, SCREAM[0], ECHO_END),
                          **report[name]}
        for wav in (music, mix):
            pieces[wav.stem] = {"sha256": hashlib.sha256(wav.read_bytes()).hexdigest(), "fuentes": list(BANKS), "composicion": procedencia.OWN}
    delivery = {"piezas": pieces, "creditos": procedencia.credits(BANKS, catalogue)}
    found, _ = procedencia.delivery_problems(delivery, catalogue)
    if found:
        raise SystemExit("procedencia:\n- " + "\n- ".join(found))
    delivery["licencias"] = {b: {k: catalogue["fuentes"][b][k] for k in ("nombre", "autor", "url", "licencia")} for b in BANKS}
    outside = [("voz", wav) for wav, _ in layers] + [("dibujo", p) for p, _ in paths] + ([("tormenta", Path(storm))] if storm else [])
    delivery["de_fuera"] = [{"que": what, "archivo": p.name, "sha256": procedencia.file_hash(p)} for what, p in outside]
    delivery["nota"] = "Las licencias de lo de fuera van en la ficha de quien lo hizo: aquí solo se sabe qué archivo se usó."
    card = {"que_es": "Dos muestras para decidir de oído. No es una entrega: las cifras son hechos, no calidad.", "limitador": "no hay", "semilla": sonido.SEED,
            "pulsos_por_minuto": round(60 / BEAT), "muestras": FRAMES, "voz_lufs": said, "musica_en_la_mezcla_db": round(music_db, 2),
            "tormenta_db": STORM_DB if storm else None, "todo_db": round(whole, 2), "candidatas": measured}
    (tracks / "fuentes.json").write_text(json.dumps(delivery, ensure_ascii=False, indent=1) + "\n")
    (tracks / "medidas.json").write_text(json.dumps(card, ensure_ascii=False, indent=1) + "\n")
    return card


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("orden", choices=("comprobar", "hacer", "dentro"))
    parser.add_argument("--base", default=str(sonido.BASE))
    parser.add_argument("--salida")
    parser.add_argument("--voz", default=str(VOICE_FOLDER), help="carpeta con 01.wav a 04.wav y su SHA256SUMS")
    parser.add_argument("--tormenta", help=f"WAV de 48 kHz, 24 bits, estéreo y {FRAMES} muestras")
    parser.add_argument("--dibujos", default=str(PICTURES))
    parser.add_argument("--trabajo")
    parser.add_argument("--rehacer", action="store_true", help="sustituye lo que ya haya en --salida")
    args = parser.parse_args(argv)
    if args.orden == "dentro":
        with tribu.own_instruments():
            inside(args.base, args.trabajo)
        return 0
    if args.orden == "comprobar":
        check_inputs(args.base, args.voz, args.tormenta, args.dibujos)
        print("Está todo: la música, los bancos, la voz y los dibujos" + (", y la tormenta." if args.tormenta else "; la tormenta no se ha mirado."))
        return 0
    if not args.salida:
        parser.error("hacer necesita --salida")
    card = make(args.base, args.salida, args.voz, args.tormenta, args.dibujos, args.rehacer)
    print(json.dumps({k: card[k] for k in ("voz_lufs", "musica_en_la_mezcla_db", "tormenta_db", "todo_db")}, ensure_ascii=False))
    for name, sample in card["candidatas"].items():
        print(name, json.dumps({k: v for k, v in sample.items() if k not in ("que", "muestras_de_banco")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
