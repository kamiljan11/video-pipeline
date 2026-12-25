"""run_short.sh runs every gate of the shorts loop (phase A 2026-12-05: film_check, music_check, head_check and retake_check
ran only in the long's loop, so the short rules and 26 creator lessons failed nothing). A gate is a `step` line outside a
comment; the checks before the render come before the render, the checks on the render after it."""
import fcntl
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BEFORE = ["readiness.py", "ingest_check.py", "mic_repair.py", "gfx/scene_check.mjs", "gfx/compose_check.mjs", "build_edl.py", "card_camera.py", "captions_continuity.py", "privacy.py",
          "accepted.py", "film_check.py"]  # the plan and the cut, before any render
AFTER = ["music_check.py", "loudness_check.py", "head_check.py", "short_shots.py", "retake_check.py", "style_diff.py"]                     # the render itself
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
        """5400 s, the limit of the other steps, killed a bed that still waited in the queue (2026-12-18)"""
        limit = subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(ROOT / 'music')!r}); import ace_bed as a; print(a.BEDS_STEP_LIMIT_S - a.GPU_LOCK_WAIT_S)"],
                               capture_output=True, text=True, check=True).stdout
        self.assertGreaterEqual(int(limit), 3600)
        text = (ROOT / "run_short.sh").read_text()
        self.assertRegex(text, r"beds_limit=\$\(python3 -c \"[^\n]*ace_bed\.BEDS_STEP_LIMIT_S[^\n]*\n\s*\|\| \{ echo \"FAIL beds[^\n]*exit 1; \}")
        self.assertRegex(text, r"STEP_TIMEOUT=\$beds_limit \\\n\s*step beds ")  # never the 5400 s of the others without a word

    def test_the_cards_are_drawn_while_the_music_waits_and_the_mix_waits_for_the_music(self):
        lines = [ln.strip() for ln in (ROOT / "run_short.sh").read_text().splitlines()]
        first = lambda want: next(i for i, ln in enumerate(lines) if want(ln))
        beds = first(lambda ln: ln.startswith("step beds ")); wait = first(lambda ln: ln.startswith('wait "$beds_pid"'))
        self.assertTrue(lines[beds].endswith("&"), "make_beds runs in the background")
        self.assertLess(beds, first(lambda ln: ln.startswith("step gfx "))); self.assertLess(first(lambda ln: ln.startswith("step gfx ")), wait)
        self.assertLess(wait, first(lambda ln: ln.startswith("step asm "))); self.assertIn("exit 1", lines[wait])
        self.assertEqual(lines[wait + 1].split("#")[0].strip(), 'beds_pid=""')

    def test_a_run_that_stops_early_takes_its_music_down(self):
        """the function of the trap, run for real: a live job in the background and a systemctl that writes down what it is asked. A bed left
        alone holds the graphics card while every other film waits (2026-12-18)"""
        text = (ROOT / "run_short.sh").read_text()
        self.assertIn("trap kill_beds EXIT", text)
        fn = text[text.index("kill_beds() {"):text.index("trap kill_beds EXIT")]
        with tempfile.TemporaryDirectory() as d:
            log = Path(d) / "calls"
            (Path(d) / "systemctl").write_text(f'#!/bin/bash\necho "$*" >> {log}\ncase "$*" in *"show -p ControlGroup"*) echo /nocg ;; esac\n')
            (Path(d) / "systemctl").chmod(0o755)
            script = f"""export PATH={d}:$PATH; beds_unit=vp-beds-test
{fn}
sleep 30 & beds_pid=$!
kill_beds; sleep 0.2
kill -0 "$beds_pid" 2>/dev/null && echo ALIVE || echo GONE
beds_pid=""; kill_beds; echo AFTER_THE_WAIT"""
            out = subprocess.run(["bash", "-c", script], capture_output=True, text=True, timeout=10, check=True).stdout
            calls = log.read_text()
        self.assertIn("GONE", out); self.assertIn("AFTER_THE_WAIT", out)
        self.assertIn("kill --signal=KILL vp-beds-test.scope", calls)
        self.assertEqual(calls.count("vp-beds-test.scope"), 2)  # asked and killed once: after the wait there is nothing to stop

    def test_one_run_per_folder(self):
        """a precheck and a run in one folder would write over each other's cut"""
        with tempfile.TemporaryDirectory() as d, open(Path(d) / ".run.lock", "w") as f:
            fcntl.flock(f, fcntl.LOCK_EX); (Path(d) / "edl.json").write_text("{}")
            r = subprocess.run(["bash", str(ROOT / "run_short.sh"), d], capture_output=True, text=True, timeout=60, check=False)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr); self.assertIn("FAIL busy", r.stdout)
            self.assertTrue((Path(d) / "edl.json").exists(), "nothing of the other run is touched")

if __name__ == "__main__":
    unittest.main()
