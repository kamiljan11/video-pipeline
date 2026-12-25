"""card_camera.py (Kamil 2026-12-24: "czasami sie zapętla"): the camera of a card moves only TO a piece, zooms onto each piece
once, goes back wide once as its last move, and keeps the piece being said in frame. Fixtures: card_camera/loop.json =
scene_check --cam on two cards of a short, the camera before the fix and after it (the words on the cards are invented);
card_camera/moves.json = three cards with the words said over them"""
import hashlib
import json
from pathlib import Path

import card_camera
import scene_fit

FX = json.loads((Path(__file__).parent / "fixtures" / "card_camera" / "loop.json").read_text())
SAFE = {"x": 0, "y": 0, "w": 1000, "h": 1000}


def words(card: str) -> list[tuple[float, list[str]]]:
    return [(t, ids) for t, ids in FX["words"][card]]


def card(stops: list[dict], pieces: list[dict]) -> dict:
    return {"id": "c", "canvas": "v", "safe": SAFE, "stops": stops, "pieces": pieces, "samples": []}


def piece(pid: str, x: float, y: float, w: float, h: float, at: float = 0.0) -> dict:
    return {"id": pid, "k": "chip", "win": [at, 1e9], "x": x, "y": y, "w": w, "h": h, "grown": None}


def test_the_loop_fails_twice_on_the_same_piece_and_on_the_wide_view():
    bad = card_camera.path_problems(FX["bad"]["time"])
    text = "\n".join(bad)
    assert "goes back to hourglass, already shown close at 2.76 s" in text
    assert "goes back to the wide view again" in text
    assert "at 4.26 s the camera goes back to hours already shown and moves on after" in text


def test_a_zoom_that_hides_the_row_being_said_fails():
    bad = card_camera.said_problems(FX["bad"]["time"], FX["specs"]["time"]["els"], words("time"))
    assert bad and all("about hours" in b for b in bad)
    assert any("at 2.76 s" in b for b in bad), "the 3-4 h row lands at 2.85 s under the hourglass close-up"


def test_a_zoom_out_for_a_piece_that_already_fits_fails():
    bad = card_camera.path_problems(FX["bad"]["plan"])
    assert len(bad) == 1 and "at 3.91 s the camera zooms out for" in bad[0] and "home" in bad[0]


def test_after_the_fix_both_cards_pass():
    for cid in ("time", "plan"):
        cam = FX["fixed"][cid]
        assert card_camera.path_problems(cam) == []
        assert card_camera.said_problems(cam, FX["specs"][cid]["els"], words(cid)) == []


def test_said_piece_is_the_one_that_changed_last():
    els = FX["specs"]["time"]["els"]
    ids = ["hours", "hourglass"]
    assert card_camera.said_pieces(els, ids, 3.0) == ["hours"]  # the 3-4 h row at 2.85 s
    assert card_camera.said_pieces(els, ids, 5.0) == ["hourglass"]  # its move act at 4.73 s
    marks = [{"k": "big", "id": "a", "at": 0.0}, {"k": "grid", "id": "g", "at": 0.5}, {"k": "ring", "id": "r", "on": "g", "at": 2.0}]
    assert card_camera.said_pieces(marks, ["r"], 2.1) == ["g"], "a mark's words are about the piece it marks"
    assert card_camera.said_pieces(marks, ["a", "g"], 0.2) == ["a"], "g is not on the card yet"


def test_a_pan_to_a_piece_not_yet_shown_close_passes_and_a_mid_card_wide_view_fails():
    a, b, c = piece("a", 0, 0, 400, 400), piece("b", 600, 0, 400, 400), piece("c", 0, 900, 400, 300, at=6.0)
    wide = {"t": 0, "z": 1.0, "x": 0, "y": 0}
    on_a = {"t": 2, "z": 2.0, "x": 0, "y": 0}
    on_b = {"t": 4, "z": 2.0, "x": 550, "y": 0}
    assert card_camera.path_problems(card([wide, on_a, on_b, {**wide, "t": 5}], [a, b])) == []
    back_then_new = card([wide, on_a, {**wide, "t": 4}, {"t": 6.2, "z": 0.8, "x": 0, "y": 0}], [a, b, c])
    bad = card_camera.path_problems(back_then_new)
    assert len(bad) == 1 and "at 4.00 s" in bad[0] and "the one wide view comes last" in bad[0]
    twice = card([wide, on_a, on_b, {**on_a, "t": 6}], [a, b])
    assert any("goes back to a, already shown close at 2.00 s" in x for x in card_camera.path_problems(twice))


def test_a_stop_that_does_not_move_is_no_move():
    a = piece("a", 0, 0, 400, 400)
    same = card([{"t": 0, "z": 1.0, "x": 0, "y": 0}, {"t": 2, "z": 1.005, "x": 1, "y": 0}], [a])
    assert card_camera.path_problems(same) == []


def test_focus_beats_one_close_up_on_the_piece_said_after_the_last_entrance():
    sp = {k: v for k, v in FX["specs"]["time"].items() if k != "focus"}
    beats = scene_fit.focus_beats(sp, words("time"))
    assert len(beats) == 1
    t, n, d = beats[0]
    assert sp["els"][n]["id"] == "hourglass" and t >= 4.73 - card_camera.SAID_LEAD, "onto the hourglass once it is said"
    assert t + d <= sp["dur"] - scene_fit.END_AIR + 1e-6
    # the bars fill the card's width: no close-up onto them (it would only hide the hourglass)
    assert all(sp["els"][i]["id"] != "hours" for _, i, _ in beats)


def test_focus_beats_back_before_a_word_about_another_piece():
    sp = {"id": "x", "type": "scene", "cam": "grow", "dur": 8.0,
          "els": [{"k": "chip", "id": "a", "at": 0.0}, {"k": "chip", "id": "b", "at": 0.0, "set": [[3.6, "new"]]}]}
    w = [(2.4 + 0.2 * k, ["a", "b"]) for k in range(20)]
    beats = scene_fit.focus_beats(sp, w)
    assert beats and sp["els"][beats[0][1]]["id"] == "b" and beats[0][0] >= 3.6 - card_camera.SAID_LEAD


def test_check_names_a_missing_or_stale_camera_file(tmp_path):
    (tmp_path / "gfx_specs.json").write_text("[]")
    plan = {"gfx_specs": "gfx_specs.json"}
    assert "run node gfx/scene_check.mjs" in card_camera.check(tmp_path, plan, tmp_path / "scene_cam.json")[0]
    (tmp_path / "scene_cam.json").write_text(json.dumps({"sha256": "0" * 64, "cards": []}))
    assert "measured on another" in card_camera.check(tmp_path, plan, tmp_path / "scene_cam.json")[0]
    (tmp_path / "scene_cam.json").write_text(json.dumps({"sha256": hashlib.sha256(b"[]").hexdigest(), "cards": []}))
    (tmp_path / "base.cw.json").write_text(json.dumps({"transcription": []}))
    assert card_camera.check(tmp_path, {**plan, "words": "base.cw.json"}, tmp_path / "scene_cam.json") == []


def test_main_exit_codes(tmp_path, capsys):
    assert card_camera.main([]) == 2
    (tmp_path / "plan.json").write_text(json.dumps({"gfx_specs": "gfx_specs.json"}))
    (tmp_path / "gfx_specs.json").write_text("[]")
    assert card_camera.main([str(tmp_path / "plan.json")]) == 1
    assert "CAMERA no scene_cam.json" in capsys.readouterr().out


def test_a_piece_sliding_along_its_row_is_framed_where_it_stands_then():
    # compose_lib slid a piece 93 px right while it stood alone; measured where the row ends (x -49), the gate saw 71 % of it in
    # frame at 0.11 s and failed a camera that framed it. With the slide it is fully in frame
    piece = {"id": "a", "k": "prop", "win": [0, 7.73], "x": -49.3, "y": 200, "w": 420, "h": 488.6, "grown": None,
             "shift": [[0, 93.3], [0.92, 93.3], [1.47, 0], [7.73, 0]]}
    safe, xf = {"x": 60, "y": 130, "w": 960, "h": 760}, (1.29032, -57.0, -63.5)
    assert card_camera.box_at(piece, 0.11)["x"] == -49.3 + 93.3
    assert card_camera.shown_share(card_camera.box_at(piece, 0.11), *xf, safe, card_camera.TOL_V) >= card_camera.SEEN
    assert card_camera.box_at(piece, 2.0)["x"] == -49.3
    assert abs(card_camera.shift_at(piece["shift"], 1.195) - 93.3 / 2) < 1e-6
    no_shift = {k: v for k, v in piece.items() if k != "shift"}
    assert card_camera.shown_share(card_camera.box_at(no_shift, 0.11), *xf, safe, card_camera.TOL_V) < card_camera.SEEN


MV = json.loads((Path(__file__).parent / "fixtures" / "card_camera" / "moves.json").read_text())


def test_a_close_up_only_on_the_words_that_name_the_piece():
    bad = {cid: card_camera.move_word_problems(MV[cid]["card"], MV[cid]["els"], [tuple(x) for x in MV[cid]["said"]])
           for cid in ("weather", "boat", "watch")}
    assert len(bad["weather"]) == 1 and "wind" in bad["weather"][0] and "zwijamy" in bad["weather"][0]
    assert len(bad["boat"]) == 1 and "sails" in bad["boat"][0] and "Kanapki" in bad["boat"][0]
    assert bad["watch"] == [], "'latarnię' names the piece 'latarnia i róg'"


def test_a_piece_named_by_its_label_or_big_text():
    assert card_camera.names(" wiatrem", {"label": "wiatr?"})
    assert card_camera.names(" czasie", {"t": "czas na klej"})
    assert not card_camera.names(" masztem?", {"label": "wiatr?"})
    assert not card_camera.names(" na", {"label": "na"}), "a short word names nothing"


def test_focus_beats_hold_when_the_piece_is_not_named():
    sp = {"id": "x", "type": "scene", "cam": "grow", "dur": 8.0,
          "els": [{"k": "chip", "id": "a", "at": 0.0, "label": "alfa"}, {"k": "chip", "id": "b", "at": 0.0, "label": "beta", "set": [[3.6, "new"]]}]}
    w = [(2.4 + 0.2 * k, ["a", "b"]) for k in range(20)]
    assert scene_fit.focus_beats(sp, w, [(2.4 + 0.2 * k, " inne") for k in range(20)]) == []
    named = [(2.4 + 0.2 * k, " betami" if 3.6 <= 2.4 + 0.2 * k <= 4.4 else " inne") for k in range(20)]
    beats = scene_fit.focus_beats(sp, w, named)
    assert beats and sp["els"][beats[0][1]]["id"] == "b"


def _stops_card(stops, pieces):
    return {"id": "t", "safe": {"x": 0, "y": 0, "w": 1080, "h": 1000}, "canvas": "v", "stops": stops, "pieces": pieces}


def _p(i, x, at=0.0):
    return {"id": i, "k": "chip", "x": x, "y": 0, "w": 300, "h": 200, "win": [at, 99]}


def test_a_pan_at_the_same_zoom_needs_the_name_too():
    els = [{"id": "a", "k": "chip", "label": "alfa"}, {"id": "b", "k": "chip", "label": "beta"}]
    stops = [{"t": 0, "z": 1.5, "x": 0, "y": 0, "keep": ["a"]}, {"t": 4.0, "z": 1.5, "x": -600, "y": 0, "keep": ["b"], "move": 0.35}]
    card = _stops_card(stops, [_p("a", 0), _p("b", 600)])
    assert card_camera.move_word_problems(card, els, [(3.7, " inne")])
    assert card_camera.move_word_problems(card, els, [(3.8, " betami")]) == []


def test_a_piece_that_came_long_before_the_move_is_no_reason_to_move():
    els = [{"id": "a", "k": "chip", "label": "alfa"}, {"id": "b", "k": "chip", "label": "beta"}]
    stops = [{"t": 0, "z": 1.0, "x": 0, "y": 0, "keep": ["a", "b"]}, {"t": 3.0, "z": 2.0, "x": -600, "y": 0, "keep": ["b"], "move": 0.35}]
    assert card_camera.move_word_problems(_stops_card(stops, [_p("a", 0), _p("b", 600, at=1.15)]), els, [])
    assert card_camera.move_word_problems(_stops_card(stops, [_p("a", 0), _p("b", 600, at=2.5)]), els, []) == []


def test_names_reach_rows_short_words_and_numbers_but_not_function_words():
    assert card_camera.names(" ogon", {"k": "flow", "steps": [{"text": "ogon"}]})
    assert card_camera.names(" sznurkiem", {"k": "bars", "rows": [{"label": "sznurek"}]})
    assert card_camera.names(" róg", {"label": "róg"}) and card_camera.names(" AI", {"title": "róg AI"})
    assert card_camera.names(" 3", {"t": "3-4 h"}) and not card_camera.names(" 30", {"t": "3-4 h"})
    assert not card_camera.names(" tylko", {"t": "dyżur: tylko Zuza"})
    assert not card_camera.names(" przez", {"t": "przed"})


def test_hold_short_passes_the_spoken_words_to_the_focus():
    import inspect
    assert "word_text" in inspect.signature(scene_fit.hold_short).parameters
    assert "said" in inspect.signature(scene_fit.pace).parameters


def test_a_word_inside_a_fixed_phrase_names_nothing():  # the phrases are data: style/camera_words.json
    hourglass = {"id": "hourglass", "k": "prop", "label": "czas na klej"}
    said = [(4.5, " schnie,"), (4.7, " a"), (4.9, " my"), (5.0, " w"), (5.1, " tym"), (5.3, " czasie"), (5.6, " malujemy")]
    assert not card_camera.named_between(hourglass, said, 4.7, 5.05), "'w tym czasie' is not about the hourglass"
    for phrase in ([" od", " czasu"], [" na", " czas"], [" w", " czasie"]):
        assert not card_camera.named_between(hourglass, [(5.0 + 0.1 * k, w) for k, w in enumerate(phrase)], 4.9, 5.2)
    assert card_camera.named_between(hourglass, [(5.0, " czas"), (5.2, " klejenia")], 4.9, 5.2)
    stops = [{"t": 0, "z": 0.87, "x": 0, "y": 0, "keep": ["hours", "hourglass"]},
             {"t": 5.05, "z": 1.53, "x": -200, "y": 0, "keep": ["hourglass"], "move": 0.35}]
    card = {"id": "c", "safe": {"x": 0, "y": 0, "w": 1080, "h": 1000}, "canvas": "v", "stops": stops,
            "pieces": [{"id": "hourglass", "k": "prop", "x": 300, "y": 0, "w": 300, "h": 300, "win": [0, 99]},
                       {"id": "hours", "k": "bars", "x": 0, "y": 400, "w": 900, "h": 200, "win": [0, 99]}]}
    assert card_camera.move_word_problems(card, [hourglass, {"id": "hours", "k": "bars"}], said)


HELD = {"id": "s2", "safe": {"x": 0, "y": 0, "w": 900, "h": 900}, "pieces": [{"id": "lamp", "k": "big", "win": [0, 9], "x": 100, "y": 100, "w": 300, "h": 200}],
        "stops": [{"t": 0, "z": 1, "x": 0, "y": 0}, {"t": 3, "move": 0.5, "z": 1.6, "x": 100, "y": 100, "keep": ["lamp"]}]}


def test_a_move_onto_a_piece_kept_from_the_card_before_needs_its_words(tmp_path, monkeypatch):
    """a card with "extends" starts with pieces of another card: the check read only its own, so the move passed in silence (review of 2026-12-25)"""
    specs = [{"id": "s1", "type": "scene", "dur": 4, "els": [{"k": "big", "id": "lamp", "t": "Lampa", "at": 0.5}]}, {"id": "s2", "type": "scene", "dur": 9, "extends": "s1", "els": []}]
    raw = json.dumps(specs); (tmp_path / "gfx_specs.json").write_text(raw)
    held = [{"k": "big", "id": "lamp", "t": "Lampa", "at": -603.5}]  # as scene_check --cam writes them
    (tmp_path / "scene_cam.json").write_text(json.dumps({"sha256": hashlib.sha256(raw.encode()).hexdigest(), "cards": [{**HELD, "held": held}]}))
    monkeypatch.setattr(card_camera.scene_map, "film_clock", lambda *_a: ({"s2": [0.0]}, None))
    monkeypatch.setattr(card_camera, "card_words", lambda *_a: [])
    plan = {"gfx_specs": "gfx_specs.json", "words": "w.json"}
    for text, bad in (("banan", 1), ("lampa", 0)):
        (tmp_path / "w.json").write_text(json.dumps({"transcription": [{"text": text, "offsets": {"from": 2800, "to": 3000}}]}))
        monkeypatch.setattr(card_camera, "card_said", lambda *_a, t=text: [(2.8, t)])
        out = [x for x in card_camera.check(tmp_path, plan, tmp_path / "scene_cam.json") if "closes in" in x]
        assert len(out) == bad, (text, out)


def test_a_move_onto_a_piece_nobody_knows_is_named():
    out = card_camera.move_word_problems(HELD, [], [(2.8, "banan")])
    assert len(out) == 1 and "lamp" in out[0] and "not a piece of this card" in out[0]


def test_the_marks_are_one_list_here_and_in_the_drawing():
    """the kinds of pieces that sit on others stood in four places"""
    import re

    import accepted
    import scene_fit
    js = (Path(__file__).resolve().parents[1] / "gfx" / "scene_lib.mjs").read_text()
    kinds = re.search(r"export const OVERLAY_KINDS = new Set\(\[([^\]]+)\]\)", js)
    assert kinds and set(re.findall(r"'(\w+)'", kinds[1])) == set(card_camera.OVERLAY)
    assert accepted.OVERLAY is scene_fit.OVERLAY is card_camera.OVERLAY
