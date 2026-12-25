"""short_shots.py: a shot of one frame between two cuts fails (Kamil 2026-12-24: a card one frame off its face box)."""
import unittest
from pathlib import Path

import numpy as np

import framing
import short_shots


def film(*shots):
    """frames: each shot (grey level, frames) a flat picture"""
    return np.concatenate([np.full((n, 96, 54), g, np.uint8) for g, n in shots])


class ShortShotsTest(unittest.TestCase):
    def test_one_frame_card_without_the_person_fails(self):
        # face (40) -> 1 frame of card alone (200) -> card with the head (120): the way in
        assert short_shots.short_shots(film((40, 60), (200, 1), (120, 60))) == [(2.0, 1)]


    def test_two_heads_frame_at_the_exit_fails(self):
        # card with head (120) -> 1 frame full face + cut-out (70) -> full face (40): the way out
        assert short_shots.short_shots(film((120, 90), (70, 1), (40, 30))) == [(3.0, 1)]


    def test_clean_cuts_pass(self):
        assert short_shots.short_shots(film((40, 60), (200, 45), (40, 30), (120, 90))) == []


    def test_eleven_frames_pass_ten_fail(self):
        assert short_shots.short_shots(film((40, 30), (200, 11), (40, 30))) == []
        assert short_shots.short_shots(film((40, 30), (200, 10), (40, 30))) == [(1.0, 10)]


    def test_card_window_is_the_captions_frames(self):
        # 9.483 s = frame 284.49: the card, its box and the head all start on 285 and end before 423 (at + dur = 14.073 s)
        assert framing.card_frames_window(9.483, 4.59) == (285, 423)
        assert framing.card_frames_window(0.0, 4.53) == (0, 136)
        assert framing.card_frames_window(10.0, 1.0) == (300, 330)  # on the grid: exactly dur * fps frames
        a, b = framing.card_frames_window(4.483, 5.05)
        assert all(4.483 <= f / 30 < 4.483 + 5.05 for f in (a, b - 1)) and not (4.483 <= (a - 1) / 30) and not (b / 30 < 9.533)

    def test_main_exit_codes(self):
        """the gate's entry point: a clean film 0, a one-frame shot 1, an unreadable file 2 (nothing measured)"""
        import subprocess
        import tempfile
        d = Path(tempfile.mkdtemp(prefix="short-shots-"))

        def film(name: str, graph: str) -> str:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", graph, "-pix_fmt", "yuv420p", str(d / name)], check=True)
            return str(d / name)
        clean = film("clean.mp4", "color=c=black:s=96x54:r=30:d=2")
        flash = film("flash.mp4", "color=c=black:s=96x54:r=30:d=2,drawbox=c=white:t=fill:enable='between(n,30,30)'"
                                  ",drawbox=c=gray:t=fill:enable='gte(n,31)'")
        self.assertEqual(short_shots.main(["x", clean]), 0)
        self.assertEqual(short_shots.main(["x", flash]), 1)
        self.assertEqual(short_shots.main(["x", str(d / "missing.mp4")]), 2)


if __name__ == "__main__":
    unittest.main()
