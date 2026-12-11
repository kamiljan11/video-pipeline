"""blocks.plan: strongest stories are picked before blocks are looked at; a story that fits no block is never dropped."""
import json

import blocks


def reg():
    return json.loads(json.dumps(blocks.SEED))


def story(title, n, status=""):
    return {"title": title, "publishers": ["p"] * n, "status": status}


def test_strong_stories_without_a_block_open_a_new_block_by_themselves():
    r = reg()
    ss = [story("Anthropic IPO on Nasdaq", 9), story("Amazon Ring robots patrol homes", 7),
          story("Meta humanoid robots for factories", 3), story("Small gadget review", 1)]
    out = blocks.plan(ss, r, "2026-11", top=3)
    assert [s["title"] for s in out["blocks"]["pieniadze"]] == ["Anthropic IPO on Nasdaq"]
    assert out["created"] == ["roboty"] and len(out["blocks"]["roboty"]) == 2 and not out["new"]
    assert any(b["id"] == "roboty" and b["name"] == "Roboty" for b in r["blocks"])


def test_company_names_do_not_open_blocks():
    out = blocks.plan([story("Amazon opens store", 4), story("Amazon cuts prices", 4)], reg(), "2026-11")
    assert out["created"] == [] and len(out["new"]) == 2


def test_picking_is_by_strength_not_by_block():
    ss = [story("New model benchmark", 2), story("Robot dog learns stairs", 8)]
    out = blocks.plan(ss, reg(), "2026-11", top=1)
    assert out["new"][0]["title"] == "Robot dog learns stairs" and not out["blocks"]


def test_repeats_from_earlier_months_are_skipped():
    out = blocks.plan([story("Anthropic IPO on Nasdaq", 9, "REPEAT 2026-10 02-ipo")], reg(), "2026-11")
    assert not out["blocks"] and not out["new"]


def test_accepted_block_catches_the_story_next_month():
    r = blocks.add(reg(), "roboty", "Roboty", ["robot", "humanoid"])
    out = blocks.plan([story("Amazon Ring robots patrol homes", 7)], r, "2026-12")
    assert list(out["blocks"]) == ["roboty"]


def test_unused_block_goes_dormant_after_three_months():
    r = reg()
    next(b for b in r["blocks"] if b["id"] == "pieniadze")["months"] = ["2026-07"]
    out = blocks.plan([story("Claude model update", 5)], r, "2026-11")
    assert "pieniadze" in out["dormant"] and "modele" not in out["dormant"]


def test_wire_agencies_and_papers_of_record_count_double():
    assert blocks.strength({"publishers": {"Reuters": "u1", "Engadget": "u2"}}) == 3
    assert blocks.strength({"publishers": {"Telepolis.pl": "u1", "Engadget": "u2"}}) == 2


def test_tiers_are_relative_to_the_strongest_story_of_the_same_pool():
    pl = [{"title": "A", "publishers": ["p"] * 12, "source": "pap.pl"}, {"title": "B", "publishers": ["p"] * 3, "source": "pap.pl"}]
    world = [{"title": "C", "publishers": ["p"] * 6, "aggregator": "x"}, {"title": "D", "publishers": ["p"] * 2, "aggregator": "x"}]
    rated = {s["title"]: s for s in blocks.rate(pl + world)}
    assert rated["A"]["tier"] == "glowny" and rated["C"]["tier"] == "glowny"  # 6 abroad is as strong as 12 at home
    assert rated["B"]["tier"] == "krotki" and rated["D"]["tier"] == "sredni"


def test_editor_tier_is_kept():
    s = {"title": "E", "publishers": ["p"], "tier": "glowny", "tier_by_editor": True}
    assert blocks.rate([s, {"title": "F", "publishers": ["p"] * 9}])[0]["tier"] == "glowny"


def test_polish_collector_stories_go_to_the_polish_block_whatever_the_topic():
    pl = {"title": "MON podpisze umowę z Palantirem", "publishers": {"PAP": "u"}, "source": "pap.pl"}
    out = blocks.plan([pl], reg(), "2026-11")
    assert list(out["blocks"]) == ["polska"]


def test_unplaced_story_needs_a_note_for_this_month():
    a, b = {"title": "Thanksgiving cheat sheet"}, {"title": "Odd story"}
    notes = [{"month": "2026-11", "ref": "Thanksgiving cheat sheet", "text": "poradnik, nie news"},
             {"month": "2026-10", "ref": "Odd story", "text": "old month does not count"}]
    assert blocks.undecided([a, b], notes, "2026-11") == [b]
