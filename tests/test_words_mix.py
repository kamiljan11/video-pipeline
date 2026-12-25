"""words_check.py mix: the dip preflight before the picture (2026-12-07: 9.5 dB voice over the bed at 110.6 s)"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import words_check as w  # after the path insert: the scripts are not a package

SR = w.SR


def tone(seconds: float, db: float) -> np.ndarray:
    t = np.arange(int(seconds * SR)) / SR
    return (10 ** (db / 20) * np.sqrt(2) * np.sin(2 * np.pi * 220 * t)).astype(np.float32)


class Mix(unittest.TestCase):
    def setUp(self):
        self.voice = tone(10, -20)
        self.bed = tone(10, -35)  # 15 dB under the voice
        self.bed[int(6 * SR):int(7 * SR)] = tone(1, -28.5)[:SR]  # a dip too shallow: 8.5 dB at 6-7 s
        self.loc = {"times": [(1.0, 1.5), (6.2, 6.7), (8.0, 8.4)], "segments": [{"src": "A", "in": 0.0, "out": 10.0}]}

    def test_a_word_under_the_bed_is_named_with_its_time(self):
        bad, n = w.masked(self.voice, self.bed, self.loc)
        self.assertEqual(n, 3)
        self.assertEqual(len(bad), 1)
        self.assertAlmostEqual(bad[0][0], 8.5, delta=0.3)
        self.assertAlmostEqual(bad[0][1], 6.2, delta=0.2)

    def test_mix_exit_codes(self):
        with mock.patch.object(w, "plan_times", return_value=self.loc), mock.patch.object(w, "stems", return_value=(self.voice, self.bed)):
            self.assertEqual(w.mix(Path("a.json"), Path("edl_x.txt")), 1)
        clean = tone(10, -35)
        with mock.patch.object(w, "plan_times", return_value=self.loc), mock.patch.object(w, "stems", return_value=(self.voice, clean)):
            self.assertEqual(w.mix(Path("a.json"), Path("edl_x.txt")), 0)
        with mock.patch.object(w, "plan_times", return_value=None):
            self.assertEqual(w.mix(Path("a.json"), Path("edl_x.txt")), 0)  # a preview without a plan: not measured
        with mock.patch.object(w, "plan_times", return_value=self.loc), mock.patch.object(w, "stems", return_value=None):
            self.assertEqual(w.mix(Path("a.json"), Path("edl_x.txt")), 1)  # could not measure = fail, never a silent pass

    def test_the_voice_alone_passes_and_another_shape_still_fails(self):
        voice = ["ffmpeg", "-y", "-i", "rough.mkv", "-filter_complex",
                 "[0:a]highpass=f=70,loudnorm=I=-14:TP=-1.0:LRA=9,asetpts=N/SR/TB[a]", "-map", "[a]", "out.m4a"]
        with tempfile.TemporaryDirectory() as d:
            a = Path(d, "assemble.audio.args.json")
            a.write_text(json.dumps({"audio": voice}))
            self.assertTrue(w.no_bed(a))
            with mock.patch.object(w, "plan_times", return_value=self.loc), mock.patch.object(w, "stems") as st:
                self.assertEqual(w.mix(a, Path("edl_x.txt")), 0)
                st.assert_not_called()
            odd = voice[:4] + ["-i", "music.wav"] + voice[4:5] + ["[0:a][1:a]amix=inputs=2[a]"] + voice[6:]
            a.write_text(json.dumps({"audio": odd}))
            self.assertFalse(w.no_bed(a))
            with mock.patch.object(w, "plan_times", return_value=self.loc):
                self.assertEqual(w.mix(a, Path("edl_x.txt")), 1)  # unknown shape: stems cannot split it, never a silent pass
            for audio in (voice[:5] + ["[0:a]amix=inputs=1[a]"] + voice[6:],  # one input but a mix: not the voice alone
                          voice[:4] + ["-i", "m.wav", "-i", "s.wav"] + voice[4:]):  # three inputs (voice, music, sfx)
                a.write_text(json.dumps({"audio": audio}))
                self.assertFalse(w.no_bed(a), audio)
            for bad in ("{", json.dumps({"audio": ["ffmpeg", "-i", "x"]}), json.dumps({})):  # broken / no graph / no audio
                a.write_text(bad)
                self.assertFalse(w.no_bed(a), bad)
            self.assertFalse(w.no_bed(Path(d, "missing.json")))

    def test_the_voice_alone_gives_stems_with_a_silent_bed(self):
        """sound mode on a voice-only film (2026-12-17: 128 mishearings in a 2 h film stayed FAIL because
        stems() refused the graph as 'unknown mix'): the voice is the graph's own output, the bed is silence"""
        import subprocess
        with tempfile.TemporaryDirectory() as d:
            src = Path(d, "v.wav")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=220:d=2", "-ar", "48000", str(src)], check=True)
            a = Path(d, "assemble.audio.args.json")
            a.write_text(json.dumps({"audio": ["ffmpeg", "-v", "error", "-y", "-i", str(src), "-filter_complex",
                                               "[0:a]highpass=f=70,aresample=48000[a]", "-map", "[a]", str(Path(d, "out.m4a"))]}))
            st = w.stems(a)
            assert st is not None
            voice, bed = st
            self.assertGreater(len(voice), int(1.5 * w.SR))
            self.assertEqual(len(voice), len(bed))
            self.assertEqual(float(np.abs(bed).max()), 0.0)
            snr = w.voice_over_bed(voice, bed, 0.2, 1.5)
            assert snr is not None
            self.assertGreater(snr, w.MASK_DB)  # nothing masks a word
            silent = np.zeros_like(voice)
            self.assertIsNone(w.voice_over_bed(silent, bed, 0.2, 1.5))  # a word that is gone: no speech, still a problem


if __name__ == "__main__":
    unittest.main()
