"""Pruebas del sello de la Entrega (sellar.py), con el comprobador de verdad y audio sintético."""
import contextlib
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import encargo  # noqa: E402
import sellar  # noqa: E402
import test_comprobador as helpers  # noqa: E402

ID = "P-prueba1"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Sealing(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        for patch in (mock.patch.object(helpers, "FOLDER", folder), mock.patch.object(encargo, "FOLDER", self.folder),
                      mock.patch.dict(os.environ, {"HOME": folder.name})):
            patch.start()
            self.addCleanup(patch.stop)
        self.audio = helpers.write("pieza.wav", helpers.samples(2, [helpers.tone(0, 2, 440, 0.1)]))
        self.order = self.folder / f"{ID}.encargo.json"
        self.delivery = self.folder / f"{ID}.entrega.json"
        self.write_order()
        self.write_delivery()

    def write_order(self, **changes):
        data = {"esquema": encargo.SCHEMA, "id": ID, "piezas": {"una": helpers.bare(segundos=2, **changes)}}
        self.order.write_text(json.dumps(data), encoding="utf-8")

    def write_delivery(self, **changes):
        piece = {"fuentes": ["vsco2"], "composicion": "propia", "archivo": "~/pieza.wav", "sha256": sha(self.audio), **changes}
        piece = {key: value for key, value in piece.items() if value is not None}
        self.delivery.write_text(json.dumps({"creditos": None, "piezas": {"una": piece}}), encoding="utf-8")

    def seal(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = sellar.main(list(args) or [ID, "una"])
        return code, out.getvalue()

    def refuses(self, expected, *args):
        before = self.delivery.read_bytes()
        code, said = self.seal(*args)
        self.assertEqual(code, 1, said)
        self.assertIn(expected, said)
        self.assertEqual(self.delivery.read_bytes(), before)

    def piece(self):
        return json.loads(self.delivery.read_text(encoding="utf-8"))["piezas"]["una"]

    def test_good_piece_is_sealed(self):
        code, said = self.seal()
        self.assertEqual(code, 0, said)
        self.assertEqual(self.piece()["comprobado"], {"sha256": sha(self.audio), "encargo_sha256": sha(self.order)})
        self.assertEqual(self.piece()["archivo"], "~/pieza.wav")
        self.assertEqual(sellar.seal_problems(self.folder), [])

    def test_failed_verdict_leaves_the_file_alone(self):
        self.write_order(volumen={"lufs": None, "pico_dbtp": -40})
        self.refuses("pico: ")

    def test_checker_options_pass_through(self):
        self.refuses("huella del audio: ", ID, "una", "--huella-audio", "0" * 64)

    def test_unknown_delivery_and_piece(self):
        self.refuses("entrega: no se puede leer", "P-otra", "una")
        self.refuses("no tiene la pieza «dos»", ID, "dos")

    def test_missing_audio(self):
        self.audio.unlink()
        self.delivery.write_text(json.dumps({"creditos": None, "piezas": {"una": {"archivo": "~/pieza.wav", "sha256": "0" * 64,
                                                                                   "fuentes": ["vsco2"], "composicion": "propia"}}}))
        self.refuses("no existe el archivo")

    def test_piece_without_archivo(self):
        self.write_delivery(archivo=None)
        self.refuses("no lleva `archivo`")

    def test_piece_stamp_of_another_audio(self):
        self.write_delivery(sha256="0" * 64)
        self.refuses("tienen la huella del audio")

    def test_piece_stamp_that_only_the_mix_matches(self):
        """El comprobador se conforma con la `mezcla`; el sello, no: es el de la pieza."""
        for stamp in ("0" * 64, None):
            self.write_delivery(sha256=stamp, mezcla={"sha256": sha(self.audio)})
            self.refuses("el `sha256` de la pieza no es el de su `archivo`")

    def test_delivery_edited_during_the_check_is_kept(self):
        real = sellar.comprobador.main

        def check_and_edit(argv):
            code = real(argv)
            self.write_delivery(nota="otra edición")
            return code

        with mock.patch.object(sellar.comprobador, "main", check_and_edit):
            code, said = self.seal()
        self.assertEqual(code, 1, said)
        self.assertIn("la entrega ha cambiado mientras se comprobaba", said)
        self.assertEqual(self.piece()["nota"], "otra edición")
        self.assertNotIn("comprobado", self.piece())
        self.assertEqual(list(self.folder.glob("*.tmp")), [])

    def test_the_delivery_given_in_the_options_is_ignored(self):
        code, said = self.seal(ID, "una", "--entrega", str(self.folder / "no.json"))
        self.assertEqual(code, 0, said)
        self.assertIn(f"sellada {ID} una", said)

    def test_missing_order(self):
        self.order.unlink()
        self.refuses("el Encargo no vale")
        self.assertIn(f"{ID}: encargo: no se puede leer", "\n".join(sellar.seal_problems(self.folder)))

    def test_unreadable_delivery(self):
        self.delivery.write_text("{")
        self.assertIn(f"{ID}: entrega: no es JSON", "\n".join(sellar.seal_problems(self.folder)))

    def test_piece_that_is_not_an_object(self):
        self.delivery.write_text(json.dumps({"piezas": {"una": 3}}))
        self.refuses("la pieza «una» no es un objeto")
        self.assertEqual(sellar.seal_problems(self.folder), [f"{ID} una: no es un objeto"])

    def test_invented_piece(self):
        self.assertEqual(self.seal()[0], 0)
        self.delivery.write_text(json.dumps({"piezas": {"una": self.piece(), "otra": self.piece()}}))
        self.assertEqual(sellar.seal_problems(self.folder), [f"{ID} otra: no está en el Encargo"])

    def test_changes_after_sealing(self):
        self.assertEqual(self.seal()[0], 0)
        self.write_order(margen_s=0.5)
        self.assertEqual(sellar.seal_problems(self.folder), [f"{ID} una: el Encargo ha cambiado desde que se selló"])
        self.write_order()
        piece = self.piece()
        piece["sha256"] = "0" * 64
        self.delivery.write_text(json.dumps({"piezas": {"una": piece}}))
        self.assertEqual(sellar.seal_problems(self.folder), [f"{ID} una: el sello es de otro audio"])

    def test_unsealed_delivery(self):
        self.assertEqual(sellar.seal_problems(self.folder), [f"{ID} una: sin sello"])
        self.delivery.write_text(json.dumps({"piezas": {}}))
        self.assertEqual(sellar.seal_problems(self.folder), [f"{ID}: no tiene piezas"])

    def test_only_the_old_audio_is_exempt(self):
        """Una pieza de antes del sello que cambia de audio se sella, y sus hermanas también."""
        old, new = "a" * 64, "b" * 64
        with mock.patch.object(sellar, "OLD", {ID: {"una": old}}):
            for piece in ({"mezcla": {"sha256": old}}, {"sha256": old}, {"sha256": old, "mezcla": {"sha256": old}}):
                self.delivery.write_text(json.dumps({"piezas": {"una": piece}}))
                self.assertEqual(sellar.seal_problems(self.folder), [], piece)
            for piece in ({"mezcla": {"sha256": new}}, {"sha256": new, "mezcla": {"sha256": old}}, {}):
                self.delivery.write_text(json.dumps({"piezas": {"una": piece}}))
                self.assertEqual(sellar.seal_problems(self.folder), [f"{ID} una: sin sello"], piece)


class Repository(unittest.TestCase):
    def test_old_deliveries_are_exactly_these(self):
        self.assertEqual({name: set(pieces) for name, pieces in sellar.OLD.items()},
                         {"P-afnkdj": {"entrada-1"}, "P-ghffwg": {"pieza-1"}, "P-h7jkhy": {"es", "en"}, "P-rcq2hn": {"es"}})
        for name, pieces in sellar.OLD.items():
            delivery = json.loads((encargo.FOLDER / f"{name}.entrega.json").read_text(encoding="utf-8"))
            for title in pieces:
                self.assertTrue(sellar.is_old(name, title, delivery["piezas"][title]), f"{name} {title}")

    def test_every_delivery_is_sealed(self):
        self.assertEqual(sellar.seal_problems(encargo.FOLDER), [])


if __name__ == "__main__":
    unittest.main()
