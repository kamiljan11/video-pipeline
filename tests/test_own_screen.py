"""His own tool on screen is the real tool, recorded and clicked through (own_screen.py, NOTES_LOG 210).

  python3 -m unittest tests.test_own_screen
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import ClassVar
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import own_screen as O  # after the path insert: the scripts are not a package
import scene_map
import source_window as S

# the koszt AI long (Kamil 2026-12-14): the calculator he made was drawn as a paper form, his workshop app as 70 tiles
SAID_CALC = "Ten sam rachunek zrobisz za swojej firmy w darmowym kalkulatorze, który przygotowałem, link znajdziesz w opisie"
SAID_BTN = "Jest też w tym kalkulatorze taki przycisk z danymi testowymi"
SAID_APP = "No i taki przykład, moją aplikację dla warsztatów samochodowych Budowałem z założeniem"
SAID_APP2 = "aplikację warsztatową to budowałem około 6 miesięcy. Są tam około 70 ekranów."
DEMO = {"allow": ["file:/tmp/tool"], "address": "link w opisie filmu",
        "steps": [{"goto": "file:///tmp/tool/index.html"}, {"click": "#fee", "word": 12}, {"type": "500"},
                  {"highlight": {"selector": "#hint"}, "word": 20}]}
ITEM = {"id": "kalk", "word": 10, "end_word": 40, "label": "Kalkulator", "demo": DEMO}


class CueTest(unittest.TestCase):
    def test_his_own_tool_and_not_every_tool(self):
        for s in (SAID_CALC, SAID_BTN, SAID_APP, SAID_APP2, "narzędzie, które sam zbudowałem", "to jest moje narzędzie do faktur"):
            self.assertIsNotNone(O.OWN_CUES.search(s), s)
        for s in ("Dlatego nie warto opierać całej firmy na jednym narzędziu", "nikt nie wie co jest pod spodem tej aplikacji",
                  "razem z nauką samego narzędzia", "różne narzędzia się da przygotować", "po 5 minutach ma aplikację czy grę"):
            self.assertIsNone(O.OWN_CUES.search(s), s)


DEMOS = {"kalk": (2821, 2858)}


class ThoughtTest(unittest.TestCase):

    def test_the_drawn_calculator_fails_and_the_recorded_one_passes(self):
        b = {"w": [2782, 2797], "card": None, "pieces": []}
        self.assertIn("he speaks of his own tool ('przygotowałem')", O.thought_problem("thought 169", b, {}, SAID_CALC, DEMOS) or "")
        self.assertIsNone(O.thought_problem("t", {**b, "screen": "kalk"}, {}, SAID_CALC, DEMOS))
        self.assertIn("neither a demo source window", O.thought_problem("t", {**b, "screen": "nope"}, {}, SAID_CALC, DEMOS) or "")
        self.assertIn("far from this thought", O.thought_problem("t", {**b, "w": [100, 120], "screen": "kalk"}, {}, SAID_CALC, DEMOS) or "")

    def test_nothing_to_record_needs_its_reason(self):
        b = {"w": [1, 9], "card": "c", "pieces": [], "screen": None}
        self.assertIn("needs \"screen_why\"", O.thought_problem("t", b, {}, SAID_APP, {}) or "")
        self.assertIsNone(O.thought_problem("t", {**b, "screen_why": "the app is shown two sentences later, here only its hours"}, {}, SAID_APP, {}))
        self.assertIsNone(O.thought_problem("t", {"w": [1, 9], "card": "c", "pieces": []}, {}, "kupiłem nowe narzędzie", {}))

    def test_real_screenshots_on_a_card(self):
        els = {"telefon": {"k": "phone", "shots": ["shots/dzis.png"]}, "kafle": {"k": "grid", "n": 70}}
        b = {"w": [1786, 1797], "card": "ch6_ekrany", "pieces": ["telefon"], "screen": "telefon"}
        self.assertIsNone(O.thought_problem("t", b, els, SAID_APP2, {}))
        self.assertIsNotNone(O.thought_problem("t", {**b, "pieces": ["kafle"], "screen": "kafle"}, els, SAID_APP2, {}))

    def test_the_film_check_calls_it(self):
        words = SAID_BTN.split()
        smap = {"thoughts": [{"w": [0, len(words) - 1], "shape": None, "idea": "face only", "card": None, "pieces": []}]}
        plan = {"gfx": [], "source_windows": [{**ITEM, "word": 0, "end_word": 5}]}
        bad, _ = scene_map.problems(smap, [], plan, [k * 0.4 for k in range(len(words))], [" " + w for w in words], None, {})
        self.assertEqual(len([x for x in bad if "his own tool" in x]), 1, bad)
        smap["thoughts"][0]["screen"] = "kalk"
        bad, _ = scene_map.problems(smap, [], plan, [k * 0.4 for k in range(len(words))], [" " + w for w in words], None, {})
        self.assertEqual([x for x in bad if "own tool" in x or "screen" in x], [])


class PlanTest(unittest.TestCase):
    def test_a_demo_entry(self):
        self.assertIsNone(S.check_item(ITEM, 100))
        for bad, why in (({**ITEM, "url": "https://x.pl"}, "no url"), ({**ITEM, "demo": {**DEMO, "allow": []}}, "demo.allow"),
                         ({**ITEM, "demo": {**DEMO, "steps": [{"click": "#a"}]}}, "step 1: goto"),
                         ({**ITEM, "demo": {**DEMO, "steps": [{"goto": "x"}, {"click": "#a", "word": 99}]}}, "between word and end_word"),
                         ({**ITEM, "demo": {**DEMO, "steps": [{"goto": "x"}, {"click": "#a", "word": 30}, {"click": "#b", "word": 20}]}}, "before the word"),
                         ({**ITEM, "demo": {**DEMO, "steps": [{"goto": "x"}, {"shell": "x"}]}}, "one of goto")):
            self.assertIn(why, S.check_item(bad, 100) or "", why)

    def test_placed_on_the_film_clock_and_in_the_edl(self):
        words = [(k * 0.5, k * 0.5 + 0.4) for k in range(100)]
        out, skipped = S.place([ITEM], words, [{"in": 0.0, "out": 60.0}], [], "/w", lambda t: t + 100.0, 200.0)
        self.assertEqual(skipped, [])
        e = out[0]
        self.assertNotIn("url", e)
        self.assertEqual([s.get("t") for s in e["demo"]["steps"]], [None, 1.0, None, 5.0])
        self.assertEqual(S.edl_problems(out), [])
        self.assertEqual(len(S.edl_problems([{**e, "demo": {**e["demo"], "steps": []}}])), 1)
        j = S.job(e, S.layout())
        self.assertEqual((j["frame"]["tag"], j["frame"]["address"]), (O.TAG, "link w opisie filmu"))
        self.assertNotEqual(S.job_key(j), S.job_key({**j, "content": "other"}))


class FitTest(unittest.TestCase):
    def test_waits_put_the_steps_on_their_words(self):
        waits, bad = O.fit({1: 3.0, 3: 8.0}, {0: 0.0, 1: 1.2, 2: 1.6, 3: 4.0})
        self.assertEqual((waits, bad), ({1: 1.8, 3: 2.2}, []))
        waits, bad = O.fit({1: 1.0, 3: 2.0}, {1: 1.2, 3: 4.0})
        self.assertIn("step 4 lands 2.0 s after its word", bad[0])
        self.assertEqual(O.off_word({1: 3.0}, {1: 3.2}), [])
        self.assertEqual(len(O.off_word({1: 3.0, 2: 5.0}, {1: 3.6})), 2)

    def test_the_script_and_its_step_numbers(self):
        sc = O.script("kalk", {**DEMO, "steps": [{"goto": "u"}, {"click": "#a", "t": 3.0}, {"type": "5"}]}, {"width": 1694, "height": 1188}, {1: 1.8})
        self.assertEqual([next(iter(s)) for s in sc["steps"]], ["goto", "wait", "click", "type"])
        self.assertEqual((sc["video"]["width"], sc["video"]["height"]), (942, 660))
        tl = {"events": [{"t": 0, "step": 1}, {"t": 3.02, "step": 3}, {"t": 3.4, "step": 4}]}
        self.assertEqual(O.step_times(tl, sc, 3), {0: 0.0, 1: 3.02, 2: 3.4})


class FrameTest(unittest.TestCase):
    """Kamil 2026-12-14: "upewnij sie ze dobrze nagrywasz i ze ci nie ucina polowy ekranu przez potencjalnie bledne wyswietlanie" """

    def test_a_page_wider_than_the_view_is_named(self):
        self.assertIsNone(O.fit_verdict({"width": 942, "scrollWidth": 942, "cut": []}, 942))
        # the calculator at phone width before its fix: 405 px of page in a 390 px view
        self.assertIn("405 px wide in a 390 px view", O.fit_verdict({"width": 390, "scrollWidth": 405, "cut": ["section reaches 405 px"]}, 390) or "")
        self.assertIn("cuts: div#card reaches 505 px", O.fit_verdict({"width": 448, "scrollWidth": 448, "cut": ["div#card reaches 505 px"]}, 448) or "")

    def test_a_take_of_another_shape_is_not_cropped_in_silence(self):
        view = {"video": {"width": 1694, "height": 1188}}
        self.assertIsNone(O.shape_problem({"video": {"width": 1884, "height": 1320}}, view))  # rounding only
        self.assertIn("would cut the page", O.shape_problem({"video": {"width": 3840, "height": 2160}}, view) or "")

    @unittest.skipUnless(Path("/usr/bin/google-chrome").is_file() or __import__("os").environ.get("VP_CHROME"), "no browser")
    def test_the_real_page_is_measured(self):
        with tempfile.TemporaryDirectory() as d:
            page = Path(d) / "index.html"
            page.write_text("<!doctype html><meta name=viewport content='width=device-width'><body style='margin:0'><div id=wide style='width:700px;height:50px;background:red'>x</div>")
            demo = {"allow": [f"file:{d}"], "steps": [{"goto": f"file://{page}"}]}
            self.assertIn("700 px wide in a 400 px view", O.fit_problem(demo, {"video": {"width": 400, "height": 600}}) or "")
            self.assertIsNone(O.fit_problem(demo, {"video": {"width": 800, "height": 600}}))
            self.assertIn("could not be opened", O.fit_problem({"allow": ["file:/nope"], "steps": [{"goto": "file:///nope/x.html"}]}, {"video": {"width": 400, "height": 600}}) or "")


class RefitTest(unittest.TestCase):
    """a take is never exactly as fast as the one before: 2026-12-24, three recordings of one page landed 0.2 to 0.75 s before their words"""

    TARGETS: ClassVar = {1: 2.5, 3: 5.0}

    def land(self, waits, speed):
        """where the steps land when everything but the waits takes `speed` times as long"""
        first = 1.8 * speed + waits.get(1, 0.0)
        return {1: first, 3: first + 1.6 * speed + waits.get(3, 0.0)}

    def test_a_faster_second_take_is_corrected(self):
        waits, _ = O.fit(self.TARGETS, self.land({}, 1.0))
        got = self.land(waits, 0.7)
        self.assertTrue(O.off_word(self.TARGETS, got))
        waits = O.refit(self.TARGETS, got, waits)
        for speed in (0.7, 0.68, 0.75):                    # aimed at the middle, so a little faster or slower is still on the word
            self.assertEqual(O.off_word(self.TARGETS, self.land(waits, speed)), [])

    def test_the_takes_go_on_until_the_steps_are_on_their_words_and_then_stop(self):
        for speeds, takes, good in (([1.0, 0.7, 0.7], 3, True), ([1.0, 1.0], 2, True), ([1.0, 0.4] * 9, 1 + O.TAKES, False)):
            made = []

            def take(sc, work, speeds=speeds, made=made):
                waits = {n: 0.0 for n in self.TARGETS}
                step = -1
                for s in sc["steps"]:
                    if "wait" in s: waits[step + 1] = s["wait"]
                    else: step += 1
                made.append(waits)
                return {"land": self.land(waits, speeds[len(made) - 1]), "video": {"duration": 9.0, "file": "x"}, "dir": "/nowhere"}, None
            entry = {"id": "t", "dur": 7.0, "file": "/nowhere/t.webm",
                     "demo": {"allow": ["file:/tmp"], "steps": [{"goto": "file:///tmp/x"}, {"click": "#a", "t": 2.5}, {"type": "5"}, {"click": "#b", "t": 5.0}]}}
            view = {"video": {"width": 640, "height": 360}, "css": {"width": 640, "height": 360}}
            with mock.patch.object(O, "TOOL", Path(__file__)), mock.patch.object(O, "fit_problem", return_value=None), mock.patch.object(O, "shape_problem", return_value=None), \
                    mock.patch.object(O, "script", side_effect=lambda name, demo, view, waits: {"steps": [x for n, st in enumerate(demo["steps"])
                                                                                                              for x in (([{"wait": waits[n]}] if waits.get(n) else []) + [st])]}), \
                    mock.patch.object(O, "take", side_effect=take), mock.patch.object(O, "step_times", side_effect=lambda tl, sc, n: tl["land"]), \
                    mock.patch.object(O.subprocess, "run", return_value=mock.Mock(returncode=1, stderr="stop here")):
                why = O.record(entry, view, "k")
            with self.subTest(speeds[:3]):
                self.assertEqual((len(made), "stop here" in (why or "")), (takes, good), why)


@unittest.skipUnless(O.TOOL.is_file(), "screen-demo is not installed")
class TakeTest(unittest.TestCase):
    def test_a_real_page_is_recorded_with_the_click_on_its_word(self):
        with tempfile.TemporaryDirectory() as d:
            tool = Path(d) / "tool"; tool.mkdir()
            (tool / "index.html").write_text("<!doctype html><meta charset=utf-8><title>t</title><body style='font:20px sans-serif'>"
                                             "<input id=a><p id=h>podpowiedź</p><button id=b onclick=\"document.body.style.background='#9f9'\">Policz</button>")
            demo = {"allow": [f"file:{tool}"], "address": "moje narzędzie",
                    "steps": [{"goto": f"file://{tool}/index.html"}, {"click": "#a", "t": 2.5}, {"type": "50"}, {"click": "#b", "t": 5.0}]}
            entry = {"id": "t1", "label": "Test", "at": 10.0, "dur": 7.0, "marks": [], "demo": demo, "file": str(Path(d) / "sources" / "t1.webm")}
            Path(entry["file"]).parent.mkdir()
            geom = S.layout(1280, 720, 300)
            j = S.job(entry, geom)
            self.assertIsNone(O.record(entry, j["view"], S.job_key(j)))
            meta = json.loads(Path(entry["file"]).with_suffix(".json").read_text())
            self.assertAlmostEqual(meta["steps"]["2"], 2.5, delta=O.LATE_S)
            self.assertAlmostEqual(meta["steps"]["4"], 5.0, delta=O.LATE_S)
            r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=width,height", "-of", "json", entry["file"]],
                               capture_output=True, text=True, check=True)
            info = json.loads(r.stdout)
            self.assertEqual((info["streams"][0]["width"], info["streams"][0]["height"]), (j["view"]["video"]["width"], j["view"]["video"]["height"]))
            self.assertGreaterEqual(float(info["format"]["duration"]), 7.0)  # the last frame is held to the window's end
            # a walk longer than its window is refused by name
            self.assertIn("the window is 3.0 s", O.record({**entry, "dur": 3.0}, j["view"], "k") or "")


def item_why(it: dict) -> str:
    return O.item_problem(it) or ""


def fit_why(demo: dict, sc: dict) -> str:
    return O.fit_problem(demo, sc) or ""


class AllowTest(unittest.TestCase):
    """pg-review 2026-12-14: the fit check opens the page before screen-demo's own allow-list and profile rule"""

    def item(self, **demo):
        return {"word": 1, "end_word": 9, "demo": {"allow": ["file:/tmp/tool"], "steps": [{"goto": "file:///tmp/tool/index.html"}], **demo}}

    def test_a_page_outside_allow_is_refused_in_the_plan_and_before_the_browser(self):
        self.assertIsNone(O.item_problem(self.item()))
        bad = self.item(steps=[{"goto": "http://127.0.0.1:8222/"}])
        self.assertIn("outside demo.allow", item_why(bad))
        self.assertIn("not opened", fit_why(bad["demo"], {"video": {"width": 390, "height": 844}}))
        self.assertIn("outside demo.allow", item_why(self.item(steps=[{"goto": "file:///tmp/tool/../secret.html"}])))
        self.assertIn("outside demo.allow", item_why(self.item(steps=[{"goto": {"url": "https://evil.example/"}}])))

    def test_a_host_and_its_subdomain_are_allowed_a_lookalike_is_not(self):
        self.assertTrue(O.allowed("https://app.example.com/x", ["example.com"]))
        self.assertFalse(O.allowed("https://notexample.com/", ["example.com"]))
        self.assertFalse(O.allowed("javascript:alert(1)", ["example.com"]))

    def test_a_profile_is_a_name_never_a_path(self):
        self.assertIsNone(O.item_problem(self.item(profile="warsztat")))
        for p in ("/home/x/.config/BraveSoftware/Brave-Browser", "../x", "A b"):
            self.assertIn("demo.profile", item_why(self.item(profile=p)), p)
            self.assertIn("not opened", fit_why(self.item(profile=p)["demo"], {"video": {"width": 390, "height": 844}}))

    def test_a_page_that_hangs_or_answers_nothing_is_a_named_problem(self):
        import subprocess
        from unittest import mock
        sc = {"video": {"width": 390, "height": 844}}
        with mock.patch.object(O.subprocess, "run", side_effect=subprocess.TimeoutExpired("node", 90)):
            self.assertIn("did not load", fit_why(self.item()["demo"], sc))
        with mock.patch.object(O.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "", "")):
            self.assertIn("no JSON", fit_why(self.item()["demo"], sc))

    def test_an_encoded_climb_out_of_the_folder_is_refused(self):
        # pg-review round 2: Chrome reads %2e%2e as '..', so the address is decoded before it is compared
        for u in ("file:///tmp/tool/%2e%2e/%2e%2e/home/x/.ssh/a.html", "file:///tmp/tool/%252e%252e/a.html", "file://host/tmp/tool/a.html"):
            self.assertFalse(O.allowed(u, ["file:/tmp/tool"]), u)
            self.assertIn("outside demo.allow", item_why(self.item(steps=[{"goto": u}])))
        self.assertTrue(O.allowed("file:///tmp/tool/a%20b/index.html", ["file:/tmp/tool"]))

    def test_an_allow_entry_is_a_folder_or_a_full_host(self):
        for a in ("file:/", "com", "file:tmp/x", "file:/tmp/../etc", "a b.com"):
            self.assertFalse(O.allow_entry_ok(a), a)
            self.assertIn("demo.allow", item_why(self.item(allow=[a])))
        for a in ("file:/tmp/tool", "localhost", "app.example.com"):
            self.assertTrue(O.allow_entry_ok(a), a)

    def test_the_clip_key_follows_every_input_of_a_take(self):
        # pg-review rounds 1-3: one key, one test per class of change (css, js, picture, page, address, rev, recorder)
        with tempfile.TemporaryDirectory() as d:
            tool = Path(d) / "a b"; (tool / "img").mkdir(parents=True)
            files = {"index.html": "<link rel=stylesheet href=s.css>", "s.css": "body{margin:0}", "app.js": "let a = 1", "img/x.svg": "<svg/>"}
            for n, t in files.items():
                (tool / n).write_text(t)
            demo = {"steps": [{"goto": f"file://{d}/a%20b/index.html"}]}
            k = O.content_key(demo)
            self.assertEqual(k, O.content_key(demo))  # the same inputs, the same key
            self.assertNotEqual(k, O.content_key({"steps": []}))  # the encoded path is read, not skipped
            for n in files:
                with self.subTest(changed=n):
                    old = (tool / n).read_text(); (tool / n).write_text(old + " ")
                    self.assertNotEqual(k, O.content_key(demo))
                    (tool / n).write_text(old)
            self.assertEqual(k, O.content_key(demo))
            (tool / "new.js").write_text("x"); self.assertNotEqual(k, O.content_key(demo)); (tool / "new.js").unlink()
            big = tool / "big.bin"; big.write_bytes(b"a" * 3_000_000); kb = O.content_key(demo)
            big.write_bytes(b"a" * 2_999_999 + b"b")  # a big file is read whole too, not keyed by its date
            self.assertNotEqual(kb, O.content_key(demo))

    def test_a_served_tool_is_keyed_by_its_address_and_rev(self):
        a = {"steps": [{"goto": "https://app.example.com/tablica"}], "rev": "2026-12-14"}
        self.assertNotEqual(O.content_key(a), O.content_key({**a, "steps": [{"goto": "https://app.example.com/kalendarz"}]}))
        self.assertNotEqual(O.content_key(a), O.content_key({**a, "rev": "2026-12-15"}))
        served = {"word": 1, "end_word": 9, "demo": {"allow": ["app.example.com"], "steps": [{"goto": "https://app.example.com/"}]}}
        self.assertIn("demo.rev", item_why(served))  # its content cannot be read: the plan must name its version
        served["demo"]["rev"] = "2026-12-14"
        self.assertIsNone(O.item_problem(served))
        self.assertEqual(O.placed(served, lambda w: None, 0.0)["rev"], "2026-12-14")  # and it reaches the job key

    def test_the_recorder_is_in_the_key(self):
        from unittest import mock
        demo = {"steps": [{"goto": "https://app.example.com/"}], "rev": "1"}
        k = O.content_key(demo)
        with mock.patch.object(O, "recorder_key", return_value="another-recorder"):
            self.assertNotEqual(k, O.content_key(demo))
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); (root / "bin").mkdir(); (root / "src").mkdir()
            (root / "package.json").write_text('{"version": "0.1.0"}'); (root / "bin" / "screen-demo.mjs").write_text("a"); (root / "src" / "run.mjs").write_text("b")
            with mock.patch.object(O, "TOOL", root / "bin" / "screen-demo.mjs"):
                r = O.recorder_key()
                (root / "package.json").write_text('{"version": "0.2.0"}'); r2 = O.recorder_key()
                (root / "src" / "run.mjs").write_text("c"); r3 = O.recorder_key()
            self.assertEqual(len({r, r2, r3}), 3)

    def test_a_folder_too_big_to_key_is_an_error_not_a_cut_off(self):
        from unittest import mock
        with tempfile.TemporaryDirectory() as d:
            for n in range(4):
                (Path(d) / f"{n}.html").write_text("x")
            with mock.patch.object(O, "KEY_FILES_MAX", 3), self.assertRaises(O.KeyError_) as e:
                O.content_key({"steps": [{"goto": f"file://{d}/0.html"}]})
            self.assertIn("holds over 3 files", str(e.exception))

    def test_an_address_two_parsers_read_differently_is_refused(self):
        # pg-review round 3: 'https://evil\\@good/' is host good for Python and host evil for Chrome
        for u in ("https://evil.example\\@kalk.example.com/", "https://user@kalk.example.com/", "https://kalk.example.com\\x/",
                  "https://kalk.example.com/a b", "https://kalk.example.com/\tx", "HTTPS://kalk.example.com/", "https:///kalk.example.com/"):
            self.assertFalse(O.allowed(u, ["kalk.example.com"]), u)
        self.assertTrue(O.allowed("https://kalk.example.com:8443/a/b?x=1#demo", ["kalk.example.com"]))

    def test_a_tool_folder_is_never_the_home_folder(self):
        for a in (f"file:{Path.home()}", f"file:{Path.home().parent}", "file:/"):
            self.assertFalse(O.allow_entry_ok(a), a)
        self.assertTrue(O.allow_entry_ok(f"file:{Path.home()}/tool"))

    @unittest.skipUnless(shutil.which("node") and Path("/usr/bin/google-chrome").is_file(), "node and Chrome are not installed")
    def test_the_browser_side_holds_the_allow_list_with_its_own_parser(self):
        fit = str(O.FIT)
        r = subprocess.run(["node", fit, "https://evil.example\\@kalk.example.com/", "400", "600", "--allow", '["kalk.example.com"]'],
                           capture_output=True, text=True, check=False, timeout=60)
        self.assertEqual(r.returncode, 2); self.assertIn("outside the allow-list", r.stderr)
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "index.html").write_text("<meta http-equiv=refresh content='0;url=file:///etc/hostname'>x")
            r = subprocess.run(["node", fit, f"file://{d}/index.html", "400", "600", "--allow", json.dumps([f"file:{d}"])],
                               capture_output=True, text=True, check=False, timeout=60)
            # a redirect off the list is refused by name, never measured as the tool (round 4: the old assert could not fail)
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr); self.assertIn("left the allow-list", r.stderr)
            (Path(d) / "ok.html").write_text("<p>ok</p>")
            r = subprocess.run(["node", fit, f"file://{d}/ok.html", "400", "600", "--allow", json.dumps([f"file:{d}"])],
                               capture_output=True, text=True, check=False, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr); self.assertIn('"cut"', r.stdout)  # and a page that stays is measured

    @unittest.skipUnless(shutil.which("node") and Path("/usr/bin/google-chrome").is_file(), "node and Chrome are not installed")
    def test_an_http_redirect_off_the_list_is_refused(self):
        # pg-review round 4: a 302 from an allowed host to another one was measured as the tool (exit 0)
        import http.server
        import threading

        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                asked.append(f"{self.headers['Host'].split(':')[0]}{self.path}")
                if self.path in ("/hop", "/hop2"):  # two hops inside the list, then the page
                    self.send_response(302); self.send_header("Location", "/hop2" if self.path == "/hop" else "/ok"); self.end_headers()
                elif self.path == "/r":
                    self.send_response(302); self.send_header("Location", f"http://127.0.0.1:{port[0]}/off"); self.end_headers()
                else:
                    off = f"http://127.0.0.1:{port[0]}/off"
                    page = {"/frame": f"<p>tool</p><iframe src='{off}'></iframe><iframe src='data:text/html,x'></iframe>", "/window": f"<script>window.open('{off}')</script>"}
                    self.send_response(200); self.send_header("Content-Type", "text/html"); self.end_headers(); self.wfile.write(page.get(self.path, "<p>page</p>").encode())

            def log_message(self, format, *args):
                pass

        port: list[int] = []
        asked: list[str] = []
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); port.append(srv.server_port)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            run = lambda path: subprocess.run(["node", str(O.FIT), f"http://localhost:{port[0]}{path}", "400", "600", "--allow", '["localhost"]'],
                                              capture_output=True, text=True, check=False, timeout=60)
            r = run("/r")
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr); self.assertIn("left the allow-list", r.stderr)
            self.assertNotIn("127.0.0.1/off", asked)  # refused before it is asked, not after
            self.assertEqual(run("/ok").returncode, 0)  # the same host without the hop is measured
            for _ in range(3):  # and so is one that only moves inside the list, every time (an aborted hop raced the next one)
                r = run("/hop"); self.assertEqual(r.returncode, 0, r.stderr)
            r = run("/frame"); self.assertEqual(r.returncode, 0, r.stderr)  # an embed from elsewhere stays empty, the tool is measured
            r = run("/window"); self.assertEqual(r.returncode, 2, r.stdout); self.assertIn("left the allow-list", r.stderr)
            self.assertNotIn("127.0.0.1/off", asked)  # neither of them was asked
        finally:
            srv.shutdown()

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_the_browser_side_drops_an_allow_entry_that_allows_everything(self):
        js = ("import('" + str(O.FIT) + "').then(m => console.log(JSON.stringify(["
              "m.urlAllowed('file:///etc/hostname', ['file:/']), m.urlAllowed('https://evil.com/', ['com']),"
              "m.urlAllowed('https://kalk.example.com/', ['example.com']), m.urlAllowed('file:///srv/tool/index.html', ['file:/srv/tool'])])))")
        r = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=False, timeout=60)
        self.assertEqual(json.loads(r.stdout), [False, False, True, True], r.stderr)


if __name__ == "__main__":
    unittest.main()
