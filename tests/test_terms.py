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
    p.write_text(json.dumps({"_doc": "x", "Obsidianę": "Obsydiana"}), encoding="utf-8")
    assert terms.table(p) == {"obsidianę": "Obsydiana"}


def test_table_refuses_bad_rows_and_bad_json(tmp_path):
    for i, body in enumerate(('{"two words": "x"}', '{"a": 3}', '{"A": "x", "a": "y"}', '{bad')):
        p = tmp_path / f"t{i}.json"
        p.write_text(body, encoding="utf-8")
        try:
            terms.table(p)
        except ValueError as e:
            assert str(p) in str(e)
        else:
            raise AssertionError(f"{body} was accepted")


def test_repo_table_fixes_the_obsidian_case():
    assert terms.fix(" obsydianę,") == " Obsydiana,"
