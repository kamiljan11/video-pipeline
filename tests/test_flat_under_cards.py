import framing


def seg(a, b, z):
    return {"in": a, "out": b, "zoom": z}


def test_zoom_flattened_only_under_box_cards():
    segs = [seg(0, 2, 1.2), seg(10, 12, 1.1), seg(20, 22, 1.15), seg(30, 32, {"t0": 0.5, "a": 1, "b": 1.2}), seg(40, 42, 1.3)]
    ovs = [{"at": 0.5, "dur": 1.0, "split": True}, {"at": 2.5, "dur": 1.0, "layout": "full"},
           {"at": 4.1, "dur": 0.5, "corner": True}, {"at": 6.0, "dur": 1.0, "layout": "split_full"}]
    assert framing.flat_under_cards(segs, ovs) == ["0.00", "20.00", "30.00"]
    assert [s["zoom"] for s in segs] == [1.0, 1.1, 1.0, 1.0, 1.3]


def test_touching_card_does_not_flatten():
    segs = [seg(0, 2, 1.2)]
    assert framing.flat_under_cards(segs, [{"at": 2.0, "dur": 1.0, "split": True}]) == []


def test_card_lead_in_at_the_segment_end_keeps_the_zoom():
    segs = [seg(0, 2, 1.15)]
    assert framing.flat_under_cards(segs, [{"at": 1.88, "dur": 4.0, "split": True}]) == []
    assert framing.flat_under_cards(segs, [{"at": 1.5, "dur": 4.0, "split": True}]) == ["0.00"]


def test_a_punch_back_at_one_before_the_box_stays_and_one_still_in_under_it_goes():
    k = lambda back_t, back_z: {"a": 1.0, "b": 1.12, "t0": 0.2, "t1": 0.5, "keys": [[0.0, 1.0], [0.2, 1.0], [0.5, 1.12], [back_t - 0.35, 1.12], [back_t, back_z]]}
    ovs = [{"at": 3.0, "dur": 2.0, "split": True}]
    segs = [{"in": 0.0, "out": 5.0, "zoom": k(2.95, 1.0)}]
    assert framing.flat_under_cards(segs, ovs) == [] and segs[0]["zoom"]["keys"][2][1] == 1.12
    segs = [{"in": 0.0, "out": 5.0, "zoom": k(3.5, 1.0)}]  # still zoomed when the box comes
    assert framing.flat_under_cards(segs, ovs) == ["0.00"] and segs[0]["zoom"] == 1.0
