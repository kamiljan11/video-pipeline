import json

import terms


def test_fix_keeps_space_and_punctuation():
    t = {"obsydianę": "Obsydiana"}
    assert terms.fix(" obsydianę,", t) == " Obsydiana,"
    assert terms.fix(" OBSYDIANĘ", t) == " Obsydiana"
    assert terms.fix(" mózg", t) == " mózg"
    assert terms.fix(" ...", t) == " ..."


def test_table_ignores_doc_and_lowercases(tmp_path):
    p = tmp_path / "t.json"
    p.write_text(json.dumps({"_doc": "x", "Obsidianę": "Obsydiana", "bad": 3}), encoding="utf-8")
    assert terms.table(p) == {"obsidianę": "Obsydiana"}


def test_repo_table_fixes_the_obsidian_case():
    assert terms.fix(" obsydianę,") == " Obsydiana,"
