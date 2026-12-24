"""source_window.py (Kamil 2026-12-11): a cited page in a window beside the PiP circle, never a small snippet. Geometry,
plan checks, placement on the cut, the EDL guard, the ffmpeg graph (run for real on a synthetic clip) and the clip cache."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import edl_guard
import source_window as sw
import timeline

# words: (start, end, text); one word a second from 0 s
WORDS = [(float(i), float(i) + 0.8, f" w{i}") for i in range(60)]
SEGS = [{"in": 0.0, "out": 20.0}, {"in": 25.0, "out": 60.0}]  # 20-25 s cut out
TOTAL = timeline.total(SEGS, False)


def src2out(t):
    return timeline.src2out(t, SEGS, False)


def item(**kw):
    base = {"id": "cennik", "url": "https://claude.com/pricing", "word": 2, "end_word": 12, "label": "Cennik Claude",
            "marks": [{"text": "$20 if billed monthly", "word": 6}]}
    return {**base, **kw}


class LayoutTest(unittest.TestCase):
    def test_window_clear_of_the_pip_circle_and_inside_the_frame(self):
        g = sw.layout()
        w, c, p = g["win"], g["content"], g["pip"]
        self.assertLess(w["x"] + w["w"], p["x"] - p["pad"])  # never under the circle's frame
        self.assertGreaterEqual(w["x"], 0); self.assertLessEqual(w["y"] + w["h"], g["H"])
        self.assertTrue(w["x"] <= c["x"] and c["x"] + c["w"] <= w["x"] + w["w"])
        self.assertTrue(w["y"] <= c["y"] and c["y"] + c["h"] <= w["y"] + w["h"])
        self.assertEqual((c["w"] % 2, c["h"] % 2), (0, 0))  # yuv420p needs even sizes
        self.assertLess(g["side"]["x"] + g["side"]["w"], g["W"])

    def test_scales_with_the_frame_and_refuses_vertical(self):
        g = sw.layout(1920, 1080, 450)
        self.assertLess(g["win"]["x"] + g["win"]["w"], g["pip"]["x"] - g["pip"]["pad"])
        with self.assertRaises(ValueError):
            sw.layout(1080, 1920)

    def test_viewport_records_the_content_box_pixel_for_pixel(self):
        v = sw.viewport(sw.layout())
        c = sw.layout()["content"]
        self.assertEqual((v["width"], v["height"]), (c["w"], c["h"]))
        self.assertEqual(v["video"], {"width": c["w"], "height": c["h"]})
        self.assertGreater(v["zoom"], 1)


class CheckItemTest(unittest.TestCase):
    def test_good_entry(self):
        self.assertIsNone(sw.check_item(item(), 60))
        self.assertIsNone(sw.check_item(item(label="Cennik: Pro i Max"), 60))  # drawn escaped in HTML, ':' is fine

    def test_bad_entries_are_named(self):
        cases = [
            (item(url="http://claude.com"), "url"),
            (item(url="https://x.com/a'b"), "url"),
            (item(id="Cennik!"), "id"),
            (item(word=70), "word"),
            (item(end_word=1), "end_word before"),
            (item(label="a\nb"), "label"),
            (item(label="x" * 41), "label"),
            (item(url="https://user:pw@claude.com/pricing"), "url"),
            (item(marks=[{"text": "x", "word": 40}]), "between"),
            (item(marks=[{"text": "", "word": 6}]), "page text"),
            (item(marks=[{"text": "a", "word": 6}] * 5), "at most"),
            ("x", "not an object"),
        ]
        for it, why in cases:
            with self.subTest(why=why):
                self.assertIn(why, sw.check_item(it, 60) or "")


class PlaceTest(unittest.TestCase):
    def place(self, items, overlays=()):
        return sw.place(items, WORDS, SEGS, list(overlays), "/w", src2out, TOTAL)

    def test_on_the_cut_in_output_seconds_with_marks_relative(self):
        out, skipped = self.place([item(word=30, end_word=40, marks=[{"text": "a", "word": 33}])])
        self.assertEqual(skipped, [])
        e = out[0]
        self.assertAlmostEqual(e["at"], 25.0)  # source 30 s, 5 s cut before it
        self.assertAlmostEqual(e["dur"], 40.8 - 30 + 0.4, places=3)
        self.assertAlmostEqual(e["marks"][0]["t"], 3.0)
        self.assertEqual(e["file"], "/w/sources/cennik.webm")
        self.assertEqual(e["label"], "Cennik Claude")

    def test_label_defaults_to_the_host(self):
        out, _ = self.place([item(label="")])
        self.assertEqual(out[0]["label"], "claude.com")

    def test_skips_are_named(self):
        cases = [
            ([item(word=21, end_word=30, marks=[])], "cut"),
            ([item(word=2, end_word=3, marks=[])], "allowed"),
        ]
        for items, why in cases:
            with self.subTest(why=why):
                out, skipped = self.place(items)
                self.assertEqual(out, []); self.assertIn(why, skipped[0]["reason"])
        old = sw.DUR
        try:  # longer than the most a window may stay
            sw.DUR = (3.0, 30.0)
            out, skipped = self.place([item(word=0, end_word=59, marks=[])])
            self.assertEqual(out, []); self.assertIn("allowed", skipped[0]["reason"])
        finally:
            sw.DUR = old

    def test_never_under_a_card_or_another_window(self):
        _, skipped = self.place([item()], overlays=[{"at": 5.0, "dur": 2.0}])
        self.assertIn("card", skipped[0]["reason"])
        out, skipped = self.place([item(), item(id="b", word=10, end_word=19, marks=[])])
        self.assertEqual([e["id"] for e in out], ["cennik"]); self.assertIn("overlaps", skipped[0]["reason"])

    def test_not_a_list(self):
        self.assertEqual(self.place({"a": 1})[0], [])


class GuardTest(unittest.TestCase):
    def entry(self, **kw):
        return {"id": "cennik", "url": "https://claude.com/pricing", "label": "Cennik", "at": 3.0, "dur": 10.0,
                "file": "/w/sources/cennik.webm", "marks": [{"text": "$20", "t": 2.0}], **kw}

    def test_good_entry_passes_and_bad_ones_are_refused(self):
        self.assertEqual(sw.edl_problems([self.entry()]), [])
        for bad in (self.entry(file="rel.webm"), self.entry(file="/w/x.mp4"), self.entry(url="file:///etc/passwd"),
                    self.entry(dur=200), self.entry(at="1"), self.entry(marks=[{"text": 1, "t": 0}]),
                    self.entry(file="/w/other/cennik.webm"), self.entry(file="/w/sources/other.webm"),
                    self.entry(file="/w/x/../sources/cennik.webm"), self.entry(marks=[{"text": "", "t": 1.0}]),
                    self.entry(marks=[{"text": "x" * 121, "t": 1.0}]), self.entry(marks=[{"text": "$20", "t": 11.0}])):
            self.assertEqual(len(sw.edl_problems([bad])), 1, bad)
        self.assertEqual(sw.edl_problems("x"), ["srcwin: a list"])

    def test_edl_guard_uses_it(self):
        edl = {"sources": {"A": "/w/rec.mp4"}, "segments": [], "overlays": [], "srcwin": [self.entry(file="x")]}
        self.assertTrue(any(p.startswith("srcwin") for p in edl_guard.problems(edl)))

    def test_edl_guard_refuses_windows_without_head_track(self):
        edl = {"sources": {"A": "/w/rec.mp4"}, "segments": [], "overlays": [], "srcwin": [self.entry()]}
        self.assertIn("head_track", " ".join(edl_guard.problems(edl)))
        edl["head_track"] = True
        self.assertNotIn("head_track", " ".join(p for p in edl_guard.problems(edl) if p.startswith("srcwin")))


class GraphTest(unittest.TestCase):
    def test_inputs_and_filters_count_on_each_other(self):
        es = [{"id": "a", "at": 2.0, "dur": 5.0, "ss": 1.5, "file": "/w/sources/a.webm"},
              {"id": "b", "at": 9.0, "dur": 4.0, "ss": 0.5, "file": "/w/sources/b.webm"}]
        args = sw.inputs(es)
        self.assertEqual(args.count("-i"), 4)
        self.assertEqual(args[args.index("-i") + 1], "/w/sources/a.frame.png")
        self.assertEqual(args[:9], ["-loop", "1", "-framerate", "30", "-itsoffset", "2.000", "-t", "5.000", "-i"])  # the still: on only with its window
        self.assertEqual(args[10:12], ["-f", "matroska"])  # the clip is read as matroska/webm, whatever its bytes say
        fc, last = sw.filters(es, 7, sw.layout(), "v0")
        self.assertEqual(last, "swv1")
        self.assertTrue(fc[0].startswith("[8:v]setpts=PTS-STARTPTS,trim=start=1.500:duration=5.000"))
        self.assertIn("fade=t=in:st=2.000:d=0.35:alpha=1,fade=t=out:st=6.650:d=0.35:alpha=1", fc[2])  # one layer, faded like a card
        self.assertIn("[v0][swl0]overlay=enable=between(t\\,2.000\\,7.000)", fc[3])
        self.assertTrue(fc[4].startswith("[10:v]"))
        # held for the next screen (switches.join): longer on screen than its page clip, no fade under the card that covers it
        held = [{**es[0], "end": 8.4, "fade_out": False, "fade_in": False}]
        self.assertEqual(sw.inputs(held)[7], "6.400")
        fh, _ = sw.filters(held, 7, sw.layout(), "v0")
        self.assertIn("duration=5.000", fh[0]); self.assertNotIn("fade=", fh[2]); self.assertIn("between(t\\,2.000\\,8.400)", fh[3])
        spans = sw.pip_spans(es)
        self.assertEqual([(s["at"], s["dur"], s["pip"]) for s in spans], [(2.0, 5.0, True), (9.0, 4.0, True)])

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg")
    def test_the_graph_runs_and_puts_the_page_in_the_window(self):
        g = sw.layout(1280, 720, 300)
        with tempfile.TemporaryDirectory() as d:
            clip = Path(d, "sources", "p.webm"); clip.parent.mkdir()
            e = {"id": "p", "at": 0.5, "dur": 2.0, "ss": 0.2, "file": str(clip)}
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=red:s=320x240:r=30:d=3",
                            "-c:v", "libvpx", "-f", "webm", str(clip)], check=True)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x06101A:s=1280x720", "-frames:v", "1",
                            sw.frame_of(e)], check=True)
            fc, last = sw.filters([e], 1, g, "0:v")
            out = Path(d, "f.png")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-t", "3", "-i", "color=c=green:s=1280x720:r=30",
                            *sw.inputs([e]), "-filter_complex", ";".join(fc), "-map", f"[{last}]", "-ss", "1.5", "-frames:v", "1",
                            "-f", "rawvideo", "-pix_fmt", "rgb24", str(out)], check=True)
            px = out.read_bytes()
            at = lambda x, y: tuple(px[(y * 1280 + x) * 3:(y * 1280 + x) * 3 + 3])
            c = g["content"]
            r, gg, b = at(c["x"] + c["w"] // 2, c["y"] + c["h"] // 2)
            self.assertTrue(r > 200 and gg < 60, (r, gg, b))  # the page clip inside the window
            r, gg, b = at(5, 5)
            self.assertTrue(r < 30 and gg < 40, (r, gg, b))  # the window layer covers the face picture

            def corner(t, entry):  # green of the face picture left at the frame's corner at film second t
                fc, last = sw.filters([entry], 1, g, "0:v")
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-t", "4", "-i", "color=c=green:s=1280x720:r=30",
                                *sw.inputs([entry]), "-filter_complex", ";".join(fc), "-map", f"[{last}]", "-ss", f"{t}", "-frames:v", "1",
                                "-f", "rawvideo", "-pix_fmt", "rgb24", str(out)], check=True)
                return out.read_bytes()[(5 * 1280 + 5) * 3 + 1]
            # Kamil 2026-12-14 "zostaja jakies czesci na mili sekundy": the window cut in hard. Now it comes in and leaves
            # over SWITCH_S as one layer: half-way it is half there, before and after it is not there at all
            self.assertGreater(corner(0.4, e), 110)  # before its start: the face picture alone
            self.assertTrue(40 < corner(0.5 + 0.17, e) < 100, corner(0.67, e))  # half-way in
            self.assertLess(corner(1.0, e), 40)  # in
            self.assertTrue(40 < corner(2.5 - 0.17, e) < 100, corner(2.33, e))  # half-way out
            self.assertGreater(corner(2.6, e), 110)
            held = {**e, "end": 3.2, "fade_out": False}  # held for the next screen: the page's last frame stays, no fade
            self.assertLess(corner(3.1, held), 40)
            self.assertGreater(corner(3.3, held), 110)


class CacheTest(unittest.TestCase):
    def test_a_clip_is_kept_only_for_its_own_job(self):
        g = sw.layout()
        with tempfile.TemporaryDirectory() as d:
            e = {"id": "a", "url": "https://claude.com/pricing", "label": "Cennik", "at": 1.0, "dur": 9.0,
                 "marks": [{"text": "$20", "t": 2.0}], "file": str(Path(d, "a.webm"))}
            self.assertFalse(sw.clip_ok(e, g))
            Path(e["file"]).write_bytes(b"x"); Path(sw.frame_of(e)).write_bytes(b"x")
            key = sw.job_key(sw.job(e, g))
            Path(d, "a.json").write_text(json.dumps({"key": key, "trim": 3.2, "blank": 0.05}))
            self.assertTrue(sw.clip_ok(e, g))
            self.assertEqual(sw.trim_of(e), 3.2)
            self.assertFalse(sw.clip_ok({**e, "marks": [{"text": "$20", "t": 2.5}]}, g))  # the word moved: record again
            self.assertFalse(sw.clip_ok(e, g, {"acc": "#EF8F76", "ink": "#102A43"}))  # another theme: another layer
            Path(d, "a.json").write_text(json.dumps({"key": key, "trim": 3.2, "blank": 0.05, "marks": [{"text": "$20", "found": False}]}))
            self.assertFalse(sw.clip_ok(e, g))  # the fact was not found on the page: not a finished clip
            self.assertEqual(sw.not_marked({"marks": [{"text": "$20", "found": False}, {"text": "x", "found": True}]}), ["$20"])
            Path(d, "a.json").write_text("[]")
            self.assertFalse(sw.clip_ok(e, g))  # valid JSON, not an object: not a clip of this job
            Path(d, "a.json").write_text(json.dumps({"key": key, "trim": 99, "blank": 0.05}))
            with self.assertRaises(ValueError):
                sw.trim_of(e)


# a stand-in for gfx/source_rec.mjs: what record() does with each way a recording can end (FAKE_REC: ok | nomark |
# crash | hang); hang starts a child (as Chrome would) and writes its pid, so the test sees the whole group killed
FAKE = r"""
import fs from 'node:fs'; import { spawn } from 'node:child_process';
const job = JSON.parse(fs.readFileSync(process.argv[2], 'utf8')); const mode = process.env.FAKE_REC;
if (mode === 'crash') { console.error('HTTP 503'); process.exit(1); }
if (mode === 'hang') { const c = spawn('sleep', ['30'], { stdio: 'ignore' }); fs.writeFileSync(process.env.FAKE_PID, String(c.pid)); setInterval(() => {}, 1000); }
else {
  fs.writeFileSync(job.out, 'x'); fs.writeFileSync(job.frame.out, 'x');
  const marks = job.marks.map(m => ({ text: m.text, found: mode !== 'nomark', seen: mode !== 'nomark' }));
  if (mode === 'nomark') console.error('nomark', job.marks[0].text);
  fs.writeFileSync(job.out.replace(/\.webm$/, '.json'), JSON.stringify({ key: job.key, trim: 1.5, blank: 0.04, url: job.url, marks }));
}
"""


@unittest.skipUnless(shutil.which("node"), "node")
class RecordTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        d = Path(self.d.name)
        self.fake = d / "fake_rec.mjs"; self.fake.write_text(FAKE)
        self.entry = {"id": "cennik", "url": "https://claude.com/pricing", "label": "Cennik", "at": 1.0, "dur": 9.0,
                      "marks": [{"text": "$20", "t": 2.0}], "file": str(d / "sources" / "cennik.webm")}
        self.edl = d / "edl_1.json"
        self.edl.write_text(json.dumps({"head_track": True, "srcwin": [self.entry]}))
        self.old = sw.RECORDER, sw.REC_TIMEOUT
        sw.RECORDER = self.fake

    def tearDown(self):
        sw.RECORDER, sw.REC_TIMEOUT = self.old
        os.environ.pop("FAKE_REC", None)
        self.d.cleanup()

    def run_mode(self, mode):
        os.environ["FAKE_REC"] = mode
        return sw.record(str(self.edl))

    def test_a_good_recording_is_kept_and_not_recorded_twice(self):
        self.assertEqual(self.run_mode("ok"), 0)
        self.assertEqual(self.run_mode("crash"), 0)  # cached by job key: the recorder is not called again

    def test_a_fact_not_found_on_the_page_fails_the_film(self):
        self.assertEqual(self.run_mode("nomark"), 1)
        self.assertEqual(sw.not_marked(json.loads(Path(self.entry["file"]).with_suffix(".json").read_text())), ["$20"])

    def test_a_page_that_does_not_load_fails_the_film(self):
        self.assertEqual(self.run_mode("crash"), 1)

    def test_a_hung_recording_is_killed_with_its_browser(self):
        pid_file = Path(self.d.name, "child.pid")
        os.environ["FAKE_PID"] = str(pid_file)
        sw.REC_TIMEOUT = 8  # room for node to start and write the pid under load (2 s flaked once in pg-review)
        try:
            self.assertEqual(self.run_mode("hang"), 1)
        finally:
            os.environ.pop("FAKE_PID", None)
        stat = Path(f"/proc/{int(pid_file.read_text())}/stat")
        for _ in range(50):  # killed: gone, or a zombie until the reaper collects it
            if not stat.exists() or stat.read_text().split(") ")[1][0] == "Z":
                break
            time.sleep(0.05)
        else:
            self.fail("the child of the recorder (Chrome) outlived the timeout")


class WiringTest(unittest.TestCase):
    """the two calls build_edl.py and assemble.py make (for_plan, for_assemble)"""
    def for_plan(self, P):
        return sw.for_plan(P, WORDS, SEGS, [], "/w", src2out, TOTAL)

    def test_plan_side(self):
        self.assertIsNone(self.for_plan({}))
        self.assertEqual([e["id"] for e in self.for_plan({"source_windows": [item()]}) or []], ["cennik"])
        for P in ({"source_windows": [item()], "vertical": True}, {"source_windows": [item()], "head_track": False},
                  {"source_windows": [item(word=21, end_word=23)]}):  # 21 is cut: the film stops by name
            with self.subTest(P=P), self.assertRaises(SystemExit):
                self.for_plan(P)

    def test_assemble_side(self):
        self.assertEqual(sw.for_assemble({}, 2560, 1440), [])
        with tempfile.TemporaryDirectory() as d:
            e = {"id": "a", "url": "https://claude.com/pricing", "label": "Cennik", "at": 1.0, "dur": 9.0,
                 "marks": [{"text": "$20", "t": 2.0}], "file": str(Path(d, "sources", "a.webm"))}
            edl = {"srcwin": [e], "head_track": True}
            with self.assertRaises(SystemExit):
                sw.for_assemble(edl, 2560, 1440)  # no recording yet
            Path(e["file"]).parent.mkdir(); Path(e["file"]).write_bytes(b"x"); Path(sw.frame_of(e)).write_bytes(b"x")
            key = sw.job_key(sw.job(e, sw.layout(2560, 1440, 600)))
            Path(e["file"]).with_suffix(".json").write_text(json.dumps({"key": key, "trim": 2.5, "blank": 0.05,
                                                                         "marks": [{"text": "$20", "found": True, "seen": True}]}))
            self.assertEqual(sw.for_assemble(edl, 2560, 1440)[0]["ss"], 2.5)
            with self.assertRaises(SystemExit):
                sw.for_assemble({"srcwin": [e]}, 2560, 1440)  # no head_track: the circle would be cut from the window


class CheckCliTest(unittest.TestCase):
    def test_check_names_problems_and_duplicates(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "plan.json")
            p.write_text(json.dumps({"source_windows": [item(), item()]}))
            self.assertEqual(sw.check(str(p)), 1)
            p.write_text(json.dumps({"source_windows": [item()]}))
            self.assertEqual(sw.check(str(p)), 0)


class RecordKeyErrorTest(unittest.TestCase):
    def test_a_window_that_cannot_be_keyed_fails_alone_and_the_next_is_recorded(self):
        # pg-review r5: own_screen.KeyError_ (a tool folder over KEY_FILES_MAX files) failed the whole record loop
        import contextlib
        import io
        from unittest import mock

        import own_screen
        with tempfile.TemporaryDirectory() as d:
            edl = Path(d) / "edl.json"
            edl.write_text(json.dumps({"srcwin": [{"id": "big", "file": f"{d}/big.mp4"}, {"id": "ok", "file": f"{d}/ok.mp4", "dur": 5.0, "marks": []}]}))
            recorded = []

            def key(j):
                if j["id"] == "big":
                    raise own_screen.KeyError_("tool folder has over 2000 files")
                return "k"

            def rec(jf, timeout=None):
                recorded.append(Path(jf).stem.split(".")[0]); return 0, ""

            err = io.StringIO()
            with mock.patch.object(sw, "clip_ok", side_effect=lambda e, g, t=None: e["id"] in recorded), \
                 mock.patch.object(sw, "job", side_effect=lambda e, g, t=None: {"id": e["id"], "view": {}}), \
                 mock.patch.object(sw, "job_key", side_effect=key), \
                 mock.patch.object(sw, "run_recorder", side_effect=rec), contextlib.redirect_stderr(err):
                rc = sw.record(str(edl))
            self.assertEqual(rc, 1)
            self.assertIn("FAILED source_window big (own tool): tool folder has over 2000 files", err.getvalue())
            self.assertEqual(recorded, ["ok"])


if __name__ == "__main__":
    unittest.main()


class ViewTest(unittest.TestCase):
    """Kamil 2026-12-14 (the TechRadar window of the koszt AI long, NOTES_LOG 200): "artykulu nie przewijales jak gadales
    ladnie z podkreslaniem rzeczy i tez jest biale miejsce nad brzydkie". The clip's meta said found: true for both facts"""
    MARKS = ("including company source code", "Samsung has banned its employees from using ChatGPT")

    def test_the_real_clip_fails_and_the_fixed_one_passes(self):
        old = {"key": "k", "trim": 15.57, "marks": [{"text": t, "found": True} for t in self.MARKS]}  # the meta as recorded 03:44
        bad = sw.view_problems(old)
        self.assertEqual(sum("did not scroll" in b for b in bad), 2, bad)
        self.assertTrue(any("did not measure" in b for b in bad), bad)
        locked = {**old, "blank": 0.324, "marks": [{"text": t, "found": True, "seen": False} for t in self.MARKS]}  # measured, the page locked
        bad = sw.view_problems(locked)
        self.assertTrue(any("32% of the window" in b for b in bad) and sum("did not scroll" in b for b in bad) == 2, bad)
        fixed = {**old, "blank": 0.053, "marks": [{"text": t, "found": True, "seen": True} for t in self.MARKS]}  # the new recorder
        self.assertEqual(sw.view_problems(fixed), [])
        self.assertEqual(sw.view_problems({"blank": True, "marks": []})[0][:12], "the recorder")  # a bool is no measure
