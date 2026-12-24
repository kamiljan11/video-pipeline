"""assemble.py checks rough.mkv for doubled frames while stage 2 draws, and a doubled cut never becomes a film
(2026-12-08: five full 2K renders learned of the phone's doubled frames only at the end)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.test_ingest_check import (
    synthetic,  # a moving gradient with every 5th frame doubled, with sound
)


@unittest.skipUnless(shutil.which("ffmpeg"), "no ffmpeg")
class RoughCheck(unittest.TestCase):
    def run_assemble(self, dup_every: int, name: str = "edl", **env: str) -> tuple[subprocess.CompletedProcess, Path]:
        d = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, d)
        synthetic(d / "src.mp4", dup_every=dup_every)
        edl = {"sources": {"A": str(d / "src.mp4")}, "segments": [{"src": "A", "in": 0.0, "out": 5.9}], "w": 160, "h": 96,
               "src_w": 160, "src_h": 96, "out_name": "final.mp4", "seg_exact": True}
        (d / f"{name}.json").write_text(json.dumps(edl)); o = d / "out"; o.mkdir()
        if env.pop("EDL_TXT", None):
            (d / f"{name}.txt").write_text("raz dwa trzy\n")
        r = subprocess.run([sys.executable, str(ROOT / "assemble.py"), str(d / f"{name}.json"), str(o)], capture_output=True, text=True,
                           check=False, timeout=300, env={**os.environ, "VP_ENCODER": "x264", **env})
        return r, o

    def test_doubled_rough_cut_stops_the_film(self):
        r, o = self.run_assemble(5)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("RoughCheckFailed", r.stderr)
        self.assertIn("doubled frames", (o / "rough_smooth.log").read_text())
        self.assertFalse((o / "final.mp4").exists())

    def test_a_stopped_film_leaves_no_early_check_running(self):  # pg-review round 3 code-3: orphaned checks
        r, o = self.run_assemble(5, EDL_TXT="1")
        self.assertNotEqual(r.returncode, 0)
        left = subprocess.run(["pgrep", "-f", str(o.parent)], capture_output=True, text=True, check=False).stdout.split()
        self.assertEqual(left, [], "an early check outlived assemble")

    def test_clean_rough_cut_goes_on(self):
        r, o = self.run_assemble(10**9)  # no frame doubled
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        self.assertIn("doubled 0", (o / "rough_smooth.log").read_text())

    def test_the_dip_preflight_runs_next_to_a_film_with_its_edl_text(self):
        r, o = self.run_assemble(10**9, EDL_TXT="1")
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        self.assertIn("words mix: no plan", (o / "words_mix.log").read_text())  # started; no plan_<n>.json here: not measured

    def test_switch_off(self):
        r, o = self.run_assemble(5, VP_ROUGH_SMOOTH="off")
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        self.assertFalse((o / "rough_smooth.log").exists())

    def test_a_long_has_its_music_and_effects_measured_before_the_picture(self):
        """K136 (NOTES_LOG 182): music_check --long (one level) and sfx_audible --long run on the sound of a long while the picture is still
        to come; a long whose mix cannot be measured (this one has no music) stops before the film is made"""
        r, o = self.run_assemble(10**9, name="edl_long")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("RoughCheckFailed", r.stderr)
        self.assertIn("music_check", (o / "music_level.log").read_text())
        self.assertTrue((o / "sfx_heard.log").exists())
        self.assertFalse((o / "final.mp4").exists())

    def test_a_short_is_not_held_to_the_early_check_of_a_long(self):
        r, o = self.run_assemble(10**9)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        self.assertFalse((o / "music_level.log").exists() or (o / "sfx_heard.log").exists())


if __name__ == "__main__":
    unittest.main()
