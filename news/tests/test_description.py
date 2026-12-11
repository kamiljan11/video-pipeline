"""description.py: chapters per block, top link in the description, every link in the pinned comment."""
import description as dsc

SCRIPT = {"month": "2026-11", "segments": [
    {"id": "00-haczyk", "text": "Cześć."},
    {"id": "p1", "text": "A.", "block": "Polska", "card": {"title": "Wyrok"}, "sources": ["https://a.pl/1", "https://b.pl/2"]},
    {"id": "p2", "text": "B.", "block": "Polska", "card": {"title": "MON"}, "sources": ["https://c.pl/3"]},
    {"id": "w1", "text": "C.", "block": "Pieniądze", "card": {"title": "IPO"}, "sources": ["https://d.com/4", "https://e.com/5"]},
    {"id": "17-koniec", "text": "Koniec."},
]}
META = {"00-haczyk": {"seconds": 29.5}, "p1": {"seconds": 60}, "p2": {"seconds": 60}, "w1": {"seconds": 40}, "17-koniec": {"seconds": 20}}


def test_chapter_per_block_starting_at_zero():
    assert dsc.chapters(SCRIPT["segments"], META, "2026-11") == [("0:00", "Intro: najgorętsze tematy listopada"), ("0:30", "Polska"),
                                                      ("2:31", "Pieniądze"), ("3:11", "Zakończenie")]


def test_description_has_the_first_link_and_the_comment_has_all():
    text = dsc.build(SCRIPT, META, "Nagłówek\n")
    assert "Wyrok: https://a.pl/1" in text and "https://b.pl/2" not in text
    com = dsc.comment(SCRIPT)
    assert all(u in com for u in ("https://a.pl/1", "https://b.pl/2", "https://c.pl/3", "https://d.com/4", "https://e.com/5"))
    assert com.index("POLSKA") < com.index("PIENIĄDZE")
