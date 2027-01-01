#!/usr/bin/env python3
"""GVMusic, primera pantalla: escuchar dos versiones como mucho y decidir (GVMG-17 y GVMG-18).

  python3 gvmusic.py [--puerto N] [--carpeta <raíz de escuchas>]
  python3 gvmusic.py listar [--json] [--carpeta <raíz>]
  python3 gvmusic.py decidir <id> --quien persona|agente (--elegir <versión> | --ninguna | --cambio --version <versión> --segundo <s>)
                             [--palabras "…"] [--carpeta <raíz>]
  python3 gvmusic.py deshacer <id> --quien persona|agente [--carpeta <raíz>]

Una Escucha es una carpeta con su `escucha.json` (formato en docs/tasks/GVMG-17.md); sus decisiones se añaden a `decisiones.jsonl`, en la misma
carpeta. Solo cuenta la decisión de la persona (D-20 y D-21): la de un agente queda a la vista como propuesta. La pantalla y las órdenes llaman a
las mismas funciones. Deshacer añade una línea
`deshecha`: nada se borra. Solo biblioteca estándar, atada a 127.0.0.1.
"""
import argparse
import datetime
import fcntl
import hashlib
import json
import math
import os
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

HERE = Path(__file__).resolve().parent
DEFAULT_ROOT = Path.home() / ".local/share/galivelop-audio/escuchas"
DEFAULT_PORT = 8787
FORMAT = 1
CARD = "escucha.json"
DECISIONS = "decisiones.jsonl"
MAX_VERSIONS = 2          # la persona pide dos como mucho en cada Escucha
MAX_BODY = 16 * 1024
MAX_WORDS = 2000
CHUNK = 64 * 1024
WHO = ("persona", "agente")
KINDS = ("elegida", "ninguna", "cambio")
UNDONE = "deshecha"        # la línea que anula la última decisión vigente de su `quien` en su revisión
MEDIA = {".mp4": "video/mp4", ".webm": "video/webm", ".m4a": "audio/mp4", ".mp3": "audio/mpeg", ".ogg": "audio/ogg", ".opus": "audio/ogg",
         ".flac": "audio/flac", ".wav": "audio/wav"}
PAGE = {"/": ("gvmusic.html", "text/html"), "/gvmusic.js": ("gvmusic.js", "text/javascript"),
        "/gvmusic.css": ("gvmusic.css", "text/css"), "/textos.json": ("gvmusic_textos.json", "application/json")}
HEADERS = {"X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "Cache-Control": "no-store",
           "Content-Security-Policy": "default-src 'self'; img-src data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"}
_hashes = {}


class Rejected(ValueError):
    """Un no con su motivo: `code` lo traduce la pantalla; el mensaje es para la orden."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def _encodable(value):
    """Un texto que se puede escribir y enviar: sin caracteres sueltos (ni nombres de carpeta que no sean UTF-8)."""
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _printable(value):
    return value.encode("utf-8", "replace").decode()


def _text(value):
    return isinstance(value, str) and bool(value.strip()) and _encodable(value)


def _number(value):
    try:
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    except OverflowError:    # un entero con cientos de cifras
        return False


def inside(root, folder, name):
    """El archivo `name` de una Escucha, o `Rejected`: ni absoluto, ni con `..`, ni un enlace que salga de la raíz."""
    if not _text(name) or "\0" in name or Path(name).is_absolute() or ".." in Path(name).parts:
        raise Rejected("ruta", f"«{name}» no es una ruta relativa sin `..`")
    path = (Path(folder) / name).resolve()
    if not path.is_relative_to(Path(root).resolve()):
        raise Rejected("ruta", f"«{name}» sale de la carpeta de escuchas")
    if path.suffix.lower() not in MEDIA:
        raise Rejected("tipo", f"«{name}» no es un vídeo ni un audio ({', '.join(MEDIA)})")
    if not path.is_file():
        raise Rejected("falta", f"no está «{name}»")
    return path


def load_card(root, folder):
    """El `escucha.json` validado, con la ruta real de cada versión."""
    source = Path(folder) / CARD
    if not source.resolve().is_relative_to(Path(root).resolve()):
        raise Rejected("ruta", f"{CARD} sale de la carpeta de escuchas")
    try:
        card = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        raise Rejected("ficha", f"{source} no se puede leer como JSON") from None
    if not isinstance(card, dict):    # según la versión de Python, un JSON muy anidado se lee o da RecursionError: el mismo motivo
        raise Rejected("ficha", f"{source} no es un objeto JSON")
    if type(card.get("formato")) is not int or card["formato"] != FORMAT:
        raise Rejected("formato", f"{source}: `formato` tiene que ser {FORMAT}")
    for key in ("titulo", "pregunta"):
        if not _text(card.get(key)):
            raise Rejected("ficha", f"{source}: falta `{key}` o tiene un carácter suelto")
    for key in ("encargo", "tarea"):
        if card.get(key) is not None and not (isinstance(card[key], str) and _encodable(card[key])):
            raise Rejected("ficha", f"{source}: `{key}` es un texto")
    versions = card.get("versiones")
    if not isinstance(versions, list) or not 1 <= len(versions) <= MAX_VERSIONS:
        raise Rejected("versiones", f"{source}: `versiones` lleva una o dos, no más de {MAX_VERSIONS}")
    seen, found = set(), []
    for version in versions:
        if not isinstance(version, dict) or not all(_text(version.get(key)) for key in ("id", "nombre", "archivo")):
            raise Rejected("ficha", f"{source}: cada versión lleva `id`, `nombre` y `archivo`")
        if version["id"] in seen:
            raise Rejected("ficha", f"{source}: hay dos versiones con el id «{version['id']}»")
        seen.add(version["id"])
        loudness = version.get("sonoridad_lufs")
        if loudness is not None and not (_number(loudness) and -100 < loudness < 20):
            raise Rejected("ficha", f"{source}: `sonoridad_lufs` es un número en LUFS")
        found.append({"id": version["id"], "nombre": version["nombre"], "sonoridad_lufs": loudness,
                      "path": inside(root, folder, version["archivo"])})
    return {"titulo": card["titulo"], "pregunta": card["pregunta"], "encargo": card.get("encargo"), "tarea": card.get("tarea"),
            "versiones": found}


def volumes(loudness):
    """(igualadas, volumen de cada una): se baja la más fuerte hasta la más floja y nunca se sube; sin todas las medidas no se toca nada."""
    if any(value is None for value in loudness):
        return False, [1.0] * len(loudness)
    target = min(loudness)
    return True, [10 ** ((target - value) / 20) for value in loudness]


def _hash(path):
    stat = path.stat()
    key = (str(path), stat.st_size, stat.st_mtime_ns)
    if key not in _hashes:
        digest = hashlib.sha256()
        with open(path, "rb") as file:
            for block in iter(lambda: file.read(CHUNK), b""):
                digest.update(block)
        _hashes[key] = digest.hexdigest()
    return _hashes[key]


def revision(folder, card):
    """Huella de lo que se ha oído y preguntado: si cambia, la decisión anterior era sobre otra cosa."""
    parts = [card["titulo"], card["pregunta"], *(f"{v['id']}={_hash(v['path'])}" for v in card["versiones"])]
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()


def find(root):
    """{id: carpeta} de las Escuchas bajo la raíz; el id es la ruta relativa. No entra en carpetas enlazadas."""
    root = Path(root)
    found = {}
    for folder, dirs, files in os.walk(root, followlinks=False):
        dirs.sort()
        if CARD in files:
            found[Path(folder).relative_to(root).as_posix()] = Path(folder)
    return found


def _decisions_path(folder):
    path = Path(folder) / DECISIONS
    if path.is_symlink():
        raise Rejected("ruta", f"{path} es un enlace")
    return path


def _parse(path, data):
    entries = []
    try:
        for line in data.decode("utf-8").split("\n"):
            if not line.strip():
                continue
            entry = json.loads(line)
            if not isinstance(entry, dict) or entry.get("quien") not in WHO or entry.get("decision") not in (*KINDS, UNDONE):
                raise ValueError(line)
            entries.append(entry)
    except (ValueError, RecursionError):
        raise Rejected("decisiones", f"{path} tiene una línea que no se entiende; hay que arreglarla a mano") from None
    return entries


def read_decisions(folder):
    """Lee con cerrojo compartido: nunca pilla a medias lo que otro proceso está añadiendo."""
    path = _decisions_path(folder)
    try:
        with open(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as file:
            fcntl.flock(file, fcntl.LOCK_SH)
            data = file.read()
    except FileNotFoundError:
        return []
    except OSError as error:
        raise Rejected("decisiones", f"no se puede leer {path} ({error.strerror})") from None
    return _parse(path, data)


def in_force(history, who, mark=None):
    """(la que vale, la que se puede deshacer en la revisión `mark`) de `who`.

    Vale la última línea suya; si esa es un deshacer, la anterior no anulada de esa misma revisión, o ninguna."""
    stacks, current = {}, None
    for entry in history:
        if entry["quien"] != who:
            continue
        stack = stacks.setdefault(str(entry.get("revision")), [])
        if entry["decision"] == UNDONE:
            del stack[-1:]
            current = stack[-1] if stack else None
        else:
            stack.append(entry)
            current = entry
    last = stacks.get(str(mark))
    return current, last[-1] if last else None


def _append(folder, build):
    """Añade una línea entera o ninguna; lo que ya había no se toca. `build(lo apuntado)` la hace, o dice que no, con el cerrojo puesto."""
    path = _decisions_path(folder)
    try:
        descriptor = os.open(path, os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW, 0o644)
        with open(descriptor, "rb") as file:    # cerrarlo suelta el cerrojo
            fcntl.flock(file, fcntl.LOCK_EX)
            before = file.read()
            entry = build(_parse(path, before))
            line = (json.dumps(entry, ensure_ascii=False) + "\n").encode()
            left = memoryview((b"\n" if before and not before.endswith(b"\n") else b"") + line)
            try:
                while left:    # con el disco lleno, `write` puede escribir solo una parte
                    written = os.write(descriptor, left)
                    if written <= 0:
                        raise OSError("no se ha podido escribir")
                    left = left[written:]
                os.fsync(descriptor)
            except BaseException:
                os.ftruncate(descriptor, len(before))    # solo se quita lo recién escrito, con el cerrojo puesto
                raise
    except OSError as error:
        raise Rejected("disco", f"no se ha podido guardar la decisión en {path} ({error.strerror or error}): "
                                "no se ha apuntado nada; mira si el disco está lleno") from None
    return entry


def _entry(who, via, kind, mark, **extra):
    return {"formato": FORMAT, "fecha": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "quien": who, "via": via,
            "decision": kind, **extra, "revision": mark}


def listing(root, lid, folder):
    """Una Escucha con su estado. Lo que falle en una se queda en ella: las demás se ven."""
    try:
        found = _listing(root, lid, folder)
        json.dumps(found, ensure_ascii=False, allow_nan=False).encode()    # lo que no se pueda enviar es un error de esta sola
    except Exception as error:
        return {"id": _printable(lid), "estado": "error", "codigo": getattr(error, "code", "ficha"), "error": _printable(str(error))}
    return found


def _listing(root, lid, folder):
    """Solo la última decisión de la persona la da por decidida."""
    if not _encodable(lid):
        raise Rejected("nombre", f"el nombre de la carpeta «{_printable(lid)}» no es UTF-8")
    card = load_card(root, folder)
    history = read_decisions(folder)
    mark = revision(folder, card)
    current, last = in_force(history, "persona", mark)
    equalized, levels = volumes([v["sonoridad_lufs"] for v in card["versiones"]])
    changed = current is not None and current.get("revision") != mark
    return {"id": lid, "titulo": card["titulo"], "pregunta": card["pregunta"], "encargo": card["encargo"], "tarea": card["tarea"],
            "estado": "pendiente" if current is None or changed else "decidida", "cambiada": changed, "decision": current,
            # Qué línea anularía «Deshacer»: la que se ve como decisión.
            "deshacible": next((n for n, e in enumerate(history) if e is current and e is last), None),
            "historial": history, "revision": mark, "igualadas": equalized,
            "versiones": [{"id": v["id"], "nombre": v["nombre"], "sonoridad_lufs": v["sonoridad_lufs"], "volumen": level,
                           "video": MEDIA[v["path"].suffix.lower()].startswith("video/")} for v, level in zip(card["versiones"], levels)]}


def listings(root):
    return [listing(root, lid, folder) for lid, folder in find(root).items()]


def folder_of(root, lid):
    folder = find(root).get(lid)
    if folder is None:
        raise Rejected("no_existe", f"no hay ninguna escucha «{lid}» en {root}")
    return folder


def decide(root, lid, who, kind, version=None, words="", second=None, seen=None, via="orden"):
    """Añade una decisión; nunca borra ni cambia las anteriores. `seen` es la revisión que se tenía delante."""
    if who not in WHO:
        raise Rejected("quien", "`quien` es persona o agente")
    if kind not in KINDS:
        raise Rejected("decision", f"la decisión es una de {', '.join(KINDS)}")
    folder = folder_of(root, lid)
    card = load_card(root, folder)
    if words is None:
        words = ""
    if isinstance(words, str) and not _encodable(words):
        raise Rejected("cuerpo", "las palabras tienen un carácter suelto")
    if not isinstance(words, str) or len(words) > MAX_WORDS:
        raise Rejected("palabras_largas", f"las palabras son un texto de {MAX_WORDS} letras como mucho")
    ids = [v["id"] for v in card["versiones"]]
    if kind == "ninguna":
        if version is not None:
            raise Rejected("version", "`ninguna` no lleva versión")
    elif version not in ids:
        raise Rejected("version", f"la versión es una de {', '.join(ids)}")
    if kind == "cambio":
        if not words.strip():
            raise Rejected("sin_palabras", "un cambio se pide con sus palabras")
        if not (_number(second) and 0 <= second < 1e6):
            raise Rejected("segundo", "un cambio lleva el segundo, cero o más")
        second = round(float(second), 1)
    elif second is not None:
        raise Rejected("segundo", "el segundo solo va con un cambio")
    mark = revision(folder, card)
    if seen is not None and seen != mark:
        raise Rejected("cambiada", "las versiones han cambiado desde que se abrieron: hay que volver a escucharlas")
    entry = _entry(who, via, kind, mark, version=version, palabras=words, segundo=second)
    return _append(folder, lambda history: entry)


def undo(root, lid, who, target=None, seen=None, via="orden"):
    """Anula la decisión en vigor de `who` si es sobre la revisión actual, añadiendo una línea. `target` es el número de línea (desde 0)
    que quien deshace cree estar anulando; `seen`, la revisión que tenía delante."""
    if who not in WHO:
        raise Rejected("quien", "`quien` es persona o agente")
    folder = folder_of(root, lid)
    mark = revision(folder, load_card(root, folder))
    if seen is not None and seen != mark:
        raise Rejected("cambiada", "las versiones han cambiado desde que se abrieron: hay que volver a escucharlas")

    def build(history):
        current, last = in_force(history, who, mark)
        if last is None:
            raise Rejected("nada_que_deshacer", f"no hay ninguna decisión de {who} sobre estas versiones que deshacer")
        if current is not last:
            raise Rejected("nada_que_deshacer", f"la última decisión de {who} sobre estas versiones no es la que está en vigor: "
                                                "no hay nada que deshacer; decide otra vez")
        if target is not None and not (0 <= target < len(history) and history[target] is last):
            raise Rejected("ya_no_es", "esa ya no es la última decisión: mira cómo ha quedado")
        return _entry(who, via, UNDONE, mark)

    build(read_decisions(folder))    # sin nada que deshacer no se crea ni el archivo
    return _append(folder, build)


def byte_range(header, size):
    """(primero, último) de una cabecera Range de un solo tramo; None si no la hay o no se entiende; `Rejected` si cae fuera."""
    match = re.fullmatch(r"bytes=(\d*)-(\d*)", (header or "").strip())
    if not match or match.group(1) == match.group(2) == "":
        return None
    first, last = match.groups()
    if first == "":
        start, end = max(size - int(last), 0), size - 1
        if int(last) == 0:
            start = size
    else:
        start, end = int(first), min(int(last), size - 1) if last else size - 1
        if last and int(last) < start:
            return None
    if start >= size:
        raise Rejected("rango", "el tramo pedido está fuera del archivo")
    return start, end


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 60

    def log_message(self, *args):
        pass

    def _send(self, status, body, kind, extra=()):
        self.send_response(status)
        for name, value in {**HEADERS, "Content-Type": f"{kind}; charset=utf-8", "Content-Length": str(len(body)), **dict(extra)}.items():
            self.send_header(name, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, status, data):
        self._send(status, json.dumps(data, ensure_ascii=False).encode(), "application/json")

    def _refuse(self, status, code, message):
        self.close_connection = True    # puede quedar cuerpo sin leer
        self._json(status, {"codigo": code, "error": message})

    def _own_host(self):
        """El `Host` con el que se sirve; otro nombre que apunte a 127.0.0.1 (DNS rebinding) se rechaza."""
        port = self.server.server_address[1]
        host = self.headers.get("Host", "")
        return host if host in (f"127.0.0.1:{port}", f"localhost:{port}") else None

    def do_GET(self):
        if not self._own_host():
            return self._refuse(403, "host", "Host ajeno")
        url = urlsplit(self.path)
        query = {key: values[0] for key, values in parse_qs(url.query).items()}
        try:
            if url.path in PAGE:
                name, kind = PAGE[url.path]
                return self._send(200, (HERE / name).read_bytes(), kind)
            if url.path == "/api/escuchas":
                return self._json(200, {"carpeta": str(self.server.root), "escuchas": listings(self.server.root)})
            if url.path == "/api/escucha":
                lid = query.get("id", "")
                return self._json(200, listing(self.server.root, lid, folder_of(self.server.root, lid)))
            if url.path == "/media":
                return self._media(query.get("id", ""), query.get("v", ""))
        except Rejected as error:
            return self._refuse(404, error.code, str(error))
        except (BrokenPipeError, ConnectionResetError):
            return None
        return self._refuse(404, "no_existe", "no está")

    do_HEAD = do_GET

    def _media(self, lid, vid):
        """Solo lo que cita un `escucha.json`: de la dirección no sale ninguna ruta, solo dos identificadores."""
        card = load_card(self.server.root, folder_of(self.server.root, lid))
        path = next((v["path"] for v in card["versiones"] if v["id"] == vid), None)
        if path is None:
            raise Rejected("no_existe", "no hay esa versión")
        with open(path, "rb") as file:
            size = os.fstat(file.fileno()).st_size
            try:
                span = byte_range(self.headers.get("Range"), size)
            except Rejected:
                return self._send(416, b"", "text/plain", {"Content-Range": f"bytes */{size}"})
            start, end = span or (0, size - 1)
            self.send_response(206 if span else 200)
            headers = {**HEADERS, "Content-Type": MEDIA[path.suffix.lower()], "Content-Length": str(end - start + 1), "Accept-Ranges": "bytes"}
            if span:
                headers["Content-Range"] = f"bytes {start}-{end}/{size}"
            for name, value in headers.items():
                self.send_header(name, value)
            self.end_headers()
            if self.command == "HEAD":
                return None
            file.seek(start)
            left = end - start + 1
            while left:
                block = file.read(min(CHUNK, left))
                if not block:
                    self.close_connection = True
                    break
                self.wfile.write(block)
                left -= len(block)
        return None

    def do_POST(self):
        host = self._own_host()
        if not host:
            return self._refuse(403, "host", "Host ajeno")
        if self.headers.get("Origin") != f"http://{host}":
            return self._refuse(403, "origen", "Origin ajeno: solo decide la propia página")
        route = urlsplit(self.path).path
        if route not in ("/api/decidir", "/api/deshacer"):
            return self._refuse(404, "no_existe", "no está")
        if self.headers.get_content_type() != "application/json":
            return self._refuse(415, "tipo", "se pide application/json")
        length = self.headers.get("Content-Length", "")
        if not length.isdigit() or "Transfer-Encoding" in self.headers:
            return self._refuse(411, "tamano", "falta Content-Length")
        if int(length) > MAX_BODY:
            return self._refuse(413, "tamano", f"el cuerpo pasa de {MAX_BODY} bytes")
        try:
            data = json.loads(self.rfile.read(int(length)))
            if not isinstance(data, dict) or not isinstance(data.get("id"), str) or not _text(data.get("revision")):
                raise Rejected("cuerpo", "faltan `id` o `revision`")
            # Quien escribe desde la pantalla es la persona: no se lee del cuerpo.
            if route == "/api/deshacer":
                if type(data.get("numero")) is not int:
                    raise Rejected("cuerpo", "falta `numero`: la decisión que se quiere deshacer")
                entry = undo(self.server.root, data["id"], "persona", data["numero"], data["revision"], via="pantalla")
            else:
                entry = decide(self.server.root, data["id"], "persona", data.get("decision"), data.get("version"), data.get("palabras"),
                               data.get("segundo"), data["revision"], via="pantalla")
        except Rejected as error:
            return self._refuse({"cambiada": 409, "ya_no_es": 409, "nada_que_deshacer": 409, "disco": 500}.get(error.code, 400), error.code, str(error))
        except ValueError:
            return self._refuse(400, "cuerpo", "el cuerpo no es JSON")
        except OSError as error:
            return self._refuse(500, "otro", str(error))
        return self._json(200, {"decision": entry})


def server(root, port=0):
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    httpd.daemon_threads = True
    httpd.root = Path(root).expanduser().resolve()
    return httpd


def main(argv):
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--carpeta", default=argparse.SUPPRESS, help="raíz de las escuchas")
    parser = argparse.ArgumentParser(prog="gvmusic.py", parents=[common])
    parser.add_argument("--puerto", type=int, default=DEFAULT_PORT)
    commands = parser.add_subparsers(dest="command")
    show = commands.add_parser("listar", parents=[common])
    show.add_argument("--json", action="store_true")
    say = commands.add_parser("decidir", parents=[common])
    say.add_argument("id")
    say.add_argument("--quien", required=True, choices=WHO)
    kind = say.add_mutually_exclusive_group(required=True)
    kind.add_argument("--elegir", metavar="VERSION")
    kind.add_argument("--ninguna", action="store_true")
    kind.add_argument("--cambio", action="store_true")
    say.add_argument("--version", help="la versión del cambio")
    say.add_argument("--segundo", type=float)
    say.add_argument("--palabras", default="")
    back = commands.add_parser("deshacer", parents=[common])
    back.add_argument("id")
    back.add_argument("--quien", required=True, choices=WHO)
    args = parser.parse_args(argv)
    root = Path(getattr(args, "carpeta", DEFAULT_ROOT)).expanduser()
    try:
        if args.command == "listar":
            found = listings(root)
            if args.json:
                print(json.dumps({"formato": FORMAT, "carpeta": str(root), "escuchas": found}, ensure_ascii=False, indent=1))
            else:
                for one in found:
                    print(f"{one['estado']:9}  {one['id']}  {one.get('titulo') or one.get('error')}")
        elif args.command == "decidir":
            if args.version is not None and not args.cambio:
                raise Rejected("version", "`--version` solo va con `--cambio`; para elegir, `--elegir <versión>`")
            chosen = "elegida" if args.elegir is not None else "ninguna" if args.ninguna else "cambio"
            entry = decide(root, args.id, args.quien, chosen, args.elegir if args.elegir is not None else args.version,
                           args.palabras, args.segundo)
            print(json.dumps(entry, ensure_ascii=False))
        elif args.command == "deshacer":
            print(json.dumps(undo(root, args.id, args.quien), ensure_ascii=False))
        else:
            if not root.is_dir():
                print(f"no existe la carpeta de escuchas {root}", file=sys.stderr)
                return 1
            with server(root, args.puerto) as httpd:
                print(f"GVMusic en http://127.0.0.1:{httpd.server_address[1]}/  (escuchas de {httpd.root}; Ctrl+C para cerrar)", flush=True)
                try:
                    httpd.serve_forever()
                except KeyboardInterrupt:
                    pass
    except (Rejected, OSError, OverflowError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
