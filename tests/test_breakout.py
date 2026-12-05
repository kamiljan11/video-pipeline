from pathlib import Path

import breakout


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


def test_head_cut_at_the_crop_top():
    import numpy as np
    m = np.zeros((100, 50), np.float32)
    assert not breakout.head_cut(m)
    m[0:10, 20:30] = 1.0  # hair across the top rows
    assert breakout.head_cut(m)
    m2 = np.zeros((100, 50), np.float32); m2[8:60, 20:30] = 1.0  # head with room above it
    assert not breakout.head_cut(m2)


def test_cache_key_follows_bytes_and_settings_not_mtime(tmp_path):
    import os
    src = tmp_path / "rough.mkv"; src.write_bytes(b"a" * 1000)
    k = breakout.key(src, ["1080:978:0:0", "900:815", "0-1"])
    os.utime(src, (1, 1))
    assert breakout.key(src, ["1080:978:0:0", "900:815", "0-1"]) == k  # rewritten with the same bytes: reused
    assert breakout.key(src, ["1080:978:0:2", "900:815", "0-1"]) != k  # other crop
    src.write_bytes(b"b" * 1000)
    assert breakout.key(src, ["1080:978:0:0", "900:815", "0-1"]) != k  # other picture
    old = breakout.RATIO
    try:
        breakout.RATIO = 0.5
        src.write_bytes(b"a" * 1000)
        assert breakout.key(src, ["1080:978:0:0", "900:815", "0-1"]) != k  # other matte setting
    finally:
        breakout.RATIO = old


def _run_main(tmp_path, frames, win):
    import numpy as np
    src = tmp_path / "rough.mkv"; src.write_bytes(b"x" * 100)
    out = tmp_path / "m.mkv"
    saved = breakout.mattes, breakout.clean_edges
    breakout.mattes = (lambda *a: iter([np.asarray(f, np.float32) for f in frames]))
    breakout.clean_edges = lambda it, *_cuts: it  # stub with the real signature (mattes, cuts)
    try:
        breakout.main(["--src", str(src), "--crop", "1080:978:0:0", "--size", "16:16", "--win", win, "--out", str(out)])
        return None, out
    except SystemExit as e:
        return str(e), out
    finally:
        breakout.mattes = (saved[0]); breakout.clean_edges = saved[1]


def test_gates_stop_a_cut_head_and_a_short_source(tmp_path):
    import numpy as np
    cut = np.zeros((16, 16)); cut[0:6, 4:12] = 1.0
    msg, out = _run_main(tmp_path, [cut] * 30, "0-0.9")
    assert msg and "hair cut flat" in msg and not out.exists()
    msg, out = _run_main(tmp_path, [np.zeros((16, 16))] * 5, "0-2")
    assert msg and "too short" in msg and not out.exists()
    ok = np.zeros((16, 16)); ok[6:14, 4:12] = 1.0
    msg, out = _run_main(tmp_path, [ok] * 30, "0-0.9")
    assert msg is None and out.exists()


def test_clean_edges_never_mixes_two_shots():
    """i8b 14.79 s: the frame after a jump cut carried a ghost of the previous shot's matte (Kamil "cos glitchuje")"""
    import numpy as np

    import behind
    a, b = np.zeros((40, 40), np.float32), np.ones((40, 40), np.float32)
    seq = [a] * 6 + [b] * 6
    mixed = list(behind.clean_edges(iter(seq)))
    clean = list(behind.clean_edges(iter(seq), cuts=[6]))
    assert len(clean) == len(seq)
    assert mixed[6][20, 20] < 0.99  # without the cut the mean reaches back into the previous shot
    assert clean[6][20, 20] > 0.99 and clean[5][20, 20] < 0.01  # with it, each side is its own shot


def test_cut_frames_from_seconds():
    assert breakout.cut_frames("14.791,22.644") == frozenset({444, 679})
    assert breakout.cut_frames("") == frozenset()


def test_rvm_state_reset_at_each_window_start(monkeypatch):
    """review 2026-12-05 code-2: a window after a gap starts from a reset state, not the earlier shot's"""
    import numpy as np
    calls = []

    class FakeMatter:
        def __init__(self, ratio): pass
        def reset(self, fr): calls.append(("reset", int(fr[0, 0, 0])))
        def __call__(self, fr): return np.zeros(fr.shape[:2], np.float32)

    monkeypatch.setattr(breakout, "Matter", FakeMatter)
    monkeypatch.setattr(breakout, "frames", lambda *a: (np.full((2, 2, 3), i, np.uint8) for i in range(90)))
    list(breakout.mattes(Path("rough.mkv"), "", 2, 2, [(0.3, 0.6), (2.0, 2.5)], frozenset({70})))
    assert [i for _, i in calls] == [3, 54, 70]  # first frame of each padded window (0.1 s, 1.8 s) and the cut at frame 70
