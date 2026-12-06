import json
import math

import card_clock


def close(a, b, tol=0.01):
    return all(math.isclose(x, y, abs_tol=tol) for x, y in zip(a, b, strict=True)) if isinstance(a, tuple) else math.isclose(a, b, abs_tol=tol)


def raises(fn, text):
    try:
        fn()
    except ValueError as e:
        return text in str(e)
    return False


def _words(times):  # [(from, to)] s -> whisper words
    return [{"offsets": {"from": int(a * 1000), "to": int(b * 1000)}, "text": "w"} for a, b in times]


# words 0-3: 10.0-13.0 with a 2 s pause after word 1; keep (0, 3) is cut into two pieces around the pause, keep (4, 5) later
W = _words([(10.0, 10.5), (10.6, 11.0), (13.0, 13.5), (13.6, 14.0), (20.0, 20.5), (20.6, 21.0)])
SEGS = [{"in": 9.9, "out": 11.3}, {"in": 12.8, "out": 14.16}, {"in": 19.9, "out": 21.16}]
KEEPS = [(0, 3), (4, 5)]


def _clock(tmp_path, keeps=KEEPS, segs=SEGS):
    (tmp_path / "plan.json").write_text(json.dumps({"keeps": [list(k) for k in keeps]}))
    (tmp_path / "edl.json").write_text(json.dumps({"segments": segs}))
    return card_clock.Clock(W, KEEPS, tmp_path / "edl.json", tmp_path / "plan.json")


def test_times_after_a_shortened_pause_are_film_times(tmp_path):
    c = _clock(tmp_path)
    assert c.on_film
    assert close(c.rel(0, 2), 1.4 + 0.2)  # source says 3.0 s; the 2 s pause was cut to 0.2 s
    assert close(c.dur(0, 99.0), 1.4 + 1.36, 0.001)  # the keep on film, not the source estimate
    assert close(c.rel(4, 5), 0.7)
    assert close(c.span(4), (2.76, 4.02), 0.001)  # the next card starts where this one ends: no overlap


def test_pass_one_and_other_keeps_fall_back_to_source_times(tmp_path):
    c = card_clock.Clock(W, KEEPS, tmp_path / "edl.json", tmp_path / "plan.json")  # no files yet
    assert not c.on_film and c.rel(0, 2) == 3.0 and c.dur(0, 4.25) == 4.25
    c2 = _clock(tmp_path, keeps=[(0, 1), (4, 5)])  # edl.json was cut for other keeps: never used
    assert not c2.on_film and c2.rel(0, 2) == 3.0


def test_a_keep_with_no_segment_is_named(tmp_path):
    c = _clock(tmp_path, segs=[{"in": 9.9, "out": 11.3}])
    assert raises(lambda: c.span(4), "keep 4-5")


def test_adjacent_keeps_never_share_a_piece(tmp_path):
    # keeps (0, 1) and (2, 3) touch: the short piece 10.75-11.1 (end of keep 0) starts inside keep 2's old 0.5 s window
    keeps = [(0, 1), (2, 3)]
    w = _words([(10.0, 10.5), (10.6, 11.0), (11.2, 11.6), (11.7, 12.0)])
    segs = [{"in": 9.9, "out": 10.55}, {"in": 10.75, "out": 11.1}, {"in": 11.15, "out": 12.16}]
    (tmp_path / "plan.json").write_text(json.dumps({"keeps": [list(k) for k in keeps]}))
    (tmp_path / "edl.json").write_text(json.dumps({"segments": segs}))
    c = card_clock.Clock(w, keeps, tmp_path / "edl.json", tmp_path / "plan.json")
    assert close(c.span(0), (0.0, 1.0), 0.001)
    assert close(c.span(2), (1.0, 2.01), 0.001)  # starts where keep 0 ends: one card at a time
    assert raises(lambda: c.span(5), "word 5: in no keep")


def test_a_card_over_two_keeps_counts_only_the_kept_words(tmp_path):  # D1 2026-12-05: edl1 failed, the card ran into the next
    c = card_clock.Clock(W, KEEPS, tmp_path / "edl.json", tmp_path / "plan.json")  # pass 1, no cut yet
    assert c.dur_over(0, 4) == round((14.0 + 0.05 - 10.0) + (21.0 + 0.05 - 20.0), 2)  # not 21.05 - 10.0: the 6 s gap was cut
    assert close(_clock(tmp_path).dur_over(0, 4), 4.02, 0.001)  # on the film: start of keep 0 to the end of keep 4


def test_a_card_may_start_inside_its_keep_after_words_on_the_face(tmp_path):  # layout rhythm vs refs, D2 2026-12-05
    c = _clock(tmp_path)
    assert close(c.span(2), (1.4 + 0.2, 2.76), 0.001)  # word 2 on the film (after the shortened pause) to keep 0's end
    assert close(c.rel(2, 3), 0.6) and close(c.dur(2, 99.0), 2.76 - 1.6, 0.001)
    p1 = card_clock.Clock(W, KEEPS, tmp_path / "none.json", tmp_path / "none.json")  # pass 1: source seconds from word 2
    assert p1.rel(2, 3) == 0.6 and p1.dur_over(2, 4) == round((14.0 + 0.05 - 13.0) + (21.0 + 0.05 - 20.0), 2)
    cut = _clock(tmp_path, segs=[{"in": 9.9, "out": 11.3}, {"in": 19.9, "out": 21.16}])  # keep 0's second piece was cut away
    assert raises(lambda: cut.span(3), "word 3: cut from the film")


def test_a_keep_with_its_live_end_is_the_same_cut(tmp_path):  # 2026-12-06: [w0, w1, {"t1"}] turned the long's clock off
    (tmp_path / "plan.json").write_text(json.dumps({"keeps": [[0, 3], [4, 5, {"t1": 21.16}]]}))
    (tmp_path / "edl.json").write_text(json.dumps({"segments": SEGS}))
    c = card_clock.Clock(W, [(0, 3), (4, 5, {"t1": 21.16})], tmp_path / "edl.json", tmp_path / "plan.json")
    assert c.on_film and close(c.rel(4, 5), 0.7)
