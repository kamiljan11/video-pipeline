"""loudness_check.py: the render at -14 +- 1 LUFS with a true peak <= -1 dBTP (ref lesson R58, phase A 2026-12-05)."""
import subprocess
import tempfile
import unittest
from pathlib import Path

import loudness_check


class LoudnessCheckTest(unittest.TestCase):
    def test_band_and_peak(self):
        self.assertEqual(loudness_check.problems(-14.4, -2.0), [])
        self.assertIn("want -14 +- 1", loudness_check.problems(-18.0, -2.0)[0])
        self.assertIn("true peak", loudness_check.problems(-14.0, -0.2)[0])

    def test_a_quiet_render_fails_and_no_audio_cannot_be_measured(self):
        d = Path(tempfile.mkdtemp())
        quiet = d / "q.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=f=440:d=4", "-af", "volume=-30dB", str(quiet)], check=True)
        self.assertEqual(loudness_check.main([str(quiet)]), 1)
        self.assertEqual(loudness_check.main([str(d / "missing.wav")]), 2)
        self.assertEqual(loudness_check.main([]), 2)


if __name__ == "__main__":
    unittest.main()
