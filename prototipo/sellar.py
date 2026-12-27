#!/usr/bin/env python3
"""El sello de la Entrega (GVMG-33): pasa el comprobador al `archivo` de una pieza y, solo si sale «vale», lo apunta en la `entrega.json`.

  python3 sellar.py <P-id> <pieza> [opciones del comprobador]

El sello, `comprobado`, lleva la huella del audio y la del archivo del Encargo: si cambia cualquiera, hay que sellar otra vez. El audio no está
en git, así que el CI no repite la comprobación: `test_sellar.py` exige el sello. Se entrega (`gvsd deliver`) con la `entrega.json` sellada subida.
"""
import json
import os
import sys
from pathlib import Path

import comprobador
import encargo
import procedencia

# Las Entregas de antes del sello. Esta lista no crece.
OLD = frozenset({"P-afnkdj", "P-ghffwg", "P-h7jkhy", "P-rcq2hn"})


def seal_problems(folder):
    """Lo que le falta de sello a cada Entrega de la carpeta, menos a las de antes."""
    found = []
    for path in sorted(Path(folder).glob(f"*{procedencia.DELIVERY}")):
        name = path.name.removesuffix(procedencia.DELIVERY)
        if name in OLD:
            continue
        try:
            pieces = procedencia.read_json(path, "entrega").get("piezas")
            brief = Path(folder) / f"{name}{encargo.SUFFIX}"
            asked = procedencia.read_json(brief, "encargo").get("piezas")
            order = comprobador.sha256_of(brief)
        except (ValueError, OSError) as error:
            found.append(f"{name}: {error}")
            continue
        if not isinstance(pieces, dict) or not pieces:
            found.append(f"{name}: no tiene piezas")
            continue
        for title, piece in pieces.items():
            if not isinstance(asked, dict) or title not in asked:
                found.append(f"{name} {title}: no está en el Encargo")
                continue
            if not isinstance(piece, dict):
                found.append(f"{name} {title}: no es un objeto")
                continue
            seal = piece.get("comprobado")
            if not isinstance(seal, dict):
                found.append(f"{name} {title}: sin sello")
                continue
            if not isinstance(piece.get("sha256"), str) or seal.get("sha256") != piece["sha256"]:
                found.append(f"{name} {title}: el sello es de otro audio")
            if seal.get("encargo_sha256") != order:
                found.append(f"{name} {title}: el Encargo ha cambiado desde que se selló")
    return found


def refuse(name, why):
    encargo.say(f"FALLA {name}: {why}; no se ha sellado")
    return 1


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) < 2 or argv[0].startswith("-") or argv[1].startswith("-"):
        encargo.say(__doc__)
        return 2
    name, title, *options = argv
    path = procedencia.delivery_path(name)
    try:
        before = path.read_bytes() if path.is_file() else None      # para no pisar lo que se guarde mientras se comprueba
        delivery = procedencia.read_json(path, "entrega")
    except (ValueError, OSError) as error:
        return refuse(name, error)
    pieces = delivery.get("piezas")
    piece = pieces.get(title) if isinstance(pieces, dict) else None
    if not isinstance(pieces, dict) or title not in pieces:
        return refuse(name, f"la entrega no tiene la pieza «{title}»")
    if not isinstance(piece, dict):
        return refuse(name, f"la pieza «{title}» no es un objeto")
    if not encargo.text(piece.get("archivo")):
        return refuse(name, f"la pieza «{title}» no lleva `archivo`")
    audio = Path(piece["archivo"]).expanduser()
    try:                                  # antes de comprobar: si cambia mientras tanto, el sello no casa
        order = comprobador.sha256_of(comprobador.brief(name))
    except OSError:
        order = None                      # el comprobador dice qué le pasa
    # `--entrega` va al final: manda sobre lo que venga en las opciones.
    if comprobador.main([name, title, str(audio), *options, "--entrega", str(path)]) or order is None:
        return refuse(name, "la comprobación no vale")
    sha256 = comprobador.sha256_of(audio)
    if piece.get("sha256") != sha256:     # al comprobador le basta con la de la `mezcla`
        return refuse(name, f"el `sha256` de la pieza no es el de su `archivo`, que es {sha256}")
    piece["comprobado"] = {"sha256": sha256, "encargo_sha256": order}
    draft = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    draft.write_text(json.dumps(delivery, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if not path.is_file() or path.read_bytes() != before:
        draft.unlink()
        return refuse(name, "la entrega ha cambiado mientras se comprobaba: vuelve a sellar")
    os.replace(draft, path)
    encargo.say(f"sellada {name} {title}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
