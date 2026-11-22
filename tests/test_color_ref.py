"""color_ref.py: the wall behind the people keeps its colour while the phone changes exposure and white balance
(Kamil 2026-11-22: "tutaj sie paleta barw zmienia to blad 2:02")."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import color_ref as cr


class Gains(unittest.TestCase):
    def test_a_drift_is_taken_back_to_the_median(self):
        m = np.array([[150.0, 150.0, 140.0]] * 20 + [[160.0, 150.0, 135.0]] * 20)  # exposure + white balance move
        g = cr.gains(m, sample=5, smooth_s=1.0, max_gain=0.12)
        fixed = cr.smooth(m, 5) * g
        ref = np.median(m, axis=0)
        self.assertTrue(np.allclose(fixed[2:-2], ref, atol=0.6))  # the edges of the running window aside

    def test_a_hand_through_the_box_for_a_moment_does_not_count(self):
        m = np.array([[150.0, 150.0, 140.0]] * 30); m[15] = [40.0, 40.0, 40.0]
        g = cr.gains(m, sample=5, smooth_s=1.0, max_gain=0.12)
        self.assertTrue(np.allclose(g, 1.0, atol=0.01))

    def test_gains_are_clamped(self):
        m = np.array([[150.0] * 3] * 10 + [[50.0] * 3] * 30)
        self.assertLessEqual(cr.gains(m, 5, 1.0, 0.12).max(), 1.12 + 1e-9)

    def test_commands_step_the_gains_through_the_piece(self):
        g = {"t": [0.0, 10.0], "gain": [[1.0, 1.0, 1.0], [1.1, 1.0, 0.9]]}
        first, text = cr.commands(g, 5.0, 1.0)
        self.assertEqual([round(x, 3) for x in first], [1.05, 1.0, 0.95])
        lines = text.strip().splitlines()
        self.assertEqual(len(lines), 5)
        self.assertTrue(lines[-1].startswith("1.00 colorchannelmixer rr 1.0600, colorchannelmixer gg 1.0000, colorchannelmixer bb 0.9400;"))

    def test_the_config_is_checked(self):
        d = Path(tempfile.mkdtemp()) / "c.json"
        d.write_text(json.dumps({"box": [0.5, 0, 0.4, 0.1], "sample": 5, "smooth_s": 1, "max_gain": 0.1}))
        with self.assertRaises(SystemExit): cr.load_cfg(d)
        self.assertEqual(cr.load_cfg()["box"][1], 0.0)


class OnAClip(unittest.TestCase):
    def test_a_clip_whose_exposure_climbs_comes_out_even(self):
        """a grey frame that brightens 20 % over 4 s: measured, then played through the piece's sendcmd + colorchannelmixer"""
        d = Path(tempfile.mkdtemp()); src = d / "ramp.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x808080:s=160x90:r=30:d=6",
                        "-vf", "eq=brightness='0.08*min(max(t-1,0),4)/4':eval=frame", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", str(src)], check=True)
        g = cr.measure(src, {"box": [0.0, 0.0, 1.0, 0.2], "sample": 5, "smooth_s": 0.6, "max_gain": 0.3})
        first, text = cr.commands(g, 0.0, 6.0)
        (d / "c.cmd").write_text(text)
        out = subprocess.run(["ffmpeg", "-v", "error", "-i", str(src), "-vf",
                              f"sendcmd=f='{d / 'c.cmd'}',colorchannelmixer=rr={first[0]}:gg={first[1]}:bb={first[2]},fps=5,scale=16:9",
                              "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
        before = subprocess.run(["ffmpeg", "-v", "error", "-i", str(src), "-vf", "fps=5,scale=16:9", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                                capture_output=True, check=True).stdout
        a = np.frombuffer(out, np.uint8).reshape(-1, 144).mean(axis=1)[1:-1]
        b = np.frombuffer(before, np.uint8).reshape(-1, 144).mean(axis=1)[1:-1]
        self.assertGreater(b.max() - b.min(), 15)  # the recording climbs
        self.assertLess(a.max() - a.min(), 0.4 * (b.max() - b.min()))  # held: most of the climb taken back


if __name__ == "__main__":
    unittest.main()
