"""desk/desk.py: sets, verdicts, the queue and the page's server; a throw-away state folder, made-up tones."""
import contextlib
import importlib
import io
import json
import math
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from datetime import datetime, timezone
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Any
from unittest import mock
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "desk"))
desk: Any = importlib.import_module("desk")   # scripts beside their page, not a package
planner: Any = importlib.import_module("plan")


def tone(path, volume, seconds=1.5):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=440:d={seconds}", "-af", f"volume={volume}", str(path)], check=True)


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.tmp.name) / "samples"
        cls.dir.mkdir()
        for name, volume in (("01_A", "6dB"), ("01_B", "-6dB"), ("02", "0dB")):
            tone(cls.dir / f"{name}.wav", volume)
        (cls.dir / "notes.txt").write_text("not a recording")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.state = tempfile.TemporaryDirectory(dir=self.tmp.name)
        self.addCleanup(self.state.cleanup)
        patch = mock.patch.object(desk, "STATE", Path(self.state.name))
        patch.start()
        self.addCleanup(patch.stop)
        self.sid = desk.make_set([str(self.dir)], "Which voice?")

    def mark(self, sample, kind, value=None, second=None, **more):
        return desk.mark(self.sid, {"sample": sample, "kind": kind, "value": value, "second": second, **more})


class Films(Base):
    """A finished film: "Go, publish" is the consent to publish this file at this time."""

    def film(self, when="Thu 24 Dec, 12:00", **more):
        path = self.dir.parent / "film.wav"
        if not path.exists():
            tone(path, "0dB")
        cover = self.dir.parent / "cover.png"
        if not cover.exists():
            cover.write_bytes(b"\x89PNG")
        listing = Path(self.state.name) / "film.json"
        listing.write_text(json.dumps({"samples": [{"file": str(path), "publish": {"when": when, "title": "Title", "description": "About", "cover": str(cover), **more}}]}))
        return desk.make_set([str(listing)], "Film?")

    def test_the_consent_is_told_with_its_time_and_can_be_taken_back(self):
        sid = self.film()
        body = {"sample": "01", "kind": "decision", "value": "publish"}
        desk.mark(sid, body)
        self.assertIn("PUBLISH: Thu 24 Dec, 12:00", desk.told(desk.load(sid)))
        self.assertEqual(len(desk.mark(sid, body)["rows"]), 1)     # pressed twice, or a retry after a lost answer: still agreed
        for _ in range(2):
            self.assertEqual(desk.mark(sid, body | {"value": "take back"})["rows"], [])

    def test_something_to_fix_cancels_the_consent(self):
        sid = self.film()
        desk.mark(sid, {"sample": "01", "kind": "decision", "value": "publish"})
        rows = desk.mark(sid, {"sample": "01", "kind": "remark", "value": "music down", "second": 3})["rows"]
        self.assertEqual([r["kind"] for r in rows], ["remark"])

    def test_no_consent_for_a_file_that_changed_or_for_a_plain_sample(self):
        sid = self.film()
        path = self.dir.parent / "film.wav"
        path.write_bytes(path.read_bytes() + b"0")
        self.addCleanup(path.unlink)
        for where in (sid, self.sid):
            with self.assertRaises(desk.Refused):
                desk.mark(where, {"sample": "01" if where == sid else "03", "kind": "decision", "value": "publish"})

    def agreed(self, sid):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            return desk.main(["agreed", sid]), out.getvalue()

    def test_a_script_may_publish_only_the_very_film_and_cover_that_were_seen(self):
        body = {"sample": "01", "kind": "decision", "value": "publish"}
        film, cover = self.dir.parent / "film.wav", self.dir.parent / "cover.png"
        for path in (film, cover):
            sid = self.film()
            self.assertEqual(self.agreed(sid)[0], 1)                          # nobody agreed yet
            desk.mark(sid, body)
            code, text = self.agreed(sid)
            self.assertEqual((code, json.loads(text)["when"], json.loads(text)["file"]), (0, "Thu 24 Dec, 12:00", str(film)))
            before, stat = path.read_bytes(), path.stat()
            path.write_bytes(before[:-1] + bytes([before[-1] ^ 1]))            # same length, and the old time put back
            os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns))
            with self.subTest(path.name):
                self.assertEqual(self.agreed(sid)[0], 1)
                self.assertIn("CAREFUL", desk.told(desk.load(sid)))
                out = io.StringIO()
                with contextlib.redirect_stdout(out): desk.main(["results", sid, "--json"])
                self.assertEqual(json.loads(out.getvalue())["changed"], [str(film)])
                with self.assertRaises(desk.Refused): desk.mark(sid, body)
                self.assertNotEqual(self.film(), sid)                          # asked again: a new question without the old agreement
            path.write_bytes(before)

    def test_a_question_withdrawn_while_the_agreement_is_saved_stays_withdrawn(self):
        """the page hashes a big film for seconds; `desk.py withdraw` is another process"""
        sid, real, other = self.film(), desk.sha256, []
        env = {**os.environ, "DESK_STATE": str(desk.STATE)}

        def slow(path):
            if not other:
                other.append(subprocess.Popen([sys.executable, str(ROOT / "desk/desk.py"), "withdraw", sid], env=env))
                time.sleep(1.5)
            return real(path)
        with mock.patch.object(desk, "sha256", slow):
            desk.mark(sid, {"sample": "01", "kind": "decision", "value": "publish"})
        self.assertEqual(other[0].wait(20), 0)
        self.assertEqual((desk.load(sid)["results"]["state"], self.agreed(sid)[0]), (desk.WITHDRAWN, 1))

    def test_a_new_question_about_a_film_ends_the_older_one(self):
        old = self.film()
        desk.mark(old, {"sample": "01", "kind": "decision", "value": "publish"})
        new = self.film(when="Fri 25 Dec, 12:00")
        self.assertEqual([desk.load(x)["results"]["state"] for x in (old, new)], [desk.WITHDRAWN, desk.WAITING])
        self.assertEqual(self.agreed(old)[0], 1)

    def test_a_new_question_that_cannot_be_made_leaves_the_older_one(self):
        old = self.film()
        with mock.patch.object(desk, "loudness", side_effect=subprocess.TimeoutExpired("ffmpeg", 300)), contextlib.redirect_stderr(io.StringIO()):
            plan = Path(self.state.name) / "film.json"
            plan.write_text(plan.read_text().replace("Thu 24 Dec", "Fri 25 Dec"))
            self.assertEqual(desk.main(["ask", str(plan), "--question", "Film?"]), 2)
        self.assertEqual(desk.load(old)["results"]["state"], desk.WAITING)

    def test_a_version_under_another_name_ends_the_question_about_the_older_one(self):
        old = self.film()
        desk.mark(old, {"sample": "01", "kind": "decision", "value": "publish"})
        tone(self.dir.parent / "film-v2.wav", "-3dB")
        plan = Path(self.state.name) / "v2.json"
        plan.write_text(json.dumps({"samples": [{"file": str(self.dir.parent / "film-v2.wav"), "publish": {"when": "Thu 24 Dec, 12:00", "title": "Title"}}]}))
        desk.make_set([str(plan)], "Film?")
        self.assertEqual(self.agreed(old)[0], 1)

    def test_a_film_to_publish_is_shown_whole(self):
        self.film()
        plan = Path(self.state.name) / "part.json"
        plan.write_text(json.dumps({"samples": [{"file": str(self.dir.parent / "film.wav"), "start": 0, "end": 1, "publish": {"when": "x", "title": "t"}}]}))
        with self.assertRaises(desk.Refused):
            desk.make_set([str(plan)], "?")

    def test_a_withdrawal_during_the_comparison_waits_and_the_answer_is_true_when_given(self):
        sid, real, seen = self.film(), desk.sha256, []
        desk.mark(sid, {"sample": "01", "kind": "decision", "value": "publish"})

        def slow(path):
            if not seen:
                seen.append(threading.Thread(target=desk.withdraw, args=(sid,)))
                seen[0].start()
                time.sleep(0.3)
                self.assertEqual(desk.load(sid)["results"]["state"], desk.WAITING)     # it waits for the lock
            return real(path)
        with mock.patch.object(desk, "sha256", slow):
            self.assertEqual(self.agreed(sid)[0], 0)
        seen[0].join(5)
        self.assertEqual(self.agreed(sid)[0], 1)

    def test_an_agreement_does_not_survive_a_withdrawn_question(self):
        sid = self.film()
        desk.mark(sid, {"sample": "01", "kind": "decision", "value": "publish"})
        desk.main(["withdraw", sid])
        self.assertEqual(self.agreed(sid)[0], 1)
        self.assertEqual(self.film(), sid)
        self.assertEqual((desk.load(sid)["results"]["state"], desk.load(sid)["results"]["rows"]), (desk.WAITING, []))

    def test_another_time_is_another_question_and_old_consent_does_not_count(self):
        first = self.film()
        desk.mark(first, {"sample": "01", "kind": "decision", "value": "publish"})
        second = self.film(when="Fri 25 Dec, 12:00")
        self.assertNotEqual(first, second)
        self.assertEqual(desk.load(second)["results"]["rows"], [])

    def test_a_film_without_time_or_title_is_refused_and_the_page_gets_no_paths(self):
        with self.assertRaises(desk.Refused):
            self.film(when="")
        self.assertNotIn(str(self.dir.parent), json.dumps(desk.public(desk.load(self.film()))))


    def test_fixed_list_reaches_the_page(self):
        rows = [{"second": 3.5, "remark": "too loud", "done": "lower"}, {"second": None, "remark": "title", "done": "new"}, {"remark": "x", "done": "y"}]
        shown = desk.public(desk.load(self.film(fixed=rows)))["samples"][0]["publish"]["fixed"]
        self.assertEqual([r["second"] for r in shown], [3.5, None, None])

    def test_an_empty_fixed_list_does_not_change_the_question(self):
        """A new id would drop the consent already given."""
        first = self.film()
        self.assertEqual((self.film(fixed=[]), self.film(fixed=None)), (first, first))
        self.assertNotIn("fixed", desk.load(first)["samples"][0]["publish"])

    def test_wrong_fixed_list_is_refused(self):
        good = {"second": 1, "remark": "a", "done": "b"}
        for wrong in ("", "text", {}, good, [1], [{**good, "second": "1"}], [{**good, "second": True}], [{**good, "second": -1}], [{**good, "second": float("nan")}],
                      [{**good, "remark": ""}], [{**good, "done": 2}], [{"second": 1, "remark": "a"}], [{**good, "extra": 1}]):
            with self.assertRaises(desk.Refused, msg=wrong):
                self.film(fixed=wrong)
        with self.assertRaises(desk.Refused):
            desk.publishing("tomorrow", self.dir)

    def test_start_page_line_says_how_the_film_ended(self):
        sid = self.film()
        line = lambda: desk.listed(desk.load(sid))
        self.assertEqual((line()["film"], line()["result"], line()["remarks"]), (True, "judged", 0))
        desk.mark(sid, {"sample": "01", "kind": "remark", "value": "a"})
        desk.mark(sid, {"sample": "01", "kind": "remark", "value": "b"})
        self.assertEqual((line()["result"], line()["judged"][:2]), ("to fix: {0}", "20"))
        desk.mark(sid, {"sample": "01", "kind": "decision", "value": "publish"})
        self.assertEqual(line()["result"], "agreed to publish")
        self.mark("03", "score", 3)
        self.assertEqual((desk.listed(desk.load(self.sid))["film"], desk.listed(desk.load(self.sid))["result"]), (False, "judged"))

    def test_an_old_tab_of_a_withdrawn_film_cannot_agree_or_bring_it_back(self):
        sid = self.film()
        desk.main(["withdraw", sid])
        with self.assertRaises(desk.Refused):
            desk.mark(sid, {"sample": "01", "kind": "decision", "value": "publish"})
        desk.mark(sid, {"sample": "01", "kind": "remark", "value": "a"})
        self.assertEqual(desk.mark(sid, {"kind": "done"})["state"], desk.WITHDRAWN)


class Sets(Base):
    def test_folder_gives_a_pair_and_a_single_and_skips_other_files(self):
        self.assertEqual(desk.items(desk.load(self.sid)), ["pair 01", "03"])

    def test_every_sample_ends_up_equally_loud(self):
        heard = [s["lufs"] + 20 * math.log10(s["volume"]) for s in desk.load(self.sid)["samples"]]
        self.assertLess(max(heard) - min(heard), 0.1)
        self.assertEqual(max(s["volume"] for s in desk.load(self.sid)["samples"]), 1.0)

    def test_one_very_quiet_sample_does_not_silence_the_rest(self):
        rows = [{"lufs": -60.0}, {"lufs": -20.0}, {"lufs": None}]
        desk.level(rows)
        self.assertEqual([r["volume"] for r in rows], [1.0, round(10 ** -0.5, 4), 1.0])

    def test_asking_twice_is_one_set_and_keeps_the_verdicts(self):
        self.mark("03", "score", 5)
        self.assertEqual(desk.make_set([str(self.dir)], "Which voice?"), self.sid)
        self.assertEqual(len(desk.load(self.sid)["results"]["rows"]), 1)

    def test_a_part_is_given_in_seconds(self):
        plan = self.dir.parent / "part.json"
        for part in ({"start": "0:00.2"}, {"end": "1"}, {"start": 1, "end": 0.5}, {"start": -1}, {"end": True}, {"start": float("nan")}):
            plan.write_text(json.dumps({"samples": [{"file": "samples/02.wav", **part}]}))
            with self.assertRaises(desk.Refused, msg=part):
                desk.make_set([str(plan)], "?")

    def test_a_corrected_note_is_shown(self):
        plan = self.dir.parent / "note.json"
        for note in ("first", "corrected"):
            plan.write_text(json.dumps({"samples": [{"file": "samples/02.wav", "note": note}]}))
            sid = desk.make_set([str(plan)], "?")
        self.assertEqual(desk.load(sid)["samples"][0]["note"], "corrected")

    def test_damaged_verdicts_are_named_with_their_file(self):
        (desk.STATE / self.sid / "results.json").write_text("")
        with self.assertRaises(desk.Refused) as c:
            desk.make_set([str(self.dir)], "Which voice?")
        self.assertIn("results.json", str(c.exception))

    def test_a_rendered_again_file_is_a_new_set_and_the_old_one_says_so(self):
        one = self.dir.parent / "x.wav"
        tone(one, "0dB")
        old = desk.make_set([str(one)], "ok?")
        tone(one, "-3dB", 2)
        self.assertNotEqual(desk.make_set([str(one)], "ok?"), old)
        self.assertIn("changed", desk.told(desk.load(old)))

    def test_refuses_what_cannot_be_judged(self):
        for sources, pair in (([str(self.dir / "notes.txt")], False), ([str(self.dir / "none.wav")], False), ([str(self.dir)], True)):
            with self.assertRaises(desk.Refused):
                desk.make_set(sources, "?", pair)

    def test_a_file_that_is_no_recording_is_refused_not_called_equally_loud(self):
        broken = self.dir.parent / "broken.wav"
        broken.write_text("garbage")
        with self.assertRaises(desk.Refused) as c:
            desk.make_set([str(broken)], "?")
        self.assertIn("broken.wav", str(c.exception))

    def test_a_film_without_sound_can_be_judged(self):
        film = self.dir.parent / "silent.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=s=32x32:d=1", str(film)], check=True)
        self.assertEqual(desk.load(desk.make_set([str(film)], "?"))["samples"][0]["volume"], 1.0)

    def test_set_file_with_a_fragment(self):
        plan = self.dir.parent / "z.json"
        plan.write_text(json.dumps({"samples": [{"file": "samples/02.wav", "label": "middle", "start": 0.2, "end": 1.0}]}))
        sample = desk.load(desk.make_set([str(plan)], "?"))["samples"][0]
        self.assertEqual((sample["label"], sample["start"], sample["end"]), ("middle", 0.2, 1.0))


class Verdicts(Base):
    def test_second_press_removes_a_tag_and_a_new_score_replaces_the_old(self):
        self.mark("03", "tag", "robot", 0.5)
        self.mark("03", "tag", "robot", 0.9)
        self.mark("03", "score", 2)
        rows = self.mark("03", "score", 4)["rows"]
        self.assertEqual([(r["kind"], r["verdict"]) for r in rows], [("score", 4)])

    def test_remark_keeps_its_second_and_can_be_removed(self):
        self.mark("01", "remark", "end of the sentence", 1.234)
        row = self.mark("01", "remark", "second")["rows"][0]
        self.assertEqual((row["second"], row["remark"], row["file"]), (1.23, "end of the sentence", str(self.dir / "01_A.wav")))
        left = self.mark("01", "remove", "end of the sentence", time=row["time"])["rows"]
        self.assertEqual([r["remark"] for r in left], ["second"])

    def test_choice_names_the_file_and_a_remark_is_not_a_choice(self):
        self.mark("01", "remark", "x")
        self.assertEqual(self.mark("", "done")["skipped"], ["pair 01", "03"])
        self.mark("03", "score", 3)
        self.mark("pair 01", "choice", "02")
        done = self.mark("", "done")
        self.assertEqual((done["state"], done["skipped"]), (desk.DONE, []))
        self.assertIn("chosen 02 (01_B)", desk.told(desk.load(self.sid)))
        self.assertIn("01_B.wav", desk.told(desk.load(self.sid)))

    def test_nothing_judged_keeps_waiting_and_a_part_names_the_skipped(self):
        self.assertEqual(self.mark("", "done")["state"], desk.WAITING)
        self.mark("03", "score", 3)
        done = self.mark("", "done")
        self.assertEqual((done["state"], done["skipped"]), (desk.DONE, ["pair 01"]))

    def test_refuses_nonsense(self):
        for sample, kind, value in (("99", "score", 3), ("03", "score", 6), ("03", "score", True), ("03", "tag", "x"), ("03", "choice", "01"), ("pair 01", "choice", "03"),
                                    ("03", "remark", "  "), ("03", "other", 1), ("03", "decision", "publish")):
            with self.assertRaises(desk.Refused, msg=(sample, kind, value)):
                self.mark(sample, kind, value)


class CommandLine(unittest.TestCase):
    """the program as a script starts it: its own server, its own port"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        tone(self.tmp / "a.wav", "0dB")
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.addCleanup(self.stop)

    def stop(self):
        for line in Path("/proc").glob("[0-9]*/environ"):
            with contextlib.suppress(OSError):
                if f"DESK_PORT={self.port}\0".encode() in line.read_bytes() and int(line.parent.name) != os.getpid():
                    os.kill(int(line.parent.name), signal.SIGKILL)

    def desk(self, *argv, state="state"):
        env = {**os.environ, "DESK_STATE": str(self.tmp / state), "DESK_PORT": str(self.port), "http_proxy": "http://127.0.0.1:9", "no_proxy": "", "NO_PROXY": ""}
        return subprocess.run([sys.executable, str(ROOT / "desk/desk.py"), *argv], env=env, capture_output=True, text=True, timeout=60, check=False)

    def test_ask_starts_the_page_waits_and_tells_the_verdict(self):
        late = self.desk("ask", str(self.tmp / "a.wav"), "--question", "Good?", "--wait", "0.01")
        self.assertEqual(late.returncode, 4, late.stderr)
        address, sid = late.stdout.split()[0], late.stdout.split("set: ")[1].split()[0]
        with urlopen(address, timeout=5) as r:
            self.assertEqual(r.status, 200)
        self.assertEqual((self.tmp / "state").stat().st_mode & 0o777, 0o700)
        for body in ({"sample": "01", "kind": "score", "value": 5}, {"kind": "done"}):
            with urlopen(f"http://127.0.0.1:{self.port}/api/{sid}/mark", data=json.dumps(body).encode(), timeout=5) as r:
                self.assertEqual(r.status, 200)
        told = self.desk("ask", str(self.tmp / "a.wav"), "--question", "Good?", "--wait", "1")
        self.assertEqual(told.returncode, 0, told.stderr)
        self.assertIn("mark 5/5", told.stdout)
        # the same port with another state folder: that page does not know the set, so nobody could answer
        other = self.desk("ask", str(self.tmp / "a.wav"), "--question", "Good?", state="other")
        self.assertEqual(other.returncode, 2)
        self.assertIn("is taken by a desk with another state folder", other.stderr)

    def test_another_program_on_the_port_and_wrong_files_are_named(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", self.port))
            s.listen()
            threading.Thread(target=lambda: s.accept()[0].close(), daemon=True).start()
            taken = self.desk("ask", str(self.tmp / "a.wav"), "--question", "Good?")
        self.assertEqual((taken.returncode, "another program" in taken.stderr), (2, True), taken.stderr)
        (self.tmp / "list.json").write_text("[1]")
        for argv in (("ask", str(self.tmp / "list.json"), "--question", "?"), ("queue", str(self.tmp / "none.json")), ("queue", str(self.tmp / "a.wav")), ("results", "00000000")):
            got = self.desk(*argv)
            self.assertEqual((got.returncode, "Traceback" in got.stderr), (2, False), got.stderr)


class Server(Base):
    def setUp(self):
        super().setUp()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), desk.Page)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def ask(self, method, path, body=None, **headers):
        c = HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request(method, path, body, {"Host": f"127.0.0.1:{self.port}", **headers})
        r = c.getresponse()
        return r.status, r.read(), dict(r.getheaders())

    def test_page_media_and_seeking(self):
        size = (self.dir / "02.wav").stat().st_size
        self.assertEqual(self.ask("GET", f"/s/{self.sid}")[0], 200)
        self.assertEqual(len(self.ask("GET", f"/media/{self.sid}/03")[1]), size)
        code, body, head = self.ask("GET", f"/media/{self.sid}/03", Range="bytes=100-199")
        self.assertEqual((code, len(body), head["Content-Range"]), (206, 100, f"bytes 100-199/{size}"))

    def test_only_listed_files_and_no_paths_in_the_answer(self):
        for path in (f"/media/{self.sid}/04", f"/media/{self.sid}/../set.json", "/state/x", "/api/00000000/x"):
            self.assertEqual(self.ask("GET", path)[0], 404, path)
        code, body, _ = self.ask("GET", "/api/0000abcd")   # looks like a question, is none: the page translates this line
        self.assertEqual((code, json.loads(body)["error"]), (404, "This question is not here, see the list"))
        judged = self.ask("POST", f"/api/{self.sid}/mark", json.dumps({"sample": "03", "kind": "score", "value": 3}))[1]
        self.assertIn(b"score", judged)
        for answer in (judged, self.ask("GET", f"/api/{self.sid}")[1], self.ask("GET", "/api/sets")[1]):
            self.assertNotIn(str(self.dir).encode(), answer)

    def test_another_page_may_neither_read_nor_write(self):
        body = json.dumps({"sample": "03", "kind": "score", "value": 1})
        self.assertEqual(self.ask("GET", f"/api/{self.sid}", Host="evil.example")[0], 403)
        self.assertEqual(self.ask("POST", f"/api/{self.sid}/mark", body, Origin="http://evil.example")[0], 403)
        self.assertEqual(self.ask("GET", f"/media/{self.sid}/03", **{"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "no-cors"})[0], 403)   # embedded elsewhere
        self.assertEqual(self.ask("GET", "/", **{"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "navigate"})[0], 200)                       # a clicked link
        self.assertEqual(self.ask("POST", f"/api/{self.sid}/mark", body)[0], 200)
        self.assertEqual(self.ask("POST", f"/api/{self.sid}/mark", body, **{"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "navigate"})[0], 403)  # a form elsewhere
        self.assertEqual(self.ask("POST", f"/api/{self.sid}/mark", "{")[0], 400)

    def put_queue(self, week=None, **more):
        item = {"id": "s4", "stage": "now", "title": "s4: a comparison", "state": "voice", "series": "Clone", "text": "Which model?"} | more
        path = self.dir.parent / "queue.json"
        path.write_text(json.dumps({"items": [item], "calendar": [{"when": "2027-01-14 17:00", "place": "YouTube", "kind": "short", "title": "Film", "series": "Clone"}], **({"week": week} if week is not None else {})}), encoding="utf-8")
        desk.set_queue(path)

    def test_queue_shows_work_and_takes_a_remark(self):
        self.assertEqual(json.loads(self.ask("GET", "/api/queue")[1])["items"], [])
        self.put_queue(link="https://www.youtube.com/shorts/x")
        code, body, _ = self.ask("POST", "/api/queue", json.dumps({"id": "s4", "remark": " change the end "}))
        self.assertEqual((code, [r["remark"] for r in json.loads(body)["items"][0]["remarks"]]), (200, ["change the end"]))
        self.put_queue()                                       # a new state of the queue keeps what he wrote
        got = json.loads(self.ask("GET", "/api/queue")[1])
        self.assertEqual((len(got["items"][0]["remarks"]), got["calendar"][0]["title"]), (1, "Film"))

    def test_a_line_cut_short_hides_neither_the_queue_nor_the_next_remark(self):
        self.put_queue()
        (desk.STATE / "queue-remarks.jsonl").write_text('{"id": "s4", "rema')
        with contextlib.redirect_stderr(io.StringIO()):
            code, body, _ = self.ask("POST", "/api/queue", json.dumps({"id": "s4", "remark": "shorter"}))
        self.assertEqual((code, [r["remark"] for r in json.loads(body)["items"][0]["remarks"]]), (200, ["shorter"]))

    def test_a_request_the_page_never_sends_breaks_nothing(self):
        log = io.StringIO()
        with contextlib.redirect_stderr(log):
            for body in ("[1]", '{"sample": "03", "kind": "remark", "value": "x", "second": NaN}', '{"sample": "03", "kind": "remark", "value": "x", "second": -1}', '{"sample": "03", "kind": "remark", "value": "x", "second": 1' + "0" * 400 + "}"):
                self.assertEqual(self.ask("POST", f"/api/{self.sid}/mark", body)[0], 400, body)
            (desk.STATE / self.sid / "results.json").write_text("{")
            self.assertEqual(self.ask("GET", f"/api/{self.sid}")[0], 400)
        self.assertEqual(self.ask("GET", "/api/sets")[0], 200)
        self.assertIn(f"/api/{self.sid}", log.getvalue())      # a damaged file is in the log, with its set

    def test_queue_refuses_bad_input(self):
        for bad in ({"link": "javascript:alert(1)"}, {"link": "http://x.pl"}, {"id": "../x"}, {"state": ""}, {"unknown": "x"}, {"text": 5}, {"stage": "someday"}):
            with self.subTest(bad), self.assertRaises(desk.Refused):
                self.put_queue(**bad)
        with self.assertRaises(desk.Refused):
            self.put_queue(week=[{"day": "2026-12-24"}])
        self.put_queue()
        for body in ({"id": "none", "remark": "x"}, {"id": "s4", "remark": "  "}, {"id": "s4"}):
            self.assertEqual(self.ask("POST", "/api/queue", json.dumps(body))[0], 400, body)
        self.assertEqual(self.ask("POST", "/api/queue", json.dumps({"id": "s4", "remark": "x"}), Origin="http://evil.example")[0], 403)


    def test_the_page_carries_the_texts_of_its_language(self):
        self.assertIn(b"DESK_TEXTS = {}", self.ask("GET", "/")[1])
        with mock.patch.object(desk, "LANG", "pl"):
            self.assertIn(b"Kolejka pracy", self.ask("GET", "/")[1])
        for unknown in ("xx", "../pl", "pl.json"):
            with self.assertRaises(desk.Refused):
                desk.page(unknown)

    def test_every_text_of_the_page_has_its_polish_one_and_no_other(self):
        page, texts = desk.SCRIPT.read_text(), json.loads((desk.HERE / "lang/pl.json").read_text())
        for key, value in texts.items():
            self.assertEqual(sorted(set(re.findall(r"\{\d\}", key))), sorted(set(re.findall(r"\{\d\}", value))), key)
        code = re.sub(r"\s+", " ", page)
        used = {m.replace("\\'", "'") for call in re.findall(r"\bT\((?:[^()']|'(?:[^'\\]|\\.)*'|\([^()]*\))*\)", code) for m in re.findall(r"'((?:[^'\\]|\\.)*)'", call)}
        said = {*desk.TAGS, *desk.BOTH, *re.findall(r'"([^"]+)"', "".join(re.findall(r"result = (.+)", Path(desk.__file__).read_text())))}
        for text in sorted(said):
            self.assertIn(text, texts)
        self.assertGreater(len(used), 90)
        nobody = {key for key in texts if key != "locale" and key not in used | said and key not in page and key not in desk.PAGE.read_text() and key not in Path(desk.__file__).read_text()}
        self.assertEqual(nobody, set())
        self.assertEqual({u for u in used if re.search(r"[a-z]{3}", u) and u not in texts and u not in ("span", "small", "decision", "score", "tag", "choice")}, set())

    def test_the_command_line_reads_what_was_judged(self):
        self.mark("03", "score", 4)
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            self.assertEqual((desk.main(["results", self.sid]), desk.main(["list"]), desk.main(["results", "00000000"])), (0, 0, 2))
        self.assertIn("mark 4/5", out.getvalue())
        self.assertIn("No set 00000000", out.getvalue())

    def test_the_page_in_a_browser(self):
        """keys, a remark with its second, the consent, the queue; in English and in Polish"""
        if shutil.which("node") is None or not Path("/usr/bin/google-chrome").exists():
            self.skipTest("no node or chrome")
        film = self.dir.parent / "film.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=180x320:d=8", "-f", "lavfi", "-i", "sine=440:d=8", "-pix_fmt", "yuv420p", str(film)], check=True)
        listing = self.dir.parent / "film.json"
        listing.write_text(json.dumps({"samples": [{"file": str(film), "publish": {"when": "Thu 14 Jan, 17:00", "title": "A title", "description": "About",
                                                                                      "fixed": [{"second": 2.5, "remark": "too loud", "done": "lower"}]}}]}))
        sid = desk.make_set([str(listing)], "Publish this film?")
        self.put_queue()
        shots = Path(os.environ.get("DESK_SHOTS") or tempfile.mkdtemp())      # DESK_SHOTS keeps the pictures
        if "DESK_SHOTS" not in os.environ:
            self.addCleanup(shutil.rmtree, shots, ignore_errors=True)
        for lang in ("en", "pl"):
            with mock.patch.object(desk, "LANG", lang):
                r = subprocess.run(["node", str(ROOT / "tests/desk_ui.mjs"), f"http://127.0.0.1:{self.port}", self.sid, sid, lang, str(shots)], capture_output=True, text=True, timeout=120, check=False)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual([x["kind"] for x in desk.load(sid)["results"]["rows"]], ["remark", "decision"])


RULES = {"zone": "Europe/Warsaw", "day": [8, 20], "buffer": 1, "answer_h": 4, "night_lanes": ["card"]}


class Week(unittest.TestCase):
    def rows(self, films, now="2027-01-04T07:00+00:00", **rules):      # 08:00 in Warsaw
        read, listed = planner.read({**RULES, **rules, "films": films})
        return planner.week(planner.plan(listed, read, datetime.fromisoformat(now).astimezone(timezone.utc)), read)

    def film(self, ident, *steps, **more):
        return {"id": ident, "title": ident, "steps": [{"lane": lane, "hours": hours, "what": "x"} for lane, hours in steps], **more}

    def test_a_person_sleeps_and_a_machine_does_not(self):
        got = self.rows([self.film("a", ("editor", 14), ("card", 14))])
        self.assertEqual([(r["day"][-2:], r["time"]) for r in got], [("04", "08:00–20:00"), ("05", "08:00–10:00"), ("05", "10:00–00:00 (+1 d)")])

    def test_one_thing_at_a_time_and_the_order_is_the_priority(self):
        got = self.rows([self.film("a", ("editor", 3)), self.film("b", ("editor", 2)), self.film("c", ("card", 1))])
        self.assertEqual([(r["title"], r["time"]) for r in got], [("c", "08:00–09:00"), ("a", "08:00–11:00"), ("b", "11:00–13:00")])

    def test_an_answer_is_waited_for_and_after_holds_a_film_back(self):
        got = self.rows([self.film("a", ("you", 0), ("editor", 1)), self.film("b", ("editor", 1), after="a"), self.film("c", ("editor", 1), after="2027-01-06T09:00")])
        self.assertEqual([(r["title"], r["day"][-2:], r["time"]) for r in got], [("a", "04", "08:00"), ("a", "04", "12:00–13:00"), ("b", "04", "13:00–14:00"), ("c", "06", "09:00–10:00")])

    def test_the_working_day_keeps_its_hours_when_the_clocks_change(self):
        got = self.rows([self.film("a", ("editor", 13))], now="2027-03-27T07:00+00:00")
        self.assertEqual([r["time"] for r in got], ["08:00–20:00", "08:00–09:00"])

    def test_a_wrong_list_is_named(self):
        good = self.film("a", ("editor", 1))
        for films in (["a"], [good, good], [{**good, "after": "nobody"}], [self.film("a", ("editor", 0))], [self.film("a", ("editor", 1e9))], [self.film("a", ("editor", 1), series="s" * 61)], [{"id": "a"}]):
            with self.assertRaises(planner.WrongList, msg=films):
                self.rows(films)
        for key, wrong in (("day", [20, 8]), ("day", [8.5, 20]), ("days", "8"), ("buffer", 0), ("zone", "Nowhere"), ("days", 1e12), ("buffer", 1e12), ("answer_h", 1e12)):
            with self.assertRaises(planner.WrongList, msg=key):
                planner.read({**RULES, key: wrong, "films": [good]})
        with self.assertRaises(planner.WrongList):
            self.rows([{**good, "id": "a_1"}])                 # the desk would refuse it later
        long, step = "x" * 201, good["steps"][0]
        for film in ({**good, "title": long}, {**good, "steps": [{**step, "lane": long}]}, {**good, "steps": [{**step, "what": long}]}):
            with self.assertRaisesRegex(planner.WrongList, "200 characters"):
                self.rows([film])
        for series in (None, "", "s" * 60):                    # an empty series is no series
            self.assertEqual(len(self.rows([{**good, "series": series}])), 1)

    def test_a_queue_that_cannot_be_written_is_said(self):
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as said:
            self.assertEqual(planner.main([str(ROOT / "desk/films.example.json"), "--out", str(Path(d) / "no" / "q.json")]), 2)
        self.assertIn("plan: ", said.getvalue())

    def test_two_films_with_one_title_keep_their_own_stage(self):
        films = [{**self.film("a", ("editor", 1)), "title": "Same"}, {**self.film("b", ("editor", 1), after="2027-03-01"), "title": "Same"}]
        rules, listed = planner.read({**RULES, "films": films})
        now = datetime(2027, 1, 4, 8, tzinfo=timezone.utc)
        self.assertEqual([i["stage"] for i in planner.queue(listed, planner.plan(listed, rules, now), now)], ["now", "later"])

    def test_the_example_goes_through_to_the_desk(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(desk, "STATE", Path(d)), contextlib.redirect_stdout(io.StringIO()):
            out = Path(d) / "q.json"
            self.assertEqual(planner.main([str(ROOT / "desk/films.example.json"), "--out", str(out), "--now", "2027-01-04T09:00"]), 0)
            self.assertEqual(desk.main(["queue", str(out)]), 0)
            got = desk.queue()
        self.assertEqual(([i["stage"] for i in got["items"]], len(got["calendar"])), (["now", "next", "next"], 2))


if __name__ == "__main__":
    unittest.main()
