"""Tests for month_gate: dates inside the month, stated exceptions, no repeats across episodes."""
import month_gate


def seg(sid, date=None, url="https://example.com/a", title="", **kw):
    s = {"id": sid, "url": url, "card": {"title": title}, **kw}
    if date:
        s["event_date"] = date
    return s


def test_story_inside_month_passes():
    ok, _, det = month_gate.check({"month": "2026-11", "segments": [seg("a", "2026-11-13")]}, [])
    assert ok, det


def test_story_outside_month_without_reason_fails():
    ok, _, det = month_gate.check({"month": "2026-11", "segments": [seg("a", "2026-03")]}, [])
    assert not ok
    assert "outside 2026-11" in det[0]


def test_story_outside_month_with_reason_passes_and_is_listed():
    s = seg("a", "2026-12", outside_month="preview block")
    ok, _, det = month_gate.check({"month": "2026-11", "segments": [s]}, [])
    assert ok
    assert any("preview block" in d for d in det)


def test_missing_date_fails_but_exempt_segment_is_skipped():
    ok, _, det = month_gate.check({"month": "2026-11", "segments": [seg("a"), seg("b", sources_exempt="outro")]}, [])
    assert not ok
    assert det == ["a: no event_date"]


def test_missing_month_fails():
    ok, msg, _ = month_gate.check({"segments": []}, [])
    assert not ok
    assert "month" in msg


def test_repeat_of_earlier_episode_url_fails_ignoring_scheme_and_query():
    hist = [{"month": "2026-10", "id": "x", "title": "Old", "urls": ["example.com/a"]}]
    s = seg("a", "2026-11-02", url="https://www.example.com/a?utm=1")
    ok, _, det = month_gate.check({"month": "2026-11", "segments": [s]}, hist)
    assert not ok
    assert "repeats 2026-10 story x" in det[0]


def test_repeat_by_similar_title_fails():
    hist = [{"month": "2026-10", "id": "x", "title": "Jensen Huang returns to Nvidia", "urls": []}]
    s = seg("a", "2026-11-02", url="https://other.com/b", title="Jensen Huang returns to Nvidia!")
    ok, _, _ = month_gate.check({"month": "2026-11", "segments": [s]}, hist)
    assert not ok


def test_same_month_history_is_not_a_repeat_and_record_replaces_it(tmp_path):
    path = tmp_path / "history.json"
    script = {"month": "2026-11", "segments": [seg("a", "2026-11-02"), seg("b", sources_exempt="outro")]}
    assert month_gate.record(script, path) == 1
    assert month_gate.record(script, path) == 1
    ok, _, det = month_gate.check(script, month_gate.load_history(path))
    assert ok, det


def test_goto_urls_count_for_repeats():
    s = seg("a", "2026-11-02", actions=[{"at": "x", "goto": "https://gov.pl/page"}])
    assert month_gate.segment_urls(s) == {"example.com/a", "gov.pl/page"}


def test_history_gap_stops_when_registry_knows_an_unrecorded_month(tmp_path):
    reg = tmp_path / "blocks.json"
    reg.write_text('{"blocks": [{"id": "a", "months": ["2026-11"]}]}', encoding="utf-8")
    assert month_gate.history_gap("2026-12", [], reg) == ["2026-11"]
    assert month_gate.history_gap("2026-12", [{"month": "2026-11"}], reg) == []
    assert month_gate.history_gap("2026-11", [], reg) == []  # the month being made is not a gap
    assert month_gate.history_gap("2026-12", [], tmp_path / "none.json") == []
