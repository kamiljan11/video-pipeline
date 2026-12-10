"""text_scale.py: word heights from tesseract tsv, hero share per short (no video, no OCR: the tsv is given).

  python3 -m unittest tests.test_text_scale
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import text_scale  # after the path insert: the scripts are not a package

HEAD = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext"


def row(h: int, conf: float, text: str) -> str:
    return f"5\t1\t1\t1\t1\t1\t10\t10\t100\t{h}\t{conf}\t{text}"


class TextScaleTest(unittest.TestCase):
    def test_only_sure_words_count(self):
        tsv = "\n".join([HEAD, row(80, 91, "Opus"), row(30, 40, "noise"), row(90, 95, "$$"), row(25, 88, "ok"), row(40, 88, "Sonnet"),
                         "4\t1\t1\t1\t1\t0\t0\t0\t0\t0\t-1\t"])
        self.assertEqual(text_scale.word_heights(tsv), [80, 40])  # low conf, no letters, 2 letters and line rows dropped

    def test_summary_names_the_hero_share(self):
        s = text_scale.summary([[80, 30], [40], [], [65]])
        self.assertEqual((s["frames"], s["with_text"], s["tallest_p50"]), (4, 3, 65))
        self.assertEqual(s["hero_share"], 0.5)  # 2 of 4 sampled frames carry a word >= 60 px
        self.assertEqual(text_scale.summary([])["hero_share"], 0.0)


if __name__ == "__main__":
    unittest.main()
