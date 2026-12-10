"""framing.push_on: a beat push adds one move to the zoom keys, never a dip-and-punch (Kamil 2026-12-06: the zoom pulsed)."""
from types import SimpleNamespace
from typing import Any, cast

import film_check
import framing


def test_a_push_adds_one_rising_move_after_the_last_key():
    z: dict[str, Any] = {"a": 1.0, "b": 1.1, "t0": 0.0, "t1": 1.0}
    assert framing.push_on(z, 0.5, 0.3)
    assert z["keys"][-2:] == [[1.2, 1.1], [1.5, 1.18]]  # starts after the last key + 0.2, from where the zoom is
    vals = [v for _, v in z["keys"]]
    assert vals == sorted(vals) and z["b"] == 1.18
    ts = [t for t, _ in z["keys"]]
    assert ts == sorted(ts)


def test_at_the_cap_there_is_no_move():
    z = {"a": 1.0, "b": framing.ZOOM_CAP, "t0": 0.0, "t1": 1.0}
    assert not framing.push_on(z, 2.0, 0.3) and "keys" not in z
    z = {"a": 1.0, "b": framing.ZOOM_CAP - 0.02, "t0": 0.0, "t1": 1.0}
    assert not framing.push_on(z, 2.0, 0.3)  # < 0.03 left: a twitch, not a push


def test_pushes_never_make_a_zoom_pulse():
    z: dict[str, Any] = {"a": 1.0, "b": 1.05, "t0": 0.0, "t1": 0.5}
    for t in (0.6, 0.9, 1.2, 1.5):
        framing.push_on(z, t, 0.3)
    f = SimpleNamespace(edl={"segments": [{"src": 0.0, "dur": 10.0, "zoom": z}]})
    ok, msg = film_check.Film.zoom_pulse(cast(film_check.Film, f))
    assert ok, msg
