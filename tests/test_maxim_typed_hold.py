"""A maxim typed on the spoken words must outlive its last letter (Kamil 24.11: the sentence was gone mid-word)."""
from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
film_check = __import__("film_check")


class TypedHold(unittest.TestCase):
    def test_char_max_matches_maxim_lib(self):
        js = (ROOT / "gfx" / "maxim_lib.mjs").read_text()
        m = re.search(r"CHAR_MAX = ([\d.]+)", js)
        self.assertIsNotNone(m)
        self.assertEqual(float(m.group(1)) if m else None, film_check.MAXIM_CHAR_MAX)

    def test_last_word_said_at_the_end_needs_more_time(self):  # the last word said 0.1 s before the card ends
        sp = {"type": "maxim", "text": "Ten plan na jutro będzie *niemożliwy*", "at": [0.2, 0.73, 0.87, 1.44, 5.09, 5.51], "dur": 5.6}
        need = film_check.typed_need(sp)
        self.assertAlmostEqual(need, 5.51 + 0.045 * 10 + film_check.TYPED_READ, places=2)
        self.assertGreater(film_check.reading_need(sp), sp["dur"])  # the gate (cards_shorter_than_reading) now flags it
        self.assertGreaterEqual(film_check.reading_need({**sp, "drawn": True}), need)  # a long drawn maxim too

    def test_untimed_or_other_cards_are_unchanged(self):
        self.assertEqual(film_check.typed_need({"type": "maxim", "text": "a b"}), 0.0)  # even pace: maxim_lib leaves 40 % to read
        self.assertEqual(film_check.typed_need({"type": "kw", "text": "a b", "at": [0, 1]}), 0.0)
        self.assertEqual(film_check.typed_need({"type": "maxim", "text": "a b c", "at": [0, "x", 1]}), 0.0)
        self.assertEqual(film_check.typed_need({"type": "maxim", "text": "a b c", "at": [0, 1]}), 0.0)  # count differs: even pace
        self.assertEqual(film_check.typed_need({"type": "maxim", "text": "a b", "at": [0, float("inf")]}), 0.0)
        self.assertEqual(film_check.typed_need({"type": "maxim", "text": "a b", "at": [True, 1]}), 0.0)
        # words split like maxim_lib maximWords: a lone star toggles, a star inside a word is dropped
        self.assertAlmostEqual(film_check.typed_need({"type": "maxim", "text": "a * bb * foo*bar", "at": [0, 1, 2]}), 2 + 0.045 * 6 + 1.5, places=2)
        early = {"type": "maxim", "text": "Pierwszy projekt *zaufanie*", "at": [0.2, 0.6, 1.0], "dur": 5.0}
        self.assertLess(film_check.typed_need(early), early["dur"])  # said early: no change


if __name__ == "__main__":
    unittest.main()
