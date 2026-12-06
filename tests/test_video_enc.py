"""video_enc.py: VAAPI by default when the render node is usable, libx264 otherwise or on request (previews always),
the log line, the JSON for scripts, and VAAPI windows that join like libx264 ones.

Run: cd ~/video-pipeline && python3 -m pytest -q tests/test_video_enc.py
"""
import contextlib
import io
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
import chunks as C  # after the repo root is on the path
import video_enc as V


class ChooseTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.node = os.path.join(self.tmp.name, "renderD128"); Path(self.node).touch()

    def tearDown(self):
        self.tmp.cleanup()

    def test_default_is_vaapi_when_the_render_node_is_usable(self):
        e = V.choose(False, {}, self.node)
        self.assertEqual((e.name, e.pre), ("vaapi", ["-vaapi_device", self.node]))

    def test_default_without_usable_node_is_libx264_and_says_why(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            e = V.choose(False, {}, self.node + ".none")
        self.assertEqual(e.name, "x264")
        self.assertIn("no usable render node", err.getvalue())

    def test_node_without_permission_is_not_usable(self):
        os.chmod(self.node, 0)
        self.assertEqual(V.usable(self.node), os.geteuid() == 0)  # root opens anything

    def test_x264_asked_is_the_old_libx264(self):
        e = V.choose(False, {"VP_ENCODER": "x264"}, self.node)
        self.assertEqual(e.name, "x264")
        self.assertEqual(e.codec, ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p"])
        self.assertEqual((e.pre, e.tail), ([], ""))

    def test_preview_is_crf_16_so_keyframes_do_not_pulse(self):  # U12 eed4aa0; 18fb6d2 regressed it to crf 30 (dry 2026-12-06: 3.03x);
        # crf 18 still read 1.81x on the redrawn long (vp-long-dry9) over the 1.8 bar
        self.assertEqual(V.x264(True).codec, ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "16", "-pix_fmt", "yuv420p"])

    def test_preview_is_ultrafast_even_with_vaapi_asked(self):
        e = V.choose(True, {"VP_ENCODER": "vaapi"}, self.node)
        self.assertEqual(e.name, "x264")
        self.assertIn("ultrafast", e.codec)

    def test_vaapi_full_render(self):
        e = V.choose(False, {"VP_ENCODER": "VAAPI "}, self.node)
        self.assertEqual(e.name, "vaapi")
        self.assertEqual(e.pre, ["-vaapi_device", self.node])
        self.assertEqual(e.tail, "format=nv12,hwupload")
        self.assertEqual(e.codec[-2:], ["-qp", str(V.VAAPI_QP)])

    def test_device_from_env(self):
        self.assertEqual(V.choose(False, {"VP_ENCODER": "vaapi", "VP_VAAPI_DEVICE": self.node}, None).pre, ["-vaapi_device", self.node])

    def test_vaapi_without_render_node_is_libx264(self):
        self.assertEqual(V.choose(False, {"VP_ENCODER": "vaapi"}, self.node + ".none").name, "x264")

    def test_unknown_encoder_is_libx264(self):
        self.assertEqual(V.choose(False, {"VP_ENCODER": "nvenc"}, self.node).name, "x264")

    def test_describe(self):
        self.assertEqual(V.describe(V.vaapi(self.node)), f"h264_vaapi QP {V.VAAPI_QP} on the GPU ({self.node})")
        self.assertEqual(V.describe(V.x264(False)), "libx264 medium -crf 18 on the CPU")

    def test_json_for_scripts(self):
        env = {**os.environ, "VP_ENCODER": "vaapi", "VP_VAAPI_DEVICE": self.node}
        r = subprocess.run([sys.executable, str(ROOT / "video_enc.py")], capture_output=True, text=True, check=True, env=env)
        d = json.loads(r.stdout)
        self.assertEqual((d["name"], d["pre"], d["tail"]), ("vaapi", ["-vaapi_device", self.node], "format=nv12,hwupload"))
        self.assertIn("on the GPU", d["describe"])

    def test_map_label(self):
        self.assertEqual(V.map_label(["a"], "v9", V.x264(False)), (["a"], "v9"))
        self.assertEqual(V.map_label(["a"], "v9", V.vaapi(self.node)), (["a", "[v9]format=nv12,hwupload[venc]"], "venc"))

    def test_window_args_carry_device_and_upload(self):
        e = V.vaapi(self.node)
        a = C.window_args(["-i", "r.mkv"], [], [0], ["[0:v]null[v0]"], (0, 30), "v0", "", e.codec, "o.mkv", pre=e.pre, tail=e.tail)
        self.assertEqual(a[4:6], ["-vaapi_device", self.node])
        graph = a[a.index("-filter_complex") + 1]
        self.assertTrue(graph.endswith("[v0]setpts=PTS-STARTPTS,format=nv12,hwupload[vwin]"), graph)

    def test_window_args_without_encoder_extras_unchanged(self):
        a = C.window_args(["-i", "r.mkv"], [], [0], ["[0:v]null[v0]"], (0, 30), "v0", "", ["-c:v", "x"], "o.mkv")
        self.assertEqual(a[:5], ["ffmpeg", "-v", "error", "-y", "-copyts"])
        self.assertTrue(a[a.index("-filter_complex") + 1].endswith("[v0]setpts=PTS-STARTPTS[vwin]"))


@unittest.skipUnless(shutil.which("ffmpeg"), "no ffmpeg")
class VaapiFallback(unittest.TestCase):
    """a VAAPI encode that fails (here: /dev/null as the device) -> assemble makes the picture again with libx264"""

    def test_failed_vaapi_falls_back_to_libx264(self):
        d = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, d)
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=2", "-f", "lavfi", "-i", "sine=d=2",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(d / "src.mp4")], check=True)
        edl = {"sources": {"A": str(d / "src.mp4")}, "segments": [{"src": "A", "in": 0.0, "out": 2.0}], "w": 320, "h": 180,
               "src_w": 320, "src_h": 180, "out_name": "final.mp4", "seg_exact": True}
        (d / "edl.json").write_text(json.dumps(edl))
        for chunk in ("0", "1"):  # one run, and windows of 1 s (2 windows)
            with self.subTest(VP_CHUNK_S=chunk):
                env = {**os.environ, "VP_ENCODER": "vaapi", "VP_VAAPI_DEVICE": "/dev/null", "VP_CHUNK_S": chunk}
                r = subprocess.run([sys.executable, str(ROOT / "assemble.py"), str(d / "edl.json"), str(d)], capture_output=True,
                                   text=True, check=False, env=env)
                self.assertEqual(r.returncode, 0, r.stderr[-1500:])
                self.assertIn("the VAAPI encode failed", r.stderr)
                self.assertIn("assemble: video encoder h264_vaapi", r.stdout)
                self.assertIn("assemble: video encoder libx264 medium -crf 18 on the CPU (fallback)", r.stdout)
                args = json.loads((d / "assemble.args.json").read_text())
                self.assertIn("libx264", args)
                self.assertNotIn("-vaapi_device", args)
                self.assertTrue((d / "final.mp4").exists())


@unittest.skipUnless(shutil.which("ffmpeg") and os.path.exists(V.RENDER_NODE), "no ffmpeg or no VAAPI render node")
class VaapiWindowsJoin(unittest.TestCase):
    """3 windows of a 6 s film encoded on VAAPI join by stream copy into exactly the film's frames (the frame checks
    assemble.picture_in_windows makes)."""

    def test_vaapi_windows_join_frame_exact(self):
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d)
        rough = os.path.join(d, "rough.mkv")
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=6", "-c:v", "libx264", "-preset",
                        "ultrafast", "-g", "15", "-pix_fmt", "yuv420p", rough], check=True)
        e = V.vaapi()
        fc = ["[0:v]eq=contrast=1.04[v0]"]
        parts = []
        for i, w in enumerate(C.windows(180, 2.0)):
            p = os.path.join(d, f"w{i}.mkv")
            r = subprocess.run(C.window_args(["-i", rough], [], [0], fc, w, "v0", "", e.codec, p, pre=e.pre, tail=e.tail),
                               capture_output=True, text=True, check=False)
            if r.returncode:
                self.skipTest(f"VAAPI encoder not usable here: {r.stderr[-300:]}")
            parts.append(p)
        lst = os.path.join(d, "l.txt"); Path(lst).write_text("".join(f"file '{p}'\n" for p in parts))
        joined = os.path.join(d, "joined.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", joined], check=True)
        r = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
                            "stream=nb_read_frames,codec_name", "-of", "json", joined], capture_output=True, text=True, check=True)
        s = json.loads(r.stdout)["streams"][0]
        self.assertEqual((s["codec_name"], int(s["nb_read_frames"])), ("h264", 180))


if __name__ == "__main__":
    unittest.main()
