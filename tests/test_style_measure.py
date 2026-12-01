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


class StyleMeasureTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        cls.video = Path(cls.tmp.name) / "short.mp4"
        make_short(cls.video)
        cls.r = style_measure.analyse(str(cls.video))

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


if __name__ == "__main__":
    unittest.main()
