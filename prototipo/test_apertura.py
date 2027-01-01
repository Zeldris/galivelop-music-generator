"""El montaje de la apertura de Tarkor: los tramos, la automatización por frases, lo que llega de fuera y la carpeta que se sustituye.

Con voz, tormenta y músicas de ruido, sin podman: lo que corre dentro de la imagen se llama aquí mismo. La prueba de humo es la que entra en ella."""
import contextlib
import hashlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import wave
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))     # para correrlo también desde la raíz
import apertura  # noqa: E402
import apertura_tiempos as tiempos  # noqa: E402
import arreglos  # noqa: E402
import defectos  # noqa: E402
import eco  # noqa: E402
import hueste  # noqa: E402
import leyenda  # noqa: E402
import procedencia  # noqa: E402
import sonido  # noqa: E402
from test_direccion import SHEET as COMPLETE, as_repo, heard, make_project  # noqa: E402
from test_marcha import pcm  # noqa: E402

try:
    import numpy as np
    import scipy  # noqa: F401
except ImportError:
    np = None

NAMES = ("una", "otra")
PARTS = apertura.stretches()
PHRASE = [i for i, part in enumerate(PARTS) if part["clase"] == "frase"]
FONTS = [p for p in (eco.FONT, Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")) if p.is_file()]


class Stretches(unittest.TestCase):
    def test_they_cover_the_whole_opening_one_after_another(self):
        self.assertEqual((PARTS[0]["desde"], PARTS[-1]["hasta"]), (0.0, tiempos.SECONDS))
        self.assertTrue(all(a["hasta"] == b["desde"] for a, b in zip(PARTS, PARTS[1:])))
        self.assertEqual([(PARTS[i]["desde"], PARTS[i]["hasta"]) for i in PHRASE], list(tiempos.PHRASES))

    def test_the_gaps_between_paragraphs_are_where_the_music_plays_alone(self):
        spans = [tuple(round(s, 1) for s in p["mide"]) for p in PARTS if p["clase"] == "sola"]
        self.assertEqual(spans, [(5.3, 7.0), (13.5, 15.9), (28.1, 29.0), (35.1, 36.6)])
        self.assertEqual([p["nombre"] for p in PARTS if p["clase"] == "pausa corta"], ["tras la frase 4", "tras la frase 7"])

    def test_from_one_gap_to_the_next_it_grows_and_the_only_top_is_the_end(self):
        for kind in ("sola", "pausa"):
            aims = [apertura.AIMS[p["nombre"]] for p in PARTS if p["clase"] == kind and p["nombre"] != "tras la frase 5"]      # la caída, aparte
            self.assertEqual(aims, sorted(set(aims)))
        self.assertEqual([p["nombre"] for p in PARTS if apertura.AIMS.get(p["nombre"], -99) == max(apertura.AIMS.values())], [PARTS[-1]["nombre"]])

    def test_it_goes_down_before_each_phrase_and_comes_back_after_it(self):
        for (start, end), after in zip(apertura.ramps(PARTS), PARTS[1:]):
            with self.subTest(after["nombre"]):
                if after["clase"] == "frase":
                    self.assertEqual(end, after["desde"])
                    self.assertTrue(0.15 <= round(end - start, 3) <= 0.25)
                else:
                    self.assertEqual(start, after["desde"])
                    self.assertTrue(0.3 <= round(end - start, 3) <= 0.45)
        self.assertTrue(all(a[1] <= b[0] + 1e-9 for a, b in zip(apertura.ramps(PARTS), apertura.ramps(PARTS)[1:])))


@unittest.skipUnless(np, "sin numpy y scipy")
class Signal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        noise = np.random.default_rng(3).standard_normal((apertura.FRAMES, 1)) * 0.05          # un canal: la mitad de cuentas
        cls.t = np.arange(apertura.FRAMES) / apertura.RATE
        cls.noise, cls.bands = noise, apertura.Bands(noise)
        cls.talk = np.roll(cls.noise, 99_999, axis=0) * sum(((cls.t >= a) & (cls.t <= b)) * 1.0 for a, b in tiempos.PHRASES)[:, None]
        cls.said = apertura.powers(apertura.weighted(cls.talk))
        cls.wanted = [None if p["clase"] == "grito" else -20 + apertura.AIMS.get(p["nombre"], apertura.MUSIC[p["clase"]][2]) for p in PARTS]
        cls.wind = [-20 + (apertura.STORM[p["clase"]][2] if p["clase"] in apertura.STORM else apertura.STORM_ELSEWHERE[p["clase"]]) for p in PARTS]

    def measured(self, x, part):
        return apertura.level(apertura.powers(apertura.weighted(x)), part["mide"])

    def test_the_curve_is_flat_inside_a_phrase_and_never_jumps(self):
        values = [-20.0 if i in PHRASE else 0.0 for i in range(len(PARTS))]
        got = apertura.curve(values, PARTS, self.t)
        for start, end in tiempos.PHRASES:
            inside = got[(self.t >= start) & (self.t <= end)]
            self.assertAlmostEqual(float(np.abs(inside + 20).max()), 0, places=6)
        self.assertLess(float(np.abs(np.diff(got)).max()), 20 * np.pi / 2 / (apertura.TIGHT_DOWN_S * apertura.RATE) * 1.01)
        self.assertAlmostEqual(float(got[round(6 * apertura.RATE)]), 0, places=6)

    def test_without_a_cut_the_bands_add_up_to_the_original(self):
        same = self.bands.played([0.0] * len(PARTS), PARTS)
        self.assertLess(float(np.abs(same - self.noise).max()), 1e-12)

    def test_the_middle_band_does_not_move_in_time(self):
        x = np.zeros((apertura.RATE, 1))
        x[20_000] = 1
        got = apertura.banded(x, *apertura.MIDDLE)[:, 0]
        self.assertEqual(int(np.abs(got).argmax()), 20_000)
        self.assertLess(float(np.abs(got[20_000:20_400] - got[20_000:19_600:-1]).max()), 1e-9)      # igual antes que después: fase cero
        sine = np.sin(2 * np.pi * 1000 * np.arange(apertura.RATE) / apertura.RATE)[:, None]
        self.assertLess(float(np.abs(apertura.banded(sine, *apertura.MIDDLE) - sine)[5000:-5000].max()), 1e-3)

    def fit(self, music):
        """La música ajustada con una voz de ruido a unos -16 LUFS: (nivel de cada tramo respecto a la voz, por qué no llegan, dBTP de la mezcla a -16)."""
        talk, said = self.talk, self.said
        voice = apertura.level(said, *tiempos.PHRASES)
        wanted, lows = ([None if a is None else a + 20 + voice + more for a in self.wanted] for more in (0, -5))
        bands = apertura.Bands(music)
        values, short = apertura.fitted(bands, PARTS, wanted, [-99 if a is None else a for a in lows], talk, said)
        played = bands.played(values, PARTS)
        blocks, mix = apertura.powers(apertura.weighted(played)), played + talk
        peak = apertura.true_peak(mix) + apertura.FINAL_LUFS - apertura.integrated(blocks + said)
        return {p["nombre"]: apertura.level(blocks, p["mide"]) - voice for p in PARTS}, short, peak

    def test_a_lone_blow_lowers_its_stretch_and_not_the_two_mixes(self):
        x = self.noise * np.where((self.t > 13.53) & (self.t < 16), 0.05, 1)[:, None]
        at = round(15.2 * apertura.RATE)
        x[at:at + 480] += 0.9 * np.sin(np.linspace(0, 6 * np.pi, 480))[:, None]
        got, short, peak = self.fit(x)
        self.assertEqual(short, {"casi mudos": [], "por su pico": ["tras la frase 5"], "por el final": []})
        self.assertLess(got["tras la frase 5"], 0)
        self.assertAlmostEqual(got["tras la frase 10"], 3, delta=0.1)
        self.assertLessEqual(peak, apertura.MIX_PEAK)

    def test_a_music_that_grows_from_one_stretch_to_the_next_still_grows_and_ends_on_top(self):
        got, short, _ = self.fit(self.noise * (10 ** (0.2 * self.t / 20))[:, None])
        self.assertEqual({tuple(names) for names in short.values()}, {()})
        solo = [got[p["nombre"]] for p in PARTS if p["clase"] == "sola"]
        self.assertTrue(solo[0] < solo[2] < solo[1] < solo[3], solo)
        self.assertEqual(max(got, key=got.get), "tras la frase 10")
        self.assertGreater(got["tras la frase 9"], got["tras la frase 1"] + 3)

    def test_if_the_end_does_not_fit_the_rest_stays_under_it(self):
        x = self.noise.copy()
        at = round(35.8 * apertura.RATE)
        x[at:at + 480] += 0.3 * np.sin(np.linspace(0, 6 * np.pi, 480))[:, None]
        got, short, peak = self.fit(x)
        self.assertEqual(short["por su pico"], ["tras la frase 10"])
        self.assertIn("tras la frase 5", short["por el final"])
        self.assertLess(got["tras la frase 10"], 1.5)
        self.assertEqual(max(got, key=got.get), "tras la frase 10")
        self.assertLessEqual(peak, apertura.MIX_PEAK)

    def test_under_the_voice_the_middle_is_cut_more_than_the_extremes(self):
        values = [-12.0 if i in PHRASE else 0.0 for i in range(len(PARTS))]
        a, b = (round(s * apertura.RATE) for s in tiempos.PHRASES[2])
        before, after = (np.abs(np.fft.rfft(x[a:b, 0])) ** 2 for x in (self.noise, self.bands.played(values, PARTS)))
        freqs = np.fft.rfftfreq(b - a, 1 / apertura.RATE)
        for low, high, cut in ((30, 140, -7), (220, 3900, -12), (6200, 15000, -7)):
            band = (freqs > low) & (freqs < high)
            self.assertAlmostEqual(float(10 * np.log10(after[band].sum() / before[band].sum())), cut, delta=0.3)

    def test_the_extremes_never_rise_above_what_sounds_at_the_sides(self):
        values = [-12.0 if i in PHRASE else -10.0 for i in range(len(PARTS))]
        self.assertEqual({apertura.extremes(values, PARTS)[i] for i in PHRASE}, {-10.0})

    @unittest.skipUnless(shutil.which("ffmpeg"), "sin ffmpeg")
    def test_the_level_is_the_one_ffmpeg_measures(self):
        from scipy.io import wavfile
        with tempfile.TemporaryDirectory() as folder:
            half = self.noise[:20 * apertura.RATE] * np.where(self.t[:20 * apertura.RATE] < 10, 1, 0.01)[:, None]        # la mitad, por debajo de la puerta
            wavfile.write(Path(folder) / "medio.wav", apertura.RATE, half)
            said = sonido.loudness(Path(folder) / "medio.wav")
            self.assertAlmostEqual(apertura.integrated(apertura.powers(apertura.weighted(half))), said["lufs"], delta=0.1)
            self.assertAlmostEqual(apertura.true_peak(half), said["pico"], delta=0.2)
            wavfile.write(Path(folder) / "ruido.wav", apertura.RATE, self.noise[:10 * apertura.RATE])
            self.assertAlmostEqual(self.measured(self.noise, {"mide": (0, 10)}), sonido.loudness(Path(folder) / "ruido.wav")["lufs"], delta=0.1)
        self.assertEqual(apertura.level(np.zeros(100), (0, 1)), apertura.FLOOR)

    def test_every_stretch_ends_where_it_is_aimed_and_what_grows_keeps_growing(self):
        growing = self.noise * (10 ** (0.3 * (self.t - 18) / 20))[:, None]          # 0,3 dB más cada segundo
        bands = apertura.Bands(growing)
        gains, capped = apertura.music_gains(bands, PARTS, self.wanted)
        played = bands.played(gains, PARTS)
        self.assertEqual(capped, [])
        blocks = apertura.powers(apertura.weighted(played))
        for part, aim in zip(PARTS, self.wanted):
            if part["clase"] not in ("grito", "pausa corta"):
                self.assertAlmostEqual(apertura.level(blocks, part["mide"]), aim, delta=0.1, msg=part["nombre"])
        start, end = tiempos.PHRASES[2]
        self.assertAlmostEqual(apertura.level(blocks, (end - 0.5, end)) - apertura.level(blocks, (start, start + 0.5)), 0.3 * (end - start - 0.5), delta=0.4)

    def test_a_stretch_written_almost_mute_is_not_lifted_and_is_named(self):
        x = self.noise.copy()
        a, b = (round(s * apertura.RATE) for s in (13.6, 15.95))
        x[a:b] *= 10 ** (-40 / 20)
        bands = apertura.Bands(x)
        gains, capped = apertura.music_gains(bands, PARTS, self.wanted)
        self.assertEqual(capped, ["tras la frase 5"])
        self.assertAlmostEqual(max(gains), max(a for a in self.wanted if a is not None) - bands.whole + apertura.LIFT_DB, places=6)

    def test_a_storm_is_lowered_under_the_voice_only_if_it_does_not_yield_already(self):
        raw = apertura.storm_gains(self.bands, PARTS, self.wind)
        for i in PHRASE:
            self.assertLess(raw[i], raw[0] - 10)
        ready = apertura.Bands(self.bands.played([v - raw[0] for v in raw], PARTS))
        again = apertura.storm_gains(ready, PARTS, self.wind)
        self.assertLess(max(again) - min(again), 0.1)
        far = apertura.Bands(self.noise * np.where(self.t < 1.5, 1, 0.01)[:, None])       # y una que se aleja sola no se sube
        self.assertLess(max(apertura.storm_gains(far, PARTS, self.wind)) - apertura.storm_gains(far, PARTS, self.wind)[0], 1e-9)

    def test_the_edges_do_not_click_and_a_blow_at_the_start_keeps_its_attack(self):
        x = apertura.edged(np.ones((apertura.FRAMES, 2)), apertura.MUSIC_IN_S)
        self.assertEqual(float(x[0, 0]), 0)
        self.assertLess(float(x[-1, 0]), 1e-3)
        self.assertEqual(float(x[round(0.003 * apertura.RATE), 0]), 1)


def row(**kw):
    return {"tramo": "frase 1", "clase": "frase", "desde_s": 1.5, "hasta_s": 2.45, "musica_respecto_a_la_voz_lu": -12.0, "objetivo_musica_lu": [-13.0, -10.0],
            "la_musica_apunta_a_lu": -12.0, "musica_lufs": -28.0,
            "tormenta_respecto_a_la_voz_lu": -17.0, "objetivo_tormenta_lu": [-20.0, -15.0], "voz_sobre_el_lecho_lu": 10.8,
            "voz_sobre_el_lecho_1_4khz_lu": 9.0, **kw}


class Checks(unittest.TestCase):
    END = row(tramo="tras la frase 10", clase="sola",
              musica_respecto_a_la_voz_lu=3.0, objetivo_musica_lu=[0.0, 3.0], la_musica_apunta_a_lu=3.0, musica_lufs=-13.0)

    def look(self, why=None, end=None, **kw):
        short = {"casi mudos": [], "por su pico": [], "por el final": []}
        if why:
            short[why] = ["frase 1"]
        return apertura.check_targets("una", {"tramos": [row(**kw), {**self.END, **(end or {})}], "sin_llegar": short})

    def test_a_music_out_of_its_goal_stops_it_and_what_is_the_score_is_warned(self):
        self.assertEqual(self.look(), [])
        for value, why in ((-9.0, "a -9 LU de la voz y como mucho .* a -10"), (-14.0, "a -14 LU de la voz y como poco .* a -13")):
            with self.subTest(why), self.assertRaisesRegex(SystemExit, "una, frase 1 .*la música queda " + why):
                self.look(musica_respecto_a_la_voz_lu=value)
        for short, why in (("casi mudos", "casi muda"), ("por su pico", "por su pico"), ("por el final", "el final no llega")):
            said = self.look(short, musica_respecto_a_la_voz_lu=-30.0)
            self.assertEqual(len(said), 1)
            self.assertRegex(said[0], f"una, frase 1 .* a -30 LU de la voz y no a -12: .*{why}.*Es cosa de la partitura")

    def test_the_end_has_to_be_the_loudest_that_sounds(self):
        with self.assertRaisesRegex(SystemExit, "el final suena a -13 LUFS y «frase 1», a -12.9: el máximo de la pieza es el final"):
            self.look(musica_lufs=-12.9)
        with self.assertRaisesRegex(SystemExit, "el final suena a -28 "):
            self.look(end={"musica_lufs": -28.0})

    def test_the_storm_is_warned_once_and_far_away_it_has_no_floor(self):
        low = {"tormenta_respecto_a_la_voz_lu": -30.0}
        said = apertura.check_storm([row(**low), row(tramo="frase 2", **low), row(tramo="frase 3", objetivo_tormenta_lu=[None, -15.0], **low)])
        self.assertEqual(len(said), 1)
        self.assertRegex(said[0], r"frase 1, a -30 \(como poco, -20\); frase 2, a -30 \(como poco, -20\)$")
        self.assertEqual(apertura.check_storm([row()]), [])
        with self.assertRaisesRegex(SystemExit, "la tormenta, frase 1: queda a -14 LU .* a -15"):
            apertura.check_storm([row(tormenta_respecto_a_la_voz_lu=-14.0)])

    def test_each_floor_under_the_voice_is_its_own(self):
        for key, value, why in (("voz_sobre_el_lecho_lu", 9.0, "frase 1: la voz queda 9 LU .*en todo y tienen que ser 10"),
                                ("voz_sobre_el_lecho_1_4khz_lu", 7.0, "frase 1: la voz queda 7 LU .*de 1 a 4 kHz y tienen que ser 8")):
            with self.subTest(why), self.assertRaisesRegex(SystemExit, why):
                apertura.check_voice_over("una", {"tramos": [row(**{key: value})]})
        apertura.check_voice_over("una", {"tramos": [row(), {"clase": "pausa"}]})


class Level(unittest.TestCase):
    def gains(self, peaks, coded=0.0):
        """Con mezclas de -10 y -12 LUFS y esos picos; `coded`, lo que sube el pico al codificar."""
        raw = {"una": {"lufs": -10.0, "pico": peaks[0]}, "otra": {"lufs": -12.0, "pico": peaks[1]}}
        made = {}

        def loud(path):
            name = path.name.split("-")[0]
            return raw[name] if path.name.endswith("wav") else {"pico": raw[name]["pico"] + made[path] + coded}
        with mock.patch.object(sonido, "loudness", loud), mock.patch.object(apertura, "coded", lambda source, gain, out: made.update({out: gain})):
            return apertura.shared_level(Path("x"), NAMES)

    def test_the_two_go_to_the_same_loudness_if_their_peaks_fit(self):
        self.assertEqual(self.gains((2.0, -2.0)), {"una": -6.0, "otra": -4.0})

    def test_if_one_peak_does_not_fit_both_go_down_together_without_a_limiter(self):
        for coded in (0.0, 0.7):
            got = self.gains((6.0, -2.0), coded)
            self.assertAlmostEqual(6 + coded + got["una"], apertura.MIX_PEAK - apertura.PEAK_SPARE)
            self.assertAlmostEqual(-10 + got["una"], -12 + got["otra"])


class Outside(unittest.TestCase):
    """La voz, la tormenta y los dibujos."""
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder)

    def voice(self, seconds=1.0, mark=None):
        for number in tiempos.VOICE:
            pcm(self.folder / f"{number:02d}.wav", seconds, {0: mark} if mark else None)
        (self.folder / "SHA256SUMS").write_text("".join(f"{procedencia.file_hash(p)}  {p.name}\n" for p in sorted(self.folder.glob("0*.wav"))))
        return self.folder

    def test_each_paragraph_enters_at_its_second(self):
        layers = apertura.voice_layers(self.voice())
        self.assertEqual([(p.name, at) for p, at in layers], [("01.wav", 1.5), ("02.wav", 7.0), ("03.wav", 21.5), ("04.wav", 29.0)])

    def test_another_voice_or_one_that_does_not_fit_is_refused(self):
        with self.assertRaisesRegex(SystemExit, "SHA256SUMS"):
            apertura.voice_layers(self.folder)
        self.voice()
        pcm(self.folder / "03.wav", 1.1)
        with self.assertRaisesRegex(SystemExit, "03.wav no coincide"):
            apertura.voice_layers(self.folder)
        (self.folder / "03.wav").unlink()
        with self.assertRaisesRegex(SystemExit, "falta la voz"):
            apertura.voice_layers(self.folder)
        with self.assertRaisesRegex(SystemExit, "01.wav acaba en 7.50 s"):
            apertura.voice_layers(self.voice(6.0))

    def test_a_paragraph_ends_where_its_own_ends_not_where_the_next_enters(self):
        self.voice()
        start, end = tiempos.VOICE[2]
        for seconds, why in ((end - start + 0.04, None), (end - start + 0.06, "02.wav acaba en 13.76 s y su párrafo acaba en 13.7"),
                             (14.0, "02.wav acaba en 21.00 s")):
            pcm(self.folder / "02.wav", seconds)
            (self.folder / "SHA256SUMS").write_text("".join(f"{procedencia.file_hash(p)}  {p.name}\n" for p in sorted(self.folder.glob("0*.wav"))))
            with self.subTest(seconds):
                if why is None:
                    apertura.voice_layers(self.folder)
                else:
                    with self.assertRaisesRegex(SystemExit, why):
                        apertura.voice_layers(self.folder)

    def test_the_storm_has_to_keep_its_contract(self):
        storm = self.folder / "tormenta.wav"
        with self.assertRaisesRegex(SystemExit, "falta la tormenta"):
            apertura.check_track(storm, "la tormenta")
        storm.write_bytes(b"no es audio")
        with self.assertRaisesRegex(SystemExit, "no es un WAV"):
            apertura.check_track(storm, "la tormenta")
        for seconds in (tiempos.SECONDS - 0.001, tiempos.SECONDS + 0.001):
            pcm(storm, seconds)
            with self.assertRaisesRegex(SystemExit, "tienen que ser 1756800"):
                apertura.check_track(storm, "la tormenta")
        pcm(storm, tiempos.SECONDS, channels=1)
        with self.assertRaisesRegex(SystemExit, "estéreo de 48 kHz y 24 bits"):
            apertura.check_track(storm, "la tormenta")
        pcm(storm, tiempos.SECONDS)
        apertura.check_track(storm, "la tormenta")

    def test_a_missing_picture_is_named(self):
        with self.assertRaisesRegex(SystemExit, "tarkor-1-hondonada.png"):
            apertura.picture_files(self.folder)
        for name in apertura.PICTURE.values():
            (self.folder / name).touch()
        self.assertEqual([at for _, at in apertura.picture_files(self.folder)], list(tiempos.IMAGES.values()))


class Folder(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.out = self.root / "salida"

    def test_only_what_is_ours_is_replaced_and_only_when_asked(self):
        apertura.check_folder(self.out, NAMES)
        (self.out / "pistas").mkdir(parents=True)
        (self.out / "1-una.mp4").touch()
        with self.assertRaisesRegex(SystemExit, "--rehacer"):
            apertura.check_folder(self.out, NAMES)
        apertura.check_folder(self.out, NAMES, redo=True)
        (self.out / "pistas/mio.wav").touch()
        with self.assertRaisesRegex(SystemExit, "pistas/mio.wav"):
            apertura.check_folder(self.out, NAMES, redo=True)

    def test_the_repo_a_file_a_link_and_an_old_copy_are_refused(self):
        with self.assertRaisesRegex(SystemExit, "dentro del repo"):
            apertura.check_folder(Path(apertura.__file__).parent / "salida", NAMES)
        self.out.touch()
        with self.assertRaisesRegex(SystemExit, "no es una carpeta"):
            apertura.check_folder(self.out, NAMES, redo=True)
        link = self.root / "enlace"
        link.symlink_to(self.root)
        with self.assertRaisesRegex(SystemExit, "es un enlace"):
            apertura.check_folder(link, NAMES, redo=True)
        (self.root / ".otra-vieja").mkdir()
        with self.assertRaisesRegex(SystemExit, "intento anterior"):
            apertura.check_folder(self.root / "otra", NAMES)

    def test_doing_it_needs_a_folder_and_a_storm(self):
        for order in (["hacer", "--tormenta", "x.wav"], ["hacer", "--salida", "x"]):
            said = io.StringIO()
            with self.subTest(order), contextlib.redirect_stderr(said), self.assertRaises(SystemExit):
                apertura.main(order)
            self.assertIn("necesita --salida y --tormenta", said.getvalue())

    def test_one_or_two_musics_with_their_names(self):
        self.assertEqual(apertura.named_musics(["la-hueste=/a=b.wav"]), {"la-hueste": Path("/a=b.wav")})
        for given, why in ((["sin-nombre.wav"], "<nombre>=<wav>"), (["../x=a.wav"], "<nombre>=<wav>"), (["a="], "<nombre>=<wav>"),
                           (["a=1.wav", "a=2.wav"], "dos veces"), ([], "de una a 2, y hay 0"), (["a=1", "b=2", "c=3"], "de una a 2, y hay 3"),
                           (["tormenta=x.wav"], "«tormenta» es el nombre de otra pista"), (["voz-01=x.wav"], "«voz-01» es el nombre de otra pista")):
            with self.subTest(given), self.assertRaisesRegex(SystemExit, why):
                apertura.named_musics(given)


class Gate(unittest.TestCase):
    """`hacer` pasa la Puerta entera en los tres scripts; con una hoja de mentira, no con la de verdad."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.enterContext(as_repo(self.root))
        self.enterContext(mock.patch.object(apertura, "SHEET", self.root / "encargos/P-hfva98.direccion.json"))

    def write(self, *entries, sample="c", **changes):
        """La hoja completa, con la elegida `sample`; el Registro, solo con `entries`."""
        sheet = json.loads(json.dumps({**COMPLETE, "id": "P-hfva98", **changes}).replace('"c"', json.dumps(sample)))
        shutil.rmtree(self.root / "docs", ignore_errors=True)
        make_project(self.root, sheet, entries, "P-hfva98")

    def assert_refused(self, reason, modules=(apertura, hueste, leyenda)):
        before = set(self.root.rglob("*"))
        orders = {apertura: ["--tormenta", "t.wav", "--musica", "una=m.wav"]}
        for module in modules:
            with self.subTest(module.__name__), mock.patch.object(module.subprocess, "run", side_effect=AssertionError("ha renderizado")), \
                    self.assertRaisesRegex(SystemExit, reason):
                module.main(["hacer", "--salida", str(self.root / "salida"), *orders.get(module, ["--base", str(self.root)])])
            self.assertEqual(set(self.root.rglob("*")), before)

    def test_nothing_is_made_until_all_is_closed(self):
        self.write(heard(encargo="P-hfva98"),
                   materiales={**COMPLETE["materiales"], "efectos": {"estado": "pendiente", "falta": "el efecto limpio"}})
        self.assert_refused(r"No se genera la pieza entera(.|\n)*efectos: pendiente \(el efecto limpio\)")

    def test_closed_materials_do_not_bring_back_a_rejected_piece(self):
        self.write(eleccion=None)
        self.assert_refused("falta la `eleccion` de la persona")
        self.write(heard(encargo="P-hfva98"), heard("rechazada", encargo="P-hfva98"))
        self.assert_refused("la última Escucha de «c» es «rechazada»")

    def test_each_piece_comes_from_its_own_sample(self):
        self.write(heard(encargo="P-hfva98"))
        self.assertIsNone(apertura.check_gate())
        self.assert_refused("la elegida es «c» y esta pieza nace de «apertura-3-hueste»", (hueste,))
        self.assert_refused("la elegida es «c» y esta pieza nace de «apertura-4-leyenda»", (leyenda,))
        self.write(heard(sample="apertura-3-hueste", encargo="P-hfva98"), sample="apertura-3-hueste")
        self.assertIsNone(apertura.check_gate("apertura-3-hueste"))


GENUINE = defectos.defect_problems


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, args)], check=True)


def noise_of(rng, size):
    """Ruido estéreo con los dos canales parecidos: al sumar a mono no se pierde nada."""
    x = rng.standard_normal((size, 2))
    x[:, 1] = 0.9 * x[:, 0] + 0.1 * x[:, 1]
    return x


def write(wav, x):
    whole = np.round(np.clip(x, -1, 1 - 2 ** -23) * 2 ** 23).astype("<i4")
    with wave.open(str(wav), "wb") as f:
        f.setnchannels(2)
        f.setsampwidth(3)
        f.setframerate(apertura.RATE)
        f.writeframes(whole.view(np.uint8).reshape(-1, 4)[:, :3].tobytes())


def card_for(wavs, sources, work="propia"):
    pieces = {wav.stem: {"sha256": procedencia.file_hash(wav), "fuentes": list(sources), "composicion": work} for wav in wavs}
    (wavs[0].parent / "fuentes.json").write_text(json.dumps({"piezas": pieces}))


@unittest.skipUnless(np and shutil.which("ffmpeg") and FONTS, "sin numpy, scipy, ffmpeg o letra")
class Make(unittest.TestCase):
    """`make` de punta a punta, con ffmpeg de verdad y vídeo pequeño."""

    @classmethod
    def setUpClass(cls):
        cls.root = Path(tempfile.mkdtemp())
        cls.addClassCleanup(shutil.rmtree, cls.root)
        cls.voice, storm, cls.pictures, music = (cls.root / n for n in ("voz", "tormenta", "dibujos", "musica"))
        for folder in (cls.voice, storm, cls.pictures, music):
            folder.mkdir()
        t, noise = np.arange(apertura.FRAMES) / apertura.RATE, noise_of(np.random.default_rng(7), apertura.FRAMES)
        talk = sum(np.clip(np.minimum(t - a, b - t) / 0.02, 0, 1) for a, b in tiempos.PHRASES)[:, None] * noise * 0.05
        for number, (start, end) in tiempos.VOICE.items():
            write(cls.voice / f"{number:02d}.wav", talk[round(start * apertura.RATE):round(end * apertura.RATE)])
        (cls.voice / "SHA256SUMS").write_text("".join(f"{procedencia.file_hash(p)}  {p.name}\n" for p in sorted(cls.voice.glob("0*.wav"))))
        cls.storm = storm / "tormenta.wav"
        write(cls.storm, 0.01 * np.roll(noise, 100_000, axis=0))
        card_for([cls.storm], ("soplido-grave", "vsco2"))
        gate = np.interp(t, [0, 15.5, 15.92, 21.5, 21.52, 36.6], [1, 1, 0, 0, 1, 1])[:, None]
        cls.musics = {name: music / f"{name}.wav" for name in NAMES}
        cls.alone = {"una": cls.musics["una"]}                    # para lo que da igual que sean una o dos: la mitad de cuentas
        # Solo cambia la primera muestra, que la entrada suave pone a cero: montadas son iguales y lo caro se hace una vez. Que no se crucen
        # lo mira `test_no_file_of_one_music_goes_into_the_other`.
        for i, wav in enumerate(cls.musics.values()):
            x = 0.05 * np.roll(noise, 200_000, axis=0) * gate
            x[0] = 0.01 * i
            write(wav, x)
        card_for(list(cls.musics.values()), ("vcsl", "vsco2"))
        for name in apertura.PICTURE.values():
            ffmpeg("-f", "lavfi", "-i", "color=c=gray:s=64x36", "-frames:v", 1, cls.pictures / name)
        cls.out, cls.image, cls.done = cls.root / "salida", cls.root / "imagen.mp4", cls.root / "hecho"
        cls.memo, cls.locks, cls.mixes = {}, {}, []
        real_picture = apertura.picture

        def keep(paths, folder, out):
            real_picture(paths, folder, out)
            shutil.copy(out, cls.image)
        cls.out.mkdir()
        (cls.out / "1-una.mp4").write_text("viejo")
        with cls.doubles(picture=keep):
            cls.card = apertura.make(cls.out, cls.storm, cls.musics, cls.voice, cls.pictures, redo=True)
        cls.first_run = cls.runs[0]

    @classmethod
    def once(cls, key, work, out=None):
        """Lo ya calculado con las mismas entradas no se repite: casi todos los tests montan lo mismo hasta el paso que prueban."""
        with cls.locks.setdefault(key, threading.Lock()):         # dos hilos con lo mismo: el segundo espera al primero
            if key not in cls.memo:
                result = work()
                if out:
                    result = cls.root / f"memo-{threading.get_ident()}-{len(cls.memo)}"
                    shutil.copy(out, result)
                cls.memo[key] = result
            elif out:
                shutil.copy(cls.memo[key], out)
        return None if out else cls.memo[key]

    @classmethod
    @contextlib.contextmanager
    def doubles(cls, during=None, picture=None, heard={}):
        """En lugar del contenedor se llama a `inside`, una vez; `during()` es lo que pasa fuera mientras dura, y `heard`, lo que se cambia de lo medido:
        {archivo: {medida: valor}}.

        ffmpeg, los medidores y la búsqueda de defectos son los de verdad, recordados por lo que les entra."""
        cls.runs = []
        real, ffmpeg_of, loudness_of, defects_of = subprocess.run, arreglos.ffmpeg, sonido.loudness, defectos.defect_problems

        def run(order, *args, **kw):
            if order[0] != "podman":
                return real(order, *args, **kw)
            cls.runs.append(order)
            work = Path(order[order.index("--trabajo") + 1])
            if cls.done.exists():
                shutil.copytree(cls.done, work, dirs_exist_ok=True)
            else:
                apertura.inside(work)
                shutil.copytree(work, cls.done)
            if during:
                during()

        def mixed(*args):
            words = [str(a) for a in args]
            cls.mixes.append([Path(w).name for w in words if w.startswith(str(cls.root))])
            key = tuple(procedencia.file_hash(a) if i and words[i - 1] == "-i" else a for i, a in enumerate(words[:-1]))
            cls.once((*key, Path(words[-1]).name), lambda: ffmpeg_of(*args), out=words[-1])

        def loud(path):
            return {**cls.once(("lufs", procedencia.file_hash(path)), lambda: loudness_of(path)), **heard.get(path.name, {})}

        def defects(path, piece, raw, levels):
            if path.name != "una-sin-voz.wav" and defects_of is GENUINE:     # tarda segundos por pista: de verdad, en una
                return [], {}
            return cls.once(("defectos", path.name, hashlib.sha256(raw).hexdigest(), json.dumps(piece)), lambda: defects_of(path, piece, raw, levels))
        with mock.patch.object(apertura.subprocess, "run", run), \
                mock.patch.object(apertura, "picture", picture or (lambda paths, folder, out: shutil.copy(cls.image, out))), \
                mock.patch.object(arreglos, "ffmpeg", mixed), mock.patch.object(sonido, "loudness", loud), \
                mock.patch.object(defectos, "defect_problems", defects), mock.patch.object(apertura, "VIDEO_SIZE", (320, 180)), \
                mock.patch.object(apertura, "check_gate"), mock.patch.object(apertura, "FPS", 5), mock.patch.object(eco, "FONT", FONTS[0]):
            yield

    def setUp(self):
        self.there = self.root / "otra"
        self.addCleanup(shutil.rmtree, self.there, True)

    def make(self, storm=None, musics=None, redo=False, **kw):
        with self.doubles(**kw):
            return apertura.make(self.there, storm or self.storm, musics or self.musics, self.voice, self.pictures, redo)

    def refused(self, why, **kw):
        with self.assertRaisesRegex(SystemExit, why):
            self.make(**kw)
        self.assertFalse(self.there.exists())

    def test_it_leaves_only_the_videos_in_the_root_and_replaces_what_was_there(self):
        self.assertEqual({str(p.relative_to(self.out)) for p in self.out.rglob("*")}, apertura.outputs(NAMES))
        self.assertEqual({p.name for p in self.out.iterdir()}, {"pistas", "1-una.mp4", "2-otra.mp4"})
        self.assertIn("una-sin-voz.wav", {p.name for p in (self.out / "pistas").iterdir()})
        self.assertNotEqual((self.out / "1-una.mp4").read_bytes(), b"viejo")
        self.assertIn("--network none", " ".join(self.first_run))
        self.assertEqual({p.name for p in self.root.iterdir() if p.name.startswith(".")}, set())

    def test_no_file_of_one_music_goes_into_the_other(self):
        whose = [{name for name in NAMES for file in files if name in Path(file).stem.split("-")} for files in self.mixes]
        self.assertEqual([files for files, names in zip(self.mixes, whose) if len(names) > 1], [])
        self.assertEqual(set().union(*whose), set(NAMES))

    def test_every_stretch_meets_its_goal_and_the_two_are_as_loud(self):
        self.assertEqual(self.card["avisos"], [])
        for name in NAMES:
            sample = self.card["candidatas"][name]
            self.assertAlmostEqual(sample["mezcla"]["lufs"], apertura.FINAL_LUFS, delta=apertura.SAME_LU)
            self.assertLessEqual(max(sample["mezcla"]["pico"], sample["mezcla"]["pico_mp4"]), apertura.MIX_PEAK)
            self.assertEqual([r["tramo"] for r in sample["tramos"]], [p["nombre"] for p in PARTS])
            for got in sample["tramos"]:
                for what in ("musica", "tormenta"):
                    low, high = got[f"objetivo_{what}_lu"]
                    if what == "musica" and got["la_musica_apunta_a_lu"] is not None:
                        self.assertAlmostEqual(got["musica_respecto_a_la_voz_lu"], got["la_musica_apunta_a_lu"], delta=0.2, msg=got["tramo"])
                    self.assertGreaterEqual(got[f"{what}_respecto_a_la_voz_lu"], -99 if low is None else low, got)
                    self.assertLessEqual(got[f"{what}_respecto_a_la_voz_lu"], 99 if high is None else high, got)

    def test_the_wavs_are_what_the_table_says(self):
        """Medido en los WAV acabados: la mezcla menos la de sin voz es la voz, en su sitio y sin tocar."""
        load = {kind: sonido.load(self.out / f"pistas/una-{kind}.wav")[1] for kind in apertura.KINDS}
        self.assertEqual({len(x) for x in load.values()}, {1756800})
        lost = 10 * np.log10(np.mean(load["mezcla"] ** 2) / np.mean(load["mezcla"].mean(1) ** 2))
        self.assertAlmostEqual(self.card["candidatas"]["una"]["pierde_en_mono_db"], float(lost), delta=0.06)
        gain = 10 ** (self.card["candidatas"]["una"]["ganancia_final_db"] / 20)
        said = load["mezcla"] - load["sin-voz"]
        for number, (start, end) in tiempos.VOICE.items():
            x = sonido.load(self.voice / f"{number:02d}.wav")[1]
            self.assertLess(float(np.abs(said[round(start * apertura.RATE):][:len(x)] - x * gain).max()), 1e-3)
        self.assertEqual(float(np.abs(load["musica"][16 * apertura.RATE:21 * apertura.RATE]).max()), 0)
        whole, under = (apertura.level(apertura.powers(apertura.weighted(x)), tiempos.PHRASES[2]) for x in (said, load["musica"]))
        self.assertAlmostEqual(under - whole, -12, delta=0.2)

    def test_the_card_names_what_each_wav_carries(self):
        card = json.loads((self.out / "pistas/fuentes.json").read_text())
        for name in NAMES:
            self.assertEqual(card["piezas"][f"{name}-musica"]["fuentes"], ["vcsl", "vsco2"])
            for kind in ("mezcla", "sin-voz"):
                self.assertEqual(card["piezas"][f"{name}-{kind}"]["fuentes"], ["vcsl", "vsco2", "soplido-grave"])
        self.assertEqual(sorted(card["licencias"]), sorted(["vcsl", "vsco2", "soplido-grave"]))
        self.assertEqual([entry["que"] for entry in card["de_fuera"]].count("musica"), 2)

    def test_the_hash_of_what_came_from_outside_is_the_one_of_what_was_mounted(self):
        drawing = self.pictures / apertura.PICTURE["nino"]
        was = drawing.read_bytes()
        self.addCleanup(drawing.write_bytes, was)
        self.make(musics=self.alone, during=lambda: drawing.write_bytes(b"otro"))
        card = json.loads((self.there / "pistas/fuentes.json").read_text())
        self.assertIn({"que": "dibujo", "archivo": drawing.name, "sha256": hashlib.sha256(was).hexdigest()}, card["de_fuera"])

    def test_one_music_alone_can_be_mounted(self):
        self.assertEqual(list(self.make(musics=self.alone)["candidatas"]), ["una"])
        self.assertEqual({p.name for p in self.there.iterdir()}, {"pistas", "1-una.mp4"})

    def test_if_the_peak_does_not_let_it_be_louder_it_says_so_and_where(self):
        card = self.make(heard={"una-mezcla.wav": {"lufs": -20.0}, "otra-mezcla.wav": {"lufs": -20.1}})
        self.assertRegex(card["avisos"][-1], "a -20 LUFS y no a -16: sin limitador, el pico de -1.5 dBTP no deja más. Lo más alto: una, ")

    def test_two_that_do_not_sound_as_loud_leave_nothing(self):
        self.refused("no suenan igual de fuertes", heard={"una-mezcla.wav": {"lufs": -16.0}, "otra-mezcla.wav": {"lufs": -16.4}})

    def test_a_foreign_file_that_arrives_during_the_render_survives(self):
        self.there.mkdir()
        with self.assertRaisesRegex(SystemExit, r"no son de apertura.py \(ajeno.txt\)"):
            self.make(redo=True, during=lambda: (self.there / "ajeno.txt").write_bytes(b"ajeno"))
        self.assertEqual({p.name: p.read_bytes() for p in self.there.iterdir()}, {"ajeno.txt": b"ajeno"})

    def test_a_peak_over_the_top_leaves_nothing(self):
        self.refused("una-mezcla.wav: el pico, .* pasa de -1.5", musics=self.alone, heard={"1-una.mp4": {"pico": -1.0}})

    def test_a_defect_in_the_mix_leaves_nothing(self):
        for kind in apertura.KINDS:                   # también en la música sola: en la mezcla la tapa la voz
            def one(path, *_, kind=kind):
                return (["clic"] if path.name == f"una-{kind}.wav" else []), {}
            with self.subTest(kind), mock.patch.object(defectos, "defect_problems", one):
                with mock.patch.object(type(self), "memo", {k: v for k, v in self.memo.items() if k[0] != "defectos"}):
                    self.refused(f"una-{kind}.wav: clic", musics=self.alone)

    def test_a_card_that_does_not_pass_the_provenance_check_leaves_nothing(self):
        with mock.patch.object(procedencia, "delivery_problems", return_value=(["ficha rota"], [])):
            self.refused("procedencia:\n- ficha rota", musics=self.alone)

    def test_what_is_wrong_outside_stops_before_anything_is_computed(self):
        other = self.root / "ajena"
        other.mkdir()
        self.addCleanup(shutil.rmtree, other)
        short, loud, same, loose = (other / f"{n}.wav" for n in ("corta", "grito", "misma", "suelta"))
        pcm(short, 1.0)
        pcm(loud, tiempos.SECONDS, {18.0: 1000})
        shutil.copy(self.musics["una"], same)
        card_for([short, loud, same], ("vcsl",))
        pcm(loose, tiempos.SECONDS, {1.0: 1000})
        cases = (({"storm": short}, "la tormenta: .* tienen que ser 1756800"), ({"musics": {"una": short}}, "la música «una»: .* tienen que ser 1756800"),
                 ({"musics": {"una": loud}}, "la música «una»: .* suena entre 16 y 21 s, el sitio del grito"),
                 ({"musics": {"una": loose}}, "la música «una»: la huella de .* no es la de suelta.wav"),
                 ({"musics": {"una": self.musics["una"], "otra": same}}, "las dos son el mismo audio"))
        for kw, why in cases:
            with self.subTest(why):
                self.refused(why, **kw)
                self.assertEqual(self.runs, [])
        for sources, why in ((("inventada",), "no están en el catálogo: inventada"), ((), "no dice qué grabaciones")):
            card_for([same], sources)
            with self.subTest(why):
                self.refused(why, musics={"una": same})
        card_for([same], ("vcsl",), "bach")
        self.refused("dice que su composición es «bach», y aquí solo se monta música «propia»", musics={"una": same})
        for source in ("viento-ulula", "soplido-silbido"):
            card_for([same], ("soplido-grave", source))
            with self.subTest(source):
                self.refused(f"la tormenta: lleva {source}, y la persona rechazó", storm=same)
        card_for([same], ("vcsl",))
        for spoil, why in ((lambda c: c.write_text("[]"), "no se puede leer como ficha"), (Path.unlink, "falta .*fuentes.json: sin él no se sabe")):
            spoil(other / "fuentes.json")
            with self.subTest(why):
                self.refused(why, musics={"una": same})
        with self.doubles(), mock.patch.object(eco, "FONT", self.root / "no-hay.ttf"), self.assertRaisesRegex(SystemExit, "falta la letra"):
            apertura.make(self.there, self.storm, self.musics, self.voice, self.pictures)


class Smoke(unittest.TestCase):
    def test_the_real_image_can_run_what_goes_inside(self):
        """Que en la imagen están los módulos que se usan; el cálculo es el mismo que se prueba arriba."""
        if not shutil.which("podman") or subprocess.run(["podman", "image", "exists", sonido.IMAGE]).returncode:
            self.skipTest(f"sin podman o sin la imagen {sonido.IMAGE}")
        here = Path(apertura.__file__).resolve().parent
        code = ("import sys; sys.path.insert(0, '/p'); import numpy as np, apertura as a; x = np.random.default_rng(1).standard_normal((48000, 2)); "
                "print(len(a.powers(a.weighted(a.banded(x, *a.PRESENCE)))))")
        said = subprocess.run(["podman", "run", "--rm", "--network", "none", "-v", f"{here}:/p:ro", sonido.IMAGE, "python3", "-I", "-c", code],
                              capture_output=True, text=True)
        self.assertEqual((said.returncode, said.stdout.strip()), (0, "100"), said.stderr)


if __name__ == "__main__":
    unittest.main()
