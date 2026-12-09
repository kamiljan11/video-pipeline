"""words_check.py mix: the dip preflight before the picture (2026-12-07: 9.5 dB voice over the bed at 110.6 s)"""
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import words_check as w  # after the path insert: the scripts are not a package

SR = w.SR


def tone(seconds: float, db: float) -> np.ndarray:
    t = np.arange(int(seconds * SR)) / SR
    return (10 ** (db / 20) * np.sqrt(2) * np.sin(2 * np.pi * 220 * t)).astype(np.float32)


class Mix(unittest.TestCase):
    def setUp(self):
        self.voice = tone(10, -20)
        self.bed = tone(10, -35)  # 15 dB under the voice
        self.bed[int(6 * SR):int(7 * SR)] = tone(1, -28.5)[:SR]  # a dip too shallow: 8.5 dB at 6-7 s
        self.loc = {"times": [(1.0, 1.5), (6.2, 6.7), (8.0, 8.4)], "segments": [{"src": "A", "in": 0.0, "out": 10.0}]}

    def test_a_word_under_the_bed_is_named_with_its_time(self):
        bad, n = w.masked(self.voice, self.bed, self.loc)
        self.assertEqual(n, 3)
        self.assertEqual(len(bad), 1)
        self.assertAlmostEqual(bad[0][0], 8.5, delta=0.3)
        self.assertAlmostEqual(bad[0][1], 6.2, delta=0.2)

    def test_mix_exit_codes(self):
        with mock.patch.object(w, "plan_times", return_value=self.loc), mock.patch.object(w, "stems", return_value=(self.voice, self.bed)):
            self.assertEqual(w.mix(Path("a.json"), Path("edl_x.txt")), 1)
        clean = tone(10, -35)
        with mock.patch.object(w, "plan_times", return_value=self.loc), mock.patch.object(w, "stems", return_value=(self.voice, clean)):
            self.assertEqual(w.mix(Path("a.json"), Path("edl_x.txt")), 0)
        with mock.patch.object(w, "plan_times", return_value=None):
            self.assertEqual(w.mix(Path("a.json"), Path("edl_x.txt")), 0)  # a preview without a plan: not measured
        with mock.patch.object(w, "plan_times", return_value=self.loc), mock.patch.object(w, "stems", return_value=None):
            self.assertEqual(w.mix(Path("a.json"), Path("edl_x.txt")), 1)  # could not measure = fail, never a silent pass


if __name__ == "__main__":
    unittest.main()
