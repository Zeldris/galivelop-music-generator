#!/usr/bin/env python3
"""De dónde sale lo que suena en una pieza, si se puede usar (D-17) y a quién hay que citar (GVMG-32).

  python3 procedencia.py catalogo                            el catálogo, `fuentes.json`, está bien
  python3 procedencia.py creditos <id>…                      los créditos de esas fuentes
  python3 procedencia.py disco [--base <carpeta>]            lo instalado es lo del catálogo
  python3 procedencia.py entrega <P-…|archivo> [--ficha <json>]   lo que declara una entrega

Dice «vale» o cada fallo con su sitio, y sale con 1 si hay alguno. Todo está en `docs/tasks/GVMG-32.md`. Solo biblioteca estándar y no importa
nada de lo que compone.
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import encargo

PATH = Path(__file__).resolve().parent / "fuentes.json"
SCHEMA = "gvmg.fuentes/1"
BASE = Path.home() / ".local/share/galivelop-audio"
BANKS_IN = "muestreado/bancos"
OWN = "propia"
# Aquí y no en el JSON, para que añadir una licencia pase por revisión.
LICENCES = ("CC0-1.0", "PDM-1.0", "dominio-publico", "CC-BY-3.0", "CC-BY-4.0", "MIT", "Apache-2.0", "BSD-2-Clause")
CREDITED = {"CC-BY-3.0": ("CC BY 3.0", "https://creativecommons.org/licenses/by/3.0/"),
            "CC-BY-4.0": ("CC BY 4.0", "https://creativecommons.org/licenses/by/4.0/")}
FORBIDDEN = re.compile(r"(?<![a-z])(NC|ND|SA)(?![a-z])", re.IGNORECASE)
PINNED = ("banco", "modelo", "programa")         # se instalan de un repositorio: commit y huella de su licencia
FILED = ("grabacion", "partitura")               # un archivo: su ruta desde `BASE` y su huella
COMMON = ("tipo", "nombre", "autor", "url", "licencia", "licencia_en", "comprobada")
HEX = {"commit": 40, "licencia_sha256": 64, "sha256": 64}
AUDIO = re.compile(r"\.(wav|flac|aif|aiff|ogg|mp3|sfz)$", re.IGNORECASE)


def read_json(path, what):
    """El objeto JSON de un archivo. ValueError, con el motivo, si no se puede."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=encargo.without_repeats)
    except (OSError, UnicodeDecodeError) as error:
        raise ValueError(f"{what}: no se puede leer: {error}") from None
    except json.JSONDecodeError as error:
        raise ValueError(f"{what}: no es JSON: {error}") from None
    except RecursionError:
        raise ValueError(f"{what}: el JSON está demasiado anidado para leerlo") from None
    except ValueError as error:                  # claves repetidas, o un número que no cabe
        raise ValueError(f"{what}: {error}") from None
    if not isinstance(data, dict):
        raise ValueError(f"{what}: no es un objeto")
    return data


def line_of_text(value):
    """Un texto de una línea, sin espacios en los extremos: va tal cual a los créditos."""
    return encargo.text(value) and value == value.strip() and "\n" not in value and "\r" not in value


def web(value):
    return line_of_text(value) and re.fullmatch(r"https://[^\s/?#]+\S*", value) is not None


def source_entry(name, entry, today):
    """Los fallos de una fuente del catálogo."""
    where, found = f"fuentes.{name}", []

    def fail(key, what):
        found.append(f"{where}.{key}: {what}")

    if not isinstance(entry, dict):
        return [f"{where}: no es un objeto"]
    kind = entry.get("tipo")
    if kind not in PINNED + FILED:
        fail("tipo", f"tiene que ser {', '.join(PINNED + FILED)} y es {encargo.short(kind)}")
    own = ("commit", "licencia_sha256") if kind in PINNED else ("archivo", "sha256") if kind in FILED else ()
    licence = entry.get("licencia")
    credited = isinstance(licence, str) and licence in CREDITED
    for key in (*COMMON, *own, *(("cambios",) if credited else ())):
        if key not in entry:
            fail(key, "falta" + (", y la licencia pide crédito" if key == "cambios" else ""))
    for key, value in entry.items():
        if key == "tipo":
            continue
        if key not in (*COMMON, *own, "cambios"):
            if own or key not in ("commit", "licencia_sha256", "archivo", "sha256"):
                fail(key, "no es un campo de esta fuente")
        elif not line_of_text(value):
            fail(key, f"tiene que ser un texto de una línea sin espacios en los extremos y es {encargo.short(value)}")
        elif key in HEX and not re.fullmatch(f"[0-9a-f]{{{HEX[key]}}}", value):
            fail(key, f"tiene que ser {HEX[key]} cifras hexadecimales en minúsculas y es {value!r}")
        elif key in ("url", "licencia_en") and not web(value):
            fail(key, f"tiene que ser una dirección https y es {value!r}")
        elif key == "archivo" and (value.startswith(("/", "~")) or ".." in value.split("/")):
            fail(key, f"tiene que ser una ruta dentro de la carpeta del audio y es {value!r}")
        elif key == "comprobada":
            try:
                day = datetime.date.fromisoformat(value) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value) else None
            except ValueError:
                day = None
            if day is None:
                fail(key, f"tiene que ser una fecha real, AAAA-MM-DD, y es {value!r}")
            elif day > today:
                fail(key, f"es una fecha futura: {value}")
        elif key == "licencia" and value not in LICENCES:
            why = ": prohíbe el uso comercial o derivar, u obliga a compartir igual" if FORBIDDEN.search(value) else ""
            fail(key, f"la licencia «{value}» no la admite D-17{why}; las admitidas son {', '.join(LICENCES)}")
    return found


def catalogue_problems(data, today=None):
    today = today or datetime.date.today()
    found = [f"{key}: no es un campo del catálogo" for key in data if key not in ("esquema", "fuentes")]
    if data.get("esquema") != SCHEMA:
        found.append(f"esquema: tiene que ser {SCHEMA} y es {encargo.short(data.get('esquema'))}")
    sources = data.get("fuentes")
    if not isinstance(sources, dict) or not sources:
        return found + ["fuentes: falta, está vacío o no es un objeto"]
    for name, entry in sources.items():
        if not line_of_text(name) or "/" in name or name == OWN:
            found.append(f"fuentes.{name}: no vale como id: ni vacío, ni con `/` o espacios en los extremos, ni «{OWN}»")
        found += source_entry(name, entry, today)
    return found


def load(path=PATH):
    """El catálogo validado. ValueError, con todos los fallos, uno por línea."""
    data = read_json(path, "catálogo")
    found = catalogue_problems(data)
    if found:
        raise ValueError("\n".join(f"catálogo: {line}" for line in found))
    return data


def credits(ids, catalogue):
    """Los créditos de esas fuentes, en el orden del catálogo; None si ninguna lo pide."""
    sources = catalogue["fuentes"]
    unknown = [str(name) for name in ids if name not in sources]
    if unknown:
        raise ValueError("\n".join(f"«{name}» no está en el catálogo" for name in unknown))
    lines = []
    for name, entry in sources.items():
        if name in ids and entry["licencia"] in CREDITED:
            short, url = CREDITED[entry["licencia"]]
            lines.append(f"{entry['nombre']}, {entry['autor']}, {short} ({url}), modificado: {entry['cambios']}")
    return "; ".join(lines) or None


def declared(where, piece, sources, found):
    """(fuentes, composición) de una pieza de la entrega; None en lo que no vale, con su fallo apuntado."""
    if not isinstance(piece, dict):
        found.append(f"{where}: no es un objeto")
        return None, None
    ids, work, good = piece.get("fuentes"), piece.get("composicion"), None
    if "fuentes" not in piece:
        found.append(f"{where}.fuentes: falta")
    elif not isinstance(ids, list) or not ids:
        found.append(f"{where}.fuentes: tiene que ser una lista con algún id y es {encargo.short(ids)}")
    else:
        good, seen = ids, []
        for name in ids:
            if not isinstance(name, str):
                found.append(f"{where}.fuentes: {encargo.short(name)} no es un id")
                good = None
            elif name in seen:
                found.append(f"{where}.fuentes: «{name}» está repetido")
                good = None
            elif name not in sources:
                found.append(f"{where}.fuentes: «{name}» no está en el catálogo")
                good = None
            seen.append(name)
    if "composicion" not in piece:
        found.append(f"{where}.composicion: falta")
        work = None
    elif work != OWN and not (isinstance(work, str) and sources.get(work, {}).get("tipo") == "partitura"):
        found.append(f"{where}.composicion: tiene que ser «{OWN}» o una partitura del catálogo y es {encargo.short(work)}")
        work = None
    return good, work


def hashes(piece):
    """Las huellas del audio de una pieza: la suya y la de su `mezcla`."""
    if not isinstance(piece, dict):
        return []
    mix = piece.get("mezcla")
    values = (piece.get("sha256"), mix.get("sha256") if isinstance(mix, dict) else None)
    return [value.lower() for value in values if isinstance(value, str)]


def holders(card, sha256):
    """Los nodos más hondos de la ficha cuyo `sha256`, texto o tabla, lleva la huella."""
    found = []

    def walk(node):
        below = False
        for child in node.values() if isinstance(node, dict) else node if isinstance(node, list) else ():
            below = walk(child) or below
        stamp = node.get("sha256") if isinstance(node, dict) else None
        values = stamp.values() if isinstance(stamp, dict) else [stamp]
        if any(isinstance(value, str) and value.lower() == sha256 for value in values):
            if not below:
                found.append(node)
            return True
        return below

    try:
        walk(card)
    except RecursionError:
        raise ValueError("ficha: está demasiado anidada para leerla") from None
    return found


def strings(node):
    """Todos los textos de un nodo, claves incluidas."""
    pending = [node]
    while pending:
        item = pending.pop()
        if isinstance(item, str):
            yield item
        elif isinstance(item, dict):
            pending += [*item, *item.values()]
        elif isinstance(item, list):
            pending += item


def card_banks(nodes, sources):
    """(bancos del catálogo, otros) de las rutas `banco/…` de esos nodos. Una ruta de audio de otra carpeta es un banco sin catalogar."""
    used, unknown = set(), set()
    files = {entry["archivo"] for entry in sources.values() if "archivo" in entry}
    for node in nodes:
        for value in strings(node):
            first, slash, rest = value.partition("/")
            if not slash or not first or first == "~" or "://" in value or value in files:
                continue
            if sources.get(first, {}).get("tipo") == "banco":
                used.add(first)
            elif rest and AUDIO.search(value):
                unknown.add(first)
    return used, unknown


def source_problems(delivery, piece, sha256, catalogue, card=None):
    """(fallos, medidas) de la procedencia de una pieza de una entrega; `sha256` es la del audio que se comprueba y `card`, su ficha."""
    sources = catalogue["fuentes"]
    if not isinstance(delivery, dict):
        return ["la entrega no es un objeto"], {}
    pieces = delivery.get("piezas")
    if not isinstance(pieces, dict) or not pieces:
        return ["piezas: falta, está vacío o no es un objeto"], {}
    found, everything, measures = [], set(), {}
    said = {name: declared(f"piezas.{name}", one, sources, found) for name, one in pieces.items()}
    if all(ids is not None and work is not None for ids, work in said.values()):
        for ids, work in said.values():
            everything.update(ids, () if work == OWN else (work,))
        expected = credits(everything, catalogue)
        if "creditos" not in delivery:
            found.append(f"creditos: falta, y tiene que ser {json.dumps(expected, ensure_ascii=False)}")
        elif delivery["creditos"] != expected:
            found.append(f"creditos: tiene que ser {json.dumps(expected, ensure_ascii=False)} y es "
                         f"{json.dumps(delivery['creditos'], ensure_ascii=False)}")
        measures["creditos"] = expected
    if piece not in pieces:
        return found + [f"piezas: la entrega no tiene la pieza «{piece}»; tiene {', '.join(pieces)}"], measures
    ids, work = said[piece]
    measures.update({"fuentes": ids, "composicion": work})
    sha256 = sha256.lower() if isinstance(sha256, str) else None
    if sha256 is None:
        found.append(f"piezas.{piece}: no hay huella del audio: no se sabe si es el de la entrega")
    elif sha256 not in hashes(pieces[piece]):
        found.append(f"piezas.{piece}: ni la pieza ni su `mezcla` tienen la huella del audio, {sha256}")
    if card is None:
        measures["ficha"] = "sin mirar: no se ha dado"
        return found, measures
    if not isinstance(card, dict):
        return found + ["ficha: no es un objeto"], measures
    if sha256 is None:
        return found + ["ficha: sin huella del audio no se puede cruzar"], measures
    try:
        nodes = holders(card, sha256)
    except ValueError as error:
        return found + [str(error)], measures
    if not nodes:
        return found + ["ficha: el audio no está en la ficha: ningún `sha256` es el suyo"], measures
    used, unknown = card_banks(nodes, sources)
    found += [f"ficha: usa «{name}/…», un banco que no está en el catálogo" for name in sorted(unknown)]
    if ids is not None:
        named = {name for name in ids if sources[name]["tipo"] == "banco"}
        found += [f"ficha: usa el banco «{name}» y piezas.{piece}.fuentes no lo nombra" for name in sorted(used - named)]
        found += [f"ficha: piezas.{piece}.fuentes nombra el banco «{name}» y la ficha no lo usa" for name in sorted(named - used)]
        apart = [name for name in ids if sources[name]["tipo"] != "banco"]
        if apart:
            measures["sin_cruzar"] = {"fuentes": apart, "motivo": "no salen en las fichas como rutas"}
    measures["ficha"] = {"bancos": sorted(used)}
    return found, measures


def git(folder, *args):
    """La salida de git en esa carpeta, o None. Sin las variables `GIT_*`, que un gancho deja puestas y mandan sobre `-C`."""
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    try:
        done = subprocess.run(["git", "--no-optional-locks", "-C", str(folder), *args], capture_output=True, text=True, env=env)
    except (OSError, UnicodeDecodeError):
        return None
    return done.stdout.strip() if done.returncode == 0 else None


def file_hash(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as file:
        for block in iter(lambda: file.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def disk_problems(catalogue, base):
    """Lo instalado en `base` es lo del catálogo: cada banco en su commit, limpio y con su licencia, y cada archivo con su huella."""
    base, found = Path(base), []
    if not base.is_dir():
        return [f"no existe la carpeta del audio: {base}"]

    def check(name, path, wanted, what):
        if not path.is_file():
            found.append(f"{name}: falta {what}: {path}")
            return
        try:
            same = file_hash(path) == wanted
        except OSError as error:
            found.append(f"{name}: no se puede leer {what}: {error}")
            return
        if not same:
            found.append(f"{name}: cambia la huella: {what}: {path}")

    for name, entry in catalogue["fuentes"].items():
        if entry["tipo"] in FILED:
            check(name, base / entry["archivo"], entry["sha256"], "el archivo")
            continue
        if entry["tipo"] != "banco":
            found.append(f"{name}: no se sabe mirar en el disco un {entry['tipo']}")
            continue
        folder = base / BANKS_IN / name
        if not folder.is_dir():
            found.append(f"{name}: falta el banco: {folder}")
            continue
        head = git(folder, "rev-parse", "HEAD") if (folder / ".git").exists() else None
        if head is None:
            found.append(f"{name}: no es un clon de git o no se le puede preguntar el commit: {folder}")
        else:
            if head != entry["commit"]:
                found.append(f"{name}: está en el commit {head[:12]} y el catálogo dice {entry['commit'][:12]}: {folder}")
            status = git(folder, "status", "--porcelain")
            if status is None:
                found.append(f"{name}: no se le puede preguntar a git si tiene cambios: {folder}")
            elif status:
                found.append(f"{name}: tiene cambios sin commit: {folder}")
        check(name, folder / "LICENSE", entry["licencia_sha256"], "la licencia")
    return found


def delivery_path(value):
    """El archivo de una entrega, dado por su ruta o por su id."""
    if re.fullmatch(r"P-[0-9a-z]+", value) and not Path(value).is_file():
        return encargo.FOLDER / f"{value}.entrega.json"
    return Path(value)


def delivery_problems(delivery, catalogue, card=None):
    """(fallos, piezas cruzadas con la ficha) de una entrega entera, sin el audio: cada pieza con la huella que declara."""
    pieces = delivery.get("piezas")
    names = list(pieces) if isinstance(pieces, dict) else []
    in_card = {}
    if card is not None:
        for name in names:
            for stamp in hashes(pieces[name]):
                if holders(card, stamp):
                    in_card[name] = stamp
                    break
    found = []
    for name in names or [None]:
        stamps = hashes(pieces[name]) if name is not None else []
        said, _ = source_problems(delivery, name, in_card.get(name, stamps[0] if stamps else None), catalogue,
                                  card if name in in_card else None)
        found += [line for line in said if line not in found]
    if card is not None and names and not in_card:
        found.append("ficha: ninguna pieza de la entrega está en la ficha")
    return found, list(in_card)


def main(argv=None):
    parser = argparse.ArgumentParser(description="De dónde sale lo que suena y a quién hay que citar")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("catalogo", help="el catálogo está bien")
    commands.add_parser("creditos", help="los créditos de unas fuentes").add_argument("ids", nargs="+")
    commands.add_parser("disco", help="lo instalado es lo del catálogo").add_argument("--base", type=Path, default=BASE)
    delivery = commands.add_parser("entrega", help="lo que declara una entrega")
    delivery.add_argument("entrega")
    delivery.add_argument("--ficha", type=Path)
    args = parser.parse_args(argv)
    title, found, notes = args.command, [], []
    try:
        catalogue = load(PATH)
        if args.command == "creditos":
            encargo.say(credits(args.ids, catalogue) or "ninguna de esas fuentes pide crédito")
            return 0
        if args.command == "disco":
            title, found = f"disco {args.base}", disk_problems(catalogue, args.base)
        elif args.command == "entrega":
            title = str(delivery_path(args.entrega))
            data = read_json(title, "entrega")
            card = None if args.ficha is None else read_json(args.ficha, "ficha")
            found, crossed = delivery_problems(data, catalogue, card)
            notes = [f"cruzadas con la ficha: {', '.join(crossed)}" if crossed else "sin cruzar con ninguna ficha"]
    except ValueError as error:
        found = str(error).splitlines()
    encargo.say(f"{'FALLA' if found else 'vale '} {title}")
    for line in found or notes:
        encargo.say(f"  {line}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
