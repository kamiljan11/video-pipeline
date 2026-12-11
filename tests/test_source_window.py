"""source_window.py (Kamil 2026-12-11): a cited page in a window beside the PiP circle, never a small snippet. Geometry,
plan checks, placement on the cut, the EDL guard, the ffmpeg graph (run for real on a synthetic clip) and the clip cache."""
import json
import shutil
import subprocess
import sys
import tempfile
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
                    self.entry(file="/w/other/cennik.webm"), self.entry(marks=[{"text": "", "t": 1.0}]),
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
        fc, last = sw.filters(es, 7, sw.layout(), "v0")
        self.assertEqual(last, "swv1")
        self.assertTrue(fc[0].startswith("[8:v]setpts=PTS-STARTPTS,trim=start=1.500:duration=5.000"))
        self.assertIn("[v0][7:v]overlay=enable=between(t\\,2.000\\,7.000)", fc[1])
        self.assertTrue(fc[3].startswith("[10:v]"))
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


class CacheTest(unittest.TestCase):
    def test_a_clip_is_kept_only_for_its_own_job(self):
        g = sw.layout()
        with tempfile.TemporaryDirectory() as d:
            e = {"id": "a", "url": "https://claude.com/pricing", "label": "Cennik", "at": 1.0, "dur": 9.0,
                 "marks": [{"text": "$20", "t": 2.0}], "file": str(Path(d, "a.webm"))}
            self.assertFalse(sw.clip_ok(e, g))
            Path(e["file"]).write_bytes(b"x"); Path(sw.frame_of(e)).write_bytes(b"x")
            key = sw.job_key(sw.job(e, g))
            Path(d, "a.json").write_text(json.dumps({"key": key, "trim": 3.2}))
            self.assertTrue(sw.clip_ok(e, g))
            self.assertEqual(sw.trim_of(e), 3.2)
            self.assertFalse(sw.clip_ok({**e, "marks": [{"text": "$20", "t": 2.5}]}, g))  # the word moved: record again
            self.assertFalse(sw.clip_ok(e, g, {"acc": "#EF8F76", "ink": "#102A43"}))  # another theme: another layer
            Path(d, "a.json").write_text(json.dumps({"key": key, "trim": 99}))
            with self.assertRaises(ValueError):
                sw.trim_of(e)


class CheckCliTest(unittest.TestCase):
    def test_check_names_problems_and_duplicates(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "plan.json")
            p.write_text(json.dumps({"source_windows": [item(), item()]}))
            self.assertEqual(sw.check(str(p)), 1)
            p.write_text(json.dumps({"source_windows": [item()]}))
            self.assertEqual(sw.check(str(p)), 0)


if __name__ == "__main__":
    unittest.main()
