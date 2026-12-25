"""music/brief.py: a style card -> the ACE request; lint() names a weak caption (Kamil 2026-12-13 S1: "styl muzyki mega slaby")."""
from __future__ import annotations

import importlib.util
import unittest
import unittest.mock
from pathlib import Path

MUSIC = Path(__file__).resolve().parent.parent / "music"
def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, MUSIC / f"{name}.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


brief, ace_bed = _load("brief"), _load("ace_bed")

S1_OLD = "soft warm synth pads, slow, no rhythm, no melody up front, calm and slightly curious, quiet background for talking"


class BriefTest(unittest.TestCase):
    def test_s1_old_caption_is_named_weak(self):
        bad = brief.lint(S1_OLD)
        self.assertTrue(any("drone" in b for b in bad)); self.assertTrue(any("instrument" in b for b in bad))
        self.assertTrue(any("BPM/key" in b for b in brief.lint("lo-fi, piano, drums, instrumental, 90 BPM, A minor")))

    def test_every_card_builds_a_clean_ace_request(self):
        for cid, c in brief.cards().items():
            with self.subTest(card=cid):
                if c.get("verdict") in ("rejected", "unheard"):  # only what Kamil heard and accepted plays (2026-12-14)
                    with self.assertRaisesRegex(ValueError, "rejected by Kamil|never heard by Kamil"): brief.build(cid, 47)
                    continue
                r = brief.build(cid, 47)
                self.assertEqual(brief.lint(r["caption"]), [])
                self.assertTrue(c["bpm"][0] <= r["bpm"] <= c["bpm"][1]); self.assertIn(r["key"], c["keys"])
                req = ace_bed.request({**r, "tier": "xl-sft", "lm": "acestep-5Hz-lm-1.7B"}, 47)  # ace_bed accepts it
                # an accepted card plays the caption and the sections Kamil heard; a draft card gets the house structure
                self.assertEqual(req["structure"], c.get("structure") or brief.STRUCTURE["short"])
                self.assertEqual(brief.build(cid, 1200, "long")["structure"], c.get("structure") or brief.STRUCTURE["long"])
                if c.get("caption"): self.assertEqual(r["caption"], c["caption"])

    def test_kamils_verdicts_decide_what_plays(self):  # A/B 2026-12-14: T1, T2, T4, T5 fine, T3 "chaotyczny ale ok", T6 "korpo"
        v = {cid: c.get("verdict") for cid, c in brief.cards().items()}
        self.assertEqual({k for k, x in v.items() if x == "accepted"}, {"tech_hiphop", "lofi_bright", "tech_pulse", "piano_beat", "lofi_focus"})
        self.assertEqual((v["jazz_hop"], v["perc_minimal"], v["corporate_lift"]), ("reserve", "rejected", "rejected"))
        self.assertNotIn(None, v.values())  # a card without a verdict is a card nobody decided on

    def test_the_never_list_names_what_a_caption_asks_for_not_what_it_rules_out(self):  # NOTES_LOG 191
        self.assertEqual(brief.lint(brief.cards()["tech_hiphop"]["caption"]), [])  # "no pads, no choir, no organ" rules them out
        for cap, word in (("church organ and piano, soft drums, slow hymn", "organ"), ("bright corporate pop, piano, claps, drums", "corporate"),
                          ("ambient pads, piano, soft drums", "pads"), ("cinematic strings, piano, drums", "strings")):
            self.assertTrue(any(repr(word) in b and "never-list" in b for b in brief.lint(cap)), (cap, brief.lint(cap)))

    def test_every_card_has_mood_tags_from_the_closed_list(self):  # NOTES_LOG 214: the style follows the mood of the film
        vocab = brief.mood_words(); self.assertTrue(vocab)
        for cid, c in brief.cards().items():
            self.assertTrue(c.get("tags"), cid); self.assertLessEqual(set(c["tags"]), vocab, cid)

    def test_the_style_must_be_justified_by_the_film(self):
        ok = {"style_reason": "A tech cautionary story: modern tech hip hop gives the AI feel with a steady head-nod rhythm.", "mood": ["tech", "rhythmic"]}
        self.assertEqual(brief.reason_problems(ok, "tech_hiphop"), [])
        self.assertEqual(brief.reason_problems(ok, ["tech_hiphop", "tech_pulse"]), [])
        self.assertTrue(any("no \"music_brief\"" in b for b in brief.reason_problems(None, "tech_hiphop")))  # no brief
        self.assertTrue(any("style_reason" in b for b in brief.reason_problems({**ok, "style_reason": "fits"}, "tech_hiphop")))  # no real reason
        self.assertTrue(any("style_reason" in b for b in brief.reason_problems({"mood": ["tech"]}, "tech_hiphop")))
        self.assertTrue(any("music_brief.mood" in b for b in brief.reason_problems({**ok, "mood": []}, "tech_hiphop")))
        self.assertTrue(any("unknown tag" in b for b in brief.reason_problems({**ok, "mood": ["tech", "spooky"]}, "tech_hiphop")))
        bad = brief.reason_problems(ok, "lofi_focus")  # calm/reflective lo-fi for a tech/rhythmic film: no shared tag
        self.assertTrue(any("shares no mood tag" in b for b in bad), bad)
        self.assertTrue(any("'lofi_focus'" in b for b in brief.reason_problems(ok, ["tech_hiphop", "lofi_focus"])))  # every card of a list
        self.assertEqual(brief.reason_problems(ok, None), [])  # a raw caption has no card to match: reason and mood still count

    def test_a_long_names_several_cards_one_style_per_part(self):  # Kamil 2026-12-14: T1, T2, T5, T4 across the long
        ids = ["tech_hiphop", "lofi_bright", "tech_pulse", "piano_beat"]
        eng = brief.resolve({"name": "ace", "card": ids, "seed": 21}, 1621, {})
        self.assertEqual([x["caption"] for x in eng["sections"]], [brief.cards()[i]["caption"] for i in ids])
        ps = ace_bed.parts(ace_bed.request(eng, 1621))
        self.assertEqual([(p["seconds"], p["seed"], p["bpm"]) for p in ps], [(420.0, 21, 94), (420.0, 22, 88), (420.0, 23, 112), (420.0, 24, 96)])
        self.assertEqual(ace_bed.joins(ps), [417.0, 831.0, 1245.0])
        self.assertGreaterEqual(sum(p["seconds"] for p in ps) - 3 * ace_bed.XFADE_S, 1621)  # the stitched bed covers the film
        self.assertEqual(len(ace_bed.parts(ace_bed.request(brief.resolve({"name": "ace", "card": ids[:2]}, 400, {}), 400))), 1)  # too short to change style
        for bad in (["tech_hiphop"], ["tech_hiphop", "tech_hiphop"], ["tech_hiphop", "perc_minimal"], ["tech_hiphop", 3]):
            with self.assertRaises(ValueError): brief.resolve({"name": "ace", "card": bad}, 1621, {})

    def test_tempo_follows_the_talker_and_bad_cards_are_named(self):
        lo, hi = brief.cards()["tech_pulse"]["bpm"]
        self.assertEqual(brief.build("tech_pulse", 47, wpm=180)["bpm"], hi)
        self.assertEqual(brief.build("tech_pulse", 47, wpm=130)["bpm"], lo)
        with self.assertRaises(ValueError):
            brief.build("polka", 47)


    def test_the_gate_and_the_bed_resolve_a_card_the_same_way(self):  # pg-review 2026-12-13 data
        edl = {"music_wpm": 180, "music_format": "short"}
        eng = {"name": "ace", "card": "lofi_focus", "seed": 4, "tier": "xl-sft", "caption": "ignored"}
        r = brief.resolve(eng, 47, edl)
        self.assertEqual(r["bpm"], brief.cards()["lofi_focus"]["bpm"][1]); self.assertEqual(r["tier"], "xl-sft")
        self.assertNotEqual(r["caption"], "ignored"); self.assertIs(brief.resolve({"caption": "x"}, 47, edl)["caption"], "x")

    def test_a_card_gets_the_engine_kamil_picked_unless_the_plan_says_otherwise(self):  # Kamil 2026-12-13 A/B #11
        r = brief.resolve({"name": "ace", "card": "tech_pulse"}, 47, {})
        self.assertEqual((r["tier"], r["lm"], r["device"], r["steps"]), ("xl-sft", "acestep-5Hz-lm-1.7B", "gpu", 32))
        self.assertEqual(ace_bed.request(r, 47)["steps"], 32)
        self.assertEqual(brief.resolve({"name": "ace", "card": "tech_pulse", "device": "cpu"}, 47, {})["device"], "cpu")
        for bad in (0, 3, 101, True, 2.5):  # pg-review 2026-12-13 ops: the steps check named, not passed through
            with self.assertRaises(ValueError): ace_bed.request({**r, "steps": bad}, 47)
        doc = {**brief.cards_doc(), "engine_default": {"devic": "gpu"}}  # a typo is named, not silently the CPU
        with unittest.mock.patch.object(brief, "cards_doc", return_value=doc), self.assertRaises(ValueError):
            brief.resolve({"name": "ace", "card": "tech_pulse"}, 47, {})


if __name__ == "__main__":
    unittest.main()
