#!/usr/bin/env python3
"""La pieza entera de P-h7jkhy (GVMG-5): `voz-4`, la elegida, a lo largo de todo el vídeo.

  python3 presentacion.py comprobar [--idioma en] [--base <carpeta>]
  python3 presentacion.py hacer [--idioma en] --salida <carpeta> --video <mp4> [--base <carpeta>]

No está aprobada: la aprueba la persona tras la Escucha. Antes de escribir nada pasa la puerta de `direccion.py`. Notas, instrumentos, sala, partes
y pesos son los de `voz-4` (`voz.py`); las duraciones, marcas y margen, los de `encargos/P-h7jkhy.json`; el plan, `docs/tasks/P-h7jkhy.md`.
"""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))     # dentro de la imagen se corre con -I
import arreglos  # noqa: E402
import sonido  # noqa: E402
import voz  # noqa: E402

ENCARGO = Path(__file__).resolve().parent.parent / "encargos/P-h7jkhy.json"
ID = "P-h7jkhy"
# Lo que se toca, en negras (0 es la entrada), es igual en los dos idiomas; los segundos de las marcas, de cada uno.
BARS = ((1, 3), (1, 11), (15, 19), (1, 4), (35, 35))
LANGUAGES = {
    "es": {"idioma": "español", "length": 76.2, "entry": 4.72, "flat": 11.64, "open": 59.52, "free": 68.14},
    "en": {"idioma": "inglés", "length": 77.1, "entry": 5.34, "flat": 11.73, "open": 60.18, "free": 69.05},
}
LAST_CHORD_AFTER = 3.16                 # s del fin de la voz al acorde final
MARGIN = 15


def piece_of(lang):
    t = LANGUAGES[lang]
    return {**{k: voz.PIECES["voz-4"][k] for k in ("compas", "sala", "rueda", "partes", "peso", "suelta")},
            "final": 92,
            "anclas": ((0, t["entry"]), (76, t["open"]), (88, t["free"]), (92, round(t["free"] + LAST_CHORD_AFTER, 2)), (96, t["length"])),
            "forma": ((0, 1.0), (75, 1.0), (76, 0.96), (77, 1.0), (87, 0.98), (90, 0.95), (92, 0.75), (96, 0.75)),
            # Entra baja, crece en los dos primeros compases y ahí se queda; desde la marca, las fuerzas de `voz-4`.
            "fuerza": ((0, 38), (8, 48), (16, 49), (40, 48), (60, 50), (75.5, 48), (76, 72), (84, 74), (88, 74), (91, 58), (92, 44), (96, 44))}


def name_of(lang):
    return f"entera-{lang}"


def video_seconds(lang):
    """Lo que tiene que durar el borrador: la pieza y lo que lleva delante."""
    return round(LANGUAGES[lang]["length"] + voz.LEAD, 2)


RISE, RISE_TARGET = (0.5, 1.5), 1.0     # LU que sube en la marca: los 8 s de antes contra de la marca al fin de la voz
RAMP_BEFORE, RAMP_S = 1.5, 3.0          # la subida de ganancia de la mezcla: s antes de la marca en que empieza y lo que dura
MAX_RAMP_DB = 3.0
NEAR = 0.07                             # s: aquí el paso del arpegio son 0,18 s; con los 0,1 de `voz.py` entraría la nota de al lado
SILENCE_DB = -90                        # por debajo, es silencio de verdad
FLAT_DB = 1.5                           # dB que puede separar los 3 s de antes y de después de la marca que no sube


def voices(data):
    found, about = voz.bright_voices(data, BARS)
    about["notas_que_no_suenan"] = "ninguna de los compases elegidos; los saltos: del 3 al 1, del 11 al 15, del 19 al 1 y del 4 al 35"
    return found, about


def perform(found, lang="es"):
    return voz.perform(name_of(lang), found, piece=piece_of(lang), seconds=LANGUAGES[lang]["length"])


def tempo(lang="es"):
    piece = piece_of(lang)
    clock = arreglos.tempo_clock(piece["anclas"], piece["forma"])
    return [{"s": round(clock(at), 2), "negras_por_minuto": round(240 / (clock(at + 4) - clock(at)), 1)} for at in range(0, piece["final"], 4)]


def read_order(path=ENCARGO, lang="es"):
    """El encargo, si pide lo que este script toca y la puerta de la Dirección lo deja pasar."""
    import direccion
    order = json.loads(Path(path).read_text(encoding="utf-8"))
    # El idioma del encargo pide lo suyo arriba; los demás, en `otros_idiomas`. La puerta es la misma para todos.
    asked_for = order if lang == order.get("idioma") else order.get("otros_idiomas", {}).get(lang, {})
    said = direccion.refusal(path, ID, asked_for.get("duracion_s"))
    if said:
        raise SystemExit(said)
    t = LANGUAGES[lang]
    asked = (asked_for.get("duracion_s"), order.get("margen_lu"), asked_for.get("marcas"))
    played = (t["length"], MARGIN, {"entra": t["entry"], "no_sube": t["flat"], "se_abre": t["open"], "voz_acabada": t["free"], "fin": t["length"]})
    if asked != played:
        raise SystemExit(f"{path} pide {asked} y este script toca {played}")
    return order


def problems(base):
    """Las notas y las fuerzas no cambian con el idioma: basta mirarlo una vez."""
    work = voz.WORKS["voz-4"]
    found = sonido.missing(base, works=[work], reach={})
    if found:
        return found
    heard, _ = voices((Path(base) / work["archivo"]).read_bytes())
    reach = {}
    for voice, instrument, *_ in voz.PIECES["voz-4"]["partes"]:
        reach.setdefault(instrument, set()).update(n for n, _, _ in heard[voice])
    return sonido.missing(base, works=[work], reach=reach, any_layer=True)


# --- Dentro de la imagen -----------------------------------------------------------------------------------------------------------------------

def inside(base, work, lang="es"):
    import numpy as np
    from scipy.io import wavfile
    base, work = Path(base), Path(work)
    piece, name, t = piece_of(lang), name_of(lang), LANGUAGES[lang]
    length, entry, flat = t["length"], t["entry"], t["flat"]
    found, about = voices((base / voz.WORKS["voz-4"]["archivo"]).read_bytes())
    heard = sonido.without_unisons(piece["partes"], perform(found, lang))
    facts, used, report = {}, {}, {"partes_sueltas": {}}
    played_by = {}
    for (_, instrument, *_), notes in zip(piece["partes"], heard):
        played_by.setdefault(instrument, []).extend(notes)
    takes = {instrument: voz.level_takes(base, work, facts, instrument, notes) for instrument, notes in played_by.items()}
    mix = sonido.mix_parts(base, work, name, piece["partes"], heard, sonido.room(), piece["sala"], length, facts, used, report["partes_sueltas"],
                           low=("grave", "bajo", "contrabajo"), tail_s=voz.FADE_S, measure_width=sonido.WIDTH, pad=True)
    ends = {p[0]: voz.ending(work / f"{name}-{n}.wav") for n, p in enumerate(piece["partes"])}
    if max(ends.values()) > -40:
        raise SystemExit(f"hay partes cortadas en seco (dB bajo su pico): {ends}")
    # Antes de la entrada no hay notas: lo que queda es el arranque del filtro sobre la continua de sfizz (unos -57 dB, solo al principio). Se borra.
    before = mix[:int((entry - 0.01) * sonido.RATE)]
    residue = float(np.abs(before).max() / np.abs(mix).max())
    before[:] = 0
    wavfile.write(work / f"{name}.f32.wav", sonido.RATE, mix.astype(np.float32))
    mono = mix.mean(1)
    loud = np.flatnonzero(np.abs(mix).max(1) > np.abs(mix).max() * 1e-3)          # -60 dB bajo el pico
    marks = {"entra": {"s_previsto": entry, "s_en_los_eventos": round(min(b for notes in heard for _, _, b, _ in notes), 3),
                       "s_medido_en_el_audio": round(float(loud[0]) / sonido.RATE, 3)}}
    for mark, at in (("se_abre", t["open"]), ("voz_acabada", t["free"])):
        near = [b for notes in heard for _, _, b, _ in notes if abs(b - at) < 0.03]
        heard_at, rise = voz.onset(mono, at, window=NEAR)
        marks[mark] = {"s_previsto": at, "s_en_los_eventos": round(min(near), 3) if near else None,
                       "s_medido_en_el_audio": round(heard_at, 3), "subida_db": round(rise, 1)}
    report.update({**about, "residuo_borrado_antes_de_la_entrada_db": round(float(20 * np.log10(residue + 1e-12)), 1), "marcas": marks, "final_de_cada_parte_db": ends, "nivel_de_cada_nota_db": takes,
                   "escalon_en_la_marca_que_no_sube_db": round(voz.level(mix, flat, flat + 3) - voz.level(mix, flat - 3, flat), 1),
                   "notas": {f"{p[0]} ({p[1]})": len(n) for p, n in zip(piece["partes"], heard)}, "muestras": {k: sorted(v) for k, v in used.items()},
                   "dudosas": sorted(str(Path(p).relative_to(base / "bancos")) for p, f in facts.items() if f["dudosa"])})
    (work / "medidas.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))


# --- En el anfitrión ---------------------------------------------------------------------------------------------------------------------------

def loudness_of(path, a, b, work):
    part = Path(work) / "tramo-marca.wav"
    arreglos.ffmpeg("-i", path, "-af", f"atrim={a}:{b},asetpts=PTS-STARTPTS", "-c:a", "pcm_f32le", part)
    return sonido.loudness(part)["lufs"]


def rise_at_mark(path, work, lang="es"):
    mark, free = LANGUAGES[lang]["open"], LANGUAGES[lang]["free"]
    return round(loudness_of(path, mark, free, work) - loudness_of(path, round(mark - 8, 2), mark, work), 2)


def raise_mark(raw, work, lang="es"):
    """(mezcla, dB añadidos, LU de subida antes): sube despacio la ganancia alrededor de la marca, hasta que sube `RISE_TARGET` LU."""
    before, start = rise_at_mark(raw, work, lang), LANGUAGES[lang]["open"] - RAMP_BEFORE
    out, gain, now = raw, 0.0, before
    for _ in range(4):
        if abs(now - RISE_TARGET) <= 0.1:
            break
        gain = min(max(gain + RISE_TARGET - now, 0.0), MAX_RAMP_DB)
        out = Path(work) / "subida.f32.wav"
        arreglos.ffmpeg("-i", raw, "-af", f"asetnsamples=n=480,volume='pow(10,{gain:.3f}*clip((t-{start:.3f})/{RAMP_S},0,1)/20)':eval=frame:precision=double",
                        "-c:a", "pcm_f32le", out)
        now = rise_at_mark(out, work, lang)
    return out, round(gain, 2), before


def format_of(path):
    text = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=codec_name,sample_rate,channels", "-of", "json", str(path)],
                          capture_output=True, text=True, check=True).stdout
    stream = json.loads(text)["streams"][0]
    return {"codec": stream["codec_name"], "hz": int(stream["sample_rate"]), "canales": stream["channels"]}


def check_audio(found, lang="es"):
    """Para el script con el primer fallo de lo medido en el WAV."""
    name, length, entry, flat = name_of(lang), *(LANGUAGES[lang][k] for k in ("length", "entry", "flat"))

    def stop(why):
        raise SystemExit(f"{name}: {why}")
    if abs(found["segundos"] - length) > 0.0005:
        stop(f"dura {found['segundos']} s y tienen que ser {length}")
    if found["formato"] != {"codec": "pcm_s24le", "hz": 48000, "canales": 2}:
        stop(f"el formato es {found['formato']} y tiene que ser de 48 kHz, 24 bits y estéreo")
    if abs(found["lufs"] - voz.LUFS) > 0.3:
        stop(f"sale a {found['lufs']} LUFS y tienen que ser {voz.LUFS} ±0,3")
    if found["pico"] > voz.PEAK:
        stop(f"el pico es {found['pico']} dBTP y el máximo son {voz.PEAK}")
    marks = found["marcas"]
    quiet = found["silencio_inicial_s"]
    if quiet is None or quiet[0] > 0.001 or quiet[1] < entry - 0.05:
        stop(f"no hay silencio antes de {entry} s: {quiet}")
    for key in ("s_en_los_eventos", "s_medido_en_el_audio"):
        if abs(marks["entra"][key] - entry) > voz.SLACK:
            stop(f"la música entra en {marks['entra'][key]} s y tenía que entrar en {entry}")
    voz.check_marks(name, {k: marks[k] for k in ("se_abre", "voz_acabada")})
    if abs(found["escalon_en_la_marca_que_no_sube_db"]) > FLAT_DB:
        stop(f"en {flat} s hay un escalón de {found['escalon_en_la_marca_que_no_sube_db']} dB")
    if found["huecos"]:
        stop(f"huecos de {voz.GAP_S} s o más: {found['huecos']}")
    if not RISE[0] <= found["subida_en_la_marca_lu"] <= RISE[1]:
        stop(f"en la marca sube {found['subida_en_la_marca_lu']} LU y tiene que subir entre {RISE[0]} y {RISE[1]}")


def gaps_after_entry(quiet, lang="es"):
    """Los huecos, sin contar el silencio de antes de la entrada."""
    return [(a, b) for a, b in quiet if b > LANGUAGES[lang]["entry"] + voz.SLACK]


def check_folder(out, lang="es"):
    """No pisa la ficha de otra cosa."""
    path = Path(out) / "fuentes.json"
    if not path.exists():
        return
    try:
        ours = json.loads(path.read_text())["pieza"] == name_of(lang)
    except (ValueError, KeyError, TypeError):
        ours = False
    if not ours:
        raise SystemExit(f"{path} no es la ficha de esta pieza: elige otra carpeta en --salida")


def make(base, out, video, encargo=ENCARGO, lang="es"):
    order = read_order(encargo, lang)                      # la puerta, antes que nada
    t, name, piece = LANGUAGES[lang], name_of(lang), piece_of(lang)
    length = t["length"]
    video = voz.check_video(video, video_seconds(lang))
    sonido.check_outside_repo(out)
    check_folder(out, lang)
    found = problems(base)
    if found:
        raise SystemExit("No se puede tocar; instálalo como dice motor/muestreado.md:\n- " + "\n- ".join(found))
    base, out = Path(base).resolve(), Path(out).resolve()
    (base / "trabajo/voz").mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(dir=base / "trabajo/voz"))
    here = Path(__file__).resolve().parent
    mounts = [x for f in ("sonido.py", "arreglos.py", "voz.py", "presentacion.py") for x in ("-v", f"{here / f}:/{f}:ro")]
    out.mkdir(parents=True, exist_ok=True)
    try:
        film = Path(shutil.copy(video, work / "borrador.mp4"))          # copia propia: puede sobrescribirse mientras se trabaja
        voz.check_video(film, video_seconds(lang))
        picture, voice = work / "imagen.mp4", work / "voz.wav"
        arreglos.ffmpeg("-ss", voz.LEAD, "-i", film, "-map", "0:a:0", "-t", length, "-ar", sonido.RATE, "-ac", 2, "-c:a", "pcm_f32le", voice)
        voz.check_voice_end(voz.speech(voz.silences(voice, sonido.loudness(voice)["lufs"] - 25, 0.25, length), length), t["free"])
        subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{base}:{base}:ro", "-v", f"{work}:{work}", *mounts, sonido.IMAGE, "python3", "-I",
                        "/presentacion.py", "dentro", "--base", str(base), "--trabajo", str(work), "--idioma", lang], check=True)
        report = json.loads((work / "medidas.json").read_text())
        arreglos.ffmpeg("-ss", voz.LEAD, "-i", film, "-map", "0:v:0", "-t", length, "-c:v", "libx264", "-preset", "fast", "-crf", 20, "-pix_fmt", "yuv420p", picture)
        raised, gain, before = raise_mark(work / f"{name}.f32.wav", work, lang)
        with tempfile.TemporaryDirectory(dir=out, prefix=".nuevas-") as folder:
            new = Path(folder)
            wav, mp3 = new / f"{name}.wav", new / f"{name}.mp3"
            arreglos.ffmpeg("-i", raised, "-af", f"volume={voz.LUFS - sonido.loudness(raised)['lufs']:.3f}dB:precision=double", "-ar", sonido.RATE,
                            "-c:a", "pcm_s24le", wav)
            arreglos.ffmpeg("-i", wav, "-c:a", "libmp3lame", "-b:a", "320k", mp3)
            final = sonido.loudness(wav)
            silent = voz.silences(wav, SILENCE_DB, voz.GAP_S, length)          # silencio de verdad, no un hueco
            measured = {"silencio_inicial_s": silent[0] if silent else None, "segundos": sonido.seconds_of(wav), "formato": format_of(wav), **final, "marcas": report["marcas"],
                        "escalon_en_la_marca_que_no_sube_db": report["escalon_en_la_marca_que_no_sube_db"],
                        "huecos": gaps_after_entry(voz.silences(wav, final["lufs"] - voz.GAP_DB, voz.GAP_S, length), lang),
                        "subida_en_la_marca_lu": rise_at_mark(wav, work, lang)}
            check_audio(measured, lang)
            mixed = voz.mix_with_voice(voice, wav, work, work / "mezcla.wav", MARGIN, length=length, free=t["free"])
            for sound, kind in ((work / "mezcla.wav", "con-voz"), (wav, "sola")):
                arreglos.ffmpeg("-i", picture, "-i", sound, "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "384k", "-t", length,
                                "-movflags", "+faststart", new / f"{name}-{kind}.mp4")
            together = sonido.loudness(new / f"{name}-con-voz.mp4")
            voz.check_mix(name, mixed, together, MARGIN)
            card = {"pieza": name, "encargo": ID, "creditos": arreglos.CREDIT,
                    "que_es": f"La pieza entera en {t['idioma']}. No está aprobada: nadie la ha oído todavía y las cifras son hechos, no calidad.",
                    "nace_de": order["muestra"], "fuente": {**voz.WORKS["voz-4"], "obra": "Preludio en do mayor, BWV 846, compases 1-3, 1-11, 15-19, 1-4 y 35"},
                    "compases": BARS, "partes": [dict(zip(("voz", "instrumento", "db", "posicion"), p)) for p in piece["partes"]], "tempo": tempo(lang),
                    "cadena": {"interprete": "sfizz_render 1.2.3", "semilla": voz.SEED, "sala_db": piece["sala"], "limitador_de_la_musica": "no hay",
                               "fundido_s": [round(length - voz.FADE_S, 2), length],
                               "subida_en_la_marca": {"db": gain, "desde_s": round(t["open"] - RAMP_BEFORE, 2), "hasta_s": round(t["open"] - RAMP_BEFORE + RAMP_S, 2), "lu_sin_ella": before},
                               "por_instrumento": {n: {k: sonido.INSTRUMENTS[n][k] for k in ("banco", "corte", "eq", "ataque", "caida")} for n in voz.SPAN}},
                    "bancos": sonido.BANKS, **measured,
                    "con_voz": {**mixed, "lufs": together["lufs"], "pico": together["pico"]},
                    "borrador": {"archivo": video.name, "desde_s": voz.LEAD, "hasta_s": video_seconds(lang), "sha256": hashlib.sha256(film.read_bytes()).hexdigest()},
                    **{k: v for k, v in report.items() if k not in measured},
                    "sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(new.iterdir())}}
            (new / "fuentes.json").write_text(json.dumps(card, ensure_ascii=False, indent=1) + "\n")
            (out / "fuentes.json").unlink(missing_ok=True)      # la ficha vieja fuera antes, y la nueva la última
            for path in sorted(new.iterdir(), key=lambda p: p.name == "fuentes.json"):
                path.replace(out / path.name)
        return card
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("orden", choices=("comprobar", "hacer", "dentro"))
    parser.add_argument("--base", default=str(sonido.BASE))
    parser.add_argument("--salida")
    parser.add_argument("--video")
    parser.add_argument("--trabajo")
    parser.add_argument("--idioma", choices=tuple(LANGUAGES), default="es")
    args = parser.parse_args(argv)
    sonido.INSTRUMENTS.update(voz.VARIANTS)
    if args.orden == "dentro":
        inside(args.base, args.trabajo, args.idioma)
        return 0
    if args.orden == "comprobar":
        read_order(lang=args.idioma)
        found = problems(args.base)
        print("\n".join(found) or "Está todo: el encargo, la Dirección, la obra, los bancos y sus muestras.")
        return 1 if found else 0
    if not args.salida or not args.video:
        parser.error("hacer necesita --salida y --video")
    card = make(args.base, args.salida, args.video, lang=args.idioma)
    print(json.dumps({k: card[k] for k in ("segundos", "formato", "lufs", "pico", "lra", "marcas", "escalon_en_la_marca_que_no_sube_db", "huecos",
                                            "subida_en_la_marca_lu", "con_voz", "cadena", "final_de_cada_parte_db")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
