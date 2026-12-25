"""precheck_short.sh and freeze.sh run for real over programs that only say yes or no: which failures end up in one report, what stops at
once, whose copy of the script may say PRECHECK_OK. No recording, no graphics card, no render."""
import fcntl
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STUB = """import os, sys
name = {name!r} or os.path.basename(sys.argv[0]).split(".")[0]
if name == "assemble": open("rough.mkv", "w").write("x")
if name == "assemble" and "hair" in os.environ.get("STUB_FAIL", ""): print("head touches the top of the crop"); sys.exit(1)
if name == "tile_fit": print("tile_fit: FAIL set the plan's \\"breakout\\": 400, \\"face_anchor\\": 0.47 (measured)")
sys.exit(1 if name in os.environ.get("STUB_FAIL", "").split(",") else 0)
"""


def steps(text: str) -> list[str]:
    """the names of the checks a script makes, in order, comments left out"""
    code = "\n".join(re.sub(r"(^|\s)#.*$", "", ln) for ln in text.splitlines())
    return re.findall(r"(?:^|then|if|;)\s*(?:[A-Z_]+=\S+\s+)*(?:step|gate|run) ([a-z]\w+)", code, re.MULTILINE)


class Precheck(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        self.repo, self.film = Path(d.name) / "repo", Path(d.name) / "work"
        (self.repo / "gfx").mkdir(parents=True); self.film.mkdir()
        text = (ROOT / "precheck_short.sh").read_text()
        for f in ("precheck_short.sh", "freeze.sh"): shutil.copy(ROOT / f, self.repo)
        for tool in set(re.findall(r'"\$P/(\w+\.py)"', text)): (self.repo / tool).write_text(STUB.format(name=""))
        for tool in set(re.findall(r'"\$P/gfx/(\w+)\.mjs"', text)):
            (self.repo / f"gfx/{tool}.mjs").write_text(f"process.exit((process.env.STUB_FAIL || '').split(',').includes('{tool}') ? 1 : 0)\n")
        for venv in (".venv", "matte/.venv"):
            (self.repo / venv / "bin").mkdir(parents=True); os.symlink(str(shutil.which("python3")), self.repo / venv / "bin" / "python")
        (self.film / "gen.py").write_text(STUB.format(name="gen") + "\n"); (self.film / "gfx_specs.json").write_text('[{"type": "web"}]')

    def git(self, *a: str) -> None:
        subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "-c", "core.hooksPath=/dev/null", *a], cwd=self.repo, check=True, capture_output=True)

    def commit(self) -> None:
        self.git("init", "-q"); self.git("add", "-A"); self.git("commit", "-qm", "stub")

    def run_it(self, fail: str = "", script: Path | None = None) -> tuple[int, str]:
        r = subprocess.run(["bash", str(script or self.repo / "precheck_short.sh"), str(self.film)], capture_output=True, text=True, timeout=170, check=False,
                           env={**os.environ, "PRECHECK_SCOPE": "1", "STUB_FAIL": fail})
        return r.returncode, r.stdout + r.stderr

    def test_every_check_that_fails_is_in_one_report(self):
        """two films met one check per round, ten minutes each (2026-12-19)"""
        self.commit(); rc, out = self.run_it("film_check,style_precheck,compose_check")
        self.assertEqual(rc, 1, out)
        self.assertIn("PRECHECK FAILS (3): compose_check film_check style", out); self.assertNotIn("PRECHECK_OK", out)

    def test_all_green_is_precheck_ok(self):
        self.commit(); rc, out = self.run_it()
        self.assertEqual(rc, 0, out); self.assertIn("PRECHECK_OK", out); self.assertNotIn("note:", out)

    def test_a_step_that_others_read_stops_at_once_and_names_what_failed_before_it(self):
        self.commit(); rc, out = self.run_it("readiness,build_edl,film_check")
        self.assertEqual(rc, 1, out)
        self.assertIn("FAIL edl1", out); self.assertIn("FAILS before it: readiness", out); self.assertNotIn("film_check", out)

    def test_a_cut_head_prints_the_values_that_keep_it(self):
        self.commit(); rc, out = self.run_it("hair")
        self.assertEqual(rc, 1, out)
        self.assertIn('"breakout": 400, "face_anchor": 0.47', out); self.assertIn("skip rough_smooth", out); self.assertIn("PRECHECK FAILS (1): asm_breakout", out)

    def test_only_the_committed_script_says_ok(self):
        """a copy with one check taken out said PRECHECK_OK for a film that was not (2026-12-19)"""
        self.commit(); f = self.repo / "precheck_short.sh"
        f.write_text(f.read_text().replace('gate accepted python3 "$P/accepted.py" .\n', "")); rc, out = self.run_it()
        self.assertEqual(rc, 1, out); self.assertIn("FAIL copy", out); self.assertFalse((self.film / "readiness.log").exists())
        self.git("commit", "-qam", "my own checks"); rc, out = self.run_it()  # a change that is committed is a decision
        self.assertEqual(rc, 0, out)
        elsewhere = self.film / "precheck_short.sh"; shutil.copy(f, elsewhere); rc, out = self.run_it(script=elsewhere)
        self.assertEqual(rc, 2, out); self.assertNotIn("PRECHECK_OK", out)

    def test_a_changed_check_does_not_say_ok_for_the_commit(self):
        """only this script was compared with the commit: a check taken out of film_check.py still ended in PRECHECK_OK (review of 2026-12-25)"""
        (self.repo / "docs").mkdir(); (self.repo / "docs/notes.md").write_text("a"); (self.repo / "style").mkdir(); (self.repo / "style/NOTES_LOG.md").write_text("a"); self.commit()
        (self.repo / "docs/notes.md").write_text("b"); (self.repo / "my_new_tool.py").write_text("")  # words and a new file change no check
        rc, out = self.run_it(); self.assertEqual(rc, 0, out)
        log = self.repo / "style" / "NOTES_LOG.md"; self.assertTrue(log.is_file()); log.write_text("| 1 | done |"); rc, out = self.run_it()  # words that readiness.py checks
        self.assertEqual(rc, 1, out); self.assertIn("FAIL copy: style/NOTES_LOG.md", out); self.git("checkout", "-q", "style")
        f = self.repo / "film_check.py"; f.write_text(f.read_text() + "# one check less\n"); rc, out = self.run_it()
        self.assertEqual(rc, 1, out); self.assertIn("FAIL copy: film_check.py", out); self.assertNotIn("PRECHECK_OK", out)
        self.git("commit", "-qam", "my own checks"); rc, out = self.run_it(); self.assertEqual(rc, 0, out)

    def test_a_folder_without_git_is_checked_too_and_says_so(self):
        rc, out = self.run_it()
        self.assertEqual(rc, 0, out); self.assertIn("not in a git commit", out); self.assertIn("PRECHECK_OK", out)

    def test_a_folder_another_run_works_in_is_left_alone(self):
        self.commit()
        with open(self.film / ".run.lock", "w") as f:
            fcntl.flock(f, fcntl.LOCK_EX); rc, out = self.run_it()
        self.assertEqual(rc, 1, out); self.assertIn("FAIL busy", out); self.assertFalse((self.film / "readiness.log").exists())

    def test_it_makes_every_check_the_shorts_loop_makes_before_its_first_render(self):
        """a check that needs only the plan, the cut and the recording was missing here, and failed after the music had been made"""
        loop, pre = steps((ROOT / "run_short.sh").read_text()), steps((ROOT / "precheck_short.sh").read_text())
        before = loop[:loop.index("beds")]
        self.assertGreater(len(before), 12); self.assertEqual([s for s in before if s not in pre and s != "review_gate"], [])  # a person's yes is no program
        self.assertGreater(pre.index("cut_edges"), pre.index("edl"))


class Freeze(unittest.TestCase):
    def test_a_run_reads_a_copy_named_by_its_content(self):
        """run_v4.sh was edited an hour into a render: "syntax error near unexpected token" (2026-12-14)"""
        with tempfile.TemporaryDirectory() as d:
            shutil.copy(ROOT / "freeze.sh", d); s = Path(d) / "loop.sh"; s.write_text("echo one\n")
            make = lambda: Path(subprocess.run(["bash", str(Path(d) / "freeze.sh"), str(s)], capture_output=True, text=True, check=True).stdout.strip())
            first = make()
            self.assertEqual((first.parent, first.read_text(), make()), ((Path(d) / "render").resolve(), "echo one\n", first))  # one version, one copy
            s.write_text("echo two\n"); second = make()
            self.assertEqual((first.read_text(), second.read_text(), first == second), ("echo one\n", "echo two\n", False))
            self.assertEqual(sorted(p.name for p in (Path(d) / "render").iterdir()), sorted([first.name, second.name]))  # nothing half-written is left

    def test_the_three_run_scripts_start_from_a_copy_and_take_their_checkout_from_its_place(self):
        for name in ("run_v4.sh", "run_short.sh", "precheck_short.sh"):
            with self.subTest(name), tempfile.TemporaryDirectory() as d:
                for f in (name, "freeze.sh"): shutil.copy(ROOT / f, d)
                r = subprocess.run(["bash", str(Path(d) / name)], capture_output=True, text=True, timeout=60, check=False)
                copies = list((Path(d) / "render").glob(f"{name.removesuffix('.sh')}.*.sh"))
                self.assertEqual([c.read_text() for c in copies], [(ROOT / name).read_text()], r.stderr)
                self.assertIn(f"running the copy {copies[0].resolve()}", r.stderr); self.assertIn(copies[0].name, r.stderr.split("running the copy")[1])


if __name__ == "__main__":
    unittest.main()
