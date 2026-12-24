"""words_windows: the cut and the film compared window by window (2026-12-17, a 2 h film: the one-pass words_check sound gave 128
'missing' words that were whisper's own drops)."""
import json
import sys
import tempfile
import unittest
from itertools import pairwise
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import words_windows as ww  # after the path insert: the scripts are not a package
from words_check import norm

# written for this test: what whisper gives for one window of the cut and the same window of the film
CUT_A = "Dziś mierzymy sznurek na latawiec. Klot liczy, ile metrów zostanie na ogon, a zielony szczur pilnuje kłębka."
FILM_A = CUT_A  # one long pass called the name 'klot' missing in such a place; a window hears it on both sides
CUT_B = "Na półce czekają trzy puszki farby i pędzel do ram, obok leży suchy wałek."
FILM_B = "Na półce czekają trzy puszki farby i pędzel dębowy, obok leży suchy wałek."
LEAD = ["dzień", "dobry", "to", "jest", "film"]  # the film's first words: the edge rule must not hide the cases below
TAIL = ["do", "usłyszenia", "w", "następnym", "odcinku"]


def words(text: str) -> list[str]:
    return [ww.canon(w) for w in norm(text)]


class WindowsTest(unittest.TestCase):
    def test_windows_cut_in_silences_and_cover_the_film(self):
        sil = [("start", 30.0), ("end", 30.6), ("start", 61.0), ("end", 61.4), ("start", 100.0), ("end", 101.0),
               ("start", 150.0), ("end", 150.2)]
        spans = ww.windows(sil, 160.0, 60.0)
        self.assertEqual(spans[0][0], 0.0)
        self.assertEqual(spans[-1][1], 160.0)
        self.assertTrue(all(b == c for (_, b), (c, _) in pairwise(spans)))  # no gap, no overlap
        self.assertEqual(spans, [(0.0, 61.2), (61.2, 160.0)])  # 150.1 would leave a 10 s sliver: not cut there

    def test_one_long_speech_with_no_silence_is_one_window(self):
        self.assertEqual(ww.windows([], 90.0), [(0.0, 90.0)])

    def test_names_whisper_spells_many_ways_are_one_word(self):
        for w in ("claude", "kloda", "klod", "cloda", "klot", "claudea", "klodzie", "kłot", "kłauda"):
            self.assertEqual(ww.canon(w), "claude", w)
        for w in ("chatagpd", "czatgpt", "chatgpt"):
            self.assertEqual(ww.canon(w), "chatgpt", w)
        for w in ("cloud", "plan", "chata", "chatę", "klotka", "klodnica"):  # real words stay themselves
            self.assertEqual(ww.canon(w), w)

    def test_a_word_heard_on_both_sides_of_the_window_is_no_problem(self):
        cut = [LEAD + words(CUT_A) + TAIL]
        self.assertEqual(ww.judge([(0.0, 14.0)], cut, [LEAD + words(FILM_A) + TAIL]), [])

    def test_a_word_eaten_in_the_middle_of_speech_fails_with_its_time(self):
        cut = LEAD + words(CUT_A) + TAIL
        film = [w for w in cut if w != "zielony"]
        bad = ww.judge([(583.0, 597.0)], [cut], [film])
        self.assertEqual(len(bad), 1)
        self.assertEqual(bad[0][0], 0)
        self.assertTrue(bad[0][1].startswith("583.0-597.0 s: missing"), bad[0])
        self.assertIn("[[zielony]]", bad[0][1])

    def test_the_same_mumble_heard_two_ways_still_fails(self):
        """strict on purpose: 'pędzel do ram' (cut) / 'pędzel dębowy' (film) on one sound is a FAIL to look at, never passed by a
        rule"""
        bad = ww.judge([(1951.8, 1965.8)], [LEAD + words(CUT_B) + TAIL], [LEAD + words(FILM_B) + TAIL])
        self.assertEqual(len(bad), 1)
        self.assertIn("[[do ram]]", bad[0][1])

    def test_the_film_edges_are_not_judged(self):
        cut = [["a", "b", "c"] + words(CUT_A) + ["x", "y", "z"]]
        film = [words(CUT_A)]
        self.assertEqual(ww.judge([(0.0, 14.0)], cut, film), [])

    def test_words_are_counted_across_windows_for_the_edges(self):
        cut = [LEAD + words("pierwsze okno"), words("drugie okno z treścią") + TAIL]
        film = [LEAD + words("pierwsze okno"), words("drugie okno") + TAIL]
        bad = ww.judge([(0.0, 60.0), (60.0, 120.0)], cut, film)
        self.assertEqual(len(bad), 1)
        self.assertEqual(bad[0][0], 1)
        self.assertTrue(bad[0][1].startswith("60.0-120.0 s:"), bad[0])



def speech(sec: float, seed: int = 1) -> np.ndarray:
    """noise shaped by a 4 Hz syllable envelope with short gaps: frames_db sees speech in it"""
    rng = np.random.default_rng(seed)
    t = np.arange(int(sec * ww.SR)) / ww.SR
    env = np.clip(np.sin(2 * np.pi * 4 * t), 0, None) ** 0.5 * (0.6 + 0.4 * np.sin(2 * np.pi * 0.3 * t))
    return (0.2 * env * rng.standard_normal(len(t))).astype(np.float32)


def tilt(y: np.ndarray, db: float) -> np.ndarray:
    """the voice repair's EQ in small: the treble raised by `db`"""
    hi = y - np.convolve(y, np.ones(8) / 8, mode="same")
    return (y + (10 ** (db / 20) - 1) * hi).astype(np.float32)


class SoundGapTest(unittest.TestCase):
    """calibrated on a 2 h film: the same speech 2.5-6.5 dB, 0.4 s lost 24.9-141 dB (SIG_FAIL_DB = 12)"""
    def test_the_same_speech_after_an_eq_and_a_shift_is_the_same_sound(self):
        y = speech(20.0)
        film = np.concatenate([np.zeros(1200, np.float32), tilt(y, 8.0)])[:len(y)]  # 25 ms later, treble +8 dB
        db, _ = ww.sound_gap(y, film)
        self.assertLess(db, ww.SIG_FAIL_DB)

    def test_a_lost_syllable_is_a_different_sound_at_its_time(self):
        y = speech(20.0)
        film = y.copy(); i = int(9.0 * ww.SR); film[i:i + int(0.4 * ww.SR)] = 0.0
        db, at = ww.sound_gap(y, film)
        self.assertGreaterEqual(db, ww.SIG_FAIL_DB)
        self.assertAlmostEqual(at, 9.2, delta=0.5)

    def test_settle_keeps_a_mishearing_and_fails_a_loss(self):
        y = speech(20.0); lost = y.copy(); lost[int(5 * ww.SR):int(5.4 * ww.SR)] = 0.0
        flags = [(0, "0.0-20.0 s: missing a [[b]] c | film: -"), (1, "20.0-40.0 s: missing d [[e]] f | film: -")]
        clips = {0: (y, tilt(y, 6.0)), 1: (y, lost)}
        calls = []
        def fake_read(media, a, b):
            calls.append((media, a)); j = int(a // 20); return clips[j][0 if media == "r" else 1]
        with mock.patch.object(ww, "read", side_effect=fake_read):
            lost_lines, warn = ww.settle(flags, [(0.0, 20.0), (20.0, 40.0)], "r", "f")
        self.assertEqual(len(warn), 1); self.assertIn("whisper heard it another way", warn[0])
        self.assertEqual(len(lost_lines), 1); self.assertIn("sound differs", lost_lines[0]); self.assertIn("[[e]]", lost_lines[0])


class SoundGapUnmeasuredTest(unittest.TestCase):
    """a window that cannot be compared is never 'the same sound' (0.0 dB once passed it as a WARN)"""
    def test_an_empty_short_or_flat_film_window_is_not_measured(self):
        y = speech(20.0)
        for film in (np.zeros(0, np.float32), y[:len(y) // 2], y[:ww.SR]):
            with self.assertRaises(ValueError):
                ww.sound_gap(y, film)
        with self.assertRaises(ValueError):
            ww.sound_gap(y, np.zeros_like(y))  # digital silence: flat
        with self.assertRaises(ValueError):
            ww.sound_gap(np.zeros_like(y), y)  # no speech in the cut's window

    def test_settle_does_not_turn_an_unmeasured_window_into_a_warning(self):
        y = speech(20.0)
        with mock.patch.object(ww, "read", side_effect=[y, y[:ww.SR]]), self.assertRaises(ValueError):
            ww.settle([(0, "0.0-20.0 s: missing a [[b]] c | film: -")], [(0.0, 20.0)], "r", "f")


class HearTest(unittest.TestCase):
    def test_a_whisper_failure_is_raised_with_its_log(self):
        with tempfile.TemporaryDirectory() as d, \
             mock.patch.object(ww.subprocess, "run"), \
             mock.patch.object(ww.whisper_bin, "run", side_effect=ww.subprocess.TimeoutExpired("whisper-cli", 14400)):
            with self.assertRaises(RuntimeError) as e:
                ww.hear("r.wav", [(0.0, 60.0)], None, d)
            self.assertIn("whisper on r.wav", str(e.exception))


class MainTest(unittest.TestCase):
    """never a pass without a measurement"""
    def run_main(self, argv, spans=((0.0, 60.0),), heard=(["a", "b", "c", "d", "e", "f", "g"],), lengths=("60.0", "60.0")):
        with mock.patch.object(ww.subprocess, "run", side_effect=[mock.Mock(stdout=x) for x in lengths]), \
             mock.patch.object(ww, "silences", return_value=[]), \
             mock.patch.object(ww, "windows", return_value=list(spans)), \
             mock.patch.object(ww, "hear", return_value=([list(h) for h in heard], "cpu")):
            return ww.main(argv)

    def test_nothing_heard_is_not_measured(self):
        self.assertEqual(self.run_main(["r.wav", "f.mp4"], heard=([],)), 2)

    def test_a_window_with_no_silence_is_not_measured(self):
        self.assertEqual(self.run_main(["r.wav", "f.mp4"], spans=((0.0, 400.0),)), 2)

    def test_the_same_words_pass(self):
        self.assertEqual(self.run_main(["r.wav", "f.mp4"]), 0)

    def test_a_film_of_another_length_is_not_measured(self):
        self.assertEqual(self.run_main(["r.wav", "f.mp4"], lengths=("60.0", "75.0")), 2)

    def test_a_numpy_failure_while_settling_is_not_measured(self):
        cut = (["a", "b", "c", "d", "x", "e", "f", "g"],)
        with mock.patch.object(ww, "settle", side_effect=FloatingPointError("nan")), \
             mock.patch.object(ww, "judge", return_value=[(0, "line")]):
            self.assertEqual(self.run_main(["r.wav", "f.mp4"], heard=cut), 2)

    def test_nothing_heard_in_the_film_is_not_measured(self):
        cut = ["a", "b", "c", "d", "e", "f", "g"]
        with mock.patch.object(ww, "hear", side_effect=[([cut], "cpu"), ([[]], "cpu")]), \
             mock.patch.object(ww.subprocess, "run", side_effect=[mock.Mock(stdout="60.0")] * 2), \
             mock.patch.object(ww, "silences", return_value=[]), mock.patch.object(ww, "windows", return_value=[(0.0, 60.0)]):
            self.assertEqual(ww.main(["r.wav", "f.mp4"]), 2)

    def test_a_lost_word_is_exit_1_and_written_to_json(self):
        with tempfile.TemporaryDirectory() as d, \
             mock.patch.object(ww, "settle", return_value=(["0.0-60.0 s: missing x (sound differs 40.0 dB)"], ["w"])):
            out = f"{d}/r.json"
            self.assertEqual(self.run_main(["r.wav", "f.mp4", "--json", out]), 1)
            data = json.loads(Path(out).read_text(encoding="utf-8"))
            self.assertEqual(len(data["lost"]), 1); self.assertEqual(data["warnings"], ["w"])

    def test_warnings_only_pass_and_a_bad_json_path_is_not_measured(self):
        with mock.patch.object(ww, "settle", return_value=([], ["w"])):
            self.assertEqual(self.run_main(["r.wav", "f.mp4"]), 0)
            self.assertEqual(self.run_main(["r.wav", "f.mp4", "--json", "/nonexistent-dir/x.json"]), 2)

    def test_a_window_length_of_zero_is_refused(self):
        self.assertEqual(ww.main(["r.wav", "f.mp4", "--win", "0"]), 2)

    def test_bad_arguments_are_not_measured(self):
        self.assertEqual(ww.main(["r.wav", "f.mp4", "--win"]), 2)
        self.assertEqual(ww.main(["only-one"]), 2)

    def test_a_tool_failure_is_not_measured(self):
        with mock.patch.object(ww.subprocess, "run", side_effect=ww.subprocess.CalledProcessError(1, "ffprobe")):
            self.assertEqual(ww.main(["r.wav", "f.mp4"]), 2)


if __name__ == "__main__":
    unittest.main()
