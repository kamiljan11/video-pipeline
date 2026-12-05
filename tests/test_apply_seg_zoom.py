import framing


def test_seg_zoom_sets_the_base_and_keeps_a_punch_on_the_shot():
    # D1 2026-12-05: "204.20": 1.0 replaced the 468 punch {"a": 1.2, "b": 1.32} with a flat 1.0, short.punch counted 0
    segs = [{"in": 204.2, "out": 208.0, "zoom": {"a": 1.2, "b": 1.32, "t0": 2.9, "t1": 3.2}},
            {"in": 112.483, "out": 113.6, "zoom": 1.15}, {"in": 10.0, "out": 12.0, "zoom": 1.15}]
    assert framing.apply_seg_zoom(segs, {"204.20": 1.0, "112.48": 1.09}) == ["204.20", "112.48"]
    assert segs[0]["zoom"] == {"a": 1.0, "b": 1.12, "t0": 2.9, "t1": 3.2}
    assert segs[1]["zoom"] == 1.09
    assert segs[2]["zoom"] == 1.15  # no override: untouched
    # a keyed zoom (beat grammar) has no a/b: the override is the plain level, as before
    keyed = [{"in": 5.0, "out": 6.0, "zoom": {"keys": [[0, 1.0], [0.3, 1.1]]}}]
    framing.apply_seg_zoom(keyed, {"5.00": 1.05})
    assert keyed[0]["zoom"] == 1.05


def test_seg_zoom_moves_the_beat_keys_of_a_punch_too():
    segs = [{"in": 7.0, "out": 9.0, "zoom": {"a": 1.15, "b": 1.27, "t0": 0.5, "t1": 0.8, "keys": [[0.0, 1.15], [0.5, 1.15], [0.8, 1.27]]}}]
    framing.apply_seg_zoom(segs, {"7.00": 1.0})
    assert segs[0]["zoom"]["keys"] == [[0.0, 1.0], [0.5, 1.0], [0.8, 1.12]]
    assert (segs[0]["zoom"]["a"], segs[0]["zoom"]["b"]) == (1.0, 1.12)
