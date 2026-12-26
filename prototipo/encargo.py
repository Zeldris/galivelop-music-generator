#!/usr/bin/env python3
"""El Encargo con esquema versionado: lo que tiene que cumplir el audio terminado, por pieza (GVMG-9).

  python3 encargo.py comprobar [archivo.encargo.json…]     sin archivos, todos los de `encargos/`

Dice «vale» o cada fallo con su sitio, y sale con 1 si hay alguno. Aquí solo se mira el formato y que lo pedido no se contradiga; el audio no
se abre. El esquema, campo a campo, en `docs/tasks/GVMG-9.md`.
"""
import argparse
import json
import re
import sys
from pathlib import Path

FOLDER = Path(__file__).resolve().parent.parent / "encargos"
SUFFIX = ".encargo.json"
SCHEMA = "gvmg.encargo/1"
# Las del roadmap, en su orden (D-19).
FAMILIES = (
    "lo-fi", "camara", "clasica", "ambient",
    "tambores", "guturales", "fantasia", "magia", "criaturas",
    "ambientes", "efectos", "foley", "interfaz", "marca",
    "hip-hop", "house", "drum-and-bass", "synthwave", "chiptune",
    "rock", "metal", "funk", "jazz", "pop", "latina",
    "folk", "mundo", "orquestal", "terror", "comedia",
)
USES = ("solo", "bajo-voz")
ENDINGS = ("cola", "corte", "bucle")
MARKS = ("ataque", "cambio")
SILENCES = ("cero", "cola")
PIECE = ("familia", "uso", "segundos", "margen_s", "final", "volumen", "marcas", "silencios", "aceptado")
SOURCE = re.compile(r"[QD]-\d+")
STAMP = re.compile(r"[0-9a-f]{8}")
MISSING = object()


def number(value):
    """Un número de verdad: ni booleano, ni NaN, ni infinito."""
    return isinstance(value, (int, float)) and not isinstance(value, bool) and abs(value) < 1e9


def text(value):
    return isinstance(value, str) and bool(value.strip())


class Checker:
    """Junta los fallos con su sitio. Cada `take_*` devuelve el valor si es bueno y None si no, para no acusar dos veces de lo mismo."""

    def __init__(self):
        self.found = []

    def fail(self, where, what):
        self.found.append(f"{where}: {what}")

    def fields(self, where, value, required, optional=()):
        """¿Es un objeto? Apunta lo que le falta y lo que le sobra."""
        if not isinstance(value, dict):
            self.fail(where or "el encargo", "no es un objeto")
            return False
        at = f"{where}." if where else ""
        for key in required:
            if key not in value:
                self.fail(f"{at}{key}", "falta")
        for key in value:
            if key not in required and key not in optional:
                self.fail(f"{at}{key}", "no es un campo del esquema")
        return True

    def take_number(self, where, holder, key, good, rule):
        value = holder.get(key, MISSING)
        if value is MISSING:
            return None
        if number(value) and good(value):
            return value
        self.fail(f"{where}.{key}", f"tiene que ser {rule} y es {value!r}")
        return None

    def take_choice(self, where, holder, key, options):
        value = holder.get(key, MISSING)
        if value is MISSING:
            return None
        if value in options:
            return value
        self.fail(f"{where}.{key}", f"tiene que ser {', '.join(options)} y es {value!r}")
        return None

    def piece(self, where, piece):
        if not self.fields(where, piece, PIECE, ("lu_bajo_la_voz", "huella_marcas")):
            return
        self.take_choice(where, piece, "familia", FAMILIES)
        self.take_choice(where, piece, "final", ENDINGS)
        use = self.take_choice(where, piece, "uso", USES)
        if use == "bajo-voz" and "lu_bajo_la_voz" not in piece:
            self.fail(f"{where}.lu_bajo_la_voz", "falta, y con `uso` bajo-voz hace falta")
        elif use == "solo" and "lu_bajo_la_voz" in piece:
            self.fail(f"{where}.lu_bajo_la_voz", "solo va con `uso` bajo-voz")
        else:
            self.take_number(where, piece, "lu_bajo_la_voz", lambda v: v > 0, "un número mayor que 0")
        seconds = self.take_number(where, piece, "segundos", lambda v: v > 0, "un número mayor que 0")
        margin = self.take_number(where, piece, "margen_s", lambda v: v >= 0, "un número, 0 o más")
        if seconds is not None and margin is not None and margin >= seconds:
            self.fail(f"{where}.margen_s", f"tiene que ser menor que `segundos` ({seconds:g}) y es {margin:g}")
        stamp = piece.get("huella_marcas", MISSING)
        if stamp is not MISSING and not (isinstance(stamp, str) and STAMP.fullmatch(stamp)):
            self.fail(f"{where}.huella_marcas", f"tiene que ser la que da el Origen, 8 cifras hexadecimales, y es {stamp!r}")
        self.volume(where, piece)
        quiets = self.silences(f"{where}.silencios", piece.get("silencios", []), seconds)
        self.marks(f"{where}.marcas", piece.get("marcas", {}), seconds, quiets)

    def volume(self, where, piece):
        """El volumen y su excepción aceptada, que solo tiene sentido si lo pedido no se cumple."""
        asked = tolerance = None
        fixed = True                                # ¿fija volumen la Petición? Si no se entiende, no se acusa a la excepción
        at, volume = f"{where}.volumen", piece.get("volumen", MISSING)
        if volume is not MISSING and self.fields(at, volume, ("lufs", "pico_dbtp"), ("tolerancia_lu",)):
            self.take_number(at, volume, "pico_dbtp", lambda v: v <= 0, "un número, 0 o menos")
            fixed = volume.get("lufs", MISSING) is not None
            if not fixed:
                if "tolerancia_lu" in volume:
                    self.fail(f"{at}.tolerancia_lu", "sin `lufs` no hay de qué desviarse")
            else:
                asked = self.take_number(at, volume, "lufs", lambda v: v < 0, "un número menor que 0, o null si la Petición no lo fija")
                if "tolerancia_lu" not in volume and "lufs" in volume:
                    self.fail(f"{at}.tolerancia_lu", "falta, y con `lufs` hace falta")
                tolerance = self.take_number(at, volume, "tolerancia_lu", lambda v: v > 0, "un número mayor que 0")
        at, accepted = f"{where}.aceptado", piece.get("aceptado", {})
        if not self.fields(at, accepted, (), ("lufs",)) or "lufs" not in accepted:
            return
        at, exception = f"{at}.lufs", accepted["lufs"]
        if not fixed:
            self.fail(at, "la Petición no fija volumen: no hay nada que exceptuar")
            return
        if not self.fields(at, exception, ("valor", "fuente")):
            return
        value = self.take_number(at, exception, "valor", lambda v: v < 0, "un número menor que 0")
        if None not in (value, asked, tolerance) and abs(value - asked) <= tolerance + 1e-9:
            self.fail(f"{at}.valor", f"{value:g} ya entra en lo pedido ({asked:g} ±{tolerance:g}): sobra la excepción")
        source = exception.get("fuente", MISSING)
        if source is not MISSING and not (isinstance(source, str) and SOURCE.fullmatch(source)):
            self.fail(f"{at}.fuente", f"tiene que ser la decisión de la persona, Q-n o D-n, y es {source!r}")

    def silences(self, where, silences, seconds):
        """Los silencios buenos, como (desde, hasta, tipo)."""
        if not isinstance(silences, list):
            self.fail(where, "no es una lista")
            return []
        good = []
        for index, quiet in enumerate(silences):
            at = f"{where}[{index}]"
            if not self.fields(at, quiet, ("desde_s", "hasta_s", "tipo")):
                continue
            kind = self.take_choice(at, quiet, "tipo", SILENCES)
            begin = self.take_number(at, quiet, "desde_s", lambda v: v >= 0, "un número, 0 o más")
            end = self.take_number(at, quiet, "hasta_s", lambda v: seconds is None or v <= seconds,
                                   "un número" if seconds is None else f"un número, {seconds:g} como mucho (lo que dura la pieza)")
            if begin is None or end is None:
                continue
            if end <= begin:
                self.fail(at, f"acaba antes de empezar, o a la vez: de {begin:g} a {end:g}")
                continue
            over = next((other for other in good if begin < other[1] and other[0] < end), None)
            if over:
                self.fail(at, f"pisa el silencio de {over[0]:g} a {over[1]:g}")
                continue
            good.append((begin, end, kind))
        return good

    def marks(self, where, marks, seconds, quiets):
        if not isinstance(marks, dict):
            self.fail(where, "no es un objeto")
            return
        for name, mark in marks.items():
            at = f"{where}.{name}"
            if not text(name):
                self.fail(where, "hay una marca sin nombre")
            if not self.fields(at, mark, ("s", "margen_s", "pide")):
                continue
            second = self.take_number(at, mark, "s", lambda v: v >= 0 and (seconds is None or v <= seconds),
                                      "un número, 0 o más" if seconds is None else f"un número de 0 a {seconds:g} (lo que dura la pieza)")
            self.take_number(at, mark, "margen_s", lambda v: v > 0, "un número mayor que 0")
            if self.take_choice(at, mark, "pide", MARKS) != "ataque" or second is None:
                continue
            for begin, end, kind in quiets:
                # Justo al empezar una `cola` cabe el último golpe, que se apaga dentro; en un `cero` se cortaría al nacer.
                if begin < second < end or (kind == "cero" and second == begin):
                    self.fail(f"{at}.s", f"pide un ataque en {second:g}, dentro del silencio de {begin:g} a {end:g}")


def problems(data):
    """Los fallos de un Encargo ya leído, cada uno con su sitio; vacía si vale."""
    check = Checker()
    if not check.fields("", data, ("esquema", "id", "piezas")):
        return check.found
    if "esquema" in data and data["esquema"] != SCHEMA:
        check.fail("esquema", f"tiene que ser {SCHEMA} y es {data['esquema']!r}")
    if "id" in data and not text(data["id"]):
        check.fail("id", "está vacío o no es un texto")
    pieces = data.get("piezas", MISSING)
    if pieces is MISSING:
        return check.found
    if not isinstance(pieces, dict):
        check.fail("piezas", "no es un objeto")
    elif not pieces:
        check.fail("piezas", "no hay ninguna")
    else:
        for name, piece in pieces.items():
            if not text(name):
                check.fail("piezas", "hay una pieza sin nombre")
            check.piece(f"piezas.{name}", piece)
    return check.found


def without_repeats(pairs):
    """json se queda con la última de dos claves iguales sin decirlo, y aquí la otra sería algo pedido que nadie comprueba."""
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError(f"«{key}» está repetido")
        data[key] = value
    return data


def load(path):
    """El Encargo de un archivo. ValueError, con todos los fallos, si no vale."""
    path = Path(path)
    try:
        content = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise ValueError(f"no se puede leer: {error}") from None
    try:
        data = json.loads(content, object_pairs_hook=without_repeats)
    except json.JSONDecodeError as error:
        raise ValueError(f"no es JSON: {error}") from None
    found = problems(data)
    if not found and path.name != data["id"] + SUFFIX:
        found = [f"id: «{data['id']}» no es el del nombre del archivo, que tiene que ser <id>{SUFFIX}"]
    if found:
        raise ValueError("\n".join(found))
    return data


def orders():
    return sorted(FOLDER.glob(f"*{SUFFIX}"))


def main(argv=None):
    parser = argparse.ArgumentParser(description="Comprueba el esquema de los Encargos")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("comprobar", help="«vale» o cada fallo con su sitio").add_argument("archivos", nargs="*", type=Path)
    paths = parser.parse_args(argv).archivos or orders()
    if not paths:
        print(f"no hay ningún *{SUFFIX} en {FOLDER}")
        return 1
    code = 0
    for path in paths:
        try:
            load(path)
        except ValueError as error:
            code = 1
            print(f"FALLA {path}")
            for line in str(error).splitlines():
                print(f"  {line}")
        else:
            print(f"vale  {path}")
    return code


if __name__ == "__main__":
    sys.exit(main())
