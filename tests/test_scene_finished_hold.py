"""a drawn screen stays whole >= SCENE_HOLD s after its last drawing move (Kamil 2026-12-14 "jak juz narysujesz wszystko na
danym ekranie i to znika ... czasami znika za szybko"): film_check.scene_last_in counts pieces, acts and written values."""
import film_check


def test_last_move_counts_acts_and_set():
    sp = {"els": [{"at": 0.0, "acts": [{"do": "enter", "at": 0.0, "d": 0.45}, {"do": "lift", "at": 8.1}]},
                  {"at": 8.98}, {"at": 2.0, "set": [[9.5, "tak"]]}]}
    assert film_check.scene_last_in(sp) == 10.1  # the written value at 9.5 + 0.6
    assert film_check.scene_last_in({"els": [{"at": 3.0, "acts": [{"do": "exit", "at": 11.0}]}]}) == 3.0  # leaving is not drawing


def test_the_long_of_2026_12_14_shape_fails_and_a_held_screen_passes():
    sp = {"type": "scene", "dur": 9.0, "els": [{"at": 0.0, "acts": [{"do": "lift", "at": 8.1}]}]}
    assert 9.0 - film_check.scene_last_in(sp) < film_check.SCENE_HOLD
    sp["dur"] = 11.2
    assert sp["dur"] - film_check.scene_last_in(sp) >= film_check.SCENE_HOLD


def test_scene_beat_exempts_only_the_held_final_screen():
    ts = [0.0, 2.0, 4.0, 8.0]  # finished at 4.0, held 4.0 s to the end: allowed (<= SCENE_HOLD + 1.5)
    assert film_check.still_gaps(ts, 8.0) == [(2.0, 0.0), (2.0, 2.0)]
    assert (4.5, 4.0) in film_check.still_gaps([0.0, 2.0, 4.0, 8.5], 8.5)  # held too long: still counted
    assert (4.0, 2.0) in film_check.still_gaps([0.0, 2.0, 6.0, 7.0], 7.0)  # a still gap mid-scene is never exempt
