"""Pruebas de los huecos, los silencios, las marcas, el final y el aviso de aguda del comprobador; aparte de `test_comprobador.py` para que corran a la vez."""
import contextlib
import io
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import comprobador  # noqa: E402
import encargo  # noqa: E402
import test_comprobador as base  # noqa: E402
from test_comprobador import HEALTHY, PIECE, RATE, bare, mark, piece, samples, setUpModule, tearDownModule, tone, write  # noqa: E402, F401


class Gaps(base.Audio):
    def test_half_a_second_of_nothing(self):
        path = self.wav("hueco", [tone(0, 2, 440, 0.1), tone(2.6, 4, 440, 0.1)], 4)
        self.assertFails(path, bare(segundos=4), "hueco", "0.60 s", "en 2 s")

    def test_shorter_or_declared_is_not_a_gap(self):
        self.assertPasses(self.wav("corto", [tone(0, 2, 440, 0.1), tone(2.4, 3, 440, 0.1)], 3), bare(segundos=3))
        path = self.wav("hueco", [tone(0, 2, 440, 0.1), tone(2.6, 4, 440, 0.1)], 4)
        self.assertPasses(path, bare(segundos=4, silencios=[{"desde_s": 2, "hasta_s": 2.6, "tipo": "cero"}]))

    def test_at_the_end_of_a_tail_up_to_one_second(self):
        dies = [tone(0, 2.01, 440, 0.1, fall=(1.5, 1.8, 0.03))]
        self.assertPasses(self.wav("fin_corto", dies, 2.9), bare(segundos=2.9, final="cola"))
        self.assertFails(self.wav("fin_largo", dies, 3.2), bare(segundos=3.2, final="cola"), "hueco: al final", "1.20 s", "en 2 s")

    def test_dying_into_a_declared_tail_counts_only_deeper(self):
        """Lo medido en P-ghffwg: antes de la pausa lo anterior lleva 0,86 s por debajo de L − 36."""
        dying = [tone(0, 1, 440, 0.2), tone(1, 1.8, 440, 0.0008), tone(3, 4, 440, 0.2)]        # a −48 dB del resto
        quiet = [{"desde_s": 1.8, "hasta_s": 3, "tipo": "cola"}]
        path = self.wav("muere", dying, 4)
        found, _ = comprobador.audio_problems(path, bare(segundos=4, silencios=quiet))
        self.assertEqual([line for line in found if "hueco" in line], [], found)
        hole = self.wav("hueco_antes", [tone(0, 1.01, 440, 0.2), tone(3, 4, 440, 0.2)], 4)
        found, _ = comprobador.audio_problems(hole, bare(segundos=4, silencios=quiet))
        self.assertEqual(len(found), 2, found)                  # el hueco, y que lo de antes se corta en seco
        self.assertIn("hueco: 0.79 s sin nada que se oiga fuera de los silencios, en 1.01 s", found)
        self.assertRegex(found[1], r"silencios\[0\].*se corta en seco.*, en 1\.01 s$")

    def test_only_the_last_second_before_a_tail_may_die_that_deep(self):
        path = self.wav("residuo", [tone(0, 1, 440, 0.2), tone(1, 4, 440, 0.0008), tone(5, 6, 440, 0.2)])
        self.assertFails(path, bare(silencios=[{"desde_s": 4, "hasta_s": 5, "tipo": "cola"}]), "hueco", "2.00 s", "en 1 s")

    def test_what_nobody_hears_does_not_fill_a_gap(self):
        mono = samples(4, [tone(0, 2, 440, 0.1), tone(3, 4, 440, 0.1)])
        hum = samples(4, [tone(2, 3, 10, 0.01)])
        level = round(0.01 * 8388607)
        ramp = base.FADE + [1] * (RATE - 2 * len(base.FADE)) + base.FADE[::-1]          # sin ella la continua entra y sale con un clic
        for name, fill in (("grave", hum), ("continua", [0] * (2 * RATE) + [round(level * g) for g in ramp] + [0] * RATE)):
            with self.subTest(name):
                path = write(f"{name}.wav", [a + b for a, b in zip(mono, fill)])
                found, _ = comprobador.audio_problems(path, bare(segundos=4))
                self.assertEqual(len(found), 2 if name == "continua" else 1, found)     # la continua quieta es, además, un microcorte
                self.assertRegex(found[0], r"^hueco: .*fuera de los silencios, en 2(\.0\d*)? s$")

    def test_half_a_second_that_does_not_start_on_the_grid(self):
        path = self.wav("rejilla", [tone(0, 2.004, 440, 0.1), tone(2.499, 4, 440, 0.1)], 4)
        self.assertFails(path, bare(segundos=4), "hueco", "0.49 s", "en 2.01 s")


class Silences(base.Audio):
    def test_zero_silence_has_an_edge_slack_and_no_more(self):
        mono = samples(6, HEALTHY)
        for second in (0.01, 0.99):
            mono[round(second * RATE)] = 1
        self.assertPasses(write("borde.wav", mono), piece())
        mono[RATE // 2] = 1
        self.assertFails(write("sucio.wav", mono), piece(), "silencios[0]", "silencio digital", "en 0.5 s")

    def test_nothing_starts_inside_a_tail(self):
        path = self.wav("entra_en_cola", [*HEALTHY, tone(5.5, 5.7, 880, 0.3, tau=0.03)])
        self.assertFails(path, piece(), "silencios[1]", "empieza algo", "en 5.5 s")

    def test_the_last_blow_at_the_start_of_a_tail_is_allowed_in_its_window(self):
        path = self.wav("ultimo", [*HEALTHY, tone(5.1, 5.3, 880, 0.3, tau=0.03)])
        asked = piece(marcas={**PIECE["marcas"], "ultimo": mark(5, "ataque")})
        self.assertPasses(path, asked)
        self.assertFails(path, piece(), "empieza algo", "en 5.1 s")

    def test_a_tail_that_does_not_die(self):
        path = self.wav("no_muere", [tone(0, 6, 440, 0.1)])
        asked = bare(segundos=6, silencios=[{"desde_s": 3, "hasta_s": 4, "tipo": "cola"}])
        self.assertFails(path, asked, "silencios[0]", "no se ha apagado", "en 3.88 s")

    def test_a_tail_that_grows_again(self):
        swell = (*tone(0, 6, 440, 0.1, rise=(1.7, 2, 0.05), fall=(2.5, 5, 20)), (5, 5.8, 0))
        path = self.wav("crecida", [swell])
        asked = bare(final="cola", silencios=[{"desde_s": 2, "hasta_s": 6, "tipo": "cola"}])
        self.assertFails(path, asked, "silencios[0]", "vuelve a crecer", "en 2.68 s")

    def test_music_cut_dry_where_a_tail_starts_or_inside_it(self):
        for cut in (1.8, 2, 2.4):
            with self.subTest(cut):
                path = self.wav(f"seco_{cut}", [tone(0, cut, 440, 0.1), tone(3, 4, 440, 0.1)], 4)
                asked = bare(segundos=4, silencios=[{"desde_s": 2, "hasta_s": 3, "tipo": "cola"}])
                self.assertFails(path, asked, "silencios[0]", "se corta en seco", f"en {cut:g} s")
        dies = self.wav("se_apaga", [tone(0, 2.6, 440, 0.1, fall=(1.9, 2.5, 0.001)), tone(3, 4, 440, 0.1)], 4)
        self.assertPasses(dies, bare(segundos=4, silencios=[{"desde_s": 2, "hasta_s": 3, "tipo": "cola"}]))

    def test_a_very_dry_last_blow_is_not_a_cut(self):
        """Su ataque sube la media de los 0,1 s de antes de callar, pero al callar ya se ha apagado."""
        asked = bare(segundos=4, marcas={"ultimo": mark(1, "ataque")}, silencios=[{"desde_s": 1, "hasta_s": 2.5, "tipo": "cola"}])
        for tau in (0.015, 0.02):
            with self.subTest(tau):
                parts = [tone(0, 1, 440, 0.1, fall=(0.5, 0.9, 0)), tone(1, 1.8, 880, 0.3, tau=tau), tone(2.5, 4, 440, 0.1)]
                self.assertPasses(self.wav(f"golpe_seco_{tau}", parts, 4), asked)

    def test_a_blow_cut_short_or_between_two_steps_is_a_cut(self):
        for name, parts, second in (("golpe_cortado", [tone(0, 2, 440, 0.1), tone(2, 2.05, 880, 0.3, tau=0.05)], "en 2.05 s"),
                                    ("entre_pasos", [tone(0, 2.005, 440, 0.1)], "en 2.01 s")):
            with self.subTest(name):
                path = self.wav(name, [*parts, tone(3, 4, 440, 0.1)], 4)
                asked = bare(segundos=4, silencios=[{"desde_s": 2.1, "hasta_s": 3, "tipo": "cola"}])
                found, _ = comprobador.audio_problems(path, asked)
                self.assertRegex("\n".join(found), rf"se corta en seco.*, {second}")

    def test_a_loop_that_is_cut_into_its_final_tail(self):
        """La cola que acaba con el audio solo la mira `ending_problems` si el final es `cola`."""
        path = self.wav("bucle_cortado", [tone(0, 3, 440, 0.1)], 4)
        asked = bare(segundos=4, final="bucle", silencios=[{"desde_s": 3, "hasta_s": 4, "tipo": "cola"}])
        self.assertFails(path, asked, "silencios[0]", "se corta en seco", "en 3 s")

    def test_the_final_tail_of_a_longer_audio_reaches_its_end(self):
        path = self.wav("tras_la_cola", [tone(0, 1.5, 440, 0.1, fall=(1, 1.4, 0)), tone(2, 2.03, 440, 0.1)], 2.03)
        asked = bare(segundos=2, margen_s=0.1, final="bucle", silencios=[{"desde_s": 1.5, "hasta_s": 2, "tipo": "cola"}])
        found, _ = comprobador.audio_problems(path, asked)
        self.assertRegex("\n".join(found), r"silencios\[0\]: la cola no se ha apagado.*, en 1\.93 s")

    def test_a_cut_into_a_zero_silence_is_not_of_the_tail_after_it(self):
        path = self.wav("cero_y_cola", [tone(0, 2, 440, 0.1), tone(3, 4, 440, 0.1)], 4)
        quiet = [{"desde_s": 2, "hasta_s": 2.5, "tipo": "cero"}, {"desde_s": 2.5, "hasta_s": 3, "tipo": "cola"}]
        self.assertPasses(path, bare(segundos=4, silencios=quiet))

    def test_the_next_note_may_come_in_the_edge_of_the_tail(self):
        path = self.wav("borde_cola", [tone(0, 1, 440, 0.2, fall=(0.5, 0.9, 0.02)), tone(2.985, 4, 440, 0.2)], 4)
        asked = bare(segundos=4, marcas={"vuelve": mark(3, "ataque")}, silencios=[{"desde_s": 1, "hasta_s": 3, "tipo": "cola"}])
        self.assertPasses(path, asked)

    def test_a_silence_with_nothing_to_look_at_is_a_failure(self):
        path = self.wav("tono4", [tone(0, 4, 440, 0.1)], 4)
        for kind, first, end in (("cero", 2, 2.03), ("cero", 4.2, 5), ("cola", 4.2, 5), ("cola", 2, 2.01)):
            with self.subTest(kind, first=first):
                asked = bare(segundos=5, margen_s=1, silencios=[{"desde_s": first, "hasta_s": end, "tipo": kind}])
                self.assertFails(path, asked, "silencios[0]", "no queda nada que mirar", f"en {first:g} s")

    def test_a_tail_is_measured_inside_the_audio(self):
        path = self.wav("tono53", [tone(0, 5.3, 440, 0.1)], 5.3)
        asked = bare(margen_s=1, silencios=[{"desde_s": 5, "hasta_s": 6, "tipo": "cola"}])
        self.assertFails(path, asked, "silencios[0]", "no se ha apagado", "en 5.2 s")


class Marks(base.Audio):
    def test_attack_says_where_the_nearest_is(self):
        asked = piece(marcas={"golpe": mark(3.2, "ataque")})
        self.assertFails(self.healthy(), asked, "marcas.golpe", "no hay un ataque", "el más cercano está en 2.5 s", "en 3.2 s")

    def test_attack_at_zero_and_at_the_end_of_a_silence(self):
        path = self.wav("desde_cero", [tone(0, 2, 440, 0.2)], 2)
        self.assertPasses(path, bare(segundos=2, marcas={"entra": mark(0, "ataque")}))
        self.assertPasses(self.healthy(), piece(marcas={"entra": mark(1, "ataque", 0.5)}))

    def test_a_window_inside_a_silence_has_nothing_left(self):
        asked = piece(marcas={"tarde": mark(5.5, "ataque")}, silencios=[PIECE["silencios"][0], {"desde_s": 5, "hasta_s": 6, "tipo": "cero"}])
        found, _ = comprobador.audio_problems(self.healthy(), asked)
        self.assertIn("marcas.tarde: su ventana queda entera dentro de un silencio", "\n".join(found))

    def test_a_fade_in_is_not_an_attack(self):
        """Un fundido desde silencio sube 9 dB en 50 ms, pero no deja de crecer; uno de 0,1 s sí es un ataque."""
        asked = bare(segundos=4, marcas={"entra": mark(1, "ataque", 0.3)}, silencios=[{"desde_s": 0, "hasta_s": 1, "tipo": "cero"}])
        for length in (0.5, 2):
            with self.subTest(length):
                path = self.wav(f"fundido_{length}", [tone(1, 4, 440, 0.0002, rise=(1, 1 + length, 1000))], 4)
                self.assertFails(path, asked, "marcas.entra", "no hay un ataque", "en 1 s")
        self.assertPasses(self.wav("fundido_corto", [tone(1, 4, 440, 0.0002, rise=(1, 1.1, 1000))], 4), asked)

    def test_a_soft_attack_that_settles_is_an_attack(self):
        """Como `cita` de P-ghffwg: crece más de 5 dB tras los primeros 50 ms, pero a los 0,3 s ya no."""
        path = self.wav("blando", [tone(1, 4, 440, 0.0002, rise=(1, 1.2, 1000))], 4)
        self.assertPasses(path, bare(segundos=4, marcas={"entra": mark(1, "ataque", 0.3)}, silencios=[{"desde_s": 0, "hasta_s": 1, "tipo": "cero"}]))

    def test_a_masked_blip_is_not_an_attack(self):
        for amp, heard in ((0.006, False), (0.06, True)):          # a −30 y a −10 dB del tono seguido
            with self.subTest(amp):
                path = self.wav(f"pitido_{amp}", [tone(0, 4, 440, 0.2), tone(2, 2.05, 11000, amp)], 4)
                asked = bare(segundos=4, marcas={"suena": mark(2, "ataque")})
                if heard:
                    self.assertPasses(path, asked)
                else:
                    self.assertFails(path, asked, "marcas.suena", "no hay un ataque", "en 2 s")

    def test_a_masked_blip_is_not_a_change_either(self):
        path = self.wav("pitido_cambio", [tone(0, 4, 440, 0.2), tone(2, 2.05, 11000, 0.006)], 4)
        self.assertFails(path, bare(segundos=4, marcas={"suena": mark(2, "cambio")}), "marcas.suena", "ni cambio de nivel", "en 2 s")

    def test_a_change_outside_the_window(self):
        path = self.wav("salto", [tone(0, 2, 440, 0.02), tone(2, 4, 440, 0.2)], 4)
        for second, margin in ((1.7, 0.05), (1.55, 0.2)):
            with self.subTest(second):
                self.assertFails(path, bare(segundos=4, marcas={"gira": mark(second, "cambio", margin)}), "marcas.gira", "ni cambio de nivel", f"en {second} s")
        self.assertPasses(path, bare(segundos=4, marcas={"gira": mark(1.95, "cambio", 0.1)}))

    def test_a_change_inside_a_tail(self):
        path = self.wav("cambia_en_cola", [tone(0, 4, 440, 0.2, rise=(1.7, 2.3, 0.05), fall=(3, 3.8, 0))], 4)
        tail = [{"desde_s": 1, "hasta_s": 4, "tipo": "cola"}]
        self.assertPasses(path, bare(segundos=4, final="cola", marcas={"gira": mark(2.1, "cambio")}, silencios=tail))
        self.assertFails(path, bare(segundos=4, final="cola", marcas={"gira": mark(1.3, "cambio")}, silencios=tail), "marcas.gira", "ni cambio de nivel", "en 1.3 s")

    def test_change_without_change(self):
        asked = piece(marcas={"gira": mark(3.4, "cambio")})
        self.assertFails(self.healthy(), asked, "marcas.gira", "ni cambio de nivel o de timbre", "en 3.4 s")

    def slow(self, name, parts):
        path = self.wav(name, parts, 4)
        asked = bare(segundos=4, marcas={"gira": mark(2, "cambio")})
        self.assertPasses(path, asked)
        self.assertFails(path, bare(segundos=4, marcas={"gira": mark(2, "ataque")}), "no hay un ataque", "en 2 s")

    def test_a_slow_change_of_level_is_a_change(self):
        self.slow("baja", [tone(0, 4, 440, 0.2, fall=(1.7, 2.3, 0.4))])

    def test_a_slow_change_of_timbre_is_a_change(self):
        self.slow("timbre", [tone(0, 4, 440, 0.1, fall=(1.75, 2.25, 0.2)), tone(0, 4, 1760, 0.02, rise=(1.75, 2.25, 5))])

    def test_stays_the_same(self):
        path = self.wav("sube", [tone(0, 3, 440, 0.1), tone(3, 6, 440, 0.13)])
        asked = bare(marcas={"igual": mark(3, "sigue")})
        self.assertFails(path, asked, "marcas.igual", "+2.3 dB", "en 3 s")
        same = self.wav("igual", [tone(0, 6, 440, 0.1)])
        self.assertPasses(same, asked)

    def test_stays_the_same_needs_something_to_compare_with(self):
        self.assertFails(self.healthy(), piece(marcas={"igual": mark(1, "sigue")}), "marcas.igual", "con que comparar", "en 1 s")


class Sharp(base.Audio):
    """El aviso de demasiado aguda: un tono de 200 Hz y otro de 1700, cuya amplitud pone la parte por encima de 600 Hz."""

    def tones(self, high):
        return self.wav(f"agudos_{high}", [tone(0, 2, 200, 0.1), tone(0, 2, 1700, high)], 2)

    def run_main(self, high, family="camara", **changes):
        data = {"esquema": encargo.SCHEMA, "id": "P-prueba3", "piezas": {"una": bare(segundos=2, familia=family, **changes)}}
        path = Path(base.FOLDER.name) / "P-prueba3.encargo.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = comprobador.main([str(path), "una", str(self.tones(high))])
        return code, out.getvalue()

    def measured(self, high, family="camara"):
        return self.assertPasses(self.tones(high), bare(segundos=2, familia=family)).get("agudos")

    def test_the_limit(self):
        below, above = self.measured(0.089), self.measured(0.091)
        self.assertTrue(0.46 < below <= 0.47 < above < 0.48, (below, above))
        code, said = self.run_main(0.089)
        self.assertEqual(code, 0, said)
        self.assertNotIn("aguda", said)
        code, said = self.run_main(0.091)
        self.assertEqual(code, 0, said)
        self.assertTrue(said.startswith("vale"), said)
        self.assertIn(f"aviso: aguda: {above:g} de la potencia está por encima de 600 Hz y el tope es 0.47", said)
        self.assertIn("docs/tasks/GVMG-13.md", said)

    def test_it_is_said_with_a_failure_too(self):
        code, said = self.run_main(0.12, marcas={"golpe": mark(1, "ataque")})
        self.assertEqual(code, 1, said)
        self.assertTrue(said.startswith("FALLA"), said)
        self.assertIn("marcas.golpe", said)
        self.assertIn("aviso: aguda:", said)

    def test_only_families_with_approved_music(self):
        warned = {"marca", "clasica", "tambores", "camara", "orquestal", "comedia", "terror"}
        self.assertEqual(set(comprobador.SHARP_FAMILIES), warned)
        for family in encargo.FAMILIES:
            with self.subTest(family):
                share = self.measured(0.12, family)
                if family in warned:
                    self.assertGreater(share, comprobador.SHARP_SHARE)
                else:
                    self.assertIsNone(share)
        code, said = self.run_main(0.12, "ambientes")
        self.assertEqual(code, 0, said)
        self.assertNotIn("aguda", said)

    def test_a_mute_piece_has_nothing_to_measure(self):
        self.assertIsNone(comprobador.high_share(comprobador.Levels([[0.0] * (len(comprobador.BANDS) + 2)] * 100, -70)))
        found, measures = comprobador.audio_problems(write("mudo.wav", [0] * (2 * RATE)), bare(segundos=2, familia="camara"))
        self.assertIn("todas las muestras son 0", found[0])
        self.assertNotIn("agudos", measures)


class Ending(base.Audio):
    def test_a_tail_that_is_cut(self):
        path = self.wav("cortado", [tone(0, 2, 440, 0.1)], 2)
        self.assertFails(path, bare(segundos=2, final="cola"), "final: pide cola y acaba sonando", "en 2 s")
        for seconds in (2.02, 2.9):
            with self.subTest(seconds):
                path = self.wav(f"en_seco_{seconds}", [tone(0, 2, 440, 0.1)], seconds)
                self.assertFails(path, bare(segundos=seconds, final="cola"), "final: pide cola y se corta en seco", "en 2 s")
        faded = self.wav("fundido", [tone(0, 2, 440, 0.1, tau=0.2)], 2)
        self.assertPasses(faded, bare(segundos=2, final="cola"))

    def test_cut_and_loop_must_sound_at_the_end_and_at_the_start(self):
        late = self.wav("tarde", [tone(0.3, 2, 440, 0.1)], 2)
        self.assertPasses(late, bare(segundos=2, final="corte"))
        found, _ = comprobador.audio_problems(late, bare(segundos=2, final="bucle"))
        self.assertEqual(len(found), 2, found)                  # además, pegado el final al principio el sonido cae de golpe
        self.assertEqual(found[0], "final: pide bucle y el principio no suena, en 0 s")
        self.assertRegex(found[1], r"^costura: en la unión el sonido cae .*, en 2 s$")
        early = self.wav("pronto", [tone(0, 1.7, 440, 0.1)], 2)
        self.assertFails(early, bare(segundos=2, final="corte"), "el final no suena", "en 1.9 s")

    def test_a_loop_may_have_a_declared_silence_at_its_edges(self):
        path = self.wav("bucle", [tone(0.5, 1.5, 440, 0.1)], 2)
        first, last = {"desde_s": 0, "hasta_s": 0.5, "tipo": "cero"}, {"desde_s": 1.5, "hasta_s": 2, "tipo": "cero"}
        self.assertPasses(path, bare(segundos=2, final="bucle", silencios=[first, last]))
        found, _ = comprobador.audio_problems(path, bare(segundos=2, final="bucle", silencios=[first]))
        self.assertIn("final: pide bucle y el final no suena, en 1.9 s", found)

    def test_a_loop_a_bit_longer_than_asked_keeps_its_final_silence(self):
        path = self.wav("bucle_largo", [tone(0, 1.5, 440, 0.1)], 2.03)
        asked = bare(segundos=2, margen_s=0.1, final="bucle", silencios=[{"desde_s": 1.5, "hasta_s": 2, "tipo": "cero"}])
        self.assertPasses(path, asked)
        found, _ = comprobador.audio_problems(path, bare(segundos=2, margen_s=0.1, final="bucle"))        # sin declararlo, falla
        self.assertIn("final: pide bucle y el final no suena, en 1.93 s", found)


if __name__ == "__main__":
    unittest.main()
