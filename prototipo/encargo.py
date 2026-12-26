#!/usr/bin/env python3
"""El Encargo con esquema versionado: lo que tiene que cumplir el audio terminado, por pieza (GVMG-9).

  python3 encargo.py comprobar [archivo.encargo.json…]     sin archivos, todos los de `encargos/`

Dice «vale» o cada fallo con su sitio, y sale con 1 si hay alguno. Aquí solo se mira el formato y que lo pedido no se contradiga; el audio no
se abre. El esquema, campo a campo, en `docs/tasks/GVMG-9.md`;
`coherencia`, `nota` y sus excepciones, en `docs/tasks/GVMG-31.md`.
"""
import argparse
import json
import re
import sys
from pathlib import Path

import notas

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
MARKS = ("ataque", "cambio", "sigue")          # `sigue`: la música sigue igual, no cambia ni sube
SILENCES = ("cero", "cola")
PIECE = ("familia", "uso", "segundos", "margen_s", "final", "volumen", "marcas", "silencios", "aceptado")
SOURCE = re.compile(r"[QD]-[0-9]+")
STAMP = re.compile(r"[0-9a-f]{8}")
OVER_PEAK = 7           # una onda cuadrada estéreo, lo más fuerte que hay, llega a unos +6 LU sobre su pico
HEARD = (33, 96)        # las notas de MIDI entre las que se mira el audio: de la1 a do7
BEAT_PARTS = (2, 3, 4)  # en cuántas se divide el pulso
PPM = (30, 300)
MIN_BEATS = 8           # con menos pulsos en un tramo no se mide un pulso
MIN_MOTIF = 3           # notas de un Motivo, como poco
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

    def name(self, where, kind, name):
        if not text(name):
            self.fail(where, f"hay una {kind} sin nombre")
        elif name != name.strip():
            self.fail(where, f"la {kind} {name!r} lleva espacios en los extremos, y así no la encuentra quien la nombre")

    def shorter(self, where, margin, seconds):
        if seconds is not None and margin is not None and margin >= seconds:
            self.fail(f"{where}.margen_s", f"tiene que ser menor que `segundos` ({seconds:g}) y es {margin:g}")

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
        if not self.fields(where, piece, PIECE, ("lu_bajo_la_voz", "huella_marcas", "coherencia")):
            return
        self.take_choice(where, piece, "familia", FAMILIES)
        ending = self.take_choice(where, piece, "final", ENDINGS)
        use = self.take_choice(where, piece, "uso", USES)
        if use == "bajo-voz" and "lu_bajo_la_voz" not in piece:
            self.fail(f"{where}.lu_bajo_la_voz", "falta, y con `uso` bajo-voz hace falta")
        elif use == "solo" and "lu_bajo_la_voz" in piece:
            self.fail(f"{where}.lu_bajo_la_voz", "solo va con `uso` bajo-voz")
        under = None
        if use == "bajo-voz":
            under = self.take_number(where, piece, "lu_bajo_la_voz", lambda v: v > 0, "un número mayor que 0")
        seconds = self.take_number(where, piece, "segundos", lambda v: v > 0, "un número mayor que 0")
        margin = self.take_number(where, piece, "margen_s", lambda v: v >= 0, "un número, 0 o más")
        self.shorter(where, margin, seconds)
        stamp = piece.get("huella_marcas", MISSING)
        if stamp is not MISSING and not (isinstance(stamp, str) and STAMP.fullmatch(stamp)):
            self.fail(f"{where}.huella_marcas", f"tiene que ser la que da el Origen, 8 cifras hexadecimales, y es {stamp!r}")
        self.volume(where, piece, use, under)
        quiets = self.silences(f"{where}.silencios", piece.get("silencios", []), seconds, ending)
        self.marks(f"{where}.marcas", piece.get("marcas", {}), seconds, quiets)
        if "coherencia" in piece:
            self.coherence(f"{where}.coherencia", piece["coherencia"], seconds, quiets)

    def volume(self, where, piece, use, under):
        """El volumen y las excepciones aceptadas, que solo tienen sentido si lo pedido no se cumple."""
        asked = tolerance = None
        fixed = True                                # ¿fija volumen la Petición? Si no se entiende, no se acusa a la excepción
        at, volume = f"{where}.volumen", piece.get("volumen", MISSING)
        if volume is not MISSING and self.fields(at, volume, ("lufs", "pico_dbtp"), ("tolerancia_lu",)):
            peak = self.take_number(at, volume, "pico_dbtp", lambda v: v <= 0, "un número, 0 o menos")
            fixed = volume.get("lufs", MISSING) is not None
            if not fixed:
                if "tolerancia_lu" in volume:
                    self.fail(f"{at}.tolerancia_lu", "sin `lufs` no hay de qué desviarse")
            else:
                asked = self.take_number(at, volume, "lufs", lambda v: v < 0, "un número menor que 0, o null si la Petición no lo fija")
                if "tolerancia_lu" not in volume and "lufs" in volume:
                    self.fail(f"{at}.tolerancia_lu", "falta, y con `lufs` hace falta")
                tolerance = self.take_number(at, volume, "tolerancia_lu", lambda v: v > 0, "un número mayor que 0")
                if None not in (peak, asked, tolerance) and asked - tolerance - peak > OVER_PEAK + 1e-9:
                    self.fail(f"{at}.pico_dbtp", f"no hay audio así: con un pico de {peak:g} no se llega a {asked - tolerance:g} LUFS, "
                                                 f"más de {OVER_PEAK} LU por encima")
        at, accepted = f"{where}.aceptado", piece.get("aceptado", {})
        if not self.fields(at, accepted, (), ("lufs", "lu_bajo_la_voz", "repetido_pct", "voz_1a4k_db")):
            return
        if "lufs" in accepted:
            if not fixed:
                self.fail(f"{at}.lufs", "la Petición no fija volumen: no hay nada que exceptuar")
            else:
                def within(value):
                    if None not in (asked, tolerance) and abs(value - asked) <= tolerance + 1e-9:
                        return f"{value:g} ya entra en lo pedido ({asked:g} ±{tolerance:g}): sobra la excepción"
                self.exception(f"{at}.lufs", accepted["lufs"], lambda v: v < 0, "un número menor que 0", within)
        if "lu_bajo_la_voz" in accepted:
            if use == "solo":
                self.fail(f"{at}.lu_bajo_la_voz", "la pieza no es `bajo-voz`: no hay nada que exceptuar")
            else:
                def same(value):
                    if under is not None and abs(value - under) <= 1e-9:
                        return f"{value:g} es lo pedido: sobra la excepción"
                self.exception(f"{at}.lu_bajo_la_voz", accepted["lu_bajo_la_voz"], lambda v: v > 0, "un número mayor que 0", same)
        if "repetido_pct" in accepted:
            self.exception(f"{at}.repetido_pct", accepted["repetido_pct"], lambda v: 0 < v <= 100, "un número mayor que 0 y hasta 100")
        if "voz_1a4k_db" in accepted:
            if use == "solo":
                self.fail(f"{at}.voz_1a4k_db", "la pieza no es `bajo-voz`: no hay nada que exceptuar")
            else:
                self.exception(f"{at}.voz_1a4k_db", accepted["voz_1a4k_db"], lambda v: True, "un número")

    def exception(self, at, exception, good, rule, needless=lambda value: None):
        """Lo que aceptó la persona de una medida: el valor y quién lo decidió."""
        if not self.fields(at, exception, ("valor", "fuente")):
            return
        value = self.take_number(at, exception, "valor", good, rule)
        why = None if value is None else needless(value)
        if why:
            self.fail(f"{at}.valor", why)
        source = exception.get("fuente", MISSING)
        if source is not MISSING and not (isinstance(source, str) and SOURCE.fullmatch(source)):
            self.fail(f"{at}.fuente", f"tiene que ser la decisión de la persona, Q-n o D-n, y es {source!r}")

    def silences(self, where, silences, seconds, ending):
        """Los silencios buenos, como (desde, hasta, tipo)."""
        if not isinstance(silences, list):
            self.fail(where, "no es una lista")
            return []
        good, joined, blank_tail = [], [], False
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
            if kind == "cola" and begin == 0:
                self.fail(at, "una `cola` que empieza en 0 no tiene nada antes que se apague")
                blank_tail = True
                continue
            over = next((other for other in good if begin < other[1] and other[0] < end), None)
            if over:
                self.fail(at, f"pisa el silencio de {over[0]:g} a {over[1]:g}")
                continue
            twin = next((other for other in good if kind and other[2] == kind and (begin == other[1] or end == other[0])), None)
            if twin:
                joined.append((at, f"va seguido del silencio de {twin[0]:g} a {twin[1]:g}, del mismo `tipo`: son uno solo y tienen que ir juntos"))
            good.append((begin, end, kind))
        # Con la pieza entera tapada sobra decir además que van seguidos o que no hay qué cortar.
        covered = 0
        for begin, end, _ in sorted(good, key=lambda quiet: quiet[0]):
            if begin <= covered:
                covered = end
        if seconds is not None and covered >= seconds and not blank_tail:
            self.fail(where, f"tapan la pieza entera, de 0 a {seconds:g}: no queda nada que suene")
            return good
        for at, why in joined:
            self.fail(at, why)
        last = next((quiet for quiet in good if quiet[1] == seconds), None)
        if ending == "corte" and last:
            self.fail(where, f"con `final` corte, el silencio de {last[0]:g} a {last[1]:g} llega al final: no queda sonido que cortar en seco")
        return good

    def marks(self, where, marks, seconds, quiets):
        if not isinstance(marks, dict):
            self.fail(where, "no es un objeto")
            return
        for name, mark in marks.items():
            at = f"{where}.{name}"
            self.name(where, "marca", name)
            if not self.fields(at, mark, ("s", "margen_s", "pide"), ("nota",)):
                continue
            second = self.take_number(at, mark, "s", lambda v: v >= 0 and (seconds is None or v <= seconds),
                                      "un número, 0 o más" if seconds is None else f"un número de 0 a {seconds:g} (lo que dura la pieza)")
            self.shorter(at, self.take_number(at, mark, "margen_s", lambda v: v > 0, "un número mayor que 0"), seconds)
            asks = self.take_choice(at, mark, "pide", MARKS)
            if "nota" in mark:
                if asks not in (None, "ataque"):
                    self.fail(f"{at}.nota", "solo va con `pide` ataque")
                else:
                    self.note(f"{at}.nota", mark["nota"])
            if asks is None or second is None:
                continue
            if asks == "ataque" and second == seconds:
                self.fail(f"{at}.s", f"pide un ataque en {second:g}, justo cuando la pieza acaba: no se oiría")
                continue
            for begin, end, kind in quiets:
                if asks == "ataque":
                    # Justo al empezar una `cola` cabe el último golpe, que se apaga dentro; en un `cero` se cortaría al nacer.
                    if begin < second < end or (kind == "cero" and second == begin):
                        self.fail(f"{at}.s", f"pide un ataque en {second:g}, dentro del silencio de {begin:g} a {end:g}")
                elif kind == "cero" and begin < second < end:
                    self.fail(f"{at}.s", f"pide `{asks}` en {second:g}, dentro del silencio a cero de {begin:g} a {end:g}: ahí no hay música")

    def note(self, where, name):
        value = notas.midi(name)
        if value is None:
            self.fail(where, f"tiene que ser una nota como la4, fa#3 o sib2 y es {name!r}")
        elif not HEARD[0] <= value <= HEARD[1]:
            self.fail(where, f"{name} está fuera de lo que se mira en el audio, de {notas.spoken(HEARD[0])} a {notas.spoken(HEARD[1])}")

    def coherence(self, where, coherence, seconds, quiets):
        """Lo que se declara de la música para comprobarlo en el audio."""
        if not self.fields(where, coherence, (), ("tonalidad", "tempo", "motivo")):
            return
        if not coherence:
            self.fail(where, "está vacío: no pide nada")
        if "tonalidad" in coherence and notas.key(coherence["tonalidad"]) is None:
            self.fail(f"{where}.tonalidad", f"tiene que ser como «do mayor» o «sib menor» y es {coherence['tonalidad']!r}")
        if "tempo" in coherence:
            self.tempo(f"{where}.tempo", coherence["tempo"], seconds, quiets)
        if "motivo" in coherence:
            self.motif(f"{where}.motivo", coherence["motivo"])

    def tempo(self, where, stretches, seconds, quiets):
        if not isinstance(stretches, list):
            self.fail(where, "no es una lista")
            return
        if not stretches:
            self.fail(where, "está vacía: no pide nada")
        good = []
        for index, stretch in enumerate(stretches):
            at = f"{where}[{index}]"
            if not self.fields(at, stretch, ("desde_s", "hasta_s", "ppm", "partes")):
                continue
            begin = self.take_number(at, stretch, "desde_s", lambda v: v >= 0, "un número, 0 o más")
            end = self.take_number(at, stretch, "hasta_s", lambda v: seconds is None or v <= seconds,
                                   "un número" if seconds is None else f"un número, {seconds:g} como mucho (lo que dura la pieza)")
            pace = self.take_number(at, stretch, "ppm", lambda v: PPM[0] <= v <= PPM[1], f"un número de {PPM[0]} a {PPM[1]}")
            self.take_number(at, stretch, "partes", lambda v: isinstance(v, int) and v in BEAT_PARTS, "el entero 2, 3 o 4")
            if begin is None or end is None:
                continue
            if end <= begin:
                self.fail(at, f"acaba antes de empezar, o a la vez: de {begin:g} a {end:g}")
                continue
            over = next((other for other in good if begin < other[1] and other[0] < end), None)
            if over:
                self.fail(at, f"pisa el tramo de {over[0]:g} a {over[1]:g}")
                continue
            good.append((begin, end))
            if pace is not None and (end - begin) * pace / 60 < MIN_BEATS - 1e-9:
                self.fail(at, f"dura {end - begin:g} s, y a {pace:g} ppm hacen falta {MIN_BEATS} pulsos, {MIN_BEATS * 60 / pace:.6g} s, para medirlo")
            for start, stop, kind in quiets:
                if begin < stop and start < end:
                    self.fail(at, f"pisa el silencio ({kind or 'sin tipo'}) de {start:g} a {stop:g}: ahí no hay pulso que medir")

    def motif(self, where, motif):
        if not self.fields(where, motif, ("notas", "veces")):
            return
        self.take_number(where, motif, "veces", lambda v: isinstance(v, int) and v >= 1, "un entero, 1 o más")
        notes = motif.get("notas", MISSING)
        if notes is MISSING:
            return
        if not isinstance(notes, list):
            self.fail(f"{where}.notas", "no es una lista")
            return
        if len(notes) < MIN_MOTIF:
            self.fail(f"{where}.notas", f"tiene {len(notes)} y hacen falta {MIN_MOTIF} como poco")
        previous = None
        for index, pair in enumerate(notes):
            at = f"{where}.notas[{index}]"
            if not isinstance(pair, list) or len(pair) != 2:
                self.fail(at, f"tiene que ser [nota, tiempo] y es {short(pair)}")
                continue
            name, time = pair
            self.note(f"{at}[0]", name)
            if not number(time):
                self.fail(f"{at}[1]", f"tiene que ser un número y es {time!r}")
                continue
            if index == 0 and time != 0:
                self.fail(f"{at}[1]", f"el primer tiempo tiene que ser 0 y es {time:g}")
                time = 0
            elif previous is not None and time <= previous:
                self.fail(f"{at}[1]", f"los tiempos van en orden creciente, y {time:g} no va después de {previous:g}")
            previous = time


def problems(data):
    """Los fallos de un Encargo ya leído, cada uno con su sitio; vacía si vale."""
    check = Checker()
    if not check.fields("", data, ("esquema", "id", "piezas")):
        return check.found
    if "esquema" in data and data["esquema"] != SCHEMA:
        check.fail("esquema", f"tiene que ser {SCHEMA} y es {data['esquema']!r}")
    if "id" in data:
        if not text(data["id"]):
            check.fail("id", "está vacío o no es un texto")
        elif data["id"] != data["id"].strip():
            check.fail("id", f"lleva espacios en los extremos: {data['id']!r}")
    pieces = data.get("piezas", MISSING)
    if pieces is MISSING:
        return check.found
    if not isinstance(pieces, dict):
        check.fail("piezas", "no es un objeto")
    elif not pieces:
        check.fail("piezas", "no hay ninguna")
    else:
        for name, piece in pieces.items():
            check.name("piezas", "pieza", name)
            check.piece(f"piezas.{name}", piece)
    return check.found


def short(value):
    written = json.dumps(value, ensure_ascii=False)
    return written if len(written) <= 60 else written[:59] + "…"


def without_repeats(pairs):
    """json se queda con la última de dos claves iguales sin decirlo, y aquí la otra sería algo pedido que nadie comprueba."""
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError(f"«{key}» está repetido, con {short(data[key])} y con {short(value)}")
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
        found = problems(data)
    except json.JSONDecodeError as error:
        raise ValueError(f"no es JSON: {error}") from None
    except RecursionError:
        raise ValueError("el JSON está demasiado anidado para leerlo") from None
    if not found and path.name != data["id"] + SUFFIX:
        found = [f"id: «{data['id']}» no es el del nombre del archivo, que tiene que ser <id>{SUFFIX}"]
    if found:
        raise ValueError("\n".join(found))
    return data


def orders():
    return sorted(FOLDER.glob(f"*{SUFFIX}"))


def say(line):
    """`print` que no revienta: un sustituto suelto, o una letra que la salida no sabe escribir, salen escapados."""
    encoding = sys.stdout.encoding or "utf-8"
    print(line.encode(encoding, "backslashreplace").decode(encoding))


def main(argv=None):
    parser = argparse.ArgumentParser(description="Comprueba el esquema de los Encargos")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("comprobar", help="«vale» o cada fallo con su sitio").add_argument("archivos", nargs="*", type=Path)
    paths = parser.parse_args(argv).archivos or orders()
    if not paths:
        say(f"no hay ningún *{SUFFIX} en {FOLDER}")
        return 1
    code = 0
    for path in paths:
        try:
            load(path)
        except ValueError as error:
            code = 1
            say(f"FALLA {path}")
            for line in str(error).splitlines():
                say(f"  {line}")
        else:
            say(f"vale  {path}")
    return code


if __name__ == "__main__":
    sys.exit(main())
