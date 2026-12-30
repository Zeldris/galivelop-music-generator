#!/usr/bin/env python3
"""De dónde sale lo que suena en una pieza, si se puede usar (D-17) y a quién hay que citar (GVMG-32).

  python3 procedencia.py catalogo                            el catálogo, `fuentes.json`, está bien
  python3 procedencia.py creditos <id>…                      los créditos de esas fuentes
  python3 procedencia.py disco [--base <carpeta>]            lo instalado es lo del catálogo
  python3 procedencia.py entrega <P-…|archivo> [--ficha <json>]…  lo que declara una entrega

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
DELIVERY = ".entrega.json"
# Aquí y no en el JSON, para que añadir una licencia pase por revisión.
LICENCES = ("CC0-1.0", "PDM-1.0", "dominio-publico", "CC-BY-3.0", "CC-BY-4.0", "MIT", "Apache-2.0", "BSD-2-Clause")
CREDITED = {"CC-BY-3.0": ("CC BY 3.0", "https://creativecommons.org/licenses/by/3.0/"),
            "CC-BY-4.0": ("CC BY 4.0", "https://creativecommons.org/licenses/by/4.0/")}
FORBIDDEN = re.compile(r"(?<![a-z])(NC|ND|SA)(?![a-z])", re.IGNORECASE)
PINNED = ("banco", "modelo", "programa")         # se instalan de un repositorio: commit y huella de su licencia
VOICE = "voz"
MADE = (VOICE, "musica")                          # para qué se usa un modelo: unos gritos no salen de uno de música
FILED = ("grabacion", "partitura")               # un archivo: su ruta desde `BASE` y su huella
COMMON = ("tipo", "nombre", "autor", "url", "licencia", "licencia_en", "comprobada")
HEX = {"commit": 40, "licencia_sha256": 64, "sha256": 64}
AUDIO = re.compile(r"\.(wav|flac|aif|aiff|ogg|mp3|m4a|sf2|sfz)(?![0-9a-z])", re.IGNORECASE)
IN_BANKS = re.compile(r"(?:^|/)bancos/([^/]+)/")
STAMP = re.compile(r"[0-9a-fA-F]{64}")
CROSSED = ("bancos", "grabaciones", "partitura", "voces generadas")
NOT_CROSSED = "la voz de la narración, que pone otro, y lo que la ficha no enumera"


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
    own += ("para", "pesos") if kind == "modelo" else ()
    licence = entry.get("licencia")
    credited = isinstance(licence, str) and licence in CREDITED
    for key in (*COMMON, *own, *(("cambios",) if credited else ())):
        if key not in entry:
            fail(key, "falta" + (", y la licencia pide crédito" if key == "cambios" else ""))
    for key, value in entry.items():
        if key == "tipo":
            continue
        if key not in (*COMMON, *own, "cambios", *(("carpeta",) if kind == "modelo" else ())):
            if own or key not in ("commit", "licencia_sha256", "archivo", "sha256", "para", "pesos", "carpeta"):
                fail(key, "no es un campo de esta fuente")
        elif key == "pesos":
            if not isinstance(value, dict) or not value:
                fail(key, f"tiene que ser un objeto con la huella de cada archivo y es {encargo.short(value)}")
                continue
            for weight, stamp in value.items():
                if not line_of_text(weight) or "/" in weight or weight == "..":
                    fail(key, f"no vale como nombre de archivo: {weight!r}")
                if not isinstance(stamp, str) or not re.fullmatch(r"[0-9a-f]{64}", stamp):
                    fail(f"{key}.{weight}", f"tiene que ser 64 cifras hexadecimales en minúsculas y es {encargo.short(stamp)}")
        elif not line_of_text(value):
            fail(key, f"tiene que ser un texto de una línea sin espacios en los extremos y es {encargo.short(value)}")
        elif key in HEX and not re.fullmatch(f"[0-9a-f]{{{HEX[key]}}}", value):
            fail(key, f"tiene que ser {HEX[key]} cifras hexadecimales en minúsculas y es {value!r}")
        elif key in ("url", "licencia_en") and not web(value):
            fail(key, f"tiene que ser una dirección https y es {value!r}")
        elif key == "para" and value not in MADE:
            fail(key, f"tiene que ser {' o '.join(MADE)} y es {value!r}")
        elif key in ("archivo", "carpeta") and (value.startswith(("/", "~")) or ".." in value.split("/")):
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


def stamp_problems(where, piece, found):
    """Las huellas que declara una pieza, la suya y la de su `mezcla`: de 64 cifras, y al menos una."""
    stamps = [("sha256", piece["sha256"])] if "sha256" in piece else []
    mix = piece.get("mezcla", {})
    if not isinstance(mix, dict):
        found.append(f"{where}.mezcla: no es un objeto")
    elif "sha256" in mix:
        stamps.append(("mezcla.sha256", mix["sha256"]))
    for key, value in stamps:
        if not (isinstance(value, str) and STAMP.fullmatch(value)):
            found.append(f"{where}.{key}: tiene que ser 64 cifras hexadecimales y es {encargo.short(value)}")
    if not stamps:
        found.append(f"{where}.sha256: falta: no hay huella ni en la pieza ni en su `mezcla`")


def declared(where, piece, sources, found):
    """(fuentes, composición) de una pieza de la entrega; None en lo que no vale, con su fallo apuntado."""
    if not isinstance(piece, dict):
        found.append(f"{where}: no es un objeto")
        return None, None
    stamp_problems(where, piece, found)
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


def chains(card, sha256):
    """Por cada nodo más hondo de la ficha cuyo `sha256`, texto o tabla, lleva la huella: [él, su padre, …, la raíz]."""
    found, above = [], []

    def walk(node):
        above.append(node)
        below = False
        for child in node.values() if isinstance(node, dict) else node if isinstance(node, list) else ():
            below = walk(child) or below
        stamp = node.get("sha256") if isinstance(node, dict) else None
        values = stamp.values() if isinstance(stamp, dict) else [stamp]
        holds = any(isinstance(value, str) and value.lower() == sha256 for value in values)
        if holds and not below:
            found.append(above[::-1])
        above.pop()
        return holds or below

    try:
        walk(card)
    except RecursionError:
        raise ValueError("ficha: está demasiado anidada para leerla") from None
    return found


def objects(node):
    """Todos los objetos de un nodo, él incluido."""
    pending = [node]
    while pending:
        item = pending.pop()
        if isinstance(item, dict):
            yield item
            pending += item.values()
        elif isinstance(item, list):
            pending += item


def keyed(chain, key):
    """Los valores de esa clave: en todo el nodo de la huella y, de sus antecesores, solo los suyos (nunca los de un hermano)."""
    for node in (*objects(chain[0]), *chain[1:]):
        if isinstance(node, dict) and key in node:
            yield node[key]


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


def own_strings(chain, depth):
    """Los textos de un nodo de la cadena. De un antecesor, sin los de otra candidata (un hermano que lleva su `sha256`; el de la misma pieza tiene su propia cadena) ni los de `golpe`, que va aparte."""
    node = chain[depth]
    if depth == 0:
        yield from strings(node)
        return
    for key, child in node.items() if isinstance(node, dict) else enumerate(node):
        if key != "golpe" and child is not chain[depth - 1] and not any("sha256" in one for one in objects(child)):
            yield from strings([key, child])


def card_banks(values, sources):
    """(bancos del catálogo, otros) de esas rutas: `…/bancos/<id>/…` o `banco/…`. Una ruta de audio de otra carpeta es un banco sin catalogar."""
    used, unknown = set(), set()
    files = {entry["archivo"] for entry in sources.values() if "archivo" in entry}
    for value in values:
        value = value.replace("\\", "/")
        if "://" in value:
            continue
        inside = IN_BANKS.search(value)
        first, slash, rest = value.partition("/")
        if inside:
            first = inside[1]
        elif not slash or not first or first == "~" or value in files:
            continue
        if sources.get(first, {}).get("tipo") == "banco":
            used.add(first)
        elif inside or rest and AUDIO.search(value):
            unknown.add(first)
    return used, unknown


def stamped(value):
    """La huella de un objeto de la ficha en minúsculas; None si no es un texto."""
    stamp = value["sha256"]
    return stamp.lower() if isinstance(stamp, str) else None


def card_problems(card_chains, piece, ids, work, sources):
    """(fallos, bancos usados) de lo que la ficha enumera: bancos, grabaciones de `fondo`, partitura de `fuente` u `obra` y `gritos`."""
    found, used, unknown, recordings, scores, shouts, silent = [], set(), set(), set(), set(), False, True
    for chain in card_chains:
        # El golpe común a todas las candidatas, que `bases.py` apunta en la raíz, se suma siempre.
        for value in (node["golpe"] for node in chain[1:] if isinstance(node, dict) and "golpe" in node):
            banks, others = card_banks(strings(value), sources)
            used |= banks
            unknown |= others
        for depth in range(len(chain)):           # los demás bancos, del nodo más cercano que tenga rutas
            banks, others = card_banks(own_strings(chain, depth), sources)
            if banks or others:
                used |= banks
                unknown |= others
                silent = False                    # basta con que lo diga uno de los nodos de la pieza
                break
        recordings |= {stamped(one) for value in keyed(chain, "fondo") for one in objects(value) if "sha256" in one}
        scores |= {stamped(value) for key in ("fuente", "obra") for value in keyed(chain, key) if isinstance(value, dict) and "sha256" in value}
        shouts = shouts or any(keyed(chain, "gritos"))
    if silent:
        found.append("ficha: no dice qué muestras usa la pieza")
    found += [f"ficha: usa «{name}/…», un banco que no está en el catálogo" for name in sorted(unknown)]

    def matched(stamps, kind, what):
        by_stamp = {entry["sha256"]: name for name, entry in sources.items() if entry["tipo"] == kind}
        found.extend(f"ficha: {what} con huella {encargo.short(stamp)} no está en el catálogo" for stamp in sorted(stamps - set(by_stamp), key=str))
        return {by_stamp[stamp] for stamp in stamps if stamp in by_stamp}

    played = matched(recordings, "grabacion", "la grabación de `fondo`")
    born = matched(scores, "partitura", "la partitura de `fuente` u `obra`")
    found += [f"ficha: la pieza nace de la partitura «{name}» y piezas.{piece}.composicion dice «{work}»" for name in sorted(born) if work not in (None, name)]
    if work not in (None, OWN) and work not in born:
        found.append(f"ficha: piezas.{piece}.composicion dice «{work}» y la ficha no trae esa partitura en `fuente` ni en `obra`")
    if ids is None:
        return found, used
    for kind, inside, what in (("banco", None if silent else used, "el banco"), ("grabacion", played, "la grabación")):
        if inside is None:
            continue
        named = {name for name in ids if sources[name]["tipo"] == kind}
        article = "lo" if kind == "banco" else "la"
        found += [f"ficha: usa {what} «{name}» y piezas.{piece}.fuentes no {article} nombra" for name in sorted(inside - named)]
        found += [f"ficha: piezas.{piece}.fuentes nombra {what} «{name}» y la ficha no {article} usa" for name in sorted(named - inside)]
    if shouts and not any(sources[name].get("para") == VOICE for name in ids):
        found.append(f"ficha: la pieza lleva voces generadas (`gritos`) y la licencia del modelo de voz está sin comprobar: piezas.{piece}.fuentes "
                     "no nombra ningún modelo de voz del catálogo")
    return found, used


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
        card_chains = chains(card, sha256)
    except ValueError as error:
        return found + [str(error)], measures
    if not card_chains:
        return found + ["ficha: el audio no está en la ficha: ningún `sha256` es el suyo"], measures
    said_by_card, used = card_problems(card_chains, piece, ids, work, sources)
    measures["ficha"] = {"bancos": sorted(used)}
    measures["cruzado"] = list(CROSSED)
    measures["sin_cruzar"] = {"fuentes": [name for name in ids or () if sources[name]["tipo"] not in ("banco", "grabacion")], "motivo": NOT_CROSSED}
    return found + said_by_card, measures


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
    """Lo instalado en `base` es lo del catálogo: cada banco en su commit, limpio y con su licencia, y cada archivo y cada peso con su huella.

    De un modelo sin `carpeta` no se miran los pesos: los tiene otro repo (`elsewhere`)."""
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
        if entry["tipo"] == "modelo":
            if "carpeta" in entry:
                for weight, stamp in entry["pesos"].items():
                    check(name, base / entry["carpeta"] / weight, stamp, "el peso")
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


def elsewhere(catalogue):
    """Los modelos cuyos pesos no están en la carpeta del audio, y por eso `disco` no los mira."""
    return [name for name, entry in catalogue["fuentes"].items() if entry["tipo"] == "modelo" and "carpeta" not in entry]


def delivery_path(value):
    """El archivo de una entrega, dado por su ruta o por su id."""
    if re.fullmatch(r"P-[0-9a-z]+", value) and not Path(value).is_file():
        return encargo.FOLDER / f"{value}{DELIVERY}"
    return Path(value)


def delivery_problems(delivery, catalogue, cards=None):
    """(fallos, piezas cruzadas con su ficha) de una entrega entera, sin el audio; `cards` es {nombre: ficha}, y con alguna, cada pieza tiene que estar."""
    pieces = delivery.get("piezas")
    names = list(pieces) if isinstance(pieces, dict) else []
    cards = cards or {}
    found, crossed, holding = [], [], set()

    def look(name, stamp, card):
        said, _ = source_problems(delivery, name, stamp, catalogue, card)
        found.extend(line for line in said if line not in found)

    for name in names or [None]:
        stamps = hashes(pieces[name]) if name is not None else []
        held = False
        for title, card in cards.items():
            for stamp in stamps:
                if chains(card, stamp):
                    held = True
                    holding.add(title)
                    look(name, stamp, card)
        if held:
            crossed.append(name)
            continue
        look(name, stamps[0] if stamps else None, None)
        if cards and name is not None:
            found.append(f"ficha: la pieza «{name}» no está en ninguna de las fichas dadas")
    if names:
        found += [f"ficha: {title}: ninguna pieza de la entrega está en ella" for title in cards if title not in holding]
    return found, crossed


def main(argv=None):
    parser = argparse.ArgumentParser(description="De dónde sale lo que suena y a quién hay que citar")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("catalogo", help="el catálogo está bien")
    commands.add_parser("creditos", help="los créditos de unas fuentes").add_argument("ids", nargs="+")
    commands.add_parser("disco", help="lo instalado es lo del catálogo").add_argument("--base", type=Path, default=BASE)
    delivery = commands.add_parser("entrega", help="lo que declara una entrega")
    delivery.add_argument("entrega")
    delivery.add_argument("--ficha", type=Path, action="append", default=[])
    args = parser.parse_args(argv)
    title, found, notes = args.command, [], []
    try:
        catalogue = load(PATH)
        if args.command == "creditos":
            encargo.say(credits(args.ids, catalogue) or "ninguna de esas fuentes pide crédito")
            return 0
        if args.command == "disco":
            title, found = f"disco {args.base}", disk_problems(catalogue, args.base)
            notes = [f"sin mirar, los pesos los tiene otro repo: {', '.join(elsewhere(catalogue))}"] if elsewhere(catalogue) else []
        elif args.command == "entrega":
            title = str(delivery_path(args.entrega))
            data = read_json(title, "entrega")
            cards = {str(path): read_json(path, f"ficha {path}") for path in args.ficha}
            found, crossed = delivery_problems(data, catalogue, cards)
            notes = [f"cruzadas con la ficha: {', '.join(crossed)}" if crossed else "sin cruzar con ninguna ficha"]
            if crossed:
                notes.append(f"cruzado: {', '.join(CROSSED)}; sin cruzar: {NOT_CROSSED}")
    except ValueError as error:
        found = str(error).splitlines()
    encargo.say(f"{'FALLA' if found else 'vale '} {title}")
    for line in found or notes:
        encargo.say(f"  {line}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
