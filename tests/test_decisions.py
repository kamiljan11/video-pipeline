"""decisions/register.py: the status is worked out from the scripts, never believed."""
import contextlib
import importlib
import io
import json
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "decisions"))

D: Any = importlib.import_module("register")  # a script beside its register, not a package


def row(checks=(), **more):
    return {"id": "x", "scope": ["a"], "decision": "d", "date": "2026-12-23", "checks": list(checks), **more}


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())

    def run_check(self, rows, *more, command="check", scope="a"):
        register = self.dir / "r.json"
        register.write_text(json.dumps({"decisions": rows}))
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = D.main(["--register", str(register), command, scope, *more])
        return code, out.getvalue()


class Status(Base):
    def status(self, *checks):
        return D.status(row(checks), self.dir)[0]

    def test_no_check_is_a_hole(self):
        self.assertEqual(self.status(), "HOLE")

    def test_a_comment_about_the_rule_does_not_count(self):
        script = self.dir / "s.sh"
        for text, expected in (("# robot_check is planned\necho hi\n", "BROKEN"), ("  // robot_check\n", "BROKEN"), ("run robot_check.py\n", "wired")):
            script.write_text(text)
            self.assertEqual(self.status({"file": "s.sh", "regex": "robot_check"}), expected, text)

    def test_python_comments_and_docstrings_do_not_count_either(self):
        script = self.dir / "s.py"
        for code, expected in (('"""robot_check runs here"""\nx = 1\n', "BROKEN"), ("x = 1  # robot_check later\n", "BROKEN"), ("def f():\n    'robot_check'\n", "BROKEN"),
                               ("x = 'robot_check'\n", "wired"), ("robot_check()  # go\n", "wired"), ("x = (\n", "ERROR"),
                               ("f(\n    'robot_check',\n)\n", "wired"), ("x = [\n    # first\n    'robot_check',\n]\n", "wired"), ("'''doc\nmore'''; robot_check()\n", "wired"),
                               ("x = 1\n\x0c\ny = '\u2028'\n# robot_check\nz = 3\n", "BROKEN"), ("s = 'ąę'  # robot_check\n", "BROKEN"), ("'a'; 'b'; robot_check()\n", "wired")):
            script.write_text(code)
            self.assertEqual(self.status({"file": "s.py", "regex": "robot_check"}), expected, code)

    def test_commands_and_files_from_the_registers_folder(self):
        (self.dir / "here").write_text("x")
        self.assertEqual(self.status({"cmd": "test -f here"}), "proven")
        self.assertEqual(self.status({"cmd": "test -f gone"}), "BROKEN")
        self.assertEqual(self.status({"cmd": "false | tail -1"}), "BROKEN")
        self.assertEqual(self.status({"file": "gone", "regex": "x"}), "BROKEN")
        self.assertEqual(self.status({"cmd": "true"}, {"file": "here", "regex": "x"}), "wired")   # the weaker proof names the row

    def test_a_check_that_did_not_run_is_unknown(self):
        (self.dir / "here").write_text("x")
        with mock.patch.object(D, "CHECK_TIMEOUT_S", 0.2):
            for check in ({"cmd": "no_such_tool_xyz"}, {"cmd": "sleep 5"}, {"cmd": "kill -9 $$"}, {"cmd": "timeout 0.05 sleep 1"}, {"file": "~nobody-of-that-name/x", "regex": "x"}, {"file": "here", "regex": "("}, {"file": "here", "regex": "a{99999999999}"}):
                self.assertEqual(self.status(check), "ERROR", check)

    def test_a_check_that_was_too_slow_leaves_nothing_running(self):
        """also not what its own `timeout` moved to another process group; 3 s, because a busy computer needs a while to look at every process"""
        commands = ("(sleep 3; touch late0); true", "timeout 30 bash -c 'sleep 3; touch late1'; true", "timeout 30 bash -c 'sleep 3; touch late2' | cat")
        with mock.patch.object(D, "CHECK_TIMEOUT_S", 0.3), ThreadPoolExecutor(3) as pool:
            self.assertEqual(list(pool.map(lambda command: self.status({"cmd": command}), commands)), ["ERROR"] * 3)
        time.sleep(3.2)
        self.assertEqual(list(self.dir.glob("late*")), [])

    def test_under_nohup_a_closed_terminal_changes_nothing(self):
        (self.dir / "r.json").write_text(json.dumps({"decisions": [row([{"cmd": "touch begun; sleep 0.5"}])]}))
        with subprocess.Popen(["nohup", sys.executable, str(ROOT / "decisions/register.py"), "--register", str(self.dir / "r.json"), "check", "a"],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as process:
            for _ in range(100):
                if (self.dir / "begun").exists(): break
                time.sleep(0.05)
            process.send_signal(signal.SIGHUP)
            self.assertEqual(process.wait(10), 0)


class Check(Base):
    def test_without_an_own_register_check_refuses_and_list_shows_the_example(self):
        with mock.patch.dict("os.environ"), mock.patch.object(D, "LOCAL", self.dir / "none.json"):
            D.os.environ.pop("DECISIONS_REGISTER", None)
            for argv, code, words in ((["check", "posts"], 2, "no register of yours"), (["list"], 0, "decisions.example.json")):
                out = io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                    self.assertEqual(D.main(argv), code)
                self.assertIn(words, out.getvalue())

    def test_an_old_receipt_does_not_outlive_a_check_that_did_not_run(self):
        receipt = self.dir / "out.json"
        self.assertEqual(self.run_check([row([{"cmd": "true"}])], "--receipt", str(receipt))[0], 0)
        self.assertEqual(self.run_check(["not a row"], "--receipt", str(receipt))[0], 2)
        self.assertFalse(receipt.exists())
        self.assertEqual(self.run_check([row([{"cmd": "true"}])], "--receipt", str(self.dir / "none/out.json"))[0], 2)

    def test_the_reason_quotes_what_the_command_said(self):
        self.assertIn("music is 6 dB too loud", self.run_check([row([{"cmd": "echo music is 6 dB too loud; exit 1"}])])[1])

    def test_the_receipt_never_replaces_the_register(self):
        code, _ = self.run_check([row([{"cmd": "true"}])], "--receipt", str(self.dir / "r.json"))
        self.assertEqual((code, (self.dir / "r.json").exists()), (2, True))

    def test_stopping_the_check_stops_its_commands(self):
        for stop in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            place = self.dir / stop.name
            place.mkdir()
            rows = [row([{"cmd": f"touch begun{n}; sleep 3; touch late{n}"}], id=str(n)) for n in range(D.WORKERS + 2)]    # two of them still wait for a worker
            (place / "r.json").write_text(json.dumps({"decisions": rows}))
            with self.subTest(stop.name), subprocess.Popen([sys.executable, str(ROOT / "decisions/register.py"), "--register", str(place / "r.json"), "check", "a"]) as process:
                for _ in range(100):
                    if len(list(place.glob("begun*"))) == D.WORKERS: break
                    time.sleep(0.05)
                process.send_signal(stop)
                self.assertNotEqual(process.wait(10), 0)
                time.sleep(3.2)
                self.assertEqual((len(list(place.glob("begun*"))), list(place.glob("late*"))), (D.WORKERS, []))

    def test_nothing_checked_is_not_a_pass(self):
        self.assertEqual(self.run_check([row(from_stage="film")], "--before", "film")[0], 2)

    def test_a_hole_blocks_and_the_receipt_says_so(self):
        receipt = self.dir / "out.json"
        code, text = self.run_check([row()], "--receipt", str(receipt))
        self.assertEqual((code, json.loads(receipt.read_text())["applied"]), (1, False))
        self.assertIn("not applied: x", text.splitlines()[-1])

    def test_unknown_is_not_reported_as_broken(self):
        code, text = self.run_check([row([{"cmd": "no_such_tool_xyz"}])])
        self.assertEqual(code, 2)
        self.assertIn("could not check: x", text)
        self.assertNotIn("not applied", text)

    def test_an_open_row_that_does_not_block_is_still_counted_as_open(self):
        code, text = self.run_check([row(blocking=False), row([{"cmd": "true"}], id="y")])
        self.assertEqual(code, 0)
        self.assertIn("1 of 2 applied; open, not blocking: 1", text)

    def test_a_later_stage_is_left_and_named(self):
        rows = [row(id="later", from_stage="film"), row([{"cmd": "true"}])]
        code, text = self.run_check(rows, "--before", "film")
        self.assertEqual(code, 0)
        self.assertIn("left for the later stage: 1", text)
        self.assertEqual(self.run_check(rows)[0], 1)

    def test_a_typo_is_an_error_never_an_empty_pass(self):
        good = row([{"cmd": "true"}])
        self.assertEqual(self.run_check([good], scope="typo")[0], 2)
        self.assertEqual(self.run_check([good], "--before", "typo")[0], 2)
        for bad in ({**good, "blockign": False}, {"id": "x"}, row([{"command": "true"}]), row(["true"]), row([{"cmd": 1}]), row([{"cmd": "a\0b"}]), row([{"file": "x", "regex": 5}]), {**good, "checks": None},
                    {**good, "scope": "ab"}, {**good, "blocking": None}, {**good, "blocking": 0}, {**good, "from_stage": 1}):
            self.assertEqual(self.run_check([bad])[0], 2, bad)
        self.assertEqual(self.run_check([good, good])[0], 2)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(D.main(["--register", str(self.dir / "none.json"), "check", "a"]), 2)

    def test_the_example_register_shows_one_of_each_kind(self):
        rows, _ = D.evaluate(D.load(D.EXAMPLE), D.EXAMPLE.parent)
        self.assertEqual({r["id"]: r["status"] for r in rows}, {"posts-need-approval": "wired", "scripts-parse": "proven", "own-intro": "HOLE"})


if __name__ == "__main__":
    unittest.main()
