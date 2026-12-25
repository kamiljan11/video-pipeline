"""long.zoom_breath (Kamil 2026-12-14 "lekkiego pulsowania ekranu 0%-5%-7% w te i spowrotem ... malo zauwazalnego okiem"):
the picture of him eases between zoom levels on most of the long's pieces, slowly enough to stay unseen."""
from types import SimpleNamespace
from typing import cast

import film_check


def breath(segs):
    f = SimpleNamespace(edl={"segments": segs})
    return film_check.Film.zoom_breath(cast(film_check.Film, f))


def seg(i, d, zoom):
    return {"in": i, "out": i + d, "zoom": zoom}


def test_breathing_pieces_pass():
    lv = [1.0, 1.05, 1.07, 1.05, 1.0]
    segs = [seg(i * 8, 8, {"a": lv[i % 4], "b": lv[i % 4 + 1], "t0": 0.0, "t1": 8.0}) for i in range(10)]
    ok, msg = breath(segs)
    assert ok, msg


def test_a_still_long_fails():
    ok, msg = breath([seg(i * 8, 8, 1.0) for i in range(10)])
    assert not ok and "breathing 0%" in msg


def test_short_pieces_do_not_count_and_a_fast_move_fails():
    segs = [seg(i * 2, 2, 1.0) for i in range(10)]  # under 3 s: not judged, nothing to breathe over
    assert not breath(segs)[0]
    segs = [seg(i * 8, 8, {"a": 1.0, "b": 1.07, "t0": 0.0, "t1": 2.5}) for i in range(10)]  # 7 % in 2.5 s: seen as a zoom
    ok, msg = breath(segs)
    assert not ok and "too fast" in msg


def test_a_punch_is_not_a_breath():
    segs = [seg(i * 8, 8, {"a": 1.0, "b": 1.2, "t0": 0.0, "t1": 0.4}) for i in range(10)]
    assert not breath(segs)[0]


def test_only_his_full_screen_face_is_judged():
    """a long of 2026-12-14: 621 of 1244 s lay under cards, where the camera stands still on purpose: 14 % of all the
    pieces could never be 60 %. The time under a card is not his full-screen face."""
    segs = [seg(0, 10, {"a": 1.0, "b": 1.05, "t0": 0.0, "t1": 10.0}), seg(10, 30, 1.0)]
    f = SimpleNamespace(edl={"segments": segs, "overlays": [{"id": "card", "at": 10.0, "dur": 30.0}]})
    ok, msg = film_check.Film.zoom_breath(cast(film_check.Film, f))
    assert ok and "100% of 10 s of full-screen face" in msg, msg
    f.edl["overlays"] = []  # the same shots with no card: 30 s of still face
    assert not film_check.Film.zoom_breath(cast(film_check.Film, f))[0]


def test_the_slow_ease_after_a_punch_counts_and_the_punch_does_not():
    keys = [[0.0, 1.0], [1.0, 1.0], [1.3, 1.2], [9.0, 1.25]]
    ok, msg = breath([seg(i * 9, 9, {"a": 1.0, "b": 1.25, "t0": 1.0, "t1": 1.3, "keys": keys}) for i in range(5)])
    assert ok and "86%" in msg, msg  # 7.7 of 9 s


def test_breathe_on_eases_still_face_shots_in_and_leaves_the_card_alone():
    import framing
    segs = [seg(0, 8, {"a": 1.0, "b": 1.2, "t0": 1.0, "t1": 1.3}),   # punched, then held: eases on to its end
            seg(8, 8, 1.1),                                          # one level, a card from its 5th second
            seg(16, 8, {"a": 1.0, "b": 1.2, "t0": 0.5, "t1": 0.8}),  # punched under a card: left as it is
            seg(24, 2, 1.0),                                         # too short to breathe
            seg(26, 8, {"a": 1.2, "b": 1.0, "t0": 6.0, "t1": 6.5})]  # ends lower (the hand-off to a card): no ease after it
    ovs = [{"at": 13.0, "dur": 3.0}, {"at": 16.0, "dur": 8.0}]
    done = framing.breathe_on(segs, ovs)
    assert done == ["0.00", "8.00"]
    assert segs[0]["zoom"]["keys"][-1] == [8.0, 1.25] and segs[0]["zoom"]["b"] == 1.25  # in, never back out
    assert segs[1]["zoom"] == {"a": 1.1, "b": 1.15, "t0": 0.0, "t1": 5.0}  # over the face, still under the card
    assert segs[2]["zoom"] == {"a": 1.0, "b": 1.2, "t0": 0.5, "t1": 0.8} and segs[3]["zoom"] == 1.0
    assert framing.breathe_on([seg(0, 8, 1.37)], []) == []  # at the zoom cap: nothing to ease into
    ok, msg = breath(segs[:2])
    assert ok, msg


def test_breathe_on_leaves_a_zoom_it_cannot_read():
    import framing

    # a zoom without keys and without a/b/t0/t1 is skipped, not a KeyError that stops build_edl
    odd = seg(0, 8, {"a": 1.0})
    assert framing.breathe_on([odd], []) == []
    assert odd["zoom"] == {"a": 1.0}

