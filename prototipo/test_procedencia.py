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
import coro_tribu  # noqa: E402
import cuerno_tribu  # noqa: E402
import eco_grito  # noqa: E402
import efectos  # noqa: E402
import encargo  # noqa: E402
import gorhorn  # noqa: E402
import intro_agua  # noqa: E402
import marca  # noqa: E402
import procedencia  # noqa: E402
import sonido  # noqa: E402
import sonidos_tribu  # noqa: E402
import voz  # noqa: E402

SHA = "a" * 64
OTHER = "b" * 64
COMMIT = "c" * 40


def bank(licence="CC0-1.0", **extra):
    return {"tipo": "banco", "nombre": "Banco", "autor": "Alguien", "url": "https://ejemplo.org/b", "commit": COMMIT, "licencia": licence,
            "licencia_en": "https://ejemplo.org/l", "licencia_sha256": SHA, "comprobada": "2026-01-01", **extra}


def model(made="voz", **extra):
    return {**bank(), "tipo": "modelo", "para": made, "pesos": {"voz.gguf": SHA}, **extra}


def filed(kind="grabacion", archivo="ambiente/olas.wav", stamp=SHA):
    return {"tipo": kind, "nombre": "Olas", "autor": "Otro", "url": "https://ejemplo.org/o", "archivo": archivo, "sha256": stamp,
            "licencia": "PDM-1.0", "licencia_en": "https://ejemplo.org/l", "comprobada": "2026-01-01"}


CATALOGUE = {"esquema": "gvmg.fuentes/1", "fuentes": {
    "uno": bank(), "dos": bank(), "piano": bank("CC-BY-3.0", nombre="Piano", autor="Holm", cambios="ecualizado"),
    "olas": filed(), "obra": filed("partitura", "muestreado/obra/o.mid", OTHER)}}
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
        # Según la pila de la máquina, `json` se rinde antes o después de ver que está cortado: el límite se prueba provocándolo.
        with self.assertRaisesRegex(ValueError, "^catálogo: (el JSON está demasiado anidado|no es JSON)"):
            procedencia.load(self.write("f.json", "[" * 100000))
        with mock.patch.object(procedencia.json, "loads", side_effect=RecursionError):
            self.reason("{}", "demasiado anidado")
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

    def test_model_fields(self):
        def said(expected, **extra):
            found = procedencia.catalogue_problems({"esquema": "gvmg.fuentes/1", "fuentes": {"m": model(**extra)}})
            self.assertEqual([expected in line for line in found], [True] if expected else [], found)

        said(None)
        said(None, carpeta="models")
        said("fuentes.m.para: tiene que ser voz o musica", made="texto")
        for value in ({}, None, ["a.gguf"], "a.gguf"):
            said("fuentes.m.pesos: tiene que ser un objeto", pesos=value)
        for weight in ("../a.gguf", "..", "", " a", "a\nb"):
            said("fuentes.m.pesos: no vale como nombre de archivo", pesos={weight: SHA})
        said("fuentes.m.tipo: tiene que ser", tipo="disco", carpeta="models")
        for value in ("a" * 63, "A" * 64, None):
            said("fuentes.m.pesos.a.gguf: tiene que ser 64 cifras", pesos={"a.gguf": value})
        said("fuentes.m.carpeta: tiene que ser una ruta dentro", carpeta="../models")
        for key in ("para", "pesos"):
            entry = model()
            del entry[key]
            found = procedencia.catalogue_problems({"esquema": "gvmg.fuentes/1", "fuentes": {"m": entry}})
            self.assertEqual(found, [f"fuentes.m.{key}: falta"])
            self.changed("uno", key, model()[key], f"fuentes.uno.{key}: no es un campo")
        self.changed("uno", "carpeta", "models", "fuentes.uno.carpeta: no es un campo")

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
        card = {**CARD, "fondo": {"olas": {"sha256": SHA}}, "fuente": {"sha256": OTHER}}
        _, measures = self.said(delivery(("uno", "piano", "olas"), "obra"), card)
        self.assertEqual((measures["sin_cruzar"]["fuentes"], measures["cruzado"]), ([], list(procedencia.CROSSED)))
        self.assertIn("la voz de la narración", measures["sin_cruzar"]["motivo"])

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


class Card(unittest.TestCase):
    """Lo que la ficha enumera, con las formas de las fichas de verdad."""

    def said(self, card, sources=("uno",), work="propia", expected=(), catalogue=CATALOGUE, sha256=SHA):
        data = delivery(sources, work, procedencia.credits([n for n in [*sources, work] if n in catalogue["fuentes"]], catalogue))
        found, measures = procedencia.source_problems(data, "es", sha256, catalogue, card)
        self.assertEqual(len(found), len(expected), found)
        for line, part in zip(found, expected):
            self.assertIn(part, line)
        return measures

    card = {"sha256": SHA, "muestras": ["uno/a.wav"]}

    def test_banks_of_the_nearest_ancestor(self):
        # `relevo.py`: la huella en `muestras.X.repartos.N` y las rutas en `muestras.X.muestras_de_banco`.
        card = {"dudosas": ["dos/a.wav"], "muestras": {"X": {"muestras_de_banco": {"arpa": ["uno/a.wav"]}, "repartos": {"4": {"sha256": SHA}}},
                                                     "Y": {"muestras_de_banco": {"arpa": ["piano/a.wav"]}}}}
        self.assertEqual(self.said(card)["ficha"], {"bancos": ["uno"]})
        self.said(card, ("olas",), expected=["usa el banco «uno»", "nombra la grabación «olas»"])

    def test_the_hit_shared_by_every_candidate(self):
        # `bases.py`: la campana, en `golpe`, en la raíz (recorte de la ficha de `base-A-piano-2`).
        card = {"golpe": ["dos/Idiophones/Struck Idiophones/Tubular Bells 1/chimes_D3_pp_rr3.wav"], "muestras": {
            "A-4": {"sha256": SHA, "muestras_de_banco": {"contrabajo pizz.": ["uno/Strings/Solo Contrabass/Pizz/BKCtbss_Pizz_A1_v1_rr1.wav"]}},
            "A-5": {"sha256": OTHER, "muestras_de_banco": {"piano": ["piano/Samples/A1v10.flac"]}}}}
        self.assertEqual(self.said(card, ("uno", "dos"))["ficha"], {"bancos": ["dos", "uno"]})
        self.said(card, expected=["usa el banco «dos»"])
        self.said({"golpe": ["dos/a.wav"], "a": self.card}, ("uno", "dos"))
        del card["muestras"]["A-4"]["muestras_de_banco"]
        self.said(card, ("dos",), expected=["no dice qué muestras usa la pieza"])

    def test_the_banks_of_another_candidate_do_not_count(self):
        other = {"sha256": OTHER, "muestras": ["piano/a.flac"]}
        for card in ({"a": {"sha256": SHA}, "b": other}, {"piezas": [{"sha256": SHA}, other]}):
            self.said(card, expected=["no dice qué muestras usa la pieza"])
        self.said({"a": {"sha256": SHA}, "b": other, "muestras": ["uno/a.wav"]})
        # La misma pieza en dos sitios no es otra candidata.
        self.said({"entregada": {"sha256": SHA}, "piezas": {"a": {"sha256": {"wav": SHA.upper()}, "muestras": ["uno/a.wav"]}, "b": other}})

    def test_no_samples(self):
        self.said({"sha256": SHA, "nota": "a / b"}, expected=["no dice qué muestras usa la pieza"])

    def test_recordings(self):
        card = {"fondo": {"olas": {"archivo": "olas.wav", "sha256": SHA}}, "piezas": {"a": self.card}}
        self.said(card, ("uno", "olas"))
        self.said(card, expected=["usa la grabación «olas» y piezas.es.fuentes no la nombra"])
        self.said(self.card, ("uno", "olas"), expected=["nombra la grabación «olas» y la ficha no la usa"])
        for stamp in (OTHER, 3):
            self.said({**self.card, "fondo": {"x": {"sha256": stamp}}}, expected=["la grabación de `fondo` con huella"])
        # El de un hermano no cuenta.
        self.said({"a": self.card, "b": {"fondo": {"x": {"sha256": "d" * 64}}, "sha256": OTHER}})

    def test_score(self):
        card = {**self.card, "fuente": {"obra": "x", "sha256": OTHER}}
        self.said(card, work="obra")
        self.said(card, expected=["nace de la partitura «obra» y piezas.es.composicion dice «propia»"])
        self.said(self.card, work="obra", expected=["no trae esa partitura"])
        self.said({**self.card, "fuente": {"sha256": "d" * 64}}, expected=["la partitura de `fuente` u `obra` con huella"])
        # `sonido.py` la escribe en `obra`, en la raíz; otras fichas llevan ahí solo su nombre.
        work = {"obra": {"obra": "x", "autor": "y", "sha256": OTHER.upper(), "extracto": "z"}, "extractos": {"a": self.card}}
        self.said(work, work="obra")
        self.said(work, expected=["nace de la partitura «obra»"])
        self.said({**self.card, "obra": "propia"})
        self.said({**self.card, "partes": [{"fuente": {"sha256": OTHER}}]}, work="obra")
        two = copy.deepcopy(CATALOGUE)
        two["fuentes"]["otra"] = filed("partitura", "muestreado/obra/p.mid", "d" * 64)
        self.said(card, work="otra", expected=["nace de la partitura «obra»", "no trae esa partitura"], catalogue=two)

    def test_shouts(self):
        card = {**self.card, "gritos": {"licencia": "sin comprobar", "sha256": {"orco-1": OTHER}}}
        self.said(card, expected=["la licencia del modelo de voz está sin comprobar"])
        self.said({"muestras": {"a": self.card}, "gritos": ["orco"]}, expected=["no nombra ningún modelo de voz"])
        catalogue = copy.deepcopy(CATALOGUE)
        catalogue["fuentes"].update(voz=model(), canta=model("musica"))
        self.said(card, ("uno", "canta"), expected=["no nombra ningún modelo de voz"], catalogue=catalogue)
        measures = self.said(card, ("uno", "voz"), catalogue=catalogue)
        self.assertEqual(measures["sin_cruzar"]["fuentes"], ["voz"])

    def test_odd_types(self):
        for value in (None, True, False, "olas.wav", [], ["x"], {}, 3):
            with self.subTest(value=value):
                self.said({**self.card, "fondo": value})
                self.said({**self.card, "fuente": value})
                self.said({**self.card, "gritos": value}, expected=["`gritos`"] if value else [])
        for key in ("fondo", "fuente"):
            for stamp in (None, ["x"], {"a": SHA}):
                self.said({**self.card, key: {"sha256": stamp}}, expected=[f"de `{key}`"])

    def test_paths(self):
        for path in ("/home/x/muestreado/bancos/piano/S/a.flac", "~/x/bancos/piano/a.flac", "C:\\x\\bancos\\piano\\a.flac", "bancos/piano/a.flac",
                     "piano\\a.flac"):
            with self.subTest(path=path):
                self.said({**self.card, "m": path}, expected=["usa el banco «piano»"])
        for path in ("/x/bancos/raro/a.flac", "/x/bancos/raro/mapa.xyz"):          # dentro de `bancos/`, cualquier archivo
            self.said({**self.card, "m": path}, expected=["usa «raro/…»"])
        for name in ("a.wav", "a.flac", "a.aif", "a.aiff", "a.ogg", "a.mp3", "a.m4a", "a.sf2", "a.sfz", "a.WAV (2 veces)"):
            with self.subTest(name=name):
                self.said({**self.card, "m": f"raro/{name}"}, expected=["usa «raro/…»"])
        # Ni una ruta de usuario, ni una absoluta, ni una dirección, ni la salida de otra cosa.
        self.said({**self.card, "m": ["~/salida/a.wav", "/x/a.wav", "https://x.org/bancos/raro/a.wav", "obra/a.wavx"]})

    def test_card_hash_in_capitals(self):
        self.said({**self.card, "sha256": SHA.upper()})

    def test_credit_of_the_score(self):
        data = copy.deepcopy(CATALOGUE)
        data["fuentes"]["obra"].update(licencia="CC-BY-4.0", cambios="arreglada")
        line = "Olas, Otro, CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/), modificado: arreglada"
        said = delivery(("uno",), "obra", line)
        self.assertEqual(procedencia.source_problems(said, "es", SHA, data)[0], [])
        said["creditos"] = None
        self.assertIn("creditos: tiene que ser", procedencia.source_problems(said, "es", SHA, data)[0][0])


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

    @unittest.skipIf(os.name != "posix" or os.geteuid() == 0, "sin permisos de lectura que quitar")
    def test_unreadable_file(self):
        path = self.base / "ambiente/olas.wav"
        path.chmod(0)
        self.addCleanup(path.chmod, 0o600)
        self.said("olas: no se puede leer el archivo: [Errno 13]")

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

    def test_status_fails(self):
        real = procedencia.git
        with mock.patch.object(procedencia, "git", lambda folder, *args: None if args[0] == "status" else real(folder, *args)):
            self.said("uno: no se le puede preguntar a git si tiene cambios")

    def test_not_a_clone(self):
        (self.base / "muestreado/bancos/uno/.git").rename(self.folder / "fuera")
        self.said("no es un clon de git")

    def test_model(self):
        self.write("base/models/voz.gguf", "pesos")
        good = {"voz.gguf": hashlib.sha256(b"pesos").hexdigest()}
        self.catalogue["fuentes"]["modelo"] = model(carpeta="models", pesos=good)
        self.said(None)
        self.catalogue["fuentes"]["modelo"] = model(carpeta="models")
        self.said("modelo: cambia la huella: el peso")
        self.catalogue["fuentes"]["modelo"] = model(carpeta="models", pesos={**good, "otro.gguf": SHA})
        self.said("modelo: falta el peso")

    def test_model_of_another_repo(self):
        self.catalogue["fuentes"]["modelo"] = model()
        self.said(None)
        self.assertEqual(procedencia.elsewhere(self.catalogue), ["modelo"])

    def test_program(self):
        self.catalogue["fuentes"]["programa"] = {**bank(), "tipo": "programa"}
        self.said("programa: no se sabe mirar en el disco un programa")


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
        self.assertEqual(self.run_main("disco", "--base", self.folder, catalogue={"esquema": "gvmg.fuentes/1", "fuentes": {"m": model()}}),
                         (0, f"vale  disco {self.folder}\n  sin mirar, los pesos los tiene otro repo: m\n"))

    def test_delivery(self):
        path = self.write("e.json", delivery())
        code, out = self.run_main("entrega", path, "--ficha", self.write("c.json", CARD))
        self.assertEqual((code, "cruzadas con la ficha: es" in out), (0, True), out)
        for card, expected in (({"sha256": OTHER}, "ninguna pieza de la entrega está en ella"), ("{", "c.json: no es JSON"),
                               ('{"a": 1, "a": 2}', "«a» está repetido")):
            code, out = self.run_main("entrega", path, "--ficha", self.write("c.json", card))
            self.assertEqual(code, 1)
            self.assertIn(expected, out)
        for content, expected in (("[]", "entrega: no es un objeto"), ({"piezas": []}, "piezas: falta"),
                                  ({"piezas": {"es": {"fuentes": ["uno"], "composicion": "propia"}}, "creditos": None}, "no hay huella")):
            code, out = self.run_main("entrega", self.write("m.json", content))
            self.assertEqual(code, 1)
            self.assertIn(expected, out)
        two = delivery()
        two["piezas"]["en"] = {"sha256": OTHER, "fuentes": ["uno", "piano"], "composicion": "propia"}
        path = self.write("dos.json", two)
        first, second = self.write("c.json", CARD), self.write("d.json", {**CARD, "sha256": OTHER})
        code, out = self.run_main("entrega", path, "--ficha", first)
        self.assertEqual((code, "la pieza «en» no está en ninguna de las fichas dadas" in out), (1, True), out)
        code, out = self.run_main("entrega", path, "--ficha", first, "--ficha", second)
        self.assertEqual((code, "cruzadas con la ficha: es, en" in out, "sin cruzar: la voz" in out), (0, True, True), out)
        code, out = self.run_main("entrega", self.write("e.json", delivery()), "--ficha", first, "--ficha", second)
        self.assertEqual((code, "d.json: ninguna pieza de la entrega está en ella" in out), (1, True), out)
        # Con la huella de la pieza y la de su mezcla en la misma ficha, se cruzan las dos.
        both = delivery()
        both["piezas"]["es"].update(mezcla={"sha256": OTHER}, fuentes=["uno"])
        card = self.write("f.json", {"a": {"sha256": SHA, "muestras": ["uno/a.wav"]}, "b": {"sha256": OTHER, "muestras": ["uno/a.wav", "piano/a.flac"]}})
        code, out = self.run_main("entrega", self.write("g.json", both), "--ficha", card)
        self.assertEqual((code, "usa el banco «piano»" in out), (1, True), out)
        for value in ("", "x", "PENDIENTE", None, 3, SHA + "\n"):
            for piece in ({"sha256": value}, {"sha256": SHA, "mezcla": {"sha256": value}}):
                with self.subTest(piece=piece):
                    bad = delivery()
                    del bad["piezas"]["es"]["sha256"]
                    bad["piezas"]["es"].update(piece)
                    code, out = self.run_main("entrega", self.write("h.json", bad))
                    self.assertEqual((code, "sha256: tiene que ser 64 cifras" in out), (1, True), out)
        for piece, expected in (({"mezcla": "x"}, "mezcla: no es un objeto"), ({}, "no hay huella ni en la pieza ni en su `mezcla`")):
            bad = delivery()
            del bad["piezas"]["es"]["sha256"]
            bad["piezas"]["es"].update(piece)
            code, out = self.run_main("entrega", self.write("h.json", bad))
            self.assertEqual((code, expected in out), (1, True), out)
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
        used = {part[0] for recipe in efectos.EFFECTS.values() for part in recipe["partes"]}
        gorhorn_used = {source for source, *_ in gorhorn.cuts().values()}
        water_used = set(intro_agua.sources_of("agua"))
        tribe_used = {sonidos_tribu.BREATH, sonidos_tribu.STEPS, sonidos_tribu.JAW, cuerno_tribu.HORN, eco_grito.SOURCE}
        choir_used = set(coro_tribu.TAKES)
        self.assertEqual(set(recordings), set(marca.SOURCES) | used | gorhorn_used | water_used | tribe_used | choir_used)
        for name in choir_used:
            self.assertIn(recordings[name]["licencia"], ("CC0-1.0", "CC-BY-4.0"), name)
            self.assertEqual(recordings[name]["archivo"].split("/")[0], "efectos", name)
        for name in gorhorn_used | tribe_used:
            self.assertEqual(recordings[name]["licencia"], "CC0-1.0", name)
            self.assertIn(recordings[name]["archivo"].split("/")[0], ("ambiente", "efectos"), name)
        for name in used:
            self.assertEqual((recordings[name]["licencia"], recordings[name]["archivo"].split("/")[0]), ("CC0-1.0", "efectos"), name)
        for name, said in marca.SOURCES.items():
            entry = recordings[name]
            self.assertEqual((f"ambiente/{said['archivo']}", said["sha256"], said["que"], said["autor"], said["url"]),
                             tuple(entry[key] for key in ("archivo", "sha256", "nombre", "autor", "url")), name)
            self.assertEqual((said["licencia"], entry["licencia"]), ("Public Domain Mark 1.0", "PDM-1.0"), name)

    def test_models(self):
        models = self.of("modelo")
        self.assertEqual({name: entry["para"] for name, entry in models.items()}, {"ace-step": "musica", "qwen3-tts": "voz"})
        said = dict(reversed(line.split()) for line in (HERE.parent / "motor/SHA256SUMS").read_text().splitlines() if line.strip())
        self.assertEqual(models["ace-step"]["pesos"], said)
        self.assertEqual(procedencia.elsewhere(self.catalogue), ["qwen3-tts"])

    def test_scores(self):
        works = [sonido.WORK, *arreglos.WORKS.values(), *voz.WORKS.values()]
        said = {(f"muestreado/{w['archivo']}", w["sha256"], w["autor"], w["url"]) for w in works if "archivo" in w}
        self.assertEqual(said, {tuple(e[key] for key in ("archivo", "sha256", "autor", "url")) for e in self.of("partitura").values()})

    def test_credit_of_the_piano(self):
        self.assertEqual(procedencia.credits(["salamander"], self.catalogue), arreglos.CREDIT)

    def test_deliveries(self):
        paths = sorted(encargo.FOLDER.glob("*.entrega.json"))
        self.assertTrue(paths)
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
