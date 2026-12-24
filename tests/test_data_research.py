"""The data research step: words that call for data get real numbers with their sources (data_research.py, NOTES_LOG 208).

  python3 -m unittest tests.test_data_research
"""
from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import data_research as D  # after the path insert: the scripts are not a package
import scene_map

# the koszt AI long, words 2533-2582 (Kamil 2026-12-14: "mowie ile taka osoba zarabia to moglbys zrobic research ... zamiast
# rysowac cos bez sensu byle rysowac to pisac jakies liczby oparte na roznych ofertach")
SAID = "źródła różnie podają ale w Polsce może to być 20 -30 tysięcy netto ale tak naprawdę różne są te źródła"
OLD_BARS = {"k": "bars", "id": "zrodla", "items": [{"label": "źródło 1: podaje → realnie", "v": 0.95, "b": 0.55, "text": ""},
                                                    {"label": "źródło 2: podaje → realnie", "v": 0.7, "b": 0.42, "text": ""},
                                                    {"label": "Twój próg podstawowy", "v": 0.35, "text": "do oszacowania"}]}
NEW_BARS = {"k": "bars", "id": "zrodla", "items": [{"label": "justjoin.it · B2B, średnia z ofert 2025", "v": 0.65, "text": "19 500 zł netto"},
                                                    {"label": "justjoin.it · etat, średnia z ofert 2025", "v": 0.547, "text": "16 400 zł brutto"},
                                                    {"label": "No Fluff Jobs · B2B, widełki 2024", "v": 0.897, "b": 0.6, "text": "18 000–26 900 zł netto"}]}
ITEM = {"id": "ai_pay", "found": [
    {"value": "19 500 zł netto", "what": "średnia z ofert AI/ML, B2B", "source": "justjoin.it", "url": "https://justjoin.it/salary-report/category-statistics",
     "period": "2025", "sample": "110 996 ofert", "quote": "PLN 19,500 under B2B arrangements", "checked": "2026-12-14"},
    {"value": "16 400 zł brutto", "what": "średnia z ofert AI/ML, etat", "source": "justjoin.it", "url": "https://justjoin.it/salary-report/category-statistics",
     "period": "2025", "sample": "110 996 ofert", "quote": "PLN 16,400 under employment contracts", "checked": "2026-12-14"},
    {"value": "18 000–26 900 zł netto", "what": "widełki ofert AI, B2B", "source": "No Fluff Jobs", "url": "https://bank.pl/coraz-wyzsze-zarobki-oferuja-firmy-specjalistom-ai/",
     "period": "I połowa 2024", "quote": "między 18 000 a 26 900 zł netto na B2B", "checked": "2026-12-14"}]}
R = {"ai_pay": ITEM}


class CueTest(unittest.TestCase):
    def test_what_calls_for_data(self):
        for s in (SAID, "jeżeli chodzi o takie średnie zarobki takich osób", "ile taka osoba zarabia", "według danych GUS", "statystyki mówią co innego"):
            self.assertIsNotNone(D.DATA_CUES.search(s), s)
        for s in ("w którym miesiącu AI zacznie na siebie zarabiać", "to kosztuje sto dolarów", "ile kosztuje sam abonament"):
            self.assertIsNone(D.DATA_CUES.search(s), s)


class ThoughtTest(unittest.TestCase):
    def test_the_real_scene_failed_and_the_researched_one_passes(self):
        b = {"w": [2533, 2582], "card": "ch9_zrodla", "pieces": ["zrodla"]}
        bad = D.thought_problem("thought 156", b, {"zrodla": OLD_BARS}, SAID, {})
        self.assertIn("the words call for data ('źródła różnie podają')", bad or "")
        # a research id alone is not enough: the scene must write what was found, each number with its source
        b["data"] = "ai_pay"
        bad = D.thought_problem("thought 156", b, {"zrodla": OLD_BARS}, SAID, R)
        self.assertIn("'19 500 zł netto' is not written", bad or "")
        self.assertIsNone(D.thought_problem("thought 156", b, {"zrodla": NEW_BARS}, SAID, R))
        nameless = copy.deepcopy(NEW_BARS); nameless["items"][2]["label"] = "trzecie źródło · B2B"
        self.assertIn("stands without its source 'No Fluff Jobs'", D.thought_problem("t", b, {"zrodla": nameless}, SAID, R) or "")
        self.assertIn("is not an item", D.thought_problem("t", {**b, "data": "nope"}, {"zrodla": NEW_BARS}, SAID, R) or "")
        # the scene may write the number shorter ("shown"): then that form is what must stand on the piece
        short = {"ai_pay": {"id": "ai_pay", "found": [{**f, "shown": sh} for f, sh in zip(ITEM["found"], ("19,5 tys. zł netto", "16,4 tys. zł brutto", "18–26,9 tys. zł netto"), strict=True)]}}
        self.assertIn("'19,5 tys. zł netto' is not written", D.thought_problem("t", b, {"zrodla": NEW_BARS}, SAID, short) or "")
        tys = copy.deepcopy(NEW_BARS)
        for it, sh in zip(tys["items"], ("19,5 tys. zł netto", "16,4 tys. zł brutto", "18–26,9 tys. zł netto"), strict=True): it["text"] = sh
        self.assertIsNone(D.thought_problem("t", b, {"zrodla": tys}, SAID, short))

    def test_words_that_only_sound_like_data(self):
        b = {"w": [1, 9], "card": "c", "pieces": [], "data": None, "data_why": "the headline of the same card"}
        self.assertIsNone(D.thought_problem("t", b, {}, SAID, {}))
        self.assertIsNone(D.thought_problem("t", {"w": [1, 9], "card": "c", "pieces": []}, {}, "AI zacznie na siebie zarabiać", {}))

    def test_research_that_is_not_finished(self):
        one = {"id": "x", "found": [ITEM["found"][0]]}
        self.assertIn("1 source site(s), 2 needed", "; ".join(D.item_problems(one)))
        no_sample = {"id": "x", "found": [{k: v for k, v in f.items() if k != "sample"} for f in ITEM["found"]]}
        self.assertIn("no finding states its sample", "; ".join(D.item_problems(no_sample)))
        bare = {"id": "x", "found": [{"value": "dużo", "source": "forum"}, ITEM["found"][2]]}
        self.assertIn("finding 0: no what, url, period, quote, checked", "; ".join(D.item_problems(bare)))
        self.assertEqual(D.item_problems(ITEM), [])
        b = {"w": [1, 9], "card": "c", "pieces": ["zrodla"], "data": "x"}
        self.assertIn("is not finished", D.thought_problem("t", b, {"zrodla": NEW_BARS}, SAID, {"x": one}) or "")


class SceneMapTest(unittest.TestCase):
    """the gate in the film's own check (scene_map.problems): a card thought and a thought said to the camera"""
    WORDS = (" źródła", " różnie", " podają", " ale", " w", " Polsce", " może", " to", " być", " dużo")

    def run_(self, thought, els, research=None):
        smap = {"thoughts": [{"w": [0, 9], "shape": "compare", "idea": "pay", "picture": "bars", "device": "comparison", **thought}]}
        specs = [{"id": "c", "type": "scene", "dur": 8.0, "els": els}]
        plan = {"gfx": [{"id": "c", "word": 0}]}
        bad, _ = scene_map.problems(smap, specs, plan, [k * 0.5 for k in range(10)], list(self.WORDS), None, research)
        return [x for x in bad if "data" in x or "research" in x]

    def test_a_card_and_a_face_thought(self):
        els = [{**NEW_BARS, "at": 0.0}]
        self.assertEqual(len(self.run_({"card": "c", "pieces": ["zrodla"]}, els)), 1)
        self.assertEqual(self.run_({"card": "c", "pieces": ["zrodla"], "data": "ai_pay"}, els, R), [])
        self.assertEqual(len(self.run_({"card": None}, [])), 1)  # said to the camera with nothing on screen
        self.assertEqual(self.run_({"card": None, "data": None, "data_why": "the numbers come on the next card"}, []), [])
        typo = self.run_({"card": None, "data": "ai_pya"}, [], R)  # a research id on a face thought: nothing would write it
        self.assertEqual(len(typo), 1); self.assertIn("said to the camera", typo[0])


class CliTest(unittest.TestCase):
    def test_need_lists_the_thoughts_that_wait(self):
        with tempfile.TemporaryDirectory() as d:
            w = Path(d)
            (w / "words.json").write_text(json.dumps({"transcription": [{"text": x, "offsets": {"from": k * 500, "to": k * 500 + 400}}
                                                                        for k, x in enumerate(SceneMapTest.WORDS)]}))
            (w / "scene_map.json").write_text(json.dumps({"thoughts": [{"w": [0, 9], "card": "c", "pieces": []}]}))
            (w / "plan.json").write_text(json.dumps({"words": "words.json", "scene_map": "scene_map.json"}))
            r = subprocess.run([sys.executable, str(ROOT / "data_research.py"), "need", str(w / "plan.json")], capture_output=True, text=True, check=False)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("1 thought(s) wait for research", r.stdout)
            (w / D.FILE).write_text(json.dumps({"items": [ITEM]}))
            r = subprocess.run([sys.executable, str(ROOT / "data_research.py"), "check", str(w / "plan.json")], capture_output=True, text=True, check=False)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class ReviewRound2Test(unittest.TestCase):
    """pg-review 2026-12-14 round 2"""

    def test_a_number_is_matched_whole_not_inside_another(self):
        it = {"found": [{"value": "500 zł", "source": "zus"}]}
        self.assertTrue(D.not_shown(it, [{"k": "text", "t": "Razem 1500 zł wg zus"}]))
        self.assertTrue(D.not_shown(it, [{"k": "text", "t": "500,5 zł wg zus"}]))
        self.assertEqual(D.not_shown(it, [{"k": "text", "t": "Razem 500 zł wg zus"}]), [])
        wide = {"found": [{"value": "18 000–26 900 zł", "source": "zus"}]}
        self.assertEqual(D.not_shown(wide, [{"k": "text", "t": "18 000–26 900 zł, zus"}]), [])

    def test_the_shorter_form_is_the_same_number(self):
        for value, shown in (("19 500 zł netto", "19,5 tys. zł"), ("19 500 zł", "20 tys. zł"), ("18 000–26 900 zł", "do 26,9 tys. zł"), ("1 200 000 osób", "1,2 mln"), ("12 000 zł", "12 tys. zł w 2025"), ("19 500 zł", "20 tys. zł/mies. (B2B)"), ("500 zł", "500zł"), ("19 500 zł", "20 tysięcy zł"), ("1 200 000", "1,2 miliona"), ("12 000 zł", "12 tys. zł (2025)"), ("3 mld", "3 miliardy")):
            self.assertTrue(D.same_number(value, shown), shown)
        for value, shown in (("5 000 zł", "15 tys. zł"), ("5 000 zł", "dużo"), ("19 500 zł", "19,5 zł"), ("19 500 zł", "20 mln zł"), ("19 500 zł", "20 tys. zł, czyli 2000 zł na rękę"), ("8 000 zł", "8 000 zł, w tym 2050 zł premii")):
            self.assertFalse(D.same_number(value, shown), shown)
        it = {"found": [{"value": "19 500 zł", "shown": "20 tys.", "source": "GUS"}]}
        for wrong in ({"t": "20 mln zł"}, {"t": "20 zł"}, {"t": "20 milionów zł"}, {"t": "20", "u": "mln zł"}, {"t": "20"}, {"t": "20", "u": "tys. zł", "v": "mln zł"}):
            self.assertTrue(D.not_shown(it, [{**wrong, "s": "GUS"}]), wrong)  # the same digits, another number
        self.assertTrue(D.not_shown({"found": [{"value": "20 zł", "source": "GUS"}]}, [{"t": "20", "u": "mln zł", "s": "GUS"}]))
        self.assertEqual(D.not_shown({"found": [{"value": "19 500 zł", "source": "GUS"}]}, [{"t": "Mediana: 19 500, 2025 r.", "s": "GUS"}]), [])
        self.assertEqual(D.not_shown(it, [{"t": "20 tysięcy zł", "s": "GUS"}]), [])
        self.assertEqual(D.not_shown(it, [{"t": "20 tys. zł", "s": "GUS"}]), [])
        self.assertEqual(D.not_shown(it, [{"t": "20", "u": "tys. zł", "s": "GUS"}]), [])  # the unit on its own label

    def test_a_finding_that_is_no_object_or_has_no_number_is_named(self):
        self.assertIn("not an object", D.not_shown({"found": ["x"]}, [])[0])
        self.assertIn("no number", D.not_shown({"found": [{"shown": "dużo", "source": "zus"}]}, [{"k": "text", "t": "dużo zus"}])[0])
        self.assertIn("list of objects", D.item_problems({"found": ["x"]})[0])

    def test_a_one_letter_data_why_does_not_waive_the_gate(self):
        said = "średnie zarobki programisty według źródeł"
        self.assertIsNotNone(D.DATA_CUES.search(said), "the test sentence must call for data")
        b = {"w": [1, 5], "data": None, "data_why": "x", "pieces": []}
        self.assertIsNotNone(D.thought_problem("t", b, {}, said, {}))
        b["data_why"] = "the words only sound like data: a figure of speech"
        self.assertIsNone(D.thought_problem("t", b, {}, said, {}))


if __name__ == "__main__":
    unittest.main()
