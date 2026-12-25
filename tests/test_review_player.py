"""review_player.py: Kamil watches the dry film and leaves notes at the pause (2026-11-15)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import review_gate
import review_player as rp

WORDS = [{"offsets": {"from": 10000, "to": 10400}, "text": " szlaban"}, {"offsets": {"from": 10500, "to": 10900}, "text": " blokuje"},
         {"offsets": {"from": 30000, "to": 30400}, "text": " daleko"}]
EDL = {"segments": [{"in": 8.0, "out": 12.0}, {"in": 29.0, "out": 31.0}]}


class PartsTest(unittest.TestCase):
    def test_a_note_keeps_the_recording_second_and_the_words_said_there(self):
        n = rp.note(EDL, WORDS, 2.3, "karta za wcześnie")
        self.assertEqual(n, {"t": 2.3, "src": 10.3, "words": "szlaban blokuje", "text": "karta za wcześnie"})
        self.assertEqual(rp.note(EDL, WORDS, 5.0, "x")["src"], 30.0)  # after the cut: the second piece

    def test_byte_ranges_a_video_element_asks_for(self):
        self.assertEqual(rp.byte_range("bytes=0-", 100), (0, 99))
        self.assertEqual(rp.byte_range("bytes=10-19", 100), (10, 19))
        self.assertEqual(rp.byte_range("bytes=-30", 100), (70, 99))
        self.assertEqual(rp.byte_range("bytes=90-500", 100), (90, 99))
        self.assertIsNone(rp.byte_range(None, 100))
        self.assertIsNone(rp.byte_range("bytes=200-", 100))


class ServerTest(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        (self.d / "w.json").write_text(json.dumps({"transcription": WORDS}))
        (self.d / "plan_long.json").write_text(json.dumps({"words": "w.json"}))
        (self.d / "edl_long.json").write_text(json.dumps(EDL))
        self.video = self.d / "long.mp4"; self.video.write_bytes(bytes(range(256)) * 4)
        self.rv = rp.Review(self.d, "long", self.video)
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), rp.handler(self.rv))
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"

    def tearDown(self):
        self.srv.shutdown(); self.srv.server_close()

    def post(self, path, body):
        r = urllib.request.urlopen(urllib.request.Request(self.url + path, data=json.dumps(body).encode(), method="POST"))
        return json.loads(r.read())

    def test_notes_are_saved_in_film_order_deleted_and_marked_done(self):
        self.post("/note", {"t": 5.0, "text": "drugi"})
        st = self.post("/note", {"t": 2.3, "text": "pierwszy"})
        self.assertEqual([n["text"] for n in st["notes"]], ["pierwszy", "drugi"])
        self.post("/delete", {"i": 1})
        self.post("/done", {})
        saved = json.loads((self.d / "review_notes_long.json").read_text())
        self.assertEqual([n["text"] for n in saved["notes"]], ["pierwszy"])
        self.assertTrue(saved["done"])
        self.assertEqual(rp.Review(self.d, "long", self.video).state["notes"][0]["words"], "szlaban blokuje")  # reopened

    def test_a_bad_note_is_400_and_another_page_may_not_write(self):  # pg-review 2026-11-15
        with self.assertRaises(urllib.error.HTTPError) as e: self.post("/note", {"text": "bez czasu"})
        self.assertEqual(e.exception.code, 400)
        req = urllib.request.Request(self.url + "/note", data=b'{"t": 1, "text": "x"}', method="POST",
                                     headers={"Origin": "http://evil.example"})
        with self.assertRaises(urllib.error.HTTPError) as e: urllib.request.urlopen(req)
        self.assertEqual(e.exception.code, 403)
        self.assertEqual(self.rv.state["notes"], [])

    def test_the_player_names_its_work_dir_so_a_port_collision_is_seen(self):  # pg-review r5 2026-12-05
        with urllib.request.urlopen(self.url + "/work") as r:
            self.assertEqual(r.read().decode(), str(self.d.resolve()))
        sh = (Path(__file__).resolve().parent.parent / "run_short.sh").read_text()
        self.assertIn('"http://127.0.0.1:$port/s/$id/work")" = "$here"', sh)  # the probe asks who answers, not only that someone does

    def test_the_video_is_served_in_ranges_so_the_player_can_seek(self):
        req = urllib.request.Request(self.url + "/video", headers={"Range": "bytes=256-259"})
        with urllib.request.urlopen(req) as r:
            self.assertEqual(r.status, 206)
            self.assertEqual(r.headers["Content-Range"], "bytes 256-259/1024")
            self.assertEqual(r.read(), bytes([0, 1, 2, 3]))
        with urllib.request.urlopen(self.url + "/") as r:
            page = r.read().decode()
        self.assertIn("Spacja: odtwarzaj / pauza", page)
        # Kamil 2026-11-22: after a click on the player Space went to the <video> controls, only one note could be left;
        # the page takes the key first (capture on window) and the video has no controls of its own
        self.assertIn("window.addEventListener('keydown'", page)
        self.assertIn("e.preventDefault()},true);", page)
        self.assertNotIn(" controls", page)
        self.assertIn("NIE ZAPISANE", page)  # a failed save is said, not lost
        self.assertIn("Git, renderuj w pełnej jakości", page)
        self.assertIn("To nie jest zgoda na publikację", page)
        self.assertNotRegex(page, r"%[A-Z]+%")

    def test_every_note_left_in_the_browser_is_saved_and_listed(self):
        """Kamil 2026-11-23 "powinno byc widac wszystkie notatki jakie zostawilem a nie tylko ostatnia": a click on the
        player instead of Enter left the box open, the next Space cleared it, nothing was saved"""
        if shutil.which("node") is None or not Path("/usr/bin/google-chrome").exists(): self.skipTest("no node or chrome")
        r = subprocess.run(["node", str(ROOT / "tests" / "review_player_ui.mjs"), self.url], capture_output=True, text=True, timeout=60, check=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        got = json.loads(r.stdout.strip().splitlines()[-1])
        self.assertEqual(sorted(got["saved"]), ["druga", "pierwsza"])  # Esc dropped "porzucona"
        self.assertEqual(len(got["shown"]), 2)
        self.assertEqual(got["kept"], ["block", "nie doszla", "tx"])  # focused: Enter retries  # a failed save keeps the text (ops review 2026-11-23)
        self.assertEqual(got["badRate"], [1, 2])  # a broken stored speed: 1x, notes still listed (code review 2026-11-23)
        self.assertEqual(got["speed"], [1.5, "BODY"])  # Kamil 2026-11-23 "nie moge kliknac zeby szybciej sluchac"; button not focused
        self.assertEqual(sorted(n["text"] for n in json.loads((self.d / "review_notes_long.json").read_text())["notes"]), ["druga", "pierwsza"])


class HubTest(unittest.TestCase):
    """Kamil 2026-12-05 (NOTES_LOG 123, 124): every short on one page, each with its title and own notes; the send button
    = Gotowe + every note into the learning inbox once"""

    def short(self, name):
        d = self.d / name; d.mkdir(exist_ok=True)
        (d / "w.json").write_text(json.dumps({"transcription": WORDS}))
        (d / "plan_short.json").write_text(json.dumps({"words": "w.json"}))
        (d / "edl_short.json").write_text(json.dumps(EDL))
        v = d / "preview_final.mp4"; v.write_bytes(bytes(range(256)) * 4)
        return rp.register(d, "short", v, f"{name.upper()} · temat", hub=self.hub)

    def setUp(self):
        self.d = Path(tempfile.mkdtemp()); self.hub = self.d / "hub.json"; self.inbox = self.d / "inbox.jsonl"
        self.a, self.b = self.short("d1"), self.short("d2")
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), rp.hub_handler(rp.Hub(self.hub, self.inbox)))
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"

    def tearDown(self):
        self.srv.shutdown(); self.srv.server_close()

    def post(self, path, body):
        r = urllib.request.urlopen(urllib.request.Request(self.url + path, data=json.dumps(body).encode(), method="POST"))
        return json.loads(r.read())

    def get(self, path):
        return urllib.request.urlopen(self.url + path).read().decode()

    def version(self, sid, name):
        v = str((self.d / name / "preview_final.mp4").stat().st_mtime_ns)
        self.assertIn(f'data-v="{v}"', self.get(f"/s/{sid}/"))
        return v

    def gate(self, name):
        return review_gate.check(self.d / name, "short")

    def refused(self, path, body):
        with self.assertRaises(urllib.error.HTTPError) as e: self.post(path, body)
        self.assertEqual(e.exception.code, 409)
        return e.exception.read().decode()

    def test_the_list_has_waiting_shorts_first_and_loads_no_film(self):
        c = self.short("d3")
        self.post(f"/s/{c}/git", {"v": self.version(c, "d3")})  # the newest is done, so it goes below
        page = self.get("/")
        self.assertLess(page.index("D2 · temat"), page.index("D1 · temat"))
        self.assertLess(page.index("D1 · temat"), page.index("Obejrzane"))
        self.assertLess(page.index("Obejrzane"), page.index("D3 · temat"))
        self.assertNotIn("<video", page)
        self.assertIn('<span class="tag git">Git</span>', page); self.assertIn('<span class="tag">czeka</span>', page)

    def test_no_other_page_may_hold_this_one_in_a_frame(self):
        """a page in the same browser could lay this one over its own and lead a click onto "Git" (review of 2026-12-25)"""
        for path in ("/", f"/s/{self.a}/", f"/s/{self.a}/notes", "/hub"):
            h = urllib.request.urlopen(self.url + path).headers
            self.assertEqual((h["X-Frame-Options"], h["Content-Security-Policy"]), ("DENY", "frame-ancestors 'none'"), path)

    def test_a_short_whose_folder_is_not_whole_says_so(self):
        """a missing file ended in a broken connection and an empty page"""
        (self.d / "d2" / "edl_short.json").unlink(); (self.d / "d2" / "preview_final.mp4").write_bytes(b"x" * 700)
        for path, body in ((f"/s/{self.b}/", None), (f"/s/{self.b}/notes", None), (f"/s/{self.b}/git", b"{}")):
            with self.subTest(path), self.assertRaises(urllib.error.HTTPError) as e: urllib.request.urlopen(urllib.request.Request(self.url + path, data=body))
            page = path.endswith("/")  # the page's own calls show the answer as a message: words, no html
            text = e.exception.read().decode()
            self.assertEqual((e.exception.code, e.exception.headers["Content-Type"]), (500, "text/html; charset=utf-8" if page else "text/plain; charset=utf-8"))
            self.assertIn("edl_short.json", text); self.assertEqual("<" in text, page, text)
        self.assertIn("nie da się otworzyć", self.get("/")); self.assertIn("D1", self.get(f"/s/{self.a}/"))

    def test_the_old_links_of_run_short_still_land_on_the_short(self):
        page = self.get("/")  # /#s-<id>: the hash stays in the browser, the list page sends it on
        self.assertIn(r"location.hash.match(/^#s-([0-9a-f]{8})$/)", page)
        self.assertIn("location.replace('/s/'+h[1]+'/')", page)
        for path in (f"/s/{self.a}", f"/s/{self.a}/"):
            one = self.get(path)
            self.assertIn("D1 · temat", one); self.assertNotIn("D2 · temat", one)
            self.assertIn(f'src="/s/{self.a}/video"', one); self.assertNotIn(f"/s/{self.b}", one)
        with self.assertRaises(urllib.error.HTTPError) as e: self.get("/s/0000beef/")
        self.assertEqual(e.exception.code, 404)

    def test_git_opens_the_full_render_and_a_second_press_takes_it_back(self):
        v = self.version(self.a, "d1")
        st = self.post(f"/s/{self.a}/git", {"v": v})
        self.assertTrue(st["done"]); self.assertEqual(st["notes"], [])
        self.assertTrue(self.gate("d1")[0])
        self.assertFalse(self.inbox.exists())  # Git teaches nothing
        self.assertFalse(self.post(f"/s/{self.a}/ungit", {})["done"])
        self.assertFalse(self.gate("d1")[0])

    def test_a_note_takes_git_back_and_git_is_refused_while_a_note_is_open(self):
        v = self.version(self.a, "d1")
        self.post(f"/s/{self.a}/git", {"v": v})
        self.assertFalse(self.post(f"/s/{self.a}/note", {"t": 1.0, "text": "napis na twarzy"})["done"])
        self.assertFalse(self.gate("d1")[0])
        self.assertIn("uwagi", self.refused(f"/s/{self.a}/git", {"v": v}))
        self.post(f"/s/{self.a}/done", {})
        self.refused(f"/s/{self.a}/git", {"v": v})  # sent, not fixed yet
        self.assertIn("do poprawy: 1", self.get("/"))

    def test_deleting_the_last_sent_note_is_not_a_git(self):
        self.post(f"/s/{self.a}/note", {"t": 1.0, "text": "napis na twarzy"})
        self.post(f"/s/{self.a}/done", {})
        self.assertFalse(self.post(f"/s/{self.a}/delete", {"i": 0})["done"])
        self.assertFalse(self.gate("d1")[0])

    def test_git_on_a_page_of_an_older_preview_is_refused(self):
        v = self.version(self.a, "d1")
        video = self.d / "d1/preview_final.mp4"
        os.utime(video, ns=(int(v) + 10**9, int(v) + 10**9))  # a new dry run while the tab stayed open
        self.assertIn("nowszy podgląd", self.refused(f"/s/{self.a}/git", {"v": v}))
        v = self.version(self.a, "d1")
        (self.d / "d1/edl_short.json").write_text(json.dumps({**EDL, "recut": 1}))  # recut, the preview not made yet
        self.assertIn("cięcie", self.refused(f"/s/{self.a}/git", {"v": v}))
        self.assertFalse(self.gate("d1")[0])

    def test_a_fixed_written_by_the_editor_while_the_hub_runs_survives_every_click(self):
        nf = self.d / "d1/review_notes_short.json"
        self.post(f"/s/{self.a}/note", {"t": 1.0, "text": "napis na twarzy"})
        self.post(f"/s/{self.a}/done", {})
        st = json.loads(nf.read_text()); st["notes"][0]["fixed"] = "napis niżej"; nf.write_text(json.dumps(st))  # the editor
        self.assertIn("poprawione: 1", self.get("/"))
        self.assertEqual(json.loads(self.get(f"/s/{self.a}/notes"))["notes"][0]["fixed"], "napis niżej")
        v = self.version(self.a, "d1")
        self.post(f"/s/{self.a}/note", {"t": 2.0, "text": "nowa"})
        self.refused(f"/s/{self.a}/git", {"v": v})  # the new note is open
        self.post(f"/s/{self.a}/delete", {"i": 1})
        self.post(f"/s/{self.a}/git", {"v": v})
        self.post(f"/s/{self.a}/ungit", {})
        self.post(f"/s/{self.a}/done", {})
        self.assertEqual([n.get("fixed") for n in json.loads(nf.read_text())["notes"]], ["napis niżej"])

    def test_a_notes_file_half_written_is_not_saved_over(self):
        nf = self.d / "d1/review_notes_short.json"
        self.post(f"/s/{self.a}/note", {"t": 1.0, "text": "napis na twarzy"})
        nf.write_text('{"notes": [')
        with self.assertRaises(urllib.error.HTTPError) as e: self.post(f"/s/{self.a}/note", {"t": 2.0, "text": "druga"})
        self.assertEqual(e.exception.code, 400)
        self.assertEqual(nf.read_text(), '{"notes": [')

    def test_a_short_that_cannot_be_read_does_not_take_the_list_down(self):
        (self.d / "d1/edl_short.json").unlink()
        page = self.get("/")
        self.assertIn("nie da się otworzyć", page); self.assertIn("D2 · temat", page)

    def test_every_short_is_on_one_page_with_its_title_and_own_notes(self):
        page = urllib.request.urlopen(self.url + "/").read().decode()
        self.assertIn("D1 · temat", page); self.assertIn("D2 · temat", page)
        self.assertLess(page.index("D2 · temat"), page.index("D1 · temat"))  # the newest short on top
        self.post(f"/s/{self.b}/note", {"t": 2.5, "text": "dla drugiego"})
        self.assertEqual(json.loads((self.d / "d1/review_notes_short.json").read_text() if (self.d / "d1/review_notes_short.json").exists() else '{"notes": []}')["notes"], [])
        self.assertEqual([n["text"] for n in json.loads((self.d / "d2/review_notes_short.json").read_text())["notes"]], ["dla drugiego"])
        self.assertEqual(urllib.request.urlopen(f"{self.url}/s/{self.a}/work").read().decode(), str((self.d / "d1").resolve()))
        with self.assertRaises(urllib.error.HTTPError): urllib.request.urlopen(self.url + "/s/00000000/notes")
        self.short("d1")  # a new dry run of d1 replaces its entry, no second one
        self.assertEqual(len(rp.hub_entries(self.hub)), 2)

    def test_the_send_button_marks_done_and_puts_each_note_in_the_inbox_once(self):
        self.post(f"/s/{self.a}/note", {"t": 1.0, "text": "napis na twarzy"})
        st = self.post(f"/s/{self.a}/done", {})
        self.assertTrue(st["done"]); self.assertEqual(st["sent"], 1)
        self.post(f"/s/{self.a}/note", {"t": 2.0, "text": "za mała ikona"})
        st = self.post(f"/s/{self.a}/done", {})
        self.assertEqual(st["sent"], 1)  # only the new note
        lines = [json.loads(x) for x in self.inbox.read_text().splitlines()]
        self.assertEqual([(x["short"], x["text"]) for x in lines], [("D1 · temat", "napis na twarzy"), ("D1 · temat", "za mała ikona")])
        self.assertEqual(len({x["id"] for x in lines}), 2)
        self.assertTrue(all(n.get("inbox") for n in st["notes"]))

    def test_the_same_note_on_a_new_cut_is_a_new_inbox_note(self):  # pg-review session data-1
        self.post(f"/s/{self.a}/note", {"t": 1.0, "text": "napis na twarzy"})
        self.post(f"/s/{self.a}/done", {})
        first = json.loads(self.inbox.read_text().splitlines()[0])["id"]
        (self.d / "d1/edl_short.json").write_text(json.dumps({**EDL, "recut": 1}))  # a new cut, Kamil writes the same note
        self.post(f"/s/{self.a}/note", {"t": 1.0, "text": "napis na twarzy"})
        self.post(f"/s/{self.a}/done", {})
        ids = [json.loads(x)["id"] for x in self.inbox.read_text().splitlines()]
        self.assertEqual(len(ids), 2); self.assertNotEqual(ids[1], first)

    def test_a_page_under_another_host_name_may_not_read_or_write(self):  # pg-review security-1: DNS rebinding
        port = self.srv.server_address[1]
        for path, data in ((f"/s/{self.a}/notes", None), (f"/s/{self.a}/done", b"{}")):
            req = urllib.request.Request(self.url + path, data=data, method="POST" if data else "GET",
                                         headers={"Host": f"evil.example:{port}", "Origin": f"http://evil.example:{port}"})
            with self.assertRaises(urllib.error.HTTPError) as e: urllib.request.urlopen(req)
            self.assertEqual(e.exception.code, 403)
        req = urllib.request.Request(f"{self.url}/s/{self.a}/done", data=b"{}", method="POST", headers={"Origin": "http://evil.example"})
        with self.assertRaises(urllib.error.HTTPError): urllib.request.urlopen(req)
        self.assertFalse(self.inbox.exists())
        req = urllib.request.Request(f"{self.url}/s/0000beef/done", data=b"{}", method="POST", headers={"Origin": "http://evil.example"})
        with self.assertRaises(urllib.error.HTTPError) as e: urllib.request.urlopen(req)
        self.assertEqual(e.exception.code, 403)  # refused before the short is looked up, not 404 (pg-review r2 security-1)
        req = urllib.request.Request(f"{self.url}/s/{self.a}/note", data=json.dumps({"t": 1, "text": "x"}).encode(), method="POST",
                                     headers={"Host": f"localhost:{port}", "Origin": f"http://localhost:{port}"})
        self.assertEqual(urllib.request.urlopen(req).status, 200)  # the page opened as localhost still works

    def test_a_failed_inbox_write_leaves_the_notes_unsent_for_the_next_press(self):  # pg-review code-1 / data-1
        self.post(f"/s/{self.a}/note", {"t": 1.0, "text": "napis na twarzy"})
        self.inbox.mkdir()  # a directory: the append fails
        with self.assertRaises(urllib.error.HTTPError) as e: self.post(f"/s/{self.a}/done", {})
        self.assertEqual(e.exception.code, 500)
        self.inbox.rmdir()
        st = self.post(f"/s/{self.a}/done", {})
        self.assertEqual(st["sent"], 1)
        self.assertEqual([json.loads(x)["text"] for x in self.inbox.read_text().splitlines()], ["napis na twarzy"])

    def test_the_hub_names_its_code_so_an_old_one_is_restarted(self):  # pg-review code-3
        got = json.loads(urllib.request.urlopen(self.url + "/hub").read())
        self.assertEqual(got["code"], rp.CODE); self.assertEqual(len(got["shorts"]), 2)
        sh = (ROOT / "run_short.sh").read_text()
        self.assertIn("systemctl --user stop vp-review-hub", sh)
        self.assertIn("systemctl --user is-active -q vp-review-hub", sh)  # a hung hub that does not answer is stopped too (ops-1)
        self.assertIn("--max-time", sh)

    def test_run_short_checks_on_the_second_pass_and_a_full_render_waits_for_the_inbox(self):  # pg-review code-2
        sh = (ROOT / "run_short.sh").read_text()
        at = [sh.index(f"step {k} ") for k in ("edl1", "gen2", "scene_check", "scene_map")]
        self.assertEqual(at, sorted(at))  # checks read the cards in film seconds, after the first cut exists
        self.assertIn('step readiness python3 "$P/readiness.py" --check\n', sh)  # every run, dry too, waits for the inbox (NOTES_LOG 126)

    def test_notes_typed_but_not_sent_reach_the_inbox_when_a_new_cut_puts_the_file_away(self):  # D1 2026-12-05: 5 notes lost
        d = self.d / "d1"
        self.post(f"/s/{self.a}/note", {"t": 2.0, "text": "tytuł na czarno do usunięcia"})
        self.assertFalse(self.inbox.exists())  # typed, the button not pressed
        (d / "edl_short.json").write_text(json.dumps({**EDL, "recut": 1}))  # a re-dry: another cut
        rv = rp.Review(d, "short", d / "preview_final.mp4", self.inbox)
        self.assertEqual(rv.state["notes"], [])
        sent = [json.loads(x) for x in self.inbox.read_text().splitlines()]
        self.assertEqual([n["text"] for n in sent], ["tytuł na czarno do usunięcia"])
        old = json.loads(next(d.glob("review_notes_short.*.json")).read_text())
        self.assertEqual(old["notes"][0]["inbox"], sent[0]["id"])  # the archived file says it went

    def test_a_broken_hub_list_is_kept_aside_not_overwritten(self):  # pg-review data-2
        self.hub.write_text("{not json")
        self.short("d3")
        self.assertEqual([e["label"] for e in rp.hub_entries(self.hub)], ["D3 · temat"])
        self.assertTrue(list(self.d.glob("hub.json.broken-*")))

    def test_the_pages_in_a_browser_old_link_note_git_and_no_stretched_film(self):
        if shutil.which("node") is None or not Path("/usr/bin/google-chrome").exists(): self.skipTest("no node or chrome")
        r = subprocess.run(["node", str(ROOT / "tests" / "review_hub_ui.mjs"), self.url, self.a, self.b], capture_output=True, text=True, timeout=90, check=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        got = json.loads(r.stdout.strip().splitlines()[-1])
        self.assertEqual(got["listVideos"], 0)
        self.assertLessEqual(got["videoH"], got["winH"] * 0.6)  # Kamil: "zmniejsz rozciągnięcie"
        self.assertEqual(got["second"], ["w drugim"]); self.assertEqual(got["first"], [])
        self.assertIn("wysłane", got["sent"])
        self.assertIn("NIE ZAPISANE", got["lost"]); self.assertEqual(got["afterLost"], "Git, renderuj w pełnej jakości")
        self.assertEqual(got["gitOn"], "Git zapisany, cofnij"); self.assertTrue(got["gitDone"])
        self.assertFalse(got["undone"])
        self.assertIn("uwagi do poprawy: 1", got["refused"])
        self.assertEqual(got["errors"], [])
        self.assertEqual(got["rates"], [1.25, 1.5, 1.25, True])
        self.assertEqual(got["volumes"], [0.9, 0.9, 1, 0, 0])  # down, remembered, never over 100 %, silence remembered
        self.assertEqual(got["jump"], 0)  # moved to 0.1 first, the click on the note (left at 0 s) takes it back
        self.assertEqual([json.loads(x)["text"] for x in self.inbox.read_text().splitlines()], ["w drugim"])

if __name__ == "__main__":
    unittest.main()
