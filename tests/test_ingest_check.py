"""ingest_check: the copy rule, the gate's verdict, and a real repair of a small synthetic recording."""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import ingest_check as ic
import smooth_check

HAVE_CV2 = importlib.util.find_spec("cv2") is not None  # the repair needs OpenCV; the rules do not


def synthetic(path: Path, dup_every: int = 5, n: int = 180, w: int = 160, h: int = 96, hold: int = 1,
              still: "tuple[int, int] | None" = None) -> None:
    """a moving gradient at 30 fps where every dup_every-th frame repeats the one before hold times (a phone doubling
    frames), with sound; still = (first, last) frames that show one picture (a pause, not a doubling)"""
    x = np.arange(w)[None, :]
    frames = []
    for k in range(n):
        src = k - k % dup_every - 1 if (k > dup_every - 1 and k % dup_every < hold) else k  # hold = 2: three of one picture
        if still and still[0] <= k <= still[1]: src = still[0]
        y = ((x + 3 * src) % 256).astype(np.uint8).repeat(h, 0)
        frames.append(np.dstack([y, y, y]))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", "30", "-i", "-",
                    "-f", "lavfi", "-i", "sine=f=440:d=6", "-shortest", "-c:v", "libx264", "-qp", "0", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", str(path)], input=np.stack(frames).tobytes(), check=True)


class Rules(unittest.TestCase):
    def test_rate(self):
        self.assertAlmostEqual(ic.rate("30000/1001"), 29.97, places=2)
        self.assertEqual(ic.rate("0/0"), 0.0)

    def test_copies_exact_and_near_in_motion(self):
        d = np.array([0.5, 0.0, 0.6, 0.5, 0.05, 0.5, 0.5, 0.09, 0.2, 0.01, 0.01, 0.01])
        # 1 exact; 4 near (0.05 < 0.1 and < 0.25 * 0.5); 7: 0.09 is not < 0.25 * 0.2; 9-11: a still picture, not motion
        self.assertEqual(ic.copies(d), [1, 4])

    def test_verdict(self):
        rep = {"path": "r.mp4", "in_motion": 20, "copies": [1] * 30, "audio": None, "fps": 30.0, "avg_fps": 29.0, "uneven": 3}
        bad, warn = ic.verdict(rep)
        self.assertTrue(any("20 doubled frames in motion" in b for b in bad))
        self.assertTrue(any("no sound" in b for b in bad))
        self.assertTrue(any("variable frame rate" in w for w in warn) and any("3 frame(s)" in w for w in warn))
        ok = {**rep, "in_motion": 19, "audio": {"rate": 48000, "channels": 2}, "avg_fps": 30.0, "uneven": 0}
        self.assertEqual(ic.verdict(ok), ([], []))

    def test_content_key_follows_content(self):
        with tempfile.TemporaryDirectory() as t:
            a = Path(t) / "a.bin"; a.write_bytes(b"x" * 100)
            k1 = ic.content_key(a)
            a.write_bytes(b"y" + b"x" * 99)
            self.assertNotEqual(ic.content_key(a), k1)
            big = Path(t) / "big.bin"; data = bytearray(40 << 20); big.write_bytes(bytes(data))
            k2 = ic.content_key(big)
            data[20 << 20] = 1; big.write_bytes(bytes(data))  # the middle of a 40 MB file (pg-review data-3: was not sampled)
            self.assertNotEqual(ic.content_key(big), k2)
            cp = Path(t) / "copy.bin"; cp.write_bytes(big.read_bytes())
            self.assertEqual(ic.content_key(cp), ic.content_key(big))  # a copy keeps the key: no new scan, no new pieces

    def test_the_cache_version_follows_the_rule(self):
        """pg-review data-4: tuning a number of the rule reads every recording again, no hand-bumped version"""
        v = ic._rule_version()
        old = ic.NEAR_ABS
        try:
            ic.NEAR_ABS = old * 2
            self.assertNotEqual(ic._rule_version(), v)
        finally:
            ic.NEAR_ABS = old
        self.assertEqual(ic._rule_version(), v)

    def test_sources_edl_then_plan(self):
        with tempfile.TemporaryDirectory() as t:
            w = Path(t)
            (w / "plan_s.json").write_text(json.dumps({"src": "rec.mp4"}))
            self.assertEqual(ic.sources(w, "s"), [w / "rec.mp4"])
            (w / "edl_s.json").write_text(json.dumps({"sources": {"A": "/abs/rec_fixed.mp4"}}))
            self.assertEqual(ic.sources(w, "s"), [Path("/abs/rec_fixed.mp4")])
            self.assertEqual(ic.sources(w, "none"), [])
            (w / "plan.json").write_text(json.dumps({"src": "/rec/short_src.mp4"}))  # a short's folder (run_short.sh)
            self.assertEqual(ic.sources(w, "short"), [Path("/rec/short_src.mp4")])
            self.assertEqual(ic.gate(w, "none"), 1)

    def test_sources_a_plan_newer_than_the_edl_wins(self):
        with tempfile.TemporaryDirectory() as t:
            w = Path(t)
            (w / "edl_s.json").write_text(json.dumps({"sources": {"A": "/abs/rec.mp4"}}))
            (w / "plan_s.json").write_text(json.dumps({"src": "/abs/rec_fixed.mp4"}))
            os.utime(w / "edl_s.json", (1000, 1000)); os.utime(w / "plan_s.json", (2000, 2000))
            self.assertEqual(ic.sources(w, "s"), [Path("/abs/rec_fixed.mp4")])
            os.utime(w / "edl_s.json", (3000, 3000))  # build_edl ran after the plan: the edl is current again
            self.assertEqual(ic.sources(w, "s"), [Path("/abs/rec.mp4")])
            (w / "plan_s.json").write_text(json.dumps({}))  # a newer plan without "src": nothing named, the gate fails
            os.utime(w / "plan_s.json", (4000, 4000))
            self.assertEqual(ic.sources(w, "s"), [])
            self.assertEqual(ic.gate(w, "s"), 1)


@unittest.skipUnless(shutil.which("ffmpeg") and HAVE_CV2, "needs ffmpeg and OpenCV")
class Repair(unittest.TestCase):
    def test_scan_refuses_and_repair_clears(self):
        with tempfile.TemporaryDirectory() as t:
            w = Path(t)
            with mock.patch.object(ic, "CACHE", w / "cache"):
                rec, fixed = w / "rec.mp4", w / "fixed.mp4"
                synthetic(rec)
                rep = ic.scan(rec)
                self.assertGreaterEqual(rep["in_motion"], 30)
                self.assertTrue(rep["audio"])
                self.assertTrue((w / "cache" / f"{rep['key']}.json").exists())
                self.assertTrue(ic.verdict(rep)[0])  # refused
                cp = w / "copy.mp4"; shutil.copy(rec, cp)  # cache hit by content names the copy (round 3 data-1)
                self.assertEqual(ic.scan(cp)["path"], str(cp))
                self.assertEqual(ic.repair(rec, fixed), 0)
                after = ic.scan(fixed)
                self.assertEqual(after["in_motion"], 0)
                # a failed remux leaves nothing at the final path (pg-review round 2 code-4)
                real, half = subprocess.run, w / "half.mp4"
                def failing_mux(cmd, *a, **k):
                    return subprocess.CompletedProcess(cmd, 1) if "+faststart" in cmd else real(cmd, *a, **k)
                with mock.patch.object(ic.subprocess, "run", failing_mux):
                    self.assertEqual(ic.repair(rec, half), 1)
                self.assertFalse(half.exists())
                self.assertEqual(after["frames"], rep["frames"])
                self.assertTrue(after["audio"])
                self.assertEqual(ic.verdict(after)[0], [])
                # the midpoint is a real in-between picture, not a copy of a neighbour
                self.assertGreater(float(smooth_check.changes(smooth_check.grey(str(fixed))).min()), 0.0)
                (w / "edl_x.json").write_text(json.dumps({"sources": {"A": str(fixed)}}))
                (w / "edl_y.json").write_text(json.dumps({"sources": {"A": str(rec)}}))
                self.assertEqual(ic.gate(w, "x"), 0)
                self.assertEqual(ic.gate(w, "y"), 1)

    def test_repair_hits_the_scanned_frames_of_a_variable_rate_recording(self):
        """2026-12-16: a gap in the frame times made the passthrough decode of the repair one frame short of the scan,
        so every copy after the gap was missed (11058 in motion -> 2627)"""
        with tempfile.TemporaryDirectory() as t:
            w = Path(t)
            with mock.patch.object(ic, "CACHE", w / "cache"):
                cfr, rec, fixed = w / "cfr.mp4", w / "rec.mp4", w / "fixed.mp4"
                synthetic(cfr)
                # frame 40 on is shown one frame later: a variable-rate file whose constant-rate decode adds a frame
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(cfr), "-vf", "setpts=PTS+gte(N\\,40)/(30*TB)",
                                "-fps_mode", "passthrough", "-c:v", "libx264", "-qp", "0", "-pix_fmt", "yuv420p",
                                "-c:a", "copy", str(rec)], check=True)
                rep = ic.scan(rec)
                self.assertGreaterEqual(rep["in_motion"], 30)
                self.assertEqual(ic.repair(rec, fixed), 0)
                after = ic.scan(fixed)
                self.assertEqual(after["frames"], rep["frames"])
                self.assertEqual(after["in_motion"], 0)
                # a scan that counted other frames than the repair decodes: refused, nothing written
                odd, real = w / "odd.mp4", ic.scan
                with mock.patch.object(ic, "scan", lambda path: {**real(path), "frames": rep["frames"] + 1}):
                    self.assertEqual(ic.repair(rec, odd), 1)
                self.assertFalse(odd.exists())

    def test_a_run_of_copies_becomes_even_steps_and_a_long_still_stays(self):
        with tempfile.TemporaryDirectory() as t:
            w = Path(t)
            with mock.patch.object(ic, "CACHE", w / "cache"):
                rec, fixed = w / "rec.mp4", w / "fixed.mp4"
                synthetic(rec, dup_every=10, hold=2, still=(100, 100 + ic.RUN_MAX + 5))  # runs of three, one long pause
                rep = ic.scan(rec)
                runs = [c for c in rep["copies"] if c + 1 in rep["copies"] and c < 100]
                self.assertGreaterEqual(len(runs), 5)  # the case: copies next to each other
                self.assertEqual(ic.repair(rec, fixed), 0)
                after = ic.scan(fixed)
                self.assertEqual(after["in_motion"], 0)
                kept = [c for c in after["copies"] if 100 <= c < 100 + ic.RUN_MAX + 5]
                self.assertEqual(len(kept), ic.RUN_MAX + 5)  # the pause is not interpolated into a crawl

    def test_between_is_the_midpoint_at_half_and_moves_with_t(self):
        import flowmid
        wd, ht = 64, 32
        def frame(shift):
            y = ((np.arange(wd)[None, :] + shift) * 4 % 256).astype(np.uint8).repeat(ht, 0)
            return np.concatenate([y.ravel(), np.full(wd * ht // 2, 128, np.uint8)])
        a, b = frame(0), frame(6)
        self.assertTrue(np.array_equal(flowmid.mid(a, b, wd, ht), flowmid.between(a, b, wd, ht, 0.5)))
        d = lambda x, y: float(np.abs(x[:wd * ht].astype(int) - y[:wd * ht]).mean())
        third = flowmid.between(a, b, wd, ht, 1 / 3)
        self.assertLess(d(third, a), d(third, b))


if __name__ == "__main__":
    unittest.main()
