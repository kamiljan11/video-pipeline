"""head_check.py fails a render whose head touches the frame edge (run_short.sh step, phase A 2026-12-05: it only printed)."""
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


class HeadCheckTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp())
        cls.v = cls.d / "v.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=360x640:d=3:r=10", "-pix_fmt", "yuv420p", str(cls.v)], check=True)

    def run_with_face(self, box, video=None, edl=None):
        det = mock.Mock()
        det.detect.return_value = (None, None if box is None else np.array([[*box, 0.9]], dtype=float))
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

    def test_no_face_in_any_frame_is_no_measure_not_a_pass(self):  # pg-review 2026-12-05: a broken model passed
        self.assertEqual(self.run_with_face(None), 2)

    def test_an_unreadable_video_with_broll_in_the_edl_is_no_pass(self):  # pg-review r2 code-1: skip non-empty hid it (rc 0)
        edl = self.d / "edl.json"
        edl.write_text('{"gfx_specs": null, "overlays": [], "broll": [{"at": 1, "dur": 2}]}')
        self.assertEqual(self.run_with_face((120, 250, 120, 120), video=self.d / "missing.mp4", edl=edl), 2)
        self.assertEqual(self.run_with_face((120, 250, 120, 120), edl=edl), 0)  # a readable one still passes


if __name__ == "__main__":
    unittest.main()
