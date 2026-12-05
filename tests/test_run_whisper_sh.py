"""run_whisper.sh: a GPU fallback keeps the later files on the CPU build; a failed file is FAILED and exit 1.

Run: cd ~/video-pipeline && python3 -m pytest -q tests/test_run_whisper_sh.py
"""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# a stand-in whisper_bin.py: logs VP_WHISPER, "falls back" on a.wav, fails on bad.wav, else writes the words file
FAKE = '''import os, sys
out = sys.argv[sys.argv.index("-of") + 1]; wav = sys.argv[-1]
print("VP_WHISPER=" + os.environ.get("VP_WHISPER", ""), file=sys.stderr)
if wav == "bad.wav": sys.exit(3)
if wav == "a.wav": print("whisper_bin: the GPU build failed (exit 1); running a.wav on the CPU build", file=sys.stderr)
open(out + ".json", "w").write("{}")
'''


@unittest.skipUnless(shutil.which("bash"), "no bash")
class RunWhisperSh(unittest.TestCase):
    def run_in(self, wavs: dict[str, int]) -> tuple[subprocess.CompletedProcess, Path]:
        d = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, d)
        (d / "bin").mkdir(); (d / "work").mkdir()
        shutil.copy(ROOT / "run_whisper.sh", d / "bin")
        (d / "bin" / "whisper_bin.py").write_text(FAKE)
        for name, size in wavs.items():  # the script takes the smallest first
            (d / "work" / name).write_bytes(b"x" * size)
        env = {k: v for k, v in os.environ.items() if k != "VP_WHISPER"}
        r = subprocess.run(["bash", str(d / "bin" / "run_whisper.sh"), str(d / "work")], capture_output=True, text=True,
                           check=False, env=env)
        return r, d / "work"

    def test_gpu_fallback_sticks_for_later_files(self):
        r, w = self.run_in({"a.wav": 1, "b.wav": 2})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("VP_WHISPER=\n", (w / "a.whisper.log").read_text())
        self.assertIn("VP_WHISPER=cpu", (w / "b.whisper.log").read_text())
        self.assertEqual((w / "whisper_times.log").read_text().splitlines()[-1], "ALL_DONE")

    def test_failed_file_is_named_and_exit_1(self):
        r, w = self.run_in({"bad.wav": 1, "b.wav": 2})
        self.assertEqual(r.returncode, 1)
        log = (w / "whisper_times.log").read_text()
        self.assertIn("FAILED bad", log)
        self.assertTrue(log.rstrip().endswith("FAILED_FILES bad"), log)
        self.assertTrue((w / "b.words.json").exists())


if __name__ == "__main__":
    unittest.main()
