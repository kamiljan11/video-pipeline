"""scene_map.py: drawing held to the words it draws (short loop 2026-12-04)."""
import copy
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import scene_map

TIMES = [float(i) for i in range(40)]  # word i said at second i
PLAN = {"gfx_lead": 0.0, "gfx": [{"id": "a", "word": 10}, {"id": "b", "word": 20}]}


def specs(a_els=None, b_els=None):
    return [{"id": "a", "type": "scene", "els": a_els if a_els is not None else [
                {"id": "h", "k": "head", "at": 0.1}, {"id": "s", "k": "stat", "at": 3.0}, {"id": "st", "k": "stamp", "at": 4.0}]},
            {"id": "b", "type": "scene", "els": b_els if b_els is not None else [
                {"id": "f", "k": "form", "at": 0.1}, {"id": "c", "k": "code", "at": 5.0}]}]


def beats(**over):
    b = [{"w": [10, 11], "shape": "title", "idea": "name", "card": "a", "pieces": ["h"]},
         {"w": [12, 14], "shape": "quantity", "idea": "count", "card": "a", "pieces": ["s", "st"]},
         {"w": [15, 19], "shape": None, "idea": "face", "card": None},
         {"w": [20, 22], "shape": "thing", "idea": "setting", "card": "b", "pieces": ["f"]},
         {"w": [24, 26], "shape": "proof", "idea": "prompt", "card": "b", "pieces": ["c"]}]
    for x in b:
        if x["card"]: x.update(picture="a thing from the sentence", device="object")
    for k, v in over.items():
        n, key = k.split("_", 1); b[int(n[1:])][key] = v
    return {"thoughts": b}


class SceneMapTest(unittest.TestCase):
    def test_a_map_that_draws_what_is_said_passes_with_metrics(self):
        bad, m = scene_map.problems(beats(), specs(), PLAN, TIMES)
        self.assertEqual(bad, [])
        self.assertEqual((m["thoughts"], m["ideas"], m["sync_pct"], m["face_thoughts"]), (5, 4, 100.0, 1))
        self.assertEqual(m["main_kinds"], ["code", "form", "head", "stat"])
        self.assertEqual(m["template_pct"], 50.0)  # head and stat are templates, form and code draw things

    def test_a_drawn_thought_without_its_picture_is_named(self):  # short loop iteration 8: the idea comes from the sentence
        bad, _ = scene_map.problems(beats(b1_picture=""), specs(), PLAN, TIMES)
        self.assertTrue(any("thought 1" in b and '"picture"' in b for b in bad), bad)
        bad, _ = scene_map.problems(beats(b1_device="vibes"), specs(), PLAN, TIMES)
        self.assertTrue(any("thought 1" in b and '"device"' in b for b in bad), bad)

    def test_a_piece_no_beat_draws_is_named(self):
        els = [{"id": "h", "k": "head", "at": 0.1}, {"id": "s", "k": "stat", "at": 3.0}, {"id": "st", "k": "stamp", "at": 4.0},
               {"id": "x", "k": "chip", "at": 5.0}]
        bad, _ = scene_map.problems(beats(), specs(a_els=els), PLAN, TIMES)
        self.assertTrue(any("'x' (chip) belongs to no thought" in b for b in bad), bad)

    def test_a_kind_that_does_not_fit_the_shape_is_named(self):
        bad, _ = scene_map.problems(beats(b1_shape="sequence"), specs(), PLAN, TIMES)
        self.assertTrue(any("a 'stat' does not draw a 'sequence' thought" in b for b in bad), bad)

    def test_a_pair_of_one_kind_draws_a_contrast_a_single_one_does_not(self):  # short loop iteration 7: two same-tone quotes
        pair = [{"id": "f", "k": "form", "at": 0.1}, {"id": "c", "k": "quote", "at": 4.0}, {"id": "d", "k": "quote", "at": 5.0}]
        m = beats(b4_shape="contrast", b4_pieces=["c", "d"])
        self.assertEqual(scene_map.problems(m, specs(b_els=pair), PLAN, TIMES)[0], [])
        one = [{"id": "f", "k": "form", "at": 0.1}, {"id": "c", "k": "quote", "at": 5.0}]
        bad, _ = scene_map.problems(beats(b4_shape="contrast"), specs(b_els=one), PLAN, TIMES)
        self.assertTrue(any("a 'quote' does not draw a 'contrast' thought" in b for b in bad), bad)

    def test_a_phone_with_real_screens_draws_a_thing_not_a_quantity(self):  # NOTES_LOG 212
        els = [{"id": "f", "k": "form", "at": 0.1}, {"id": "c", "k": "phone", "at": 5.0, "shots": ["file:///w/a.png"]}]
        bad, _ = scene_map.problems(beats(b4_shape="thing"), specs(b_els=els), PLAN, TIMES)
        self.assertFalse(any("does not draw" in b for b in bad), bad)
        bad, _ = scene_map.problems(beats(b4_shape="quantity"), specs(b_els=els), PLAN, TIMES)
        self.assertTrue(any("a 'phone' does not draw a 'quantity' thought" in b for b in bad), bad)

    def test_a_prop_draws_any_shape_and_is_not_a_template(self):  # drawing bake-off 2026-12-04: metaphor objects
        els = [{"id": "f", "k": "form", "at": 0.1}, {"id": "c", "k": "prop", "at": 5.0}]
        bad, m = scene_map.problems(beats(b4_shape="quantity"), specs(b_els=els), PLAN, TIMES)
        self.assertEqual(bad, [])
        self.assertEqual(m["template_pct"], 50.0)  # head, stat templates; form, prop drawn from the story

    def test_a_piece_off_its_words_is_named(self):  # stat at 3.0 s of card a = second 13; beat words 25-26 said at 15-16 s of the card
        bad, m = scene_map.problems(beats(b1_w=[35, 36]), specs(), PLAN, TIMES)
        self.assertTrue(any("piece 's' comes in at 3.00 s" in b for b in bad), bad)
        self.assertLess(m["sync_pct"], 100)

    def test_a_piece_in_with_the_card_lands_when_it_changes_on_its_word(self):  # K107 2026-12-06: big word in as a question, "set" to the answer
        stat = lambda **kw: specs(a_els=[{"id": "h", "k": "head", "at": 0.1}, {"id": "s", "k": "stat", "at": 3.0, **kw}, {"id": "st", "k": "stamp", "at": 4.0}])
        # the sync rule alone: a piece this far before its thought is also named as drawn ahead (NoDrawingAheadTest)
        names_s = lambda sp: [b for b in scene_map.problems(beats(b1_w=[35, 36]), sp, PLAN, TIMES)[0] if "piece 's'" in b and "before the first word" not in b]
        self.assertEqual(names_s(stat(set=[[25.2, "40"]])), [])  # changes on its words (said at 25-26 s of card a, which starts on word 10)
        self.assertEqual(names_s(stat(verb_at=25.4)), [])
        self.assertEqual(names_s(stat(acts=[{"do": "pop", "at": 25.0}])), [])
        self.assertEqual(names_s(stat(items=[{"label": "x", "v": 0.5, "at": 25.3}])), [])  # a bar drawn on its word
        self.assertEqual(len(names_s(stat(items=[{"label": "x", "v": 0.5, "at": 9.0}]))), 1)
        self.assertEqual(names_s(stat(mark=[[25.1, 0, "x"]])), [])  # a code line marked on its word
        for part in ({"fill": [[25.2, 30, "bad"]]}, {"lit": [[25.0, 1]]}, {"rows": [{"t": "x", "mark_at": 25.5}]},
                     {"steps": [{"text": "x", "at": 25.3}]}, {"button": {"text": "x", "press_at": 25.1}}, {"sweep_at": 25.2}):
            self.assertEqual(names_s(stat(**part)), [], part)  # orch-long-empty-boards: what the piece shows changes on its word
        self.assertEqual(len(names_s(stat(pulse_at=[25.2]))), 1)  # a pulse only stresses it: no change
        late = names_s(stat(set=[[9.0, "40"]]))  # a change off its words still names it
        self.assertEqual(len(late), 1); self.assertIn("comes in at 3.00 s and changes at no word", late[0])

    def test_change_times_reads_every_timed_part(self):
        e = {"at": 0.0, "pulse_at": [1.0], "fill": [[2.0, 3, "bad"]], "head": [[3.0, 0.5]], "rows": ["a", {"t": "b", "hl_at": 4.0}],
             "lanes": [{"segs": [{"from": 0, "to": 1, "at": 5.0}]}], "on_at": 6.0, "points": [[7.0, 8.0]], "flag": True}
        self.assertEqual(sorted(scene_map.change_times(e)), [0.0, 2.0, 3.0, 4.0, 5.0, 6.0])  # pulses and coordinates are not changes

    def test_a_card_over_two_keeps_is_timed_on_the_film_clock(self):  # D1 2026-12-05: words 11-12 cut out under card a
        under = {"a": [10.0, 10.5, 13.0, 13.5, 14.0, 14.5, 15.0]}  # build_edl card_times: source second at card 0, 0.5, 1.0 ...
        on_film = specs(a_els=[{"id": "h", "k": "head", "at": 0.1}, {"id": "s", "k": "stat", "at": 1.0}, {"id": "st", "k": "stamp", "at": 1.5}])
        self.assertEqual(scene_map.problems(beats(), on_film, PLAN, TIMES, under=under)[0], [])
        self.assertTrue(scene_map.problems(beats(), on_film, PLAN, TIMES)[0])  # the source clock puts word 13 at 3 s: wrong
        bad, _ = scene_map.problems(beats(), specs(), PLAN, TIMES, under=under)
        self.assertTrue(any("piece 'st' comes in at 4.00 s" in b for b in bad), bad)  # 4 s on film is past word 14 (1.5 s)
        self.assertIsNone(scene_map.card_second(under["a"], 12.0))  # a word cut between the keeps has no card second
        self.assertEqual(scene_map.card_second([140.39, 148.81, 149.31], 148.6), 0.29)  # the keep came in between two samples:
        self.assertEqual(scene_map.card_second([140.39, 148.81, 149.31], 140.6), 0.21)  # timed back from the next / on from this

    def test_the_cli_says_which_clock_it_uses_and_names_an_untimed_card(self):  # pg-review smap code-1: no silent fallback
        import io
        import json
        import tempfile
        from contextlib import redirect_stdout
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            (d / "map.json").write_text(json.dumps(beats())); (d / "specs.json").write_text(json.dumps(specs()))
            (d / "w.json").write_text(json.dumps({"transcription": [{"text": f" w{i}", "offsets": {"from": i * 1000}} for i in range(40)]}))
            (d / "plan.json").write_text(json.dumps({**PLAN, "scene_map": "map.json", "gfx_specs": "specs.json", "words": "w.json",
                                                     "keeps": [[10, 30]]}))
            out = io.StringIO()
            with redirect_stdout(out): rc = scene_map.main(["x", str(d / "plan.json")])
            self.assertEqual(rc, 0); self.assertIn("no edl.json yet", out.getvalue())
            edl = {"segments": [{"in": 9.9, "out": 31.0}], "overlays": [{"id": "a", "at": 0.1, "dur": 9}]}  # card b not placed
            (d / "edl.json").write_text(json.dumps(edl))
            out = io.StringIO()
            with redirect_stdout(out): rc = scene_map.main(["x", str(d / "plan.json")])
            self.assertEqual(rc, 1); self.assertIn("card 'b': not in edl.json", out.getvalue())
            (d / "edl.json").write_text(json.dumps({**edl, "segments": [{"in": 35.0, "out": 39.0}]}))  # cut from other keeps
            out = io.StringIO()
            with redirect_stdout(out): rc = scene_map.main(["x", str(d / "plan.json")])
            self.assertEqual(rc, 1); self.assertIn("cut from other keeps", out.getvalue())
            (d / "plan.json").write_text(json.dumps({**PLAN, "scene_map": "map.json", "gfx_specs": "specs.json", "words": "w.json",
                                                     "keeps": [[10, 9999]]}))  # a keep past the words: a message, no traceback
            out = io.StringIO()
            with redirect_stdout(out): rc = scene_map.main(["x", str(d / "plan.json")])
            self.assertEqual(rc, 1); self.assertIn("does not fit plan.json", out.getvalue())
            (d / "edl.json").write_text(json.dumps({**edl, "segments": [{"in": 7.0, "out": 31.0}]}))  # cut from an explicit t0
            (d / "plan.json").write_text(json.dumps({**PLAN, "scene_map": "map.json", "gfx_specs": "specs.json", "words": "w.json",
                                                     "keeps": [[10, 30, {"t0": 7.2}]]}))  # build_edl's [w0, w1, {t0, t1}] (data-1)
            out = io.StringIO()
            with redirect_stdout(out): scene_map.main(["x", str(d / "plan.json")])
            self.assertIn("card 'b': not in edl.json", out.getvalue())  # the clock was built: only the unplaced card is named
            self.assertNotIn("other keeps", out.getvalue()); self.assertNotIn("unpack", out.getvalue())

    def test_same_shape_and_kind_twice_in_a_row_is_named(self):
        bad, _ = scene_map.problems(beats(b4_shape="thing"), specs(b_els=[{"id": "f", "k": "form", "at": 0.1}, {"id": "c", "k": "form", "at": 5.0}]), PLAN, TIMES)
        self.assertTrue(any("same shape 'thing' and piece 'form'" in b for b in bad), bad)

    def test_too_few_kinds_is_named(self):
        sp = specs(b_els=[{"id": "f", "k": "stat", "at": 0.1}, {"id": "c", "k": "head", "at": 5.0}])
        bad, _ = scene_map.problems(beats(b3_shape="quantity", b4_shape="title"), sp, PLAN, TIMES)
        self.assertTrue(any("only 2 main piece kinds" in b for b in bad), bad)

    def test_a_piece_drawn_by_two_beats_and_unknown_cards_are_named(self):
        bad, _ = scene_map.problems(beats(b1_pieces=["h", "s", "st"]), specs(), PLAN, TIMES)
        self.assertTrue(any("'h' of 'a' is already drawn by thought 0" in b for b in bad), bad)
        bad, _ = scene_map.problems(beats(b3_card="zz"), specs(), PLAN, TIMES)
        self.assertTrue(any("card 'zz' is not a scene the plan places" in b for b in bad), bad)

    def test_sync_window_is_up_to_0_6_s_before_the_word_or_1_2_s_after(self):  # pg-review 2026-12-04: it was the other way round
        sp = [{"id": "a", "type": "scene", "els": [{"id": "p", "k": "stat", "at": 5.0}, {"id": "h", "k": "head", "at": 0.1}]}]
        plan = {"gfx_lead": 0.0, "gfx": [{"id": "a", "word": 0}]}
        times = [0.0, 5.5, 6.0, 3.7, 3.9, 6.3]  # word 1: 0.5 s after the piece, 2: 1.0 s after, 3: 1.3 s before, 4: 1.1 s before, 5: 1.3 s after
        def run(w):
            m = {"thoughts": [{"w": [0, 0], "shape": "title", "idea": "t", "card": "a", "pieces": ["h"]},
                              {"w": [w, w], "shape": "quantity", "idea": "n", "card": "a", "pieces": ["p"]}]}
            return [b for b in scene_map.problems(m, sp, plan, times)[0] if "piece 'p'" in b]
        self.assertEqual(run(1), []); self.assertEqual(run(4), [])  # piece 0.5 s before its word / 1.1 s after it
        self.assertNotEqual(run(2), []); self.assertNotEqual(run(3), [])  # piece 1.0 s before the word / 1.3 s after it

    def test_a_card_word_outside_the_transcript_is_named(self):
        bad, _ = scene_map.problems({"thoughts": []}, [{"id": "a", "els": []}], {"gfx": [{"id": "a", "word": 99}]}, [0.0] * 40)
        self.assertTrue(any("word 99 is not in the transcript (40 words)" in b for b in bad), bad)

    def test_bad_words_and_shape_are_named(self):
        bad, _ = scene_map.problems(beats(b0_w=[11, 99]), specs(), PLAN, TIMES)
        self.assertTrue(any('"w" = [first word, last word]' in b for b in bad), bad)
        bad, _ = scene_map.problems(beats(b0_shape="vibes"), specs(), PLAN, TIMES)
        self.assertTrue(any('"shape" = one of' in b for b in bad), bad)


if __name__ == "__main__":
    unittest.main()


class NoDrawingAheadTest(unittest.TestCase):
    """Kamil 2026-12-14: "nie rysowac do przodu tylko wtedy maja elementy wchodzic jak jest na to moment bo o tym mowie"
    (long koszt AI: 36 of 144 pieces in before their thought, the table of ch3_warsztat 15.8 s early)"""

    def ahead(self, smap, sp):
        return [b for b in scene_map.problems(smap, sp, PLAN, TIMES)[0] if "before the first word" in b]

    def test_a_piece_in_before_its_thought_is_named(self):  # thought 1 = words 12-14 = seconds 2-4 of card a
        early = specs(a_els=[{"id": "h", "k": "head", "at": 0.1}, {"id": "s", "k": "stat", "at": 0.0, "set": [[2.2, "40"]]}, {"id": "st", "k": "stamp", "at": 4.0}])
        bad = self.ahead(beats(), early)
        self.assertEqual(len(bad), 1); self.assertIn("piece 's' comes in at 0.00 s, 2.0 s before", bad[0])
        self.assertEqual(self.ahead(beats(), specs()), [])  # stat at 3.0 s, said from 2.0 s
        on_time = specs(a_els=[{"id": "h", "k": "head", "at": 0.1}, {"id": "s", "k": "stat", "at": 2.0 - scene_map.AHEAD}, {"id": "st", "k": "stamp", "at": 4.0}])
        self.assertEqual(self.ahead(beats(), on_time), [])  # the entrance may lead its word by AHEAD

    def test_on_word_moves_an_early_piece_and_its_enter_act(self):
        sp = specs(a_els=[{"id": "h", "k": "head", "at": 0.1}, {"id": "st", "k": "stamp", "at": 4.0},
                          {"id": "s", "k": "prop", "at": 0.0, "acts": [{"do": "enter", "at": 0.0}, {"do": "strike", "at": 2.5}]}])
        smap = beats()
        self.assertEqual(scene_map.on_word(smap, sp, PLAN, TIMES), [("a", "s", 0.0, 1.7)])
        s = sp[0]["els"][2]
        self.assertEqual((s["at"], s["acts"][0]["at"], s["acts"][1]["at"]), (1.7, 1.7, 2.5))
        self.assertEqual(sp[0].get("cam"), "grow")  # the board is framed on what is there, never bare
        self.assertIs(sp[0].get("grow_alone"), True)  # the piece that waits alone fills the free area until this one's word
        self.assertEqual(self.ahead(smap, sp), [])
        self.assertEqual(scene_map.on_word(smap, sp, PLAN, TIMES), [])  # nothing left to move

    def test_on_word_frames_a_card_beside_the_speaker_too_and_keeps_an_authored_camera(self):
        early = [{"id": "h", "k": "head", "at": 0.1}, {"id": "st", "k": "stamp", "at": 4.0}, {"id": "s", "k": "prop", "at": 0.0}]
        side = specs(a_els=[dict(e) for e in early]); side[0]["layout"] = "side"
        self.assertEqual(len(scene_map.on_word(beats(), side, PLAN, TIMES)), 1)
        self.assertEqual((side[0].get("cam"), side[0].get("grow_alone")), ("grow", True))
        own = specs(a_els=[dict(e) for e in early]); own[0]["canvas_zoom"] = [{"t": 0, "on": "h"}]
        self.assertEqual(len(scene_map.on_word(beats(), own, PLAN, TIMES)), 1)
        self.assertNotIn("cam", own[0]); self.assertNotIn("grow_alone", own[0])  # the editor's camera stops stay
        still = specs()  # nothing moved: the card is not touched
        self.assertEqual(scene_map.on_word(beats(), still, PLAN, TIMES), [])
        self.assertNotIn("cam", still[0]); self.assertNotIn("grow_alone", still[0])

    def test_on_word_moves_the_parts_that_came_in_with_the_piece(self):
        # a chat in at 0.0 with its first bubble at 0.0 and a second at 2.5: the first bubble comes in with the moved chat
        sp = specs(a_els=[{"id": "h", "k": "head", "at": 0.1}, {"id": "st", "k": "stamp", "at": 4.0},
                          {"id": "s", "k": "chat", "at": 0.0, "msgs": [{"t": "a", "at": 0.0}, {"t": "b", "at": 2.5}]}])
        self.assertEqual(scene_map.on_word(beats(), sp, PLAN, TIMES), [("a", "s", 0.0, 1.7)])
        self.assertEqual([m["at"] for m in sp[0]["els"][2]["msgs"]], [1.7, 2.5])
        e = {"at": 0.5, "rows": [{"at": 0.5, "on": True}, {"at": 0.9}], "n": 0.5}
        scene_map.with_piece(e, 0.5, 2.0)
        self.assertEqual((e["rows"][0]["at"], e["rows"][1]["at"], e["n"], e["rows"][0]["on"]), (2.0, 0.9, 0.5, True))

    def test_a_piece_that_draws_an_earlier_thought_is_mapped_there(self):
        # a table mapped to the thought of its last row (words 24-26 of card b = 4-6 s) fills its first row on words 20-22
        sp = specs(b_els=[{"id": "f", "k": "form", "at": 0.1}, {"id": "c", "k": "prop", "at": 0.0, "acts": [{"do": "strike", "at": 1.0}, {"do": "strike", "at": 5.0}]}])
        smap = beats()
        self.assertEqual(len(self.ahead(smap, sp)), 1)
        self.assertEqual(scene_map.on_word(smap, sp, PLAN, TIMES), [])  # in at 0.0, its first thought starts at 0.0: no move
        self.assertEqual(smap["thoughts"][3]["pieces"], ["f", "c"]); self.assertEqual(smap["thoughts"][4]["pieces"], [])
        self.assertEqual(self.ahead(smap, sp), [])

    def test_the_cli_writes_a_map_changed_without_a_move(self):
        # 2026-12-14: a card's bars, in at 0.0 and mapped to the second thought, already fill on the words of the first.
        # --on-word mapped them there in memory, moved nothing, wrote nothing, and the check right after named the piece
        # "before the first word"
        sp = specs(b_els=[{"id": "f", "k": "form", "at": 0.1}, {"id": "c", "k": "prop", "at": 0.0, "acts": [{"do": "strike", "at": 1.0}, {"do": "strike", "at": 5.0}]}])
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            (d / "map.json").write_text(json.dumps(beats())); (d / "specs.json").write_text(json.dumps(sp))
            (d / "w.json").write_text(json.dumps({"transcription": [{"text": f" w{i}", "offsets": {"from": i * 1000}} for i in range(40)]}))
            (d / "plan.json").write_text(json.dumps({**PLAN, "scene_map": "map.json", "gfx_specs": "specs.json", "words": "w.json"}))
            out = io.StringIO()
            with redirect_stdout(out): rc = scene_map.main(["x", str(d / "plan.json"), "--on-word"])
            self.assertEqual(rc, 0); self.assertIn("piece 'c' mapped to thought 3", out.getvalue())
            got = json.loads((d / "map.json").read_text())["thoughts"]
            self.assertEqual((got[3]["pieces"], got[4]["pieces"]), (["f", "c"], []))
            self.assertEqual(json.loads((d / "specs.json").read_text()), sp)  # no piece moved: the specs are left as they were
            out = io.StringIO()
            with redirect_stdout(out): scene_map.main(["x", str(d / "plan.json")])
            self.assertNotIn("before the first word", out.getvalue())

    def test_a_piece_changing_before_any_thought_of_its_own_is_left_for_the_editor(self):
        sp = specs(a_els=[{"id": "h", "k": "head", "at": 0.1}, {"id": "st", "k": "stamp", "at": 4.0},
                          {"id": "s", "k": "stat", "at": 0.0, "set": [[0.3, "40"]]}])  # a stat does not draw the title thought
        smap = beats()
        self.assertEqual(scene_map.on_word(smap, sp, PLAN, TIMES), [])
        self.assertEqual(len(self.ahead(smap, sp)), 1)


class SourceScreenTest(unittest.TestCase):
    """NOTES_LOG 104 (Kamil 2026-12-05, KFC clone): a thing the speaker saw or read is shown by its REAL screenshot."""
    WORDS = [" w"] * 40

    def run_(self, words, thought=None, b_els=None):
        m = beats()
        m["thoughts"][3].update(thought or {})
        return scene_map.problems(m, specs(b_els=b_els), PLAN, TIMES, words)[0]

    def test_a_seen_thing_without_its_screenshot_fails(self):
        words = list(self.WORDS); words[21] = " widziałem"
        bad = self.run_(words)
        self.assertTrue(any("'widziałem'" in b and '"source"' in b for b in bad), bad)

    def test_the_real_screenshot_on_a_panel_or_a_stated_reason_passes(self):
        words = list(self.WORDS); words[21] = " post"
        els = [{"id": "f", "k": "panel", "at": 0.1, "img": "file:///w/src_kfc.png"}, {"id": "c", "k": "code", "at": 5.0}]
        self.assertEqual(self.run_(words, {"source": "src_kfc.png"}, els), [])
        self.assertEqual(self.run_(words, {"source": None, "source_why": "no screen exists, the form is ours"}), [])
        self.assertTrue(self.run_(words, {"source": "other.png"}, els))  # a screenshot the card does not show

    def test_no_cue_no_rule_and_old_callers_unchanged(self):
        self.assertEqual(self.run_(list(self.WORDS)), [])
        self.assertEqual(scene_map.problems(beats(), specs(), PLAN, TIMES)[0], [])


class FactAndWayBackTest(unittest.TestCase):
    """Kamil K29 (facts: the real screen, highlighted and zoomed) and K39 (NOTES_LOG 116: a way back is a drawn arrow)."""
    WORDS = SourceScreenTest.WORDS
    run_ = SourceScreenTest.run_

    def test_k29_fact_without_a_marked_source_fails(self):  # short 3 thought 11: "100 razy" drawn as a big number, no source
        words = list(self.WORDS); words[21] = " 100"; words[22] = " razy"
        bad = self.run_(words)
        self.assertTrue(any("'100 razy'" in b and '"crop"' in b for b in bad), bad)
        shot = [{"id": "f", "k": "panel", "at": 0.1, "img": "file:///w/src_study.png"}, {"id": "c", "k": "code", "at": 5.0}]
        self.assertTrue(any("'100 razy'" in b for b in self.run_(words, {"source": "src_study.png"}, shot)))  # neither zoom nor mark
        zoomed = [dict(shot[0], crop=[0.1, 0.2, 0.5]), shot[1]]
        self.assertEqual(self.run_(words, {"source": "src_study.png"}, zoomed), [])
        marked = shot + [{"id": "r", "k": "ring", "at": 1.0}]
        self.assertEqual(self.run_(words, {"source": "src_study.png", "pieces": ["f", "r"]}, marked), [])
        self.assertEqual(self.run_(words, {"source": None, "source_why": "an imagined case, no study behind it"}), [])

    def test_an_action_on_a_screen_shows_that_screen(self):  # Kamil 2026-12-06: "napisz w komentarzu" as a YT comment being written
        words = list(self.WORDS); words[21] = " napisz"; words[22] = " w komentarzu"
        drawn = [{"id": "f", "k": "stat", "at": 0.1}, {"id": "c", "k": "prop", "at": 5.0}]  # a drawing, no screen
        bad = self.run_(words, {}, drawn)
        self.assertTrue(any("action on a screen" in b and "napisz w komentarzu" in b for b in bad), bad)
        post = [{"id": "f", "k": "post", "at": 0.1, "name": "Ty", "t": "Mam swój sposób"}, {"id": "c", "k": "prop", "at": 5.0}]
        self.assertEqual([b for b in self.run_(words, {}, post) if "action on a screen" in b], [])

    def test_comments_under_the_film_are_the_youtube_page(self):  # Kamil 2026-12-14, 20:41 of the koszt AI long (NOTES_LOG 211)
        words = list(self.WORDS); words[21] = " podzielić"; words[22] = " w komentarzach"
        slips = [{"id": "f", "k": "post", "at": 0.1, "name": "Ty", "t": "Mój koszt"}, {"id": "c", "k": "prop", "at": 5.0}]  # the long's DRY: drawn slips
        bad = self.run_(words, {}, slips)
        self.assertTrue(any("comments under the film" in b and "w komentarzach" in b and '"yt"' in b for b in bad), bad)
        page = [{"id": "f", "k": "yt", "at": 0.1, "title": "Film", "channel": "Kamil Jan", "scroll_at": 1.0, "t": "Mój koszt", "type_at": 2.0}, {"id": "c", "k": "prop", "at": 5.0}]
        self.assertEqual([b for b in self.run_(words, {}, page) if "comments under the film" in b or "action on a screen" in b], [])

    def test_together_means_two_moves_in_the_same_moment(self):  # Kamil 2026-12-14, 15:57 of the koszt AI long (NOTES_LOG 206)
        words = list(self.WORDS); words[21] = " działa"; words[22] = " równolegle"
        acts = lambda a, b: [{"id": "f", "k": "stat", "at": 0.1}, {"id": "c", "k": "prop", "at": 5.0, "acts": [{"do": "roll_a", "at": a}, {"do": "roll_b", "at": b}]}]
        mine = lambda bad: [x for x in bad if "happen together" in x]
        bad = mine(self.run_(words, {"pieces": ["c"]}, acts(6.48, 8.74)))  # the long's DRY: one cart, then the other
        self.assertTrue(bad and "'równolegle'" in bad[0] and "1.5 s apart" in bad[0], bad)
        self.assertEqual(mine(self.run_(words, {"pieces": ["c"]}, acts(6.5, 6.5))), [])
        self.assertEqual(mine(self.run_(list(self.WORDS), {"pieces": ["c"]}, acts(6.48, 8.74))), [])  # no such word: any order

    def test_an_excuse_naming_an_outside_source_fails(self):  # Kamil 2026-12-06: research / GitHub shown as a screen, a gate
        for why in ("his summary of a Princeton paper (arXiv 2610.06522)", "Lemkin's own posts on X; no screenshot in the work dir",
                    "an issue title he quotes"):
            bad = self.run_(list(self.WORDS), {"source": None, "source_why": why})
            self.assertTrue(any("names an outside source" in x for x in bad), (why, bad))
        self.assertEqual([x for x in self.run_(list(self.WORDS), {"source": None, "source_why": "his own story and system"})
                          if "outside source" in x], [])

    def test_k39_way_back_said_but_not_drawn_fails(self):  # short 3 thought 9: "z powrotem" drawn as a form
        words = list(self.WORDS); words[21] = " z"; words[22] = " powrotem"
        bad = self.run_(words)
        self.assertTrue(any("'z powrotem'" in b and '"back"' in b for b in bad), bad)
        flow = [{"id": "f", "k": "flow", "at": 0.1, "steps": ["a", "b", "c"], "back": [[2, 0, 1.5]]}, {"id": "c", "k": "code", "at": 5.0}]
        self.assertEqual(self.run_(words, {"shape": "sequence"}, flow), [])
        self.assertEqual(self.run_(words, {"back_why": "'wraca' here = he comes back to the topic"}), [])


class LogoAtTheNameTest(unittest.TestCase):
    """Kamil K11, NOTES_LOG 84: "wspominam nazwę własną obsydian, to normalne by było, żeby logo wstawić"."""
    WORDS = SourceScreenTest.WORDS

    def run_(self, words, thought=None, b_els=None, logos=None, n=3):
        m = beats()
        m["thoughts"][n].update(thought or {})
        plan = dict(PLAN, logos=logos) if logos is not None else PLAN
        return scene_map.problems(m, specs(b_els=b_els), plan, TIMES, words)[0]

    def test_k11_name_said_without_its_logo_fails(self):  # short 2 thought 2: "obsydianę" with no logo on screen
        words = list(self.WORDS); words[21] = " obsydianę"
        self.assertTrue(any("'obsidian'" in b and '"logos"' in b for b in self.run_(words)))
        face = list(self.WORDS); face[16] = " Obsidian"  # said over the face alone: still no logo
        self.assertTrue(any("'obsidian'" in b for b in self.run_(face, n=2)))
        els = [{"id": "f", "k": "form", "at": 0.1, "icon": "file:///w/logos/obsidian.svg"}, {"id": "c", "k": "code", "at": 5.0}]
        self.assertEqual(self.run_(words, b_els=els, logos={"obsidian": "logos/obsidian.svg"}), [])
        self.assertTrue(self.run_(words, b_els=els, logos={"obsidian": "logos/other.svg"}))  # the card shows another file
        self.assertEqual(self.run_(words, {"logo_why": "the app is only named in passing, its screen follows"}), [])

    def test_names_are_data_with_whisper_spellings(self):
        cues = scene_map.name_cues()
        self.assertTrue(cues["obsidian"].search(" obsydianę") and cues["chatgpt"].search(" czat GPT"))
        self.assertFalse(cues["claude"].search(" klocki"))
        self.assertFalse(cues["claude"].search(" Klaudia"))  # a name, not the model (pg-review r2)
        self.assertTrue(cues["claude"].search(" klaudem"))


# K133: a card of two thoughts over 40 words, one each 0.3 s: up on word 10 (its first thought), its second piece is drawn
# from the first frame although its thought starts on word 28
K133_TIMES = [round(0.3 * k, 2) for k in range(40)]
K133_PLAN = {"gfx_lead": -0.12, "gfx": [{"id": "harbour", "word": 10}]}
K133_THOUGHTS = [{"w": [10, 27], "shape": "title", "idea": "the harbour master puts the flag up", "card": "harbour", "pieces": ["flag"], "picture": "the big words of the flag",
                  "device": "literal", "source": None, "source_why": "an invented story"},
                 {"w": [28, 37], "shape": "thing", "idea": "a crane sets down a container", "card": "harbour", "pieces": ["crane"], "picture": "a crane over the quay",
                  "device": "literal", "source": None, "source_why": "an invented story"}]


def k133_card(crane_at: float = 0.0) -> dict:
    return {"id": "harbour", "type": "scene", "dur": 9.5, "els": [
        {"k": "big", "id": "flag", "at": 0.0, "t": "Flaga w górze", "set": [[2.0, "Statek wchodzi"]]},
        {"k": "prop", "id": "crane", "src": "ph:crane", "at": crane_at, "acts": [{"do": "enter", "at": crane_at}, {"do": "strike", "at": 7.5}]}]}


def k133(plan: dict | None = None, spec: dict | None = None) -> list[str]:
    return scene_map.problems({"thoughts": copy.deepcopy(K133_THOUGHTS)}, [spec or k133_card()], plan or K133_PLAN, K133_TIMES)[0]


def test_k133_a_piece_hung_on_the_board_before_it_was_said():  # Kamil 2026-12-07: "te tablice zostawiasz ją wczesniej"
    bad = k133()
    assert any("piece 'crane' comes in at 0.00 s, 5.5 s before the first word of its thought" in b for b in bad), bad
    assert not [b for b in k133(spec=k133_card(5.4)) if "before the first word" in b]


def test_k133_a_board_starts_at_its_first_mention():  # the same card put up on word 0, 3 s before the first word of its thought
    early = copy.deepcopy(K133_PLAN); early["gfx"][0]["word"] = 0
    bad = [b for b in k133(plan=early) if "before its first mention" in b]
    assert len(bad) == 1 and "card 'harbour': the board is up 3.1 s before its first mention" in bad[0], bad
    assert not [b for b in k133() if "before its first mention" in b]  # on word 10, its first word: the board is on time


# K137: one card over a few sentences written for this test, a word each half second; the card starts with word 0
K137_WORDS = ["Kolejka", "na", "szczyt", "rusza", "co", "kwadrans,", "a", "bilet", "kupisz", "w", "budce", "z", "zielonym", "dachem.", "Zimą", "peron",
              "zamiata", "się", "dwa", "razy,", "bo", "śnieg", "wraca.", "Na", "górze", "czeka", "koc", "i", "herbata", "z", "termosu."]
K137_TIMES = [0.5 * k for k in range(len(K137_WORDS))]
K137_PLAN = {"gfx_lead": 0.0, "gfx": [{"id": "summit", "word": 0}]}


def k137(first: str = "Uważaj!", words: list[str] | None = None) -> list[str]:
    """a big text with three values: `first` marked at 0.2 s, two values on their words"""
    card = {"type": "scene", "id": "summit", "dur": 16.0, "els": [
        {"k": "big", "id": "big1", "t": first, "at": 0.0, "set": [[5.6, "Zielona budka"], [12.6, "Koc na górze"]]}]}
    return scene_map.marker_problems([card], K137_PLAN, K137_TIMES, [" " + w for w in words or K137_WORDS], None, scene_map.name_cues())


def test_k137_a_marker_on_words_he_does_not_say_is_named():
    """K137 (NOTES_LOG 183, Kamil 2026-12-07: "upewnij sie ze podkreslasz realnie to o czym mowie"): the first value is marked
    while he says something else; the other two are said"""
    bad = k137()
    assert len(bad) == 1 and "'summit'" in bad[0] and '"Uważaj!"' in bad[0], bad


def test_k137_the_marker_passes_on_the_words_he_says():
    assert k137("Kolejka na szczyt") == []


def test_k137_a_name_said_in_another_spelling_counts():
    assert k137("Mój Obsidian", [*K137_WORDS[:1], "obsydianę", *K137_WORDS[2:]]) == []


def test_k137_marks_follow_the_drawn_timing():
    """quote: the *part* swept once written (scene_lib quote), big "set": each value marked once written (bigSwap)"""
    q = scene_map.marks({"k": "quote", "at": 1.0, "t": "To jest *ważne*"})
    assert q == [(1.4, 1.4 + len("To jest ważne") / scene_map.WRITE_CPS, "ważne")]
    b = scene_map.marks({"k": "big", "at": 0.0, "t": "Raz", "set": [[2.0, "Dwa"]], "write": False})
    assert b == [(0.2, 0.2, "Raz"), (2.0, 2.0, "Dwa")]
    assert scene_map.marks({"k": "big", "at": 0.0, "t": "Raz"}) == []  # no set: no marker


class LogoStoreTest(unittest.TestCase):
    """K137 (Kamil 2026-12-07 "miales w shorcie realnie logo uzywales"): a long drew YouTube unbranded, "no logo file in the work
    dir", while a short of the same film showed the official wordmark. The store is empty in the repository (style/logos/README.md),
    so the test brings its own"""

    def test_k137_a_missing_file_is_no_reason_when_the_store_has_the_logo(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        store = Path(t.name) / "style" / "logos"; store.mkdir(parents=True); (store / "youtube.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>")
        b = {"w": [0, 0], "pieces": ["film"], "logo_why": "YouTube is named as the place such videos live; the player is "
             "drawn without a brand (no logo file in the work dir)"}
        cues, said = scene_map.name_cues(), " ma na YouTubie kanał o latawcach"
        self.assertIsNone(scene_map.logo_problem("thought 97", b, {}, said, {}, cues), "an empty store: the reason stands")
        with mock.patch.object(scene_map, "LOGO_STORE", store):
            bad = scene_map.logo_problem("thought 97", b, {}, said, {}, cues)
            self.assertIn("style/logos/youtube.svg", bad or "")
            b["logo_why"] = "the page itself is on screen (source window limity)"  # a real reason stands
            self.assertIsNone(scene_map.logo_problem("t", b, {}, " na YouTubie", {}, cues))
            b["logo_why"] = "no logo file in the work dir"  # no file in the store: the reason stands
            self.assertIsNone(scene_map.logo_problem("t", b, {}, " Gemini", {}, cues))

    def test_the_polish_forms_of_youtube_are_heard(self):
        self.assertTrue(scene_map.name_cues()["youtube"].search(" na YouTubie"))

    def test_k137_one_logo_on_the_card_serves_every_thought_that_hears_the_name(self):
        # three overlapping thoughts of one card hear "YouTubie"; without the wordmark piece each one fails, with it all pass
        said = " sto osób ogląda na YouTubie, jak mój pies goni latawiec"
        thoughts = [{"w": [0, 9], "pieces": ["head"]}, {"w": [2, 9], "pieces": ["yt"]}, {"w": [3, 9], "pieces": ["order"]}]
        els = {"head": {"id": "head", "k": "head"}, "yt": {"id": "yt", "k": "prop", "src": "file:logos/youtube.svg"}, "order": {"id": "order", "k": "big"}}

        def problems(e: dict) -> list[str | None]:
            return [scene_map.logo_problem(f"thought {n}", b, e, said, {"youtube": "logos/youtube.svg"}, scene_map.name_cues()) for n, b in enumerate(thoughts)]
        self.assertTrue(all(p and "'youtube'" in p for p in problems({k: v for k, v in els.items() if k != "yt"})))
        self.assertEqual(problems(els), [None, None, None])


class ValueLeadTest(unittest.TestCase):
    """value_lead_problems (K168, NOTES_LOG 228): a value on screen comes in <= 0.6 s before he says it"""
    # (card second, word) of a sentence written for this test
    SAID = ((0.12, " klucz"), (0.66, " do"), (1.1, " piwnicy"), (1.24, " wisi"), (1.8, " obok"), (2.3, " lustra,"), (2.62, " a"), (3.28, " szafa"),
            (4.2, " ma"), (4.72, " przynajmniej"), (5.66, " cztery"), (6.06, " półki"), (6.3, " i"), (6.56, " przykręcane"), (6.9, " nogi."))

    def test_values_drawn_ahead_fail(self):
        e = {"k": "big", "id": "shelf", "set": [[2.18, "Obok lustra"], [3.16, "Cztery półki"], [4.03, "Przykręcone na stałe"]]}
        out = scene_map.value_lead_problems("t", "shelf", e, list(self.SAID))
        self.assertEqual(len(out), 2, out)
        self.assertIn("'Cztery półki' at 3.16 s, 2.5 s before", out[0])
        self.assertIn("'Przykręcone na stałe' at 4.03 s, 2.5 s before", out[1])  # its word is "przykręcane", not "przynajmniej"

    def test_on_their_words_they_pass(self):
        e = {"k": "big", "id": "shelf", "set": [[2.18, "Obok lustra"], [5.2, "Cztery półki"], [6.1, "Przykręcone na stałe"]]}
        self.assertEqual(scene_map.value_lead_problems("t", "shelf", e, list(self.SAID)), [])

    def test_a_value_he_never_says_is_left_to_the_marker_rule(self):
        e = {"k": "big", "id": "x", "set": [[0.0, "Cena klucza"]]}
        self.assertEqual(scene_map.value_lead_problems("t", "x", e, list(self.SAID)), [])

    # a counter (card seconds): "0" from 8.98 s, counts to 50 at 11.22 s, "50" said at 11.32 s
    COUNTED = ((9.6, " Do"), (10.1, " latarni"), (10.3, " prowadzi"), (10.7, " wąskich"), (11.0, " i"), (11.1, " stromych"),
               (11.32, " 50"), (11.7, " schodów"), (12.1, " wzwyż."))

    def test_a_stat_in_before_its_number_fails(self):
        e = {"k": "stat", "id": "stairs", "at": 8.98, "value": "50", "label": "schodów na latarnię",
             "count": {"from": 0, "to": 50, "d": 1.0, "at": 11.22}}
        out = scene_map.value_lead_problems("t", "stairs", e, list(self.COUNTED))
        self.assertEqual(len(out), 1, out)
        self.assertIn("'50' at 8.98 s, 2.3 s before", out[0])  # the count's own start (11.22) is on its word

    def test_a_stat_on_its_number_passes(self):
        e = {"k": "stat", "id": "stairs", "at": 11.0, "value": "50", "count": {"from": 0, "to": 50, "d": 1.0, "at": 11.22}}
        self.assertEqual(scene_map.value_lead_problems("t", "stairs", e, list(self.COUNTED)), [])

    def test_numbers_match_exactly(self):
        e = {"k": "stat", "id": "x", "at": 0.0, "value": "500 zł"}
        self.assertEqual(scene_map.value_lead_problems("t", "x", e, list(self.COUNTED)), [])  # "50" is not "500"

    def test_a_count_to_a_million_still_meets_its_word(self):
        e = {"k": "stat", "id": "x", "at": 0.0, "count": {"from": 0, "to": 1200000, "at": 0.0}}
        self.assertEqual(scene_map.shown_values(e), [(0.0, "1200000")])  # not 1.2e+06
        self.assertTrue(scene_map.value_lead_problems("t", "x", e, [(5.0, " 1200000")]))

    def test_one_word_in_two_forms(self):
        self.assertTrue(scene_map.same_word("stawki", "stawek"))
        self.assertTrue(scene_map.same_word("przypominania", "przypomnienia"))
        self.assertFalse(scene_map.same_word("przypominania", "przynajmniej"))
