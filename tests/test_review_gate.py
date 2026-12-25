"""review_gate.py: no full render of a short Kamil has not watched as a preview (NOTES_LOG 122)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import review_gate


class ReviewGateTest(unittest.TestCase):
    def setUp(self):
        self.w = Path(tempfile.mkdtemp(prefix="review-gate-"))
        (self.w / "edl_short.json").write_text(json.dumps({"segments": []}))

    def notes(self, **st):
        (self.w / "review_notes_short.json").write_text(json.dumps({"film": "short", "notes": [], **st}))
        return review_gate.check(self.w, "short")

    def test_a_short_rendered_without_a_preview_is_refused(self):  # shorts 1-3 2026-12-04/05: no preview, no comments
        ok, why = review_gate.check(self.w, "short")
        self.assertFalse(ok); self.assertIn("no preview review", why)
        self.assertFalse(self.notes(done=False)[0])
        sha = review_gate.edl_sha(self.w, "short")
        self.assertTrue(self.notes(done=True, edl_sha=sha)[0])
        (self.w / "edl_short.json").write_text(json.dumps({"segments": [{"in": 0, "out": 1}]}))
        self.assertIn("cut changed", self.notes(done=True, edl_sha=sha)[1])

    def test_the_beds_written_after_the_dry_run_are_no_new_cut(self):
        sha = review_gate.edl_sha(self.w, "short")
        (self.w / "edl_short.json").write_text(json.dumps({"segments": [], "music": "/w/music.wav", "sfx": "/w/sfx.wav",
                                                           "music_source": "ace"}))
        self.assertTrue(self.notes(done=True, edl_sha=sha)[0])
        (self.w / "edl_short.json").write_text(json.dumps({"segments": [], "music": "/w/music.wav", "tail": 2.0}))
        self.assertIn("cut changed", self.notes(done=True, edl_sha=sha)[1])

    def test_every_note_needs_its_fix(self):
        n = {"t": 3.2, "text": "za szybko"}
        ok, why = self.notes(done=True, notes=[n])
        self.assertFalse(ok); self.assertIn("za szybko", why)
        self.assertFalse(self.notes(done=True, notes=[{**n, "fixed": "ok"}])[0])  # no real fix named
        self.assertTrue(self.notes(done=True, notes=[{**n, "fixed": "card 0.8 s longer"}])[0])

    def test_run_short_waits_for_it_on_full_and_opens_it_on_dry(self):
        sh = (ROOT / "run_short.sh").read_text()
        self.assertIn('[ -n "${2:-}" ] || step review_gate', sh)
        self.assertIn("review_player.py\" add . short", sh)  # the dry film goes on the one preview page (NOTES_LOG 123)
        self.assertLess(sh.index("step review_gate"), sh.index("step beds"))  # before the expensive steps

    def test_a_bad_notes_file_is_a_named_fail(self):
        self.assertIn("not a list", self.notes(done=True, notes="x")[1])
        (self.w / "review_notes_short.json").write_text("[]")
        self.assertFalse(review_gate.check(self.w, "short")[0])

    def test_a_new_cut_starts_a_new_review(self):  # fixed notes of an old cut never pass a new cut
        import review_player
        (self.w / "w.json").write_text(json.dumps({"transcription": []}))
        (self.w / "plan_short.json").write_text(json.dumps({"words": "w.json"}))
        self.notes(done=True, cut_sha="old", notes=[{"t": 1.0, "text": "za szybko", "fixed": "card 0.8 s longer"}])
        rv = review_player.Review(self.w, "short", self.w / "v.mp4")
        self.assertEqual(rv.state["notes"], []); self.assertFalse(rv.state["done"])
        self.assertTrue((self.w / "review_notes_short.old.json").exists())
        rv.save(); self.assertFalse(review_gate.check(self.w, "short")[0])
        rv.done(); self.assertTrue(review_gate.check(self.w, "short")[0])  # the same cut, no notes


if __name__ == "__main__":
    unittest.main()
