import watch as w

PARTS = [("00-intro", 0, 10), ("02-ipo", 10, 80), ("09-glos", 80, 125), ("17-koniec", 125, 150)]


def test_timeline_follows_the_concat_list(tmp_path):
    (tmp_path / "list.txt").write_text("file 'parts/00-intro.mp4'\nfile 'parts/02-ipo.mp4'\n")
    assert w.timeline(tmp_path / "list.txt", length=lambda p: {"00-intro": 10, "02-ipo": 70}[p.stem]) == \
        [("00-intro", 0.0, 10.0), ("02-ipo", 10.0, 80.0)]


def test_frozen_picture_fails_inside_a_story_but_not_on_the_end_screen():
    out = w.frozen(PARTS, [(20, 30), (130, 150), (85, 88)])
    assert out == ["02-ipo 20-30s picture frozen 10 s"]


def test_air_time_is_checked_against_the_tier_with_slack():
    segs = [{"id": "02-ipo", "strength": {"tier": "glowny"}}, {"id": "09-glos", "strength": {"tier": "krotki"}},
            {"id": "17-koniec", "strength": {"tier": "redakcja"}}]
    assert w.tier_problems(segs, PARTS) == ["09-glos 45 s, tier krotki wants 10-20 s"]


def test_a_phrase_in_three_segments_is_a_tic():
    t = "i to jest naprawdę ważna rzecz dla was"
    segs = [{"id": "a", "text": t}, {"id": "b", "text": "Bo " + t}, {"id": "c", "text": t + " dziś"}, {"id": "d", "text": "inne"}]
    assert any("a, b, c" in r for r in w.repeats(segs))
    assert w.repeats(segs[:2]) == []


def test_review_must_be_for_this_film_cover_every_segment_and_be_all_ok():
    good = {"video": "f1", "whole": "płynie", "segments": {p: {"ok": True} for p, _, _ in PARTS}}
    assert w.review_problems(good, PARTS, "f1") == []
    assert "look again" in w.review_problems(good, PARTS, "f2")[0]
    bad = {**good, "segments": {**good["segments"], "02-ipo": {"ok": False, "notes": "baner cookies"}}}
    bad["segments"].pop("09-glos")
    assert w.review_problems(bad, PARTS, "f1") == ["09-glos: not reviewed", "02-ipo: baner cookies"]
