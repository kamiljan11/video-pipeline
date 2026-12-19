"""deploy/install-units.sh: units are installed as copies (a link into ~/Dane is gone after a reboot while ~/Dane is still
locked, 2026-12-09) and the check names every link, missing file, stale copy and a stopped timer."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "deploy" / "install-units.sh"
FAKE_SC = """#!/bin/bash
echo "$@" >> "$SC_LOG"
case "$*" in *is-active*) [ -z "${TIMER_DOWN:-}" ];; *is-enabled*) [ -z "${TIMER_OFF:-}" ];; *) true;; esac
"""


class InstallUnits(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        self.tmp = Path(t.name)
        self.units = self.tmp / "user"
        sc = self.tmp / "systemctl"; sc.write_text(FAKE_SC); sc.chmod(0o755)
        self.env = {**os.environ, "VP_UNIT_DIR": str(self.units), "VP_SYSTEMCTL": str(sc), "SC_LOG": str(self.tmp / "sc.log")}

    def run_sh(self, *args, **env):
        return subprocess.run(["bash", str(SCRIPT), *args], env={**self.env, **env}, capture_output=True, text=True, timeout=30,
                              check=False)

    def test_install_copies_and_enables(self):
        r = self.run_sh()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("units OK", r.stdout)
        timer = self.units / "vp-linkedin-run-due.timer"
        self.assertTrue(timer.is_file() and not timer.is_symlink())
        self.assertTrue((self.units / "app-com.anthropic.Claude-.scope.d" / "95-oom-avoid.conf").is_file())
        log = (self.tmp / "sc.log").read_text()
        self.assertIn("daemon-reload", log)
        self.assertNotIn("enable --now vp-linkedin-run-due", log)  # an install alone never turns the queue on (pg-review 2026-12-09 security-1)
        self.assertIn("enable --now vp-crosspost-check.timer", log)  # the read-only crosspost check always runs (2026-12-19)
        self.assertEqual(self.run_sh("--enable-timer").returncode, 0)
        self.assertIn("enable --now vp-linkedin-run-due.timer", (self.tmp / "sc.log").read_text())

    def test_a_timer_kamil_turned_off_stays_off_and_is_not_a_failure(self):
        r = self.run_sh(TIMER_OFF="1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("timer OFF", r.stdout)
        self.assertNotIn("enable --now vp-linkedin-run-due", (self.tmp / "sc.log").read_text())

    def test_a_failed_copy_keeps_the_working_unit(self):
        self.assertEqual(self.run_sh().returncode, 0)
        svc = self.units / "vp-linkedin-run-due.service"; before = svc.read_text()
        fake = self.tmp / "bin"; fake.mkdir(); (fake / "install").write_text("#!/bin/bash\nexit 1\n"); (fake / "install").chmod(0o755)
        r = self.run_sh(PATH=f"{fake}:{os.environ['PATH']}")
        self.assertEqual(r.returncode, 1)
        self.assertIn("unchanged", r.stdout)
        self.assertEqual(svc.read_text(), before)

    def test_install_replaces_an_old_link_without_writing_into_the_repo(self):
        self.units.mkdir(parents=True)
        target = self.tmp / "repo_copy.service"; target.write_text("old")
        (self.units / "vp-linkedin-run-due.service").symlink_to(target)
        self.assertEqual(self.run_sh().returncode, 0)
        self.assertFalse((self.units / "vp-linkedin-run-due.service").is_symlink())
        self.assertEqual(target.read_text(), "old")

    def test_check_names_link_stale_copy_and_stopped_timer(self):
        self.assertEqual(self.run_sh().returncode, 0)
        svc = self.units / "vp-linkedin-run-due.service"
        svc.unlink(); svc.symlink_to(ROOT / "deploy" / "vp-linkedin-run-due.service")
        (self.units / "vp-linkedin-failed.service").write_text("edited by hand")
        r = self.run_sh("--check", TIMER_DOWN="1")
        self.assertEqual(r.returncode, 1)
        self.assertIn("is a link", r.stdout)
        self.assertIn("differs from the repo", r.stdout)
        self.assertIn("enabled but not active", r.stdout)

    def test_the_service_waits_for_the_locked_disk(self):
        svc = (ROOT / "deploy" / "vp-linkedin-run-due.service").read_text()
        self.assertIn("ConditionPathExists=%h/Dane/video-pipeline/linkedin.py", svc)
        self.assertNotIn("systemctl --user link", svc)


if __name__ == "__main__":
    unittest.main()
