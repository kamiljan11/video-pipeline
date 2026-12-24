"""whisper_bin.py: GPU build when there, CPU build otherwise, and a failed GPU run redone on the CPU.

Run: cd ~/video-pipeline && python3 -m pytest -q tests/test_whisper_bin.py
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import whisper_bin as WB  # after the repo root is on the path


def fake(path: Path, body: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/bash\n" + body + "\n")
    path.chmod(0o755)
    return path


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        self.node = d / "renderD128"; self.node.touch()
        self.saved = (WB.CPU_BIN, WB.GPU_BIN, WB.RENDER_NODE, WB._gpu_failed)
        WB.CPU_BIN = fake(d / "cpu/whisper-cli", 'echo "cpu $*"')
        WB.GPU_BIN = d / "gpu/whisper-cli"
        WB.RENDER_NODE = self.node
        WB._gpu_failed = False

    def tearDown(self):
        WB.CPU_BIN, WB.GPU_BIN, WB.RENDER_NODE, WB._gpu_failed = self.saved
        self.tmp.cleanup()


class ChoiceTest(Base):
    def test_auto_without_gpu_build_is_cpu(self):
        self.assertEqual(WB.choice({}, gpu_bin=WB.GPU_BIN, node=self.node), "cpu")

    def test_auto_with_gpu_build_and_node_is_gpu(self):
        fake(WB.GPU_BIN, "exit 0")
        self.assertEqual(WB.choice({}, gpu_bin=WB.GPU_BIN, node=self.node), "gpu")

    def test_auto_without_render_node_is_cpu(self):
        fake(WB.GPU_BIN, "exit 0")
        self.assertEqual(WB.choice({}, gpu_bin=WB.GPU_BIN, node=self.node.parent / "none"), "cpu")

    def test_cpu_mode_wins_over_a_gpu_build(self):
        fake(WB.GPU_BIN, "exit 0")
        self.assertEqual(WB.choice({"VP_WHISPER": "cpu"}, gpu_bin=WB.GPU_BIN, node=self.node), "cpu")

    def test_gpu_mode_without_build_falls_to_cpu(self):
        self.assertEqual(WB.choice({"VP_WHISPER": "gpu"}, gpu_bin=WB.GPU_BIN, node=self.node), "cpu")

    def test_unknown_mode_is_cpu(self):
        fake(WB.GPU_BIN, "exit 0")
        self.assertEqual(WB.choice({"VP_WHISPER": "cuda"}, gpu_bin=WB.GPU_BIN, node=self.node), "cpu")


class RunTest(Base):
    def test_command_adds_model_language_and_threads(self):
        cmd = WB.command("cpu", ["-nt", "a.wav"])
        self.assertEqual(cmd[0], str(WB.CPU_BIN))
        self.assertEqual(cmd[1:5], ["-m", str(WB.MODEL), "-l", "pl"])
        self.assertEqual(cmd[5], "-t")
        self.assertEqual(cmd[-2:], ["-nt", "a.wav"])

    def test_gpu_success_is_reported_as_gpu(self):
        fake(WB.GPU_BIN, 'echo "gpu $*"')
        p, used = WB.run(["x.wav"], backend="gpu", capture_output=True, text=True)
        self.assertEqual((used, p.returncode), ("gpu", 0))
        self.assertTrue(p.stdout.startswith("gpu "))

    def test_gpu_failure_reruns_on_cpu_and_sticks(self):
        fake(WB.GPU_BIN, "exit 3")
        p, used = WB.run(["x.wav"], backend="gpu", capture_output=True, text=True, check=True)
        self.assertEqual(used, "cpu")
        self.assertTrue(p.stdout.startswith("cpu "))
        fake(WB.GPU_BIN, 'echo "gpu $*"')  # healthy again: the process still stays on the CPU build
        self.assertEqual(WB.choice({}, gpu_bin=WB.GPU_BIN, node=self.node), "cpu")

    def test_gpu_timeout_reruns_on_cpu(self):
        fake(WB.GPU_BIN, "sleep 5")
        _, used = WB.run(["x.wav"], backend="gpu", capture_output=True, timeout=1)
        self.assertEqual(used, "cpu")

    def test_cpu_failure_raises_with_check(self):
        WB.CPU_BIN = fake(WB.CPU_BIN, "exit 2")
        with self.assertRaises(subprocess.CalledProcessError):
            WB.run(["x.wav"], backend="cpu", capture_output=True, check=True)

    def test_cpu_failure_without_check_returns_the_code(self):
        WB.CPU_BIN = fake(WB.CPU_BIN, "exit 2")
        p, used = WB.run(["x.wav"], backend="cpu", capture_output=True)
        self.assertEqual((used, p.returncode), ("cpu", 2))


class CallSitesTest(unittest.TestCase):
    def test_no_caller_names_a_whisper_build(self):
        """one place picks the build: a hard-coded path would skip the GPU and its CPU fallback"""
        for name in ["chunked_whisper.py", "words_check.py", "retake_check.py", "verify_cut.py", "spot_check.py", "run_whisper.sh"]:
            self.assertNotIn("build/bin/whisper-cli", (ROOT / name).read_text(), name)


if __name__ == "__main__":
    unittest.main()


def test_threads_follow_the_load():
    """2026-12-23: 24 threads at load 73 stalled for 37 min on 57 s of audio"""
    import whisper_bin
    assert whisper_bin.threads(whisper_bin.BUSY_LOAD + 1) == min(whisper_bin.BUSY_THREADS, whisper_bin.heavy_threads())
    assert whisper_bin.threads(0.5) == whisper_bin.heavy_threads()
