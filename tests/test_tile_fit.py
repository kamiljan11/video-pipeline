"""tile_fit.py: the anchor solved from the measured top of the head is the crop framing.tall_crop makes."""
import framing
import tile_fit

W, H, BW, BH = 1080, 1920, 900, 520


def test_crop_top_matches_framing():
    for hr in (340, 370, 400):
        for anc in (0.42, 0.47, 0.52):
            assert tile_fit.crop_top(700.0, W, H, BW, BH, hr, anc) == framing.tall_crop(W, H, 700.0, BW, BH, hr, anc)[2]


def test_fit_keeps_crop_above_head():
    face_px, head_top = 760.0, 380.0
    f = tile_fit.fit(face_px, head_top, W, H, BW, BH, 340)
    assert f["ok"]
    top = tile_fit.crop_top(face_px, W, H, BW, BH, 340, f["face_anchor"])
    assert top < head_top  # the crop starts above the row from which head_cut fires
    lower = tile_fit.crop_top(face_px, W, H, BW, BH, 340, round(f["face_anchor"] - 0.01, 2))
    assert lower > f["y0_max"]  # the smallest anchor that fits: 0.01 less no longer does


def test_fit_head_at_picture_top_is_not_ok():
    assert not tile_fit.fit(760.0, 5.0, W, H, BW, BH, 340)["ok"]


def test_fit_too_low_anchor_flagged():
    f = tile_fit.fit(1000.0, 300.0, W, H, BW, BH, 340)
    assert f["face_anchor"] > tile_fit.ANCHOR_MAX and not f["ok"]


def test_groups_like_assemble():
    edl = {"overlays": [{"split": True, "breakout": 370, "face_box": [90, 1400, 900, 520], "face_anchor": 0.47, "at": 1.0, "dur": 2.0},
                        {"split": True, "breakout": 370, "face_box": [90, 1400, 900, 520], "face_anchor": 0.47, "at": 5.0, "dur": 1.5},
                        {"split": True, "at": 9.0, "dur": 1.0}]}
    assert tile_fit.groups(edl) == {((90, 1400, 900, 520), 0.47, 1.0, 370): "1.000-3.000,5.000-6.500"}


def test_top_row_is_where_head_cut_starts():
    """the measured head top is exactly the first crop offset at which breakout.head_cut fires (same rows, alpha, columns)"""
    import numpy as np

    import breakout
    rng = np.random.default_rng(7)
    for _ in range(30):
        m = np.zeros((200, 120), np.float32)
        top, left, right = int(rng.integers(5, 150)), int(rng.integers(0, 50)), int(rng.integers(60, 120))
        m[top:, left:right] = 1.0
        m[top - 2:top, left + 10:right - 10] = float(rng.uniform(0.2, 0.9))  # a soft hair edge
        r = tile_fit.top_row(m, breakout.TOP_ALPHA, breakout.TOP_COLS, breakout.TOP_ROWS)
        cut = [breakout.head_cut(m[k:]) for k in range(200 - breakout.TOP_ROWS)]
        assert cut.index(True) == r


def test_fit_on_landscape_source():
    """a landscape recording of 2560 x 1440: the crop stays inside the picture"""
    w, h, face_px = 2560, 1440, 0.42 * 1440
    f = tile_fit.fit(face_px, 230.0, w, h, BW, BH, 370)
    assert f["ok"]
    top = tile_fit.crop_top(face_px, w, h, BW, BH, 370, f["face_anchor"])
    assert top == framing.tall_crop(w, h, face_px, BW, BH, 370, f["face_anchor"])[2]
    assert top < 230.0
