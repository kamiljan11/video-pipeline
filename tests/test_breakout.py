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
        def reset(self, shot): calls.append(("reset", int(shot[0][0, 0, 0]), [int(f[0, 0, 0]) for f in shot]))
        def __call__(self, fr): return np.zeros(fr.shape[:2], np.float32)

    monkeypatch.setattr(breakout, "Matter", FakeMatter)
    monkeypatch.setattr(breakout, "frames", lambda *a: (np.full((2, 2, 3), i, np.uint8) for i in range(90)))
    list(breakout.mattes(Path("rough.mkv"), "", 2, 2, [(0.3, 0.6), (2.0, 2.5)], frozenset({70})))
    assert [c[1] for c in calls] == [3, 54, 70]  # first frame of each padded window (0.1 s, 1.8 s) and the cut at frame 70
    # each reset sees its shot ahead: up to WARM_AHEAD frames after it, never past the next cut or the window's end
    assert calls[0][2] == list(range(3, 3 + 1 + breakout.WARM_AHEAD))
    assert calls[1][2] == list(range(54, 54 + 1 + breakout.WARM_AHEAD))
    assert calls[2][2][-1] <= 78  # window 2.0-2.5 s padded ends at 2.6 s = frame 78


def test_reset_look_ahead_stops_at_the_next_cut(monkeypatch):
    import numpy as np
    calls = []

    class FakeMatter:
        def __init__(self, ratio): pass
        def reset(self, shot): calls.append([int(f[0, 0, 0]) for f in shot])
        def __call__(self, fr): return np.zeros(fr.shape[:2], np.float32)

    monkeypatch.setattr(breakout, "Matter", FakeMatter)
    monkeypatch.setattr(breakout, "frames", lambda *a: (np.full((2, 2, 3), i, np.uint8) for i in range(90)))
    out = list(breakout.mattes(Path("rough.mkv"), "", 2, 2, [(0.0, 2.0)], frozenset({10, 13})))
    assert len(out) == 90  # frames read ahead are still matted in their turn, none lost
    assert calls[1:] == [[10, 11, 12], list(range(13, 22))]  # the shot of frame 10 ends at the cut at 13



def test_a_new_picture_is_a_source_cut_and_motion_is_not():
    """2026-12-24: an insert baked into the source is a cut the EDL does not know; the matte state must restart"""
    import numpy as np
    rng = np.random.default_rng(0)
    a = rng.integers(0, 256, (96, 54, 3), dtype=np.uint8)
    moved = np.clip(a.astype(int) + 6, 0, 255).astype(np.uint8)  # light change / small motion
    other = rng.integers(0, 256, (96, 54, 3), dtype=np.uint8)
    assert not breakout.jump(a, moved)
    assert breakout.jump(a, other)


def test_the_matte_restarts_at_a_cut_inside_the_source():
    """2026-12-24 s1: an insert baked into the source is not in --cuts; the matte state must still restart at it"""
    import numpy as np
    a = np.zeros((8, 8, 3), np.uint8); b = np.full((8, 8, 3), 200, np.uint8)
    resets = []

    class Fake:
        def __init__(self, ratio): pass
        def reset(self, shot): resets.append(len(shot))
        def __call__(self, fr): return np.zeros((8, 8), np.float32)
    old_m, old_f = breakout.Matter, breakout.frames
    breakout.Matter, breakout.frames = Fake, lambda *_: iter([a, a, a, b, b])
    try:
        out = list(breakout.mattes(Path("x"), "8:8:0:0", 8, 8, [(0.0, 10.0)]))
    finally:
        breakout.Matter, breakout.frames = old_m, old_f
    assert len(out) == 5
    assert resets == [3, 2]  # at the window start (a, a, a) and at the source cut (b, b), not one shot across both


def test_the_cache_key_changes_with_the_source_cut_rule():
    import tempfile
    f = Path(tempfile.mkstemp()[1]); f.write_bytes(b"x" * 100)
    k1 = breakout.key(f, ["a"]); old = breakout.CUT_DIFF
    try:
        breakout.CUT_DIFF = old + 1; k2 = breakout.key(f, ["a"])
    finally:
        breakout.CUT_DIFF = old
    assert k1 != k2
