"""run_short.sh runs every gate of the shorts loop (phase A 2026-12-05: film_check, music_check, head_check and retake_check
ran only in the long's loop, so the short rules and 26 creator lessons failed nothing). A gate is a `step` line outside a
comment; the checks before the render come before the render, the checks on the render after it."""
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BEFORE = ["readiness.py", "ingest_check.py", "mic_repair.py", "gfx/scene_check.mjs", "gfx/compose_check.mjs", "build_edl.py", "card_camera.py", "captions_continuity.py", "privacy.py",
          "accepted.py", "film_check.py"]  # the plan and the cut, before any render
AFTER = ["music_check.py", "loudness_check.py", "head_check.py", "retake_check.py", "style_diff.py"]                     # the render itself
RENDER = "assemble.py"


def steps(text: str) -> list[str]:
    """every `step <name> ...` line of the loop, comments dropped"""
    return [ln.strip() for ln in (re.sub(r"#.*$", "", x) for x in text.splitlines()) if re.match(r"\s*(?:if [^;]*; then )?step\s", ln)]


class RunShortGatesTest(unittest.TestCase):
    def setUp(self):
        self.steps = steps((ROOT / "run_short.sh").read_text())

    def at(self, script: str) -> int:
        i = next((n for n, s in enumerate(self.steps) if f"/{script}" in s), None)
        if i is None:
            self.fail(f"run_short.sh runs no step with {script}")
        return i

    def test_every_gate_runs_on_its_side_of_the_render(self):
        r = self.at(RENDER)
        for g in BEFORE:
            self.assertLess(self.at(g), r, f"{g} must stop the short before the render")
        for g in AFTER:
            self.assertGreater(self.at(g), r, f"{g} checks the render, so it runs after {RENDER}")

    def test_the_pages_of_web_cards_are_taken_before_they_are_read_for_client_data(self):
        self.assertLess(self.at("gfx/webshot.mjs"), self.at("privacy.py"))

    def test_a_gate_left_in_a_comment_does_not_count(self):
        self.assertEqual(steps("# step film_check python3 film_check.py . short\nstep gen python3 gen.py"), ["step gen python3 gen.py"])


    def test_the_beds_step_outlasts_the_wait_for_the_graphics_card(self):
        limit = subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(ROOT / 'music')!r}); import ace_bed as a; print(a.BEDS_STEP_LIMIT_S - a.GPU_LOCK_WAIT_S)"],
                               capture_output=True, text=True, check=True).stdout
        self.assertGreaterEqual(int(limit), 3600)
        self.assertRegex((ROOT / "run_short.sh").read_text(), r"STEP_TIMEOUT=\$\(python3 -c \"[^\n]*ace_bed\.BEDS_STEP_LIMIT_S[^\n]*\n\s*step beds ")


if __name__ == "__main__":
    unittest.main()
