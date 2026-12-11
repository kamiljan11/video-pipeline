"""yt_md.py: title A is the series title of the month, B/C and tags from yt.json, limits checked."""
import months
import yt_md


def test_month_names():
    assert months.nominative("2026-11") == "listopad 2026"
    assert months.genitive("2027-01") == "stycznia"


def test_title_a_is_the_series_title_of_the_month():
    rows = yt_md.titles("2027-01", {"titles": {"B": ["Coś ważnego w styczniu", "s1"]}})
    assert rows["A"][0] == "Nowości ze świata AI: styczeń 2027"
    assert list(rows) == ["A", "B"]


def test_limits():
    long = "x" * 61
    rows = yt_md.titles("2026-11", {"titles": {"B": [long, "s"]}})
    assert any("max 60" in b for b in yt_md.problems(rows, ["AI"]))
    assert any("only title A" in b for b in yt_md.problems(yt_md.titles("2026-11", {}), ["AI"]))
    assert yt_md.problems(yt_md.titles("2026-11", {"titles": {"B": ["Dobry tytuł", "s"]}}), ["AI"]) == []
