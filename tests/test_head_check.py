"""head_check.py fails a render whose head touches the frame edge (run_short.sh step, phase A 2026-12-05: it only printed)."""
import io
import json
import runpy
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def row(box, score=0.9):
    """a YuNet row (box, 5 landmarks, score) for a box: eyes, nose and mouth at YuNet's median places in the box (10 good
    finished films, 2026-12-19: 0.367, 0.568, 0.733 of its height), so head_measure.head_top = y - 0.317 h"""
    x, y, w, h = box
    eye, nose, mouth = y + 0.367 * h, y + 0.568 * h, y + 0.733 * h
    return [x, y, w, h, x + 0.3 * w, eye, x + 0.7 * w, eye, x + 0.5 * w, nose, x + 0.35 * w, mouth, x + 0.65 * w, mouth, score]


class HeadCheckTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp())
        cls.v = cls.d / "v.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=360x640:d=3:r=10", "-pix_fmt", "yuv420p", str(cls.v)], check=True)

    def run_with_face(self, box, video=None, edl=None, boxes=None):
        """boxes: one box per detector call in call order (then the last one), instead of the same box for every frame"""
        det = mock.Mock()
        det.detect.return_value = (None, None if box is None else np.array([row(box)], dtype=float))
        if boxes:
            seq = [(None, np.array([row(b)], dtype=float)) for b in boxes]
            det.detect.side_effect = lambda _img: seq.pop(0) if len(seq) > 1 else seq[0]
        argv = ["head_check.py", str(video or self.v), *([str(edl)] if edl else [])]
        with mock.patch("cv2.FaceDetectorYN", mock.Mock(create=mock.Mock(return_value=det))), mock.patch.object(sys, "argv", argv):
            try:
                runpy.run_path(str(ROOT / "head_check.py"), run_name="__main__")
            except SystemExit as e:
                return e.code
        return None

    def test_a_head_at_the_edge_fails(self):
        self.assertEqual(self.run_with_face((2, 200, 120, 120)), 1)  # x 2 px of 360: the hair is out of the frame

    def test_a_head_inside_passes(self):
        self.assertEqual(self.run_with_face((120, 250, 120, 120)), 0)

    def test_the_head_top_is_the_landmark_head_top(self):  # a box grown by 0.45 h failed a head that was not cut
        self.assertEqual(self.run_with_face((120, 40, 120, 120)), 1)  # head top 40 - 38 = 2 px of 640 (< 1.5 % = 9.6)
        self.assertEqual(self.run_with_face((120, 60, 120, 120)), 0)  # 22 px: the old box grow (60 - 54 = 6 px) failed it

    def test_one_frame_dip_of_the_head_top_is_judged_on_its_0_3_s_run(self):  # the 1.5 s grid re-measures +-0.1 s
        # the first sampled frame (0.5 s) reads 2 px, its neighbours re-measured after the grid read 212 px: mean passes
        self.assertEqual(self.run_with_face(None, boxes=[(120, 40, 120, 120), (120, 250, 120, 120)]), 0)
        # held over the run (every frame 2 px): fails
        self.assertEqual(self.run_with_face(None, boxes=[(120, 40, 120, 120)]), 1)

    def test_head_top_neighbours_feed_only_the_run_not_the_side_edge_rule(self):
        # 0.5 s reads a 2 px head top, 2.0 s is fine, the re-measured neighbours 0.4/0.6 s have the head at the side edge:
        # they are measured for the head-top run only (not sampled frames), so the short passes
        self.assertEqual(self.run_with_face(None, boxes=[(120, 40, 120, 120), (120, 250, 120, 120), (2, 250, 120, 120)]), 0)

    def test_a_chin_on_the_bottom_edge_of_a_vertical_film_fails(self):  # Kamil 2026-12-13 "za nisko jest ta broda"
        self.assertEqual(self.run_with_face((120, 450, 120, 185)), 1)  # chin at 635 of 640: 5 px
        self.assertEqual(self.run_with_face((120, 450, 120, 160)), 0)  # chin at 610: 30 px of 640 = 90 of 1920

    def test_a_split_card_with_a_face_tile_is_measured_not_skipped(self):  # split cards hid the chin
        specs = self.d / "specs.json"
        specs.write_text('[{"id": "c", "type": "scene", "layout": "split_full", "face_box": [90, 1400, 900, 520]}, {"id": "e", "type": "end"}]')
        edl = self.d / "edl_split.json"
        edl.write_text(json.dumps({"gfx_specs": str(specs), "overlays": [{"id": "c", "at": 0, "dur": 3}], "broll": []}))
        self.assertEqual(self.run_with_face((120, 450, 120, 185), edl=edl), 1)  # chin 5 px over the bottom, under a split card
        edl.write_text(json.dumps({"gfx_specs": str(specs), "overlays": [{"id": "e", "at": 0, "dur": 3}], "broll": []}))
        self.assertEqual(self.run_with_face((120, 450, 120, 185), edl=edl), 0)  # a full end card over all of it: skipped, as before

    def test_no_face_in_any_frame_is_no_measure_not_a_pass(self):  # pg-review 2026-12-05: a broken model passed
        self.assertEqual(self.run_with_face(None), 2)

    def test_an_unreadable_video_with_broll_in_the_edl_is_no_pass(self):  # pg-review r2 code-1: skip non-empty hid it (rc 0)
        edl = self.d / "edl.json"
        edl.write_text('{"gfx_specs": null, "overlays": [], "broll": [{"at": 1, "dur": 2}]}')
        self.assertEqual(self.run_with_face((120, 250, 120, 120), video=self.d / "missing.mp4", edl=edl), 2)
        self.assertEqual(self.run_with_face((120, 250, 120, 120), edl=edl), 0)  # a readable one still passes


class SplitTileTest(unittest.TestCase):
    """the split tile branch (tile_head's shared landmark chin) on a render of the test size, with a fake detector: the whole
    frame sees a face, the tile crop sees `air` px of chin air or nothing"""

    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp())
        cls.v = cls.d / "v.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=360x640:d=3:r=30", "-pix_fmt", "yuv420p", str(cls.v)], check=True)
        specs = cls.d / "specs.json"
        specs.write_text('[{"id": "c", "type": "scene", "layout": "split_full", "face_box": [90, 1400, 900, 520]}]')
        cls.edl = cls.d / "edl.json"
        cls.edl.write_text(json.dumps({"gfx_specs": str(specs), "vertical": True, "broll": [], "overlays": [
            {"id": "c", "at": 0.0, "dur": 3.0, "split": True, "face_box": [90, 1400, 900, 520], "breakout": 370}]}))

    def run_tile(self, air):
        sys.path.insert(0, str(ROOT))
        import head_measure
        head_measure._DETS.clear()
        _x0, y0, _w, h = head_measure.tall_box({"face_box": [90, 1400, 900, 520], "breakout": 370})
        eye = 1500.0
        mouth = (1920 - (air or 0) + head_measure.K_CHIN * eye) / (1 + head_measure.K_CHIN)

        def create(_model, _cfg, size, _score):
            det = mock.Mock()
            if tuple(size) == (360, 640):  # the whole frame: a face well inside
                det.detect.return_value = (None, np.array([row((120, 250, 120, 120))], dtype=float))
            elif air is None:
                det.detect.return_value = (None, None)
            else:
                sy = size[1] / h
                e, m = (eye - y0) * sy, (mouth - y0) * sy
                det.detect.return_value = (None, np.array([[10, e - 20, 50, 80, 20, e, 40, e, 30, (e + m) / 2, 22, m, 38, m, 0.9]], dtype=float))
            return det
        out = io.StringIO()
        argv = ["head_check.py", str(self.v), str(self.edl)]
        with mock.patch("cv2.FaceDetectorYN", mock.Mock(create=create)), mock.patch.object(sys, "argv", argv), redirect_stdout(out):
            try:
                runpy.run_path(str(ROOT / "head_check.py"), run_name="__main__")
                code = None
            except SystemExit as e:
                code = e.code
            finally:
                head_measure._DETS.clear()  # the fake detectors must not stay cached for later tests
        return code, out.getvalue()

    def test_chin_under_60_px_in_the_tile_fails(self):
        code, out = self.run_tile(40)
        self.assertEqual(code, 1)
        self.assertIn("HEADCHIN render c 40.0", out)

    def test_chin_in_the_grey_zone_passes_with_a_grey_line(self):
        code, out = self.run_tile(64)
        self.assertEqual(code, 0)
        self.assertIn("GREY", out)

    def test_chin_with_air_passes(self):
        code, out = self.run_tile(100)
        self.assertEqual(code, 0)
        self.assertIn(" ok", out)

    def test_no_face_in_the_tile_is_no_measure_not_a_pass(self):
        code, out = self.run_tile(None)
        self.assertEqual(code, 2)
        self.assertIn("nothing measured", out)

if __name__ == "__main__":
    unittest.main()
