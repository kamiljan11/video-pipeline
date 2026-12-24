"""SFX heard and varied (NOTES_LOG 190, Kamil 2026-12-14): sfx_audible.problems, the CC0 library round-robin, the situation sounds."""
import json
import os
import subprocess
import sys
from itertools import pairwise
from pathlib import Path
from unittest import TestCase

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "music"))
import importlib

import sfx_audible

ROOT = Path(__file__).resolve().parents[1]
scene_sfx = importlib.import_module("scene_sfx")  # music/ is on the path only at run time
sfx_lib = importlib.import_module("sfx_lib")


def rep(rows, dur=60.0):
    lab = [r.get("sound", i) for i, r in enumerate(rows)]
    cnt = np.bincount(lab)
    return {"dur_s": dur, "events": len(rows), "per_min": len(rows) / dur * 60, "rows": rows,
            "heard_share": sum(r["heard"] for r in rows) / len(rows), "lift_db": 0.0,
            "distinct": len(cnt[cnt > 0]), "top_share": float(cnt.max() / cnt.sum())}


def row(t, rel, sound):
    return {"t": t, "rel_db": rel, "heard": rel is None or rel >= sfx_audible.REL_MIN, "sound": sound}


def test_the_long_of_2026_12_14_fails_as_unheard():
    rows = [row(i * 3.0, -51.0, i % 30) for i in range(20)]
    bad = sfx_audible.problems(rep(rows))
    assert any("heard" in b for b in bad)


def test_heard_varied_sounds_pass():
    rows = [row(i * 3.0, -6.0, i % 8) for i in range(20)]
    assert sfx_audible.problems(rep(rows)) == []


def test_one_sound_over_and_over_fails():
    rows = [row(i * 3.0, -6.0, 0 if i % 4 else 1) for i in range(20)]
    bad = sfx_audible.problems(rep(rows))
    assert any("over and over" in b for b in bad) and any("distinct" in b for b in bad)


def test_a_sound_over_the_words_fails_and_a_pause_does_not():
    rows = [row(i * 3.0, -6.0, i % 8) for i in range(20)]
    rows[3] = row(9.0, 8.0, 3)
    assert any("covers words" in b for b in sfx_audible.problems(rep(rows)))
    rows[3] = row(9.0, None, 3)  # a pause under it: no words to cover
    assert sfx_audible.problems(rep(rows)) == []


def test_too_few_sounds_per_minute_fail():
    rows = [row(i * 20.0, -6.0, i) for i in range(3)]
    assert any("/min" in b for b in sfx_audible.problems(rep(rows)))


def test_events_split_on_silence():
    lv = np.full(40, -80.0)
    lv[2:5] = -20.0
    lv[10:11] = -20.0
    y = np.repeat(10 ** (lv / 20), int(sfx_audible.SR * sfx_audible.HOP)).astype(np.float32)
    assert sfx_audible.events(y) == [(2, 4), (10, 10)]


def test_library_round_robin_never_repeats_in_a_row(monkeypatch):
    monkeypatch.setattr(sfx_lib, "_pools", {"pop": ["a.wav", "b.wav", "c.wav"]})
    sfx_lib.reset()
    picks = [sfx_lib.pick("pop") for _ in range(7)]
    assert all(a != b for a, b in pairwise(picks))
    assert set(picks) == {"a.wav", "b.wav", "c.wav"}
    assert sfx_lib.pick("nothing") is None  # a role without files: the synth plays


def test_the_situation_picks_the_sound():
    assert scene_sfx.situational({"k": "stat", "v": "500 zł"}, "pop") == "coins"
    assert scene_sfx.situational({"k": "text", "t": "Ile kosztuje AI"}, "pop") == "coins"
    assert scene_sfx.situational({"k": "chip", "text": "limit", "tone": "bad"}, "click") == "error"
    assert scene_sfx.situational({"k": "check", "tone": "ok"}, "click") == "ok"
    assert scene_sfx.situational({"k": "win", "t": "500 zł"}, "paper") == "paper"  # a whole window keeps its paper
    assert scene_sfx.situational({"k": "chip", "text": "Claude"}, "click") == "click"


def test_library_catalog_has_a_pool_per_role():
    import json
    pools = json.loads(sfx_lib.CATALOG.read_text())["pools"]
    for role in ("click", "pop", "swoosh", "paper", "drop", "impact", "ding", "error", "coins", "keytick"):
        assert len(pools[role]) >= 5, role


def test_too_many_sounds_per_minute_fail_and_a_long_is_held_tighter():
    rows = [row(i * 4.0, -6.0, i % 8) for i in range(15)]  # 15 in 60 s
    assert sfx_audible.problems(rep(rows), "short") == []
    assert any("too many" in b for b in sfx_audible.problems(rep(rows), "long"))


def tone(f, d=0.2):
    t = np.arange(int(sfx_audible.SR * d)) / sfx_audible.SR
    return np.sin(2 * np.pi * f * t).astype(np.float32)


def test_the_same_sound_groups_together_and_a_different_one_apart():
    fps = [sfx_audible.fingerprint(x) for x in (tone(300), tone(300), tone(4000), tone(300))]
    lab = sfx_audible.groups(fps)
    assert lab[0] == lab[1] == lab[3] and lab[2] != lab[0]


def test_no_library_on_disk_gives_no_pools(monkeypatch, tmp_path):
    monkeypatch.setattr(sfx_lib, "_pools", None)
    monkeypatch.setattr(sfx_lib, "ROOT", tmp_path)  # empty dir: every catalogue file is missing
    assert sfx_lib.pools() == {}
    monkeypatch.setattr(sfx_lib, "_pools", None)


def test_a_drawn_thing_sounds_of_what_it_is_made_of_not_one_whoosh():
    prop = lambda i: {"k": "prop", "id": i, "acts": [{"do": "enter", "at": 0.0, "from": "left"}]}
    snd = {i: scene_sfx.events({"type": "scene", "els": [prop(i)]})[0][1] for i in ("kartka", "waga", "sloik", "laptop", "polka", "kasa", "klienci")}
    assert snd == {"kartka": "paper", "waga": "metal", "sloik": "glass", "laptop": "window", "polka": "wood", "kasa": "coins", "klienci": "pop"}
    assert scene_sfx.material({"id": "monitor"}) == "window"  # "tor" (metal) is no part of "monitor"
    assert scene_sfx.material({"id": "xyzq"}) in scene_sfx.MATERIAL_REST and scene_sfx.material({"id": "xyzq"}) == scene_sfx.material({"id": "xyzq"})


def test_a_lazy_swoosh_in_a_cans_map_is_read_by_the_verb_or_the_material():
    can = {"acts": {"swing": {}, "fall_coin": {}, "fly_in": {}, "settle": {}, "sweep": {}}, "sfx": {k: "swoosh" for k in ("swing", "fall_coin", "fly_in", "settle", "sweep")}}
    e = {"k": "prop", "id": "waga", "can": can}
    got = {a: scene_sfx.nature_sound(a, can, e) for a in can["acts"]}
    assert got == {"swing": "metal", "fall_coin": "drop", "fly_in": "swoosh", "settle": "metal", "sweep": "swoosh"}
    assert scene_sfx.nature_sound("swing", {"acts": {"swing": {}}, "sfx": {"swing": "swoosh!"}}, e) == "swoosh"  # kept on purpose
    assert scene_sfx.nature_sound("swing", {"acts": {"swing": {}}, "sfx": {"swing": "click"}}, e) == "click"  # any other map entry stands


def test_every_scene_kind_has_its_sound_family_and_the_library_holds_it():
    families = {v for v in scene_sfx.ENTER.values() if v} | {s for _p, s in scene_sfx.MATERIAL} | set(scene_sfx.MATERIAL_REST)
    assert len(families) >= 14  # 2026-12-14: a window, a card and a quiz shared one pop; props shared one whoosh
    catalogue = set(importlib.import_module("sfx_catalog").RULES)
    assert families <= catalogue, families - catalogue  # a family nobody can play falls back to a synth blip
    assert "swoosh" not in scene_sfx.ENTER.values()  # nothing comes in on a whoosh by its kind alone
    assert scene_sfx.RANK["swoosh"] == max(scene_sfx.RANK.values())  # a whoosh is the first to go in a crowded minute


def test_a_big_value_sounds_by_what_it_is():
    big = lambda t: scene_sfx.situational({"k": "big", "t": t}, "drop")
    assert [big("1500 zł"), big("15 min"), big("70%"), big("NIGDY"), big("3 osoby")] == ["coins", "tick", "glass", "pop", "drop"]


def test_too_loud_and_one_family_fail():
    rows = [row(i * 4.0, -4.0, i % 8) for i in range(12)]
    r = rep(rows)
    r["rel_db_median"] = -4.0
    assert any("too loud" in b for b in sfx_audible.problems(r))
    r["rel_db_median"] = -9.0
    r["roles"] = {"swoosh": 8, "pop": 2, "drop": 2}
    bad = sfx_audible.problems(r)
    assert any("'swoosh' family is 67%" in b for b in bad) and any("3 sound families" in b for b in bad)
    r["roles"] = {k: 2 for k in ("paper", "metal", "glass", "pop", "drop", "click")}
    assert sfx_audible.problems(r) == []


def test_every_sound_a_scene_may_ask_for_is_one_make_beds_can_play():
    src = (Path(__file__).resolve().parents[1] / "music" / "make_beds.py").read_text()
    block = src[src.index("CARD_SFX = {"):src.index("SCENE_EV = []")] + src[src.index("BEAT_SFX = {"):src.index("CARD_SFX = {")]
    family = src[src.index("FAMILY = {"):src.index("sfx = np.zeros")]
    missing = [n for n in scene_sfx.SOUNDS if f'"{n}"' not in block and f'("{n}"' not in family]
    assert missing == [], missing
    used = {v for v in scene_sfx.ENTER.values() if v} | {s for _p, s in scene_sfx.MATERIAL} | set(scene_sfx.MATERIAL_REST) | {s for _k, s in scene_sfx.NATURE if s != "@material"}
    assert used <= scene_sfx.SOUNDS, used - scene_sfx.SOUNDS


def test_an_act_may_name_its_own_sound():
    sp = {"type": "scene", "els": [{"k": "prop", "id": "mlotek", "acts": [{"do": "strike", "at": 1.0, "sfx": "metal"}, {"do": "strike", "at": 3.0, "sfx": "nonsense"}]}]}
    assert [n for _t, n in scene_sfx.events(sp)] == ["metal", "impact"]  # an unknown name keeps the act's own sound


def test_the_render_folder_of_a_long_is_judged_as_a_long(tmp_path):
    (tmp_path / "long").mkdir(); (tmp_path / "short03").mkdir()
    assert sfx_audible.film_format(tmp_path / "long", []) == "long"  # run_v4.sh calls it with that folder and no flag
    assert sfx_audible.film_format(tmp_path / "short03", []) == "short"
    assert sfx_audible.film_format(tmp_path / "short03", ["--long"]) == "long"
    (tmp_path / "plan_long.json").write_text("{}")
    assert sfx_audible.film_format(tmp_path, []) == "long"


def test_a_sound_nobody_knows_in_a_cans_map_is_named_with_its_drawing():
    can = lambda s: {"k": "prop", "id": "pudelko", "can": [{"sfx": {"enter": s}}]}
    assert scene_sfx.material(can("swoosh!")) == "swoosh"
    with TestCase().assertRaisesRegex(scene_sfx.UnknownSound, "pudelko.*'metalic'.*metal"):
        scene_sfx.material(can("metalic"))
    drawn = {"type": "scene", "els": [{"k": "prop", "id": "pudelko", "at": 1, "can": {"sfx": {"enter": "metalic"}}, "acts": [{"do": "enter", "at": 2}]}]}
    with TestCase().assertRaisesRegex(scene_sfx.UnknownSound, "pudelko"):  # the film stops, the drawing does not go out silent
        scene_sfx.events(drawn)


def test_a_wrong_sound_name_stops_make_beds_by_name(tmp_path):
    (tmp_path / "specs.json").write_text(json.dumps([{"id": "w", "type": "scene", "dur": 2, "els": [
        {"k": "prop", "id": "pudelko", "at": 0, "can": {"sfx": {"enter": "metalic"}}, "acts": [{"do": "enter", "at": 1}]}]}]))
    r = beds(tmp_path, tmp_path / "gone", sfx_source="synth", sfx_style="v2", gfx_specs=str(tmp_path / "specs.json"))
    assert r.returncode == 1 and "card w: drawing pudelko" in r.stderr and "Traceback" not in r.stderr


def beds(tmp_path, library, **edl):
    """make_beds.py run as the film runs it (sound effects only), with the library in the given folder"""
    e = tmp_path / "edl.json"
    e.write_text(json.dumps({"segments": [{"src": "A", "in": 0.0, "out": 4.0, "zoom": 1.0}], "overlays": [{"id": "w", "at": 1.0, "dur": 2}], **edl}))
    return subprocess.run([sys.executable, str(ROOT / "music/make_beds.py"), str(e), str(tmp_path / "beds")], capture_output=True, text=True, check=False,
                          env={**os.environ, "VP_SFX_LIB": str(library), "MAKE_BEDS_ONLY": "sfx"})


def test_a_missing_library_stops_the_film_and_names_the_folder(tmp_path):
    r = beds(tmp_path, tmp_path / "gone")
    assert r.returncode == 1 and not (tmp_path / "beds/sfx.wav").exists()
    assert "VP_SFX_LIB" in r.stderr and str(tmp_path / "gone") in r.stderr and '"sfx_source": "synth"' in r.stderr


def test_one_missing_file_stops_it_too_and_a_whole_library_does_not(tmp_path, monkeypatch):
    files = [f for fs in json.loads(sfx_lib.CATALOG.read_text())["pools"].values() for f in fs]
    for f in files:
        (tmp_path / f).parent.mkdir(parents=True, exist_ok=True); (tmp_path / f).touch()
    monkeypatch.setattr(sfx_lib, "ROOT", tmp_path)
    assert sfx_lib.missing() == ""
    (tmp_path / files[0]).unlink()
    assert files[0] in sfx_lib.missing()
    monkeypatch.setattr(sfx_lib, "_pools", {"pop": [files[1]]})
    monkeypatch.setattr(sfx_lib, "_cache", {})
    sfx_lib.reset()
    with TestCase().assertRaisesRegex(SystemExit, "cannot read"):  # there, but no sound: not replaced in silence either
        sfx_lib.sample("pop")
    with TestCase().assertRaisesRegex(SystemExit, "no recorded sound for 'gong'"):
        sfx_lib.sample("gong")


def test_synthetic_effects_only_when_the_plan_asks(tmp_path):
    r = beds(tmp_path, tmp_path / "gone", sfx_source="synth")
    assert r.returncode == 0, r.stderr
    assert (tmp_path / "beds/sfx.wav").is_file() and "synthetic effects, as the plan asks" in r.stdout
    r = beds(tmp_path, tmp_path / "gone", sfx_source="synth", overlays=[], sfx_style="v2")  # a film with nothing to sound
    assert r.returncode == 0 and "Warning" not in r.stderr, r.stderr
    r = beds(tmp_path, tmp_path / "gone", sfx_source="sinth")
    assert r.returncode == 1 and 'sfx_source: "library" or "synth"' in r.stderr


def test_k135_a_long_needs_heard_fx_in_every_minute():
    """K135 (NOTES_LOG 181, Kamil 2026-12-07 "nie bylo realnych fx"): a 20 min dry run of 2026-12-14 put 345 sounds (16.6/min on
    average) and in no minute were two of them heard; a film-wide average said nothing about that"""
    rows = [row(i * 3.6, -8.0 if i % 34 == 0 else -45.0, i % 30) for i in range(345)]  # one heard in most minutes, 3 % in all
    r = rep(rows, 1243.0)
    assert sfx_audible.silent_minutes(r) == list(range(20))
    assert any("minute(s) of the long with fewer than 2 heard SFX" in b for b in sfx_audible.problems(r, "long"))
    assert not any("minute(s)" in b for b in sfx_audible.problems(r, "short"))  # a short is judged on its average


def test_k135_two_heard_sounds_a_minute_pass():
    rows = [row(m * 60 + s, -9.0, k) for m in range(3) for k, s in enumerate((10.0, 40.0))]
    assert sfx_audible.silent_minutes(rep(rows, 180.0)) == []
    rows = [x for x in rows if not 60 <= x["t"] < 120 or x["t"] < 100]
    assert sfx_audible.silent_minutes(rep(rows, 180.0)) == [1]


def test_lift_needed_counts_events_like_the_gate():
    import sfx_audible as sa
    measured = [-21.7, -16.8, -13.4, -12.4, -11.2, -10.1, -9.8, -8.0, -7.9, -7.8, -6.6]
    lift = sa.lift_needed(measured)
    assert lift is not None and lift == 1.8
    heard = sum(x + lift >= sa.REL_MIN for x in measured) / len(measured)
    assert heard >= sa.HEARD_MIN
    another = [-29.1, -16.5, -14.0, -12.4, -12.2, -11.4, -11.4, -10.1, -7.8, -7.0]
    assert sa.lift_needed(another) == 1.5
    assert sa.lift_needed([-5.0, -6.0]) == 0.0
    assert sa.lift_needed([]) is None


def test_lift_needed_uses_the_gates_rounding_and_pause_events():
    import sfx_audible as sa
    # 13 events: 11 heard = 0.846 -> round 0.85 passes, so the 11th loudest is the one to lift (not the 12th)
    rel = [-5.0] * 10 + [-17.0, -20.0, -30.0]
    assert sa.lift_needed(rel) == 2.0
    # two of 13 events sit in pauses and are heard: they count, fewer events under the voice need the lift
    assert sa.lift_needed(rel[:8] + rel[10:], n=13, pause_heard=2) == 2.0
    assert sa.lift_needed(rel[:10], n=13, pause_heard=1) == 0.0
    # quiet events in pauses that no lift reaches: nothing to promise
    assert sa.lift_needed([-5.0] * 5, n=13, pause_heard=0) is None
