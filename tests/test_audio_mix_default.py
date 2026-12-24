"""audio_mix: a plan without music_db gets -18 dB in a short (Kamil 2026-12-24 "za glosno muzyke dajemy w shortach") and keeps
-13 dB in the long (its music_check range stays 14-28 dB)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import audio_mix


def bed(w: int, h: int) -> str:
    parts = audio_mix.graph({"w": w, "h": h, "music": "m.wav", "sfx": "s.wav"}, "r.mkv", "o.mp4", 0.0)
    return next(s for part in parts for s in part if "volume=" in s and "[mu]" in s)


class MusicDefaultTest(unittest.TestCase):
    def test_short_default_is_quieter_than_the_long(self):
        assert "volume=-18dB" in bed(1080, 1920)
        assert "volume=-13dB" in bed(1920, 1080)


if __name__ == "__main__":
    unittest.main()
