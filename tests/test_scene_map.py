"""scene_map.py: drawing held to the words it draws (short loop 2026-12-04)."""
import sys
import unittest
from pathlib import Path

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
        names_s = lambda sp: [b for b in scene_map.problems(beats(b1_w=[35, 36]), sp, PLAN, TIMES)[0] if "piece 's'" in b]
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


def test_ui_cue_is_an_instruction_not_a_story():  # pg-review r2 2026-12-06: a comment someone left asks no screen
    for said in ("napisz w komentarzu co myślisz", "zostawcie komentarz pod filmem", "kliknij dzwonek", "zasubskrybuj kanał"):
        assert scene_map.UI_CUES.search(said), said
    for said in ("ktoś zostawił komentarz pod filmem", "piszą w komentarzach pod tym filmem", "napisałem komentarz pod postem",
                 "kliknięcie nic nie dało"):
        assert not scene_map.UI_CUES.search(said), said
