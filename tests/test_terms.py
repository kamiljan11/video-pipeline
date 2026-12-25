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


def test_word_fix_keeps_the_space_the_transcript_has_before_the_word():
    """2026-12-25, a trial short: the row ["Clodzie", "Claude"] gave "Projekt wClaude" in the cut's text, one word less"""
    texts = [" Projekt", " w", " Clodzie", ".ai"]
    assert "".join(terms.word_fix(texts, {"2": ["Clodzie", "Claude"], "3": [".ai", " .ai"]})) == " Projekt w Claude.ai"


def test_word_fix_replaces_whole_tokens_by_index_and_refuses_bad_rows():
    # tokens as whisper writes them: quotes, a dot and an apostrophe round the word
    texts = [' "clot"', " clot.ai.", " Cloud'owi,", " w", " chmurze"]
    fixed = terms.word_fix(texts, {"0": [' "clot"', ' "Claude"'], "1": [" clot.ai.", " claude.ai."],
                                   "2": [" Cloud'owi,", " Claude'owi,"], "_why": "x"})
    assert fixed == [' "Claude"', " claude.ai.", " Claude'owi,", " w", " chmurze"]
    assert texts[0] == ' "clot"'  # the input list stays as heard
    # bad index, bad value, a bare string (no heard token), and a row whose heard token is no longer at its index
    for bad in ({"5": ["x", " x"]}, {"-1": ["x", " x"]}, {"a": ["x", " x"]}, {"0": ['"clot"', " "]}, {"0": 3},
                {"0": ' "Claude"'}, {"3": ["clot", " Claude"]}):
        try:
            terms.word_fix(texts, bad)
        except ValueError as e:
            assert "word_fix row" in str(e)
        else:
            raise AssertionError(f"word_fix took {bad!r}")


def test_a_row_on_a_word_the_table_rewrites_may_name_it_as_heard_or_as_rewritten():
    # whisper wrote "obsydianę", style/terms.json makes it "Obsydiana", this film wants another word there
    words = [{"text": " obsydianę,"}, {"text": " działa"}]
    for named in ("obsydianę,", "Obsydiana,"):
        assert terms.caption_texts(words, {"0": [named, " Notatnik,"]}) == [" Notatnik,", " działa"], named
    assert terms.caption_texts(words, None) == [" Obsydiana,", " działa"]


def test_caption_ban_finds_misheard_brand_forms_but_not_the_name_or_ordinary_words():
    ban = [r"k?l?[ck]lo[dt]\w*", r"cloud\w*", r"cloth"]
    texts = [" Klot", " Cloudowi,", " Cloth", " Claude'owi,", " w", " chmurze.", " kloc", ' "Claude"']
    assert sorted({n for n, _t, _p in terms.banned(texts, ban)}) == [0, 1, 2]  # Cloth hits two patterns, still one word
    assert terms.banned([" Claude", " Claude'a"], ban) == []
