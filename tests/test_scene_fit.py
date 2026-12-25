"""scene_fit.hold (2026-12-14): a finished drawn screen stays film_check.SCENE_HOLD s
after its last drawing; the next drawn card starts that much later and its pieces keep their film seconds"""
import copy
import json
import os
import random
import tempfile
import unittest
from pathlib import Path

import film_check
import scene_fit


def scene(cid: str, dur: float, ats: list[float]) -> dict:
    return {"id": cid, "type": "scene", "dur": dur, "els": [{"id": f"e{i}", "k": "text", "text": "x", "at": a} for i, a in enumerate(ats)]}


class HoldTest(unittest.TestCase):
    def test_the_next_screen_waits_for_the_finished_one(self):
        # "a" is drawn to 4.2 s of a 4.6 s card, "b" comes right after it
        a, b = scene("a", 4.61, [0.05, 2.0, 4.2]), scene("b", 6.0, [0.05, 1.0, 3.5])
        leads, log = scene_fit.hold([a, b], [10, 20], lambda w: {10: 0.0, 20: 4.61}[w], [], -0.12, {})
        self.assertGreaterEqual(a["dur"] - film_check.scene_last_in(a), film_check.SCENE_HOLD - 0.05)
        self.assertIn("b", leads)
        later = leads["b"] + 0.12
        self.assertAlmostEqual(b["els"][2]["at"], 3.5 - later, places=2)  # a piece of the next card keeps its film second
        self.assertTrue(any("starts" in line for line in log))

    def test_a_screen_that_already_stands_long_enough_is_left_alone(self):
        a, b = scene("a", 6.0, [0.05, 2.0]), scene("b", 4.0, [0.05])
        leads, _ = scene_fit.hold([a, b], [1, 2], lambda w: {1: 0.0, 2: 7.0}[w], [], -0.12, {})  # b well after a
        self.assertEqual((leads, a["dur"]), ({}, 6.0))


class NoRoom(unittest.TestCase):
    """a screen that cannot be held takes no time from the one after it (a card between a late drawing and a cited page got -1.93 s, review
    of 2026-12-25)"""

    def held(self, cards: list[dict], secs: list[float], windows: list[dict] | None = None) -> tuple[dict, list[str]]:
        return scene_fit.hold(cards, list(range(len(cards))), lambda w: secs[w] if w < len(secs) else 99.0, windows or [], 0.0, {})

    def test_a_card_before_one_that_cannot_move_keeps_its_time(self):
        a, b, c = scene("a", 3.0, [2.9]), scene("b", 1.0, [0.0]), {"id": "c", "type": "web", "dur": 3.0}
        leads, log = self.held([a, b, c], [0.0, 3.1, 4.15])
        self.assertEqual((leads, b["dur"]), ({}, 1.0)); self.assertTrue(any("HOLD SHORT a" in x for x in log), log)

    def test_it_gives_the_time_it_has_to_spare(self):
        a, b, c = scene("a", 3.0, [2.9]), scene("b", 7.0, [0.0]), {"id": "c", "type": "web", "dur": 3.0}
        leads, _ = self.held([a, b, c], [0.0, 3.1, 10.15])
        self.assertAlmostEqual(leads["b"], 1.0, places=2); self.assertAlmostEqual(b["dur"], 6.0, places=2)  # 6 s to read a drawing, no less

    def test_the_first_screen_that_cannot_move_counts_through_the_ones_that_can(self):
        a, b, c, d = scene("a", 3.0, [2.9]), scene("b", 6.0, [0.0]), scene("c", 7.0, [0.0]), {"id": "d", "type": "maxim", "dur": 3.0, "text": "x"}
        leads, log = self.held([a, b, c, d], [0.0, 3.1, 9.2, 17.3])
        self.assertAlmostEqual(leads["b"], 1.1, places=2)  # c can wait until 17.3 - 1.05 - 6.0 = 10.25 s, so b until 10.25 - 0.05 - 6.0 = 4.2 s
        self.assertGreaterEqual(b["dur"], 5.99); self.assertGreaterEqual(c["dur"], 5.99); self.assertTrue(any(": c starts" in x for x in log), log)

    def test_a_cited_page_counts_as_well(self):
        a, b = scene("a", 3.0, [2.9]), scene("b", 1.0, [0.0])
        window = {"id": "page", "word": 2, "marks": [{"word": 2}], "end_word": 20}
        leads, _ = self.held([a, b], [0.0, 3.1, 4.45], [window])
        self.assertEqual(leads, {}); self.assertGreaterEqual(b["dur"], 1.0)

    def test_a_card_that_would_leave_before_it_is_drawn_stops_the_film(self):
        a, b = scene("a", 3.0, [2.9]), {"id": "b", "type": "web", "dur": 3.0}
        with self.assertRaises(SystemExit) as e: self.held([a, b], [0.0, 1.5])
        self.assertIn("card a", str(e.exception)); self.assertIn("b", str(e.exception))


class AnyOrder(unittest.TestCase):
    """hold() over random films: scenes, quotes, part titles, web cards and cited windows in any order. The repair of one order of cards left
    -1.10 s in another, and stopped a film that had room (second review of 2026-12-25)"""

    @staticmethod
    def film(r: random.Random) -> tuple[list[dict], list[float], list[dict], dict[str, float]]:
        """cards that do not overlap as planned: (cards, film seconds of the words, windows, the latest starts of the part titles)"""
        cards, secs, spans, chap_last, t = [], [], [], {}, 0.0
        for i in range(r.randint(2, 6)):
            kind, dur, cid = r.choice(["scene", "scene", "scene", "maxim", "chap", "web"]), round(r.uniform(1.0, 12.0), 2), f"c{i}"
            c: dict = {"id": cid, "type": kind, "dur": dur}
            if kind == "scene": c["els"] = [{"id": f"e{k}", "k": "text", "text": "x", "at": round(a, 2)} for k, a in enumerate(sorted([0.0, *(r.uniform(0, dur) for _ in range(r.randint(0, 3)))]))]
            if kind in ("maxim", "chap"): c["text"] = c["title"] = "a few words"
            if kind == "chap": chap_last[cid] = t + r.uniform(0, 3)
            cards.append(c); secs.append(round(t, 2))
            t += dur + (1.05 if kind == "scene" else 0.06) + r.choice([0.0, 0.0, r.uniform(0, 6)])
            if r.random() < 0.2: spans.append(t + 0.4); t += 12.0  # a cited page between two cards, its first mark up to 2 s in
        windows = []
        for a in spans:
            w = len(secs); secs += [round(a + 0.5 * k, 2) for k in range(20)]
            windows.append({"id": f"w{w}", "word": w, "marks": [{"word": w + r.randint(0, 4)}], "end_word": w + 19})
        return cards, secs, windows, chap_last

    def held(self, seed: int) -> None:
        cards, secs, windows, chap_last = self.film(random.Random(seed))
        plan, first = copy.deepcopy(cards), [secs[w["word"]] for w in windows]
        try: leads, _ = scene_fit.hold(cards, list(range(len(cards))), lambda w: secs[w], windows, 0.0, chap_last)
        except SystemExit as e: self.fail(f"film {seed}: every card has its planned time, and yet: {e}")
        at = [secs[i] + leads.get(c["id"], 0.0) for i, c in enumerate(cards)]
        for i, (c, p) in enumerate(zip(cards, plan, strict=True)):
            what = f"film {seed}, card {c['id']} ({c['type']}): {p['dur']} -> {c['dur']} s, from {secs[i]} at {at[i]:.2f}"
            self.assertGreaterEqual(at[i], secs[i] - 1e-6, what)
            self.assertGreaterEqual(c["dur"], min(p["dur"], film_check.reading_need(p)) - 0.03, what)  # never under what it takes to read it
            if c["type"] == "scene": self.assertGreaterEqual(c["dur"], min(p["dur"], scene_fit.finished(c)) - 0.03, what)  # and drawn to its end
            if i + 1 < len(cards): self.assertLessEqual(at[i] + c["dur"], at[i + 1] - 0.05 + 0.03, what + ": over the next card")
            for w, a in zip(windows, first, strict=True):
                if secs[i] < a: self.assertLessEqual(at[i] + c["dur"], secs[w["word"]] + 0.03, what + ": over a cited page")
                self.assertLessEqual(w["word"], w["marks"][0]["word"])
            free = all(x["type"] == "scene" for x in cards[i:]) and not any(a > secs[i] for a in first)
            if free: self.assertGreaterEqual(c["dur"], scene_fit.finished(c) + film_check.SCENE_HOLD - 0.03, what + ": gone although it could stay")

    def test_every_card_keeps_its_time_whatever_the_order(self):
        for seed in range(int(os.environ.get("VP_FUZZ", "3000"))): self.held(seed)

    def test_the_two_films_of_the_review(self):
        cards = [scene("a", 10.0, [0.0, 9.9]), scene("b", 2.5, [0.0]), scene("c", 4.0, [0.0])]  # stopped, with room for all
        scene_fit.hold(cards, [0, 1, 2], lambda w: [0.0, 10.0, 12.5][w], [], 0.0, {})
        self.assertGreaterEqual(cards[1]["dur"], 2.5); self.assertGreaterEqual(cards[2]["dur"], 4.0)

    def test_a_card_without_any_time_stops_the_film(self):
        cards = [scene("a", 0.5, [0.0]), {"id": "b", "type": "maxim", "dur": 3.0, "text": "x"}]  # a quote wants 1.05 s of face before it
        with self.assertRaises(SystemExit) as e: scene_fit.hold(cards, [0, 1], lambda w: [0.0, 0.8][w], [], 0.0, {})
        self.assertIn("(b)", str(e.exception))


class Fit(unittest.TestCase):
    """fit(): the whole film's cards against the time they have in the cut"""

    def fitted(self, cards: list[dict], at: list[float]) -> list[str]:
        with tempfile.TemporaryDirectory() as d:
            edl = Path(d) / "edl.json"; edl.write_text(json.dumps({"overlays": [{"id": c["id"], "at": t, "dur": c["dur"]} for c, t in zip(cards, at, strict=True)]}))
            return scene_fit.fit(cards, edl)

    def test_before_the_cut_nothing_changes(self):
        a = scene("a", 2.0, [0.0])
        self.assertEqual((scene_fit.fit([a], Path("/no/edl.json")), a["dur"]), (["fit: no EDL yet (pass 1)"], 2.0))

    def test_a_card_is_held_until_it_is_read_as_far_as_the_next_one_lets_it(self):
        a, b, c = scene("a", 3.0, [0.0]), {"id": "tag", "type": "lower", "dur": 2.0, "text": "x"}, scene("c", 3.0, [0.0])
        log = self.fitted([a, b, c], [0.0, 2.0, 5.0])  # the small tag at 2 s covers nothing, the card at 5 s does
        self.assertEqual((a["dur"], b["dur"], c["dur"]), (5.0, 2.0, 6.0))  # 4.95, then joined to the next screen
        self.assertTrue(any(x.startswith("read a: 3.00 -> 4.95") for x in log), log)

    def test_a_piece_that_comes_too_late_to_be_seen_comes_earlier_and_a_hopeless_one_stays(self):
        a, b = scene("a", 6.0, [0.0, 4.0]), scene("b", 6.0, [0.0])
        self.fitted([a, b], [0.0, 6.05])
        self.assertAlmostEqual(a["els"][1]["at"], 2.95, places=2)  # 3.05 s before its card ends
        a, b = scene("a", 6.0, [0.0, 5.0]), scene("b", 6.0, [0.0])
        self.fitted([a, b], [0.0, 6.05]); self.assertEqual(a["els"][1]["at"], 5.0)  # more than 1.2 s before its word: not moved

    def test_two_screens_with_less_than_three_seconds_of_face_between_them_become_one_block(self):
        a, b = {"id": "a", "type": "slide", "dur": 6.0, "html": "x"}, {"id": "b", "type": "slide", "dur": 6.0, "html": "x"}
        self.fitted([a, b], [0.0, 8.0]); self.assertEqual(a["dur"], 8.0)
        a["dur"] = 6.0; tail = scene("z", 6.0, [0.0]); tail["layout"] = "side"  # a long film: few blocks a minute, so four seconds of face stay
        self.fitted([a, b, tail], [0.0, 10.0, 400.0]); self.assertEqual(a["dur"], 6.0)


class Emph(unittest.TestCase):
    """emph(): a word he leans on brings the face closer, where the full face is on the screen"""

    def zooms(self, texts: list[str], ovs: list[dict] | None = None, specs: list[dict] | None = None, beats: tuple[int, ...] = ()) -> list[int]:
        """the words that get one, a word every 2 s"""
        words = [{"text": t} for t in texts]
        with tempfile.TemporaryDirectory() as d:
            edl = Path(d) / "edl.json"; edl.write_text(json.dumps({"overlays": ovs or []}))
            out = scene_fit.emph(specs or [], edl, words, lambda w: 2.0 * w, [[0, len(texts) - 1]], [{"word": b} for b in beats])
        self.assertTrue(all(x["amt"] == 0.12 for x in out)); return [x["word"] for x in out]

    def test_a_sentence_start_or_a_beat_gets_one_five_and_a_half_seconds_apart(self):
        self.assertEqual(self.zooms(["a.", "b", "c.", "d", "e", "f"]), [1])  # word 3 (6 s) comes 4 s after word 1 (2 s)
        self.assertEqual(self.zooms(["a.", "b", "c", "d.", "e", "f"]), [1, 4])
        self.assertEqual(self.zooms(["a", "b", "c", "d"], beats=(2,)), [2])

    def test_none_under_a_separate_screen(self):
        slide = {"id": "s", "type": "slide"}
        self.assertEqual(self.zooms(["a.", "b", "c", "d.", "e"], [{"id": "s", "at": 1.0, "dur": 3.0}], [slide]), [4])
        self.assertEqual(self.zooms(["a.", "b", "c", "d.", "e"], [{"id": "s", "at": 1.0, "dur": 3.0}], [{"id": "s", "type": "lower"}]), [1, 4])  # a small tag hides no face

    def test_before_the_cut_none(self):
        self.assertEqual(scene_fit.emph([], Path("/no/edl.json"), [], float, [], []), [])


class SharedNumbers(unittest.TestCase):
    def test_the_tool_holds_to_the_numbers_of_the_checklist(self):
        """typed twice, a changed checklist would leave the tool building cards the check refuses"""
        import json
        items = {i["id"]: i for i in json.loads(film_check.CHECKLIST.read_text())["items"]}
        self.assertAlmostEqual(scene_fit.FACE_MIN, items["short.speaker_back"]["value"] + 0.05)
        self.assertEqual(scene_fit.SHORT_SCENE_MIN, items["short.reading"]["args"]["scene_min"])
        self.assertEqual((items["long.speaker_back"]["value"], items["long.screen_switches"]["value"]), (3, 1.5))  # scene_fit.fit starts from these


def acting(cid: str, dur: float, acts: list[float]) -> dict:
    """a scene of one prop on from the card's start that acts at these card seconds (each act 0.4 s long, "d")"""
    return {"id": cid, "type": "scene", "dur": dur, "els": [{"id": "e0", "k": "prop", "at": 0.0, "acts": [{"do": "a", "at": t, "d": 0.4} for t in acts]}]}


def web(cid: str, dur: float) -> dict:
    return {"id": cid, "type": "web", "dur": dur}


def thought(card: str, piece: str, w0: int, w1: int) -> dict:
    return {"card": card, "pieces": [piece], "w": [w0, w1]}


def held(sp: dict) -> float:
    """what film_check.scene_hold measures: the card whole after its last drawing move"""
    return sp["dur"] - film_check.scene_last_in(sp)


class HoldShortTest(unittest.TestCase):
    """scene_fit.hold_short (2026-12-14: every short of a series failed short.scene_hold; hold() as it is broke the face beat,
    the last sentence, the panel moves and the next card's sync)"""

    def test_the_next_card_waits_and_keeps_its_film_seconds(self):
        # "a" drawn to 4.2 s of a 4.61 s card (its last act 3.8-4.2 s: finished 0.4 s before it went), "b" back to back after it
        a, b = acting("a", 4.61, [1.0, 3.8]), scene("b", 9.0, [0.05, 3.5, 4.5])
        # 10 s into the film: the attention reset (4-5 s) is its own test
        t = {10: 10.12, 20: 14.73} | {20 + k: 14.73 + 0.6 * k for k in range(1, 12)}
        leads, log = scene_fit.hold_short([a, b], [10, 20], t.__getitem__, -0.12, 100.0, [thought("b", "e1", 20, 31)])
        self.assertGreaterEqual(held(a), film_check.SCENE_HOLD - 0.05)
        self.assertTrue(all(a["dur"] - e["at"] >= 3.0 for e in a["els"]))  # every piece up >= 3 s
        later = leads["b"] + 0.12
        self.assertGreater(later, 2.0)
        self.assertAlmostEqual(b["els"][1]["at"], 3.5 - later, places=2)  # its piece keeps its film second
        self.assertFalse([x for x in log if x.startswith("HOLD SHORT")], log)

    def test_a_face_beat_stays_when_the_next_card_cannot_move(self):
        # a web page 1.5 s after the card: the card may grow into the face beat only up to FACE_MIN before the page
        a = scene("a", 5.0, [0.05, 3.0])
        leads, log = scene_fit.hold_short([a, web("page", 5.0)], [1, 2], {1: 0.12, 2: 6.62}.__getitem__, -0.12, 100.0, [])
        self.assertEqual(leads, {})
        self.assertGreaterEqual(6.5 - a["dur"], scene_fit.FACE_MIN - 1e-6)
        self.assertTrue(any(x.startswith("HOLD SHORT a") and "web card" in x for x in log), log)

    def test_a_card_that_fits_up_to_the_next_is_joined_to_it(self):
        # a 0.5 s face beat that cannot stay 0.8 s: the card runs on to the page (a shorter face beat only flickers)
        a = acting("a", 3.5, [3.0])  # finished 3.4 s: needs 5.86 s, the page comes at 5.9 s
        _, log = scene_fit.hold_short([a, web("page", 5.0)], [1, 2], {1: 0.12, 2: 6.02}.__getitem__, -0.12, 100.0, [])
        self.assertAlmostEqual(a["dur"], 5.95, places=2)
        self.assertTrue(any("joined to page" in x for x in log), log)

    def test_nothing_goes_over_the_last_sentence(self):
        a = scene("a", 3.5, [0.05, 2.5])
        end = {"id": "endc", "type": "end", "dur": 2.0}
        _, log = scene_fit.hold_short([a, end], [1, "END"], {1: 0.12}.__getitem__, -0.12, 3.6, [])
        self.assertLessEqual(a["dur"], 3.6 + scene_fit.LAST_FACE + 1e-6)
        self.assertTrue(any("last sentence" in x for x in log), log)

    def test_a_panel_is_not_held_still_longer_than_its_moves_allow(self):
        # a 5 s card whose last piece lands at 3.0 s: held to 6.05 s it would stand still > 3 s (short.panel_moves)
        a = scene("a", 5.0, [0.05, 3.0])
        _, log = scene_fit.hold_short([a, web("page", 5.0)], [1, 2], {1: 0.12, 2: 30.0}.__getitem__, -0.12, 100.0, [])
        self.assertLessEqual(a["dur"], scene_fit.panel_last(a) + scene_fit.PANEL_EVERY + 1e-6)
        self.assertTrue(any("panel still" in x for x in log), log)

    def test_the_next_card_moves_only_while_its_pieces_stay_on_their_words(self):
        # b's piece draws words said in its first 0.3 s: a later start would put them before the card (no card second)
        a, b = scene("a", 3.0, [0.05, 2.9]), scene("b", 6.0, [0.05, 2.0])
        t = {1: 0.12, 2: 3.05, 21: 3.15, 22: 3.35}
        leads, log = scene_fit.hold_short([a, b], [1, 2], t.__getitem__, -0.12, 100.0, [thought("b", "e0", 21, 22)])
        self.assertLessEqual(leads["b"] + 0.12, 3.35 - 2.93 + 1e-6)  # not past its last word (3.35 s; it came at 2.93 s)
        self.assertTrue(any("b.e0 would come in after its words" in x for x in log), log)

    def test_the_attention_reset_is_kept(self):
        # b's start is the only picture event 4-5 s in (short.attention_reset): it may not move past 5 s for a's hold
        a, b = scene("a", 4.4, [0.0, 2.4]), scene("b", 6.0, [0.05])
        t = {1: 0.12, 2: 4.52}
        leads, log = scene_fit.hold_short([a, b], [1, 2], t.__getitem__, -0.12, 100.0, [])
        self.assertLessEqual(4.4 + leads.get("b", -0.12) + 0.12, 5.0 + 1e-6)
        self.assertTrue(any("attention reset" in x for x in log), log)

    def test_a_web_card_is_never_moved(self):
        a = scene("a", 2.0, [0.05, 1.5])
        leads, _ = scene_fit.hold_short([a, web("page", 5.0)], [1, 2], {1: 0.12, 2: 2.17}.__getitem__, -0.12, 100.0, [])
        self.assertNotIn("page", leads)

    def test_every_piece_stays_up_3_s_with_room_for_the_cut(self):
        # film_check.scene_hold fails a piece up < 3.0 s: the short's gate length keeps PIECE_UP (3.05), not 3.01 (a
        # piece planned for 3.0 s failed at 2.97)
        self.assertGreater(scene_fit.gate_len(scene("a", 4.0, [0.05, 3.08])) - 3.08, 3.02)

    def test_the_last_sentence_word_is_after_the_last_full_stop_kept(self):
        words = [{"text": t} for t in ("Jest", "tak.", "A", "potem", "nie.", "Więc", "koniec")]
        self.assertEqual(scene_fit.last_sentence_word(words, [(0, 1), (2, 4), (5, 6)]), 5)
        self.assertEqual(scene_fit.last_sentence_word(words, [(0, 3)]), 2)  # "nie." is cut: the last kept stop is "tak."


if __name__ == "__main__":
    unittest.main()
