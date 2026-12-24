"""a caption never goes out and returns inside its own words (Kamil 2026-12-24: one caption gone for 7
frames where a split card left): build_edl keeps the line up across a card edge and a pause between its words, and
captions_continuity.py fails captions that blink."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from itertools import pairwise
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import captions_continuity as cc
from gfx_types import SPLIT


def cap(start: float, end: float, text: str, style: str = "Cap") -> str:
    return f"Dialogue: 0,0:00:{start:05.2f},0:00:{end:05.2f},{style},,0,0,0,,{{\\an5\\pos(540,1040)}}{text}"


class GateTest(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="cap-gate-"))
        self.addCleanup(shutil.rmtree, self.d, True)

    def run_gate(self, *lines: str, **edl) -> subprocess.CompletedProcess:
        (self.d / "c.ass").write_text("\n".join(["[Events]", *lines]) + "\n")
        (self.d / "edl.json").write_text(json.dumps({"subs": "c.ass", "overlays": [{"id": "ogrod", "at": 23.763, "dur": 9.14}], **edl}))
        return subprocess.run([sys.executable, str(ROOT / "captions_continuity.py"), str(self.d / "edl.json")],
                              capture_output=True, text=True, check=False)

    def test_a_blink_fails_and_names_the_card(self):  # colour and pop tags differ, the words are one caption
        r = self.run_gate(cap(32.78, 32.90, "{\\c&HC4E22D&}KWITNĄ{\\c&HFFFFFF&} W MAJU"), cap(33.12, 33.28, "KWITNĄ W MAJU"))
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("'KWITNĄ W MAJU' gone 32.90-33.12 s", r.stdout)
        self.assertIn("card ogrod leaves at 32.90 s", r.stdout)

    def test_what_is_no_blink_passes(self):
        for name, lines in {
            "back to back": (cap(1.0, 1.2, "A B"), cap(1.2, 1.5, "A B")),
            "a long absence": (cap(1.0, 1.2, "A B"), cap(1.7, 1.9, "A B")),
            "another line next": (cap(1.0, 1.2, "A"), cap(1.3, 1.5, "B")),
            "another line in between": (cap(1.0, 1.2, "A"), cap(1.2, 1.3, "B"), cap(1.3, 1.5, "A")),
            "the hook title is no caption": (cap(0.0, 1.0, "A", "Hook"), cap(1.1, 1.5, "A")),
        }.items():
            with self.subTest(name):
                r = self.run_gate(*lines)
                self.assertEqual(r.returncode, 0, r.stdout)

    def test_no_burned_captions_passes_and_an_empty_file_fails(self):
        self.assertEqual(self.run_gate(subs=None).returncode, 0)
        self.assertEqual(self.run_gate().returncode, 1)


class BuildEdlCaptionTest(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="cap-build-"))
        self.addCleanup(shutil.rmtree, self.d, True)

    def build(self, words: list, **extra) -> list[tuple[float, float, str]]:
        (self.d / "rec.cw.json").write_text(json.dumps({"transcription": [
            {"offsets": {"from": round(a * 1000), "to": round(b * 1000)}, "text": t} for a, b, t in words]}))
        (self.d / "rec.sil").write_text("silence_start: 0\nsilence_end: 1.0\nsilence_start: 4.6\nsilence_end: 6\n")
        plan = {"words": "rec.cw.json", "sil": "rec.sil", "src": "rec.mp4", "keeps": [[0, len(words) - 1]], "edl_out": "edl.json",
                "vertical": True, "ass_out": "c.ass", **extra}
        (self.d / "plan.json").write_text(json.dumps(plan))
        for script, arg in (("build_edl.py", "plan.json"), ("captions_continuity.py", "edl.json")):
            r = subprocess.run([sys.executable, str(ROOT / script), arg], cwd=self.d, capture_output=True, text=True, check=False)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.ass = [ln for ln in (self.d / "c.ass").read_text().splitlines() if ln.startswith("Dialogue: 0,")]
        return cc.captions("\n".join(self.ass))

    def card(self, **extra) -> dict:
        (self.d / "specs.json").write_text(json.dumps([{"id": "w1", "type": "web", "canvas": "v", "dur": 0.6, "url": "https://example.com/"}]))
        return {"gfx": [{"id": "w1", "word": 0, "lead": 0.0}], "gfx_specs": "specs.json", "gfx_dir": str(self.d), "caption_pop": True, **extra}

    def assert_unbroken(self, events: list):
        for a, b in pairwise(events):
            self.assertAlmostEqual(a[1], b[0], delta=0.001, msg=str(events))

    def test_a_card_leaving_mid_word_moves_the_line_without_a_hole(self):
        events = self.build([(1.0, 1.3, " raz"), (1.4, 1.52, " dwa"), (1.95, 2.2, " trzy")], **self.card())
        (o,) = json.loads((self.d / "edl.json").read_text())["overlays"]
        self.assert_unbroken(events)
        edge = o["at"] + o["dur"]
        after = [ln for ln, e in zip(self.ass, events, strict=True) if abs(e[0] - edge) <= 0.01]
        self.assertEqual(len(after), 1, self.ass)  # the word's event is split at the card's end
        self.assertNotIn(f"\\pos(540,{SPLIT['caption_y']})", after[0])
        self.assertIn(f"\\pos(540,{SPLIT['caption_y']})", self.ass[0])
        self.assertEqual(sum("\\fscx60" in ln for ln in self.ass), 1)  # the second half of a word does not pop again

    def test_one_caption_level_needs_no_split(self):
        events = self.build([(1.0, 1.3, " raz"), (1.4, 1.52, " dwa"), (1.95, 2.2, " trzy")], **self.card(caption_level=1040))
        self.assert_unbroken(events)
        self.assertEqual(len(events), 3, self.ass)

    def test_a_pause_inside_a_line_does_not_take_it_down(self):  # the word + 0.6 s cap left a 0.58 s hole
        events = self.build([(1.0, 1.1, " raz"), (2.1, 2.3, " dwa")])
        self.assertEqual(len(events), 2, self.ass)
        self.assert_unbroken(events)


if __name__ == "__main__":
    unittest.main()
