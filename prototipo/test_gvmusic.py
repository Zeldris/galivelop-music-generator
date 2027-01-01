"""Tests de `gvmusic.py` (GVMG-17 y GVMG-18): volumen, rutas, Host y Origin, Range y quién puede decidir."""
import contextlib
import errno
import fcntl
import http.client
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import gvmusic

HERE = Path(__file__).resolve().parent


class Case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.tmp = Path(folder.name).resolve()
        self.root = self.tmp / "raiz"
        self.session = self.make("prueba")

    def make(self, name, versions=None, **extra):
        folder = self.root / name
        folder.mkdir(parents=True)
        (folder / "a.mp4").write_bytes(bytes(range(100)))
        (folder / "b.mp4").write_bytes(b"b" * 50)
        card = {"formato": 1, "titulo": "Título", "pregunta": "¿Cuál?",
                "versiones": versions or [{"id": "a", "nombre": "Primera", "archivo": "a.mp4", "sonoridad_lufs": -20},
                                          {"id": "b", "nombre": "Segunda", "archivo": "b.mp4", "sonoridad_lufs": -14}], **extra}
        (folder / "escucha.json").write_text(json.dumps(card), encoding="utf-8")
        return folder

    def one(self, name="prueba"):
        return gvmusic.listing(self.root, name, self.root / name)

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = gvmusic.main([*argv, "--carpeta", str(self.root)])
        return code, out.getvalue(), err.getvalue()


class Volume(Case):
    def test_the_louder_one_is_lowered_and_none_is_raised(self):
        found = self.one()
        self.assertTrue(found["igualadas"])
        self.assertEqual(found["versiones"][0]["volumen"], 1.0)
        self.assertAlmostEqual(found["versiones"][1]["volumen"], 10 ** (-6 / 20))

    def test_without_a_measure_nothing_is_touched_and_it_says_so(self):
        self.make("sin", [{"id": "a", "nombre": "A", "archivo": "a.mp4", "sonoridad_lufs": -20}, {"id": "b", "nombre": "B", "archivo": "b.mp4"}])
        found = self.one("sin")
        self.assertFalse(found["igualadas"])
        self.assertEqual([v["volumen"] for v in found["versiones"]], [1.0, 1.0])


class Cards(Case):
    def test_more_than_two_versions_are_refused(self):
        self.make("tres", [{"id": i, "nombre": i, "archivo": "a.mp4"} for i in "abc"])
        found = self.one("tres")
        self.assertEqual((found["estado"], found["codigo"]), ("error", "versiones"))
        self.assertIn("no más de 2", found["error"])

    def test_paths_that_leave_the_root_are_refused(self):
        (self.tmp / "fuera.mp4").write_bytes(b"secreto")
        os.makedirs(self.root / "enlace")
        os.symlink(self.tmp / "fuera.mp4", self.root / "enlace" / "dentro.mp4")
        for name, archivo in (("puntos", "../../fuera.mp4"), ("absoluta", str(self.tmp / "fuera.mp4")), ("enlace2", "dentro.mp4")):
            folder = self.make(name, [{"id": "a", "nombre": "A", "archivo": archivo}])
            if name == "enlace2":
                os.symlink(self.tmp / "fuera.mp4", folder / "dentro.mp4")
            found = self.one(name)
            self.assertEqual(found.get("codigo"), "ruta", f"{name}: {found}")

    def test_two_dots_are_refused_even_inside_the_root(self):
        self.make("rodeo", [{"id": "a", "nombre": "A", "archivo": "../prueba/a.mp4"}])
        self.assertEqual(self.one("rodeo")["codigo"], "ruta")

    def test_only_video_or_audio_is_served(self):
        self.make("texto", [{"id": "a", "nombre": "A", "archivo": "escucha.json"}])
        self.assertEqual(self.one("texto")["codigo"], "tipo")


class Decisions(Case):
    def test_an_agent_decision_does_not_count(self):
        code, _, err = self.run_cli("decidir", "prueba", "--quien", "agente", "--elegir", "a")
        self.assertEqual(code, 0, err)
        found = self.one()
        self.assertEqual((found["estado"], found["decision"]), ("pendiente", None))
        self.assertEqual([d["quien"] for d in found["historial"]], ["agente"])
        gvmusic.decide(self.root, "prueba", "persona", "ninguna")
        gvmusic.decide(self.root, "prueba", "agente", "elegida", "b")
        found = self.one()
        self.assertEqual((found["estado"], found["decision"]["decision"]), ("decidida", "ninguna"))

    def test_the_command_has_to_say_who(self):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()) as err:
            gvmusic.main(["decidir", "prueba", "--ninguna", "--carpeta", str(self.root)])
        self.assertIn("--quien", err.getvalue())

    def test_correcting_adds_and_erases_nothing(self):
        gvmusic.decide(self.root, "prueba", "persona", "cambio", "b", "más «lejos»", 7.24)
        path = self.session / "decisiones.jsonl"
        first = path.read_text(encoding="utf-8")
        gvmusic.decide(self.root, "prueba", "persona", "elegida", "a")
        self.assertTrue(path.read_text(encoding="utf-8").startswith(first))
        found = self.one()
        self.assertEqual([d["decision"] for d in found["historial"]], ["cambio", "elegida"])
        self.assertEqual((found["historial"][0]["palabras"], found["historial"][0]["segundo"]), ("más «lejos»", 7.2))
        self.assertEqual(found["decision"]["version"], "a")

    def test_a_change_asks_for_words_and_second(self):
        for args, code in ((("b", "", 1), "sin_palabras"), (("b", "x", None), "segundo"), (("b", "x", float("nan")), "segundo"),
                           (("c", "x", 1), "version")):
            with self.assertRaises(gvmusic.Rejected) as caught:
                gvmusic.decide(self.root, "prueba", "persona", "cambio", *args)
            self.assertEqual(caught.exception.code, code, args)
        self.assertFalse((self.session / "decisiones.jsonl").exists())

    def test_regenerated_files_make_it_pending_again(self):
        gvmusic.decide(self.root, "prueba", "persona", "elegida", "a")
        self.assertEqual(self.one()["estado"], "decidida")
        (self.session / "a.mp4").write_bytes(b"otra cosa")
        found = self.one()
        self.assertEqual((found["estado"], found["cambiada"]), ("pendiente", True))
        self.assertEqual(len(found["historial"]), 1)

    def test_a_broken_line_stops_instead_of_being_skipped(self):
        (self.session / "decisiones.jsonl").write_text("{roto\n", encoding="utf-8")
        self.assertEqual(self.one()["codigo"], "decisiones")
        with self.assertRaises(gvmusic.Rejected):
            gvmusic.decide(self.root, "prueba", "persona", "ninguna")

    def test_a_decisions_link_is_not_followed(self):
        outside = self.tmp / "ajeno"
        os.symlink(outside, self.session / "decisiones.jsonl")
        with self.assertRaises(gvmusic.Rejected) as caught:
            gvmusic.decide(self.root, "prueba", "persona", "ninguna")
        self.assertEqual(caught.exception.code, "ruta")
        self.assertFalse(outside.exists())

    def test_list_as_json(self):
        code, out, _ = self.run_cli("listar", "--json")
        self.assertEqual(code, 0)
        self.assertEqual([(e["id"], e["estado"]) for e in json.loads(out)["escuchas"]], [("prueba", "pendiente")])


class Writing(Case):
    def test_a_full_disk_leaves_no_half_line(self):
        gvmusic.decide(self.root, "prueba", "persona", "elegida", "a")
        path = self.session / "decisiones.jsonl"
        before = path.read_bytes()
        # En otro proceso: el tope de tamaño de archivo hace que `write` escriba solo una parte, como un disco lleno.
        script = ("import resource, sys, gvmusic\n"
                  "resource.setrlimit(resource.RLIMIT_FSIZE, (int(sys.argv[2]), resource.RLIM_INFINITY))\n"
                  "try:\n"
                  "    gvmusic.decide(sys.argv[1], 'prueba', 'persona', 'ninguna')\n"
                  "except gvmusic.Rejected as error:\n"
                  "    print(error.code, error)\n"
                  "else:\n"
                  "    print('dada por guardada')\n")
        done = subprocess.run([sys.executable, "-B", "-c", script, str(self.root), str(len(before) + 20)],
                              cwd=HERE, capture_output=True, text=True)
        self.assertEqual(done.stdout.split()[:1], ["disco"], done.stdout + done.stderr)
        self.assertIn("no se ha apuntado nada", done.stdout)
        self.assertEqual(path.read_bytes(), before)
        gvmusic.decide(self.root, "prueba", "persona", "ninguna")
        self.assertEqual([d["decision"] for d in self.one()["historial"]], ["elegida", "ninguna"])

    def test_a_reader_waits_for_a_line_being_written(self):
        gvmusic.decide(self.root, "prueba", "persona", "elegida", "a")
        path = self.session / "decisiones.jsonl"
        line = path.read_bytes()
        got = []

        def read():
            try:
                got.append(len(gvmusic.read_decisions(self.session)))
            except gvmusic.Rejected as error:
                got.append(str(error))

        with open(path, "ab", buffering=0) as other:    # otro proceso, a mitad de su línea
            fcntl.flock(other, fcntl.LOCK_EX)
            other.write(line[:10])
            reader = threading.Thread(target=read)
            reader.start()
            reader.join(0.3)
            self.assertEqual(got, [], "ha leído sin esperar")
            other.write(line[10:])
        reader.join(5)
        self.assertEqual(got, [2])

    def test_a_writer_waits_for_who_is_reading(self):
        gvmusic.decide(self.root, "prueba", "persona", "elegida", "a")
        path = self.session / "decisiones.jsonl"
        before = path.read_bytes()
        writer = threading.Thread(target=gvmusic.decide, args=(self.root, "prueba", "persona", "ninguna"))
        with open(path, "rb") as other:
            fcntl.flock(other, fcntl.LOCK_SH)
            writer.start()
            writer.join(0.3)
            self.assertEqual(path.read_bytes(), before, "ha escrito con otro leyendo")
        writer.join(5)
        self.assertEqual(len(gvmusic.read_decisions(self.session)), 2)


class OddCards(Case):
    def odd(self, name, text):
        folder = self.make(name)
        (folder / "escucha.json").write_text(text, encoding="utf-8")

    def card(self, **extra):
        return json.dumps({"formato": 1, "titulo": "T", "pregunta": "P", "versiones": [{"id": "a", "nombre": "A", "archivo": "a.mp4"}], **extra})

    def test_one_odd_card_does_not_hide_the_others(self):
        self.odd("enorme", self.card().replace('"a.mp4"', '"a.mp4", "sonoridad_lufs": ' + "9" * 400))
        self.odd("anidada", "[" * 100000 + "]" * 100000)
        self.odd("sin-objeto", "[]")
        self.odd("suelto", self.card(titulo="\ud800"))
        self.odd("nan", self.card(encargo=float("nan")))
        self.odd("lista", self.card(tarea=["x"]))
        self.make(os.fsdecode(b"nombre-\xff"))
        found = {one["id"]: one for one in gvmusic.listings(self.root)}
        sent = json.dumps(list(found.values()), ensure_ascii=False, allow_nan=False).encode()    # lo que hace el servidor
        self.assertTrue(sent)
        self.assertEqual({lid: one.get("codigo", one["estado"]) for lid, one in found.items()},
                         {"prueba": "pendiente", "enorme": "ficha", "anidada": "ficha", "sin-objeto": "ficha", "suelto": "ficha", "nan": "ficha",
                          "lista": "ficha", "nombre-?": "nombre"})

    def test_an_odd_decision_line_stays_in_its_session(self):
        folder = self.make("apunte")
        (folder / "decisiones.jsonl").write_text('{"quien": "persona", "decision": "ninguna", "segundo": NaN}\n', encoding="utf-8")
        self.assertEqual(self.one("apunte")["estado"], "error")
        self.assertEqual(self.one()["estado"], "pendiente")


class Server(Case):
    def setUp(self):
        super().setUp()
        self.httpd = gvmusic.server(self.root)
        threading.Thread(target=self.httpd.serve_forever, args=(0.02,), daemon=True).start()
        self.addCleanup(self.httpd.server_close)
        self.addCleanup(self.httpd.shutdown)
        self.host = f"127.0.0.1:{self.httpd.server_address[1]}"

    def ask(self, method, path, headers=None, body=None):
        connection = http.client.HTTPConnection(*self.httpd.server_address, timeout=10)
        self.addCleanup(connection.close)
        connection.request(method, path, body, {"Host": self.host, **(headers or {})})
        response = connection.getresponse()
        return response.status, dict(response.headers), response.read()

    def post(self, headers=None, **body):
        data = {"id": "prueba", "decision": "elegida", "version": "a", "revision": self.one()["revision"], **body}
        sent = {"Origin": f"http://{self.host}", "Content-Type": "application/json", **(headers or {})}
        status, _, answer = self.ask("POST", "/api/decidir", {k: v for k, v in sent.items() if v is not None}, json.dumps(data))
        return status, json.loads(answer)

    def test_it_listens_only_here(self):
        self.assertEqual(self.httpd.server_address[0], "127.0.0.1")

    def test_the_page_saves_as_the_person_whatever_the_body_says(self):
        status, answer = self.post(quien="agente")
        self.assertEqual(status, 200, answer)
        self.assertEqual((answer["decision"]["quien"], answer["decision"]["via"]), ("persona", "pantalla"))
        self.assertEqual(self.one()["estado"], "decidida")

    def test_a_full_disk_is_said_and_nothing_is_left(self):
        real = os.write
        calls = []

        def full(descriptor, data):
            if calls:
                raise OSError(errno.ENOSPC, "No space left on device")
            calls.append(1)
            return real(descriptor, data[:10])

        revision = self.one()["revision"]
        with mock.patch.object(gvmusic.os, "write", full):
            status, answer = self.post(revision=revision)
        self.assertEqual((status, answer["codigo"]), (500, "disco"), answer)
        self.assertEqual((self.session / "decisiones.jsonl").read_bytes(), b"")

    def test_the_list_opens_with_an_odd_card_in_it(self):
        self.make("rara", encargo=float("nan"))
        status, _, body = self.ask("GET", "/api/escuchas")
        self.assertEqual(status, 200)
        self.assertNotIn(b"NaN,", body)
        self.assertEqual([e["estado"] for e in json.loads(body)["escuchas"]], ["pendiente", "error"])

    def test_another_site_cannot_decide(self):
        port = self.httpd.server_address[1]
        for headers, code in (({"Origin": "http://otra.example"}, "origen"), ({"Origin": None}, "origen"),
                              ({"Origin": f"http://localhost:{port}"}, "origen"),
                              ({"Host": f"otra.example:{port}", "Origin": f"http://otra.example:{port}"}, "host")):
            status, answer = self.post(headers)
            self.assertEqual((status, answer["codigo"]), (403, code), headers)
        status, answer = self.post({"Content-Type": "text/plain"})
        self.assertEqual((status, answer["codigo"]), (415, "tipo"))
        self.assertFalse((self.session / "decisiones.jsonl").exists())

    def test_another_host_cannot_read(self):
        status, _, answer = self.ask("GET", "/api/escuchas", {"Host": "otra.example"})
        self.assertEqual((status, json.loads(answer)["codigo"]), (403, "host"))

    def test_the_body_has_a_limit(self):
        status, answer = self.post(palabras="x" * gvmusic.MAX_BODY)
        self.assertEqual((status, answer["codigo"]), (413, "tamano"))

    def test_a_stale_page_cannot_decide(self):
        status, answer = self.post(revision="vieja")
        self.assertEqual((status, answer["codigo"]), (409, "cambiada"))

    def test_range_lets_the_video_jump(self):
        url = "/media?id=prueba&v=a"
        whole = bytes(range(100))
        for asked, status, body, described in (("bytes=10-19", 206, whole[10:20], "bytes 10-19/100"),
                                               ("bytes=90-", 206, whole[90:], "bytes 90-99/100"),
                                               ("bytes=-5", 206, whole[-5:], "bytes 95-99/100"),
                                               ("bytes=95-500", 206, whole[95:], "bytes 95-99/100"),
                                               ("bytes=100-", 416, b"", "bytes */100"),
                                               (None, 200, whole, None)):
            got = self.ask("GET", url, {"Range": asked} if asked else {})
            self.assertEqual((got[0], got[2], got[1].get("Content-Range")), (status, body, described), asked)

    def test_only_cited_files_are_served(self):
        (self.session / "otro.mp4").write_bytes(b"no citado")
        for path in ("/media?id=prueba&v=otro.mp4", "/media?id=..&v=a", "/prueba/otro.mp4", "/../gvmusic.py", "/media?id=prueba&v=../otro.mp4"):
            status, _, body = self.ask("GET", path)
            self.assertEqual((status, json.loads(body)["codigo"]), (404, "no_existe"), path)


class Page(unittest.TestCase):
    def test_both_languages_say_the_same_things(self):
        texts = json.loads((HERE / "gvmusic_textos.json").read_text(encoding="utf-8"))
        self.assertEqual(set(texts["es"]), set(texts["en"]))

    def test_nothing_comes_from_outside_and_no_text_is_read_as_html(self):
        for name in ("gvmusic.html", "gvmusic.js", "gvmusic.css"):
            content = (HERE / name).read_text(encoding="utf-8")
            for forbidden in ("https://", "innerHTML", "insertAdjacentHTML", "@import"):
                self.assertNotIn(forbidden, content, name)

    @unittest.skipUnless(shutil.which("node"), "sin node")
    def test_a_shorter_version_does_not_lose_the_place(self):
        source = (HERE / "gvmusic.js").read_text(encoding="utf-8")
        start = source.index("function switchPlan(")
        function = source[start:source.index("\n}\n", start) + 3]
        # De una de 60 s, sonando en el 46,9, a una de 30 s y vuelta; y un cambio entre dos que llegan a ese segundo.
        script = function + ("const short = switchPlan(46.9, true, null, 30);\n"
                             "const back = switchPlan(30, false, short.kept, 60);\n"
                             "const plain = switchPlan(12, true, null, 30);\n"
                             "console.log(JSON.stringify([short, back, plain]));\n")
        done = subprocess.run(["node", "-e", script], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout), [{"at": 30, "play": False, "kept": {"at": 46.9, "playing": True}},
                                                   {"at": 46.9, "play": True, "kept": None}, {"at": 12, "play": True, "kept": None}])

    @unittest.skipUnless(shutil.which("node"), "sin node")
    def test_the_script_parses(self):
        done = subprocess.run(["node", "--check", str(HERE / "gvmusic.js")], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)


if __name__ == "__main__":
    sys.exit(unittest.main())
