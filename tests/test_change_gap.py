"""change_gap.py: no two big changes of the picture closer than the fastest cadence of the references, read from the plan."""
import contextlib
import io
import json
import random
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import change_gap
import scene_fit


def run(specs: list[dict], ovs: list[dict]) -> tuple[int, str]:
    out = io.StringIO()
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "gfx_specs.json").write_text(json.dumps(specs)); (Path(d) / "edl.json").write_text(json.dumps({"overlays": ovs}))
        with contextlib.redirect_stdout(out): rc = change_gap.main([d])
    return rc, out.getvalue()


class ChangeGap(unittest.TestCase):
    def test_a_camera_that_comes_back_just_before_the_next_card_fails(self):
        """the geometry of a real plan (2026-12-19): the way back from the focus ended 0.05 s before the next card came in"""
        back = 6.0 + scene_fit.FOCUS_MOVE / 2  # the middle of the way back is at 6.0 s
        specs = [{"id": "kite", "focus": [[back - 1.5, "tail", 1.5]]}, {"id": "beach"}]
        rc, out = run(specs, [{"id": "kite", "at": 0.0, "dur": 6.2}, {"id": "beach", "at": 6.05, "dur": 4.0}])
        self.assertEqual(rc, 1, out)
        self.assertIn("0.05 s between kite focus out (6.00 s) and beach in + kite out (6.05 s)", out)

    def test_a_swap_of_two_cards_is_one_change(self):
        rc, out = run([{"id": "a"}, {"id": "b"}], [{"id": "a", "at": 0.0, "dur": 3.0}, {"id": "b", "at": 2.85, "dur": 3.0}])
        self.assertEqual(rc, 0, out)

    def test_the_floor_comes_from_the_references_and_a_folder_without_a_plan_is_named(self):
        bands = json.loads((ROOT / "style" / "ref_bands.json").read_text())
        self.assertEqual(change_gap.min_gap(), bands["bands"]["all"]["change_major.interval_s.p50"]["p10"])
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(change_gap.main([d]), 2)
        self.assertIn("cannot read the plan", out.getvalue())

    def test_the_planner_stays_outside_the_floor(self):
        """scene_fit.py places the focus of the camera; whatever it writes must pass here"""
        gap = change_gap.min_gap()
        self.assertGreaterEqual(min(scene_fit.FOCUS_MIN, scene_fit.FOCUS_SPACE, scene_fit.END_AIR - scene_fit.FOCUS_MOVE / 2), gap)
        rnd = random.Random(7)
        for _ in range(200):
            dur = round(rnd.uniform(3.0, 9.0), 2)
            sp = {"id": "c", "type": "scene", "cam": "grow", "dur": dur,
                  "els": [{"k": "head", "id": "t", "title": "x", "at": 0.0}, {"k": "fan", "id": "f", "at": round(rnd.uniform(0, 1), 2)},
                          {"k": "big", "id": "g", "at": round(rnd.uniform(0, 2), 2)}]}
            words = sorted((round(rnd.uniform(0, dur), 2), [rnd.choice(["f", "g"])]) for _ in range(rnd.randint(3, 25)))
            sp["focus"] = scene_fit.focus_beats(sp, words)
            self.assertEqual(change_gap.too_close(change_gap.changes([sp], [{"id": "c", "at": 0.0, "dur": dur}]), gap), [], (dur, sp["focus"]))


if __name__ == "__main__":
    unittest.main()
