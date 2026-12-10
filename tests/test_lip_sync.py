"""lips and voice of a finished film stay together (Kamil 2026-11-09 "dalej long ma opoznienie i to jeszcze wieksze").

Film 2026-11-04: the voice 40 ms late (afftdn + limiter look-ahead) and the picture up to 33 ms early (pieces cut off the
recording's frame grid, video start 0.033 s). The end-to-end test renders a recording made of flashes and beeps at the
same instants, laid out like the camera file, through assemble.py and measures it with lip_check.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import av_latency
import edl_guard
import lip_check
import timeline

PATTERN = "lt(mod({t},0.43),0.17)+0.6*lt(mod({t},0.31),0.09)"  # two periods: no lag repeats inside the search window


class SnapInTest(unittest.TestCase):
    def test_seek_lands_just_before_the_nearest_frame_of_the_recording(self):
        v0 = 0.033008
        for t in (5.333, 5.35, 5.37, 0.04):
            s = timeline.snap_in(t, v0)
            k = (s + 0.0005 - v0) * 30
            self.assertAlmostEqual(k, round(k), places=4)  # on the grid
            self.assertLessEqual(abs(s + 0.0005 - t), 1 / 60 + 1e-6)  # never more than half a frame away
        self.assertEqual(timeline.snap_in(0.0, 0.0), 0.0)
        self.assertAlmostEqual(timeline.snap_in(0.01, v0), v0 - 0.0005)  # before the first frame: the first frame


class SnapToTest(unittest.TestCase):
    def test_seek_lands_just_before_the_nearest_real_frame_of_a_vfr_recording(self):
        # 60 fps, then 30 fps on a phase off the k/30 grid (podcast Dworak 2026-11-22)
        fr = [k / 60 for k in range(600)] + [10.0 + 0.0313 + k / 30 for k in range(300)]
        s = timeline.snap_to(557.1662 - 547.0, fr)  # 10.1662: the k/30 grid seek; the real frames are 10.1313 and 10.1646
        self.assertAlmostEqual(s, 10.0313 + 4 / 30 - 0.0005, places=6)
        self.assertEqual(timeline.snap_to(0.0, fr), 0.0)
        self.assertAlmostEqual(timeline.snap_to(5.0083, fr), 5.0 - 0.0005)  # 60 fps part: nearest of 5.0 / 5.0167

    def test_a_cfr_recording_gives_the_same_seek_as_the_grid(self):
        v0 = 0.033008; fr = [v0 + k / 30 for k in range(400)]
        for t in (5.333, 5.35, 5.37, 0.04, 0.01):
            self.assertAlmostEqual(timeline.snap_to(t, fr), timeline.snap_in(t, v0), places=6)


@unittest.skipUnless(shutil.which("ffmpeg"), "no ffmpeg")
class ChainLatencyTest(unittest.TestCase):
    def test_measured_delay(self):
        self.assertEqual(av_latency.chain_ms("anull"), 0.0)
        self.assertAlmostEqual(av_latency.chain_ms("adelay=37"), 37.0, delta=1.0)
        self.assertAlmostEqual(av_latency.chain_ms("alimiter=limit=0.79:level=false"), 5.0, delta=1.0)
        self.assertEqual(av_latency.chain_ms("alimiter=limit=0.79:level=false:latency=1"), 0.0)
        with self.assertRaises(ValueError):  # longer than the search: never a silent 200 ms trim
            av_latency.chain_ms("adelay=300", max_ms=200)


class PiecesTest(unittest.TestCase):
    """2026-11-14: cards over 1073 of the long's 1086 s left lip_check 0 pieces, OK without a measurement"""

    def edl(self, overlays):
        segs = [{"src": 0, "in": 10.0 * k, "out": 10.0 * k + 3.0} for k in range(6)]  # 6 pieces of 3 s, film 0-18 s
        return {"segments": segs, "overlays": overlays}

    def test_free_pieces_come_first(self):
        e = self.edl([{"at": 0.0, "dur": 6.0}])  # cards over the first two pieces, four free
        self.assertEqual([i for i, _ in lip_check.pieces(e)], [2, 3, 4, 5])

    def test_a_film_all_under_cards_is_measured_under_them(self):
        e = self.edl([{"at": 0.0, "dur": 18.0}])
        self.assertEqual([i for i, _ in lip_check.pieces(e)], [0, 1, 2, 3, 4, 5])

    def test_too_few_free_pieces_take_the_covered_ones_too(self):
        e = self.edl([{"at": 0.0, "dur": 12.0}])  # two free pieces < MIN_PIECES
        self.assertEqual([i for i, _ in lip_check.pieces(e)], [0, 1, 2, 3, 4, 5])

    def test_min_pieces_free_ones_are_enough(self):
        e = self.edl([{"at": 0.0, "dur": 9.0}])  # three free pieces = MIN_PIECES
        self.assertEqual([i for i, _ in lip_check.pieces(e)], [3, 4, 5])

    def test_no_piece_long_enough_gives_nothing(self):
        e = {"segments": [{"src": 0, "in": 0.0, "out": 1.5}] * 4, "overlays": []}
        self.assertEqual(lip_check.pieces(e), [])

    def test_covered_pieces_that_do_not_match_fail(self):  # measured under cards, never matched = not measurable
        rows = [{"t": 1.0, "picture_ms": 0.0, "r_picture": 0.3, "sound_ms": 0.0, "r_sound": 0.95, "desync_ms": 0.0}] * 6
        self.assertIn("not measurable", lip_check.judge(rows, 45, 20)[0])


class JudgeTest(unittest.TestCase):
    def row(self, d, r=0.95):
        return {"t": 1.0, "picture_ms": 0.0, "r_picture": r, "sound_ms": d, "r_sound": r, "desync_ms": d}

    def test_late_voice_and_too_few_pieces_are_problems(self):
        self.assertEqual(lip_check.judge([self.row(5), self.row(-8), self.row(10)], 45, 20), [])
        self.assertTrue(any("median" in p for p in lip_check.judge([self.row(40)] * 3, 45, 20)))
        self.assertTrue(any("73 ms" in p for p in lip_check.judge([self.row(0), self.row(0), self.row(73)], 45, 20)))
        self.assertIn("not measurable", lip_check.judge([self.row(0, r=0.3)], 45, 20)[0])
        self.assertEqual(lip_check.judge([self.row(5), self.row(0, r=0.3)], 45, 20), [])  # a short: one piece decides
        self.assertTrue(lip_check.judge([self.row(47)], 45, 20))
        self.assertEqual(lip_check.judge([], 45, 20), [])  # an all-card short: nothing to compare, WARN in main, no FAIL


@unittest.skipUnless(shutil.which("ffmpeg"), "no ffmpeg")
class EndToEndTest(unittest.TestCase):
    def test_finished_film_keeps_lips_and_voice_together(self):
        d = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, d)
        src = d / "rec.mp4"
        lum = "128+70*(" + PATTERN.format(t="T") + ")"
        snd = "0.3*sin(2*PI*300*t)*(" + PATTERN.format(t="t") + ")"
        # the picture of time T at pts T, the first frame dropped so the video starts at 1/30 s (as the camera file)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=gray:s=320x180:r=30:d=9",
                        "-f", "lavfi", "-i", f"aevalsrc='{snd}':s=48000:d=9",
                        "-filter_complex", f"[0:v]geq=lum='{lum}':cb=128:cr=128,trim=start_frame=1[v]",
                        "-map", "[v]", "-map", "1:a", "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", str(src)], check=True)
        v0 = float(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=start_time",
                                   "-of", "csv=p=0", str(src)], capture_output=True, text=True, check=True).stdout)
        self.assertGreater(v0, 0.02)  # the layout under test: video after the sound
        edl = {"sources": {"A": str(src)}, "w": 320, "h": 180, "src_w": 320, "src_h": 180, "out_name": "final.mp4",
               "seg_exact": True, "segments": [{"src": "A", "in": 0.51, "out": 3.27}, {"src": "A", "in": 4.02, "out": 7.41}],
               "audio": "afftdn=nf=-25:tn=1,alimiter=limit=0.79:level=false", "mic_raw": "synthetic tone, chain delay under test"}
        self.assertEqual(edl_guard.problems(edl), [])
        (d / "edl.json").write_text(json.dumps(edl))
        r = subprocess.run([sys.executable, str(ROOT / "assemble.py"), str(d / "edl.json"), str(d)],
                           capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        rows = lip_check.measure(edl, str(d / "final.mp4"))
        self.assertEqual([x["picture_by"] for x in rows], ["motion", "motion"], rows)  # flat frames: the pixels decide nothing
        good = [x for x in rows if x["r_picture"] >= lip_check.R_MIN and x["r_sound"] >= lip_check.R_MIN]
        self.assertEqual(len(good), 2, rows)
        for x in good:
            self.assertLessEqual(abs(x["desync_ms"]), 12, rows)
        # the same film with the voice 40 ms late (the 2026-11-04 fault): the gate sees it
        late = d / "late.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(d / "final.mp4"), "-af", "adelay=40:all=1",
                        "-c:v", "copy", "-c:a", "aac", str(late)], check=True)
        rows = [x for x in lip_check.measure(edl, str(late)) if x["r_picture"] >= lip_check.R_MIN and x["r_sound"] >= lip_check.R_MIN]
        self.assertEqual(len(rows), 2, rows)
        for x in rows:
            self.assertAlmostEqual(x["desync_ms"], 40, delta=12, msg=rows)

    def test_a_wide_piece_with_little_movement_is_measured_on_its_pixels(self):
        d = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, d)
        src = d / "rec.mp4"
        # a soft pattern that sways a few pixels (a sitting speaker): the frame differences are small and even
        lum = "128+50*sin((X+6*sin(T*2.1)+3*(" + PATTERN.format(t="T") + "))/9)*cos(Y/11)"
        snd = "0.3*sin(2*PI*300*t)*(" + PATTERN.format(t="t") + ")"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=gray:s=320x180:r=30:d=9",
                        "-f", "lavfi", "-i", f"aevalsrc='{snd}':s=48000:d=9",
                        "-filter_complex", f"[0:v]geq=lum='{lum}':cb=128:cr=128,trim=start_frame=1[v]",
                        "-map", "[v]", "-map", "1:a", "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", str(src)], check=True)
        edl = {"sources": {"A": str(src)}, "w": 320, "h": 180, "src_w": 320, "src_h": 180, "out_name": "final.mp4",
               "seg_exact": True, "segments": [{"src": "A", "in": 0.51, "out": 3.27, "zoom": 1.0}, {"src": "A", "in": 4.02, "out": 7.41, "zoom": 1.0}],
               "audio": "afftdn=nf=-25:tn=1,alimiter=limit=0.79:level=false", "mic_raw": "synthetic tone, chain delay under test"}
        (d / "edl.json").write_text(json.dumps(edl))
        r = subprocess.run([sys.executable, str(ROOT / "assemble.py"), str(d / "edl.json"), str(d)],
                           capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        rows = lip_check.measure(edl, str(d / "final.mp4"))
        self.assertEqual([x["picture_by"] for x in rows], ["pixels", "pixels"], rows)
        for x in rows:
            self.assertGreaterEqual(x["r_sound"], lip_check.R_MIN, rows)
            self.assertLessEqual(abs(x["desync_ms"]), 12, rows)
        late = d / "late.mp4"  # the voice 40 ms late: seen on the pixel measure too
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(d / "final.mp4"), "-af", "adelay=40:all=1",
                        "-c:v", "copy", "-c:a", "aac", str(late)], check=True)
        for x in lip_check.measure(edl, str(late)):
            self.assertEqual(x["picture_by"], "pixels", x)
            self.assertAlmostEqual(x["desync_ms"], 40, delta=12, msg=x)


class PixelLagTest(unittest.TestCase):
    """2026-11-28 dry9: a 2.2 s wide piece with little movement read picture +65.5 ms on motion, +16.2 ms on pixels"""

    @staticmethod
    def _scene(n: int) -> lip_check.np.ndarray:
        np = lip_check.np
        rng = np.random.default_rng(7)
        base = rng.normal(0, 20, (lip_check.PIX_H, lip_check.PIX_W)).astype(np.float32)
        f = np.stack([np.roll(base, int(3 * np.sin(k / 9)), axis=1) for k in range(n)])  # a slow sway, no sharp motion
        return f - f.mean(axis=(1, 2), keepdims=True)

    def test_the_frames_are_found_at_their_shift(self):
        b = self._scene(90)
        for shift in (15, 13, 17):  # max_lag 15: 0 ms, two frames early, two late
            px = lip_check.pixel_lag(b[shift:shift + 60], b, 15, 30)
            assert px is not None
            ms, r = px
            self.assertAlmostEqual(ms, (shift - 15) / 30 * 1000, delta=4)
            self.assertGreater(r, 0.99)

    def test_flat_frames_decide_nothing(self):
        np = lip_check.np
        flat = np.zeros((90, lip_check.PIX_H, lip_check.PIX_W), np.float32)
        self.assertIsNone(lip_check.pixel_lag(flat[:60], flat, 15, 30))
        still = np.repeat(self._scene(1), 90, axis=0)  # the same picture everywhere: no clear minimum
        self.assertIsNone(lip_check.pixel_lag(still[:60], still, 15, 30))

    def test_a_best_shift_on_the_edge_of_the_search_decides_nothing(self):
        np = lip_check.np
        rng = np.random.default_rng(1)
        bg = rng.normal(0, 30, (lip_check.PIX_H, lip_check.PIX_W)).astype(np.float32)
        def room(n: int, period: float, seed: int) -> lip_check.np.ndarray:
            g = np.random.default_rng(seed); out = []
            for k in range(n):
                f = bg.copy(); x = int(60 + 20 * np.sin(2 * np.pi * k / period))
                f[30:60, x:x + 25] += 60 * np.sin(k / 3)
                f += g.normal(0, 2, f.shape).astype(np.float32); out.append(f - f.mean())
            return np.stack(out).astype(np.float32)
        b = room(90, 10, 2)
        self.assertIsNone(lip_check.pixel_lag(room(60, 7, 3), b, 15, 30))  # another moment of the same room (review 2026-11-28: was -500 ms, r 0.94)
        self.assertIsNone(lip_check.pixel_lag(b[0:60], b, 15, 30))  # the true shift on the edge: maybe outside, not trusted

    def test_a_periodic_gesture_with_two_equal_minima_decides_nothing(self):
        np = lip_check.np
        rng = np.random.default_rng(4)
        loop = rng.normal(0, 20, (10, lip_check.PIX_H, lip_check.PIX_W)).astype(np.float32)
        b = np.concatenate([loop] * 9)  # the same 10 frames over and over: shifts 5, 15, 25 equally good
        self.assertIsNone(lip_check.pixel_lag(b[15:75], b, 15, 30))

    def test_only_the_whole_frame_of_the_recording_is_matched_on_pixels(self):
        long, short = (3840, 2160), (2560, 1440)
        self.assertTrue(lip_check.unzoomed({"zoom": 1.0}, long, short))
        self.assertTrue(lip_check.unzoomed({}, long, short))
        self.assertFalse(lip_check.unzoomed({"zoom": 1.8}, long, short))
        self.assertFalse(lip_check.unzoomed({"zoom": {"a": 1.8, "b": 1.92, "t0": 0, "t1": 9}}, long, short))
        self.assertFalse(lip_check.unzoomed({"zoom": 1.0, "track": [[0, 0.5]]}, long, short))
        self.assertFalse(lip_check.unzoomed({"zoom": 1.0}, long, (1080, 1920)))  # a short: a crop of the recording


class FaceCropsTest(unittest.TestCase):
    """2026-11-15: s03, s16, s22 had 0 pieces counted on whole frames (a 9:16 crop with captions over the lower part)"""

    def test_a_short_is_matched_on_the_centre_strip_of_the_recording(self):
        src, film = lip_check.face_crops((3840, 2160), (1080, 1920))
        self.assertEqual(src, "crop=iw*0.3164:ih*0.6:iw*0.3418:0")
        self.assertEqual(film, "crop=iw:ih*0.6:0:0")

    def test_a_long_keeps_the_whole_width(self):
        self.assertEqual(lip_check.face_crops((3840, 2160), (2560, 1440))[0], "crop=iw*1.0000:ih*0.6:iw*0.0000:0")


if __name__ == "__main__":
    unittest.main()
