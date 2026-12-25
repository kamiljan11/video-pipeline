"""style_precheck.py: the picture of the test render, made on the processor and judged by style_diff before the music exists; and the two
places where assemble.py can stop (ASM_UNTIL)."""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import style_precheck as S


class WhereAssembleStops(unittest.TestCase):
    """a typo and a picture with nowhere to go are refused before any ffmpeg starts"""

    def asm(self, **env: str) -> subprocess.CompletedProcess:
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "edl.json").write_text(json.dumps({"sources": {"A": "/nonexistent.mp4"}, "segments": []}))
            e = {k: v for k, v in os.environ.items() if k not in ("ASM_UNTIL", "ASM_PICTURE_DIR")}
            return subprocess.run([sys.executable, str(ROOT / "assemble.py"), "edl.json", ".", "--dry"], cwd=td, capture_output=True,
                                  text=True, timeout=60, check=False, env={**e, **env})

    def test_a_stop_nobody_knows_is_refused(self):
        r = self.asm(ASM_UNTIL="pictures")
        self.assertNotEqual(r.returncode, 0); self.assertIn("only 'breakout' and 'picture' are known", r.stderr)

    def test_a_picture_needs_its_folder_and_the_folder_a_picture(self):
        for env in ({"ASM_UNTIL": "picture"}, {"ASM_PICTURE_DIR": "/tmp/x"}, {"ASM_UNTIL": "breakout", "ASM_PICTURE_DIR": "/tmp/x"}):
            r = self.asm(**env)
            self.assertNotEqual(r.returncode, 0, env); self.assertIn("go together", r.stderr, env)


@unittest.skipUnless(shutil.which("ffmpeg"), "no ffmpeg")
class WhatEachStopLeaves(unittest.TestCase):
    """a small film run up to each stop: what it makes, and that the film's own files stay as they were"""

    def run_to(self, stop: str, **edl) -> Path:
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); w = Path(d.name)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=160x96:r=30:d=4", "-f", "lavfi", "-i", "sine=f=220:d=4", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
                        "-shortest", str(w / "src.mp4")], check=True)
        (w / "edl.json").write_text(json.dumps({"sources": {"A": str(w / "src.mp4")}, "segments": [{"src": "A", "in": 0.0, "out": 3.9}], "w": 160, "h": 96, "src_w": 160, "src_h": 96,
                                                "out_name": "film.mp4", "seg_exact": True, **edl}))
        (w / "film.mp4").write_text("the film of an earlier run")
        env = {k: v for k, v in os.environ.items() if k not in ("ASM_UNTIL", "ASM_PICTURE_DIR")} | {"ASM_UNTIL": stop, "VP_ENCODER": "x264", "VP_ROUGH_SMOOTH": "off"}
        if stop == "picture": env["ASM_PICTURE_DIR"] = str(w / "pic")
        r = subprocess.run([sys.executable, str(ROOT / "assemble.py"), "edl.json", "."], cwd=w, capture_output=True, text=True, timeout=170, check=False, env=env)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:]); self.assertEqual((w / "film.mp4").read_text(), "the film of an earlier run")
        self.assertTrue((w / "rough.mkv").is_file()); self.assertFalse((w / "assemble.audio.args.json").exists())
        return w

    def test_the_picture_alone_is_made_beside_the_film_without_any_sound(self):
        w = self.run_to("picture", voice_clean="repair", mic_raw="made up for this test, nobody speaks in it")  # a repair of the voice would write rough.voice.wav
        kinds = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(w / "pic" / "film.mp4")], capture_output=True, text=True, check=True).stdout.split()
        self.assertEqual(kinds, ["video"]); self.assertEqual(list(w.glob("*.wav")), [])

    def test_the_cut_alone_makes_no_film(self):
        w = self.run_to("breakout")
        self.assertEqual(list(w.glob("**/*.mp4.video.mp4")), []); self.assertFalse((w / "pic").exists())


class Precheck(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.w = Path(d.name)
        (self.w / "edl.json").write_text(json.dumps({"out_name": "short.mp4"})); self.calls: list = []

    def main(self, makes_film: bool = True, verdict: int = 0) -> int:
        def run(cmd, **kw):
            self.calls.append((cmd, kw.get("env") or {})); name = Path(cmd[1]).name
            if name == "assemble.py" and makes_film: (Path(kw["env"]["ASM_PICTURE_DIR"]) / "short.mp4").write_bytes(b"film")
            return types.SimpleNamespace(returncode=verdict if name == "style_diff.py" else 0)
        with mock.patch.object(S.subprocess, "run", run), contextlib.redirect_stderr(io.StringIO()) as err: rc = S.main([str(self.w)])
        self.err = err.getvalue(); return rc

    def test_the_picture_goes_to_a_folder_of_its_own_and_style_diff_has_the_last_word(self):
        self.assertEqual(self.main(), 0)
        cards, asm, diff = self.calls
        self.assertEqual((Path(cards[0][1]).name, cards[1]["STILLS"]), ("render.mjs", "off"))
        self.assertEqual({k: asm[1][k] for k in ("ASM_UNTIL", "ASM_PICTURE_DIR", "VP_ENCODER")}, {"ASM_UNTIL": "picture", "ASM_PICTURE_DIR": str(self.w / S.OUT_DIR), "VP_ENCODER": "x264"})
        self.assertIn(str(self.w / S.OUT_DIR / "short.mp4"), diff[0]); self.assertIn("--plan", diff[0])  # with the exceptions of the plan
        self.assertEqual([self.main(verdict=1), self.main(verdict=3)], [1, 2])

    def test_an_old_picture_is_never_judged_for_a_render_that_made_none(self):
        self.assertEqual(self.main(), 0); self.calls.clear()
        self.assertEqual(self.main(makes_film=False), 2)
        self.assertEqual(len(self.calls), 2); self.assertIn("cannot render the picture", self.err)


if __name__ == "__main__":
    unittest.main()
