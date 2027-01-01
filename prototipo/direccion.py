#!/usr/bin/env python3
"""Puerta de la Dirección musical, registro de Escuchas y avisos sobre las notas (GVMG-5, Q-10).

  python3 direccion.py puerta <archivo del encargo> --id <id> --segundos <n> [--tipo muestra]
  python3 direccion.py escucha --encargo <id> (--muestra <id> | --pieza <nombre>) --veredicto <v>
                               (--palabras "…" | --resumen "…") --ambito "…" [--fuente "…"]
                               [--causa-medida "<qué falló>" <módulo.función>]… [--causa-sin-medir "<qué falló>" "<por qué no se mide>"]…
  python3 direccion.py elegir <hoja.direccion.json> --muestra <id> --palabras "…" --ambito "…"
  python3 direccion.py consultar [--encargo <id>] [--veredicto <v>] [--texto <t>]
  python3 direccion.py avisos <ficha.json> --plan <plan.json>

Se obliga el proceso, no el gusto: aquí no se mira ni se lista ningún género, instrumento, tempo, armonía ni medio. La elección es de la
persona: solo se apunta con argumentos explícitos y sus palabras. La hoja va junto al archivo del encargo, `<id>.direccion.json`. El registro
es uno solo, `docs/records/escuchas.jsonl` de este repo, esté donde esté el encargo. En él, `palabras` es una cita literal de la persona; lo
que no lo sea va en `resumen`. Una `rechazada` nueva lleva al menos una causa (GVMG-13): la comprobación que la cubre, una función de
primer nivel de `prototipo/<módulo>.py`, o por qué no se puede medir.
"""
import argparse
import ast
import datetime
import hashlib
import json
import math
import os
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Donde viven las comprobaciones que cita una causa: junto a este archivo, se sustituya `ROOT` o no.
CODE = Path(__file__).resolve().parent
# Sin opción para cambiarlo: con otro registro no se verían los rechazos. Los tests lo sustituyen.
LOG = ROOT / "docs/records/escuchas.jsonl"
VERDICTS = ("elegida", "aprobada", "rechazada")
FAVOURABLE = ("elegida", "aprobada")
MIN_SAMPLES = 2       # Q-102: la persona pide pocas opciones en cada Escucha
MAX_SAMPLE_S = 45
MAX_SAMPLE_SHARE = 0.5   # criterio propio: una muestra dura como mucho la mitad de la pieza, para que una pieza corta no pase entera por muestra
ROUNDING_S = 0.1         # `tomas.measure` redondea a esto: lo que se deja generar no se rechaza luego al medirlo
# Lo que tiene que ser definitivo antes de generar la pieza entera (Q-103 y Q-104), y qué lleva cada `estado`.
MATERIALS = ("imagen", "voz", "efectos")
STATES = {"cerrado": ("fecha", "fuente"), "pendiente": ("falta",), "no lleva": ("motivo",)}
# La hoja de escenas (docs/ddd.md, «Método para poner música a una escena»).
SCENE_KEYS = ("de", "a", "pasa", "manda", "energia", "musica")
SCENE_LEADS = ("voz", "musica", "ambiente", "efecto", "silencio")
SCENE_SLACK_S = 1e-6
# Decidido antes de que existiera la puerta. Va atado al contenido exacto: si el Encargo cambia, pide su hoja como los demás.
EARLIER = {
    "D-lofi": ("3d0c63d678e5213021fe28faadb8fa091be8761d5b4a787feda9394a74d0aa1b", "Encargo del 2026-12-22 (D-2 y D-3 de docs/ddd.md), anterior a la puerta"),
}
# Los encargos de muestra hechos antes de que dijeran `pieza_s`, atados igual a su contenido: solo les cuenta `MAX_SAMPLE_S`.
EARLIER_SAMPLES = {
    "P-ghffwg-muestra-A": "bccee4a8968ff2d26848743b213e8f5cf9e6f69621f4fa7446d1c3dc1f6ad90f",
    "P-ghffwg-muestra-B": "73ddf88ac84ffab6f13eb9ee40cb5eaf482d75d784ae018ad2e4f11b3f03e79d",
    "P-ghffwg-muestra-C": "dbdf5f55bdde43e3cc1b639c68fe39b2a8e24377f94d968ddff4a0676b9216fb",
    "P-ghffwg-muestra-E": "adb48ceb4846d4f881653ead516ba07b19ddb6a6a37657bb34407dfa243d6a5f",
    "P-ghffwg-sonido-sa3-1": "cfe3ae758a76c15262189a2b37a7b19355534f3ca50cc91cd00f02d38ff97050",
    "P-ghffwg-sonido-sa3-2": "364baed6582b7a6bd637559e50001ce9e0b03bf885bd22e1f3312dc5cc4d8114",
    "P-ghffwg-sonido-sa3-3": "841d0eed03e44f89fe0b33031a61b7bec01603265af6830ae9ccc7a4c2157b5d",
}
# Las hojas ya elegidas el 2026-12-31, el día de la regla: valen sin `materiales`, sin `escenas` y sin los `segundos` de sus muestras. No crece.
EARLIER_SHEETS = ("P-b9n7r3", "P-ghffwg", "P-h7jkhy", "P-knz35d", "P-nqezbg", "P-rcq2hn")

# Umbrales de los avisos, con su origen. Ninguno bloquea. El motivo de mirarlos es la Escucha del 2026-12-23 («suena a niño que está
# aprendiendo a tocar»); que estas medidas expliquen ese juicio es inferencia, y las cifras son criterio propio.
FLAT_SHARE = 0.8      # criterio propio: «casi todas» las notas a la misma distancia (oficio-composicion.md §4 es más estricto, 60 %)
FLAT_TOLERANCE = 0.1  # criterio propio: distancias que difieren menos de un 10 % se cuentan como la misma
MIN_NOTES = 8         # criterio propio: con menos notas no hay patrón que juzgar
REPEATED_BARS = 5     # criterio propio, de oficio-composicion.md §4: el mismo compás más de 4 veces seguidas
DOUBLED_SHARE = 0.8   # criterio propio: la voz menor va doblada en 4 de cada 5 notas
DOUBLED_SPAN = 0.5    # criterio propio: «toda la pieza» es al menos la mitad de su duración
TOGETHER_S = 0.05     # criterio propio: dos ataques a menos de 50 ms suenan a la vez


def visible(value):
    """Sin caracteres de formato (Cf), como el espacio de ancho cero: no se ven."""
    return "".join(c for c in value if unicodedata.category(c) != "Cf")


def text(value):
    return isinstance(value, str) and bool(visible(value).strip())


def is_date(value):
    if not (isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value)):
        return False
    try:
        datetime.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def is_future(value):
    return is_date(value) and value > datetime.date.today().isoformat()


def is_length(value):
    """Un número de segundos: ni bool, ni nan, ni inf, ni cero."""
    return isinstance(value, (int, float)) and not isinstance(value, bool) and 0 < value < 1e9


def same(direction):
    """Lo que hace que dos direcciones sean la misma frase: ni mayúsculas, ni acentos, ni espacios, ni puntuación las distinguen."""
    plain = unicodedata.normalize("NFKD", visible(direction)).casefold()
    plain = "".join(c for c in plain if unicodedata.category(c) != "Mn")
    return " ".join(re.sub(r"[^\w\s]", " ", plain).split())


def read_log(path):
    """Las Escuchas, en orden. Una línea rota para todo: podría ser un rechazo."""
    path = Path(path)
    if not path.exists():
        return []
    try:
        content = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise ValueError(f"{path} no es UTF-8") from None
    entries = []
    for number, line in enumerate(content.split("\n"), 1):
        if not line.strip():
            continue
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            raise ValueError(f"{path}, línea {number}: no es JSON; arréglala a mano") from None
        bad = entry_problems(entry)
        if bad:
            raise ValueError(f"{path}, línea {number}: {'; '.join(bad)}")
        entries.append(entry)
    return entries


def entry_problems(entry):
    if not isinstance(entry, dict):
        return ["no es un objeto"]
    bad = [f"falta `{key}`" for key in ("encargo", "ambito") if not text(entry.get(key))]
    if "palabras" not in entry and "resumen" not in entry:
        bad.append("falta `palabras` (cita literal de la persona) o `resumen` (si no lo es)")
    bad += [f"`{key}` está vacío" for key in ("palabras", "resumen", "fuente") if key in entry and not text(entry[key])]
    if entry.get("veredicto") == "elegida" and "muestra" in entry and "palabras" not in entry:
        bad.append("elegir una muestra pide las `palabras` literales de la persona")
    if not is_date(entry.get("fecha")):
        bad.append("`fecha` no es AAAA-MM-DD")
    if entry.get("veredicto") not in VERDICTS:
        bad.append(f"`veredicto` no es uno de {', '.join(VERDICTS)}")
    if sum(text(entry.get(key)) for key in ("muestra", "pieza")) != 1:
        bad.append("lleva `muestra` o `pieza`, una de las dos")
    if "causas" in entry:
        bad += cause_problems(entry)
    return bad


def cause_problems(entry):
    """La forma de `causas`; que la comprobación citada exista solo se mira al apuntarla (`function_problem`)."""
    if entry.get("veredicto") != "rechazada":
        return ["`causas` solo va en una `rechazada`"]
    causes = entry["causas"]
    if not (isinstance(causes, list) and causes):
        return ["`causas` es una lista con al menos una causa"]
    bad = []
    for number, cause in enumerate(causes, 1):
        where = f"la causa {number}"
        if not isinstance(cause, dict):
            bad.append(f"{where} no es un objeto")
            continue
        unknown = sorted(set(cause) - {"que", "comprobacion", "sin_medir"})
        if unknown:
            bad.append(f"{where} lleva claves que no se conocen: {', '.join(unknown)}")
        if not text(cause.get("que")):
            bad.append(f"{where} no dice `que` falló")
        given = [key for key in ("comprobacion", "sin_medir") if key in cause]
        if len(given) != 1:
            bad.append(f"{where} lleva `comprobacion` o `sin_medir`, una de las dos")
        bad += [f"{where}: `{key}` está vacío" for key in given if not text(cause[key])]
    return bad


def function_problem(name):
    """None si `<módulo>.<función>` es una función de primer nivel de `prototipo/<módulo>.py`; si no, por qué. No importa el módulo."""
    parts = name.split(".")
    if len(parts) != 2 or not all(part.isidentifier() for part in parts):
        return f"«{name}» no es `<módulo>.<función>`"
    module, function = parts
    path = CODE / f"{module}.py"
    if not path.is_file():
        return f"«{name}»: no existe prototipo/{module}.py"
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (SyntaxError, ValueError):
        return f"«{name}»: prototipo/{module}.py no se puede leer"
    if not any(isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == function for node in tree.body):
        return f"«{name}»: prototipo/{module}.py no tiene una función de primer nivel «{function}»"
    return None


def append_listening(path, entry):
    """Añade una línea; lo ya escrito no se toca."""
    bad = entry_problems(entry)
    if is_future(entry.get("fecha")):
        bad.append(f"`fecha`: {entry['fecha']} es posterior a hoy, y una Escucha se apunta cuando ya ha pasado")
    if not bad and entry["veredicto"] == "rechazada":
        if "causas" not in entry:
            bad = ["un rechazo lleva sus `causas`: `--causa-medida \"<qué falló>\" <módulo.función>` o "
                   "`--causa-sin-medir \"<qué falló>\" \"<por qué no se mide>\"`"]
        else:
            said = (function_problem(cause["comprobacion"]) for cause in entry["causas"] if "comprobacion" in cause)
            bad = [problem for problem in said if problem]
    if bad:
        raise ValueError("; ".join(bad))
    path = Path(path)
    read_log(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lead = "\n" if path.exists() and path.stat().st_size and not path.read_bytes().endswith(b"\n") else ""
    with open(path, "a", encoding="utf-8") as log:
        log.write(lead + json.dumps(entry, ensure_ascii=False) + "\n")


def sample_ids(sheet):
    samples = sheet.get("muestras") if isinstance(sheet, dict) else None
    return [s["id"] for s in samples if isinstance(s, dict) and text(s.get("id"))] if isinstance(samples, list) else []


def check_sample_id(encargo, sample):
    """Un veredicto con el id mal escrito no contaría para la puerta: se niega antes de apuntarlo."""
    name = f"{encargo}.direccion.json"
    sheets = [path for path in sorted((ROOT / "encargos").rglob("*.direccion.json")) if path.name == name]
    if not sheets:
        raise ValueError(f"no hay hoja {name} en {ROOT / 'encargos'}: apunta la muestra en ella antes que su Escucha")
    ids = [i for path in sheets for i in sample_ids(json.loads(path.read_text(encoding="utf-8")))]
    if sample not in ids:
        raise ValueError(f"«{sample}» no está en las `muestras` de {', '.join(map(str, sheets))}; están: {', '.join(ids) or 'ninguna'}")


def audio_problem(sample, folder, earlier=False):
    """(fallo o None, huella del WAV o None, segundos o None) de la `ficha` o la `huella` de una muestra; la ficha es la que escribe tomas.py.
    `earlier`: la hoja es de `EARLIER_SHEETS`, y una `huella` sola puede no decir sus `segundos`."""
    digest = sample.get("huella")
    if digest is not None and not (isinstance(digest, str) and re.fullmatch(r"[0-9a-fA-F]{64}", digest)):
        return "`huella` no es el sha256 del WAV (64 cifras hexadecimales)", None, None
    digest = digest and digest.lower()
    if sample.get("ficha") is None:
        seconds = sample.get("segundos")
        if seconds is None and earlier:
            return None, digest, None
        if not is_length(seconds):
            return "con `huella` sola lleva `segundos`, lo que dura el WAV", digest, None
        if not is_sample("muestra", seconds):
            return f"dura {seconds} s, y una muestra dura {sample_limit()}", digest, None
        return None, digest, seconds
    path = folder / Path(sample["ficha"]).expanduser()
    if not path.is_file():
        return (f"no existe la ficha {path}; si no está en esta máquina, quita `ficha` y deja solo `huella`, el sha256 del WAV, con sus `segundos`",
                None, None)
    try:
        card = json.loads(path.read_text(encoding="utf-8"))
        seconds, own = card["final"]["segundos"], card["huellas_audio"]["wav"].lower()
    except (ValueError, OSError, KeyError, TypeError, AttributeError):
        return f"la ficha {path} no se puede leer o no lleva `final.segundos` y `huellas_audio.wav`, como las de tomas.py", None, None
    if not is_sample("muestra", seconds):
        return f"la ficha {path} dice que dura {seconds} s, y una muestra dura {sample_limit()}", own, None
    if digest and digest != own:
        return f"`huella` no es la del WAV de la ficha {path}", own, None
    return None, own, seconds


def origin_problem(order, choice):
    """La pieza entera tiene que salir de la muestra elegida: el encargo o plan dice de cuál nace en `muestra`."""
    origin = order.get("muestra") if isinstance(order, dict) else None
    if not text(origin):
        return ("el encargo no declara `muestra`: no nace de ninguna Muestra y no se genera entero. Haz uno desde la elegida, con su id "
                "en `muestra`")
    chosen = choice.get("muestra") if isinstance(choice, dict) else None
    if text(chosen) and origin != chosen:
        return f"el encargo nace de la muestra «{origin}» y la elegida es «{chosen}»: haz el encargo desde la elegida"
    return None


def choice_problem(choice, encargo, entries):
    """La hoja y el registro tienen que decir lo mismo: manda la última `elegida`, y un rechazo posterior la cierra."""
    chosen = choice["muestra"]
    # Elegir una `pieza` entre las Tomas enteras no cambia de Dirección: aquí solo cuentan las muestras.
    listened = [e for e in entries if e["encargo"] == encargo and "muestra" in e]
    last = max((k for k, e in enumerate(listened) if e["veredicto"] == "elegida"), default=None)
    if last is None:
        return f"el registro de Escuchas no tiene la elección de «{chosen}»: apúntala con `direccion.py elegir`"
    entry = listened[last]
    if entry["muestra"] != chosen:
        return (f"la última elegida del registro de Escuchas es «{entry['muestra']}» y la hoja dice «{chosen}»: apunta la buena con "
                "`direccion.py elegir`")
    different = [key for key in ("palabras", "fecha") if entry[key] != choice[key]]
    if different:
        return f"`eleccion` no coincide con el registro de Escuchas ({', '.join(different)}): apúntala con `direccion.py elegir`"
    verdict = [e["veredicto"] for e in listened[last:] if e["muestra"] == chosen][-1]
    if verdict not in FAVOURABLE:
        return f"la última Escucha de «{chosen}» es «{verdict}»: hay que volver a elegir"
    return None


def scene_problems(scenes):
    """Lo que falla en `escenas`, el reparto de la pieza por tramos en segundos; vacía si vale."""
    if not (isinstance(scenes, list) and scenes):
        return ["`escenas` es una lista con al menos una fila"]
    bad, energies, end = [], [], 0
    for number, row in enumerate(scenes, 1):
        where = f"la escena {number}"
        previous, end = end, None
        if not isinstance(row, dict):
            bad.append(f"{where} no es un objeto")
            continue
        if set(row) != set(SCENE_KEYS):
            missing, unknown = sorted(set(SCENE_KEYS) - set(row)), sorted(set(row) - set(SCENE_KEYS))
            bad.append(f"{where} lleva justo las claves {', '.join(SCENE_KEYS)}"
                       + (f"; faltan: {', '.join(missing)}" if missing else "") + (f"; sobran: {', '.join(unknown)}" if unknown else ""))
            continue
        times = [row["de"], row["a"]]
        # El tope también deja fuera nan, inf y los enteros que no caben en un float.
        if not all(isinstance(t, (int, float)) and not isinstance(t, bool) and abs(t) < 1e9 for t in times):
            bad.append(f"{where}: `de` y `a` son números de segundos")
        else:
            end = row["a"]
            if not row["de"] < row["a"]:
                bad.append(f"{where}: `de` tiene que ser menor que `a`")
            # Tras una fila sin `a` legible no hay con qué comparar.
            if previous is not None and abs(row["de"] - previous) > SCENE_SLACK_S:
                bad.append(f"{where} empieza en {row['de']} s: " + (
                    "la primera empieza en 0" if number == 1 else f"la anterior acaba en {previous} s, y no puede haber huecos ni solapes"))
        if row["manda"] not in SCENE_LEADS:
            bad.append(f"{where}: `manda` no es uno de {', '.join(SCENE_LEADS)}")
        if type(row["energia"]) is int and 0 <= row["energia"] <= 10:
            energies.append((row["energia"], number))
        else:
            bad.append(f"{where}: `energia` es un entero de 0 a 10")
        bad += [f"{where}: `{key}` es un texto que no puede estar vacío" for key in ("pasa", "musica") if not text(row[key])]
    top = max((energy for energy, _ in energies), default=None)
    peaks = [str(number) for energy, number in energies if energy == top]
    if len(peaks) > 1:
        bad.append(f"las escenas {', '.join(peaks)} comparten la energía máxima ({top}): el máximo es uno solo")
    return bad


def scenes_end(sheet):
    """Lo que dura la pieza entera según sus `escenas`; None si la hoja no las lleva o no valen."""
    return None if "escenas" not in sheet or scene_problems(sheet["escenas"]) else sheet["escenas"][-1]["a"]


def material_problems(materials):
    """Lo que impide generar la pieza entera en `materiales`; vacía si la imagen, la voz y los efectos son definitivos o no los lleva."""
    if not isinstance(materials, dict):
        return ["falta `materiales`: `imagen`, `voz` y `efectos`, cada uno con su `estado`: «cerrado» (con `fecha` y `fuente`), «pendiente» (con "
                "`falta`) o «no lleva» (con `motivo`)"]
    unknown = sorted(set(materials) - set(MATERIALS))
    bad = [f"`materiales` lleva claves que no se conocen: {', '.join(unknown)}"] if unknown else []
    for name in MATERIALS:
        where, row = f"`materiales`, {name}", materials.get(name)
        state = row.get("estado") if isinstance(row, dict) else None
        if not text(state) or state not in STATES:
            bad.append(f"{where}: falta su `estado`, uno de {', '.join(STATES)}")
            continue
        missing = [key for key in STATES[state] if not (is_date if key == "fecha" else text)(row.get(key))]
        if missing:
            bad.append(f"{where}: «{state}» lleva {' y '.join(f'`{key}`' for key in STATES[state])}"
                       + (" (AAAA-MM-DD)" if "fecha" in missing else "") + f"; falta o no vale: {', '.join(missing)}")
        elif state == "cerrado" and "falta" in row:
            bad.append(f"{where}: dice «cerrado» y lleva `falta`: si falta algo es «pendiente»; si ya no, quita `falta`")
        elif state == "cerrado" and is_future(row["fecha"]):
            bad.append(f"{where}: «cerrado» con `fecha` {row['fecha']}, posterior a hoy: hasta que llegue es «pendiente»")
        elif state == "pendiente":
            bad.append(f"{where}: pendiente ({row['falta']}). Pide el definitivo a quien lo hace y, cuando llegue, apúntalo en la hoja como «cerrado», "
                       "con `fecha` y `fuente` (de dónde salió)")
    return bad


def script_refusal(sheet_path, sample=None):
    """`refusal` para los scripts que hacen una pieza sin encargo: None si la hoja vale entera y, con `sample`, si es la muestra elegida."""
    sheet_path = Path(sheet_path)
    encargo = sheet_path.name.removesuffix(".direccion.json")
    try:
        sheet = json.loads(sheet_path.read_text(encoding="utf-8"))
        bad = sheet_problems(sheet, encargo, read_log(LOG), sheet_path.parent)
    except (ValueError, OSError) as error:
        bad = [f"no se puede leer: {error}"]
    if not bad and sample and sheet["eleccion"]["muestra"] != sample:
        bad = [f"la elegida es «{sheet['eleccion']['muestra']}» y esta pieza nace de «{sample}»"]
    head = (f"No se genera la pieza entera de {encargo}: su hoja no está completa ({sheet_path}). Mientras tanto se puede trabajar en el guion con "
            "imágenes y en la prueba de sonidos (docs/ddd.md).")
    return "\n".join([head, *(f"- {line}" for line in bad)]) if bad else None


def sheet_problems(sheet, encargo, entries, folder):
    """Lo que le falta a la hoja para generar la pieza entera; vacía si pasa. Cada fallo dice cómo arreglarlo."""
    if not isinstance(sheet, dict):
        return ["la hoja no es un objeto JSON"]
    bad, earlier = [], encargo in EARLIER_SHEETS
    if sheet.get("id") != encargo:
        bad.append(f"`id` tiene que ser «{encargo}»")
    video = sheet.get("video")
    if video is None:
        if not text(sheet.get("sin_video")):
            bad.append("sin `video`, di por qué en `sin_video`")
    elif not (isinstance(video, dict) and text(video.get("ruta")) and is_date(video.get("visto"))):
        bad.append("`video` lleva `ruta` y `visto` (AAAA-MM-DD, el día que alguien lo miró)")
    if not text(sheet.get("funcion")):
        bad.append("falta `funcion`: qué tiene que hacer sentir la música")
    vetoes = sheet.get("vetos")
    if not (isinstance(vetoes, list) and all(isinstance(v, dict) and text(v.get("que")) and text(v.get("origen")) for v in vetoes)):
        bad.append("`vetos` es una lista (puede ir vacía) de `que` y `origen` (quién lo pidió)")
    if "escenas" in sheet:
        bad += scene_problems(sheet["escenas"])
    elif not earlier:
        bad.append("faltan las `escenas`, el reparto de la pieza por tramos: sin ellas no se sabe cuánto dura (docs/ddd.md)")
    if "materiales" in sheet or not earlier:
        bad += material_problems(sheet.get("materiales"))

    samples = sheet.get("muestras")
    if not isinstance(samples, list):
        return bad + ["`muestras` tiene que ser una lista"]
    digests, lengths, whole = [], {}, scenes_end(sheet)
    for number, sample in enumerate(samples, 1):
        if not (isinstance(sample, dict) and text(sample.get("id")) and text(sample.get("direccion"))
                and isinstance(sample.get("fuera_de_lo_conocido"), bool) and (text(sample.get("ficha")) or text(sample.get("huella")))):
            bad.append(f"la muestra {number} lleva `id`, `direccion`, `fuera_de_lo_conocido` (true o false) y `ficha` o `huella`")
            continue
        problem, digest, lengths[sample["id"]] = audio_problem(sample, folder, earlier)
        if problem:
            bad.append(f"la muestra {number}: {problem}")
        digests += [digest] if digest else []
    if len(set(digests)) != len(digests):
        bad.append("hay muestras con el mismo audio (la misma huella del WAV)")
    good = [s for s in samples if isinstance(s, dict) and text(s.get("id")) and text(s.get("direccion"))]
    ids = [s["id"] for s in good]
    if len(set(ids)) != len(ids):
        bad.append("hay muestras con el mismo `id`")
    directions = {same(s["direccion"]) for s in good} - {""}
    if len(directions) < MIN_SAMPLES:
        bad.append(f"hacen falta {MIN_SAMPLES} muestras con `direccion` distinta y hay {len(directions)}: genera muestras de "
                   f"{sample_limit(whole)} (`\"tipo\": \"muestra\"` en su encargo) y apúntalas en `muestras`")
    if not any(s.get("fuera_de_lo_conocido") is True for s in good):
        bad.append("falta una muestra fuera de lo conocido (`fuera_de_lo_conocido`: true)")

    choice = sheet.get("eleccion")
    if choice is None:
        return bad + ["falta la `eleccion` de la persona: que escuche las muestras y apúntala con `direccion.py elegir`"]
    if not (isinstance(choice, dict) and text(choice.get("muestra")) and is_date(choice.get("fecha")) and text(choice.get("palabras"))):
        return bad + ["`eleccion` lleva `muestra`, `fecha` y `palabras` (las de la persona)"]
    if choice["muestra"] not in ids:
        return bad + [f"la elegida, «{choice['muestra']}», no está en `muestras`"]
    if is_future(choice["fecha"]):
        bad.append(f"`eleccion`: su `fecha`, {choice['fecha']}, es posterior a hoy: la persona todavía no ha elegido")
    # Solo la elegida: las demás se quedan en la hoja como historia, también las que se hicieron antes de este tope.
    seconds = lengths.get(choice["muestra"])
    if whole and seconds and not fits(seconds, whole):
        bad.append(f"la elegida, «{choice['muestra']}», dura {seconds:g} s y la pieza, {whole:g}: una muestra dura {sample_limit(whole)}")
    problem = choice_problem(choice, encargo, entries)
    return bad + [problem] if problem else bad


def is_sample(kind, seconds):
    return (kind == "muestra" and isinstance(seconds, (int, float)) and not isinstance(seconds, bool)
            and math.isfinite(seconds) and 0 < seconds <= MAX_SAMPLE_S)


def fits(seconds, whole):
    """Si `seconds` es como mucho la mitad de la pieza, con el margen del redondeo. Lo mismo antes de generar que al medir lo generado."""
    return round(seconds, 1) <= whole * MAX_SAMPLE_SHARE + ROUNDING_S + 1e-6


def sample_limit(whole=None):
    """El tope de una muestra, para los mensajes; con la cifra que toca si se sabe lo que dura la pieza."""
    return f"{MAX_SAMPLE_S} s o menos, y como mucho la mitad de la pieza" + (
        f" ({min(MAX_SAMPLE_S, whole * MAX_SAMPLE_SHARE):g} s de {whole:g})" if whole else "")


def whole_problem(encargo_file, encargo, seconds):
    """None si `seconds` es de verdad una muestra de su pieza; si no, por qué. Lo que dura la pieza lo dice el encargo, en `pieza_s`: sin ese dato
    no hay muestra."""
    head = f"No se genera la muestra {encargo}:"
    try:
        content = Path(encargo_file).read_bytes()
        order = json.loads(content)
    except (ValueError, OSError) as error:
        return f"{head} su encargo no se puede leer: {error}"
    if EARLIER_SAMPLES.get(encargo) == hashlib.sha256(content).hexdigest():
        return None
    whole = order.get("pieza_s") if isinstance(order, dict) else None
    if not is_length(whole):
        return (f"{head} no se sabe cuánto dura la pieza entera. Escríbelo en segundos en su encargo, {encargo_file}: `\"pieza_s\": 60`, por ejemplo. "
                f"Una muestra dura {sample_limit()}")
    if fits(seconds, whole):
        return None
    return (f"{encargo} no es una muestra: dura {seconds:g} s y la pieza entera, {whole:g} (`pieza_s` de {encargo_file}). Una muestra dura "
            f"{sample_limit(whole)}. Acórtala o, si es la pieza, quita `tipo` del encargo y completa su hoja")


def refusal(encargo_file, encargo, seconds, kind=None):
    """None si se puede generar; si no, el mensaje de la puerta. Se llama antes de gastar GPU o escribir audio."""
    if is_sample(kind, seconds):
        return whole_problem(encargo_file, encargo, seconds)
    encargo_file = Path(encargo_file).resolve()
    if encargo in EARLIER and encargo_file.exists():
        if hashlib.sha256(encargo_file.read_bytes()).hexdigest() == EARLIER[encargo][0]:
            return None
    sheet_path = encargo_file.parent / f"{encargo}.direccion.json"
    head = f"No se genera la pieza entera de {encargo}: falta decidir su Dirección musical ({sheet_path})."
    choice = None
    try:
        order = json.loads(encargo_file.read_text(encoding="utf-8"))
        if not sheet_path.exists():
            bad = [f"no existe la hoja: escríbela con `id`, `video`, `funcion`, `vetos`, `escenas`, `materiales`, `muestras` y `eleccion` (docs/ddd.md)"]
        else:
            sheet = json.loads(sheet_path.read_text(encoding="utf-8"))
            bad = sheet_problems(sheet, encargo, read_log(LOG), sheet_path.parent)
            choice = sheet.get("eleccion") if isinstance(sheet, dict) else None
        origin = origin_problem(order, choice)
        bad += [origin] if origin else []
    except (ValueError, OSError) as error:
        # JSONDecodeError y UnicodeDecodeError son ValueError: el encargo, la hoja o el registro no se pueden leer.
        bad = [f"no se puede leer: {error}"]
    return "\n".join([head, *(f"- {line}" for line in bad)]) if bad else None


def record_choice(sheet_path, sample, words, scope, date):
    """Apunta la elección de la persona en el registro y en la hoja. Antes el registro: tras un corte no coinciden y la puerta queda cerrada."""
    sheet_path = Path(sheet_path).resolve()
    sheet = json.loads(sheet_path.read_text(encoding="utf-8"))
    if sample not in sample_ids(sheet):
        raise ValueError(f"«{sample}» no está en las `muestras` de {sheet_path}")
    append_listening(LOG, {
        "fecha": date, "encargo": sheet.get("id"), "muestra": sample, "veredicto": "elegida", "palabras": words, "ambito": scope})
    sheet["eleccion"] = {"muestra": sample, "fecha": date, "palabras": words}
    temporary = sheet_path.with_name(sheet_path.name + ".tmp")
    temporary.write_text(json.dumps(sheet, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, sheet_path)


def bar_grid(plan):
    """Los principios de compás de un plan, con su final; vacía si no los dice."""
    try:
        grid = []
        for part in plan["plan"]["tramos"]:
            count = round(part["compases"])
            step = (part["hasta_s"] - part["desde_s"]) / count
            grid += [part["desde_s"] + k * step for k in range(count)]
        return grid + [plan["plan"]["tramos"][-1]["hasta_s"]]
    except (KeyError, IndexError, TypeError, ZeroDivisionError):
        return []


def in_bars(t, grid):
    """Un segundo en compases, para que un cambio de tempo entre tramos no parezca un cambio de ritmo."""
    if len(grid) < 2:
        return t
    k = 0
    while k < len(grid) - 2 and t >= grid[k + 1] - 1e-6:
        k += 1
    return k + (t - grid[k]) / (grid[k + 1] - grid[k])


def flat_voices(voices, grid):
    for name, notes in voices.items():
        onsets = sorted({in_bars(t, grid) for t, _ in notes})
        gaps = sorted(b - a for a, b in zip(onsets, onsets[1:]))
        if len(gaps) < MIN_NOTES - 1:
            continue
        share = max(sum(abs(g - base) <= FLAT_TOLERANCE * base for g in gaps) for base in gaps) / len(gaps)
        if share >= FLAT_SHARE:
            yield f"«{name}»: el {share:.0%} de las notas van a la misma distancia"


def repeated_bars(voices, grid):
    previous, run, worst, where = None, 0, 0, 0
    for start, end in zip(grid, grid[1:]):
        bar = tuple(sorted((name, round((t - start) / (end - start) * 24), m)
                           for name, notes in voices.items() for t, m in notes if start - 1e-3 <= t < end - 1e-3))
        run = run + 1 if bar and bar == previous else int(bool(bar))
        previous = bar
        if run > worst:
            worst, where = run, start
    if worst >= REPEATED_BARS:
        yield f"{worst} compases iguales seguidos (hasta el que empieza en {where:.1f} s)"


def doubled_voices(voices):
    every = [t for notes in voices.values() for t, _ in notes]
    names = sorted(voices)
    for i, one in enumerate(names):
        for other in names[i + 1:]:
            small, big = sorted((voices[one], voices[other]), key=len)
            if len(small) < MIN_NOTES:
                continue
            hits = [t for t, m in small if any(abs(t - u) <= TOGETHER_S and (m - n) % 12 == 0 for u, n in big)]
            if len(hits) >= DOUBLED_SHARE * len(small) and max(hits) - min(hits) >= DOUBLED_SPAN * (max(every) - min(every)):
                yield f"«{one}» y «{other}» se doblan casi todo el tiempo"


def warnings(voices, grid=(), accepted=None):
    """{aviso: detalle} de {voz: [[segundo, nota MIDI], …]}; los aceptados con un motivo escrito no salen."""
    found = {"ritmo_plano": list(flat_voices(voices, grid)), "compases_repetidos": list(repeated_bars(voices, grid)),
             "voces_dobladas": list(doubled_voices(voices))}
    accepted = accepted if isinstance(accepted, dict) else {}
    return {key: "; ".join(details) for key, details in found.items() if details and not text(accepted.get(key))}


def card_voices(card):
    """Las notas de una Ficha de ghffwg.mjs (`propuestas.<nombre>.notas`), de todas sus propuestas."""
    proposals = card.get("propuestas") or {}
    return {voice if len(proposals) == 1 else f"{name}/{voice}": notes
            for name, proposal in proposals.items() for voice, notes in (proposal.get("notas") or {}).items()}


def main(argv):
    parser = argparse.ArgumentParser(prog="direccion.py")
    commands = parser.add_subparsers(dest="command", required=True)
    gate = commands.add_parser("puerta")
    gate.add_argument("file")
    gate.add_argument("--id", required=True)
    gate.add_argument("--segundos", type=float, required=True)
    gate.add_argument("--tipo")
    heard = commands.add_parser("escucha")
    heard.add_argument("--encargo", required=True)
    heard.add_argument("--muestra")
    heard.add_argument("--pieza")
    heard.add_argument("--veredicto", required=True, choices=VERDICTS)
    choose = commands.add_parser("elegir")
    choose.add_argument("sheet")
    choose.add_argument("--muestra", required=True)
    heard.add_argument("--palabras", help="cita literal de la persona")
    heard.add_argument("--resumen", help="lo que dijo, si no es literal")
    heard.add_argument("--fuente", help="de dónde sale")
    heard.add_argument("--causa-medida", nargs=2, action="append", default=[], metavar=("QUE", "MODULO.FUNCION"),
                       help="por qué se rechaza y qué comprobación lo cubre")
    heard.add_argument("--causa-sin-medir", nargs=2, action="append", default=[], metavar=("QUE", "PORQUE"),
                       help="por qué se rechaza y por qué no se puede medir")
    choose.add_argument("--palabras", required=True, help="cita literal de la persona")
    for command in (heard, choose):
        command.add_argument("--ambito", required=True)
        command.add_argument("--fecha", default=datetime.date.today().isoformat())
    ask = commands.add_parser("consultar")
    ask.add_argument("--encargo")
    ask.add_argument("--veredicto", choices=VERDICTS)
    ask.add_argument("--texto")
    warn = commands.add_parser("avisos")
    warn.add_argument("card")
    warn.add_argument("--plan", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "puerta":
            message = refusal(args.file, args.id, args.segundos, args.tipo)
            if message:
                print(message, file=sys.stderr)
                return 3
        elif args.command == "escucha":
            entry = {"fecha": args.fecha, "encargo": args.encargo, "muestra": args.muestra, "pieza": args.pieza,
                     "veredicto": args.veredicto, "palabras": args.palabras, "resumen": args.resumen, "ambito": args.ambito, "fuente": args.fuente}
            causes = [{"que": what, key: value} for key, given in (("comprobacion", args.causa_medida), ("sin_medir", args.causa_sin_medir))
                      for what, value in given]
            entry["causas"] = causes or None
            if args.muestra is not None:
                check_sample_id(args.encargo, args.muestra)
            append_listening(LOG, {key: value for key, value in entry.items() if value is not None})
        elif args.command == "elegir":
            record_choice(args.sheet, args.muestra, args.palabras, args.ambito, args.fecha)
        elif args.command == "consultar":
            for e in read_log(LOG):
                line = "\n    ".join([f"{e['fecha']}  {e['encargo']}  {e.get('muestra') or e.get('pieza')}  {e['veredicto']}",
                                      *(f"{label}: {e[key]}" for label, key in (("palabras", "palabras"), ("resumen", "resumen"),
                                                                                ("caso", "ambito"), ("fuente", "fuente")) if key in e),
                                      *(f"causa: {c['que']} ({'comprobación: ' + c['comprobacion'] if 'comprobacion' in c else 'sin medir: ' + c['sin_medir']})"
                                        for c in e.get("causas", []))])
                if ((not args.encargo or e["encargo"] == args.encargo) and (not args.veredicto or e["veredicto"] == args.veredicto)
                        and (not args.texto or same(args.texto) in same(line))):
                    print(line)
        else:
            plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
            card = json.loads(Path(args.card).read_text(encoding="utf-8"))
            voices = card_voices(card)
            found = warnings(voices, bar_grid(plan), plan.get("avisos_aceptados"))
            if not any(voices.values()):
                print(f"{args.card} no lleva `notas`: no hay notas que mirar")
            elif not found:
                print("sin avisos sobre las notas (no dice si la música es buena)")
            for key, detail in found.items():
                print(f"aviso {key} (no bloquea): {detail}. Si es a propósito, apúntalo en `avisos_aceptados` del plan con su motivo")
    except (ValueError, OSError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
