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
    breakout.clean_edges = lambda it: it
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
