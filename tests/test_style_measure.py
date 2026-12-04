"""style_measure.py: a synthetic graphic-only Short gives the cut, the static hold and the layout share we built into it.

  python3 -m unittest tests.test_style_measure   (needs ffmpeg + cv2 + the YuNet model in models/; about 5 s)
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import style_measure  # after the path insert: the scripts are not a package


def make_short(path: Path) -> None:
    """6 s 1080x1920: 0-3 s flat dark blue, 3-6 s flat cream with a white card sliding in; no face anywhere."""
    blue = "color=c=0x06101A:s=1080x1920:r=30:d=3"
    cream = "color=c=0xFAFAF8:s=1080x1920:r=30:d=3"
    card = "color=c=0xFFFFFF:s=600x400:r=30:d=3"
    graph = ("[1:v][2:v]overlay=x='min(240,-600+t*1200)':y=300[b];[0:v][b]concat=n=2:v=1:a=0,format=yuv420p[v]")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", blue, "-f", "lavfi", "-i", cream, "-f", "lavfi", "-i", card,
                    "-filter_complex", graph, "-map", "[v]", "-c:v", "libx264", "-crf", "18", str(path)], check=True)


class NoFaceDetector:
    """stands in for YuNet on clips without a face, so CI needs no model file (models/ is gitignored)"""

    def detect(self, _frame):
        return 0, None


def analyse_no_face(path: str) -> dict:
    import numpy as np
    orig = style_measure.face_frames
    style_measure.face_frames = lambda _path: (NoFaceDetector(), np.zeros((4, 640, 360, 3), np.uint8))
    try:
        return style_measure.analyse(path)
    finally:
        style_measure.face_frames = orig


class StyleMeasureTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        cls.video = Path(cls.tmp.name) / "short.mp4"
        make_short(cls.video)
        cls.r = analyse_no_face(str(cls.video))

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def test_cut_at_the_colour_swap(self) -> None:
        self.assertEqual(self.r["cuts"]["n"], 1, self.r["cuts"])
        self.assertAlmostEqual(self.r["cuts"]["times"][0], 3.0, delta=0.1)

    def test_no_face_means_graphic_only(self) -> None:
        self.assertEqual(self.r["layout"]["share_of_time"]["graphic"], 1.0)
        self.assertNotIn("split", self.r)

    def test_static_hold_is_the_flat_first_half(self) -> None:
        # 0-3 s nothing moves; after the swap the card slides for 0.7 s and then stops until 6 s
        hold = self.r["change_major"]["longest_static_hold_s"]
        self.assertGreaterEqual(hold, 2.5)
        self.assertLessEqual(hold, 3.1)

    def test_major_change_events_count_the_swap_and_the_slide(self) -> None:
        self.assertGreaterEqual(self.r["change_major"]["events"], 1)
        self.assertLessEqual(self.r["change_major"]["events"], 3)


class PictureChangeTest(unittest.TestCase):
    def test_a_punch_in_on_a_face_only_stretch_is_a_change_talking_is_not(self) -> None:
        import numpy as np
        over = np.array([0.0, 0.0, 0.0, 0.003, 0.0])   # zone above the head: empty on a full-face frame, one caption step
        whole = np.array([0.09, 0.43, 0.13, 0.05, 0.249])  # talking head 0.05-0.13, punch-in 0.43
        self.assertEqual(style_measure.picture_change(over, whole).tolist(), [0.0, 1.0, 0.0, 1.0, 0.0])


def ffmpeg(*args: str) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


class EdgeCaseTest(unittest.TestCase):
    """durations come from the video stream; clips we cannot measure exit with a readable reason"""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_longer_audio_does_not_stretch_the_video_clock(self) -> None:
        f = self.dir / "av.mp4"
        ffmpeg("-f", "lavfi", "-i", "color=c=gray:s=1080x1920:r=30:d=3", "-f", "lavfi", "-i", "sine=d=6",
               "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(f))
        r = analyse_no_face(str(f))
        self.assertAlmostEqual(r["dur"], 3.0, delta=0.1)
        self.assertEqual(r["frames"], 90)

    def test_too_short_clip_exits_with_reason(self) -> None:
        f = self.dir / "s.mp4"
        ffmpeg("-f", "lavfi", "-i", "color=c=gray:s=1080x1920:r=30:d=0.4", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(f))
        with self.assertRaisesRegex(SystemExit, "need >= 1.0 s"):
            style_measure.analyse(str(f))

    def test_audio_only_exits_with_reason(self) -> None:
        f = self.dir / "a.m4a"
        ffmpeg("-f", "lavfi", "-i", "sine=d=2", str(f))
        with self.assertRaisesRegex(SystemExit, "no video stream"):
            style_measure.analyse(str(f))

    def test_too_long_clip_exits_before_decoding(self) -> None:
        f = self.dir / "long.mp4"
        ffmpeg("-f", "lavfi", "-i", "color=c=gray:s=64x64:r=5:d=181", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(f))
        with self.assertRaisesRegex(SystemExit, "max 180 s"):
            style_measure.analyse(str(f))

    def test_hung_tool_exits_with_timeout_reason(self) -> None:
        from unittest import mock
        hung = subprocess.TimeoutExpired("ffprobe", 600)
        with mock.patch.object(style_measure.subprocess, "run", side_effect=hung), self.assertRaisesRegex(SystemExit, "timed out after 600 s"):
            style_measure.run(["ffprobe", "-i", "x.mp4"])

    def test_missing_file_exits_with_ffprobe_message(self) -> None:
        with self.assertRaisesRegex(SystemExit, "ffprobe failed"):
            style_measure.analyse(str(self.dir / "nope.mp4"))


class FaceGeometryTest(unittest.TestCase):
    """detector box scaling and the full-face / split rule, without a face video"""

    def test_detector_box_scales_to_the_analysis_frame(self) -> None:
        # 360x640 detector frame -> 108x192 analysis frame is 0.3x on both axes
        self.assertEqual(style_measure.det_box([100.0, 400.0, 160.0, 200.0, 0.9]), (30, 120, 48, 60))

    def test_tiny_box_keeps_one_pixel(self) -> None:
        self.assertEqual(style_measure.det_box([0.0, 0.0, 1.0, 1.0])[2:], (1, 1))

    def test_layout_state_by_face_centre(self) -> None:
        self.assertEqual(style_measure.layout_state(None), "graphic")
        self.assertEqual(style_measure.layout_state((30, 40, 48, 60)), "full_face")   # centre y 70/192 = 0.36
        self.assertEqual(style_measure.layout_state((30, 130, 40, 40)), "split")      # centre y 150/192 = 0.78
        # threshold: centre exactly at FULLFACE_YC counts as split
        bh = 20; y = style_measure.FULLFACE_YC * style_measure.H - bh / 2
        self.assertEqual(style_measure.layout_state((0, y, 10, bh)), "split")


class FakeDetector:
    """stands in for YuNet: one face box on the 360x640 detector frame, every frame"""

    def __init__(self, box: list[float]) -> None:
        self.box = box

    def detect(self, _frame):
        import numpy as np
        return 1, np.array([self.box + [0.9]], dtype=np.float32)


class FacePathTest(unittest.TestCase):
    """analyse() with a face: split state, tile top walk, face kept out of the change zone"""

    @classmethod
    def setUpClass(cls) -> None:
        import numpy as np
        cls.tmp = tempfile.TemporaryDirectory()
        video = Path(cls.tmp.name) / "split.mp4"
        # cream graphic on top, a dark tile from y=1200 to the bottom (the face tile background), 3 s
        ffmpeg("-f", "lavfi", "-i", "color=c=0xFAFAF8:s=1080x1920:r=30:d=3", "-f", "lavfi", "-i", "color=c=0x06101A:s=1080x720:r=30:d=3",
               "-filter_complex", "[0:v][1:v]overlay=0:1200,format=yuv420p[v]", "-map", "[v]", "-c:v", "libx264", str(video))
        # face 100x100 at (130, 470) on 360x640 -> (39, 141, 30, 30) on 108x192, centre y 0.81 -> split
        fake = (FakeDetector([130.0, 470.0, 100.0, 100.0]), np.zeros((12, 640, 360, 3), np.uint8))
        orig = style_measure.face_frames
        style_measure.face_frames = lambda _path: fake
        try:
            cls.r = style_measure.analyse(str(video))
        finally:
            style_measure.face_frames = orig

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def test_split_state_all_the_time(self) -> None:
        self.assertEqual(self.r["layout"]["share_of_time"]["split"], 1.0)
        self.assertEqual(self.r["layout"]["state_switches"], 0)

    def test_tile_top_found_at_the_tile_edge(self) -> None:
        self.assertAlmostEqual(self.r["split"]["tile_top_px"]["p50"], 1200, delta=20)
        self.assertAlmostEqual(self.r["split"]["graphic_h_frac"]["p50"], 0.625, delta=0.01)
        self.assertEqual(self.r["split"]["face_h_px"]["p50"], 300)

    def test_still_frame_has_no_changes_and_no_safe_zone(self) -> None:
        self.assertEqual(self.r["change_major"]["events"], 0)
        self.assertNotIn("safe_zone", self.r)


if __name__ == "__main__":
    unittest.main()
