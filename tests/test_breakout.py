import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location("breakout", Path(__file__).resolve().parent.parent / "breakout.py")
assert _spec and _spec.loader
breakout = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(breakout)


def test_windows_parse_and_refuse():
    assert breakout.windows("0.5-2,10-12.25") == [(0.5, 2.0), (10.0, 12.25)]
    for bad in ("2-1", "-1-2", "abc"):
        try:
            breakout.windows(bad)
        except ValueError:
            continue
        raise AssertionError(f"{bad!r} accepted")


def test_inside_pads_the_window():
    w = [(1.0, 2.0)]
    assert breakout.inside(0.85, w) and breakout.inside(2.15, w)
    assert not breakout.inside(0.7, w) and not breakout.inside(2.3, w)
