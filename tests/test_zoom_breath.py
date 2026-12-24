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
