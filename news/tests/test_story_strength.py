import story_strength as ss


def fake(results):
    return lambda q, month, polish: results[q]


def test_stories_are_rated_within_their_own_pool_and_round_ups_are_editorial():
    segs = [{"id": "p1", "query": "lektor wyrok"}, {"id": "p2", "query": "gus"},
            {"id": "02", "query": "ipo"}, {"id": "03", "query": "drone"}, {"id": "16"}]
    res = {"lektor wyrok": [("Rzeczpospolita", "a"), ("TVN24", "b"), ("Onet", "c"), ("Unknown blog", "d")],
           "gus": [("Bankier.pl", "e")],
           "ipo": [("Reuters", "f"), ("CNBC", "g"), ("CNBC", "h")],
           "drone": [("Engadget", "i")]}
    out = {s["id"]: s["strength"] for s in ss.measure(segs, "2026-11", fetch=fake(res))}
    assert out["p1"]["score"] == 4 and out["p1"]["tier"] == "glowny"   # Rzeczpospolita x2 + TVN24 + Onet, blog ignored
    assert out["p2"]["tier"] == "krotki"                               # 1 / 4
    assert out["02"]["score"] == 3 and out["02"]["tier"] == "glowny"   # Reuters x2 + CNBC once
    assert out["03"]["tier"] == "sredni"                               # 1 / 3
    assert out["16"]["tier"] == "redakcja"


def test_month_range_rolls_over_the_year():
    assert ss.month_range("2026-12") == ("2026-12-01", "2027-01-01")


def test_a_story_measured_with_the_same_query_is_not_fetched_again_and_errors_keep_the_old_count():
    def boom(q, month, polish):
        raise OSError("HTTP Error 429")
    segs = [{"id": "02", "query": "ipo", "strength": {"query": "ipo", "publishers": {"Reuters": "a", "CNBC": "b"}}},
            {"id": "03", "query": "drone new", "strength": {"query": "drone", "publishers": {"Engadget": "c"}}}]
    out = {s["id"]: s["strength"] for s in ss.measure(segs, "2026-11", fetch=boom)}
    assert out["02"]["score"] == 3
    assert out["03"]["publishers"] == {"Engadget": "c"} and out["03"]["query"] == "drone new"


def test_b3_every_segment_is_measured_or_editorial():
    segs = [{"id": "ok", "query": "ipo", "strength": {"query": "ipo", "publishers": {"Reuters": "a"}}},
            {"id": "ed", "editorial": "stały punkt"},
            {"id": "bare"},
            {"id": "stale", "query": "new q", "strength": {"query": "old q", "publishers": {"CNBC": "b"}}},
            {"id": "zero", "query": "z", "strength": {"query": "z", "publishers": {}}}]
    assert [p.split(":")[0] for p in ss.problems(segs)] == ["bare", "stale", "zero"]
