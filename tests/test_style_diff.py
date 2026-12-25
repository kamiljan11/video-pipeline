"""style_diff.py: bands per creator from measured refs, OUT outside p10..p90, the first / last format of a short.

  python3 -m unittest tests.test_style_diff   (no video, no model: the measurements are given)
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import style_diff  # after the path insert: the scripts are not a package


def measured(full: float, start: str = "split", end: str = "full_face") -> dict:
    """what style_measure.analyse gives, cut down to what style_diff reads"""
    samples = [{"t": i * 0.25, "state": start if i < 8 else end} for i in range(16)]
    return {"layout": {"share_of_time": {"full_face": full, "split": 0.5, "graphic": 0.5 - full}}, "cuts": {"per_min": 15},
            "_samples": samples}


class StyleDiffTest(unittest.TestCase):
    def test_edge_states_are_the_first_and_last_second(self):
        m = style_diff.metrics(measured(0.2))
        self.assertEqual((m["start_state"], m["end_state"]), ("split", "full_face"))
        self.assertIsNone(style_diff.edge_state([], True))

    def test_bands_and_out_of_band(self):
        b = style_diff.bands([style_diff.metrics(measured(x)) for x in (0.1, 0.2, 0.25, 0.3, 0.22)])
        self.assertEqual(b["layout.share_of_time.full_face"]["n"], 5)
        self.assertEqual(b["start_state"]["share"], {"split": 1.0})
        rows = {r[0]: r for r in style_diff.compare(style_diff.metrics(measured(0.03, start="graphic")), b)}
        self.assertEqual(rows["share of time: face full screen"][3], "OUT")  # ours 3 % (i5) under the band
        self.assertEqual(rows["share of time: speaker tile at the bottom"][3], "?")  # 0.5 in every ref: one value, no verdict
        self.assertEqual(rows["format of the first second"][3], "OUT")  # no ref opens on the explanation
        self.assertEqual(rows["hard cuts per minute"][3], "?")  # 15 in every ref: one value, no verdict
        self.assertEqual(rows["median tile shot, s"][2:], ("no band", "?"))
        one = {"cuts.per_min": {"p10": 15, "p50": 15, "p90": 15, "n": 9}}  # one value in every ref: no verdict (pg-review data-1)
        self.assertEqual({r[0]: r[3] for r in style_diff.compare({"cuts.per_min": 20}, one)}["hard cuts per minute"], "?")  # neither side measured it: named, not passed

    def test_main_writes_per_creator_bands_and_names_the_closest_style(self):
        d = Path(tempfile.mkdtemp())
        refs = {d / "saraev" / "a.mp4": measured(0.22), d / "saraev" / "b.mp4": measured(0.24), d / "arjay" / "c.mp4": measured(0.02)}
        fake = mock.MagicMock()
        fake.analyse.side_effect = lambda p: refs[Path(p)] if Path(p) in refs else measured(0.23)
        with mock.patch.dict(sys.modules, {"style_measure": fake}):
            self.assertEqual(style_diff.main(["bands", *map(str, refs), "-o", str(d / "b.json")]), 0)
            got = json.loads((d / "b.json").read_text())["bands"]
            self.assertEqual(set(got), {"all", "saraev", "arjay"})
            with mock.patch("builtins.print") as pr:
                self.assertEqual(style_diff.main([str(d / "ours.mp4"), "--bands", str(d / "b.json")]), 0)
            out = "\n".join(str(c.args[0]) for c in pr.call_args_list)
            self.assertIn("closest styles", out); self.assertIn("saraev", out)
            self.assertEqual(style_diff.main([str(d / "ours.mp4"), "--bands", str(d / "b.json"), "--creator", "nobody"]), 2)
        self.assertEqual(style_diff.main(["x.mp4", "--bands", str(d / "missing.json")]), 2)

    def test_plan_mode_fails_an_unwaived_out_metric(self):  # phase A 2026-12-05: "bramka" went to Kamil 3/15 OUT, exit 0
        d = Path(tempfile.mkdtemp())
        band = {"layout.share_of_time.full_face": {"p10": 0.1, "p50": 0.2, "p90": 0.3, "n": 9}}
        (d / "b.json").write_text(json.dumps({"bands": {"all": band}}))
        fake = mock.MagicMock()
        fake.analyse.return_value = measured(0.03)
        plan = d / "plan.json"
        with mock.patch.dict(sys.modules, {"style_measure": fake}), mock.patch("builtins.print"):
            plan.write_text("{}")
            self.assertEqual(style_diff.main(["x.mp4", "--bands", str(d / "b.json"), "--plan", str(plan)]), 1)
            self.assertEqual(style_diff.main(["x.mp4", "--bands", str(d / "b.json")]), 0)  # no plan: report only
            plan.write_text(json.dumps({"style_ok": {"layout.share_of_time.full_face": "ok"}}))  # no reason
            self.assertEqual(style_diff.main(["x.mp4", "--bands", str(d / "b.json"), "--plan", str(plan)]), 1)
            plan.write_text(json.dumps({"style_ok": {"layout.share_of_time.full_face": "a screen-only explainer, face in the corner"}}))
            self.assertEqual(style_diff.main(["x.mp4", "--bands", str(d / "b.json"), "--plan", str(plan)]), 0)
        rows = style_diff.compare(style_diff.metrics(measured(0.03)), band)
        bad, notes = style_diff.gate(rows, {})
        self.assertEqual(len(bad), 1); self.assertIn("layout.share_of_time.full_face", bad[0])
        self.assertTrue(any("no verdict" in n for n in notes))  # metrics with no band are named, not failed
        lost = {k: v for k, v in style_diff.metrics(measured(0.2)).items() if k != "layout.share_of_time.full_face"}
        bad, _ = style_diff.gate(style_diff.compare(lost, band), {})
        self.assertEqual(len(bad), 1); self.assertIn("not measured", bad[0])  # a measure that broke is no pass

    def test_one_creator_with_several_channels_is_named_once(self):
        band = {"cuts.per_min": {"p10": 10, "p50": 15, "p90": 20, "n": 9}}
        allb = {"all": band, "chan_a": band, "chan_b": band, "other": {"cuts.per_min": {"p10": 1, "p50": 2, "p90": 3, "n": 9}}}
        out = style_diff.closest({"cuts.per_min": 15}, allb, {"chan_a": "Nick", "chan_b": "Nick"})
        self.assertEqual(out.count("Nick"), 1)
        self.assertTrue(out.startswith("Nick 1 (chan_"))
        self.assertIn("other 0", out)


class HookMotionTest(unittest.TestCase):
    def test_a_hook_that_stands_still_past_the_refs_fails_unwaived(self):  # NOTES_LOG 155: D2 dry after K105, first movement 0.9 s
        refs = [{"hook.first_overlay_change_s": v} for v in (0.1, 0.1, 0.2, 0.3, 0.5, 0.64, 0.1, 0.4)]
        band = style_diff.bands(refs)
        rows = style_diff.compare({"hook.first_overlay_change_s": 0.9}, band)
        bad, _ = style_diff.gate(rows, {})
        self.assertTrue(any(b.startswith("hook.first_overlay_change_s") for b in bad), bad)
        ok, _ = style_diff.gate(style_diff.compare({"hook.first_overlay_change_s": 0.3}, band), {})  # the head pulse at 0.3 s
        self.assertFalse(any(b.startswith("hook.first_overlay_change_s") for b in ok), ok)


class StaticHoldTest(unittest.TestCase):
    def test_a_card_with_no_big_change_to_the_end_fails_unwaived(self):  # NOTES_LOG 157: 06 dry after K107, 20.2-34 s = 13.9 s
        refs = [{"change_major.longest_static_hold_s": v} for v in (2.0, 2.89, 3.5, 4.8, 5.0, 6.1, 13.13, 4.0)]
        band = style_diff.bands(refs)
        bad, _ = style_diff.gate(style_diff.compare({"change_major.longest_static_hold_s": 13.9}, band), {})
        self.assertTrue(any(b.startswith("change_major.longest_static_hold_s") for b in bad), bad)
        ok, _ = style_diff.gate(style_diff.compare({"change_major.longest_static_hold_s": 8.1}, band), {})  # STOP stamped on the verdict
        self.assertFalse(any(b.startswith("change_major.longest_static_hold_s") for b in ok), ok)

    def test_blobs_out_on_the_whole_frame_pass_when_the_cards_zone_is_inside(self):
        # 2026-12-19: whole frame 8 > refs p90 7.1 = the room behind the face; the cards alone 3
        band = {"elements_proxy.blobs.p50": {"p10": 2, "p50": 4, "p90": 7.1, "n": 90}}

        def rows(v):
            return style_diff.compare({"elements_proxy.blobs.p50": v}, band)
        ours = {"elements_proxy.blobs.p50": 8, "elements_proxy.blobs_cards.p50": 3}
        bad, notes = style_diff.gate(rows(8), {}, ours, band)
        self.assertFalse([b for b in bad if "blobs" in b])
        self.assertTrue(any("cards' zone 3 is inside" in n for n in notes))
        bad, _ = style_diff.gate(rows(8), {}, {**ours, "elements_proxy.blobs_cards.p50": 7.5}, band)  # the cards crowded too
        self.assertTrue(any(b.startswith("elements_proxy.blobs.p50") for b in bad))
        bad, _ = style_diff.gate(rows(1), {}, {"elements_proxy.blobs.p50": 1, "elements_proxy.blobs_cards.p50": 3}, band)
        self.assertTrue(any(b.startswith("elements_proxy.blobs.p50") for b in bad))  # too empty: the cards' zone does not help
        bad, _ = style_diff.gate(rows(8), {})  # no cards' measure (older callers): fails as before
        self.assertTrue(any(b.startswith("elements_proxy.blobs.p50") for b in bad))

    def test_metrics_carry_the_cards_zone(self):
        m = style_diff.metrics({**measured(0.2), "elements_proxy": {"blobs": {"p50": 8}, "blobs_cards": {"p50": 3}}})
        self.assertEqual((m["elements_proxy.blobs.p50"], m["elements_proxy.blobs_cards.p50"]), (8, 3))

if __name__ == "__main__":
    unittest.main()
