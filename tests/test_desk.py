"""desk/desk.py: sets, verdicts, the queue and the page's server; a throw-away state folder, made-up tones."""
import contextlib
import importlib
import io
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timezone
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Any
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "desk"))
od: Any = importlib.import_module("desk")   # scripts beside their page, not a package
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
        patch = mock.patch.object(od, "STATE", Path(self.state.name))
        patch.start()
        self.addCleanup(patch.stop)
        self.sid = od.make_set([str(self.dir)], "Which voice?")

    def mark(self, sample, kind, value=None, second=None, **more):
        return od.mark(self.sid, {"sample": sample, "kind": kind, "value": value, "second": second, **more})


class Films(Base):
    """A finished film: "Go, publish" is the consent to publish this file at this time."""

    def film(self, when="Thu 24 Dec, 12:00", **more):
        path = self.dir.parent / "film.wav"
        if not path.exists():
            tone(path, "0dB")
        cover = self.dir.parent / "cover.png"
        cover.write_bytes(b"\x89PNG")
        listing = Path(self.state.name) / "film.json"
        listing.write_text(json.dumps({"samples": [{"file": str(path), "publish": {"when": when, "title": "Title", "description": "About", "cover": str(cover), **more}}]}))
        return od.make_set([str(listing)], "Film?")

    def test_the_consent_is_told_with_its_time_and_the_second_press_takes_it_back(self):
        sid = self.film()
        body = {"sample": "01", "kind": "decision", "value": "publish"}
        od.mark(sid, body)
        self.assertIn("PUBLISH: Thu 24 Dec, 12:00", od.told(od.load(sid)))
        self.assertEqual(od.mark(sid, body)["rows"], [])

    def test_something_to_fix_cancels_the_consent(self):
        sid = self.film()
        od.mark(sid, {"sample": "01", "kind": "decision", "value": "publish"})
        rows = od.mark(sid, {"sample": "01", "kind": "remark", "value": "music down", "second": 3})["rows"]
        self.assertEqual([r["kind"] for r in rows], ["remark"])

    def test_no_consent_for_a_file_that_changed_or_for_a_plain_sample(self):
        sid = self.film()
        path = self.dir.parent / "film.wav"
        path.write_bytes(path.read_bytes() + b"0")
        self.addCleanup(path.unlink)
        for where in (sid, self.sid):
            with self.assertRaises(od.Refused):
                od.mark(where, {"sample": "01" if where == sid else "03", "kind": "decision", "value": "publish"})

    def test_another_time_is_another_question_and_old_consent_does_not_count(self):
        first = self.film()
        od.mark(first, {"sample": "01", "kind": "decision", "value": "publish"})
        second = self.film(when="Fri 25 Dec, 12:00")
        self.assertNotEqual(first, second)
        self.assertEqual(od.load(second)["results"]["rows"], [])

    def test_a_film_without_time_or_title_is_refused_and_the_page_gets_no_paths(self):
        with self.assertRaises(od.Refused):
            self.film(when="")
        self.assertNotIn(str(self.dir.parent), json.dumps(od.public(od.load(self.film()))))


    def test_fixed_list_reaches_the_page(self):
        rows = [{"second": 3.5, "remark": "too loud", "done": "lower"}, {"second": None, "remark": "title", "done": "new"}, {"remark": "x", "done": "y"}]
        shown = od.public(od.load(self.film(fixed=rows)))["samples"][0]["publish"]["fixed"]
        self.assertEqual([r["second"] for r in shown], [3.5, None, None])

    def test_an_empty_fixed_list_does_not_change_the_question(self):
        """A new id would drop the consent already given."""
        first = self.film()
        self.assertEqual((self.film(fixed=[]), self.film(fixed=None)), (first, first))
        self.assertNotIn("fixed", od.load(first)["samples"][0]["publish"])

    def test_wrong_fixed_list_is_refused(self):
        good = {"second": 1, "remark": "a", "done": "b"}
        for wrong in ("", "text", {}, good, [1], [{**good, "second": "1"}], [{**good, "second": True}], [{**good, "second": -1}], [{**good, "second": float("nan")}],
                      [{**good, "remark": ""}], [{**good, "done": 2}], [{"second": 1, "remark": "a"}], [{**good, "extra": 1}]):
            with self.assertRaises(od.Refused, msg=wrong):
                self.film(fixed=wrong)
        with self.assertRaises(od.Refused):
            od.publishing("tomorrow", self.dir)

    def test_start_page_line_says_how_the_film_ended(self):
        sid = self.film()
        line = lambda: od.listed(od.load(sid))
        self.assertEqual((line()["film"], line()["result"], line()["remarks"]), (True, "judged", 0))
        od.mark(sid, {"sample": "01", "kind": "remark", "value": "a"})
        od.mark(sid, {"sample": "01", "kind": "remark", "value": "b"})
        self.assertEqual((line()["result"], line()["judged"][:2]), ("to fix: {0}", "20"))
        od.mark(sid, {"sample": "01", "kind": "decision", "value": "publish"})
        self.assertEqual(line()["result"], "agreed to publish")
        self.mark("03", "score", 3)
        self.assertEqual((od.listed(od.load(self.sid))["film"], od.listed(od.load(self.sid))["result"]), (False, "judged"))

    def test_an_old_tab_of_a_withdrawn_film_cannot_agree_or_bring_it_back(self):
        sid = self.film()
        od.main(["withdraw", sid])
        with self.assertRaises(od.Refused):
            od.mark(sid, {"sample": "01", "kind": "decision", "value": "publish"})
        od.mark(sid, {"sample": "01", "kind": "remark", "value": "a"})
        self.assertEqual(od.mark(sid, {"kind": "done"})["state"], od.WITHDRAWN)


class Sets(Base):
    def test_folder_gives_a_pair_and_a_single_and_skips_other_files(self):
        self.assertEqual(od.items(od.load(self.sid)), ["pair 01", "03"])

    def test_every_sample_ends_up_equally_loud(self):
        heard = [s["lufs"] + 20 * math.log10(s["volume"]) for s in od.load(self.sid)["samples"]]
        self.assertLess(max(heard) - min(heard), 0.1)
        self.assertEqual(max(s["volume"] for s in od.load(self.sid)["samples"]), 1.0)

    def test_one_very_quiet_sample_does_not_silence_the_rest(self):
        rows = [{"lufs": -60.0}, {"lufs": -20.0}, {"lufs": None}]
        od.level(rows)
        self.assertEqual([r["volume"] for r in rows], [1.0, round(10 ** -0.5, 4), 1.0])

    def test_asking_twice_is_one_set_and_keeps_the_verdicts(self):
        self.mark("03", "score", 5)
        self.assertEqual(od.make_set([str(self.dir)], "Which voice?"), self.sid)
        self.assertEqual(len(od.load(self.sid)["results"]["rows"]), 1)

    def test_a_rendered_again_file_is_a_new_set_and_the_old_one_says_so(self):
        one = self.dir.parent / "x.wav"
        tone(one, "0dB")
        old = od.make_set([str(one)], "ok?")
        tone(one, "-3dB", 2)
        self.assertNotEqual(od.make_set([str(one)], "ok?"), old)
        self.assertIn("changed", od.told(od.load(old)))

    def test_refuses_what_cannot_be_judged(self):
        for sources, pair in (([str(self.dir / "notes.txt")], False), ([str(self.dir / "none.wav")], False), ([str(self.dir)], True)):
            with self.assertRaises(od.Refused):
                od.make_set(sources, "?", pair)

    def test_set_file_with_a_fragment(self):
        plan = self.dir.parent / "z.json"
        plan.write_text(json.dumps({"samples": [{"file": "samples/02.wav", "label": "middle", "start": 0.2, "end": 1.0}]}))
        sample = od.load(od.make_set([str(plan)], "?"))["samples"][0]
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
        self.assertEqual((done["state"], done["skipped"]), (od.DONE, []))
        self.assertIn("chosen 02 (01_B)", od.told(od.load(self.sid)))
        self.assertIn("01_B.wav", od.told(od.load(self.sid)))

    def test_nothing_judged_keeps_waiting_and_a_part_names_the_skipped(self):
        self.assertEqual(self.mark("", "done")["state"], od.WAITING)
        self.mark("03", "score", 3)
        done = self.mark("", "done")
        self.assertEqual((done["state"], done["skipped"]), (od.DONE, ["pair 01"]))

    def test_refuses_nonsense(self):
        for sample, kind, value in (("99", "score", 3), ("03", "score", 6), ("03", "score", True), ("03", "tag", "x"), ("03", "choice", "01"), ("pair 01", "choice", "03"),
                                    ("03", "remark", "  "), ("03", "other", 1)):
            with self.assertRaises(od.Refused, msg=(sample, kind, value)):
                self.mark(sample, kind, value)


class Server(Base):
    def setUp(self):
        super().setUp()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), od.Page)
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
        self.assertNotIn(str(self.dir).encode(), self.ask("GET", f"/api/{self.sid}")[1])

    def test_another_page_may_neither_read_nor_write(self):
        body = json.dumps({"sample": "03", "kind": "score", "value": 1})
        self.assertEqual(self.ask("GET", f"/api/{self.sid}", Host="evil.example")[0], 403)
        self.assertEqual(self.ask("POST", f"/api/{self.sid}/mark", body, Origin="http://evil.example")[0], 403)
        self.assertEqual(self.ask("POST", f"/api/{self.sid}/mark", body)[0], 200)
        self.assertEqual(self.ask("POST", f"/api/{self.sid}/mark", "{")[0], 400)

    def put_queue(self, week=None, **more):
        item = {"id": "s4", "stage": "now", "title": "s4: a comparison", "state": "voice", "series": "Clone", "text": "Which model?"} | more
        path = self.dir.parent / "queue.json"
        path.write_text(json.dumps({"items": [item], "calendar": [{"when": "2027-01-14 17:00", "place": "YouTube", "kind": "short", "title": "Film", "series": "Clone"}], **({"week": week} if week is not None else {})}), encoding="utf-8")
        od.set_queue(path)

    def test_queue_shows_work_and_takes_a_remark(self):
        self.assertEqual(json.loads(self.ask("GET", "/api/queue")[1])["items"], [])
        self.put_queue(link="https://www.youtube.com/shorts/x")
        code, body, _ = self.ask("POST", "/api/queue", json.dumps({"id": "s4", "remark": " change the end "}))
        self.assertEqual((code, [r["remark"] for r in json.loads(body)["items"][0]["remarks"]]), (200, ["change the end"]))
        self.put_queue()                                       # a new state of the queue keeps what he wrote
        got = json.loads(self.ask("GET", "/api/queue")[1])
        self.assertEqual((len(got["items"][0]["remarks"]), got["calendar"][0]["title"]), (1, "Film"))

    def test_queue_refuses_bad_input(self):
        for bad in ({"link": "javascript:alert(1)"}, {"link": "http://x.pl"}, {"id": "../x"}, {"state": ""}, {"unknown": "x"}, {"text": 5}, {"stage": "someday"}):
            with self.subTest(bad), self.assertRaises(od.Refused):
                self.put_queue(**bad)
        with self.assertRaises(od.Refused):
            self.put_queue(week=[{"day": "2026-12-24"}])
        self.put_queue()
        for body in ({"id": "none", "remark": "x"}, {"id": "s4", "remark": "  "}, {"id": "s4"}):
            self.assertEqual(self.ask("POST", "/api/queue", json.dumps(body))[0], 400, body)
        self.assertEqual(self.ask("POST", "/api/queue", json.dumps({"id": "s4", "remark": "x"}), Origin="http://evil.example")[0], 403)


    def test_the_page_carries_the_texts_of_its_language(self):
        self.assertIn(b"LANG={}", self.ask("GET", "/")[1])
        with mock.patch.object(od, "LANG", "pl"):
            self.assertIn(b"Kolejka pracy", self.ask("GET", "/")[1])
        for unknown in ("xx", "../pl", "pl.json"):
            with self.assertRaises(od.Refused):
                od.page(unknown)

    def test_every_text_of_the_page_has_its_polish_one_and_no_other(self):
        page, texts = od.PAGE.read_text(), json.loads((od.HERE / "lang/pl.json").read_text())
        for key, value in texts.items():
            self.assertEqual(sorted(set(re.findall(r"\{\d\}", key))), sorted(set(re.findall(r"\{\d\}", value))), key)
        used = set(re.findall(r"T\('((?:[^'\\]|\\.)*)'", page))
        self.assertGreater(len(used), 60)
        self.assertEqual({u for u in used if u.replace("\\'", "'") not in texts}, set())

    def test_the_command_line_reads_what_was_judged(self):
        self.mark("03", "score", 4)
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            self.assertEqual((od.main(["results", self.sid]), od.main(["list"]), od.main(["results", "00000000"])), (0, 0, 2))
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
        sid = od.make_set([str(listing)], "Publish this film?")
        self.put_queue()
        shots = Path(tempfile.mkdtemp())
        for lang in ("en", "pl"):
            with mock.patch.object(od, "LANG", lang):
                r = subprocess.run(["node", str(ROOT / "tests/desk_ui.mjs"), f"http://127.0.0.1:{self.port}", self.sid, sid, lang, str(shots)], capture_output=True, text=True, timeout=120, check=False)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual([x["kind"] for x in od.load(sid)["results"]["rows"]], ["remark", "decision"])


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
        for films in ([good, good], [{**good, "after": "nobody"}], [self.film("a", ("editor", 0))], [{"id": "a"}]):
            with self.assertRaises(planner.WrongList, msg=films):
                self.rows(films)
        with self.assertRaises(planner.WrongList):
            self.rows([good], day=[20, 8])

    def test_the_example_goes_through_to_the_desk(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(od, "STATE", Path(d)), contextlib.redirect_stdout(io.StringIO()):
            out = Path(d) / "q.json"
            self.assertEqual(planner.main([str(ROOT / "desk/films.example.json"), "--out", str(out), "--now", "2027-01-04T09:00"]), 0)
            self.assertEqual(od.main(["queue", str(out)]), 0)
            got = od.queue()
        self.assertEqual(([i["stage"] for i in got["items"]], len(got["calendar"])), (["now", "next", "next"], 2))


if __name__ == "__main__":
    unittest.main()
