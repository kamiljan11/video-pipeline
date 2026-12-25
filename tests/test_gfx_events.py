"""gfx_events.py + build_edl.py: what happens inside a card lands on its EDL overlay in film seconds (research ledger L16b
read_along, L17 canvas_zoom "zooms", S11 list "items", S14 camera / in-panel "moves"); a plan gfx entry can hold the cues to
their spoken words.

  python3 -m unittest tests.test_gfx_events
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import gfx_events  # after the path insert: the scripts are not a package

SCENE = {"id": "s1", "type": "scene", "dur": 8, "els": [
    {"k": "term", "id": "t", "x": 0, "y": 0, "cmd": "ls", "out": ["a", "b"], "at": 0.5, "read_along": [[2.0, 0], [3.0, 1]]},
    {"k": "chip", "id": "i1", "x": 0, "y": 600, "text": "1. plan", "item": 1, "at": 1.0},
    {"k": "chip", "id": "i2", "x": 0, "y": 700, "text": "2. kod", "item": 2, "at": 4.0, "gone": 7.5},
    {"k": "cursor", "from": [0, 0], "to": [100, 100], "at": 5.0, "click_at": 6.0}],
    "cam": [{"t": 0, "on": "t"}, {"t": 0.5, "on": "t"}, {"t": 5.0, "on": "*"}],
    "canvas_zoom": [{"t": 2.5, "on": "t"}]}


class SceneTimesTest(unittest.TestCase):
    def test_every_inner_event_in_card_seconds(self):
        t = gfx_events.scene_times(SCENE)
        self.assertEqual(t["zooms"], [2.5])
        self.assertEqual(t["read_along"], [2.0, 3.0])
        self.assertEqual(t["items"], [[1.0, 8.0], [4.0, 7.5]])
        # camera: the same framing twice is no move; the move to "*" starts 0.9 s before its stop; cursor sets off 0.7 s
        # before its click; the terminal types from at + 0.5; zoom and read-along steps
        self.assertEqual(t["moves"], [1.0, 2.0, 2.5, 3.0, 4.1, 5.3])

    def test_a_drawing_that_acts_is_not_a_still_panel(self):  # NOTES_LOG 129: cursors were added to pass short.panel_moves
        els = [{"k": "prop", "id": "p", "at": 1.5, "acts": [{"do": "enter", "from": "left", "at": 1.5}, {"do": "hop", "at": 4.0}], "strike_at": 6.0},
               {"k": "chat", "id": "c", "msgs": [{"who": "me", "t": "x", "at": 2.5}]}, {"k": "bars", "id": "b", "items": [{"label": "a", "v": 1, "at": 3.2}]},
               {"k": "cursor", "id": "k", "at": 5.0, "click_at": 5.6}, {"k": "head", "id": "h", "title": "t", "at": 0}]
        t = gfx_events.scene_times({"type": "scene", "dur": 8, "els": els})
        self.assertEqual(t["acts"], [1.5, 2.5, 3.2, 4.0, 6.0])  # entrance, message, bar, act, strike; no cursor, nothing at 0
        self.assertEqual(gfx_events.overlay_fields({"type": "scene", "dur": 8, "els": els}, 10.0)["acts"], [11.5, 12.5, 13.2, 14.0, 16.0])

    def test_a_table_flow_form_or_switch_that_changes_on_its_word_acts(self):  # 2026-12-18: "still 4.1 s" on a ticked table
        els = [{"k": "table", "id": "t", "at": 0, "cols": ["a"], "rows": [["x"], ["y"]], "state": [[1.0, 0, "ok"], [2.0, 1, "off"]],
                "set_cell": [[2.5, 0, 0, "z"]]},
               {"k": "flow", "id": "f", "at": 0, "steps": [{"text": "a", "at": 0}, {"text": "b", "at": 3.0}], "lit": [[3.5, 0], [4.0, 1]]},
               {"k": "form", "id": "m", "at": 0, "title": "x", "fields": [{"label": "a", "value": "b", "set": [[4.5, "c"]]}]},
               {"k": "toggle", "id": "s", "at": 0, "text": "x", "on_at": 5.0, "back_at": 6.0}]
        self.assertEqual(gfx_events.drawn_acts(els), [1.0, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 6.0])

    def test_film_seconds_on_the_overlay_only_what_is_there(self):
        f = gfx_events.overlay_fields(SCENE, 10.0)
        self.assertEqual(f["zooms"], [12.5])
        self.assertEqual(f["items"], [[11.0, 18.0], [14.0, 17.5]])
        self.assertEqual(f["moves"][0], 11.0)
        plain = {"id": "k", "type": "kw", "dur": 2, "text": "x"}
        self.assertEqual(gfx_events.overlay_fields(plain, 3.0), {})
        still = {"id": "s", "type": "scene", "dur": 4, "els": [{"k": "chip", "x": 0, "y": 0}]}  # default camera: nothing moves
        self.assertEqual(gfx_events.overlay_fields(still, 3.0), {})

    def test_a_web_card_lists_its_read_along_marks(self):
        f = gfx_events.overlay_fields({"id": "w", "type": "web", "dur": 9, "read_along": [4, 5.5]}, 2.0)
        self.assertEqual(f, {"read_along": [6.0, 7.5], "moves": [6.0, 7.5]})

    def test_junk_in_a_spec_is_skipped_not_raised(self):  # render.mjs refuses a bad spec by name; here nothing breaks
        bad = {"id": "b", "type": "scene", "dur": 5, "els": [None, {"k": "term", "read_along": "x", "item": True}],
               "cam": [{"t": "0"}, 3], "canvas_zoom": [{"t": None}]}
        self.assertEqual(gfx_events.overlay_fields(bad, 0.0), {})


class CueTest(unittest.TestCase):
    WORDS = (11.0, 12.0, 13.0, 14.05, 15.2)  # film seconds of words 0..4; the card comes in at 10.0

    def problems(self, g, sp=SCENE, at=10.0):
        return gfx_events.cue_problems(g, sp, at, lambda w: self.WORDS[w], len(self.WORDS))

    def test_cues_on_their_words_pass(self):
        self.assertEqual(self.problems({"read_along": [1, 2]}), [])  # card 2.0 / 3.0 = the words
        self.assertEqual(self.problems({"items": [0, 3]}), [])  # item 2 at 4.0, its numeral at 4.05: a hair early is fine
        self.assertEqual(self.problems({}), [])

    def test_an_item_late_or_early_against_its_numeral_is_named_with_the_card_time(self):
        p = self.problems({"items": [3, 4]})  # items at card 1.0 / 4.0, numerals at card 4.05 / 5.2
        self.assertEqual(len(p), 1)
        self.assertIn("items off its words", p[0])
        self.assertIn("[4.05, 5.2]", p[0])
        late = {**SCENE, "els": [{**SCENE["els"][1], "at": 4.4}, {**SCENE["els"][2], "at": 5.3}]}
        p = self.problems({"items": [3, 4]}, late)  # 0.35 s after its numeral: over 0.3 (S11); the second, 0.1 s, is fine
        self.assertIn("card has [4.4]", p[0])

    def test_the_window_ends_are_allowed(self):  # -0.15 s (a hair early, like gfx_lead) and +0.3 s (S11) pass, more does not
        sp = {**SCENE, "els": [{**SCENE["els"][1], "at": 1.0}, {**SCENE["els"][2], "at": 4.05}]}  # = card times of words 0 and 3 at 10.0
        for at, ok in ((10.3, True), (9.85, True), (10.32, False), (9.83, False)):
            with self.subTest(at=at):
                self.assertEqual(self.problems({"items": [0, 3]}, sp, at) == [], ok)

    def test_a_wrong_count_or_word_index_is_named(self):
        self.assertIn("names 1 words, the card has 2", self.problems({"read_along": [0]})[0])
        self.assertIn("word indexes", self.problems({"items": [0, 9]})[0])
        self.assertIn("word indexes", self.problems({"items": "x"})[0])


class BuildEdlTest(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="gfx-events-"))
        self.addCleanup(shutil.rmtree, self.d, True)
        words = [(1.0, 1.5, " a"), (1.6, 2.9, " b"), (3.0, 3.5, " c"), (4.05, 4.5, " d")]
        (self.d / "rec.cw.json").write_text(json.dumps({"transcription": [
            {"offsets": {"from": round(a * 1000), "to": round(b * 1000)}, "text": t} for a, b, t in words]}))
        (self.d / "rec.sil").write_text("silence_start: 0\nsilence_end: 1.0\nsilence_start: 4.6\nsilence_end: 6\n")

    def build(self, spec: dict, gfx: dict, keeps: list | None = None):
        (self.d / "specs.json").write_text(json.dumps([spec]))
        plan = {"words": "rec.cw.json", "sil": "rec.sil", "src": "rec.mp4", "keeps": keeps or [[0, 3]], "edl_out": "edl.json",
                "gfx": [{"id": spec["id"], "word": 0, **gfx}], "gfx_specs": "specs.json", "gfx_dir": str(self.d)}
        (self.d / "plan.json").write_text(json.dumps(plan))
        return subprocess.run([sys.executable, str(ROOT / "build_edl.py"), "plan.json"], cwd=self.d, capture_output=True, text=True, check=False)

    def overlay(self, spec: dict, gfx: dict | None = None) -> dict:
        r = self.build(spec, gfx or {})
        self.assertEqual(r.returncode, 0, r.stderr)
        (o,) = json.loads((self.d / "edl.json").read_text())["overlays"]
        return o

    def test_a_card_without_the_keys_gets_no_new_field(self):
        o = self.overlay({"id": "k", "type": "kw", "dur": 1.5, "text": "x"})
        self.assertEqual(set(o) - {"file", "at", "dur", "id", "pip"}, set())

    def test_scene_events_are_film_times_from_the_card_start(self):
        o = self.overlay(SCENE)
        at = o["at"]  # word 0 at 1.0 s of the source, the keep starts 0.1 s before it
        self.assertEqual(o["zooms"], [round(at + 2.5, 3)])
        self.assertEqual(o["read_along"], [round(at + 2.0, 3), round(at + 3.0, 3)])
        self.assertEqual(o["items"][0], [round(at + 1.0, 3), round(at + 8.0, 3)])
        self.assertIn(round(at + 4.1, 3), o["moves"])

    def test_a_cut_made_under_a_scene_stops_the_build_until_the_scene_is_timed_again(self):
        self.assertEqual(self.build(SCENE, {}).returncode, 0)
        self.assertEqual(self.build(SCENE, {}).returncode, 0)  # the same cut again
        r = self.build(SCENE, {}, keeps=[[0, 0], [2, 3]])  # word b (1.3 s) cut out under the card
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("cards timed for another cut: s1: from card second", r.stderr); self.assertIn("further on", r.stderr)
        self.assertNotEqual(self.build(SCENE, {}, keeps=[[0, 0], [2, 3]]).returncode, 0)  # still stale: nothing was recorded over it
        retimed = {**SCENE, "els": [{**e, "at": e["at"] - 0.2} if e.get("k") == "cursor" else e for e in SCENE["els"]]}
        self.assertEqual(self.build(retimed, {}, keeps=[[0, 0], [2, 3]]).returncode, 0)  # the spec was touched: timed for this cut

    def test_the_plan_holds_read_along_to_its_words(self):
        # words 1 and 2 start at 1.6 and 3.0 s of the source = card 0.6 / 2.0 s (the card comes in on word 0)
        sp = {**SCENE, "els": [{**SCENE["els"][0], "read_along": [[0.6, 0], [2.05, 1]]}], "canvas_zoom": [{"t": 2.5, "on": "t"}]}
        self.overlay(sp, {"read_along": [1, 2]})
        r = self.build({**sp, "els": [{**SCENE["els"][0], "read_along": [[0.6, 0], [2.6, 1]]}]}, {"read_along": [1, 2]})
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("read_along off its words", r.stderr)
        self.assertIn("[2.0]", r.stderr)


class OverlapTest(unittest.TestCase):
    """one card at a time (2026-11-15 long: s_faktura ran 4.58 s under c_blizny after a retake cut)"""
    def problems(self, ok=None):
        ovs = [{"id": "s_faktura", "at": 390.98, "dur": 25.27}, {"id": "c_blizny", "at": 411.67, "dur": 7.6},
               {"id": "st", "at": 395.0, "dur": 5.0}, {"id": "next", "at": 419.0, "dur": 4.0}]
        return gfx_events.overlap_problems(ovs, lambda o: o["id"] != "st", ok)

    def test_the_scene_under_the_count_card_is_named(self):
        bad = self.problems()
        self.assertEqual(len(bad), 1)  # the sticker is not counted, a 0.27 s cross-fade into "next" passes
        self.assertIn("s_faktura", bad[0]); self.assertIn("c_blizny", bad[0]); self.assertIn("4.58 s", bad[0])

    def test_a_named_pair_passes_only_with_a_reason(self):
        self.assertEqual(self.problems({"c_blizny+s_faktura": "the count lands on the scene on purpose"}), [])
        self.assertEqual(len(self.problems({"s_faktura+c_blizny": "ok"})), 1)

    def test_a_waiver_for_no_pair_is_a_problem(self):
        bad = self.problems({"s_faktura+c_blizny": "the count lands on the scene on purpose", "a+b": "nothing overlaps here at all"})
        self.assertEqual(bad, ["overlap_ok 'a+b': no two cards with these ids overlap"])


class CardTimedForTheCutTest(unittest.TestCase):
    """2026-11-15 long: the retake under s_faktura was cut, its pieces stayed 4.6 s late"""
    SEGS = ({"in": 100.0, "out": 110.0}, {"in": 110.3, "out": 130.0})

    def test_the_source_under_a_card_follows_the_segments(self):
        self.assertEqual(gfx_events.source_under(list(self.SEGS), 9.0, 2.0), [109.0, 109.5, 110.3, 110.8, 111.3])  # 0.3 s cut out at card second 1

    def test_a_card_that_starts_just_before_a_cut_is_not_stale(self):  # s_narada 2026-11-15: lead -0.12 s over a 29 s cut
        then = gfx_events.source_under([{"in": 0.0, "out": 10.0}, {"in": 40.0, "out": 60.0}], 9.88, 6.0)
        now = gfx_events.source_under([{"in": 0.0, "out": 18.0}, {"in": 40.0, "out": 60.0}], 17.88, 6.0)
        self.assertIsNone(gfx_events.stale(then, now))

    def test_a_retake_cut_out_under_the_card_is_found_with_its_place_and_length(self):
        then = gfx_events.source_under(list(self.SEGS), 2.0, 20.0)
        cut = [{"in": 100.0, "out": 106.0}, {"in": 110.6, "out": 130.0}]  # 4.6 s taken out at film second 6
        self.assertEqual(gfx_events.stale(then, gfx_events.source_under(cut, 2.0, 20.0)), (4.0, 4.6))
        self.assertEqual(gfx_events.stale(gfx_events.source_under(cut, 2.0, 20.0), then), (4.0, -4.6))

    def test_a_cut_edge_moved_under_the_last_sample_is_not_stale(self):
        # short01 koszt AI (2026-12-14): edge_fix moved the keep's end 465.80 -> 465.85 s, the card's last sample fell before the cut
        then = [462.3, 462.8, 463.3, 463.8, 464.3, 464.8, 465.3, 472.81]
        self.assertIsNone(gfx_events.stale(then, [*then[:-1], 465.8]))
        self.assertEqual(gfx_events.stale([*then, 473.31], [*then[:-1], 465.8, 466.3]), (3.5, -7.01))  # two in a row: the cut is gone

    def test_the_same_cut_or_a_trimmed_edge_is_not_stale(self):
        then = gfx_events.source_under(list(self.SEGS), 2.0, 20.0)
        edge = [{"in": 100.0, "out": 110.01}, {"in": 110.3, "out": 130.0}]  # a cut edge moved by 10 ms: one sample lands 0.3 s off
        self.assertIsNone(gfx_events.stale(then, then)); self.assertIsNone(gfx_events.stale(then, gfx_events.source_under(edge, 2.0, 20.0)))
        self.assertIsNone(gfx_events.stale(then, then[:10]))  # a shorter card is compared over what both have


    def test_a_typed_text_a_tick_turned_x_and_a_growing_word_move_the_panel(self):  # D1 from zero 2026-12-05
        els = [{"k": "code", "id": "c", "at": 0.0, "lines": ["a" * 13, "b" * 26], "cps": 13, "type_at": 1.0, "mark": [[4.5, 1, "b"]]},
               {"k": "check", "id": "t", "on": "c", "at": 0.5, "x_at": 2.5}, {"k": "big", "id": "w", "t": "x", "at": 0.2, "verb": "grow", "verb_at": 6.0}]
        self.assertEqual(gfx_events.drawn_acts(els), [0.2, 0.5, 1.0, 2.1, 2.5, 4.5, 6.0])  # line 2 starts after 13 / 13 s + 0.1
        untyped = [{**els[0], "type": False}]
        self.assertEqual(gfx_events.drawn_acts(untyped), [4.5])  # lines that are simply there do not type

    def test_a_phone_swiping_to_its_next_real_screen_moves_the_panel(self):
        # 2026-12-14: a phone with three real captures of an app, swiped on two words; short.panel_moves named the card "still
        # 4.4 s" because a swipe was no move
        phone = {"k": "phone", "id": "p", "at": 0.0, "shots": ["file:///a.png", "file:///b.png", "file:///c.png"], "show": [[1.94, 1], [3.92, 2]]}
        self.assertEqual(gfx_events.drawn_acts([phone]), [1.94, 3.92])
        self.assertEqual(gfx_events.drawn_acts([{**phone, "show": []}]), [])  # one screen that stays is a still panel

    def test_fan_flips_and_quiz_answers_are_acts(self):  # 2026-12-18: "still 6.1 s" while four cards turned on their words
        fan = {"k": "fan", "at": 0.0, "flip": True, "cards": [{"text": "a", "flip_at": 0.95}, {"text": "b", "at": 0.4, "flip_at": 1.43}]}
        quiz = {"k": "quiz", "at": 0.0, "opts": ["x", "y"], "pick": [[2.1, 0]], "reveal": {"at": 3.3, "right": 0}}
        self.assertEqual(gfx_events.drawn_acts([fan, quiz]), [0.4, 0.95, 1.43, 2.1, 3.3])
        self.assertEqual(gfx_events.drawn_acts([{"k": "grid", "id": "g", "at": 0.0, "show": [[1.0, 5]]}]), [])  # only a phone's "show" swipes


if __name__ == "__main__":
    unittest.main()
