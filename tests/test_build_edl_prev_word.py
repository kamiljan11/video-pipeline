"""build_edl: a keep starts after the cut word before it, unless that word's end runs into the kept word.

Whisper can stretch a word's end over a retake: on 2026-12-16 a cut word ended 1.8 s after the second go it was cut for had
begun, so the keep started 1.9 s late and a whole sentence was lost (words_check found it in the dry run)."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def segments(words: list[tuple[str, int, int]], keeps: list) -> list[dict]:
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "rec.cw.json").write_text(json.dumps({"transcription": [
            {"offsets": {"from": a, "to": b}, "text": f" {t}"} for t, a, b in words]}))
        (Path(d) / "rec.sil").write_text("")
        (Path(d) / "plan.json").write_text(json.dumps({"words": "rec.cw.json", "sil": "rec.sil", "src": "rec.mp4",
                                                       "keeps": keeps, "edl_out": "edl.json"}))
        r = subprocess.run([sys.executable, str(ROOT / "build_edl.py"), "plan.json"], cwd=d, capture_output=True, text=True,
                           check=False)
        if r.returncode:
            raise AssertionError(r.stderr)
        return json.loads((Path(d) / "edl.json").read_text())["segments"]


class PrevWord(unittest.TestCase):
    def test_a_cut_word_whose_end_runs_into_the_kept_word_does_not_push_the_start(self):
        segs = segments([("a", 1000, 1300), ("to", 1500, 4000), ("I", 2500, 2700), ("druga", 2750, 3100)], [[0, 0], [2, 3]])
        self.assertAlmostEqual(segs[-1]["in"], 2.4, delta=0.05)  # the word's own start - PRE, not 4.02 after "to"

    def test_a_cut_word_that_ends_before_the_kept_word_still_holds_the_start_after_it(self):
        segs = segments([("a", 1000, 1300), ("eee", 1500, 2450), ("I", 2500, 2700), ("druga", 2750, 3100)], [[0, 0], [2, 3]])
        self.assertAlmostEqual(segs[-1]["in"], 2.47, delta=0.005)  # "eee" ends 2.45 -> + 0.02, after the PRE start 2.4

    def test_touching_or_nearly_touching_words_keep_the_start_after_the_cut_word(self):
        for end, want in ((2500, 2.52), (2490, 2.51), (2470, 2.49)):
            segs = segments([("a", 1000, 1300), ("eee", 1500, end), ("I", 2500, 2700), ("druga", 2750, 3100)], [[0, 0], [2, 3]])
            self.assertAlmostEqual(segs[-1]["in"], want, delta=0.005, msg=f"cut word ends {end} ms")


if __name__ == "__main__":
    unittest.main()
