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

    def test_an_exposure_past_the_clamp_keeps_the_colour_balance(self):  # dry5 2:02: G, B clamped at -12 %, R not
        m = np.array([[150.0, 150.0, 150.0]] * 30 + [[200.0, 200.0, 200.0]] * 10)  # +33 % light (median 150), grey stays grey
        late = cr.gains(m, 5, 1.0, 0.12, 0.04)[-5:].mean(axis=0)
        self.assertAlmostEqual(float(late.mean()), 0.88, delta=0.005)  # the exposure clamp
        self.assertAlmostEqual(float(late[0] / late[2]), 1.0, delta=0.002)  # one factor for all: grey is not tinted

    def test_slow_daylight_stays_a_jump_goes(self):
        t = np.arange(3000)  # 10 min at 5 a second
        slow = 150 + 20 * t / 3000  # the room brightens slowly
        m = np.stack([slow, slow, slow * 0.93], axis=1); m[1500:1510] *= 1.06  # the phone jumps for 2 s
        g = cr.gains(m, 5, 1.0, 0.12, 0.04, ref_s=60)
        self.assertLess(abs(g[100].mean() - 1), 0.01)  # the slow drift is not corrected
        self.assertLess(g[1505].mean(), 0.97)  # the jump is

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
        d.write_text(json.dumps({"box": [0.5, 0, 0.4, 0.1], "sample": 5, "smooth_s": 1, "max_gain": 0.1, "max_wb": 0.04, "ref_s": 60}))
        with self.assertRaises(SystemExit): cr.load_cfg(d)
        self.assertEqual(cr.load_cfg()["box"][1], 0.0)

    def test_a_piece_shorter_than_a_step_gets_no_sendcmd(self):  # dry5 2026-11-22: 0.133 s piece, empty sendcmd file
        g = {"t": [0.0, 10.0], "gain": [[1.0, 1.0, 1.0], [1.1, 1.0, 0.9]]}
        first, text = cr.commands(g, 5.0, 0.133)
        self.assertEqual(text.strip(), "")
        vf = cr.chain(first, text, None)
        self.assertNotIn("sendcmd", vf)
        src = Path(tempfile.mkdtemp()) / "c.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=gray:s=64x36:r=30:d=1", str(src)], check=True)
        r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(src), "-t", "0.133", "-vf", vf + "setsar=1", "-f", "null", "-"], capture_output=True, check=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("sendcmd=f='x.cmd'", cr.chain(first, "0.20 colorchannelmixer rr 1;\n", "x.cmd"))


class Faces(unittest.TestCase):  # Kamil 2026-11-23 2:01: the face greyer before, natural after; the wall moved less than the face
    def test_the_exposure_follows_the_faces_the_balance_the_wall(self):
        n = 3000; wall = np.array([[160.0, 158.0, 148.0]] * n); face = np.full(n, 110.0)
        wall[1500:1625] *= 1.08; face[1500:1625] *= 1.13  # the phone: wall +8 %, faces +13 % for 25 s
        wall[1500:1625, 2] *= 0.98  # and a white-balance step on the wall
        g_wall = cr.gains(wall, 5, 1.0, 0.12, 0.04, ref_s=60)
        g_face = cr.gains(wall, 5, 1.0, 0.12, 0.04, ref_s=60, face=face)
        mid = slice(1530, 1600)
        self.assertGreater(abs((face[mid] * g_wall[mid].mean(axis=1)).mean() - 110), 4)  # by the wall: the face stays brighter
        self.assertLess(abs((face[mid] * g_face[mid].mean(axis=1)).mean() - 110), 1.0)  # by the faces: held
        self.assertAlmostEqual(float((g_face[mid, 2] / g_face[mid, 0]).mean()), float((g_wall[mid, 2] / g_wall[mid, 0]).mean()), delta=0.002)  # same balance

    def test_face_w_blends_the_faces_and_the_wall_and_one_is_as_before(self):  # Kamil 2026-11-23 1:40-2:30: wall pumped +-4 %
        n = 3000; wall = np.array([[160.0, 158.0, 148.0]] * n); face = np.full(n, 110.0)
        wall[1500:1625] *= 1.08; face[1500:1625] *= 1.16
        mid = slice(1530, 1600)
        def held(w):
            g = cr.gains(wall, 5, 1.0, 0.12, 0.04, ref_s=60, face=face, face_w=w).mean(axis=1)
            return abs((wall[mid, 1] * g[mid]).mean() - 158), abs((face[mid] * g[mid]).mean() - 110)
        w0, f0 = held(0.0); w5, f5 = held(0.5); w1, f1 = held(1.0)
        self.assertLess(w0, 1.0); self.assertLess(f1, 3.0)  # (the 12 % clamp leaves the faces 2 grey)  # wall alone holds the wall, faces alone the faces
        self.assertTrue(w0 < w5 < w1 and f1 < f5 < f0, (w0, w5, w1, f0, f5, f1))  # half and half is between, on both
        self.assertTrue(np.allclose(cr.gains(wall, 5, 1.0, 0.12, 0.04, ref_s=60, face=face),
                                    cr.gains(wall, 5, 1.0, 0.12, 0.04, ref_s=60, face=face, face_w=1.0)))  # the default is "faces"
        with self.assertRaises(SystemExit): cr.load_cfg_from({**cr.load_cfg(), "face_w": 1.5})
        with self.assertRaises(SystemExit): cr.load_cfg_from({**cr.load_cfg(), "face_w": True})  # a bool is not a weight
        for w in (0.0, 0.5, 1.0):  # a lost face (grey 0) must not make nan gains (ops review 2026-11-23)
            self.assertTrue(np.isfinite(cr.gains(np.full((300, 3), 150.0), 5, 1.0, 0.12, 0.04, ref_s=10, face=np.zeros(300), face_w=w)).all())

    def test_face_windows_and_grey(self):
        d = Path(tempfile.mkdtemp())
        self.assertEqual(cr.face_windows(d), [])
        (d / "podcast_spk.json").write_text(json.dumps({"faces": {"10.0-20.0": {"L": [0.1, 0.2, 0.2, 0.4]}, "0.0-10.0": {}}}))
        w = cr.face_windows(d); self.assertEqual(w, [(10.0, 20.0, [[0.1, 0.2, 0.2, 0.4]])])
        fr = np.zeros((100, 100), np.float32); fr[34:38, 15:25] = 200  # the middle of the face box: x 15-25, y 34-50
        self.assertGreater(cr.face_grey(fr, w[0][2]), 40)
        s = cr.face_series(np.array([5.0, 12.0, 25.0]), [fr, fr, fr], w)  # outside the window: filled from the neighbour
        self.assertTrue(np.allclose(s, s[1]))

    def test_a_clip_whose_faces_brighten_is_read_and_the_key_follows_the_boxes(self):  # code review 2026-11-23
        d = Path(tempfile.mkdtemp()); src = d / "rec.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x606060:s=320x180:r=30:d=6",
                        "-vf", "drawbox=x=150:y=60:w=40:h=60:color=0xa0a0a0:t=fill,eq=brightness='0.06*gte(t,3)':eval=frame",
                        "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", str(src)], check=True)
        wins = [(0.0, 10.0, [[150 / 320, 60 / 180, 40 / 320, 60 / 180]])]
        cfg = {"box": [0.0, 0.0, 1.0, 0.2], "sample": 5, "smooth_s": 0.6, "max_gain": 0.3, "max_wb": 0.04, "ref_s": 0, "expo": "faces"}
        e = cr.measure(src, cfg, wins)
        self.assertEqual(len(e["face"]), len(e["t"]))
        self.assertGreater(np.mean(e["face"][-5:]) - np.mean(e["face"][:5]), 8)  # the brightening is read on the face
        late, early = np.mean(e["gain"][-5:]), np.mean(e["gain"][:5])
        self.assertLess(late, early)  # and taken back
        e2 = cr.measure(src, cfg, [(50.0, 60.0, wins[0][2])])  # boxes that cover no read: the wall, no traceback
        self.assertNotIn("face", e2)
        plan = {"src": "rec.mp4"}; c = {**cr.load_cfg(), "expo": "faces"}
        (d / "podcast_spk.json").write_text(json.dumps({"faces": {"0.0-10.0": {"L": wins[0][2]}}}))
        k1 = cr.cache_key(d, plan, c)
        (d / "podcast_spk.json").write_text(json.dumps({"faces": {"0.0-10.0": {"L": [0.1, 0.1, 0.1, 0.1]}}}))
        self.assertNotEqual(k1, cr.cache_key(d, plan, c))  # new face boxes: measured again

    def test_no_face_boxes_still_gets_the_wall_correction(self):  # ops review 2026-11-23: keyed "wall", asked "faces"
        d = Path(tempfile.mkdtemp())
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x808080:s=160x90:r=30:d=3",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", str(d / "rec.mp4")], check=True)
        (d / "p.json").write_text(json.dumps({"src": "rec.mp4"}))
        self.assertEqual(cr.load_cfg()["expo"], "faces")  # the style asks for faces, this folder has none
        self.assertEqual(cr.main([str(d), "p.json"]), 0)
        self.assertIsNotNone(cr.current(d, {"src": "rec.mp4"}))

    def test_expo_is_checked_and_faces_need_boxes(self):
        with self.assertRaises(SystemExit): cr.load_cfg_from({**cr.load_cfg(), "expo": "sky"})
        self.assertEqual(cr.load_cfg_from({k: v for k, v in cr.load_cfg().items() if k != "expo"})["expo"], "wall")


class OnAClip(unittest.TestCase):
    def test_a_clip_whose_exposure_climbs_comes_out_even(self):
        """a grey frame that brightens 20 % over 4 s: measured, then played through the piece's sendcmd + colorchannelmixer"""
        d = Path(tempfile.mkdtemp()); src = d / "ramp.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x808080:s=160x90:r=30:d=6",
                        "-vf", "eq=brightness='0.08*min(max(t-1,0),4)/4':eval=frame", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", str(src)], check=True)
        g = cr.measure(src, {"box": [0.0, 0.0, 1.0, 0.2], "sample": 5, "smooth_s": 0.6, "max_gain": 0.3, "max_wb": 0.04, "ref_s": 0})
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


class Guards(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()); (self.d / "rec.mp4").write_bytes(b"x")
        self.plan = {"src": "rec.mp4"}

    def test_a_plan_naming_an_ffmpeg_protocol_is_refused(self):  # ADR-0006, security review 2026-11-22
        (self.d / "p.json").write_text(json.dumps({"src": "concat:/etc/hostname|/etc/hostname"}))
        with self.assertRaises(SystemExit) as c: cr.main([str(self.d), "p.json"])
        self.assertIn("work folder", str(c.exception))

    def test_a_box_people_walk_through_is_not_held(self):
        rng = np.random.default_rng(1)
        moving = rng.uniform(0, 255, (20, cr.H, cr.W, 3)).astype(np.float32)
        wall = np.full((20, cr.H, cr.W, 3), 150.0, np.float32); wall += np.arange(20)[:, None, None, None]  # exposure step only
        self.assertGreater(cr.still_change(moving, [0, 0, 1, 0.2]), cr.STILL_MAX)
        self.assertLess(cr.still_change(wall, [0, 0, 1, 0.2]), 0.01)

    def test_the_plan_may_move_the_box_only(self):
        self.assertEqual(cr.settings({"color_ref": {"box": [0.1, 0.5, 0.3, 0.6]}})["box"], [0.1, 0.5, 0.3, 0.6])
        for bad in ({"color_ref": {"box": [0.1, 0.5, 0.3, 0.6], "max_gain": 0.4}}, {"color_ref": "yes"}, {"color_ref": {"box": [1, 0, 0, 1]}}):
            with self.assertRaises(SystemExit): cr.settings(bad)

    def test_a_new_box_measures_again(self):
        e = {"gain": [[1, 1, 1]], "t": [0], "key": cr.cache_key(self.d, self.plan, cr.resolved(self.d, cr.settings(self.plan)))}  # as main() keys it
        (self.d / "color_ref.json").write_text(json.dumps({"sources": {"rec.mp4": e}}))
        self.assertIsNotNone(cr.current(self.d, self.plan))
        self.assertIsNone(cr.current(self.d, {**self.plan, "color_ref": {"box": [0.1, 0.5, 0.3, 0.6]}}))
        self.assertIsNone(cr.current(self.d, {**self.plan, "color_ref": False}))
        (self.d / "color_ref.json").write_text(json.dumps({"sources": {"rec.mp4": {"off": "x", "key": e["key"]}}}))
        self.assertIsNone(cr.current(self.d, self.plan))  # a box that was not still: no correction


if __name__ == "__main__":
    unittest.main()
