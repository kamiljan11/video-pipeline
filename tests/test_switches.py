"""Screen switches: one soft change, every layer together (switches.py; Kamil 2026-12-14, NOTES_LOG 198).

  python3 -m unittest tests.test_switches   (the render test needs ffmpeg; about 15 s)
"""
from __future__ import annotations

import copy
import json
import math
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import switches as S  # after the path insert: the scripts are not a package

# the first minutes of the koszt AI long as its dry showed them (edl_long.json, 2026-12-14): Kamil "jak przelaczasz sie
# miedzy ekranami ... nie w tym samym czasie sie rzeczy przenosza i zostaja jakies czesci na mili sekundy"
REAL = {"overlays": [{"id": "ch0_zakup", "at": 53.253, "dur": 7.36, "pip": True}, {"id": "chap1", "at": 60.613, "dur": 3.4, "pip": False},
                     {"id": "ch1_trzy", "at": 68.867, "dur": 11.97, "pip": True}, {"id": "ch1_najtanszy", "at": 81.127, "dur": 9.33, "pip": False},
                     {"id": "ch1_konta", "at": 102.92, "dur": 11.99, "pip": False}, {"id": "ch1_haczyk", "at": 117.737, "dur": 10.03, "pip": False},
                     {"id": "ch1_wyjscia", "at": 142.333, "dur": 13.91, "pip": True}, {"id": "ch1_korzenie", "at": 156.18, "dur": 9.23, "pip": False}],
        "srcwin": [{"id": "cennik", "at": 90.927, "dur": 11.653}, {"id": "limity", "at": 128.233, "dur": 13.974}]}


def run(*args: str) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


class PlanTest(unittest.TestCase):
    def test_the_real_long_fails_and_the_joined_one_passes(self):
        bad = S.problems(REAL)
        self.assertEqual(len(bad), 7, bad)  # every switch of the piece but chap1 -> ch1_trzy (4.9 s of face) and the last one
        self.assertIn("1:30.93 ch1_najtanszy -> cennik: the face shows for 0.47 s", bad[2])
        e = copy.deepcopy(REAL)
        log = S.join(e)
        self.assertEqual(len(log), 7)
        self.assertEqual(S.problems(e), [])
        by = {o["id"]: o for o in e["overlays"]} | {w["id"]: w for w in e["srcwin"]}
        # a full card before a chapter card (not opaque): it leaves while the chapter comes
        self.assertEqual(by["ch0_zakup"]["switch"], "with")
        self.assertAlmostEqual(by["ch0_zakup"]["at"] + by["ch0_zakup"]["dur"], 60.613 + S.SWITCH_S, places=3)
        # a side card before a window (the window is drawn under every card): the card fades over the window
        self.assertEqual(by["ch1_najtanszy"]["switch"], "with")
        self.assertNotIn("fade_in", by["cennik"])  # the side card does not cover it: the window still fades in
        # a window before a full card: held under the card until that one is in, cut there, no fade
        self.assertEqual(by["limity"]["end"], round(142.333 + S.UNDER_S, 3))
        self.assertIs(by["limity"]["fade_out"], False)
        self.assertEqual(by["limity"]["dur"], 13.974)  # its recording is for this length: "dur" is the clip's key
        # a full card over an incoming window would hide the window's fade: the window is simply there under it
        e2 = {"overlays": [{"id": "full", "at": 1.0, "dur": 3.0, "pip": True}], "srcwin": [{"id": "w", "at": 4.2, "dur": 5.0}]}
        S.join(e2)
        self.assertIs(e2["srcwin"][0]["fade_in"], False)
        self.assertEqual(e2["overlays"][0]["switch"], "with")

    def test_what_is_left_alone(self):
        far = {"overlays": [{"id": "a", "at": 1.0, "dur": 3.0, "pip": True}, {"id": "b", "at": 5.0, "dur": 3.0, "pip": True}]}
        self.assertEqual(S.join(far), [])  # a full second of face: a shot
        self.assertEqual(S.problems(far), [])
        over = {"overlays": [{"id": "card", "at": 1.0, "dur": 9.0, "pip": True}, {"id": "lower", "at": 3.0, "dur": 4.0, "pip": False}]}
        self.assertEqual(S.join(over), [])  # a lower third on a card: over it on purpose
        under = {"overlays": [{"id": "side", "at": 1.0, "dur": 4.0, "pip": False}, {"id": "full", "at": 3.0, "dur": 9.0, "pip": True},
                              {"id": "next", "at": 5.2, "dur": 2.0, "pip": False}]}
        self.assertEqual(S.join(under), [])  # the side card ends under the full one: nobody sees it leave
        broll = {"overlays": [{"id": "a", "at": 1.0, "dur": 3.0, "pip": True}, {"id": "b", "at": 4.8, "dur": 3.0, "pip": True}]}
        self.assertEqual(S.join(broll, [(4.1, 4.7)]), [])  # a b-roll clip between them is the switch
        # the plan gate reads the same b-roll from the EDL: what join() left alone is not a face flash (pg-review round 2)
        self.assertEqual(S.problems({**broll, "broll": [{"id": "x", "at": 4.1, "dur": 0.6}]}), [])
        self.assertEqual(len(S.problems(broll)), 1)  # without the clip the face would flash

    def test_the_circle_is_on_with_its_screens(self):
        e = copy.deepcopy(REAL); S.join(e)
        sp = S.circle_spans(e)
        self.assertEqual(sp[0], (53.253, round(60.613 + S.SWITCH_S, 3), "ease"))  # from the card's first frame to its last
        self.assertEqual((sp[-1][0], sp[-1][2]), (128.233, "lin"))  # window -> full card: one run, no blink between them
        self.assertAlmostEqual(sp[-1][1], 156.18 + S.SWITCH_S, places=3)

        def alpha(t):
            T, PI = t, math.pi
            clip = lambda v, a, b: max(a, min(b, v))
            between = lambda v, a, b: float(a <= v <= b)
            return eval(S.alpha_expr(sp, ""), {"T": T, "PI": PI, "clip": clip, "between": between, "min": min, "pow": pow, "cos": math.cos})
        self.assertEqual(alpha(53.0), 0)
        self.assertAlmostEqual(alpha(53.253 + 2 / 30), 0.27, delta=0.07)  # a card's own entry, measured on ch0_zakup.mov:
        self.assertAlmostEqual(alpha(53.253 + 4 / 30), 0.65, delta=0.07)  # 0.09 0.27 0.48 0.65 0.78 of full per frame
        self.assertEqual(alpha(56.0), 1)
        self.assertAlmostEqual(alpha(60.613 + S.SWITCH_S / 2), 0.5, delta=0.01)  # out with the card's fade, linear
        self.assertEqual(alpha(142.5), 1)  # the window -> card switch: the circle stays


class PopsTest(unittest.TestCase):
    def tiles(self, vals):
        return [[v] * (S.GRID[0] * S.GRID[1]) for v in vals]

    def test_a_cut_is_a_pop_and_a_fade_is_not(self):
        self.assertEqual(S.pops(self.tiles([20, 20, 20, 200, 200, 200])), [(3, 144)])  # the window as it cut in
        fade = [20 + 18 * k for k in range(11)]  # 0.35 s
        self.assertEqual(S.pops(self.tiles([20, 20, *fade, 200, 200])), [])
        ease = [20, 36, 68, 106, 137, 160, 175, 185, 192, 196, 199, 200]  # a card's entry
        self.assertEqual(S.pops(self.tiles([20, 20, *ease, 200, 200])), [])
        one = self.tiles([20, 20, 20, 20, 20]); one[2][5] = 200; one[3][5] = 200; one[4][5] = 200
        self.assertEqual(S.pops(one), [])  # one tile: a lamp, not a layer
        self.assertEqual(S.pops(self.tiles([20, 22, 20, 23, 21])), [])  # a talking face


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg")
class RenderTest(unittest.TestCase):
    W, H = 640, 360

    def test_a_joined_switch_in_the_picture(self):
        """two full cards 0.3 s apart, then a clear one 0.2 s later: the old render showed the grey face between them and
        the circle popped; now the first card is held under the second, the second fades while the third comes"""
        tmp = Path(tempfile.mkdtemp(prefix="switches-"))
        src = tmp / "src.mp4"
        run("-f", "lavfi", "-i", f"color=c=0x202020:s={self.W}x{self.H}:r=30:d=6", "-f", "lavfi", "-i", "sine=f=220:d=6",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(src))
        for name, col in (("a", "blue"), ("b", "red")):  # a card file comes in and ends with its own fade, as render.mjs makes it
            run("-f", "lavfi", "-i", f"color=c={col}:s={self.W}x{self.H}:r=30:d=1.5,format=yuva444p10le,fade=t=in:d=0.35:alpha=1,fade=t=out:st=1.15:d=0.35:alpha=1",
                "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", str(tmp / f"{name}.mov"))
        run("-f", "lavfi", "-i", f"color=c=black@0:s={self.W}x{self.H}:r=30:d=1.0,format=yuva444p10le", "-c:v", "prores_ks",
            "-profile:v", "4444", "-pix_fmt", "yuva444p10le", str(tmp / "c.mov"))
        edl = {"sources": {"A": str(src)}, "w": self.W, "h": self.H, "src_w": self.W, "src_h": self.H, "seg_exact": True, "head_track": True,
               "face": [0.5, 0.42], "pip_size": 120, "out_name": "final.mp4",
               "segments": [{"src": "A", "in": 0.0, "out": 6.0, "zoom": 1.0, "face": [0.5, 0.42], "head": [0.4, 0.25, 0.6, 0.7]}],
               "overlays": [{"file": str(tmp / "a.mov"), "at": 0.5, "dur": 1.5, "id": "a", "pip": True},
                            {"file": str(tmp / "b.mov"), "at": 2.3, "dur": 1.5, "id": "b", "pip": True},
                            {"file": str(tmp / "c.mov"), "at": 4.0, "dur": 1.0, "id": "c", "pip": False}]}
        self.assertEqual(len(S.problems(edl)), 2)
        self.assertEqual([x.split()[3] for x in S.join(edl)], ["under", "with"])
        (tmp / "edl.json").write_text(json.dumps(edl))
        r = subprocess.run([sys.executable, str(ROOT / "assemble.py"), str(tmp / "edl.json"), str(tmp)], capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        cx, cy = self.W - 120 - 72 + 60, self.H - 120 - 72 - 20 + 60  # the middle of the corner circle (assemble.py: M = 72)

        def px(t, x, y):
            return list(subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t}", "-i", str(tmp / "final.mp4"), "-frames:v", "1", "-vf",
                                        f"format=rgb24,crop=1:1:{x}:{y}", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout)
        card = lambda t: px(t, self.W // 4, self.H // 4)
        self.assertGreater(card(2.15)[2], 150, card(2.15))  # between the two cards: the first one still, not the face
        self.assertGreater(card(2.8)[0], 150, card(2.8))  # the second card
        self.assertGreater(card(3.9)[0], 150, card(3.9))  # held to the third one's start (it ended at 3.8)
        self.assertTrue(60 < card(4.0 + S.SWITCH_S / 2)[0] < 190, card(4.17))  # ... and leaves while that one comes
        self.assertLess(card(4.6)[0], 70, card(4.6))
        # the circle: with its card from the first frame, half there half-way in, on through the switch, out with the last card
        self.assertGreater(px(0.9, self.W // 4, self.H // 4)[2], 150)
        self.assertLess(px(0.5 + 0.1, cx, cy)[2], 200, px(0.6, cx, cy))  # not the bare card while it comes in
        self.assertLess(px(1.2, cx, cy)[2], 70, px(1.2, cx, cy))
        self.assertLess(px(2.15, cx, cy)[2], 70, px(2.15, cx, cy))  # no blink between the two cards
        self.assertLess(px(3.9, cx, cy)[0], 70, px(3.9, cx, cy))
        self.assertTrue(60 < px(4.0 + S.SWITCH_S / 2, cx, cy)[0] < 190, px(4.17, cx, cy))
        self.assertEqual(S.frame_problems(str(tmp / "final.mp4"), edl), [])
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
