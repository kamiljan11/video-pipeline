import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location("scene_sfx", Path(__file__).resolve().parent.parent / "music" / "scene_sfx.py")
assert _spec and _spec.loader
scene_sfx = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(scene_sfx)


def sc(els, **kw):
    return {"type": "scene", "dur": 10, "els": els, **kw}


def test_not_a_scene_or_off():
    assert scene_sfx.events({"type": "kw", "els": [{"k": "chip", "at": 1}]}) == []
    assert scene_sfx.events(sc([{"k": "chip", "at": 1}], sfx_auto=False)) == []


def test_enter_sounds_by_kind():
    ev = scene_sfx.events(sc([{"k": "chip", "at": 1.0}, {"k": "file", "at": 2.0}, {"k": "big", "at": 3.0, "t": "3 osoby"}]))
    assert ev == [(1.0, "click"), (2.0, "card"), (3.0, "drop")]  # a file is dealt in as a card (2026-12-14: one family per kind)


def test_prop_acts_land_on_hit():
    ev = scene_sfx.events(sc([{"k": "prop", "at": 0.5, "acts": [{"do": "strike", "at": 1.0}, {"do": "roll", "at": 3.0, "d": 1.0}]}]))
    assert ev == [(1.35, "impact"), (3.8, "scatter")]


def test_marks_and_fields():
    e = {"k": "form", "at": 0.1, "fields": [{"set": [[2.0, "Stripe"]]}], "note": {"at": 4.0},
         "rows": [{"mark_at": 5.0, "hl_at": 6.0}], "strike_at": 7.0}
    names = [n for _, n in scene_sfx.events(sc([e]))]
    assert names == ["window", "type", "pop", "pen", "pencil", "pencil"]  # a form opens as a window


def test_gap_and_bounds():
    ev = scene_sfx.events(sc([{"k": "chip", "at": 1.0}, {"k": "tag", "at": 1.05}, {"k": "tag", "at": 11.0}, {"k": "tag", "at": -1}]))
    assert ev == [(1.0, "click")]


def test_density_cap_keeps_impacts():
    els = [{"k": "chip", "at": i * 0.15} for i in range(60)] + [{"k": "prop", "acts": [{"do": "strike", "at": 2.0}]}]
    ev = scene_sfx.events({"type": "scene", "dur": 3, "els": els})
    assert len(ev) <= 6 and any(n == "impact" for _, n in ev)


def test_code_typing_ticks():
    ev = scene_sfx.events(sc([{"k": "code", "at": 0.0, "cps": 10, "lines": ["x" * 30]}]))
    assert [n for _, n in ev].count("type") == 5


def test_malformed_element_loses_its_sounds_not_the_render(capsys):
    # pg-review 2026-12-05: a number where a list belongs raised TypeError and stopped make_beds
    spec = {"type": "scene", "id": "s", "dur": 4, "els": [
        {"k": "chip", "id": "bad", "at": 1, "rows": 5},  # a number where a list belongs
        {"k": "chip", "id": "ok", "at": 2},
    ]}
    out = scene_sfx.events(spec)
    assert all(t >= 2 for t, _ in out) and out
    assert "bad" in capsys.readouterr().err


def test_constants_match_renderer_and_mixer():
    import re
    root = Path(__file__).resolve().parent.parent
    m = re.search(r"const DUR = \{([^}]*)\}", (root / "gfx/prop_acts.mjs").read_text())
    assert m, "gfx/prop_acts.mjs: const DUR not found"
    dur = dict(re.findall(r"(\w+): ([\d.]+)", m.group(1)))
    assert {k: float(v) for k, v in dur.items()} == scene_sfx.ACT_DUR  # sound timing follows the renderer's act lengths
    card = (root / "music/make_beds.py").read_text()
    names = {n for n in scene_sfx.ENTER.values() if n} | {n for _, n in scene_sfx.ACT_AT.values()} | {"pen", "pencil", "type", "click", "pop"}
    for n in names:  # every emitted name is a CARD_SFX key (make_beds would KeyError otherwise)
        assert re.search(rf'"{n}": |\("{n}", ', card), n  # a CARD_SFX entry or a FAMILY one (spread into CARD_SFX)


def test_sparse_keeps_opening_pop_and_hits_only():
    els = [{"k": "chip", "at": 1.0}, {"k": "file", "at": 2.0}, {"k": "big", "at": 3.0, "t": "3 osoby"},
           {"k": "prop", "at": 4.0, "acts": [{"do": "enter", "at": 4.0}, {"do": "strike", "at": 5.0}]}]
    assert scene_sfx.events(sc(els), sparse=True) == [(1.0, "pop"), (3.0, "drop"), (5.35, "impact")]
    assert scene_sfx.events(sc([]), sparse=True) == []
    assert scene_sfx.events(sc(els, sfx_auto=False), sparse=True) == []


def test_a_drawing_sounds_like_what_it_does():  # Kamil 2026-12-06 "fx ... powinno to wdl ich natury reagowac"
    can = {"part": "lid", "acts": {"shut_in": ["a", "b", 0.5], "click": ["b", "c", 0.2], "pour": ["a", "b", 1]}}
    el = {"k": "prop", "id": "d", "at": 0.0, "can": can, "acts": [{"do": "shut_in", "at": 1.0}, {"do": "click", "at": 2.5}, {"do": "pour", "at": 4.0}]}
    ev = scene_sfx.events(sc([el], dur=6))
    assert ("click" in [n for t, n in ev if t == 1.0]) and (2.5, "click") in ev and (4.0, "scatter") in ev
    sparse = scene_sfx.events(sc([el], dur=6), sparse=True)
    assert {n for _, n in sparse} >= {"click", "scatter"}  # the thing's own acts sound in sparse mode too
    assert scene_sfx.nature_sound("tip", {"sfx": {"tip": "impact"}}) == "impact"  # the can names its own sound
    assert scene_sfx.nature_sound("idle", None) is None


def test_a_pulse_makes_no_sound():  # gfx/prop_acts.mjs lazyMotion: a pulse is no event of its own
    assert scene_sfx.events(sc([{"k": "chip", "at": 1.0, "pulse_at": [2.0, 3.0]}], dur=5)) == [(1.0, "click")]


def test_nature_matches_whole_words_not_their_starts():  # pg-review code-3 2026-12-06
    assert scene_sfx.nature_sound("set_down", None) == "drop"
    assert scene_sfx.nature_sound("dropped", None) == "drop" and scene_sfx.nature_sound("fly-in", None) == "swoosh"
    assert scene_sfx.nature_sound("door-opening", None, {"id": "drzwi"}) == "wood"  # 2026-12-14: moved by hand = its material, no whoosh
    assert scene_sfx.nature_sound("light_on", None) == "tick"
    for act in ("one_shot", "online", "ledge", "tipsy_idle"):
        assert scene_sfx.nature_sound(act, None) is None, act
