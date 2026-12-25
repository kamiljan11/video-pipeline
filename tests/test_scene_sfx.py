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


def test_gains_per_element_sfx_db():
    # an element's "el_sfx_db" lowers all its own sounds; t lines up with events(); clamped to [SFX_DB_MIN, 0]
    spec = sc([{"k": "chip", "at": 1.0, "el_sfx_db": -6}, {"k": "tag", "at": 3.0}, {"k": "chip", "at": 5.0, "el_sfx_db": 4},
               {"k": "chip", "at": 7.0, "el_sfx_db": -99}, {"k": "chip", "at": 9.0, "el_sfx_db": "x"}])
    assert [t for t, _ in scene_sfx.events(spec)] == [1.0, 3.0, 5.0, 7.0, 9.0]
    assert scene_sfx.gains(spec) == {1.0: -6.0, 7.0: scene_sfx.SFX_DB_MIN}
    assert scene_sfx.gains({"els": "bad"}) == {} and scene_sfx.gains(sc([])) == {}


def test_gains_never_lower_a_shared_time():
    # two elements on one rounded time: events() keeps one sound; it is not lowered unless every element there asks for it
    spec = sc([{"k": "chip", "at": 1.0}, {"k": "chip", "at": 1.0004, "el_sfx_db": -12}])
    assert scene_sfx.events(spec) == [(1.0, "click")]
    assert scene_sfx.gains(spec) == {}
    both = sc([{"k": "chip", "at": 1.0, "el_sfx_db": -3}, {"k": "chip", "at": 1.0004, "el_sfx_db": -12}])
    assert scene_sfx.gains(both) == {1.0: -3.0}


def test_fan_flips_and_quiz_answers_sound():  # 2026-12-18: a fan of four turned cards was a silent scene
    fan = {"k": "fan", "at": 0.0, "flip": True, "cards": [{"text": "a", "flip_at": 0.95}, {"text": "b", "flip_at": 1.43}]}
    quiz = {"k": "quiz", "at": 0.5, "opts": ["x", "y"], "pick": [[2.1, 0]], "reveal": {"at": 3.3, "right": 0}}
    assert [(t, n) for t, n in scene_sfx._el_events(fan)] == [(0.0, "scatter"), (0.95, "card"), (1.43, "card")]
    assert [(t, n) for t, n in scene_sfx._el_events(quiz)][1:] == [(2.1, "click"), (3.3, "ok")]


def test_thin_whole_film_budget():
    # 2026-12-18: 13 sounds in 32.4 s passed the +-15 s window, the gate counts the whole film (24/min)
    ev = [(i * 2.5, "click", False, 0.0) for i in range(14)]
    kept = scene_sfx.thin(ev, [(1.0, "swoosh:a.ogg")], 18.0, 32.4)
    assert len(kept) + 1 <= int(18.0 * 32.4 / 60)


def test_thin_window_still_holds():
    ev = [(10 + i * 0.3, "click", False, 0.0) for i in range(20)]
    kept = scene_sfx.thin(ev, [], 18.0, 600.0)
    assert len(kept) == 9  # cap / 2 in any 30 s (the pre-existing window rule)


def test_thin_first_sound_and_rank_first():
    ev = [(5.0, "click", False, 0.0), (6.0, "impact", False, 0.0), (7.0, "pen", True, 0.0)]
    kept = scene_sfx.thin(ev, [], 18.0, 6.0)  # budget 1
    assert kept == [(7.0, "pen", 0.0)]


def test_thin_family_share():
    # 2026-12-18: 4 'drop' of 13 = 31 % > 30 %; the weakest drop goes
    put = [(0.0, "paper:x"), (0.5, "scatter:x"), (16.0, "keytick:x"), (35.0, "swoosh:x")]
    ev = [(3.6, "drop", True, 0.0), (9.0, "drop", False, 0.0), (15.0, "drop", False, 0.0), (19.8, "drop", False, 0.0),
          (11.0, "error", False, 0.0), (14.0, "window", False, 0.0), (24.4, "stack", False, 0.0), (25.2, "click", False, 0.0),
          (27.1, "ok", False, 0.0), (29.6, "pencil", False, 0.0)]
    kept = scene_sfx.thin(ev, put, 18.0, 400.0)
    names = [n for _, n, _ in kept] + ["paper", "scatter", "swoosh"]
    assert names.count("drop") == 3 and (3.6, "drop", 0.0) in kept
    assert names.count("drop") / len(names) <= scene_sfx.FAMILY_SHARE_MAX


def test_thin_family_limits_match_the_gate():
    src = (Path(__file__).resolve().parent.parent / "sfx_audible.py").read_text()
    assert "ROLE_SHARE_MAX, ROLES_FROM, ROLES_MIN = 0.3, 12," in src and 'TEXTURE = ("keytick",)' in src
    assert (scene_sfx.FAMILY_SHARE_MAX, scene_sfx.FAMILY_FROM, scene_sfx.TEXTURE) == (0.3, 12, ("keytick",))


def test_thin_counts_roles_not_names():
    # 'ok' plays 'ding'; 2 put dings + 3 drawn ok = 5 dings of 12 = 42 % at the gate
    put = [(float(i), r) for i, r in enumerate(["ding:a", "ding:b", "paper:a", "scatter:a", "error:a", "window:a", "stack:a"])]
    ev = [(100.0 + 3 * i, n, False, 0.0) for i, n in enumerate(["ok", "ok", "ok", "click", "pencil"])]
    kept = scene_sfx.thin(ev, put, 18.0, 600.0)
    roles = [r.split(":")[0] for _, r in put] + [scene_sfx.role_of(n) for _, n, _ in kept]
    assert roles.count("ding") / len(roles) <= scene_sfx.FAMILY_SHARE_MAX or len(roles) < scene_sfx.FAMILY_FROM


def test_thin_ticks_are_texture():
    ev = [(10.0 + 2 * i, "tick", False, 0.0) for i in range(8)] + [(40.0 + 2 * i, n, False, 0.0) for i, n in enumerate(["click", "drop", "pencil", "ok"])]
    assert len(scene_sfx.thin(ev, [], 18.0, 600.0)) == 12  # the gate does not count keyticks as a family


def test_thin_tie_is_deterministic():
    ev = [(10.0 * i, n, False, 0.0) for i, n in enumerate(["drop"] * 5 + ["pop"] * 5 + ["click", "error"])]
    first = scene_sfx.thin(ev, [], 18.0, 600.0)
    assert all(scene_sfx.thin(ev, [], 18.0, 600.0) == first for _ in range(3))
    assert [n for _, n, _ in first].count("drop") == 4  # 'drop' < 'pop': the sorted tie takes drop first


def test_thin_budget_spent_by_put_sounds():
    assert scene_sfx.thin([(5.0, "click", True, 0.0)], [(float(i), "swoosh:a") for i in range(5)], 9.0, 30.0) == []


def test_name_role_matches_make_beds_wiring():
    src = (Path(__file__).resolve().parent.parent / "music" / "make_beds.py").read_text()
    for wired in ('_lib("pencil", pen)', '_lib("drop", thud)', '_lib("swoosh", whoosh)', '"ok": sfx_of(ding', '"tick": sfx_of(keytick', '"type": sfx_of(typing'):
        assert wired in src, wired
