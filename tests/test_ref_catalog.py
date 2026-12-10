import ref_catalog


def test_screens_split_long_shots_and_drop_flashes():
    s = ref_catalog.screens([1.0, 1.1, 7.0], 8.0)
    assert s[0] == (0.0, 1.0)
    assert (1.0, 4.0) in s and (4.0, 7.0) in s  # 6 s shot -> 2 screens of 3 s; the 0.1 s flash at 1.1 joined it
    assert s[-1] == (7.0, 8.0)
    assert ref_catalog.screens([], 2.0) == [(0.0, 2.0)]


def test_shares_count_screens_and_shorts():
    r = ref_catalog.shares([["face_full", "face_full", "chart"], ["face_full"]])
    assert r["face_full"] == {"screens_pct": 75.0, "shorts_pct": 100.0}
    assert r["chart"] == {"screens_pct": 25.0, "shorts_pct": 50.0}
    assert ref_catalog.shares([]) == {}
