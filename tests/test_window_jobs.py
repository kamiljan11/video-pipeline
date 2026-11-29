"""assemble.py VP_WINDOW_JOBS: windows made at once give the same picture, frame for frame, as one by one.

Run: cd ~/video-pipeline && python3 -m pytest -q tests/test_window_jobs.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def frame_hash(f: Path) -> str:
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-map", "0:v", "-f", "md5", "-"], capture_output=True, text=True,
                       check=True)
    return r.stdout.strip()


@unittest.skipUnless(shutil.which("ffmpeg"), "no ffmpeg")
class WindowJobs(unittest.TestCase):
    def test_parallel_windows_same_picture_as_one_by_one(self):
        d = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, d)
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=4", "-f", "lavfi", "-i", "sine=d=4",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(d / "src.mp4")], check=True)
        edl = {"sources": {"A": str(d / "src.mp4")}, "segments": [{"src": "A", "in": 0.0, "out": 4.0}], "w": 320, "h": 180,
               "src_w": 320, "src_h": 180, "out_name": "final.mp4", "seg_exact": True}
        (d / "edl.json").write_text(json.dumps(edl))
        got = {}
        for jobs in ("1", "3"):
            o = d / f"out{jobs}"; o.mkdir()
            env = {**os.environ, "VP_CHUNK_S": "1", "VP_WINDOW_JOBS": jobs, "VP_ENCODER": "x264"}
            r = subprocess.run([sys.executable, str(ROOT / "assemble.py"), str(d / "edl.json"), str(o)], capture_output=True,
                               text=True, check=False, env=env)
            self.assertEqual(r.returncode, 0, r.stderr[-1500:])
            self.assertEqual(r.stdout.count("assemble: window "), 4, r.stdout)  # 4 windows of 1 s, each made once
            self.assertFalse(list((o / "chunks").glob("*.part.mkv")))
            got[jobs] = frame_hash(o / "final.mp4")
        self.assertEqual(got["1"], got["3"])

    def test_jobs_value(self):
        import chunks
        self.assertEqual([chunks.jobs(v) for v in (None, "", "1", "4", "0", "-3", "99", "x")],
                         [chunks.DEFAULT_JOBS, chunks.DEFAULT_JOBS, 1, 4, 1, 1, 4, chunks.DEFAULT_JOBS])


if __name__ == "__main__":
    unittest.main()
