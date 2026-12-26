"""Lo que cambia de una familia a otra: sus umbrales propios y el timbre de lo que la persona le ha aprobado (GVMG-10).

Los datos están en `familias.json`; aquí, los umbrales comunes y la lectura y validación del archivo. El porqué, en `docs/tasks/GVMG-10.md`.
"""
import json
import re
from pathlib import Path

import encargo

PATH = Path(__file__).resolve().parent / "familias.json"
# Las bandas del timbre, en Hz; la última no tiene techo.
BANDS = ((40, 150), (150, 300), (300, 600), (600, 1200), (1200, 2400), (2400, 4800), (4800, 9600), (9600, None))
# Lo único que una familia puede cambiar: lo que depende del tipo de música.
COMUNES = {
    "hueco_s": 0.5,     # desde cuánto dura un hueco
    "hueco_db": 36,     # cuánto por debajo del volumen deja de oírse algo
    "ataque_db": 9,     # cuánto sube un ataque
    "leve_db": 5,       # cuánto sube uno leve, para `cambio`
    "cambio_db": 3,     # cuánto cambia el nivel, para `cambio`
    "sigue_db": 1.5,    # cuánto puede moverse el nivel en `sigue`
}
APPROVED = ("pieza", "sha256", "fuente", "timbre")
SHA256 = re.compile(r"[0-9a-f]{64}")


def approved(check, at, entry):
    if not check.fields(at, entry, APPROVED):
        return
    if "pieza" in entry and not encargo.text(entry["pieza"]):
        check.fail(f"{at}.pieza", f"tiene que ser el nombre de la pieza y es {entry['pieza']!r}")
    stamp = entry.get("sha256", encargo.MISSING)
    if stamp is not encargo.MISSING and not (isinstance(stamp, str) and SHA256.fullmatch(stamp)):
        check.fail(f"{at}.sha256", f"tiene que ser un sha256, 64 cifras hexadecimales en minúscula, y es {stamp!r}")
    source = entry.get("fuente", encargo.MISSING)
    if source is not encargo.MISSING and not (isinstance(source, str) and encargo.SOURCE.fullmatch(source)):
        check.fail(f"{at}.fuente", f"tiene que ser la decisión de la persona, Q-n o D-n, y es {source!r}")
    timbre = entry.get("timbre", encargo.MISSING)
    if timbre is encargo.MISSING:
        return
    if not isinstance(timbre, list) or len(timbre) != len(BANDS):
        check.fail(f"{at}.timbre", f"tiene que ser una lista con un nivel por cada una de las {len(BANDS)} bandas y es {encargo.short(timbre)}")
    elif not all(encargo.number(level) for level in timbre):
        check.fail(f"{at}.timbre", f"tiene que llevar solo números finitos y es {encargo.short(timbre)}")


def problems(data):
    """Los fallos de `familias.json` ya leído, cada uno con su sitio; vacía si vale."""
    check = encargo.Checker()
    if not isinstance(data, dict):
        check.fail("familias", "no es un objeto")
        return check.found
    for name, family in data.items():
        if name not in encargo.FAMILIES:
            check.fail(name, "no es una familia del roadmap")
        if not check.fields(name, family, (), ("umbrales", "aprobadas")):
            continue
        listed = family.get("aprobadas", [])
        if not isinstance(listed, list):
            check.fail(f"{name}.aprobadas", "no es una lista")
            listed = []
        for index, entry in enumerate(listed):
            approved(check, f"{name}.aprobadas[{index}]", entry)
        own = family.get("umbrales", {})
        if not isinstance(own, dict):
            check.fail(f"{name}.umbrales", "no es un objeto")
            continue
        if own and not listed:
            check.fail(f"{name}.umbrales", "la familia no tiene `aprobadas`: un umbral propio se mide en una pieza aprobada")
        for key, threshold in own.items():
            at = f"{name}.umbrales.{key}"
            if key not in COMUNES:
                check.fail(at, f"no es un umbral que una familia pueda cambiar; son {', '.join(COMUNES)}")
            elif check.fields(at, threshold, ("valor", "fuente")):
                check.take_number(at, threshold, "valor", lambda v: v > 0, "un número finito mayor que 0")
                if "fuente" in threshold and not encargo.text(threshold["fuente"]):
                    check.fail(f"{at}.fuente", f"tiene que decir en qué pieza aprobada se midió y es {threshold['fuente']!r}")
    return check.found


def load(path=None):
    """Los datos de `familias.json`. ValueError, con todos los fallos, si no vale."""
    path = Path(path or PATH)
    try:
        data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=encargo.without_repeats)
        found = problems(data)
    except (OSError, UnicodeDecodeError) as error:
        raise ValueError(f"no se puede leer: {error}") from None
    except json.JSONDecodeError as error:
        raise ValueError(f"no es JSON: {error}") from None
    except RecursionError:
        raise ValueError("el JSON está demasiado anidado para leerlo") from None
    if found:
        raise ValueError("\n".join(found))
    return data


def limits(family, data=None):
    """Los umbrales de una familia: los comunes con los suyos encima."""
    data = load() if data is None else data
    return {**COMUNES, **{key: own["valor"] for key, own in data.get(family, {}).get("umbrales", {}).items()}}


def calibrated(family, data=None):
    """¿Tiene la familia alguna pieza aprobada?"""
    data = load() if data is None else data
    return bool(data.get(family, {}).get("aprobadas"))
