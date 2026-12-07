"""framing.tidy_moves: the zoom grammar of the face shots (Kamil 2026-12-07 review of the long, 1213.5 / 1352.1 / 2024.5).
The cases are the long's own EDL pieces around those times."""
import unittest

import framing


def seg(d, zoom, i=0.0):
    return {"in": i, "out": i + d, "zoom": zoom}


class TidyMovesTest(unittest.TestCase):
    def test_a_punch_just_before_the_cut_is_dropped(self):  # 1213.5: punch 1.47 s before the cut, then cut to 1.0
        s = [seg(5.7, 1.0), seg(10.0, {"a": 1.0, "b": 1.12, "t0": 8.528, "t1": 8.828}, 10), seg(8.5, {"a": 1.0, "b": 1.05, "t0": 0.0, "t1": 8.5}, 20)]
        out = framing.tidy_moves(s, [])
        assert s[1]["zoom"] == 1.0 and "10.00 late punch" in out
        assert s[2]["zoom"] == {"a": 1.0, "b": 1.05, "t0": 0.0, "t1": 8.5}  # a slow drift stays

    def test_cut_out_then_punch_in_again_becomes_one_level(self):  # 2024.5: 1.17 | cut to 1.12, punch to 1.24 at once
        s = [seg(6.7, 1.0), seg(8.8, {"a": 1.05, "b": 1.17, "t0": 0.05, "t1": 0.35}, 7), seg(9.5, {"a": 1.12, "b": 1.24, "t0": 0.0, "t1": 0.3}, 16), seg(5.7, 1.0, 26)]
        framing.tidy_moves(s, [])
        assert s[1]["zoom"] == {"a": 1.08, "b": 1.2, "t0": 0.05, "t1": 0.35}  # a cut in, then a punch in: kept (film_check long.punch), the cut a full step
        assert s[2]["zoom"] == 1.28  # no "back and in again": one step in on the cut, a full one (1.24 after 1.2 was a twitch)
        assert s[3]["zoom"] == 1.0   # a real step on the next cut stays

    def test_no_zoom_out_inside_a_shot_unless_a_card_comes(self):  # 1352.1: punch, then back to 1.0 at 3.0 s
        z = {"a": 1.0, "b": 1.12, "t0": 0.386, "t1": 0.686, "keys": [[0.0, 1.0], [0.386, 1.0], [0.686, 1.12], [2.676, 1.12], [3.026, 1.0]]}
        s = [seg(5.0, 1.0), seg(9.0, dict(z), 5)]
        framing.tidy_moves(s, [])
        assert s[1]["zoom"] == {"a": 1.0, "b": 1.12, "t0": 0.386, "t1": 0.686}  # the punch holds to the end of the shot
        s = [seg(5.0, 1.0), seg(9.0, dict(z), 5)]
        framing.tidy_moves(s, [{"id": "c", "at": 5.0 + 3.1, "dur": 3.0}])
        assert s[1]["zoom"]["keys"][-1] == [3.026, 1.0]  # the hand-off to a card a moment later stays

    def test_a_tiny_step_on_a_cut_becomes_a_full_step_and_the_shot_moves_with_it(self):
        s = [seg(5.0, 1.12), seg(6.0, {"a": 1.05, "b": 1.0, "t0": 0.0, "t1": 6.0}, 5)]
        framing.tidy_moves(s, [])
        assert s[1]["zoom"] == {"a": 1.04, "b": 1.0, "t0": 0.0, "t1": 6.0}  # 0.07 down -> 0.08 down, the drift kept (1.0 floor)
        s = [seg(5.0, 1.0), seg(6.0, 1.05, 5)]
        framing.tidy_moves(s, [])
        assert s[1]["zoom"] == 1.08  # up from 1.0 by a full step
        s = [seg(5.0, 1.05), seg(6.0, 1.0, 5)]
        framing.tidy_moves(s, [])
        assert s[1]["zoom"] == 1.13  # no room under 1.0: the other way

    def test_a_clean_film_is_left_alone(self):
        s = [seg(5.0, 1.0), seg(6.0, 1.12, 5), seg(4.0, {"a": 1.0, "b": 1.15, "t0": 1.5, "t1": 1.8}, 11)]
        before = [dict(x) for x in s]
        assert framing.tidy_moves(s, []) == [] and s == before


if __name__ == "__main__":
    unittest.main()
