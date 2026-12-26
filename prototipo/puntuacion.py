#!/usr/bin/env python3
"""La Puntuación (GVMG-10): ordena candidatas de un mismo Encargo por lo que se parece su timbre a lo que la persona ya aprobó.

  python3 puntuacion.py ordenar <encargo> <pieza> <audio.wav>...
  python3 puntuacion.py medir <audio>...          el timbre, para apuntarlo en familias.json

No bloquea ni decide: lo que bloquea es del comprobador, que no la importa, y elige la persona. El porqué, en `docs/tasks/GVMG-10.md`.
"""
import argparse
import math
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import comprobador  # noqa: E402
import encargo  # noqa: E402
import familias  # noqa: E402

FLOOR = -40                 # lo que una banda tiene por debajo de esto respecto del total no cuenta
AT_ONCE = 4                 # cuántos archivos se miden a la vez
REMINDER = "Ordena solo por parecido de timbre con lo aprobado: no dice cuál es buena. Elige la persona."


def timbre(path):
    """El nivel de cada banda respecto del total, en todo el archivo, en dB. ValueError si no hay nada que medir."""
    try:
        frames = comprobador.envelope(path)
    except (OSError, subprocess.CalledProcessError):
        raise ValueError("no es un audio que se pueda leer (o no existe)") from None
    mean = comprobador.Levels(frames, 0.0).mean(0, len(frames))
    if not mean[0] > 0:
        raise ValueError("no suena nada: no tiene timbre que medir")
    return [round(max(comprobador.db(band) - comprobador.db(mean[0]), FLOOR), 2) for band in mean[1:]]


def distance(one, other):
    """La media cuadrática de las diferencias por banda."""
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(one, other)) / len(one))


def references(data, family):
    """(las aprobadas con que comparar, si son las de todas las familias porque la suya no llega a dos)."""
    own = data.get(family, {}).get("aprobadas", [])
    if len(own) >= 2:
        return own, False
    return [entry for each in data.values() for entry in each.get("aprobadas", [])], True


def band_name(index):
    low, high = familias.BANDS[index]
    return f"{low}-{high} Hz" if high else f"de {low} Hz en adelante"


def closest(levels, approved):
    """(distancia, aprobada más cercana, banda que más se aparta de ella, cuántos dB de más o de menos)."""
    near = min(approved, key=lambda entry: distance(levels, entry["timbre"]))
    apart = [a - b for a, b in zip(levels, near["timbre"])]
    band = max(range(len(apart)), key=lambda k: abs(apart[k]))
    return distance(levels, near["timbre"]), near["pieza"], band, apart[band]


def look(path, piece):
    """(por qué no se ha podido mirar o None, fallos de las Medidas, timbre o None) de una candidata."""
    try:
        comprobador.open_audio(Path(path))
    except ValueError as error:
        return str(error), [], None
    except OSError as error:
        return f"no se puede leer: {error}", [], None
    found, _ = comprobador.audio_problems(path, piece)
    blind = next((line for line in found if line.startswith("audio: no se ha podido mirar")), None)
    if blind or found:
        return blind, found, None
    try:
        return None, [], timbre(path)
    except ValueError as error:
        return str(error), [], None


def measured(path):
    path = Path(path)
    try:
        broken = comprobador.header_problem(path) if path.is_file() else None
        if broken:
            return broken, None
        comprobador.open_audio(path)
        return None, timbre(path)
    except ValueError as error:
        return str(error), None
    except OSError as error:
        return f"no se puede leer: {error}", None


def each(function, *values):
    """`function` sobre cada archivo, en procesos aparte y `AT_ONCE` como mucho."""
    with ProcessPoolExecutor(max_workers=min(AT_ONCE, len(values[0]))) as pool:
        return list(pool.map(function, *values))


def measure(paths):
    code = 0
    for path, (why, levels) in zip(paths, each(measured, paths)):
        if why:
            code = 1
            encargo.say(f"no se ha podido medir {path}: {why}")
        else:
            encargo.say(f"{comprobador.sha256_of(path)} {levels} {path}")
    return code


def rank(order_name, piece_name, paths):
    try:
        order = encargo.load(comprobador.brief(order_name))
    except ValueError as error:
        encargo.say(f"no se puede ordenar: el Encargo {order_name} no se puede usar")
        for line in str(error).splitlines():
            encargo.say(f"  {line}")
        return 1
    piece = order["piezas"].get(piece_name)
    if piece is None:
        encargo.say(f"no se puede ordenar: {order['id']} no tiene la pieza «{piece_name}»; tiene {', '.join(order['piezas'])}")
        return 1
    try:
        data = familias.load()
    except ValueError as error:
        for line in str(error).splitlines():
            encargo.say(f"no se puede ordenar: {familias.PATH.name}: {line}")
        return 1
    approved, borrowed = references(data, piece["familia"])
    if not approved:
        encargo.say("no se puede ordenar: no hay ninguna pieza aprobada con que comparar")
        return 1
    if borrowed:
        encargo.say(f"la familia {piece['familia']} tiene menos de dos aprobadas: se compara con las de todas las familias")
    ranked, failed, unseen = [], [], []
    for path, (why, found, levels) in zip(paths, each(look, paths, [piece] * len(paths))):
        if why:
            unseen.append((path, why))
        elif found:
            failed.append((path, found))
        else:
            ranked.append((*closest(levels, approved), path))
    for place, (apart, name, band, by, path) in enumerate(sorted(ranked, key=lambda one: one[0]), 1):
        encargo.say(f"{place}. {path}: distancia {apart:.2f} dB; la aprobada más cercana es {name}; "
                    f"lo que más se aparta, {band_name(band)}, {abs(by):.1f} dB {'más' if by > 0 else 'menos'}")
    for path, found in failed:
        encargo.say(f"sin ordenar, no pasa las Medidas: {path}")
        for line in found:
            encargo.say(f"  {line}")
    for path, why in unseen:
        encargo.say(f"sin ordenar, no se ha podido mirar: {path}: {why}")
    encargo.say(REMINDER)
    return 1 if unseen else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Ordena candidatas por parecido de timbre con lo aprobado")
    commands = parser.add_subparsers(dest="command", required=True)
    order = commands.add_parser("ordenar", help="ordena las candidatas de una pieza de un Encargo")
    order.add_argument("encargo")
    order.add_argument("pieza")
    order.add_argument("audios", nargs="+", type=Path)
    commands.add_parser("medir", help="el timbre de cada audio").add_argument("audios", nargs="+", type=Path)
    args = parser.parse_args(argv)
    if args.command == "medir":
        return measure(args.audios)
    return rank(args.encargo, args.pieza, args.audios)


if __name__ == "__main__":
    sys.exit(main())
