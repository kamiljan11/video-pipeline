"""words_check: one comparison never mixes the GPU and CPU whisper builds (they differ in ~0.4 % of the words).

Run: cd ~/video-pipeline && python3 -m pytest -q tests/test_words_backend.py
"""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import whisper_bin  # after the repo root is on the path
import words_check as C


class BackendCacheTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.media = str(Path(self.tmp.name) / "rough.mkv"); Path(self.media).write_bytes(b"x")
        self.calls: list[tuple[str, str | None]] = []
        self.real = (C._whisper, whisper_bin.choice)
        C.USED.clear()

    def tearDown(self):
        C._whisper, whisper_bin.choice = self.real
        self.tmp.cleanup()

    def whisper(self, result_backend):
        def f(media, timeout=7200, backend=None):
            self.calls.append((media, backend))
            return [f"{backend}-word"], result_backend or backend
        return f

    def test_cache_is_kept_per_build(self):
        whisper_bin.choice = lambda *a, **k: "gpu"
        C._whisper = self.whisper(None)
        self.assertEqual(C.transcribe(self.media), ["gpu-word"])
        self.assertEqual(C.transcribe(self.media), ["gpu-word"])  # from the cache
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(C.transcribe(self.media, backend="cpu"), ["cpu-word"])  # the GPU cache is not the CPU's words
        self.assertEqual(len(self.calls), 2)
        self.assertTrue(Path(self.media + ".heard.txt").read_text().splitlines()[0].endswith(":cpu"))

    def test_old_cache_without_build_counts_as_cpu(self):
        st = Path(self.media).stat()
        Path(self.media + ".heard.txt").write_text(f"{st.st_size}:{int(st.st_mtime)}\nold words")
        C._whisper = self.whisper(None)
        whisper_bin.choice = lambda *a, **k: "cpu"
        self.assertEqual(C.transcribe(self.media), ["old", "words"])
        whisper_bin.choice = lambda *a, **k: "gpu"
        self.assertEqual(C.transcribe(self.media), ["gpu-word"])  # the GPU run does not read the CPU's old words
        self.assertEqual(C.USED[self.media], "gpu")

    def test_fallback_is_recorded(self):
        whisper_bin.choice = lambda *a, **k: "gpu"
        C._whisper = self.whisper("cpu")  # asked for the GPU, the run fell back
        C.transcribe(self.media)
        self.assertEqual(C.USED[self.media], "cpu")

    def test_sound_mode_redoes_both_on_cpu_when_builds_differ(self):
        final = str(Path(self.tmp.name) / "final.mp4"); Path(final).write_bytes(b"y")
        backends = {self.media: "gpu", final: "cpu"}  # the rough on the GPU, the film fell back to the CPU

        def f(media, timeout=7200, backend=None):
            self.calls.append((media, backend))
            return ["a", "b", "c"], backend if backend == "cpu" else backends[media]
        C._whisper = f
        whisper_bin.choice = lambda *a, **k: "gpu"
        self.assertEqual(C.main(["sound", self.media, final]), 0)
        # the rough again on the CPU; the film's CPU words come from its cache, not a third run
        self.assertEqual(self.calls, [(self.media, "gpu"), (final, "gpu"), (self.media, "cpu")])
        self.assertEqual((C.USED[self.media], C.USED[final]), ("cpu", "cpu"))


if __name__ == "__main__":
    unittest.main()
