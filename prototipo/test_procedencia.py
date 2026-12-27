"""Pruebas de la procedencia (procedencia.py): sin la tarjeta, sin los bancos y sin audio; el disco, con carpetas y clones de juguete."""
import contextlib
import copy
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import arreglos  # noqa: E402
import encargo  # noqa: E402
import marca  # noqa: E402
import procedencia  # noqa: E402
import sonido  # noqa: E402
import voz  # noqa: E402

SHA = "a" * 64
OTHER = "b" * 64
COMMIT = "c" * 40


def bank(licence="CC0-1.0", **extra):
    return {"tipo": "banco", "nombre": "Banco", "autor": "Alguien", "url": "https://ejemplo.org/b", "commit": COMMIT, "licencia": licence,
            "licencia_en": "https://ejemplo.org/l", "licencia_sha256": SHA, "comprobada": "2026-01-01", **extra}


def filed(kind="grabacion", archivo="ambiente/olas.wav"):
    return {"tipo": kind, "nombre": "Olas", "autor": "Otro", "url": "https://ejemplo.org/o", "archivo": archivo, "sha256": SHA,
            "licencia": "PDM-1.0", "licencia_en": "https://ejemplo.org/l", "comprobada": "2026-01-01"}


CATALOGUE = {"esquema": "gvmg.fuentes/1", "fuentes": {
    "uno": bank(), "dos": bank(), "piano": bank("CC-BY-3.0", nombre="Piano", autor="Holm", cambios="ecualizado"),
    "olas": filed(), "obra": filed("partitura", "muestreado/obra/o.mid")}}
CREDIT = "Piano, Holm, CC BY 3.0 (https://creativecommons.org/licenses/by/3.0/), modificado: ecualizado"


def delivery(sources=("uno", "piano"), work="propia", credit=CREDIT):
    return {"creditos": credit, "piezas": {"es": {"sha256": SHA, "fuentes": list(sources), "composicion": work}}}


CARD = {"sha256": SHA, "muestras": {"arpa": ["uno/a.wav"], "piano": {"piano/x.flac": 1}}}


class Folder(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def write(self, name, content):
        path = self.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content if isinstance(content, bytes) else
                         (content if isinstance(content, str) else json.dumps(content, ensure_ascii=False)).encode())
        return path


class Loading(Folder):
    def reason(self, content, expected):
        with self.assertRaises(ValueError) as caught:
            procedencia.load(self.write("f.json", content))
        self.assertIn(expected, str(caught.exception))

    def changed(self, name, key, value, expected):
        data = copy.deepcopy(CATALOGUE)
        if value is None:
            del data["fuentes"][name][key]
        else:
            data["fuentes"][name][key] = value
        self.reason(data, expected)

    def test_healthy(self):
        self.assertEqual(procedencia.load(self.write("f.json", CATALOGUE)), CATALOGUE)

    def test_unreadable_and_malformed(self):
        with self.assertRaisesRegex(ValueError, "no se puede leer"):
            procedencia.load(self.folder / "no.json")
        with self.assertRaisesRegex(ValueError, "no se puede leer"):
            procedencia.load(self.folder)
        self.reason(b"\xff\xfe", "no se puede leer")
        self.reason("{", "no es JSON")
        self.reason("[1]", "no es un objeto")
        self.reason('{"esquema": 1, "esquema": 2}', "«esquema» está repetido")
        self.reason("[" * 100000, "demasiado anidado")
        self.reason('{"esquema": ' + "1" * 5000 + "}", "catálogo:")

    def test_shape(self):
        self.reason({**CATALOGUE, "extra": 1}, "extra: no es un campo")
        self.reason({**CATALOGUE, "esquema": "otro"}, "esquema: tiene que ser")
        for sources in ({}, [], None):
            self.reason({**CATALOGUE, "fuentes": sources}, "fuentes: falta, está vacío")
        self.reason({**CATALOGUE, "fuentes": {"uno": 3}}, "fuentes.uno: no es un objeto")
        for name in ("propia", " x", "a/b", ""):
            self.reason({**CATALOGUE, "fuentes": {name: bank()}}, "no vale como id")

    def test_fields(self):
        self.changed("uno", "tipo", "disco", "fuentes.uno.tipo: tiene que ser")
        self.changed("uno", "tipo", ["banco"], "fuentes.uno.tipo: tiene que ser")
        for key in ("nombre", "autor", "url", "licencia", "licencia_en", "comprobada", "commit", "licencia_sha256"):
            self.changed("uno", key, None, f"fuentes.uno.{key}: falta")
        for key in ("archivo", "sha256"):
            self.changed("olas", key, None, f"fuentes.olas.{key}: falta")
        self.changed("uno", "sobra", "x", "fuentes.uno.sobra: no es un campo")
        self.changed("olas", "commit", COMMIT, "fuentes.olas.commit: no es un campo")
        for value in (True, ["x"], 3, "", " x", "a\nb"):
            self.changed("uno", "nombre", value, "fuentes.uno.nombre: tiene que ser un texto")
        self.changed("piano", "cambios", None, "y la licencia pide crédito")
        self.changed("uno", "commit", "C" * 40, "en minúsculas")
        self.changed("uno", "licencia_sha256", "a" * 63, "64 cifras")
        self.changed("olas", "sha256", "A" * 64, "en minúsculas")
        for key in ("url", "licencia_en"):
            self.changed("uno", key, "http://ejemplo.org", "dirección https")
            self.changed("uno", key, "https://", "dirección https")
        for path in ("/etc/x", "~/x", "a/../../x"):
            self.changed("olas", "archivo", path, "dentro de la carpeta del audio")

    def test_dates(self):
        for value in ("2026-02-30", "20260101", "ayer"):
            self.changed("uno", "comprobada", value, "fecha real")
        self.changed("uno", "comprobada", "2999-01-01", "fecha futura")

    def test_licences(self):
        for value in ("CC-BY-NC-4.0", "CC-BY-ND-3.0", "CC-BY-SA-4.0"):
            self.changed("uno", "licencia", value, f"la licencia «{value}» no la admite D-17: prohíbe")
        self.changed("uno", "licencia", "GPL-3.0", "la licencia «GPL-3.0» no la admite D-17; las admitidas")
        self.changed("uno", "licencia", ["CC0-1.0"], "tiene que ser un texto")


class Credits(unittest.TestCase):
    def test_credit(self):
        self.assertIsNone(procedencia.credits(["uno", "olas"], CATALOGUE))
        self.assertEqual(procedencia.credits(["uno", "piano", "piano"], CATALOGUE), CREDIT)
        with self.assertRaisesRegex(ValueError, "«nada» no está en el catálogo"):
            procedencia.credits(["nada"], CATALOGUE)


class Delivery(unittest.TestCase):
    def said(self, data, card=None, sha256=SHA, piece="es", expected=None):
        found, measures = procedencia.source_problems(data, piece, sha256, CATALOGUE, card)
        if expected is None:
            self.assertEqual(found, [])
        else:
            self.assertIn(expected, "\n".join(found))
        return found, measures

    def with_piece(self, key, value, expected):
        data = delivery()
        if value is None:
            del data["piezas"]["es"][key]
        else:
            data["piezas"]["es"][key] = value
        self.said(data, expected=expected)

    def test_healthy(self):
        _, measures = self.said(delivery(), CARD)
        self.assertEqual(measures["ficha"], {"bancos": ["piano", "uno"]})
        self.assertEqual(measures["creditos"], CREDIT)
        self.said(delivery(), sha256=SHA.upper())
        data = delivery()
        data["piezas"]["es"] = {"mezcla": {"sha256": SHA}, "fuentes": ["uno", "piano"], "composicion": "propia"}
        self.said(data)
        _, measures = self.said(delivery(("uno", "piano", "olas"), "obra"), CARD)
        self.assertEqual(measures["sin_cruzar"]["fuentes"], ["olas"])

    def test_sources_and_work(self):
        self.with_piece("fuentes", None, "fuentes: falta")
        self.with_piece("composicion", None, "composicion: falta")
        for value in ([], "uno", True, {}):
            self.with_piece("fuentes", value, "una lista con algún id")
        for value in ([1], [["uno"]], [{"a": 1}]):
            self.with_piece("fuentes", value, "no es un id")
        self.with_piece("fuentes", ["uno", "uno"], "«uno» está repetido")
        self.with_piece("fuentes", ["uno", "ace-step"], "«ace-step» no está en el catálogo")
        for value in ("uno", "nada", ["obra"], {"a": 1}, True):
            self.with_piece("composicion", value, "«propia» o una partitura")

    def test_shape(self):
        self.said([], expected="la entrega no es un objeto")
        for pieces in (None, [], {}):
            self.said({"piezas": pieces}, expected="piezas: falta")
        self.said({"piezas": {"es": 3}}, expected="piezas.es: no es un objeto")
        self.said(delivery(), piece="en", expected="no tiene la pieza «en»")
        data = delivery()
        data["piezas"]["en"] = {"fuentes": ["nada"], "composicion": "propia"}
        self.said(data, expected="piezas.en.fuentes")

    def test_hash(self):
        self.said(delivery(), sha256=OTHER, expected="ni la pieza ni su `mezcla` tienen la huella")
        self.said(delivery(), sha256=None, expected="no hay huella del audio")
        self.said(delivery(), CARD, sha256=None, expected="sin huella del audio no se puede cruzar")
        for value in (True, [SHA], {"a": SHA}):
            self.with_piece("sha256", value, "ni la pieza ni su `mezcla`")

    def test_credits(self):
        self.said(delivery(credit=None), expected="creditos: tiene que ser")
        self.said(delivery(credit=CREDIT + "."), expected="creditos: tiene que ser")
        self.said(delivery(("uno",)), expected="creditos: tiene que ser null")
        self.said(delivery(("uno",), credit=None))
        data = delivery()
        del data["creditos"]
        self.said(data, expected="creditos: falta")
        # El crédito es el de todas las piezas, aunque la que se mira no use el piano.
        data = delivery(("uno",))
        data["piezas"]["en"] = {"sha256": OTHER, "fuentes": ["piano"], "composicion": "propia"}
        self.said(data)

    def test_card(self):
        self.said(delivery(("uno",), credit=None), CARD, expected="usa el banco «piano» y piezas.es.fuentes no lo nombra")
        self.said(delivery(("uno", "piano", "dos")), CARD, expected="nombra el banco «dos» y la ficha no lo usa")
        self.said(delivery(), {"sha256": OTHER}, expected="el audio no está en la ficha")
        self.said(delivery(), {"muestras": ["uno/a.wav"]}, expected="el audio no está en la ficha")
        self.said(delivery(), [], expected="ficha: no es un objeto")
        self.said(delivery(), {**CARD, "mas": ["raro/y.wav"]}, expected="usa «raro/…», un banco que no está en el catálogo")
        deep = CARD
        for _ in range(5000):
            deep = {"a": deep}
        self.said(delivery(), deep, expected="demasiado anidada")

    def test_only_the_deepest_node(self):
        card = {"sha256": {"mezcla": SHA}, "candidatas": {"a": {"sha256": {"a.wav": SHA}, "muestras": ["uno/a.wav", "piano/b.flac"]},
                                                          "b": {"sha256": OTHER, "muestras": ["dos/a.wav"]}}}
        _, measures = self.said(delivery(), card)
        self.assertEqual(measures["ficha"], {"bancos": ["piano", "uno"]})
        # Lo que no es la ruta de un banco no estorba.
        self.said(delivery(), {**CARD, "nota": ["a / b", "https://x.org/a.wav", "/abs/a.wav", "obra/o.mid", "ambiente/olas.wav"]})


class Disk(Folder):
    def git(self, folder, *args):
        env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        return subprocess.run(["git", "-C", str(folder), "-c", "user.name=a", "-c", "user.email=a@b", "-c", "commit.gpgsign=false",
                               "-c", "core.hooksPath=/dev/null", *args], check=True, capture_output=True, text=True, env=env).stdout.strip()

    def setUp(self):
        super().setUp()
        self.base = self.folder / "base"
        self.bank = self.base / "muestreado/bancos/uno"
        self.write("base/muestreado/bancos/uno/LICENSE", "libre")
        self.git(self.bank, "init", "-q")
        self.git(self.bank, "add", ".")
        self.git(self.bank, "commit", "-q", "-m", "x")
        self.write("base/ambiente/olas.wav", "olas")
        entry = bank(commit=self.git(self.bank, "rev-parse", "HEAD"), licencia_sha256=hashlib.sha256(b"libre").hexdigest())
        wave = filed()
        wave["sha256"] = hashlib.sha256(b"olas").hexdigest()
        self.catalogue = {"fuentes": {"uno": entry, "olas": wave}}

    def said(self, expected, base=None):
        found = procedencia.disk_problems(self.catalogue, base or self.base)
        if expected is None:
            self.assertEqual(found, [])
        else:
            self.assertIn(expected, "\n".join(found))

    def test_healthy_also_through_a_link(self):
        self.said(None)
        link = self.folder / "enlace"
        link.symlink_to(self.base)
        self.said(None, link)

    def test_git_variables_of_a_hook_do_not_count(self):
        with mock.patch.dict(os.environ, {"GIT_DIR": str(self.folder / "otro")}):
            self.said(None)

    def test_missing(self):
        self.said("no existe la carpeta del audio", self.folder / "nada")
        (self.base / "ambiente/olas.wav").unlink()
        self.said("olas: falta el archivo")
        (self.base / "ambiente/olas.wav").symlink_to(self.folder / "nada")
        self.said("olas: falta el archivo")
        self.catalogue["fuentes"]["dos"] = bank()
        self.said("dos: falta el banco")

    def test_changed_file(self):
        self.write("base/ambiente/olas.wav", "otras")
        self.said("olas: cambia la huella: el archivo")

    def test_other_commit(self):
        self.catalogue["fuentes"]["uno"]["commit"] = COMMIT
        self.said("uno: está en el commit")

    def test_dirty_tree(self):
        self.write("base/muestreado/bancos/uno/nuevo.wav", "x")
        self.said("uno: tiene cambios sin commit")

    def test_other_licence(self):
        self.catalogue["fuentes"]["uno"]["licencia_sha256"] = SHA
        self.said("uno: cambia la huella: la licencia")

    def test_not_a_clone(self):
        (self.base / "muestreado/bancos/uno/.git").rename(self.folder / "fuera")
        self.said("no es un clon de git")

    def test_model(self):
        self.catalogue["fuentes"]["modelo"] = {**bank(), "tipo": "modelo"}
        self.said("modelo: no se sabe mirar en el disco un modelo")


class Orders(Folder):
    def run_main(self, *args, catalogue=CATALOGUE):
        with mock.patch.object(procedencia, "PATH", self.write("fuentes.json", catalogue)), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            code = procedencia.main([str(a) for a in args])
        return code, out.getvalue()

    def test_orders(self):
        self.assertEqual(self.run_main("catalogo"), (0, "vale  catalogo\n"))
        self.assertEqual(self.run_main("creditos", "piano"), (0, CREDIT + "\n"))
        for args, expected in ((("catalogo",), "no es JSON"), (("creditos", "uno"), "no es JSON")):
            code, out = self.run_main(*args, catalogue="{")
            self.assertEqual(code, 1)
            self.assertIn(expected, out)
        code, out = self.run_main("creditos", "nada")
        self.assertEqual((code, "«nada» no está en el catálogo" in out), (1, True))
        code, out = self.run_main("disco", "--base", self.folder / "nada")
        self.assertEqual((code, "no existe la carpeta" in out), (1, True))

    def test_delivery(self):
        path = self.write("e.json", delivery())
        code, out = self.run_main("entrega", path, "--ficha", self.write("c.json", CARD))
        self.assertEqual((code, "cruzadas con la ficha: es" in out), (0, True), out)
        for card, expected in (({"sha256": OTHER}, "ninguna pieza de la entrega está en la ficha"), ("{", "ficha: no es JSON"),
                               ('{"a": 1, "a": 2}', "«a» está repetido")):
            code, out = self.run_main("entrega", path, "--ficha", self.write("c.json", card))
            self.assertEqual(code, 1)
            self.assertIn(expected, out)
        for content, expected in (("[]", "entrega: no es un objeto"), ({"piezas": []}, "piezas: falta"),
                                  ({"piezas": {"es": {"fuentes": ["uno"], "composicion": "propia"}}, "creditos": None}, "no hay huella")):
            code, out = self.run_main("entrega", self.write("m.json", content))
            self.assertEqual(code, 1)
            self.assertIn(expected, out)
        code, out = self.run_main("entrega", "P-noexiste")
        self.assertEqual((code, "no se puede leer" in out), (1, True))


class Repository(unittest.TestCase):
    """El catálogo de verdad contra lo que dice el código, y las entregas del repo."""

    @classmethod
    def setUpClass(cls):
        cls.catalogue = procedencia.load()
        cls.sources = cls.catalogue["fuentes"]

    def of(self, kind):
        return {name: entry for name, entry in self.sources.items() if entry["tipo"] == kind}

    def test_banks(self):
        banks = self.of("banco")
        self.assertEqual(set(banks), set(sonido.BANKS))
        for name, said in sonido.BANKS.items():
            entry = banks[name]
            self.assertEqual((said["url"], said["commit"]), (entry["url"], entry["commit"]), name)
            self.assertTrue(said["nombre"].startswith(entry["nombre"]), name)
            licence = {"CC0 1.0": "CC0-1.0", "CC BY 3.0 (hay que acreditar)": "CC-BY-3.0"}[said["licencia"]]
            self.assertEqual(licence, entry["licencia"], name)

    def test_recordings(self):
        recordings = self.of("grabacion")
        self.assertEqual(set(recordings), set(marca.SOURCES))
        for name, said in marca.SOURCES.items():
            entry = recordings[name]
            self.assertEqual((f"ambiente/{said['archivo']}", said["sha256"], said["que"], said["autor"], said["url"]),
                             tuple(entry[key] for key in ("archivo", "sha256", "nombre", "autor", "url")), name)
            self.assertEqual((said["licencia"], entry["licencia"]), ("Public Domain Mark 1.0", "PDM-1.0"), name)

    def test_scores(self):
        works = [sonido.WORK, *arreglos.WORKS.values(), *voz.WORKS.values()]
        said = {(f"muestreado/{w['archivo']}", w["sha256"], w["autor"], w["url"]) for w in works if "archivo" in w}
        self.assertEqual(said, {tuple(e[key] for key in ("archivo", "sha256", "autor", "url")) for e in self.of("partitura").values()})

    def test_credit_of_the_piano(self):
        self.assertEqual(procedencia.credits(["salamander"], self.catalogue), arreglos.CREDIT)

    def test_deliveries(self):
        paths = sorted(encargo.FOLDER.glob("*.entrega.json"))
        self.assertEqual(len(paths), 4)
        for path in paths:
            data = procedencia.read_json(path, "entrega")
            self.assertEqual(procedencia.delivery_problems(data, self.catalogue)[0], [], path.name)
        data = procedencia.read_json(encargo.FOLDER / "P-rcq2hn.entrega.json", "entrega")
        data["piezas"]["es"]["fuentes"].remove("salamander")
        found = procedencia.delivery_problems(data, self.catalogue)[0]
        self.assertEqual(len(found), 1)
        self.assertIn("creditos: tiene que ser null", found[0])


if __name__ == "__main__":
    unittest.main()
