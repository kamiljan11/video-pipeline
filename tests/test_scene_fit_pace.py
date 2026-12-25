"""scene_fit.opening / scene_fit.pace (2026-12-19, a series of shorts against the reference channels): the hook title's *part* pops in early when
nothing else moves, and a long "cam": "grow" card gets camera focus beats on the words of its pieces"""
import unittest

import scene_fit


def card(cid: str, dur: float, els: list[dict], cam: str | None = "grow") -> dict:
    return {"id": cid, "type": "scene", "cam": cam, "dur": dur, "els": els}


HOOK = {"k": "head", "id": "title", "hook": True, "title": "Latawiec z gazety? *Lata*", "at": 0.0}


class OpeningTest(unittest.TestCase):
    def test_a_title_alone_at_the_start_pops_its_part_in(self):
        # the title from frame 1, an underline ring at 0.2 s (too thin to register), the fan on its word at 0.7 s
        sp = card("four", 4.0, [dict(HOOK), {"k": "ring", "id": "m4", "on": "title", "at": 0.2}, {"k": "fan", "id": "ways", "at": 0.7}])
        log = scene_fit.opening([sp], [0.0])
        self.assertEqual(sp["els"][0]["accent_at"], scene_fit.OPEN_POP)
        self.assertTrue(0.1 <= scene_fit.OPEN_POP <= 0.3, "inside the refs' band, not on frame 1")
        self.assertEqual(len(log), 1)

    def test_a_piece_in_by_open_by_already_moves_the_picture(self):
        sp = card("fault", 4.6, [dict(HOOK), {"k": "fan", "id": "signs", "at": 0.1}])  # passes as it is
        self.assertEqual(scene_fit.opening([sp], [0.0]), [])
        self.assertNotIn("accent_at", sp["els"][0])

    def test_no_starred_part_or_not_the_first_card_is_left_alone(self):
        plain = card("a", 4.0, [{**HOOK, "title": "Latawiec z gazety"}, {"k": "fan", "id": "f", "at": 1.0}])
        self.assertEqual(scene_fit.opening([plain], [0.0]), [])
        late = card("b", 4.0, [dict(HOOK)])
        self.assertEqual(scene_fit.opening([late], [2.0]), [], "the film does not start on this card")


class PaceTest(unittest.TestCase):
    def test_a_long_card_with_every_piece_in_at_once_gets_a_focus_on_a_word_of_a_piece(self):
        # the title and the fan in by 0.1 s, then 6.2 s without a big change
        sp = card("c", 6.3, [dict(HOOK), {"k": "fan", "id": "what", "at": 0.1}])
        words = [(round(0.4 * n, 2), ["what"]) for n in range(1, 15)]
        beats = scene_fit.focus_beats(sp, words)
        self.assertTrue(beats)
        t, i, d = beats[0]
        self.assertEqual(sp["els"][i]["id"], "what")
        self.assertIn(t, [w for w, _ in words], "on a word of the piece's thought")
        self.assertGreaterEqual(t - scene_fit.FOCUS_MOVE, 0.1 + scene_fit.READ_FREE, "no piece cut while it is read")
        self.assertLessEqual(t - 0.1, scene_fit.PACE + 0.4, "the first big change after the fan within the pace (+ the move)")
        self.assertTrue(scene_fit.FOCUS_MIN <= d <= scene_fit.FOCUS_D and t + d <= sp["dur"])

    def test_the_camera_is_back_on_the_whole_card_before_it_ends(self):
        # 2026-12-19: a focus ended 0.05 s before the next card came in, two big changes at once
        sp = card("c", 3.95, [dict(HOOK), {"k": "fan", "id": "what", "at": 0.1}])
        words = [(round(0.2 * n, 2), ["what"]) for n in range(1, 20)]
        for t, _, d in scene_fit.focus_beats(sp, words):
            self.assertLessEqual(t + d, sp["dur"] - scene_fit.END_AIR + 1e-6)

    def test_a_card_that_changes_often_enough_or_has_one_piece_gets_nothing(self):
        busy = card("busy", 6.0, [{"k": "big", "id": "a", "at": 0.0}, {"k": "tag", "id": "b", "at": 2.0}, {"k": "tag", "id": "c", "at": 4.0}])
        self.assertEqual(scene_fit.focus_beats(busy, [(t / 10, ["a"]) for t in range(60)]), [])
        alone = card("alone", 6.0, [{"k": "big", "id": "a", "at": 0.0}])
        self.assertEqual(scene_fit.focus_beats(alone, [(t / 10, ["a"]) for t in range(60)]), [], "one piece: framed alone already")

    def test_a_focus_keeps_out_of_the_grow_moves_and_marks_point_at_their_piece(self):
        # a mark's thought ("year" is a ring on the grid): the camera goes to the grid it marks
        sp = card("c", 5.4, [{"k": "big", "id": "title", "at": 0.0}, {"k": "grid", "id": "cells", "at": 0.6},
                             {"k": "ring", "id": "year", "on": "cells", "at": 2.0}])
        beats = scene_fit.focus_beats(sp, [(round(0.3 * n, 2), ["year"]) for n in range(1, 18)])
        self.assertTrue(beats)
        self.assertEqual(sp["els"][beats[0][1]]["id"], "cells")
        nxt = card("x", 8.0, [{"k": "big", "id": "a", "at": 0.0}, {"k": "fan", "id": "b", "at": 0.1}, {"k": "tag", "id": "c", "at": 4.0}])
        for t, _, d in scene_fit.focus_beats(nxt, [(round(0.2 * n, 2), ["b"]) for n in range(1, 40)]):
            self.assertFalse(t - scene_fit.FOCUS_MOVE < 4.05 and t + d > 4.05 - scene_fit.GROW_MOVE, "never across the tag's grow move")

    def test_pace_sets_focus_only_on_grow_cards_and_only_numbers(self):
        g = card("g", 6.3, [dict(HOOK), {"k": "fan", "id": "what", "at": 0.1}])
        fixed = card("f", 6.3, [dict(HOOK), {"k": "fan", "id": "what", "at": 0.1}], cam=None)  # a list camera is the card's own
        spans = {c: {"what": [10 + 0.4 * n for n in range(1, 15)]} for c in ("g", "f")}
        log = scene_fit.pace([g, fixed], [10.0, 10.0], spans)
        self.assertIn("focus", g)
        self.assertNotIn("focus", fixed)
        self.assertTrue(all(isinstance(v, (int, float)) for f in g["focus"] for v in f), "no words in the spec: the review key stays")
        self.assertTrue(any(line.startswith("pace g") for line in log))


if __name__ == "__main__":
    unittest.main()
