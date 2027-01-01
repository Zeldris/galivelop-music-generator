"""La pieza entera de GVTerm, sin los bancos: las ocho escenas, el Encargo, la elección de la persona y el texto de la guía."""
import array
import contextlib
import hashlib
import json
import math
import shutil
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import arreglos  # noqa: E402
import direccion  # noqa: E402
import eco  # noqa: E402
import encargo  # noqa: E402
import gvterm  # noqa: E402
import gvterm_entera as entera  # noqa: E402
import sonido  # noqa: E402

APPROVED = "f5ae27420d94f9d833c2f33f103dfd67169bf22aa4da188653376e9475925ee9"    # las notas tocadas de la pieza que aprobó la persona (Q-101)
SCRIPT = [{"ve": [["uno: 1", 0], ["dos, 'dos'", 4]], "voz": f"frase: {i}"} for i in range(8)]
SCRIPT_BEATS = [{"ve": [["a", 0], ["b", 2 * bars]], "voz": "x"} for _, bars, _ in entera.STORY]     # a mitad de cada escena


class Music(unittest.TestCase):
    def test_what_is_written_is_valid_and_opens_like_the_sample(self):
        entera.check_music()
        self.assertEqual({voice for voice, *_ in entera.PIECE["partes"]}, set(entera.MUSIC))
        sample = gvterm.SAMPLES[entera.SAMPLE]["musica"]
        for voice in entera.MUSIC:
            with self.subTest(voice):
                self.assertEqual(*(sorted(n for n in music[voice] if n[1] < 16) for music in (entera.MUSIC, sample)))

    def test_a_note_outside_its_scene_or_a_lost_motif_is_refused(self):
        def changed(index, voice, change):
            name, bars, notes = entera.STORY[index]
            return [*entera.STORY[:index], (name, bars, {**notes, voice: change(notes[voice])}), *entera.STORY[index + 1:]]
        with mock.patch.object(entera, "STORY", changed(1, "bajo", lambda n: [*n, (43, 12, 1)])), self.assertRaisesRegex(ValueError, "se-pierde, bajo: .*fuera de su escena"):
            entera.check_music()
        for beat in entera.MOTIF_AT:
            broken = {**entera.MUSIC, "canto": [(57, *n[1:]) if n[1] == beat - 1.5 else n for n in entera.MUSIC["canto"]]}
            with self.subTest(beat), mock.patch.object(entera, "MUSIC", broken), self.assertRaisesRegex(ValueError, f"motivo de la entrada no abre la escena del pulso {beat}"):
                entera.check_music()

    def test_the_brief_asks_for_this_music(self):
        piece = encargo.load(entera.SHEET.with_name("P-knz35d.encargo.json"))["piezas"][entera.NAME]
        self.assertEqual((piece["segundos"], piece["uso"], piece["familia"]), (entera.SECONDS, "bajo-voz", "camara"))
        self.assertEqual({name: mark["s"] for name, mark in piece["marcas"].items()},
                         {name: gvterm.seconds(start) for start, (name, *_) in zip(entera.SCENES[1:], entera.STORY[1:])})

    def test_it_is_not_made_without_passing_the_gate(self):
        good = json.loads(entera.SHEET.read_text(encoding="utf-8"))
        choice = good["eleccion"]
        with tempfile.TemporaryDirectory() as folder:
            sheet, log = Path(folder) / "h.json", Path(folder) / "log.jsonl"
            entry = {"encargo": "P-knz35d", "veredicto": "elegida", "ambito": "prueba", **choice}

            def check(content, listened=entry):
                sheet.write_text(json.dumps(content))
                log.write_text(json.dumps(listened) + "\n")
                with mock.patch.object(entera, "SHEET", sheet), mock.patch.object(direccion, "LOG", log):
                    entera.check_choice()
            check(good)
            other = {**choice, "muestra": "gvterm-1-paso"}
            for content, listened, why in (
                    ({**good, "muestras": good["muestras"][1:]}, entry, "hacen falta 2 muestras"), ({**good, "id": "P-otra"}, entry, "`id` tiene que ser"),
                    ({**good, "eleccion": None}, entry, "eleccion"), ({**good, "eleccion": {"muestra": entera.SAMPLE}}, entry, "eleccion"),
                    ({**good, "eleccion": {**choice, "palabras": "otra cosa"}}, entry, "no coincide con el registro"),
                    ({**good, "eleccion": other}, {**entry, **other}, "la elegida es «gvterm-1-paso»")):
                with self.subTest(why), self.assertRaisesRegex(SystemExit, why):
                    check(content, listened)


SPOKEN = {"es": [9.58, 4.31, 7.95, 6.84, 5.55, 7.13, 3.09, 2.19], "en": [10.62, 4.70, 8.91, 8.84, 5.71, 8.07, 3.73, 2.64]}    # s, medidos en la locución


class Voice(unittest.TestCase):
    def test_the_approved_piece_does_not_change(self):
        played = [sorted(gvterm.perform(entera.MUSIC, entera.SCENES).items()), entera.PIECE["partes"], entera.PIECE["sala"], entera.SECONDS]
        self.assertEqual(hashlib.sha256(json.dumps(played).encode()).hexdigest(), APPROVED)

    def test_each_language_fits_its_scenes_and_the_brief(self):
        pieces = encargo.load(entera.SHEET.with_name("P-knz35d.encargo.json"))["piezas"]
        for language, spoken in SPOKEN.items():
            with self.subTest(language):
                plan, piece = entera.version(spoken), pieces[f"{entera.NAME}-{language}"]
                self.assertEqual(piece["segundos"], gvterm.seconds(plan["fin"]))
                self.assertEqual([m["s"] for m in piece["marcas"].values()], [gvterm.seconds(b) for b in plan["escenas"][1:]])
                self.assertEqual(list(piece["marcas"]), [name for name, *_ in entera.STORY[1:]])

    def test_a_phrase_longer_than_its_scene_or_a_total_out_of_range_is_refused(self):
        plan = entera.version(SPOKEN["es"])
        long = {**plan, "duran": [plan["duran"][0], plan["duran"][1] + 0.5, *plan["duran"][2:]]}
        with self.assertRaisesRegex(ValueError, "se-pierde: la frase.*se sale de su escena"):
            entera.check_version(long)
        with mock.patch.object(entera, "TOTAL", (60, 64)), self.assertRaisesRegex(ValueError, "dura 65 s y se piden de 60 a 64"):
            entera.check_version(plan)
        with self.assertRaisesRegex(ValueError, "cifras: no hay música escrita para 7 compases"):
            entera.version([15.0, *SPOKEN["es"][1:]])

    def test_the_silence_around_a_phrase_is_left_out(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "f.wav"
            with wave.open(str(path), "wb") as file:
                file.setparams((1, 2, 1000, 0, "NONE", ""))
                file.writeframes(array.array("h", [0] * 500 + [3000] * 1000 + [0] * 300).tobytes())
            self.assertEqual(entera.spoken_span(path), (0.5, 1.5))

    def test_noise_before_a_phrase_is_not_speech_but_its_soft_attack_is(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "f.wav"
            # Ruido a -43 dBFS, un hueco, un ataque flojo (-44) pegado al habla (-21), y una cola floja.
            samples = [230] * 300 + [0] * 200 + [200] * 100 + [3000] * 1000 + [100] * 100 + [0] * 200 + [230] * 100
            with wave.open(str(path), "wb") as file:
                file.setparams((1, 2, 1000, 0, "NONE", ""))
                file.writeframes(array.array("h", samples).tobytes())
            self.assertEqual(entera.spoken_span(path), (0.5, 1.7))
            with wave.open(str(path), "wb") as file:
                file.setparams((2, 2, 1000, 0, "NONE", ""))
                file.writeframes(array.array("h", samples).tobytes())
            with self.assertRaisesRegex(SystemExit, "16 bits mono"):
                entera.spoken_span(path)

    def test_a_variant_keeps_the_ends_of_its_scene_and_has_no_empty_or_repeated_bar(self):
        def bars(notes, count):
            return [sorted((voice, p, beat - 4 * bar, n) for voice, line in notes.items() for p, beat, n in line if 4 * bar <= beat < 4 * bar + 4) for bar in range(count)]
        for name, count in entera.VARIANTS:
            with self.subTest(name=name, count=count):
                index = [scene for scene, *_ in entera.STORY].index(name)
                own, new = bars(entera.STORY[index][2], entera.STORY[index][1]), bars(entera.scene_notes(index, count), count)
                self.assertEqual((new[0], new[-1]), (own[0], own[-1]))
                self.assertTrue(all(new))
                self.assertEqual(len({json.dumps(bar) for bar in new}), count)


def tone(path, seconds, amplitude, sounding):
    """WAV mono de 16 bits a 997 Hz que suena en los tramos `sounding`."""
    samples = [round(amplitude * math.sin(2 * math.pi * 997 * i / gvterm.RATE)) if any(a <= i / gvterm.RATE < b for a, b in sounding) else 0
               for i in range(round(seconds * gvterm.RATE))]
    with wave.open(str(path), "wb") as file:
        file.setparams((1, 2, gvterm.RATE, 0, "NONE", ""))
        file.writeframes(array.array("h", samples).tobytes())
    return path


def stereo(path):
    """Como las pistas: estéreo de 24 bits."""
    out = path.with_name(f"{path.stem}-24.wav")
    arreglos.ffmpeg("-i", path, "-ac", 2, "-c:a", "pcm_s24le", out)
    return out


def left(path):
    """El canal izquierdo, en 16 bits."""
    raw = path.with_name(f"{path.stem}-s16.wav")
    arreglos.ffmpeg("-i", path, "-af", "pan=mono|c0=c0", "-c:a", "pcm_s16le", raw)
    with wave.open(str(raw)) as file:
        return array.array("h", file.readframes(file.getnframes()))


@unittest.skipUnless(shutil.which("ffmpeg"), "sin ffmpeg")
class Mounting(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder)

    def test_each_phrase_sounds_whole_at_its_second(self):
        files = [tone(self.folder / f"{i}.wav", 1.8, 8000, [(0.5, 1.5)]) for i in range(2)]
        out = self.folder / "voz.wav"
        entera.place_voice(files, [entera.spoken_span(p) for p in files], {"frases": [1.0, 3.0], "fin": 8}, out)
        heard = left(out)
        self.assertEqual(len(heard), 5 * gvterm.RATE)
        sounding = [i / gvterm.RATE for i in range(0, len(heard), 480) if max(map(abs, heard[i:i + 480])) > 500]
        self.assertEqual([round(t, 2) for t in sounding], [round(at + i / 100, 2) for at in (1, 3) for i in range(100)])
        for edge in (1.0, 1.99, 3.0, 3.99):         # entera: ni el ataque ni el final se quedan en la rampa
            start = round(edge * gvterm.RATE)
            self.assertGreater(max(heard[start:start + 480]), 5500, edge)      # 8000, 3 dB menos al repartirlo en dos canales

    def test_the_music_stays_under_the_voice_by_what_the_brief_asks(self):
        pieces = encargo.load(entera.SHEET.with_name("P-knz35d.encargo.json"))["piezas"]
        self.assertEqual({piece["lu_bajo_la_voz"] for piece in pieces.values()}, {entera.under_voice()})
        voice = stereo(tone(self.folder / "voz.wav", 6, 6000, [(1, 5)]))
        music = stereo(tone(self.folder / "musica.wav", 6, 12000, [(0, 6)]))
        out = self.folder / "mezcla.wav"
        levels = entera.mix(music, voice, entera.under_voice(), out)
        up = 10 ** (levels["mezcla_db"] / 20)
        said, mixed = left(voice), left(out)
        span = range(2 * gvterm.RATE, 4 * gvterm.RATE)
        under = [mixed[i] / up - said[i] for i in span]
        self.assertAlmostEqual(10 * math.log10(sum(said[i] ** 2 for i in span) / sum(v * v for v in under)), entera.under_voice(), delta=0.5)

    def test_a_mix_off_its_volume_or_peak_is_refused(self):
        for bad in ({"lufs": -20, "lra": 3, "pico": -1.0}, {"lufs": -19, "lra": 3, "pico": -3}):
            loose, out = {"lufs": -24, "lra": 3, "pico": -12}, self.folder / "gvterm-es-mezcla.wav"
            with self.subTest(bad), mock.patch.object(entera.eco, "read_pcm", lambda _: b""), mock.patch.object(entera.montaje, "speech", lambda *_: []), \
                    mock.patch.object(entera.montaje, "loudness", lambda *_: -20), mock.patch.object(entera.arreglos, "ffmpeg", lambda *a: Path(a[-1]).touch()), \
                    mock.patch.object(entera.sonido, "loudness", side_effect=[loose, bad]), self.assertRaisesRegex(SystemExit, "gvterm-es-mezcla: .*fuera de -16.0 LUFS"):
                entera.mix(self.folder / "m.wav", self.folder / "v.wav", 15, out)

    def test_the_card_is_completed_only_with_the_locution_it_was_made_with(self):
        voice, out = self.folder / "voz", self.folder / "salida"
        (voice / "es").mkdir(parents=True)
        (out / "pistas").mkdir(parents=True)
        files = [tone(voice / "es" / f"{i:02}.wav", length + 0.5, 8000, [(0.25, 0.25 + length)]) for i, length in enumerate(SPOKEN["es"], 1)]
        spans = [entera.spoken_span(p) for p in files]
        said = out / "pistas/gvterm-es-voz.wav"
        entera.place_voice(files, spans, entera.version([b - a for a, b in spans]), said)
        for name in ("gvterm-es.wav", "gvterm-es-mezcla.wav"):
            (out / "pistas" / name).write_bytes(name.encode())
        card = {"versiones": {"es": {"muestras_de_banco": {"piano": ["salamander/Samples/A3v2.flac"], "arpa": ["vcsl/a/b.wav"]}}}}
        (out / "fuentes.json").write_text(json.dumps(card))
        before = {p.name: p.read_bytes() for p in (out / "pistas").iterdir()}
        entera.complete(out, voice)
        done = json.loads((out / "fuentes.json").read_text())
        self.assertEqual({p.name: p.read_bytes() for p in (out / "pistas").iterdir()}, before)
        self.assertEqual((done["licencia"], done["pulsos_por_minuto"], list(done["bancos"])), (entera.LICENCE, 96, ["salamander", "vcsl"]))
        one = done["versiones"]["es"]
        self.assertEqual(one["sha256"], {part: hashlib.sha256((out / f"pistas/gvterm-es{end}.wav").read_bytes()).hexdigest()
                                         for part, end in (("musica", ""), ("voz", "-voz"), ("mezcla", "-mezcla"))})
        self.assertEqual(one["locucion"], {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files})
        tone(files[0], SPOKEN["es"][0] + 0.5, 4000, [(0.25, 0.25 + SPOKEN["es"][0])])
        written = (out / "fuentes.json").read_bytes()
        with self.assertRaisesRegex(SystemExit, "no es la de"):
            entera.complete(out, voice)
        self.assertEqual((out / "fuentes.json").read_bytes(), written)


class Voiced(unittest.TestCase):
    """`locucion` de punta a punta, con dobles en lo que toca, mide o codifica."""

    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder)
        for language in entera.LANGUAGES:
            (self.folder / "voz" / language).mkdir(parents=True)
            for i in range(1, 9):
                (self.folder / "voz" / language / f"{i:02}.wav").touch()
        (self.folder / "base").mkdir()
        self.lengths = {language: iter(spoken) for language, spoken in SPOKEN.items()}
        self.inside = mock.Mock(side_effect=self.render)

    def render(self, command, **_):
        work = Path(command[command.index("--trabajo") + 1])
        for language in entera.LANGUAGES:
            (work / f"gvterm-{language}.json").write_text('{"muestras_de_banco": {"piano": ["salamander/Samples/A3v2.flac"]}}')

    def run_it(self, loudness=None):
        def written(*args):
            Path(args[-1]).write_bytes(b"")

        def placed(*args):
            args[-1].write_bytes(b"voz")

        def mixed(*args):
            args[-1].write_bytes(b"mezcla")
            return {}
        seen = {"segundos": []}

        def pcm(path):
            return bytes(round(gvterm.seconds(entera.version(SPOKEN["es" if path.name == "gvterm-es.wav" else "en"])["fin"]) * gvterm.RATE) * 6)
        fakes = [(entera, "check_choice", mock.Mock()), (entera.sonido, "check_outside_repo", mock.Mock()), (entera.gvterm, "problems", mock.Mock(return_value=[])), (entera, "read_text", mock.Mock(return_value=SCRIPT_BEATS)),
                 (entera, "spoken_span", lambda path: (0.25, 0.25 + next(self.lengths[path.parent.name]))), (entera.subprocess, "run", self.inside),
                 (entera.sonido, "loudness", mock.Mock(return_value=loudness or {"lufs": -20, "lra": 3, "pico": -3})),
                 (entera.sonido, "shared_gain", mock.Mock(return_value=(-20, {"es": 0, "en": 0}))), (entera.arreglos, "ffmpeg", written), (entera.eco, "read_pcm", pcm),
                 (entera, "place_voice", mock.Mock(side_effect=placed)), (entera, "mix", mock.Mock(side_effect=mixed)), (entera, "guide", mock.Mock()), (entera.eco, "FONT", Path(__file__))]
        with contextlib.ExitStack() as stack:
            for target, name, fake in fakes:
                seen[name] = stack.enter_context(mock.patch.object(target, name, fake))
            entera.voiced(self.folder / "base", self.folder / "salida", self.folder / "voz")
        return seen

    def test_voice_table_and_picture_follow_the_plan_of_each_language(self):
        seen = self.run_it()
        table = json.loads((self.folder / "salida/tiempos.json").read_text())
        for number, language in enumerate(entera.LANGUAGES):
            with self.subTest(language):
                spoken = [(0.25 + length) - 0.25 for length in SPOKEN[language]]      # lo que sale de las dos puntas del doble
                plan = entera.version(spoken)
                said, mixed, picture = (seen[name].call_args_list[number].args for name in ("place_voice", "mix", "guide"))
                self.assertEqual(said[2], plan)
                self.assertEqual(mixed[2], 15)
                self.assertEqual(picture[3], plan)
                self.assertEqual(picture[0], entera.scene_script(SCRIPT_BEATS, plan))
                self.assertEqual(table[language]["segundos"], gvterm.seconds(plan["fin"]))
                for scene, start, at, length in zip(table[language]["escenas"], plan["escenas"], plan["frases"], spoken):
                    self.assertEqual([scene[k] for k in ("empieza_s", "frase_empieza_s", "frase_acaba_s", "archivo_sin_cortar_empezaria_s")],
                                     [round(v, 3) for v in (gvterm.seconds(start), at, at + length, at - 0.25)])

    def test_the_card_says_licence_banks_tempo_and_fingerprints(self):
        self.run_it()
        card = json.loads((self.folder / "salida/fuentes.json").read_text())
        self.assertEqual((card["licencia"], card["pulsos_por_minuto"], list(card["bancos"])), (entera.LICENCE, 96, ["salamander"]))
        for language in entera.LANGUAGES:
            self.assertEqual(card["versiones"][language]["sha256"]["mezcla"], hashlib.sha256(b"mezcla").hexdigest())
            self.assertEqual(len(card["versiones"][language]["locucion"]), 8)

    def test_music_off_its_volume_or_peak_is_refused_and_nothing_is_left(self):
        for bad in ({"lufs": -20, "lra": 3, "pico": -2}, {"lufs": -21, "lra": 3, "pico": -3}):
            self.lengths = {language: iter(spoken) for language, spoken in SPOKEN.items()}
            with self.subTest(bad), self.assertRaisesRegex(SystemExit, "gvterm-es: .*fuera de -20.0 LUFS"):
                self.run_it(bad)
            self.assertFalse((self.folder / "salida").exists())

    def test_the_distance_under_the_voice_is_read_from_the_brief(self):
        brief = json.loads(entera.BRIEF.read_text(encoding="utf-8"))
        for name in ("gvterm-es", "gvterm-en"):
            brief["piezas"][name]["lu_bajo_la_voz"] = 18
        other = self.folder / entera.BRIEF.name
        other.write_text(json.dumps(brief))
        with mock.patch.object(entera, "BRIEF", other):
            seen = self.run_it()
        self.assertEqual([call.args[2] for call in seen["mix"].call_args_list], [18, 18])
        self.assertEqual(json.loads((self.folder / "salida/fuentes.json").read_text())["musica_lu_bajo_la_voz"], 18)

    def test_the_words_on_screen_stretch_and_shrink_with_their_scene(self):
        plan = entera.version(SPOKEN["es"])
        for scene, (_, own, _), count in zip(entera.scene_script(SCRIPT_BEATS, plan), entera.STORY, plan["compases"]):
            self.assertEqual(scene["ve"], [["a", 0], ["b", 2 * count / own * own]])

    def test_a_folder_with_other_things_is_refused_before_playing(self):
        (self.folder / "salida").mkdir()
        (self.folder / "salida/ajeno.txt").touch()
        with self.assertRaisesRegex(SystemExit, "no son de esta orden"):
            self.run_it()
        self.inside.assert_not_called()


class Guide(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder)

    def test_a_text_inside_the_repo_or_incomplete_is_refused_without_saying_it(self):
        with self.assertRaisesRegex(SystemExit, "dentro del repo"):
            entera.read_text(Path(entera.__file__).with_name("texto.json"))
        path = self.folder / "t.json"
        path.write_text(json.dumps(SCRIPT[1:]))
        with self.assertRaisesRegex(SystemExit, "lista de 8 escenas"):
            entera.read_text(path)
        for bad in ({"ve": [["secreto", 99]], "voz": "a"}, {"ve": [], "voz": "secreto"}, {"ve": [["secreto", 0]], "voz": " "}, {"voz": "secreto"}, "secreto"):
            path.write_text(json.dumps([*SCRIPT[:2], bad, *SCRIPT[3:]]))
            with self.subTest(bad), self.assertRaisesRegex(SystemExit, "la escena 3 lleva") as caught:
                entera.read_text(path)
            self.assertNotIn("secreto", str(caught.exception))
        path.write_text(json.dumps(SCRIPT))
        self.assertEqual(entera.read_text(path), SCRIPT)

    def test_the_picture_of_a_version_follows_its_times(self):
        plan = entera.version(SPOKEN["en"])
        script = entera.scene_script(SCRIPT_BEATS, plan)
        with mock.patch.object(entera.arreglos, "ffmpeg") as ffmpeg:
            entera.guide(script, self.folder, self.folder / "guia.mp4", plan)
        args = ffmpeg.call_args.args
        self.assertEqual(args[args.index("-t") + 1], gvterm.seconds(plan["fin"]))
        texts = {p.read_text(): p for p in (self.folder / "textos").iterdir()}
        graph = args[args.index("-filter_complex") + 1]
        for number, (start, end) in enumerate(zip(plan["escenas"], (*plan["escenas"][1:], plan["fin"])), 1):
            drawn = graph.split(f"textfile='{texts[f'Escena {number} de 8']}'")[1].split("drawtext")[0]
            self.assertIn(f"enable='gte(t,{gvterm.seconds(start)})*lt(t,{gvterm.seconds(end)})'", drawn)

    @unittest.skipUnless(shutil.which("ffmpeg") and eco.FONT.is_file(), "sin ffmpeg o sin la letra")
    def test_the_picture_lasts_what_the_music(self):
        out = self.folder / "guia.mp4"
        entera.guide(SCRIPT, self.folder, out)
        self.assertAlmostEqual(sonido.seconds_of(out), entera.SECONDS, delta=0.05)


if __name__ == "__main__":
    unittest.main()
