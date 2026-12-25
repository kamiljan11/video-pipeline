"""the key of a review follows the words on screen, not motion or timing (2026-12-19: a change of pace threw every read away)"""
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import film_check as F

CARD = {"id": "ferry", "type": "scene", "canvas": "v", "motion": "tokens", "dur": 10.24,
        "cam": [{"t": 0.0, "on": "*"}, {"t": 3.55, "on": "*", "z": 1.1}],
        "els": [{"k": "head", "id": "title", "at": 0.0, "title": "Który prom jest *szybszy*?"},
                {"k": "table", "id": "plan", "at": 0.05, "cols": ["prom", "rejs"], "rows": [["mały", "40 min, bez aut"]]},
                {"k": "can", "id": "fan", "at": 0.1, "shape": "box", "verb": "grow", "dir": "col", "fill": "acc"}]}


def test_timing_and_motion_keep_the_key():
    moved = copy.deepcopy(CARD)
    moved["dur"] = 8.0; moved["motion"] = "pulse"; moved["canvas"] = "full"; moved["cam"] = "grow"
    moved["els"][1]["at"] = 0.3; moved["els"][2].update(at=0.2, shape="ring", verb="pop", dir="row", fill="ink")
    assert F.card_text_hash(moved) == F.card_text_hash(CARD)
    assert F.read_key({"ferry": F.card_text_hash(moved), "__standalone__": "s"}) == F.read_key({"ferry": F.card_text_hash(CARD), "__standalone__": "s"})


def test_a_word_on_screen_changes_the_key():
    worded = copy.deepcopy(CARD)
    worded["els"][1]["rows"][0][1] = "40 min, z autami"
    assert F.card_text_hash(worded) != F.card_text_hash(CARD)
    titled = copy.deepcopy(CARD); titled["els"][0]["title"] = "Którym promem płynąć?"
    assert F.card_text_hash(titled) != F.card_text_hash(CARD)
