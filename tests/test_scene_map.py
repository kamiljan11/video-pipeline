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
