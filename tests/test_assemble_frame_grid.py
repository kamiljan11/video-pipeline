"""assemble.py puts a card and a b-roll clip on whole output frames (2026-12-24: a card off the frame grid showed one frame
without the person, a clip that ends on a card's start ran one frame into it). Real render, needs ffmpeg (about 10 s).

  python3 -m pytest -q tests/test_assemble_frame_grid.py
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import edl_guard
import framing

W, H, DUR, FPS = 160, 90, 2.0, 30
BROLL_AT, BROLL_DUR = 0.215, 0.5  # off the grid: frames 7..21
CARD_AT, CARD_DUR = BROLL_AT + BROLL_DUR, 0.5  # starts where the clip ends: frames 22..36


def ffmpeg(*args: str) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


class FrameGridTest(unittest.TestCase):
    CARD_FILE_FRAMES = 15  # the card file fills its 15-frame window exactly

    @classmethod
    def setUpClass(cls):
        t = cls.tmp = Path(tempfile.mkdtemp(prefix="frame-grid-"))
        ffmpeg("-f", "lavfi", "-i", f"color=c=black:s={W}x{H}:r={FPS}:d={DUR}", "-f", "lavfi", "-i", f"sine=f=220:d={DUR}",
               "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(t / "src.mp4"))
        ffmpeg("-f", "lavfi", "-i", f"color=c=red:s={W}x{H}:r={FPS}:d=1", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(t / "red.mp4"))
        ffmpeg("-f", "lavfi", "-i", f"color=c=blue:s={W}x{H}:r={FPS}:d={cls.CARD_FILE_FRAMES / FPS}", "-c:v", "qtrle", "-pix_fmt", "argb", str(t / "card.mov"))
        ffmpeg("-f", "lavfi", "-i", f"sine=f=440:d={DUR + 1}", "-ac", "2", str(t / "music.wav"))
        ffmpeg("-f", "lavfi", "-i", f"anullsrc=r=48000:cl=stereo:d={DUR + 1}", str(t / "sfx.wav"))
        edl = {"sources": {"A": str(t / "src.mp4")}, "segments": [{"src": "A", "in": 0.0, "out": DUR}], "w": W, "h": H,
               "src_w": W, "src_h": H, "out_name": "final.mp4", "seg_exact": True,
               "overlays": [{"id": "c", "file": str(t / "card.mov"), "at": CARD_AT, "dur": CARD_DUR}],
               "broll": [{"id": "b", "file": str(t / "red.mp4"), "at": BROLL_AT, "dur": BROLL_DUR, "ss": 0.0}]}
        assert edl_guard.problems(edl) == [], edl_guard.problems(edl)
        (t / "edl.json").write_text(json.dumps(edl))
        r = subprocess.run([sys.executable, str(ROOT / "assemble.py"), str(t / "edl.json"), str(t)], capture_output=True, text=True,
                           check=False)
        assert r.returncode == 0, r.stderr[-2000:]
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(t / "final.mp4"), "-vf", "crop=8:8:76:40,scale=1:1", "-pix_fmt",
                              "rgb24", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
        cls.colours = [tuple(raw[i:i + 3]) for i in range(0, len(raw), 3)]

    def kind(self, n: int) -> str:
        r, g, b = self.colours[n]
        return "red" if r > 150 and b < 80 else "blue" if b > 150 and r < 80 else "black" if max(r, g, b) < 40 else f"other{(r, g, b)}"

    def test_clip_and_card_sit_on_their_own_frames_with_no_frame_between(self):
        b0, b1 = framing.card_frames_window(BROLL_AT, BROLL_DUR, FPS)
        c0, c1 = framing.card_frames_window(CARD_AT, CARD_DUR, FPS)
        self.assertEqual((b1, c0), (22, 22))  # the clip ends on the card's first frame: one cut
        got = [self.kind(n) for n in range(b0 - 1, c1 + 1)]
        want = ["black"] + ["red"] * (b1 - b0) + ["blue"] * (c1 - c0) + ["black"]
        self.assertEqual(got, want)


class ShortCardFileTest(FrameGridTest):
    """the card file is one frame shorter than its window (274 for 275 in a real film): it is padded with its last frame"""
    CARD_FILE_FRAMES = 14


class LongCardFileTest(FrameGridTest):
    """the card file is one frame longer than its window: it is cut on the window's last frame, not shown one frame longer"""
    CARD_FILE_FRAMES = 16


class FramesBetweenTest(unittest.TestCase):
    def test_enable_covers_exactly_the_cards_frames(self):
        self.assertEqual(framing.frames_between(9.483, 4.59, 0.0, 30, ""), "between(t,9.4833,14.0833)")  # frames 285..422
        self.assertEqual(framing.frames_between(9.483, 4.59, 0.18, 30, ""), "between(t,9.4833,13.9167)")  # 5 frames earlier


if __name__ == "__main__":
    unittest.main()
