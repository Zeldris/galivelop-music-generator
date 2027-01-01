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


class Undo(Case):
    def path(self):
        return self.session / "decisiones.jsonl"

    def refused(self, code, who="persona", **extra):
        before = self.path().read_bytes() if self.path().exists() else None
        with self.assertRaises(gvmusic.Rejected) as caught:
            gvmusic.undo(self.root, "prueba", who, **extra)
        self.assertEqual(caught.exception.code, code, str(caught.exception))
        self.assertEqual(self.path().read_bytes() if self.path().exists() else None, before, "ha escrito")

    def chosen(self):
        found = self.one()
        return found["estado"], found["decision"] and found["decision"]["decision"]

    def test_it_adds_a_line_and_the_one_before_is_in_force_again(self):
        gvmusic.decide(self.root, "prueba", "persona", "cambio", "b", "más lejos", 7)
        gvmusic.decide(self.root, "prueba", "persona", "ninguna")
        before = self.path().read_bytes()
        entry = gvmusic.undo(self.root, "prueba", "persona")
        self.assertEqual(set(entry), {"formato", "fecha", "quien", "via", "decision", "revision"})
        self.assertEqual((entry["decision"], entry["via"], entry["revision"]), ("deshecha", "orden", self.one()["revision"]))
        self.assertTrue(self.path().read_bytes().startswith(before))
        self.assertEqual(self.chosen(), ("decidida", "cambio"))
        self.assertEqual(self.one()["deshacible"], 0)

    def test_twice_goes_one_by_one_and_then_there_is_nothing(self):
        gvmusic.decide(self.root, "prueba", "persona", "elegida", "a")
        gvmusic.decide(self.root, "prueba", "persona", "ninguna")
        gvmusic.undo(self.root, "prueba", "persona")
        gvmusic.undo(self.root, "prueba", "persona")
        self.assertEqual(self.chosen(), ("pendiente", None))
        self.assertEqual((self.one()["cambiada"], self.one()["deshacible"], len(self.one()["historial"])), (False, None, 4))
        self.refused("nada_que_deshacer")

    def test_without_a_file_or_with_an_empty_one_nothing_is_written(self):
        self.refused("nada_que_deshacer")
        self.assertFalse(self.path().exists())
        self.path().write_bytes(b"")
        self.refused("nada_que_deshacer")

    def test_a_half_written_last_line_stops_it(self):
        gvmusic.decide(self.root, "prueba", "persona", "ninguna")
        self.path().write_bytes(self.path().read_bytes() + b'{"formato": 1, "qui')
        self.refused("decisiones")

    def test_a_last_line_without_newline_is_kept_whole(self):
        gvmusic.decide(self.root, "prueba", "persona", "ninguna")
        self.path().write_bytes(self.path().read_bytes().rstrip(b"\n"))
        gvmusic.undo(self.root, "prueba", "persona")
        self.assertEqual([d["decision"] for d in self.one()["historial"]], ["ninguna", "deshecha"])

    def test_decisions_about_other_versions_are_not_undone(self):
        gvmusic.decide(self.root, "prueba", "persona", "ninguna")
        old = self.one()["revision"]
        (self.session / "a.mp4").write_bytes(b"otra cosa")
        self.assertIsNone(self.one()["deshacible"])
        self.refused("nada_que_deshacer")
        self.refused("cambiada", seen=old)
        gvmusic.decide(self.root, "prueba", "persona", "elegida", "a")
        gvmusic.undo(self.root, "prueba", "persona")
        self.assertEqual((self.chosen(), self.one()["cambiada"]), (("pendiente", None), False))

    def test_back_to_old_files_the_previous_one_of_that_revision_returns(self):
        first = (self.session / "a.mp4").read_bytes()
        gvmusic.decide(self.root, "prueba", "persona", "ninguna")
        (self.session / "a.mp4").write_bytes(b"otra cosa")
        gvmusic.decide(self.root, "prueba", "persona", "elegida", "a")
        (self.session / "a.mp4").write_bytes(first)
        gvmusic.decide(self.root, "prueba", "persona", "elegida", "b")
        gvmusic.undo(self.root, "prueba", "persona")
        self.assertEqual(self.chosen(), ("decidida", "ninguna"))

    def test_each_one_undoes_only_their_own(self):
        gvmusic.decide(self.root, "prueba", "persona", "elegida", "a")
        self.refused("nada_que_deshacer", "agente")
        gvmusic.decide(self.root, "prueba", "agente", "ninguna")
        gvmusic.decide(self.root, "prueba", "persona", "ninguna")
        gvmusic.decide(self.root, "prueba", "agente", "elegida", "b")
        gvmusic.undo(self.root, "prueba", "persona")
        self.assertEqual(self.chosen(), ("decidida", "elegida"))
        gvmusic.undo(self.root, "prueba", "agente")
        gvmusic.undo(self.root, "prueba", "agente")
        self.refused("nada_que_deshacer", "agente")
        self.assertEqual(self.chosen(), ("decidida", "elegida"))

    def test_it_says_which_one_and_a_newer_one_stops_it(self):
        gvmusic.decide(self.root, "prueba", "persona", "ninguna")
        seen = self.one()["deshacible"]
        gvmusic.decide(self.root, "prueba", "persona", "ninguna")    # otra ventana, igual y en el mismo segundo
        self.refused("ya_no_es", target=seen)
        self.refused("ya_no_es", target=-1)
        self.refused("ya_no_es", target=99)

    def test_the_check_is_made_under_the_same_lock_as_the_write(self):
        gvmusic.decide(self.root, "prueba", "persona", "ninguna")
        seen = self.one()["deshacible"]
        line = self.path().read_bytes()
        real, got = gvmusic.fcntl.flock, []

        def another_writes_first(file, kind):
            if kind == fcntl.LOCK_EX and not got:
                got.append(1)
                with open(self.path(), "ab") as other:
                    other.write(line)
            return real(file, kind)

        with mock.patch.object(gvmusic.fcntl, "flock", another_writes_first):
            with self.assertRaises(gvmusic.Rejected) as caught:
                gvmusic.undo(self.root, "prueba", "persona", target=seen)
        self.assertEqual((caught.exception.code, self.path().read_bytes()), ("ya_no_es", line * 2))

    def test_a_full_disk_leaves_the_decision_as_it_was(self):
        gvmusic.decide(self.root, "prueba", "persona", "ninguna")

        def full(descriptor, data):
            raise OSError(errno.ENOSPC, "No space left on device")

        with mock.patch.object(gvmusic.os, "write", full):
            self.refused("disco")
        self.assertEqual(self.chosen(), ("decidida", "ninguna"))

    def test_the_command(self):
        gvmusic.decide(self.root, "prueba", "persona", "ninguna")
        code, out, err = self.run_cli("deshacer", "prueba", "--quien", "persona")
        self.assertEqual((code, json.loads(out)["decision"]), (0, "deshecha"), err)
        code, _, err = self.run_cli("deshacer", "prueba", "--quien", "persona")
        self.assertEqual(code, 1)
        self.assertIn("que deshacer", err)

    def test_only_the_decision_in_force_is_undone(self):
        first = (self.session / "a.mp4").read_bytes()
        gvmusic.decide(self.root, "prueba", "persona", "elegida", "a")
        gvmusic.decide(self.root, "prueba", "persona", "ninguna")
        (self.session / "a.mp4").write_bytes(b"otra cosa")
        gvmusic.decide(self.root, "prueba", "persona", "elegida", "b")
        (self.session / "a.mp4").write_bytes(first)    # vuelven los primeros archivos: manda B, que es sobre otros
        self.assertEqual((self.one()["estado"], self.one()["cambiada"], self.one()["deshacible"]), ("pendiente", True, None))
        before = self.path().read_bytes()
        code, _, err = self.run_cli("deshacer", "prueba", "--quien", "persona")
        self.assertEqual(code, 1)
        self.assertIn("no es la que está en vigor", err)
        self.assertEqual(self.path().read_bytes(), before)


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

    def undo(self, headers=None, **body):
        data = {"id": "prueba", "revision": self.one()["revision"], "numero": self.one()["deshacible"], **body}
        sent = {"Origin": f"http://{self.host}", "Content-Type": "application/json", **(headers or {})}
        status, _, answer = self.ask("POST", "/api/deshacer", sent, json.dumps(data))
        return status, json.loads(answer)

    def test_the_page_undoes_as_the_person_with_the_same_defences(self):
        self.assertEqual(self.post()[0], 200)
        path = self.session / "decisiones.jsonl"
        before = path.read_bytes()
        for headers, body, expected in (({"Origin": "http://otra.example"}, {}, (403, "origen")),
                                        ({"Host": "otra.example"}, {}, (403, "host")),
                                        ({"Content-Type": "text/plain"}, {}, (415, "tipo")),
                                        (None, {"relleno": "x" * gvmusic.MAX_BODY}, (413, "tamano")),
                                        (None, {"numero": None}, (400, "cuerpo")),
                                        (None, {"numero": True}, (400, "cuerpo")),
                                        (None, {"numero": 7}, (409, "ya_no_es")),
                                        (None, {"revision": "vieja"}, (409, "cambiada"))):
            status, answer = self.undo(headers, **body)
            self.assertEqual((status, answer["codigo"]), expected, body)
        self.assertEqual(path.read_bytes(), before)
        status, answer = self.undo(quien="agente")
        self.assertEqual(status, 200, answer)
        self.assertEqual((answer["decision"]["quien"], answer["decision"]["via"]), ("persona", "pantalla"))
        status, answer = self.undo(numero=0)
        self.assertEqual((status, answer["codigo"]), (409, "nada_que_deshacer"))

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


# Un navegador de mentira, lo justo para que `gvmusic.js` entero corra en `node`: DOM, teclado, mando, vídeo y servidor.
BROWSER = r"""
const vm = require("vm"), fs = require("fs");
const texts = JSON.parse(fs.readFileSync("gvmusic_textos.json", "utf8"));
let focused = null, clock = 1000, tick = null;
const pressed = new Set(), calls = [], onWindow = {}, onDocument = {}, broken = new Set(), held = [];
const matches = (node, simple) => {
  const [, tag, rest] = /^([a-z0-9]*)(.*)$/.exec(simple);
  if (tag && node.tagName !== tag.toUpperCase()) return false;
  return (rest.match(/\.[\w-]+|#[\w-]+|\[[^\]]+\]/g) || []).every((part) => {
    if (part[0] === ".") return node.className.split(" ").includes(part.slice(1));
    if (part[0] === "#") return node.id === part.slice(1);
    const [, name, value] = /\[([\w-]+)="(.*)"\]/.exec(part);
    return String(node.attrs[name] ?? node[name]) === value;
  });
};
const chain = (node, parts) => {
  if (!matches(node, parts.at(-1))) return false;
  let up = node.parent;
  for (let i = parts.length - 2; i >= 0; i -= 1) {
    while (up && !matches(up, parts[i])) up = up.parent;
    if (!up) return false;
    up = up.parent;
  }
  return true;
};
class Node {
  constructor(tag, text = "") {
    Object.assign(this, { tagName: tag.toUpperCase(), children: [], parent: null, on: {}, attrs: {}, own: text, className: "", id: "",
      htmlFor: "", type: "", value: "", src: "", hidden: false, disabled: false, paused: true, currentTime: 0, duration: 60 });
    this.classList = { add: () => {}, remove: () => {}, toggle: () => {} };
  }
  get textContent() { return this.own + this.children.map((c) => c.textContent).join(""); }
  set textContent(value) { this.children = []; this.own = String(value); }
  append(...nodes) { for (const n of nodes) { const c = typeof n === "string" ? new Node("#text", n) : n; c.parent = this; this.children.push(c); } }
  replaceChildren(...nodes) { this.children.forEach((c) => { c.parent = null; }); this.children = []; this.own = ""; this.append(...nodes); }
  replaceWith(node) { node.parent = this.parent; this.parent.children.splice(this.parent.children.indexOf(this), 1, node); this.parent = null; }
  all() { return this.children.flatMap((c) => [c, ...c.all()]); }
  querySelectorAll(selector) { const list = selector.split(",").map((s) => s.trim().split(/\s+/)); return this.all().filter((n) => list.some((p) => chain(n, p))); }
  querySelector(selector) { return this.querySelectorAll(selector)[0] ?? null; }
  get connected() { return this === body || Boolean(this.parent?.connected); }
  addEventListener(name, fn) { (this.on[name] ||= []).push(fn); }
  emit(name, event = {}) { for (const fn of this.on[name] || []) fn(event); }
  setAttribute(name, value) { this.attrs[name] = value; }
  removeAttribute(name) { this[name] = ""; }
  focus() { focused = this; }
  scrollIntoView() {}
  getClientRects() { return this.hidden ? [] : [1]; }
  load() {}
  pause() { this.paused = true; }
  play() {
    if (broken.has(this.src.slice(-1))) return Promise.reject(Object.assign(new Error(), { name: "NotSupportedError" }));
    this.paused = false;
    this.emit("playing");
    return Promise.resolve();
  }
  click(detail = 0) {
    if (this.disabled) return;
    const event = { target: this, detail };
    for (let node = this; node; node = node.parent) node.emit("click", event);
  }
}
const body = new Node("body"), header = new Node("header"), main = new Node("main");
const back = new Node("button"), language = new Node("button"), hint = new Node("p");
main.id = "main";
header.append(back, language);
body.append(header, hint, main);
const document = { body, documentElement: {}, visibilityState: "visible", hasFocus: () => true,
  get activeElement() { return focused?.connected ? focused : body; },
  getElementById: (id) => ({ main, back, lang: language, pad: hint })[id],
  createElement: (tag) => new Node(tag),
  querySelectorAll: (selector) => body.querySelectorAll(selector),
  addEventListener: (name, fn) => { (onDocument[name] ||= []).push(fn); } };
let hash = "#/uno";
const location = { get hash() { return hash; },
  set hash(value) { hash = value; for (const fn of onWindow.hashchange || []) setImmediate(fn); } };
const decision = (words) => ({ quien: "persona", decision: "elegida", version: "a", palabras: words, segundo: null, fecha: "2027-01-01T10:00:00Z" });
const session = (id) => ({ id, revision: "r1", words: ["primera", "segunda", "tercera"] });
const sessions = { uno: session("uno"), dos: session("dos") };
const shown = (s) => {
  const history = s.words.map(decision);
  return { id: s.id, titulo: s.id, pregunta: "q", revision: s.revision, cambiada: false, estado: history.length ? "decidida" : "pendiente",
    decision: history.at(-1) ?? null, deshacible: history.length ? history.length - 1 : null, historial: history, igualadas: true,
    versiones: ["a", "b"].map((v) => ({ id: v, nombre: `N${v}`, volumen: 1, video: true })) };
};
const answer = (data) => ({ ok: true, json: () => Promise.resolve(data) });
let slow = false;
async function fetch(url, options) {
  if (url === "/textos.json") return answer(texts);
  if (url === "/api/escuchas") return answer({ carpeta: "x", escuchas: [] });
  if (url.startsWith("/api/escucha?")) return answer(shown(sessions[url.split("=")[1]]));
  const sent = JSON.parse(options.body);
  calls.push(url.split("/").at(-1));
  if (slow) await new Promise((resolve) => held.push(resolve));
  if (url === "/api/deshacer") sessions[sent.id].words.pop();
  else sessions[sent.id].words.push(sent.palabras);
  return answer({});
}
const pad = { index: 0, connected: true, mapping: "standard",
  get buttons() { return Array.from({ length: 16 }, (_, i) => ({ pressed: pressed.has(i), value: 0 })); } };
vm.runInNewContext(fs.readFileSync("gvmusic.js", "utf8"), { document, location, fetch, navigator: { getGamepads: () => [pad] },
  window: { addEventListener: (name, fn) => { (onWindow[name] ||= []).push(fn); } }, performance: { now: () => clock },
  localStorage: { getItem: () => null, setItem: () => {} }, setInterval: (fn) => { tick = fn; } });
const settle = async () => { for (let i = 0; i < 20; i += 1) await new Promise(setImmediate); };
const $ = (selector) => main.querySelector(selector);
const choice = (n) => main.querySelectorAll(".choices button")[n];
const videos = () => main.querySelectorAll("video");
const press = async (key, repeat = false) => {
  const event = { key, repeat, target: document.activeElement, defaultPrevented: false, stopped: false,
    preventDefault() { this.defaultPrevented = true; }, stopImmediatePropagation() { this.stopped = true; } };
  for (const fn of onWindow.keydown || []) fn(event);
  if (!event.stopped) for (const fn of onDocument.keydown || []) fn(event);
  if (!event.defaultPrevented && event.target.tagName === "BUTTON" && (key === "Enter" || key === " ")) event.target.click(0);
  await settle();
  return event;
};
const button = async (i) => { tick(); pressed.add(i); tick(); pressed.delete(i); tick(); await settle(); };
const click = async (node, detail = 1) => { node.click(detail); await settle(); };
const type = (node, value) => { node.value = value; node.emit("input"); };
const go = async (to) => { location.hash = to; await settle(); };
const where = () => { const n = document.activeElement; return n === main ? "main" : n.className === "undo" ? "deshacer"
  : n.className === "primary" ? "guardar o sonar" : n.textContent; };
const later = () => { clock += 1000; };
"""


@unittest.skipUnless(shutil.which("node"), "sin node")
class Browser(unittest.TestCase):
    def play(self, scenario):
        script = BROWSER + "(async () => { await settle();\n" + scenario + "\n})();"
        done = subprocess.run(["node", "-e", script], cwd=HERE, capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)

    def test_a_held_key_undoes_only_once(self):
        got = self.play("""$(".undo").focus(); await press("Enter");
        for (let i = 0; i < 8; i += 1) await press("Enter", true);
        const byKeys = [calls.length, where()];
        $(".undo")?.focus(); later(); await button(0);          // mando: A y la tecla de Steam, mantenida
        for (let i = 0; i < 8; i += 1) await press("Enter", i > 0);
        console.log(JSON.stringify([byKeys, calls.length]));""")
        self.assertEqual(got, [[1, "Me quedo con la 1: Na"], 2])

    def test_after_a_click_on_undo_the_space_bar_plays(self):
        got = self.play("""$(".undo").focus(); await click($(".undo")); const at = where(); await press(" ");
        console.log(JSON.stringify([at, calls, videos()[0].paused]));""")
        self.assertEqual(got, ["main", ["deshacer"], False])

    def test_key_and_button_at_once_act_once_in_either_order(self):
        got = self.play("""const out = [];
        const focus = () => { later(); choice(0).focus(); };
        tick();
        focus(); await press("ArrowDown"); await button(13); out.push(where());
        focus(); await button(13); const copy = await press("ArrowDown"); out.push([where(), copy.defaultPrevented]);
        later(); main.focus(); await button(2); await press(" "); out.push(videos()[0].paused);   // X y la barra
        later(); await press(" "); await button(2); out.push(videos()[0].paused);
        later(); await click(choice(3)); $("#words").focus(); await press("ArrowLeft"); videos()[0].currentTime = 20;
        await button(14); out.push(videos()[0].currentTime);     // escribiendo, la tecla no salta: salta el mando
        later(); await press("Escape"); await button(1); out.push(location.hash);
        console.log(JSON.stringify(out));""")
        second = "Me quedo con la 2: Nb"
        self.assertEqual(got, [second, [second, True], False, True, 15, ""])

    def test_undoing_does_not_forgive_what_has_not_been_heard(self):
        got = self.play("""await click(choice(2));      // «Ninguna», sin palabras
        sessions.uno.revision = "r2"; await go(""); await go("#/uno");
        await click($(".undo"));
        await click($(".form .primary"));
        console.log(JSON.stringify([calls, $(".form .error")?.textContent ?? ""]));""")
        self.assertEqual(got[0], ["deshacer"])
        self.assertIn("Falta: Na, Nb", got[1])

    def test_what_the_page_restored_gives_way_and_what_was_typed_does_not(self):
        got = self.play("""const out = [];
        await click($(".undo")); out.push($("#words").value);
        await click($(".undo")); out.push($("#words").value);
        type($("#words"), "mía"); await click($(".undo")); out.push($("#words").value);
        console.log(JSON.stringify(out));""")
        self.assertEqual(got, ["tercera", "segunda", "mía"])

    def test_a_broken_file_notice_stays_when_the_other_one_plays(self):
        got = self.play("""broken.add("b"); const warning = () => $("section .error").textContent;
        videos()[1].emit("error"); await click($("section .row .primary")); const kept = warning();
        $("section .error").textContent = texts.es.toca_primero; videos()[0].pause(); await click($("section .row .primary"));
        console.log(JSON.stringify([kept, warning()]));""")
        self.assertEqual(got, ["No se ha podido reproducir este archivo.", ""])

    def test_the_undone_notice_is_not_shown_in_another_session(self):
        got = self.play("""slow = true; await click($(".undo")); await go(""); slow = false; held.pop()(); await settle();
        await go("#/dos"); const other = [$("h1").textContent, $(".told")?.textContent ?? null];
        await go("#/uno");
        console.log(JSON.stringify([...other, $(".told")?.textContent.slice(0, 9)]));""")
        self.assertEqual(got, ["dos", None, "Deshecho."])

    def test_what_is_in_force_again_is_not_called_just_saved(self):
        got = self.play("""await click($(".undo")); const after = $(".saved b").textContent;
        await click(choice(2)); await click($(".form .primary"));
        console.log(JSON.stringify([after, $(".saved b").textContent]));""")
        self.assertEqual(got, ["✓ Tu decisión", "✓ Guardado"])

    def test_a_second_put_by_hand_survives_undoing(self):
        got = self.play("""await click(choice(3)); type($("#second"), "12.5"); await click($(".undo"));
        console.log(JSON.stringify([$("#second")?.value, choice(3).attrs["aria-pressed"]]));""")
        self.assertEqual(got, ["12.5", "true"])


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

    def node(self, body):
        """Las funciones sin DOM de la página, sacadas de su código, con `body` detrás."""
        source = (HERE / "gvmusic.js").read_text(encoding="utf-8")
        undo = source[source.index("function draftAfterUndo("):source.index("function t(key")]
        done = subprocess.run(["node", "-e", undo + body], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)

    def pads(self, *ticks):
        """Cada paso: (mandos, pantalla, activa). Un mando es la lista de botones pulsados, o None (hueco)."""
        body = """
        const make = (down, index) => down === null ? null : typeof down.mapping === "string" ? down
          : { index, connected: true, mapping: "standard", buttons: Array.from({ length: 16 }, (_, i) => ({ pressed: down.includes(i) })) };
        let state = null;
        console.log(JSON.stringify(TICKS.map(([pads, screen, active]) => {
          const step = padStep(state, pads.map(make), screen, active);
          state = step.state;
          return step.actions;
        })));"""
        return self.node(body.replace("TICKS", json.dumps(ticks)))

    @unittest.skipUnless(shutil.which("node"), "sin node")
    def test_each_press_counts_once_with_its_action(self):
        every = [0, 1, 2, 4, 5, 12, 13, 14, 15]
        got = self.pads(([[]], "a", True), ([every + [3, 9]], "a", True), ([every], "a", True), ([[]], "a", True), ([[0]], "a", True))
        self.assertEqual(got, [[], ["pulsar", "volver", "sonar", "version1", "version2", "anterior", "siguiente", "atras", "adelante"],
                               [], [], ["pulsar"]])

    @unittest.skipUnless(shutil.which("node"), "sin node")
    def test_a_button_held_on_arrival_does_nothing_until_released(self):
        got = self.pads(([[0]], "a", True), ([[0]], "a", True), ([[]], "a", True), ([[0]], "a", True),
                        ([[0]], "b", True), ([[0, 2]], "b", True), ([[]], "b", True),
                        ([[0]], "b", False), ([[0]], "b", True), ([[]], "b", False), ([[1]], "b", True), ([[1]], "b", True))
        self.assertEqual(got, [[], [], [], ["pulsar"], [], ["sonar"], [], [], [], [], [], []])

    @unittest.skipUnless(shutil.which("node"), "sin node")
    def test_holes_unplugging_and_several_pads(self):
        odd = {"index": 5, "connected": True, "mapping": "", "buttons": [{"pressed": True}]}
        gone = {"index": 6, "connected": False, "mapping": "standard", "buttons": [{"pressed": True}]}
        got = self.pads(([None, None], "a", True), ([None, []], "a", True), ([None, [0]], "a", True),
                        ([[0], [0]], "a", True),     # el mismo mando visto dos veces, uno tarde
                        ([], "a", True), ([None, [0]], "a", True),     # se desconecta y vuelve con el botón pulsado
                        ([[], []], "a", True), ([[2], [2]], "a", True), ([[2], [4]], "a", True),
                        ([[], [], [], [], [], odd, gone], "a", True))
        self.assertEqual(got, [[], [], ["pulsar"], [], [], [], [], ["sonar"], ["version1"], []])

    @unittest.skipUnless(shutil.which("node"), "sin node")
    def test_a_key_that_repeats_the_button_does_not_count_twice(self):
        got = self.node("""const last = {};
        console.log(JSON.stringify([["pulsar", "mando", 1000], ["pulsar", "tecla", 1050], ["atras", "tecla", 1060], ["atras", "mando", 1070],
          ["pulsar", "mando", 1100], ["pulsar", "tecla", 1400]].map(([a, s, at]) => firstSource(last, a, s, at))));""")
        self.assertEqual(got, [True, False, True, False, True, True])

    @unittest.skipUnless(shutil.which("node"), "sin node")
    def test_the_focus_goes_round_the_controls(self):
        got = self.node("console.log(JSON.stringify([[-1, 4, 1], [-1, 4, -1], [3, 4, 1], [0, 4, -1], [1, 4, 1], [-1, 0, 1]]"
                        ".map((a) => nextFocus(...a))));")
        self.assertEqual(got, [0, 3, 0, 3, 2, -1])

    @unittest.skipUnless(shutil.which("node"), "sin node")
    def test_after_undoing_the_form_has_what_was_put(self):
        got = self.node("""const undone = { decision: "cambio", version: "b", palabras: "más lejos", segundo: 0 };
        const plain = (d) => ({ ...d, unheard: [...d.unheard] });
        const typing = { words: "otra cosa", unheard: new Set() };
        console.log(JSON.stringify([plain(draftAfterUndo(undefined, undone, "r")),
          plain(draftAfterUndo({ words: "", kind: "ninguna" }, undone, "r")), draftAfterUndo(typing, undone, "r") === typing]));""")
        want = {"revision": "r", "words": "más lejos", "kind": "cambio", "version": "b", "second": "0", "restored": True, "hand": False,
                "changed": False, "unheard": []}
        self.assertEqual(got, [want, want, True])

    @unittest.skipUnless(shutil.which("node"), "sin node")
    def test_the_script_parses(self):
        done = subprocess.run(["node", "--check", str(HERE / "gvmusic.js")], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)


if __name__ == "__main__":
    sys.exit(unittest.main())
