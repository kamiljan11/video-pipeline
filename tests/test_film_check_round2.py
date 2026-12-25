"""film_check metrics for the round 2 long research (creator-study/round2/PLAN2.md L2-L24): each must pass a film that
follows the rule and name what a film that breaks it misses."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import film_check

STORY = {"parts": [{"id": "intro", "title": "Wstęp", "start_word": 0, "chap": False}, {"id": "p1", "title": "Szlaban", "start_word": 60},
                   {"id": "p2", "title": "Blizna", "start_word": 250}, {"id": "p3", "title": "Dowód", "start_word": 420}]}


class LongResearchTest(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="fc-r2-"))
        self.addCleanup(shutil.rmtree, self.d, True)

    def film(self, ovs, specs, said=None, story=None, length=600.0, **plan):
        """a long of `length` s with no cuts (source time = film time); said = {second: word}, else one word a second"""
        said = said or {}
        ws = [{"offsets": {"from": i * 1000, "to": i * 1000 + 400}, "text": f" {said.get(i, 'słowo')}"} for i in range(int(length))]
        (self.d / "w.json").write_text(json.dumps({"transcription": ws}))
        (self.d / "specs.json").write_text(json.dumps(specs))
        (self.d / "edl_long.json").write_text(json.dumps({"segments": [{"in": 0.0, "out": length, "zoom": 1.0}], "overlays": ovs, **plan.pop("edl", {})}))
        (self.d / "plan_long.json").write_text(json.dumps({"words": "w.json", "gfx_specs": "specs.json", **plan}))
        if story: (self.d / "story.json").write_text(json.dumps(story))
        return film_check.Film(self.d, "long")

    def test_a_source_window_is_a_real_screen_of_the_page(self):  # long koszt-ai 2026-12-14 (ADR-0051)
        (self.d / "bible.json").write_text(json.dumps({"screens": [{"say": "metr", "what": "metr.org"}]}))
        win = {"id": "metr", "url": "https://metr.org/x", "label": "METR", "at": 100.0, "dur": 20.0,
               "marks": [{"text": "19% longer", "t": 3.0}], "file": "/w/sources/metr.webm"}
        bare = self.film([], [], said={101: "metr"}, length=300.0)
        self.assertFalse(bare.named_screens()[0])  # named, nothing on screen
        f = self.film([], [], said={101: "metr"}, length=300.0, edl={"srcwin": [win], "head_track": True})
        self.assertTrue(f.named_screens()[0], f.named_screens()[1])
        self.assertEqual(f.typ({"id": "srcwin:metr"}), "web")
        self.assertTrue(f.web_marked()[0])  # its marks are what the viewer looks at
        self.assertEqual(f.meaning_reviewed(), (True, "no cards"))  # no text of ours to review, no still to accept

    def test_a_recorded_walk_through_his_tool_marks_by_its_highlight_steps(self):
        # the EDL entries of the film (source_window.place + own_screen.placed): no "url", no "marks", steps with "t"
        steps = [{"goto": "file:///k/index.html"}, {"click": "#sub-fee", "t": 1.28}, {"type": "500"},
                 {"highlight": {"selector": ".field:has(#saved-h) .hint", "style": "marker", "hold": 0.9}, "t": 6.623},
                 {"highlight": {"selector": "#verdict", "style": "box", "hold": 2.0}, "t": 12.928}]
        tool = {"id": "tool", "label": "Kalkulator", "at": 100.0, "dur": 14.168, "marks": [], "file": "/w/sources/tool.webm",
                "demo": {"allow": ["file:/k"], "address": "kalkulator", "steps": steps}}
        f = self.film([], [], length=300.0, edl={"srcwin": [tool], "head_track": True})
        self.assertEqual(f.specs["srcwin:tool"]["find"], ".field:has(#saved-h) .hint")
        self.assertTrue(f.web_marked()[0], f.web_marked()[1])
        # a walk that only clicks and hovers marks nothing to read: >= 6 s of it still fails, like a cited page with no mark
        bare = {**tool, "demo": {**tool["demo"], "steps": [steps[0], steps[1], {"hover": "#demo", "t": 3.0}]}}
        ok, why = self.film([], [], length=300.0, edl={"srcwin": [bare], "head_track": True}).web_marked()
        self.assertFalse(ok); self.assertIn("srcwin:tool", why)
        # a highlight that lands on no word (no "t") is not a mark on what is said
        loose = {**tool, "demo": {**tool["demo"], "steps": [steps[0], {"highlight": {"selector": "#verdict"}}]}}
        self.assertFalse(self.film([], [], length=300.0, edl={"srcwin": [loose], "head_track": True}).web_marked()[0])
        # a cited page is held as before: no marks, no pass
        page = {"id": "metr", "url": "https://metr.org/x", "label": "METR", "at": 100.0, "dur": 20.0, "marks": [], "file": "/w/m.webm"}
        self.assertFalse(self.film([], [], length=300.0, edl={"srcwin": [page], "head_track": True}).web_marked()[0])

    def test_a_youtube_page_that_scrolls_and_sends_changes_the_scene(self):
        yt = {"k": "yt", "id": "strona", "at": 0.0, "scroll_at": 2.1, "t": "Nagraj film", "type_at": 3.6, "send_at": 4.7,
              "msgs": [{"name": "viewer_1", "t": "Ja też", "at": 5.4}]}
        self.assertEqual(film_check.Film.scene_events({"els": [yt]}), [0.0, 2.1, 3.6, 4.7, 5.4])
        f = self.film([{"id": "s", "at": 0, "dur": 7.0}], [{"id": "s", "type": "scene", "dur": 7.0, "els": [yt]}])
        self.assertTrue(f.scene_beat()[0], f.scene_beat()[1])
        still = {**yt, "scroll_at": 4.9, "type_at": 6.4, "send_at": 6.6, "msgs": []}  # the page stands 4.9 s before it scrolls
        f = self.film([{"id": "s", "at": 0, "dur": 9.0}], [{"id": "s", "type": "scene", "dur": 9.0, "els": [still]}])
        self.assertFalse(f.scene_beat()[0])

    def test_layout_rhythm_is_held_to_the_refs_before_the_render(self):  # D2/D5 2026-12-05: one 47 s tile shot
        specs = [{"id": f"s{i}", "type": "scene", "layout": "split_full"} for i in range(5)] + [{"id": "e", "type": "end"}]
        butt = [{"id": f"s{i}", "at": i * 9.0, "dur": 9.0} for i in range(5)] + [{"id": "e", "at": 50.0, "dur": 2.0}]
        ok, detail = self.film(butt, specs, length=50.0).layout_rhythm()
        self.assertFalse(ok)
        self.assertIn("split shot median 45.0 s", detail); self.assertIn("ends on graphic", detail); self.assertIn("format changes/min", detail)
        beats = [{"id": f"s{i}", "at": i * 10.0, "dur": 8.0} for i in range(5)] + [{"id": "e", "at": 50.0, "dur": 2.0}]
        f = self.film(beats, specs, length=50.0, style_ok={"end_state": "Kamil 2026-12-04: the end card full screen"})
        self.assertEqual([x for x, _ in f.layout_runs()], ["split", "face"] * 5 + ["graphic"])
        self.assertTrue(f.layout_rhythm()[0], f.layout_rhythm()[1])  # face beats between the cards, the end card waived
        self.assertFalse(self.film(beats, specs, length=50.0, style_ok={"end_state": "x"}).layout_rhythm()[0])  # no reason

    def test_layout_share_of_time_is_held_to_the_refs_before_the_render(self):  # 0.838 of the film was the face tile
        specs = [{"id": f"s{i}", "type": "scene", "layout": "split_full"} for i in range(4)] + [{"id": "e", "type": "end"}]
        ok_end = {"end_state": "Kamil 2026-12-04: the end card full screen"}
        tight = [{"id": f"s{i}", "at": i * 9.0, "dur": 8.6} for i in range(4)] + [{"id": "e", "at": 36.0, "dur": 2.0}]
        ok, detail = self.film(tight, specs, length=36.0, style_ok=ok_end).layout_rhythm()
        self.assertFalse(ok)
        self.assertIn("split share of time", detail)
        loose = [{"id": f"s{i}", "at": i * 9.0, "dur": 6.5} for i in range(4)] + [{"id": "e", "at": 36.0, "dur": 2.0}]
        ok, detail = self.film(loose, specs, length=36.0, style_ok=ok_end).layout_rhythm()
        self.assertNotIn("share of time", detail)

    def test_effects_spent_in_the_first_minutes_are_named(self):  # Kamil 2026-11-10: "potem juz o nich zapominasz"
        specs = [{"id": "s", "type": "scene"}, {"id": "k", "type": "kw"}, {"id": "b", "type": "lower", "behind": {}}, {"id": "w", "type": "web"}]
        card = lambda i, at: {"id": i, "at": float(at), "dur": 3.0}
        even = [card("s", t) for t in (20, 150, 250, 400, 550)] + [card("k", 30), card("k", 500)] + [card("b", 100), card("b", 300), card("b", 520)]
        self.assertEqual(self.film(even + [card("w", t) for t in (10, 20, 30, 40)], specs).effect_spread(), (True, ""))  # web shots follow the talk
        early = [card("s", t) for t in (20, 60, 100, 150)] + [card("k", 30), card("k", 90)] + [card("b", 100), card("b", 300), card("b", 520)]
        ok, detail = self.film(early, specs).effect_spread()
        self.assertFalse(ok)
        self.assertIn("scene (4x) missing in the middle, last third", detail)
        self.assertIn("kw (2x) missing in the middle, last third", detail)  # two uses: wanted in two thirds
        self.assertNotIn("behind", detail)

    def test_one_use_and_a_short_film_are_not_judged_for_spread(self):
        specs = [{"id": "s", "type": "scene"}]
        self.assertEqual(self.film([{"id": "s", "at": 5.0, "dur": 3.0}], specs).effect_spread(), (True, ""))
        self.assertEqual(self.film([{"id": "s", "at": float(t), "dur": 3.0} for t in (1, 5, 9, 13)], specs, length=120).effect_spread(), (True, ""))

    def test_l2_pace_names_a_slow_block_and_an_empty_pause(self):
        f = self.film([], [], length=600)
        ok, _ = f.pace_flat()
        self.assertTrue(ok)
        ws = [i for i in range(600) if not (300 <= i < 600 and i % 2)]  # the second block at half the pace
        (self.d / "w.json").write_text(json.dumps({"transcription": [{"offsets": {"from": i * 1000, "to": i * 1000 + 400}, "text": " a"} for i in ws]}))
        f = film_check.Film(self.d, "long")
        ok, detail = f.pace_flat()
        self.assertFalse(ok); self.assertIn("block 5-10 min", detail); self.assertIn("pause 1.6 s", detail)  # 0.4 s words: end to start

    def test_l2_a_long_word_is_not_a_pause(self):  # "halucynowania" (1.4 s) + 0.4 s air: start to start 1.8 s, the pause 0.4 s
        ws = [{"offsets": {"from": int(t * 1000), "to": int(e * 1000)}, "text": w} for t, e, w in
              [(0.0, 0.3, " a"), (0.5, 1.9, " halucynowania"), (2.3, 2.6, " b"), (5.0, 5.3, " c")]]
        ws += [{"offsets": {"from": 5500 + 500 * k, "to": 5800 + 500 * k}, "text": " x"} for k in range(25)]  # >= 20 words
        f = self.film([], [], length=20)
        (self.d / "w.json").write_text(json.dumps({"transcription": ws}))
        f = film_check.Film(self.d, "long")
        bad = [b for b in f.pace_flat(block_s=600)[1].split("; ") if b.startswith("pause")]
        self.assertEqual(bad, ["pause 2.4 s at 3 s with nothing on screen"])

    def test_l2_pieces_out_of_source_order_give_no_false_pause(self):  # motion-designer 2026-11-09: "38.8 s pause at 44 s"
        """source words 5 and 6 are 1 s apart in the source but 21 s apart in the film (the piece after 5 is source 20-40);
        in FILM order every word follows the next within 1.1 s, so no pause"""
        ws = [{"offsets": {"from": i * 1000, "to": i * 1000 + 400}, "text": f" w{i}"} for i in range(40)]
        (self.d / "w.json").write_text(json.dumps({"transcription": ws}))
        segs = [{"in": 0.0, "out": 5.5, "zoom": 1.0}, {"in": 20.0, "out": 40.0, "zoom": 1.0}, {"in": 5.5, "out": 20.0, "zoom": 1.0}]
        (self.d / "edl_long.json").write_text(json.dumps({"segments": segs, "overlays": []}))
        (self.d / "plan_long.json").write_text(json.dumps({"words": "w.json", "gfx_specs": "specs.json"}))
        (self.d / "specs.json").write_text("[]")
        f = film_check.Film(self.d, "long")
        spans = f.film_word_spans()
        self.assertEqual(spans, sorted(spans))
        bad = [b for b in f.pace_flat(block_s=600)[1].split("; ") if b.startswith("pause")]
        self.assertEqual(bad, [])

    def test_l3_roadmap_said_and_listed(self):
        ovs = [{"id": "map", "at": 20, "dur": 6}]
        specs = [{"id": "map", "type": "list", "text": "Plan", "items": ["Szlaban", "Blizna", "Dowód"]}]
        self.assertTrue(self.film(ovs, specs, said={15: "trzy"}, story=STORY).roadmap_in_opening()[0])
        ok, detail = self.film(ovs, specs, said={15: "dwa"}, story=STORY).roadmap_in_opening()
        self.assertFalse(ok); self.assertIn("number 3 is not said", detail)

    def test_a_word_hiding_merged_takes_fails(self):  # Kamil 2026-12-05 short 1, NOTES_LOG 120: 3 takes merged into "samym" 2.18 s
        f = self.film([], [], length=40)
        w = json.loads((self.d / "w.json").read_text())
        w["transcription"][10] = {"offsets": {"from": 10000, "to": 12180}, "text": " samym,"}
        (self.d / "w.json").write_text(json.dumps(w))
        ok, detail = film_check.Film(self.d, "long").swallowed_words()
        self.assertFalse(ok); self.assertIn("word 10 'samym,' lasts 2.18 s", detail)
        w["transcription"][10] = {"offsets": {"from": 10000, "to": 11360}, "text": ' "gotowe"?'}  # a stressed word: 0.23 s a letter
        (self.d / "w.json").write_text(json.dumps(w))
        self.assertTrue(film_check.Film(self.d, "long").swallowed_words()[0])
        self.assertTrue(f.swallowed_words()[0])  # plain words
        self.assertFalse(self.film([], [], length=40, slow_ok="10").swallowed_words()[0])  # pg-review r3: not a list
        w["transcription"][10] = {"offsets": {"from": 10000, "to": 12180}, "text": " samym,"}
        (self.d / "w.json").write_text(json.dumps(w))
        def waived(entry):
            (self.d / "plan_long.json").write_text(json.dumps({"words": "w.json", "gfx_specs": "specs.json", "slow_ok": [entry]}))
            return film_check.Film(self.d, "long").swallowed_words()
        self.assertTrue(waived({"i": 10, "word": "samym", "why": "said slowly for the punchline"})[0])
        self.assertFalse(waived({"i": 10, "word": "samym", "why": "slow"})[0])  # no reason
        ok, detail = waived({"i": 11, "word": "samym", "why": "said slowly for the punchline"})  # data-2: shifted index
        self.assertFalse(ok); self.assertIn("is 'słowo' now", detail)
        self.assertIn("outside the transcript", waived({"i": 99, "word": "samym", "why": "said slowly for the punchline"})[1])
        (self.d / "plan_long.json").write_text(json.dumps({"gfx_specs": "specs.json"}))
        self.assertIn("nothing measured", film_check.Film(self.d, "long").swallowed_words()[1])  # no transcript: not a pass

    def test_a_retake_the_cut_kept_fails_and_a_named_repeat_passes(self):  # Kamil 2026-11-09: cut the worse take
        fill = {i: f"w{i}" for i in range(40)}  # every other second a different word (the default "słowo" repeats)
        take = ["to", "jest", "bardzo", "ważne", "zdanie"]
        said = {**fill, **dict(enumerate([*take, "no", *take]))}
        ok, detail = self.film([], [], said=said, length=40).retakes_left()
        self.assertFalse(ok); self.assertIn("'to jest bardzo ważne zdanie' at 0 s and 6 s", detail)  # the whole repeated run
        self.assertEqual(detail.count(" at "), 1)  # one retake = one line, not one per overlapping run
        far = {**fill, **dict(enumerate(take)), **{30 + i: w for i, w in enumerate(take)}}
        self.assertTrue(self.film([], [], said=far, length=40).retakes_left()[0])  # 30 s apart: a callback, not a retake
        named = self.film([], [], said=said, length=40, retakes_ok={"to jest bardzo ważne zdanie": "said twice on purpose for emphasis"})
        self.assertTrue(named.retakes_left()[0])
        part = self.film([], [], said=said, length=40, retakes_ok={"to jest bardzo ważne": "said twice on purpose for emphasis"})
        self.assertFalse(part.retakes_left()[0])  # review 2026-11-09: 4 of the 5 repeated words do not waive the whole retake
        ok, detail = self.film([], [], said=said, length=40, retakes_ok={"to jest bardzo ważne": "ok"}).retakes_left()
        self.assertFalse(ok); self.assertIn("the reason must say why", detail)
        for key in ("", "to", "jest bardzo"):  # review 2026-11-09: an empty or short key waived every run (substring match)
            ok, detail = self.film([], [], said=said, length=40, retakes_ok={key: "said twice on purpose for emphasis"}).retakes_left()
            self.assertFalse(ok, key); self.assertIn("name the 4+ words said twice", detail)
        kto = {**fill, **dict(enumerate(["kto", "jest", "bardzo", "ważne", "x", "kto", "jest", "bardzo", "ważne"]))}
        self.assertFalse(self.film([], [], said=kto, length=40, retakes_ok={"to jest bardzo ważne": "said twice on purpose for emphasis"}).retakes_left()[0])

    def test_a_scene_scene_check_rejects_fails_the_film(self):  # 2026-11-09: 8 of 18 shorts passed with scenes run_v4 rejects
        good = {"id": "sc", "type": "scene", "dur": 6, "els": [  # drawn from the first frame and filled (16:9 fill gates, 2026-12-06)
            {"k": "prop", "id": "p", "x": 140, "y": 260, "w": 900, "src": "ph:rocket", "at": 0, "acts": [{"do": "strike", "at": 2}]},  # strikes in place: a roll took the ground p2 stands on (orphan_label)
            {"k": "big", "id": "b", "x": 140, "y": 60, "t": "Wyjście", "at": 0, "set": [[3.5, "Wyjście: błąd"]]},
            {"k": "chip", "id": "c", "x": 1100, "y": 300, "text": "exit 2", "tone": "bad", "at": 0},
            {"k": "prop", "id": "p2", "x": 1100, "y": 586, "w": 560, "src": "ph:scales", "at": 0, "acts": [{"do": "strike", "at": 4.5}]}]}  # stands on the ground line (props.supported)
        bad = {**good, "canvas_zoom": [{"t": 1, "on": "c", "k": 5}]}  # k 1.05..1.6
        ok, detail = self.film([{"id": "sc", "at": 10, "dur": 6}], [good]).scenes_valid()
        self.assertTrue(ok, detail)
        ok, detail = self.film([{"id": "sc", "at": 10, "dur": 6}], [bad]).scenes_valid()
        self.assertFalse(ok); self.assertIn("canvas_zoom[0]", detail)
        self.assertTrue(self.film([], [bad]).scenes_valid()[0])  # a scene the film does not show is not its problem
        self.assertEqual(self.film([], []).scenes_valid(), (True, "no drawn scene"))

    def test_ref_lessons_first_word_reset_and_screen_types(self):  # phase A 2026-12-05: R1, R5, R38
        said = {0: "AI"}
        self.assertTrue(self.film([], [], said=said, length=20).first_word_s()[0])  # word at 0.0 s
        late = self.film([], [], said=said, length=20)
        late._fw = [(0.6, "AI")]
        self.assertFalse(late.first_word_s()[0])
        sc = {"id": "sc", "type": "scene", "els": [{"k": "chip", "id": "a", "at": 0.5}, {"k": "chip", "id": "b", "at": 4.2}]}
        self.assertTrue(self.film([{"id": "sc", "at": 0.3, "dur": 8}], [sc], length=20).attention_reset()[0])  # piece b at 4.5 s
        still = {**sc, "els": [{"k": "chip", "id": "a", "at": 0.5}]}
        ok, detail = self.film([{"id": "sc", "at": 0.3, "dur": 8}], [still], length=20).attention_reset()
        self.assertFalse(ok); self.assertIn("between 4.0 and 5.0", detail)
        chat = {**sc, "els": [{"k": "chat", "id": "a", "at": 0.5, "msgs": [{"who": "me", "t": "x", "at": 4.1}]}]}  # NOTES_LOG 129:
        self.assertTrue(self.film([{"id": "sc", "at": 0.3, "dur": 8}], [chat], length=20).attention_reset()[0])  # a message lands too
        kinds = ["fan", "flow", "code", "form", "prop"]
        specs = [{"id": f"s{i}", "type": "scene", "els": [{"k": k}]} for i, k in enumerate(kinds)]
        ovs = [{"id": f"s{i}", "at": 10 * i, "dur": 8} for i in range(5)]
        self.assertTrue(self.film(ovs, specs, length=60).screen_types()[0])
        same = [{"id": f"s{i}", "type": "scene", "els": [{"k": "flow" if i < 3 else k}]} for i, k in enumerate(kinds)]
        ok, detail = self.film(ovs, same, length=60).screen_types()
        self.assertFalse(ok); self.assertIn("scene:flow 60%", detail)
        # Kamil 2026-12-13 (NOTES_LOG 184): full sound, every act of a drawing sounds by its nature, no silent scene
        self.assertFalse(self.film([], [], length=20, sfx_density="sparse").sfx_nature()[0])
        self.assertTrue(self.film([], [], length=20).sfx_nature()[0])
        can = {"part": "c", "acts": {"bang": ["a", "b", 0.2], "c1": ["a", "b", 0.4]}}
        hit = {"id": "sc", "type": "scene", "els": [{"k": "prop", "id": "g", "at": 0.0, "can": can, "acts": [{"do": "bang", "at": 1.0}]}]}
        self.assertTrue(self.film([{"id": "sc", "at": 0.3, "dur": 5}], [hit], length=20).sfx_nature()[0])  # "bang" = impact by its verb
        coin = {**hit, "els": [{**hit["els"][0], "acts": [{"do": "c1", "at": 1.0}]}]}
        ok, detail = self.film([{"id": "sc", "at": 0.3, "dur": 5}], [coin], length=20).sfx_nature()
        self.assertFalse(ok); self.assertIn("sc/g.c1", detail)  # no verb names "c1": the can needs its "sfx" map
        mapped = {**coin, "els": [{**coin["els"][0], "can": {**can, "sfx": {"c1": "ding"}}}]}
        self.assertTrue(self.film([{"id": "sc", "at": 0.3, "dur": 5}], [mapped], length=20).sfx_nature()[0])
        mute = {"id": "sc", "type": "scene", "sfx_auto": False, "els": [{"k": "chip", "id": "a", "at": 0.5}]}
        ok, detail = self.film([{"id": "sc", "at": 0.3, "dur": 5}], [mute], length=20).sfx_nature()
        self.assertFalse(ok); self.assertIn("1 silent scene", detail)
        self.assertTrue(self.film([], [], length=20, music_moods=[[0, "calm"], [10, "calm"]]).one_bed()[0])
        self.assertFalse(self.film([], [], length=20, music_moods=[[0, "calm"], [10, "tense"]]).one_bed()[0])

    def test_a_new_film_needs_new_music_and_an_ace_bed_is_judged_by_its_caption(self):  # Kamil 2026-12-04, phase A
        from unittest import mock
        led = self.d / "ledger.json"
        led.write_text(json.dumps({"x::s": {"work": "/elsewhere", "film": "s", "name": "lofi", "key": 2, "at": "2026-12-05T08:00:00",
                                            "caption": "calm ambient pads"}}))
        ace = {"name": "ace", "caption": "Calm ambient pads"}
        with mock.patch.object(film_check, "LEDGER", led):
            self.assertFalse(self.film([], [], length=20, music_palette={"name": "lofi", "key": 2}).music_palette_new()[0])
            self.assertTrue(self.film([], [], length=20, music_palette={"name": "lofi", "key": 3}).music_palette_new()[0])
            self.assertFalse(self.film([], [], length=20, music_palette={"name": "lofi", "key": 3}, music_engine=ace).music_palette_new()[0])
            new = {**ace, "caption": "warm piano, slow"}
            self.assertTrue(self.film([], [], length=20, music_palette={"name": "lofi", "key": 2}, music_engine=new).music_palette_new()[0])

    def test_music_values_make_beds_refuses_fail_before_the_render(self):  # D7 2026-12-05: failed only at the beds step
        from unittest import mock
        ace = {"name": "ace", "caption": "calm ambient, soft kalimba notes", "bpm": 78, "key": "C major", "seed": 46}
        with mock.patch.object(film_check, "LEDGER", self.d / "none.json"):
            self.assertTrue(self.film([], [], length=20, music_palette={"name": "ambient", "key": 2}, music_engine=ace).music_palette_new()[0])
            ok, why = self.film([], [], length=20, music_palette={"name": "ambient", "key": 9}, music_engine=ace).music_palette_new()
            self.assertFalse(ok); self.assertIn("-6..6", why)
            ok, why = self.film([], [], length=20, music_palette={"name": "ambient", "key": 2}, music_engine={**ace, "key": "B flat major"}).music_palette_new()
            self.assertFalse(ok); self.assertIn("music_engine.key", why)

    def test_a_scene_with_a_file_prop_finds_it_in_the_work_dir(self):  # short "bramka" 2026-12-05: from a temp dir it was "missing"
        (self.d / "pp").mkdir()
        (self.d / "pp/box.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"><rect width="10" height="10"/></svg>')
        # a prop acts on its word, long too (2026-12-06); drawn from the first frame and filled, no hop (lazyMotion, 16:9 fill gates)
        sc = {"id": "sc", "type": "scene", "dur": 6, "els": [
            {"k": "prop", "id": "p", "x": 140, "y": 260, "w": 900, "src": "file:pp/box.svg", "at": 0, "acts": [{"do": "roll", "at": 2}]},
            {"k": "big", "id": "b", "x": 140, "y": 60, "t": "Pudełko", "at": 0, "set": [[3.5, "Pudełko: jest"]]},
            {"k": "prop", "id": "p2", "x": 1100, "y": 560, "w": 600, "src": "file:pp/box.svg", "at": 0, "acts": [{"do": "strike", "at": 4.5}]}]}  # on the ground line like p (props.supported)
        ok, detail = self.film([{"id": "sc", "at": 10, "dur": 6}], [sc]).scenes_valid()
        self.assertTrue(ok, detail)
        self.assertEqual(sorted(p.name for p in self.d.glob(".fc-scenes-*")), [])  # the spec file is gone after the check

    def test_a_scene_check_that_cannot_run_or_says_nothing_fails_with_a_reason(self):  # pg-review T3 2026-11-09
        from unittest import mock
        good = {"id": "sc", "type": "scene", "dur": 6, "els": [{"k": "chip", "id": "c", "x": 0, "y": 500, "text": "exit 2", "tone": "bad", "at": 2}]}
        f = self.film([{"id": "sc", "at": 10, "dur": 6}], [good])
        with mock.patch("film_check.subprocess.run", side_effect=OSError("node missing")):
            ok, detail = f.scenes_valid()
        self.assertFalse(ok); self.assertIn("did not run", detail)
        silent = mock.Mock(returncode=1, stdout="", stderr="")
        with mock.patch("film_check.subprocess.run", return_value=silent):
            ok, detail = f.scenes_valid()
        self.assertFalse(ok); self.assertIn("exit 1, no output", detail)

    def test_l3_the_announced_parts_are_the_road_when_marked(self):  # Kamil 2026-11-09: "trzy pomysły" in 13 chapters, no skip
        parts = [{"id": "intro", "title": "Wstęp", "start_word": 0, "chap": False}, {"id": "pr", "title": "Problem", "start_word": 30}] + \
                [{"id": f"p{i}", "title": t, "start_word": 60 + 60 * i, "roadmap": True} for i, t in enumerate(("Szlaban", "Blizna", "Dowód"))] + \
                [{"id": "x", "title": "Narzędzia", "start_word": 300}]
        ovs = [{"id": "map", "at": 20, "dur": 6}]
        specs = [{"id": "map", "type": "list", "text": "Trzy pomysły", "items": ["Szlaban", "Blizna", "Dowód"]}]
        self.assertTrue(self.film(ovs, specs, said={15: "trzy"}, story={"parts": parts}).roadmap_in_opening()[0])
        ok, detail = self.film(ovs, specs, said={15: "pięć"}, story={"parts": [{**p, "roadmap": False} for p in parts]}).roadmap_in_opening()
        self.assertFalse(ok); self.assertIn("no list card with 5 items", detail)  # unmarked: all 5 content parts count
        ok, detail = self.film(ovs, specs, said={15: "trzy"}, story={"parts": [{**parts[0], "roadmap": True}] + parts[1:]}).roadmap_in_opening()
        self.assertFalse(ok); self.assertIn("on a part without a chapter: Wstęp", detail)

    def test_l4_first_part_start(self):
        self.assertEqual(self.film([], [], story=STORY).first_part_at(), 60.0)

    def test_l5_platform_end(self):
        self.assertFalse(self.film([], [], end="platform").end_ok()[0])
        f = self.film([], [], said={590: "następny", 591: "film"}, end="platform", next_video="Szlaban dla agenta")
        self.assertTrue(f.end_ok()[0], f.end_ok())
        f = self.film([{"id": "e", "at": 592, "dur": 8}], [{"id": "e", "type": "end"}], said={590: "następny", 591: "film"},
                      end="platform", next_video="x")
        ok, detail = f.end_ok()
        self.assertFalse(ok); self.assertIn("full cards in the last 20 s: e", detail)
        self.assertTrue(self.film([{"id": "e", "at": 592, "dur": 8}], [{"id": "e", "type": "end"}]).end_ok()[0])  # default: end card

    def test_l6_one_mid_cta_with_a_url_before_the_next_chapter(self):
        cta = {"id": "o", "type": "cta", "text": "Szablon", "sub": "kamiljan.com/szablon"}
        self.assertTrue(self.film([{"id": "o", "at": 200, "dur": 20}], [cta]).mid_cta()[0])
        ok, detail = self.film([{"id": "o", "at": 200, "dur": 50}, {"id": "o2", "at": 300, "dur": 10}, {"id": "c", "at": 222, "dur": 3}],
                               [cta, {**cta, "id": "o2", "sub": "bez linku"}, {"id": "c", "type": "chap"}]).mid_cta()
        self.assertFalse(ok)
        for want in ("2 offer CTAs", "o 50 s > 45", "o2 has no URL"):
            self.assertIn(want, detail)
        ok, detail = self.film([], [], story={**STORY, "cta_after_part": 0}).mid_cta()
        self.assertFalse(ok); self.assertIn("cta_after_part 0: no CTA", detail)

    def test_l7_recap(self):
        self.assertFalse(self.film([], []).recap()[0])
        self.assertTrue(self.film([{"id": "r", "at": 560, "dur": 8}], [{"id": "r", "type": "list", "recap": True, "items": []}]).recap()[0])
        self.assertFalse(self.film([{"id": "r", "at": 560, "dur": 14}], [{"id": "r", "type": "list", "recap": True}]).recap()[0])
        self.assertTrue(self.film([], [], story={"parts": [*STORY["parts"], {"id": "r", "kind": "recap", "start_word": 540}]}).recap()[0])

    def test_l15_proof_early(self):
        self.assertTrue(self.film([{"id": "w", "at": 9, "dur": 6}], [{"id": "w", "type": "web"}]).proof_early()[0])
        self.assertFalse(self.film([{"id": "w", "at": 40, "dur": 6}], [{"id": "w", "type": "web"}]).proof_early()[0])

    def test_l16a_long_web_cards_are_marked(self):
        ok, detail = self.film([{"id": "w", "at": 9, "dur": 8}, {"id": "v", "at": 30, "dur": 8}],
                               [{"id": "w", "type": "web", "find": "92%"}, {"id": "v", "type": "web"}]).web_marked()
        self.assertFalse(ok); self.assertIn("v", detail); self.assertNotIn("w,", detail)

    def test_l18_end_bookend(self):
        specs = [{"id": "a", "type": "web", "src": "shot.png"}, {"id": "z", "type": "web", "src": "shot.png"}]
        self.assertTrue(self.film([{"id": "a", "at": 5, "dur": 5}, {"id": "z", "at": 580, "dur": 5}], specs).end_bookend()[0])
        self.assertFalse(self.film([{"id": "a", "at": 5, "dur": 5}], specs).end_bookend()[0])
        specs2 = [{"id": "a", "type": "kw"}, {"id": "z", "type": "kw", "bookend": "a"}]
        self.assertTrue(self.film([{"id": "a", "at": 5, "dur": 5}, {"id": "z", "at": 580, "dur": 5}], specs2).end_bookend()[0])

    def test_l23_action_word_gets_a_card(self):
        story = {"parts": [{"id": "p1", "start_word": 0, "action_word": 100}]}
        self.assertFalse(self.film([], [], story=story).action_words_shown()[0])
        self.assertTrue(self.film([{"id": "k", "at": 101, "dur": 3}], [{"id": "k", "type": "kw", "title": "/review"}], story=story).action_words_shown()[0])

    def test_l24_opening_pace_is_info(self):
        ok, detail = self.film([], []).opening_pace()
        self.assertTrue(ok); self.assertIn("30 words in the first 30 s", detail)


if __name__ == "__main__":
    unittest.main()


class OutResearchTest(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="fc-r2o-"))
        self.addCleanup(shutil.rmtree, self.d, True)
        (self.d / "out" / "youtube").mkdir(parents=True)

    def out(self, md, said=None, ovs=(), specs=(), **plan):
        said = said or {}
        ws = [{"offsets": {"from": i * 1000, "to": i * 1000 + 400}, "text": f" {said.get(i, 'słowo')}"} for i in range(300)]
        (self.d / "w.json").write_text(json.dumps({"transcription": ws}))
        (self.d / "specs.json").write_text(json.dumps(list(specs)))
        (self.d / "edl_long.json").write_text(json.dumps({"segments": [{"in": 0.0, "out": 300.0}], "overlays": list(ovs)}))
        (self.d / "plan_long.json").write_text(json.dumps({"words": "w.json", "gfx_specs": "specs.json", **plan}))
        (self.d / "out" / "youtube" / "long.md").write_text(md)
        return film_check.Out(self.d, self.d / "out")

    def test_l1_chapters_are_the_chap_cards(self):
        ovs, specs = [{"id": "c1", "at": 60, "dur": 3}], [{"id": "c1", "type": "chap", "text": "Szlaban zamiast tabliczki"}]
        ok = self.out("## Opis\nRozdziały:\n0:00 Wstęp\n1:01 Szlaban zamiast tabliczki\n", ovs=ovs, specs=specs).chapters_match()
        self.assertTrue(ok[0], ok)
        o = self.out("## Opis\nRozdziały:\n0:00 Wstęp\n1:30 Subskrybuj kanał teraz\n", ovs=ovs, specs=specs)
        ok, detail = o.chapters_match()
        self.assertFalse(ok); self.assertIn("at 90 s, its card at 60 s", detail); self.assertIn("is not the card text", detail)
        self.assertIn("call to action", o.warns[0][1])

    def test_l1_a_part_tag_card_without_text_is_its_part_title(self):  # v5 2026-11-09: compared with "None" before
        parts = ["Problem", "Szlaban zamiast tabliczki"]
        ovs, specs = [{"id": "c2", "at": 60, "dur": 3}], [{"id": "c2", "type": "chap", "chap_style": "part_tag", "parts": parts, "current": 2}]
        ok = self.out("## Opis\nRozdziały:\n0:00 Wstęp\n1:01 Szlaban zamiast tabliczki\n", ovs=ovs, specs=specs).chapters_match()
        self.assertTrue(ok[0], ok)
        self.assertEqual(film_check.chap_text({"parts": parts, "current": 0}), "")  # roadmap opening: no part yet
        self.assertEqual(film_check.chap_text({"text": "Własny", "parts": parts, "current": 1}), "Własny")

    def test_l19_said_in_the_description_needs_resources(self):
        said = {100: "link", 101: "w", 102: "opisie"}
        self.assertTrue(self.out("## Opis\nx\n").resources_given()[0])
        self.assertFalse(self.out("## Opis\nx\n", said=said).resources_given()[0])
        self.assertTrue(self.out("## Zasoby\nhttps://github.com/x/y\n", said=said).resources_given()[0])

    def test_l20_verified_claims_have_sources(self):
        ovs, specs = [{"id": "s92", "at": 10, "dur": 4}], [{"id": "s92", "type": "kw", "title": "92%"}]
        o = self.out("## Źródła\n- https://example.org/raport\n", ovs=ovs, specs=specs, verified_claims=["s92"])
        self.assertFalse(o.sources_listed()[0])
        o = self.out("## Źródła\n- 92%: https://example.org/raport\n", ovs=ovs, specs=specs, verified_claims=["s92"],
                     sources={"s92": "https://example.org/raport"})
        self.assertTrue(o.sources_listed()[0])


WORDS = ["92%", "zmian", "idzie", "bez", "przeglądu.", *["słowo"] * 30, "Dlatego", "te", "92%", "bolą."]


class ShortResearchTest(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="fc-r2s-"))
        self.addCleanup(shutil.rmtree, self.d, True)

    def short(self, sentence_words, ovs=(), specs=(), tail=0.0, **plan):
        """a 40 s short, one word a second: sentence_words = the words in order (with their . ? !)"""
        ws = [{"offsets": {"from": i * 1000, "to": i * 1000 + 400}, "text": f" {w}"} for i, w in enumerate(sentence_words)]
        n = len(sentence_words)
        (self.d / "w.json").write_text(json.dumps({"transcription": ws}))
        (self.d / "specs.json").write_text(json.dumps(list(specs)))
        (self.d / "edl_s1.json").write_text(json.dumps({"segments": [{"in": 0.0, "out": float(n)}], "overlays": list(ovs), "tail": tail}))
        (self.d / "plan_s1.json").write_text(json.dumps({"words": "w.json", "gfx_specs": "specs.json", "vertical": True, **plan}))
        return film_check.Film(self.d, "s1")

    def test_s4_hook_that_repeats_the_first_sentence(self):
        ok, detail = self.short(WORDS, hook_text="92% zmian bez przeglądu").hook_echo()
        self.assertFalse(ok); self.assertIn("first sentence", detail)
        self.assertTrue(self.short(WORDS, hook_text="Kto to sprawdza?").hook_echo()[0])

    def test_s5_end_hold_only_on_a_scene_or_maxim(self):
        n = len(WORDS)
        ok, _ = self.short(WORDS, [{"id": "m", "at": n - 3, "dur": 4.2}], [{"id": "m", "type": "maxim"}], tail=1.2, end_hold=1.2).ends_on_the_last_word(0.6)
        self.assertTrue(ok)
        ok, detail = self.short(WORDS, [{"id": "c", "at": n - 3, "dur": 4.2}], [{"id": "c", "type": "cta"}], tail=1.2, end_hold=1.2).ends_on_the_last_word(0.6)
        self.assertFalse(ok); self.assertIn("want scene/maxim", detail)
        self.assertFalse(self.short(WORDS, tail=1.2).ends_on_the_last_word(0.6)[0])  # no end_hold: the old 0.6 s rule

    def test_end_card_in_kamils_words_is_its_own_screen_after_the_words(self):  # Kamil 2026-12-13 S1 (NOTES_LOG 185)
        n, said = len(WORDS), "Kamil 2026-11-15: pominales ekran koncowy ogladnij pelny odcinek na yt"
        end = [{"id": "e", "type": "end", "canvas": "v"}]
        after = [{"id": "e", "at": n, "dur": 2.0}]
        self.assertTrue(self.short(WORDS, after, end, tail=2.0, end_card=said).ends_on_the_last_word(0.6)[0])  # published 02/03
        self.assertTrue(self.short(WORDS, [{"id": "e", "at": n - 0.2, "dur": 2.2}], end, tail=2.0, end_card=said).ends_on_the_last_word(0.6)[0])
        self.assertFalse(self.short(WORDS, after, end, tail=2.0).ends_on_the_last_word(0.6)[0])  # no words
        self.assertFalse(self.short(WORDS, after, end, tail=2.0, end_card="ok").ends_on_the_last_word(0.6)[0])
        for spec in ({"over_face": True}, {"look": "paper"}):  # the face under it (149) / the paper try (185)
            with self.subTest(spec=spec):
                ok, detail = self.short(WORDS, after, [{**end[0], **spec}], tail=2.0, end_card=said).ends_on_the_last_word(0.6)
                self.assertFalse(ok); self.assertIn("own screen False", detail)
        live = [{"id": "e", "at": n - 2.5, "dur": 2.5}]  # over the last live words, no tail
        self.assertFalse(self.short(WORDS, live, end, end_card=said).ends_on_the_last_word(0.6)[0])
        self.assertFalse(self.short(WORDS, after, end, tail=0.6, end_card=said).ends_on_the_last_word(0.6)[0])  # 0.6 s: unread
        self.assertFalse(self.short(WORDS, [{"id": "e", "at": n, "dur": 1.0}], end, tail=2.0, end_card=said).ends_on_the_last_word(0.6)[0])  # gone before the end
        self.assertFalse(self.short(WORDS, tail=2.0, end_card=said).ends_on_the_last_word(0.6)[0])  # no board

    def test_s6_the_end_comes_back_to_the_hook(self):
        self.assertTrue(self.short(WORDS).callback_end()[0])
        self.assertFalse(self.short([*WORDS[:-4], "Tak", "to", "wygląda", "zawsze."]).callback_end()[0])

    def test_short_standalone_read_by_a_stranger(self):
        """NOTES_LOG 55 (Kamil 2026-11-28, readiness K61/N55): no read, a thin read, a changed cut or an opener that leans
        back fail; the stranger's full read passes"""
        f = self.short(WORDS)
        ok, detail = f.standalone_reviewed()
        self.assertFalse(ok); self.assertIn("content_review.py", detail)  # the old case: short 3 rendered with no read
        h = film_check.spoken_hash(" ".join(WORDS))
        full = {"verdict": "ok", "hash": h, "hook": "who checks the changes", "thought": "most changes go unreviewed",
                "payoff": "a gate that checks before merge", "why": "clear without the long film",
                "reader": "fresh-context subagent, sheet only"}
        (self.d / "content_review_s1.json").write_text(json.dumps({film_check.STANDALONE_KEY: full}))
        self.assertIn("not in the log", self.short(WORDS).standalone_reviewed()[1])  # written by hand, not recorded
        k = film_check.read_key({film_check.STANDALONE_KEY: h})  # this short has no cards
        full = {**full, "read_key": k}
        (self.d / "content_review_s1.standalone.jsonl").write_text(json.dumps({"key": k, "verdict": "ok"}) + "\n")
        (self.d / "content_review_s1.json").write_text(json.dumps({film_check.STANDALONE_KEY: full}))
        self.assertTrue(self.short(WORDS).standalone_reviewed()[0])
        (self.d / "content_review_s1.json").write_text(json.dumps({film_check.STANDALONE_KEY: {**full, "payoff": "ok"}}))
        self.assertIn("without payoff", self.short(WORDS).standalone_reviewed()[1])
        (self.d / "content_review_s1.json").write_text(json.dumps({film_check.STANDALONE_KEY: full}))
        self.assertIn("changed", self.short([*WORDS[:-1], "inaczej."]).standalone_reviewed()[1])
        ok, detail = self.short(["Jak", "mówiłem,", *WORDS]).standalone_reviewed()
        self.assertFalse(ok); self.assertIn("leans back", detail)

    def test_the_first_read_of_a_cut_counts(self):  # asked again until "ok" (2026-12-19)
        import content_review
        self.short(WORDS)
        cut = {"verdict": "cut", "hook": "who checks the changes", "thought": "most changes go unreviewed",
               "payoff": "none, it stops", "why": "ends before its idea lands", "reader": "somebody who had not seen it"}
        (self.d / "a.json").write_text(json.dumps(cut))
        (self.d / "b.json").write_text(json.dumps({**cut, "verdict": "ok", "payoff": "a gate that checks before merge"}))
        self.assertEqual(content_review.main(["standalone", str(self.d), "s1", str(self.d / "a.json")]), 0)
        self.assertEqual(content_review.main(["standalone", str(self.d), "s1", str(self.d / "b.json")]), 1)  # refused
        rev = json.loads((self.d / "content_review_s1.json").read_text())[film_check.STANDALONE_KEY]
        self.assertEqual(rev["verdict"], "cut")
        log = (self.d / "content_review_s1.standalone.jsonl").read_text().splitlines()
        self.assertEqual(len(log), 1)
        self.assertIn("'cut'", self.short(WORDS).standalone_reviewed()[1])
        # an "ok" put in the json by hand does not beat the first read
        (self.d / "content_review_s1.json").write_text(json.dumps({film_check.STANDALONE_KEY: {**rev, "verdict": "ok"}}))
        self.assertIn("first read counts", self.short(WORDS).standalone_reviewed()[1])
        # a card edited after the read: the read no longer covers what the viewer sees
        (self.d / "content_review_s1.json").write_text(json.dumps({film_check.STANDALONE_KEY: rev}))
        f = self.short(WORDS, [{"id": "k", "at": 0.0, "dur": 2.0}], [{"id": "k", "type": "kw", "text": "nowa karta"}])
        self.assertIn("a card changed", f.standalone_reviewed()[1])

    def test_content_review_sheet_asks_the_stranger(self):
        """content_review.py writes the short's whole text and a todo "__standalone__" entry the gate reads"""
        import content_review
        self.short(WORDS)
        self.assertEqual(content_review.main([str(self.d), "s1"]), 0)
        rev = json.loads((self.d / "content_review_s1.json").read_text())
        self.assertEqual(rev[film_check.STANDALONE_KEY]["verdict"], "todo")
        self.assertEqual(rev[film_check.STANDALONE_KEY]["hash"], film_check.spoken_hash(" ".join(WORDS)))
        self.assertIn("92% zmian idzie", (self.d / "content_review_s1.md").read_text())

    def test_the_sheet_says_only_words_the_cut_keeps(self):  # D5 2026-12-05: cut side remarks were read as the short
        import content_review
        words = ["Zenbook", "Linux", "wycięte.", *WORDS]
        self.short(words, [{"id": "k", "at": 0.0, "dur": 4.0}], [{"id": "k", "type": "kw", "text": "x"}])
        edl = json.loads((self.d / "edl_s1.json").read_text()); edl["segments"] = [{"in": 3.0, "out": float(len(words))}]
        (self.d / "edl_s1.json").write_text(json.dumps(edl))
        md, _ = content_review.sheet(self.d, "s1")
        said = next(line for line in md.splitlines() if line.startswith("- said:"))
        self.assertNotIn("Zenbook", said); self.assertIn(WORDS[0], said)

    def test_s7_changes_per_minute(self):
        ovs = [{"id": f"k{i}", "at": i * 5, "dur": 2} for i in range(8)]
        v, _ = self.short(WORDS, ovs, [{"id": f"k{i}", "type": "kw"} for i in range(8)]).changes_per_min()
        self.assertAlmostEqual(v, round(8 / (len(WORDS) / 60), 1))
        v, detail = self.short(WORDS, [{"id": "s", "at": 0, "dur": 30}], [{"id": "s", "type": "scene"}]).changes_per_min()
        self.assertEqual(v, 99.0); self.assertIn("not counted", detail)

    def test_s15_last_sentence_on_the_face(self):
        n = len(WORDS)
        self.assertTrue(self.short(WORDS).last_line_on_face()[0])
        ok, detail = self.short(WORDS, [{"id": "w", "at": n - 3, "dur": 3}], [{"id": "w", "type": "web"}]).last_line_on_face()
        self.assertFalse(ok); self.assertIn("w", detail)

    def test_s15_the_end_board_after_the_last_word_is_not_over_the_sentence(self):
        n, said = len(WORDS), "Kamil 2026-11-15: pominales ekran koncowy ogladnij pelny odcinek na yt"
        end = {"id": "e", "type": "end", "canvas": "v"}
        self.assertTrue(self.short(WORDS, [{"id": "e", "at": n, "dur": 2.5}], [end], tail=2.5, end_card=said).last_line_on_face()[0])
        ok, detail = self.short(WORDS, [{"id": "w", "at": n - 3, "dur": 3}, {"id": "e", "at": n, "dur": 2.5}],
                                [{"id": "w", "type": "web"}, end], tail=2.5, end_card=said).last_line_on_face()
        self.assertFalse(ok); self.assertIn("w", detail); self.assertNotIn("e,", detail)


class ShortTitlesTest(unittest.TestCase):  # plan 1 5.3
    def test_each_short_needs_ab_titles(self):
        d = Path(tempfile.mkdtemp(prefix="fc-st-")); self.addCleanup(shutil.rmtree, d, True)
        (d / "clips.json").write_text(json.dumps({"items": [{"id": "s1", "make": True}, {"id": "s2", "make": True}]}))
        sh = d / "out" / "youtube" / "shorts"; sh.mkdir(parents=True)
        (sh / "s1.md").write_text("## Tytuły\n| A | Kto sprawdza kod z AI? |\n| B | Claude Code + recenzent = 0 wpadek |\n")
        (sh / "s2.md").write_text("## Tytuły\n| A | Jeden tytuł |\n")
        o = film_check.Out(d, d / "out")
        ok, detail = o.short_titles()
        self.assertFalse(ok); self.assertIn("s2: 1 title variants", detail); self.assertNotIn("s1", detail)


class ThumbsResearchTest(unittest.TestCase):  # TH4 / TH6 / TH8 used in thumbs.json
    def test_variants_use_place_lift_and_object(self):
        d = Path(tempfile.mkdtemp(prefix="fc-th-")); self.addCleanup(shutil.rmtree, d, True)
        (d / "thumbs.json").write_text(json.dumps({"long": [{"id": "A", "frame": "a.png"}, {"id": "C", "no_face": True, "frame": "c.png"}]}))
        ok, detail = film_check.Out(d, d / "out").thumbs_research()
        self.assertFalse(ok)
        for want in ("long_A: not placed", "long_A: tone is not", "no variant with layout"):
            self.assertIn(want, detail)
        (d / "thumbs.json").write_text(json.dumps({"long": [{"id": "A", "frame": "a.png", "placed": {"cx": 0.72}, "tone": "lift"},
                                                            {"id": "C", "layout": "object", "object": [{"icon": "shield"}]}]}))
        self.assertTrue(film_check.Out(d, d / "out").thumbs_research()[0])


class AgentFieldsTest(unittest.TestCase):  # the EDL fields of the round 2 options (zooms, moves, framing, options_used)
    def test_canvas_zooms_are_punches_and_moves_fill_the_gap(self):
        edl = {"segments": [{"in": 0.0, "out": 60.0}], "overlays": [{"id": "s", "at": 0, "dur": 1, "zooms": [12.0]},
                                                                    {"id": "t", "at": 1, "dur": 1, "moves": [20.0, 40.0]}]}
        self.assertEqual(film_check.punches(edl), [12.0])
        self.assertEqual(film_check.max_gap(edl, 60.0), 20.0)
        self.assertEqual(film_check.max_gap({**edl, "overlays": edl["overlays"][:1]}, 60.0), 48.0)

    def test_framing_read_along_and_short_options(self):
        d = Path(tempfile.mkdtemp(prefix="fc-af-")); self.addCleanup(shutil.rmtree, d, True)
        (d / "w.json").write_text(json.dumps({"transcription": []}))
        (d / "specs.json").write_text(json.dumps([{"id": "c", "type": "scene", "els": [{"k": "term", "cmd": "ls"}]}]))
        def film(edl, **plan):
            (d / "edl_x.json").write_text(json.dumps({"segments": [{"in": 0.0, "out": 100.0}], **edl}))
            (d / "plan_x.json").write_text(json.dumps({"words": "w.json", "gfx_specs": "specs.json", **plan}))
            return film_check.Film(d, "x")
        self.assertFalse(film({"overlays": []}).framing_changes()[0])
        self.assertTrue(film({"overlays": [], "options_used": {"zoom_every_s": 30}, "framing": {"changes": 4, "max_still": 30}}).framing_changes()[0])
        self.assertTrue(film({"overlays": [{"id": "c", "at": 1, "dur": 8}]}).read_along_used()[0])  # nothing of it is said
        (d / "specs.json").write_text(json.dumps([{"id": "c", "type": "scene", "els": [{"k": "win", "rows": ["~60", "Każdy raport kończ słowem"]}]}]))
        (d / "w.json").write_text(json.dumps({"transcription": [{"text": w, "offsets": {"from": 2000 + 300 * k, "to": 2200 + 300 * k}}
                                                               for k, w in enumerate(["każdy", "raport", "ma", "się"])]}))
        ok, detail = film({"overlays": [{"id": "c", "at": 1, "dur": 8}]}).read_along_used()
        self.assertFalse(ok); self.assertIn("Każdy raport", detail)
        self.assertTrue(film({"overlays": [{"id": "c", "at": 1, "dur": 8, "read_along": [3.0]}]}).read_along_used()[0])
        self.assertTrue(film({"overlays": [{"id": "c", "at": 20, "dur": 8}]}).read_along_used()[0])  # said before the card
        ok, detail = film({"overlays": []}, vertical=True, hook_show_report={"missing": ["Supabase"]}).short_options()
        self.assertFalse(ok)
        for want in ("hook_pos", "caption_emph", "Supabase"):
            self.assertIn(want, detail)
        self.assertTrue(film({"overlays": [], "options_used": {"hook_pos": "mid", "caption_emph": "key"}}, vertical=True).short_options()[0])


class FilmFixture(unittest.TestCase):  # a film from overlays, specs and (time, word) pairs; no tests of its own
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="fc-cu-")); self.addCleanup(shutil.rmtree, self.d, True)

    def film(self, ovs, specs, words=()):
        tr = [{"text": w, "offsets": {"from": int(t * 1000), "to": int(t * 1000) + 200}} for t, w in words]
        (self.d / "w.json").write_text(json.dumps({"transcription": tr}))
        (self.d / "specs.json").write_text(json.dumps(specs))
        (self.d / "edl_x.json").write_text(json.dumps({"segments": [{"in": 0.0, "out": 300.0}], "overlays": ovs}))
        (self.d / "plan_x.json").write_text(json.dumps({"words": "w.json", "gfx_specs": "specs.json"}))
        return film_check.Film(self.d, "x")


class CardUseTest(FilmFixture):  # round 2 L8 L9 L12 L17 L21 S11 S14: the new cards are measured in the film, not only drawn
    def test_lists_on_their_words_and_stacked(self):
        sp = [{"id": "a", "type": "list", "items": ["x", "y", "z"]}, {"id": "b", "type": "list", "items": ["q"]}]
        ok, detail = self.film([{"id": "a", "at": 10, "dur": 8}, {"id": "b", "at": 50, "dur": 4}], sp).list_said()
        self.assertFalse(ok)
        self.assertIn("not timed", detail); self.assertIn("one stacked list", detail)
        self.assertTrue(self.film([{"id": "a", "at": 10, "dur": 8, "items_said": [10, 12, 14], "variant": "upto"}, {"id": "b", "at": 50, "dur": 4}], sp).list_said()[0])

    def test_chap_cards_drawn_as_the_map(self):
        sp = [{"id": "c1", "type": "chap", "text": "a"}, {"id": "c2", "type": "chap", "text": "b"}]
        self.assertFalse(self.film([{"id": "c1", "at": 5, "dur": 3, "variant": "roadmap"}, {"id": "c2", "at": 90, "dur": 3}], sp).chap_roadmap()[0])
        self.assertTrue(self.film([{"id": "c1", "at": 5, "dur": 3, "variant": "roadmap"}, {"id": "c2", "at": 90, "dur": 3, "variant": "part_tag"}], sp).chap_roadmap()[0])
        self.assertFalse(self.film([], []).chap_roadmap()[0])

    def test_define_and_note_follow_what_is_said(self):
        words = [(20.0, "czyli"), (100.0, "opisie.")]
        sp = [{"id": "d", "type": "lower", "define": True, "text": "RLS", "sub": "kto widzi wiersz"}, {"id": "n", "type": "note", "text": "link w opisie"}]
        f = self.film([], sp, words)
        self.assertFalse(f.define_used()[0]); self.assertFalse(f.note_used()[0])
        f = self.film([{"id": "d", "at": 21, "dur": 6, "variant": "define"}, {"id": "n", "at": 104, "dur": 4, "variant": "note"}], sp, words)
        self.assertTrue(f.define_used()[0]); self.assertTrue(f.note_used()[0])
        self.assertTrue(self.film([], sp).define_used()[0])  # no cue word: no define card needed

    def test_a_web_card_whose_source_line_points_to_the_description_counts_as_the_note(self):
        words = [(83.0, "opisie.")]
        web = [{"id": "w", "type": "web", "src": "Źródło: GitHub · repo · link w opisie"}]
        self.assertTrue(self.film([{"id": "w", "at": 82.7, "dur": 6.2}], web, words).note_used()[0])
        bare = [{"id": "w", "type": "web", "src": "Źródło: GitHub · repo"}]
        self.assertFalse(self.film([{"id": "w", "at": 82.7, "dur": 6.2}], bare, words).note_used()[0])  # a screen alone is not the pointer
        scene = [{"id": "w", "type": "scene", "src": "link w opisie"}]
        self.assertFalse(self.film([{"id": "w", "at": 82.7, "dur": 6.2}], scene, words).note_used()[0])  # only a web card's source line
        linkedin = [{"id": "w", "type": "web", "src": "Źródło: LinkedIn · post"}]
        self.assertFalse(self.film([{"id": "w", "at": 82.7, "dur": 6.2}], linkedin, words).note_used()[0])  # review 2026-11-10 code-1
        self.assertTrue(self.film([], [], [(5.0, "LinkedIn")]).note_used()[0])  # a spoken "LinkedIn" is not a pointer word

    def test_scene_whole_items_and_panel_moves(self):  # Kamil 2026-11-15 note 50 reversed round 2 L17: no zoom in a scene
        sp = [{"id": "s", "type": "scene", "els": []}, {"id": "w", "type": "web"}]
        f = self.film([{"id": "s", "at": 0, "dur": 8}, {"id": "w", "at": 20, "dur": 9, "moves": [23.0]}], sp)
        self.assertTrue(f.scene_whole()[0]); self.assertFalse(f.panel_moves()[0])
        f = self.film([{"id": "s", "at": 0, "dur": 8, "zooms": [3.0], "moves": [2.5, 5.0]}, {"id": "w", "at": 20, "dur": 9, "moves": [22.5, 25.0, 27.0]}], sp)
        ok, detail = f.scene_whole()
        self.assertFalse(ok); self.assertIn("canvas_zoom", detail); self.assertTrue(f.panel_moves()[0])
        cam = [{"id": "s", "type": "scene", "els": [], "cam": [{"t": 0, "on": "a"}]}]
        self.assertIn("camera on 'a'", self.film([{"id": "s", "at": 0, "dur": 8}], cam).scene_whole()[1])
        self.assertTrue(self.film([{"id": "s", "at": 0, "dur": 8}], [{**cam[0], "cam": [{"t": 0, "on": "*"}]}]).scene_whole()[0])
        self.assertTrue(self.film([{"id": "s", "at": 0, "dur": 8}], [{**cam[0], "cam": "none"}]).scene_whole()[0])  # "cam": "none" = a still camera (README), not a crash
        self.assertFalse(self.film([{"id": "s", "at": 0, "dur": 8, "items": [[1, 3], [3, 8]]}], sp).list_items()[0])
        self.assertTrue(self.film([{"id": "s", "at": 0, "dur": 8, "items": [[1, 4.5], [4.5, 8]]}], sp).list_items()[0])


class SceneNotesTest(FilmFixture):  # Kamil 2026-11-15 notes 45, 46, 53
    def test_a_drawn_piece_stays_three_seconds(self):
        els = [{"k": "node", "id": "a", "at": 1.0}, {"k": "node", "id": "b", "at": 6.5}, {"k": "chip", "id": "c", "at": 1.0, "gone": 3.0}]
        ok, detail = self.film([{"id": "s", "at": 0, "dur": 8}], [{"id": "s", "type": "scene", "els": els, "dur": 8}]).scene_hold()
        self.assertFalse(ok); self.assertIn("s.b 1.5 s", detail); self.assertIn("s.c 2.0 s", detail); self.assertNotIn("s.a", detail)
        short_on_screen = self.film([{"id": "s", "at": 0, "dur": 4}], [{"id": "s", "type": "scene", "els": els[:1], "dur": 8}])
        self.assertTrue(short_on_screen.scene_hold()[0])  # 1.0 -> 4.0 on screen
        self.assertFalse(self.film([{"id": "s", "at": 0, "dur": 3.5}], [{"id": "s", "type": "scene", "els": els[:1], "dur": 8}]).scene_hold()[0])

    def test_a_scene_brings_pieces_and_arrows(self):
        boxes = [{"k": "node", "id": "a", "at": 0}, {"k": "chip", "id": "b", "at": 2}, {"k": "node", "id": "c", "at": 4}]
        ok, detail = self.film([{"id": "s", "at": 0, "dur": 9}], [{"id": "s", "type": "scene", "els": boxes}]).scene_detail()
        self.assertFalse(ok); self.assertIn("boxes without an arrow", detail); self.assertNotIn("changes in", detail)
        joined = boxes + [{"k": "line", "id": "l", "from": "a", "to": "b", "at": 5}]
        self.assertTrue(self.film([{"id": "s", "at": 0, "dur": 9}], [{"id": "s", "type": "scene", "els": joined}]).scene_detail()[0])
        self.assertIn("4 changes in 20 s", self.film([{"id": "s", "at": 0, "dur": 20}], [{"id": "s", "type": "scene", "els": joined}]).scene_detail()[1])
        acting = [{"k": "prop", "id": "p", "at": 0, "acts": [{"do": "strike", "at": t} for t in (2, 4.5, 7)]},
                  {"k": "big", "id": "b", "at": 0, "set": [[8.5, "tak"]]}]  # two pieces that do what they do: detailed
        self.assertTrue(self.film([{"id": "s", "at": 0, "dur": 10}], [{"id": "s", "type": "scene", "els": acting}]).scene_detail()[0])
        hops = [{"k": "prop", "id": "p", "at": 0, "acts": [{"do": "hop", "at": t} for t in (2, 4.5, 7)]}, acting[1]]
        self.assertIn("2 changes in 10 s", self.film([{"id": "s", "at": 0, "dur": 10}], [{"id": "s", "type": "scene", "els": hops}]).scene_detail()[1])
        self.assertIn("1 piece in 8 s", self.film([{"id": "s", "at": 0, "dur": 8}], [{"id": "s", "type": "scene", "els": acting[:1]}]).scene_detail()[1])

    def test_a_scene_changes_on_the_word(self):  # style/REF-shorts-arjay.md 2026-11-16
        still = [{"k": "table", "id": "t", "at": 0.5}, {"k": "chip", "id": "c", "at": 1.0}]
        ok, detail = self.film([{"id": "s", "at": 0, "dur": 8}], [{"id": "s", "type": "scene", "els": still, "dur": 8}]).scene_beat()
        self.assertFalse(ok); self.assertIn("s still 7.0 s from 1.0 s", detail)
        live = [{"k": "table", "id": "t", "at": 0.5, "state": [[3.0, 0, "hl"]], "set_cell": [[5.2, 0, 1, "6"]]},
                {"k": "chip", "id": "c", "at": 1.0, "set": [[7.0, "b"]]}]
        self.assertTrue(self.film([{"id": "s", "at": 0, "dur": 8}], [{"id": "s", "type": "scene", "els": live, "dur": 8}]).scene_beat()[0])
        words = [{"k": "say", "words": [["a", 0.2], ["b", 2.5], ["c", 4.8], ["d", 7.1]]}]
        self.assertTrue(self.film([{"id": "s", "at": 0, "dur": 9}], [{"id": "s", "type": "scene", "els": words, "dur": 9}]).scene_beat()[0])
        rows = [{"k": "win", "at": 0, "rows": [{"t": "a", "mark_at": 2.4}, {"t": "b", "hl_at": 4.8}]}, {"k": "chat", "at": 0, "msgs": [{"t": "x", "at": 7.2}]}]
        self.assertTrue(self.film([{"id": "s", "at": 0, "dur": 9}], [{"id": "s", "type": "scene", "els": rows, "dur": 9}]).scene_beat()[0])

    def test_a_scene_shows_real_rows(self):
        grey = [{"k": "win", "rows": ["~80", "~55", "real"]}, {"k": "chat", "msgs": [{"t": "~70"}]}]
        ok, detail = self.film([{"id": "s", "at": 0, "dur": 9}], [{"id": "s", "type": "scene", "els": grey}]).scene_concrete()
        self.assertFalse(ok); self.assertIn("s 3/4 placeholder rows", detail)
        default_rows = [{"k": "file", "name": "a.py"}]  # no rows = three grey lines
        self.assertFalse(self.film([{"id": "s", "at": 0, "dur": 9}], [{"id": "s", "type": "scene", "els": default_rows}]).scene_concrete()[0])
        real = [{"k": "win", "rows": ["git push", {"t": "~60"}, "ok", "done"]}, {"k": "table"}]
        self.assertTrue(self.film([{"id": "s", "at": 0, "dur": 9}], [{"id": "s", "type": "scene", "els": real}]).scene_concrete()[0])
        none = self.film([{"id": "k", "at": 0, "dur": 4}], [{"id": "k", "type": "kw", "text": "a"}])  # no scene: say it measured nothing
        self.assertIn("nothing to measure", none.scene_beat()[1]); self.assertIn("nothing to measure", none.scene_concrete()[1])

    def test_a_scene_draws_the_thought(self):  # Kamil 2026-11-16: "on bardziej wizualizuje wiecej rzeczy a my tylko napisy"
        words = [{"k": "chip", "text": "a"}, {"k": "text", "t": "b"}, {"k": "big", "t": "5"}, {"k": "table"}, {"k": "line"}, {"k": "tag"}]
        ok, detail = self.film([{"id": "s", "at": 0, "dur": 9}], [{"id": "s", "type": "scene", "els": words}]).scene_visual()
        self.assertFalse(ok); self.assertIn("s 3/4 pieces only write", detail)  # line and tag sit on another piece: not counted
        drawn = [{"k": "flow"}, {"k": "grid"}, {"k": "big", "t": "2 z 48"}, {"k": "tag"}]
        self.assertTrue(self.film([{"id": "s", "at": 0, "dur": 9}], [{"id": "s", "type": "scene", "els": drawn}]).scene_visual()[0])
        none = self.film([{"id": "k", "at": 0, "dur": 4}], [{"id": "k", "type": "kw", "text": "a"}])
        self.assertIn("nothing to measure", none.scene_visual()[1])

    def test_scenes_vary_their_main_picture(self):  # Kamil 24.11 dry8: "system jest tylko zbudowany na 2 typach ekranow"
        def run(kinds):
            ovs = [{"id": f"s{i}", "at": i * 30, "dur": 9} for i in range(len(kinds))]
            specs = [{"id": f"s{i}", "type": "scene", "els": [{"k": k}, {"k": "stamp"}]} for i, k in enumerate(kinds)]
            return self.film(ovs, specs).scene_variety()
        ok, detail = run(["flow"] * 11 + ["table"] * 4)  # the dry8 mix
        self.assertFalse(ok); self.assertIn("2 main kinds < 3", detail); self.assertIn("flow on 11/15", detail); self.assertIn("in a row", detail)
        ok, detail = run(["flow", "bars", "table", "grid", "flow", "timeline", "quiz", "form"])
        self.assertTrue(ok, detail); self.assertIn("flow 2", detail)  # stamp sits on a piece: not a main kind
        self.assertFalse(run(["flow", "bars", "grid", "table", "table", "table"])[0])  # 3 in a row
        self.assertIn("not judged", run(["flow", "flow", "flow"])[1])
        self.assertTrue(run(["flow", "table", "flow", "bars"])[0])  # 2 of a kind in a short film is fine

    def test_a_short_draws_its_own_props(self):  # Kamil 2026-12-05: "miales rysowac kazde na nowo" (NOTES_LOG 131)
        root = self.d / "shorts"; mine, other = root / "work_short2", root / "work_short1"
        for d in (mine, other, root / "work_short0"): d.mkdir(parents=True)
        def short(d, svg):
            (d / "w.json").write_text(json.dumps({"transcription": [{"offsets": {"from": 0, "to": 400}, "text": " a"}]}))
            (d / "specs.json").write_text(json.dumps([{"id": "s", "type": "scene", "els": [{"k": "prop", "svg": svg}, {"k": "head"}]}]))
            (d / "edl_long.json").write_text(json.dumps({"segments": [{"in": 0.0, "out": 9.0}], "overlays": [{"id": "s", "at": 0, "dur": 5}]}))
            (d / "plan_long.json").write_text(json.dumps({"words": "w.json", "gfx_specs": "specs.json"}))
            return film_check.Film(d, "long")
        short(other, "<svg>scales</svg>")
        ok, detail = short(mine, "<svg>scales</svg>").own_drawings()
        self.assertFalse(ok); self.assertIn("already drawn in work_short1", detail)
        ok, detail = short(mine, "<svg>robot with a cloud</svg>").own_drawings()
        self.assertTrue(ok, detail); self.assertIn("none in the 1 other films", detail)  # work_short0 has no specs: skipped
        long_ = root / "work_long_2026-12-06"; long_.mkdir()
        short(long_, "<svg>robot with a cloud</svg>")  # a long beside the shorts: its drawings count too (Kamil 2026-12-06)
        ok, detail = short(mine, "<svg>robot with a cloud</svg>").own_drawings()
        self.assertFalse(ok); self.assertIn("already drawn in work_long_2026-12-06", detail)
        self.assertFalse(short(long_, "<svg>scales</svg>").own_drawings()[0])  # and the long is held to the shorts' drawings
        for d in (mine, long_):  # K137: the real YouTube logo from the logo store in two films is no reused drawing
            (d / "specs.json").write_text(json.dumps([{"id": "s", "type": "scene", "els": [{"k": "prop", "src": "file:logos/youtube.svg"}, {"k": "head"}]}]))
        ok, detail = film_check.Film(mine, "long").own_drawings()
        self.assertTrue(ok, detail); self.assertIn("no drawn props", detail)
        (long_ / "specs.json").write_text("[]")
        (other / "specs.json").write_text("{broken")
        f = short(mine, "<svg>scales</svg>"); self.assertTrue(f.own_drawings()[0])
        self.assertIn("unreadable", f.warns[0][1])  # a broken neighbour is said, not silently passed

    def test_the_robot_is_not_the_picture_of_every_thought(self):  # Kamil 2026-12-05 robots everywhere (NOTES_LOG 137)
        R, O = '<svg><circle data-motif="robot"/></svg>', "<svg>coin</svg>"
        def run(svgs, plan_extra=None):
            ovs = [{"id": f"s{i}", "at": i * 9, "dur": 8} for i in range(len(svgs))]
            specs = [{"id": f"s{i}", "type": "scene", "els": [{"k": "prop", "svg": v}]} for i, v in enumerate(svgs)]
            f = self.film(ovs, specs); f.plan.update(plan_extra or {})
            return f.motif_share()
        ok, detail = run([R, R, R, O])
        self.assertFalse(ok); self.assertIn("3/4", detail)  # D1 before: a robot on 4 of 4 cards
        self.assertTrue(run([R, O, R, O])[0])  # the hook and the payoff
        self.assertIn("not judged", run([R, R, R])[1])
        self.assertTrue(run([R, R, R, R], {"motif_exempt": "accepted by Kamil before the gate"})[0])
        self.assertFalse(run([R, R, R, R], {"motif_exempt": "x"})[0])  # a reason, not a word

    def test_scene_map_holds_the_drawing_to_the_thoughts(self):  # Kamil 2026-12-04: draw what is said, not 2-3 fixed ways
        ovs = [{"id": "s0", "at": 0, "dur": 9}]
        specs = [{"id": "s0", "type": "scene", "els": [{"id": "h", "k": "head", "at": 0.1}, {"id": "n", "k": "stat", "at": 2.0},
                                                       {"id": "f", "k": "form", "at": 4.0}, {"id": "c", "k": "code", "at": 6.0}]}]
        words = [(float(i), f"w{i}") for i in range(10)]
        f = self.film(ovs, specs, words)
        ok, d = f.scene_map(); self.assertFalse(ok); self.assertIn('no plan "scene_map"', d)
        f.plan.update({"gfx": [{"id": "s0", "word": 0}], "scene_map": "map.json"})
        th = [{"w": [0, 0], "shape": "title", "idea": "a", "card": "s0", "pieces": ["h"]},
              {"w": [2, 2], "shape": "quantity", "idea": "b", "card": "s0", "pieces": ["n"]},
              {"w": [4, 4], "shape": "thing", "idea": "c", "card": "s0", "pieces": ["f"]},
              {"w": [6, 6], "shape": "proof", "idea": "d", "card": "s0", "pieces": ["c"]}]
        for x in th: x.update(picture="what the sentence shows", device="object")
        (self.d / "map.json").write_text(json.dumps({"thoughts": th}))
        ok, d = f.scene_map(); self.assertTrue(ok, d); self.assertIn("4 thoughts, 4 ideas, sync 100.0 %, 4 kinds, template drawings 50.0 %", d)
        th[1]["w"] = [8, 8]  # the number drawn 6 s before it is said
        (self.d / "map.json").write_text(json.dumps({"thoughts": th}))
        ok, d = f.scene_map(); self.assertFalse(ok); self.assertIn("piece 'n' comes in at 2.00 s", d)
        th[1]["w"] = [2, 2]
        (self.d / "map.json").write_text(json.dumps({"thoughts": th}))  # words 1-3 cut under the card: on film word 4 is at 1.0 s
        (self.d / "edl.json").write_text(json.dumps({"segments": [{"in": 0.0, "out": 1.0}, {"in": 4.0, "out": 9.5}],  # the cut
                                                     "overlays": [{"id": "s0", "at": 0.0, "dur": 9}]}))
        ok, d = f.scene_map(); self.assertFalse(ok); self.assertIn("piece 'f' comes in at 4.00 s", d)  # film clock, as scene_map.py

    def test_scenes_are_drawn_new_not_repeated(self):  # Kamil 2026-12-01: frame repeats, the picture does not (ADR-0035)
        def run(els_per_scene):
            ovs = [{"id": f"s{i}", "at": i * 10, "dur": 9} for i in range(len(els_per_scene))]
            specs = [{"id": f"s{i}", "type": "scene", "els": els} for i, els in enumerate(els_per_scene)]
            return self.film(ovs, specs).scene_unique()
        same = [{"k": "flow", "x": 60, "y": 200}, {"k": "stamp", "x": 500, "y": 900}]
        ok, d = run([same, same, same, [{"k": "big", "x": 60, "y": 200, "t": "5"}]])
        self.assertFalse(ok); self.assertIn("1/4 scenes without a layout twin", d); self.assertIn("s0=s1=s2", d)
        ok, d = run([[{"k": "flow", "x": 60, "y": 200}], [{"k": "flow", "x": 60, "y": 800}], [{"k": "grid", "x": 60, "y": 200}],
                     [{"k": "quote", "x": 80, "y": 300, "t": "ship it"}]])
        self.assertTrue(ok, d)  # the same kind in another place is another composition
        ok, d = run([[{"k": "big", "x": 0, "y": 0, "t": "48 zł"}], [{"k": "quote", "x": 0, "y": 600, "t": "48 zł"}], [{"k": "grid", "x": 0, "y": 0}]])
        self.assertFalse(ok); self.assertIn("text drawn twice", d)
        self.assertIn("not judged", run([same, same])[1])

    def test_chapters_are_questions_of_even_length(self):  # Kamil 24.11 dry8 23:17
        def run(labels, starts, end=600):
            ovs = [{"id": f"c{i}", "at": a, "dur": 3} for i, a in enumerate(starts)] + [{"id": "k", "at": end - 4, "dur": 4}]
            specs = [{"id": f"c{i}", "type": "chap", "chap_style": "part_tag", "parts": labels, "current": i + 1} for i in range(len(starts))]
            f = self.film(ovs, specs + [{"id": "k", "type": "kw", "text": "a"}]); f.len = end
            return f.chapters_as_questions()
        ok, d = run(["Kto jest kim", "Od czego zacząć?", "Procesy i premie"], [0, 100, 200])
        self.assertFalse(ok); self.assertIn("\"Kto jest kim\" at 0 s is not a question", d); self.assertIn("part at 200 s runs 400 s", d)
        ok, d = run(["Kto?", "Od czego zacząć?", "Co dalej?", "I potem?"], [0, 150, 300, 450])
        self.assertTrue(ok, d)
        self.assertIn("not judged", run(["Kto?"], [0])[1])

    def test_round_2_pieces_change_on_the_word(self):  # a step lit, a dot run, tiles filled, a field set count as changes
        live = [{"k": "flow", "at": 0.2, "steps": [{"text": "a"}, {"text": "b", "at": 2.4}], "lit": [[4.6, 1]]},
                {"k": "form", "at": 0.3, "fields": [{"label": "v", "value": "5", "set": [[6.8, "6"]]}], "note": {"text": "ok", "at": 8.9}}]
        ok, detail = self.film([{"id": "s", "at": 0, "dur": 10}], [{"id": "s", "type": "scene", "els": live, "dur": 10}]).scene_beat()
        self.assertTrue(ok, detail)
        tl = [{"k": "timeline", "at": 0.2, "lanes": [{"label": "a", "segs": [{"from": 0, "to": 1, "at": 2.5}]}], "head": [[4.8, 0.5]]},
              {"k": "quiz", "at": 0.1, "opts": ["a", "b"], "pick": [[7.0, 0]], "reveal": {"at": 9.2, "right": 1}}]
        self.assertTrue(self.film([{"id": "s", "at": 0, "dur": 11}], [{"id": "s", "type": "scene", "els": tl, "dur": 11}]).scene_beat()[0])

    def test_second_bar_dot_and_typing_count(self):  # pg-review r2 code-2: b_at and type_at moved by shiftPiece, so counted here
        els = [{"k": "bars", "at": 0.2, "items": [{"label": "a", "v": 0.3, "b": 0.8, "b_at": 2.5}]},
               {"k": "code", "at": 0.1, "lines": ["x"], "type_at": 4.8}, {"k": "term", "at": 0.1, "cmd": "ls", "out_at": 6.6}]
        ok, detail = self.film([{"id": "s", "at": 0, "dur": 9}], [{"id": "s", "type": "scene", "els": els, "dur": 9}]).scene_beat()
        self.assertTrue(ok, detail)
        self.assertFalse(self.film([{"id": "s", "at": 0, "dur": 9}], [{"id": "s", "type": "scene", "els": [els[0] | {"items": [{"label": "a", "v": 0.3}]}, els[1] | {"type_at": None}, els[2] | {"out_at": None}], "dur": 9}]).scene_beat()[0])

    def test_a_scene_without_length_is_named(self):  # pg-review ops-1: dur 0 must not pass as "changes on the word"
        ok, detail = self.film([{"id": "s", "at": 0}], [{"id": "s", "type": "scene", "els": [{"k": "chip", "at": 0}]}]).scene_beat()
        self.assertFalse(ok); self.assertIn("s has no length", detail)

    def test_one_subscribe_card_in_the_middle(self):
        ch = {"channel": {"name": "Kamil Jan"}}
        sub = [{"id": "c", "type": "cta", "text": "Subskrybuj", **ch}, {"id": "l", "type": "cta", "text": "Higher Mind za darmo"}]
        self.assertTrue(self.film([{"id": "c", "at": 120, "dur": 5}, {"id": "l", "at": 30, "dur": 5}], sub).subscribe_mid()[0])  # 300 s film
        ok, detail = self.film([{"id": "c", "at": 290, "dur": 5}], sub).subscribe_mid()
        self.assertFalse(ok); self.assertIn("c at 97%", detail)  # 2026-11-04 long: under the outro
        self.assertFalse(self.film([{"id": "l", "at": 120, "dur": 5}], sub).subscribe_mid()[0])  # a link card is not one
        two = [{"id": "c", "at": 120, "dur": 5}, {"id": "c2", "at": 150, "dur": 5}]
        ok, detail = self.film(two, [*sub, {"id": "c2", "type": "cta", "text": "Subskrybuj kanał", **ch}]).subscribe_mid()
        self.assertFalse(ok); self.assertIn("c2 comes 30 s after c", detail)  # never one after another

    def test_every_spoken_invitation_gets_its_subscribe_card(self):  # Kamil 2026-12-14, 17:16 of the koszt AI long (NOTES_LOG 207)
        ch = {"channel": {"name": "Kamil Jan"}}
        sub = [{"id": "c", "type": "cta", "text": "Subskrybuj", **ch}, {"id": "c2", "type": "cta", "text": "Subskrybuj", **ch}]
        said = [(100.0, "zapraszam"), (100.4, "do"), (100.8, "tego"), (101.2, "żeby"), (101.6, "go"), (102.0, "obserwować")]
        one = [{"id": "c", "at": 90, "dur": 5}]
        self.assertTrue(self.film(one, sub).subscribe_mid()[0])
        far = [*said, *[(t + 190, w) for t, w in said]]  # the long: 17:11 and 20:19
        ok, detail = self.film(one, sub, far).subscribe_mid()
        self.assertFalse(ok); self.assertIn("he invites to subscribe at 4:52, no subscribe card there", detail)
        self.assertTrue(self.film([*one, {"id": "c2", "at": 291, "dur": 5}], sub, far).subscribe_mid()[0])
        near = [*said, *[(t + 60, w) for t, w in said]]  # a minute later: the card was just up, no second one
        self.assertTrue(self.film([{"id": "c", "at": 101, "dur": 5}], sub, near).subscribe_mid()[0])
        market = [(100.0, "trzeba"), (100.5, "obserwować"), (101.0, "rynek"), (140.0, "subskrypcja"), (140.5, "kosztuje")]
        self.assertEqual(self.film(one, sub, market).subscribe_said(), [])  # not an invitation
        ok, detail = self.film(one, [{"id": "c", "type": "cta", "text": "Subskrybuj"}]).subscribe_mid()
        self.assertFalse(ok); self.assertIn("a bare button", detail)

    def test_the_avatar_is_the_channels_own_not_a_film_frame(self):  # Kamil 2026-12-16: "nie wkleiłeś moją mordę z filmu klatki"
        from unittest import mock
        state = self.d / "state.jpg"; state.write_bytes(b"channel icon")
        (self.d / "avatar_kamil.png").write_bytes(b"frame crop"); (self.d / "avatar_channel.jpg").write_bytes(b"channel icon")
        card = lambda av: [{"id": "c", "type": "cta", "text": "Subskrybuj", "channel": {"name": "Kamil Jan", "avatar": av}}]
        with mock.patch.object(film_check.channel_avatar, "STATE", state):
            ok, detail = self.film([{"id": "c", "at": 120, "dur": 5}], card("avatar_kamil.png")).subscribe_mid()
            self.assertFalse(ok); self.assertIn("is not the picture of the channel", detail)
            self.assertTrue(self.film([{"id": "c", "at": 120, "dur": 5}], card("avatar_channel.jpg")).subscribe_mid()[0])

    def test_the_line_under_subscribe_is_not_read_two_ways(self):  # Kamil 2026-12-14: "wiecej rachunków ? to mozna wziac dwuznacznie"
        card = {"id": "c", "type": "cta", "text": "Subskrybuj", "channel": {"name": "Kamil Jan"}}
        ok, detail = self.film([{"id": "c", "at": 120, "dur": 5}], [{**card, "sub": "więcej rachunków"}]).subscribe_mid()
        self.assertFalse(ok); self.assertIn("can be read two ways (rachunk)", detail)
        self.assertTrue(self.film([{"id": "c", "at": 120, "dur": 5}], [{**card, "sub": "więcej takich filmów"}]).subscribe_mid()[0])


class WpmTest(FilmFixture):  # round 2 P0.6: wpm reported, no threshold
    def test_words_per_min_is_info(self):
        f = self.film([], [], [(i * 0.4, "słowo") for i in range(150)])
        ok, detail = f.words_per_min()
        self.assertTrue(ok); self.assertIn("wpm of the speech", detail)
        self.assertFalse(self.film([], []).words_per_min()[0])


class ActionWordTest(FilmFixture):  # round 2 L23: the prompt shown where it is said (a kw/slide card, or a scene's window)
    def test_a_scene_window_shows_the_prompt(self):
        story = {"parts": [{"id": "p0", "title": "a", "start_word": 0}, {"id": "p1", "title": "b", "start_word": 1, "action_word": 1}]}
        (self.d / "story.json").write_text(json.dumps(story))
        sp = [{"id": "s", "type": "scene", "els": [{"k": "win", "at": 1.0, "rows": ["Każdy raport kończ słowem"]}]}]
        words = [(0.0, "To"), (20.0, "dopisz")]
        self.assertFalse(self.film([{"id": "s", "at": 30, "dur": 8}], sp, words).action_words_shown()[0])
        self.assertTrue(self.film([{"id": "s", "at": 19.5, "dur": 8}], sp, words).action_words_shown()[0])


class MemeReviewTest(FilmFixture):  # Kamil note 19: a meme fits its sentence and is current
    def reviewed(self, review, sp=None, words=((10.0, "ręczny"), (10.4, "montaż"), (10.8, "odpada"))):
        self.film([{"id": "m", "at": 11, "dur": 3}], sp or [{"id": "m", "type": "sticker", "meme": "drake"}], words)
        (self.d / "plan_x.json").write_text(json.dumps({"words": "w.json", "gfx_specs": "specs.json", "meme_review": review}))
        return film_check.Film(self.d, "x").meme_review(max_age=8)

    def test_a_reviewed_current_meme_said_on_time_passes(self):
        now = film_check.datetime.datetime.now(film_check.datetime.UTC).year
        good = {"m": {"sentence": "ręczny montaż odpada", "why": "odrzucenie starego sposobu, Drake odpycha", "year": now - 3, "source": "https://knowyourmeme.com/x"}}
        self.assertTrue(self.reviewed(good)[0])
        self.assertTrue(self.film([], []).meme_review()[0])  # no meme on screen: nothing to review

    def test_missing_entry_old_meme_unsaid_sentence_each_named(self):
        self.assertIn("no plan meme_review entry", self.reviewed({})[1])
        ok, d = self.reviewed({"m": {"sentence": "zupełnie inne zdanie tutaj", "why": "krótko", "year": 2009, "source": ""}})
        self.assertFalse(ok)
        for part in ("not said while the card is up", '"why" = why', "more than 8 years old", '"source" = a URL'):
            self.assertIn(part, d)

    def test_a_plan_value_that_is_not_a_table_and_words_out_of_order_are_named(self):
        self.assertIn('plan "meme_review" = ', self.reviewed([{"m": {}}])[1])
        now = film_check.datetime.datetime.now(film_check.datetime.UTC).year
        jumbled = {"m": {"sentence": "odpada montaż ręczny", "why": "odrzucenie starego sposobu pracy", "year": now - 1, "source": "httpx"}}
        ok, d = self.reviewed(jumbled)
        self.assertFalse(ok)
        self.assertIn("1/3 words in order", d); self.assertIn('"source" = a URL', d)

    def test_a_toon_still_needs_its_sentence(self):
        ok, d = self.reviewed({"m": {"why": "kot przy klawiaturze = robota sama"}}, sp=[{"id": "m", "type": "sticker", "toon": "cat_typing"}])
        self.assertFalse(ok); self.assertIn('"sentence" = the line', d)

    def test_a_picture_meme_maps_each_box_to_the_jokes_role(self):  # Kamil 2026-11-15 note 44
        now = film_check.datetime.datetime.now(film_check.datetime.UTC).year
        sp = [{"id": "m", "type": "meme", "meme": "surprised_pikachu", "text": ["Gotowe!", "Nic nie działa"]}]
        base = {"sentence": "ręczny montaż odpada", "why": "oczywisty skutek własnego działania", "year": now - 3, "source": "https://knowyourmeme.com/x"}
        ok, d = self.reviewed({"m": base}, sp=sp)
        self.assertFalse(ok); self.assertIn('"roles" = 2 lines', d); self.assertIn("oczywisty skutek", d)  # the template's roles named
        self.assertFalse(self.reviewed({"m": {**base, "roles": ["za krótko"]}}, sp=sp)[0])
        roles = ["Wrzucam kod bez testów = moje działanie", "Produkcja pada = oczywisty skutek, a ja zdziwiony"]
        self.assertTrue(self.reviewed({"m": {**base, "roles": roles}}, sp=sp)[0])
        unknown = [{"id": "m", "type": "meme", "meme": "no_such_meme"}]
        self.assertIn("no \"roles\" in style/memes.json", self.reviewed({"m": {**base, "roles": roles}}, sp=unknown)[1])

    def test_our_own_toon_needs_no_year_or_source(self):
        ok, d = self.reviewed({"m": {"sentence": "ręczny montaż odpada", "why": "kot przy klawiaturze = robota sama"}},
                              sp=[{"id": "m", "type": "sticker", "toon": "cat_typing"}])
        self.assertTrue(ok, d)


class PanelHoldTest(unittest.TestCase):  # 2026-12-14: hold >= 2.5 s after a 0.6 s move and panel_moves <= 3 s must both pass
    def run_one(self, typ: str, acts: list[float], dur: float) -> bool:
        f = film_check.Film.__new__(film_check.Film)
        f.ovs = [{"id": "c", "at": 10.0, "dur": dur, "acts": [10.0 + a for a in acts]}]
        f.specs = {"c": {"type": typ}}
        return f.panel_moves()[0]

    def test_a_finished_scene_may_stand_its_hold(self):
        self.assertTrue(self.run_one("scene", [1.0, 3.0], 6.2))  # last move at 3.0 s, still 3.2 s to the end: the hold
        self.assertFalse(self.run_one("scene", [1.0, 4.5], 6.2))  # 3.5 s still in the middle: still fails
        self.assertFalse(self.run_one("scene", [1.0, 2.0], 6.2))  # a tail of 4.2 s > SCENE_HOLD + 1.5: still fails
        self.assertFalse(self.run_one("web", [1.0, 3.0], 6.2))  # a web page has no hold: 3.2 s still fails
