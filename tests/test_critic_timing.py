"""critic.py film times = build_edl's: frame-exact pieces (seg_exact) and pieces out of source order (2026-11-09 v5 long:
a false C2 "zoom 1.12 pod ramką k_przestac" because critic added raw piece lengths)."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import timeline


class CriticTimingTest(unittest.TestCase):
    def run_critic(self, exact: bool, card_at: float | None = None) -> str:
        d = Path(tempfile.mkdtemp(prefix="critic-")); self.addCleanup(shutil.rmtree, d, True)
        a_out = 10.0 + 0.4 / timeline.FPS  # raw 10.013 s; whole frames 10.0 s
        end = timeline.piece_len({"in": 0.0, "out": a_out}, exact)
        words = {"transcription": [{"text": " słowo", "offsets": {"from": i * 500, "to": i * 500 + 400}} for i in range(60)]}
        (d / "w.json").write_text(json.dumps(words))
        (d / "edl.json").write_text(json.dumps({"seg_exact": exact, "segments": [
            {"in": 0.0, "out": a_out, "zoom": 1.12}, {"in": 12.0, "out": 25.0, "zoom": 1.0}],
            "overlays": [{"id": "k", "at": end if card_at is None else card_at, "dur": 3.0}]}))
        (d / "specs.json").write_text(json.dumps([{"id": "k", "type": "kw", "text": "Przestań dokładać blokady"}]))
        (d / "plan.json").write_text(json.dumps({"edl_out": "edl.json", "words": "w.json", "gfx_specs": "specs.json", "seg_exact": exact}))
        r = subprocess.run([sys.executable, str(HERE / "critic.py"), "plan.json"], cwd=d, capture_output=True, text=True, timeout=60, check=False)
        return r.stdout + r.stderr

    def test_a_card_right_after_a_zoomed_frame_exact_piece_is_not_under_the_zoom(self):
        self.assertNotIn("C2", self.run_critic(True))

    def test_a_card_inside_the_zoomed_piece_is_still_an_error(self):
        self.assertIn("C2", self.run_critic(True, card_at=8.0))
        self.assertIn("C2", self.run_critic(False, card_at=8.0))


class CriticEndScreenTest(unittest.TestCase):
    """C6 (Kamil 2026-12-06 "freeze na koncu"): the long's end screen is an end card over his last live words; --fix never
    pads a frozen tail any more (film_check long.tail_live)"""
    def run_critic(self, end_at: float | None) -> tuple[str, dict]:
        d = Path(tempfile.mkdtemp(prefix="critic-")); self.addCleanup(shutil.rmtree, d, True)
        words = {"transcription": [{"text": " słowo", "offsets": {"from": i * 500, "to": i * 500 + 400}} for i in range(60)]}
        (d / "w.json").write_text(json.dumps(words))
        ovs = [] if end_at is None else [{"id": "endc", "at": end_at, "dur": 30.0 - end_at}]
        (d / "edl.json").write_text(json.dumps({"segments": [{"in": 0.0, "out": 30.0, "zoom": 1.0}], "overlays": ovs, "tail": 0}))
        (d / "specs.json").write_text(json.dumps([{"id": "endc", "type": "end", "text": "Dzięki", "look": "paper", "over_face": True}]))
        (d / "plan.json").write_text(json.dumps({"edl_out": "edl.json", "words": "w.json", "gfx_specs": "specs.json", "tail": 0}))
        r = subprocess.run([sys.executable, str(HERE / "critic.py"), "plan.json", "--fix"], cwd=d, capture_output=True, text=True, timeout=60, check=False)
        return r.stdout + r.stderr, json.loads((d / "plan.json").read_text())

    def test_a_live_end_card_of_5_s_is_the_end_screen(self):
        out, plan = self.run_critic(24.8)
        self.assertNotIn("C6", out)
        self.assertEqual(plan["tail"], 0)

    def test_no_end_card_warns_and_never_pads_a_frozen_tail(self):
        for at in (None, 27.0):  # none, or 3 s only
            out, plan = self.run_critic(at)
            self.assertIn("C6", out)
            self.assertEqual(plan["tail"], 0)  # was "tail=8": a frozen last frame


class CriticEmphFixTest(unittest.TestCase):
    """--fix adds an emphasis zoom to a static stretch once: a 2 h film (2026-12-17) gained 163 of them on every
    run (2041 -> 2204 -> 2367) while the stretches stayed static (C1), so its EDL changed after each dry run and dry_run.py
    refused the full render"""
    def test_a_second_fix_adds_no_emph_to_a_stretch_that_has_one(self):
        d = Path(tempfile.mkdtemp(prefix="critic-")); self.addCleanup(shutil.rmtree, d, True)
        words = {"transcription": [{"text": " słowo.", "offsets": {"from": i * 500, "to": i * 500 + 400}} for i in range(240)]}
        (d / "w.json").write_text(json.dumps(words))
        (d / "edl.json").write_text(json.dumps({"segments": [{"in": 0.0, "out": 120.0, "zoom": 1.0}], "overlays": [], "tail": 0}))
        (d / "specs.json").write_text("[]")
        (d / "plan.json").write_text(json.dumps({"edl_out": "edl.json", "words": "w.json", "gfx_specs": "specs.json", "tail": 0,
                                                 "keeps": [[0, 239]]}))
        counts = []
        for _ in range(2):  # the edl is not rebuilt: the stretch stays static, as when build_edl cannot use the emph
            subprocess.run([sys.executable, str(HERE / "critic.py"), "plan.json", "--fix"], cwd=d, capture_output=True, text=True, timeout=60, check=False)
            counts.append(len(json.loads((d / "plan.json").read_text()).get("emph", [])))
        self.assertGreater(counts[0], 0)
        self.assertEqual(counts[1], counts[0])


if __name__ == "__main__":
    unittest.main()
