"""framing.snap_to_cuts: a card a blink after a cut starts on the cut (Kamil 2026-12-05 i4b: bare face for 2 frames)."""
import unittest

import framing
import timeline

SEGS = [{"in": 10.0, "out": 13.0}, {"in": 20.0, "out": 22.0}]  # cuts at 0 and 3


class SnapTest(unittest.TestCase):
    def test_a_card_a_blink_after_a_cut_moves_onto_it_and_keeps_its_end(self):
        ovs = [{"id": "a", "at": 0.07, "dur": 2.0}, {"id": "b", "at": 3.2, "dur": 1.0}]
        self.assertEqual(framing.snap_to_cuts(SEGS, ovs, 0.3), ["a -0.07 s", "b -0.2 s"])
        self.assertEqual((ovs[0]["at"], ovs[0]["dur"]), (0.0, 2.07))
        self.assertEqual((ovs[1]["at"], ovs[1]["dur"]), (3.0, 1.2))

    def test_an_end_a_blink_from_a_later_cut_moves_onto_it(self):  # i5: 6 ms over the next shot, 4 ms short of it
        for dur, want in ((1.06, "a end -0.06 s"), (0.96, "a end +0.04 s")):
            ovs = [{"id": "a", "at": 2.0, "dur": dur}]
            with self.subTest(dur=dur):
                self.assertEqual(framing.snap_to_cuts(SEGS, ovs, 0.15), [want])
                self.assertEqual(ovs[0]["dur"], 1.0)
        ovs = [{"id": "b", "at": 3.0, "dur": 1.98}]  # near the film's end (5.0): not a cut, stays
        self.assertEqual(framing.snap_to_cuts(SEGS, ovs, 0.15), [])
        ovs = [{"id": "c", "at": 3.0, "dur": 2.6}]  # past the talk's end (5.0): ends with it
        self.assertEqual(framing.snap_to_cuts(SEGS, ovs, 0.15), ["c end -0.6 s (talk ends)"])
        self.assertEqual(ovs[0]["dur"], 2.0)
        segs = [{"in": 10.0, "out": 13.0}, {"in": 20.0, "out": 22.0004}]  # talk ends at 5.0004
        ovs = [{"id": "endc", "at": 5.0, "dur": 2.0}]  # the end card after the talk, "at" rounded to ms (D3 2026-12-05)
        self.assertEqual(framing.snap_to_cuts(segs, ovs, 0.15), [])
        self.assertEqual(ovs[0]["dur"], 2.0)

    def test_seg_exact_end_card_at_the_whole_frame_talk_end_keeps_its_length(self):
        # a real short of 2026-12-16: pieces of 811.35 and 257.34 frames; with seg_exact the film is whole frames (talk end
        # 43.667 s) but the raw lengths end at 43.703 s, so the end card at 43.667 counted as "past the talk": 2 s -> 0.036 s
        segs = [{"in": 430.617, "out": 438.697}, {"in": 438.8, "out": 465.845}, {"in": 472.813, "out": 481.391}]
        end = round(timeline.total(segs, True), 3)
        ovs = [{"id": "endc", "at": end, "dur": 2.0}]
        self.assertEqual(framing.snap_to_cuts(segs, ovs, 0.15, exact=True), [])
        self.assertEqual(ovs[0]["dur"], 2.0)
        ovs = [{"id": "c", "at": end - 1.0, "dur": 2.6}]  # a card over the whole-frame talk end still ends with it
        self.assertEqual(framing.snap_to_cuts(segs, ovs, 0.15, exact=True), ["c end -1.6 s (talk ends)"])

    def test_a_card_later_in_its_shot_or_on_the_cut_stays(self):
        ovs = [{"id": "a", "at": 1.0, "dur": 1.0}, {"id": "b", "at": 3.0, "dur": 1.0}]
        self.assertEqual(framing.snap_to_cuts(SEGS, ovs, 0.3), [])
        self.assertEqual(ovs[0]["at"], 1.0)

    def test_card_hold_fills_the_window_a_snap_lengthened(self):
        self.assertEqual(framing.card_hold(4.84, 142), 0.107)  # i8b spis_350: file 4.733 s, window 4.84 s
        self.assertEqual(framing.card_hold(4.74, 142), 0.0)  # 4.7333 vs 4.74: under half a frame
        self.assertEqual(framing.card_hold(2.0, 60), 0.0)


if __name__ == "__main__":
    unittest.main()
