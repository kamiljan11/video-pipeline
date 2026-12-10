"""plan_defaults.fill: the plan wins over a generator's default (2026-11-23 music_db -15 -> -10 on a card rebuild)."""
import io
import sys
import unittest
from contextlib import redirect_stderr
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import plan_defaults


class FillTest(unittest.TestCase):
    def test_the_plan_value_wins_over_a_different_default_and_is_said(self):
        plan = {"music_db": -17}
        err = io.StringIO()
        with redirect_stderr(err):
            plan_defaults.fill(plan, {"music_db": -10, "sfx_style": "v2"}, "build_gfx_podcast")
        self.assertEqual(plan["music_db"], -17)
        self.assertEqual(plan["sfx_style"], "v2")  # missing key -> the default
        self.assertIn("plan keeps music_db=-17 (default -10)", err.getvalue())

    def test_a_rebuild_keeps_the_value_and_reaches_the_render(self):  # plan -17 -> build_edl reads -17
        import json
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "plan_long.json"
            p.write_text(json.dumps({"music_db": -17}))
            for _ in range(2):  # the generator runs again, as on every card rebuild
                plan = json.loads(p.read_text())
                with redirect_stderr(io.StringIO()):
                    plan_defaults.fill(plan, {"music_db": -10})
                p.write_text(json.dumps(plan))
            self.assertEqual(json.loads(p.read_text())["music_db"], -17)
            # and build_edl hands that value to the render (edl.json -> assemble.py)
            import subprocess
            root = Path(__file__).resolve().parents[1]
            (Path(d) / "rec.cw.json").write_text(json.dumps({"transcription": [
                {"offsets": {"from": 1000, "to": 1500}, "text": " a"}, {"offsets": {"from": 1600, "to": 2900}, "text": " b"}]}))
            (Path(d) / "rec.sil").write_text("silence_start: 0\nsilence_end: 1.0\n")
            plan = json.loads(p.read_text())
            plan.update({"words": "rec.cw.json", "sil": "rec.sil", "src": "rec.mp4", "keeps": [[0, 1]], "edl_out": "edl.json"})  # word indices
            p.write_text(json.dumps(plan))
            r = subprocess.run([sys.executable, str(root / "build_edl.py"), p.name], cwd=d, capture_output=True, text=True, check=False)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(json.loads((Path(d) / "edl.json").read_text())["music_db"], -17)

    def test_equal_values_say_nothing(self):
        err = io.StringIO()
        with redirect_stderr(err):
            plan_defaults.fill({"music_db": -10}, {"music_db": -10})
        self.assertEqual(err.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
