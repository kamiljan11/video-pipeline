"""short.no_behind (K167): no words behind the head of the speaker, in shorts as in the long"""
import json
import unittest
from pathlib import Path

import film_check

ROOT = Path(__file__).resolve().parents[1]


class ShortNoBehindTest(unittest.TestCase):
    def test_the_shorts_have_the_gate_and_it_cannot_be_skipped(self):
        items = {x["id"]: x for x in json.loads((ROOT / "style/checklist.json").read_text())["items"]}
        item = items["short.no_behind"]
        self.assertEqual((item["fmt"], item["metric"]), ("short", "no_behind"))
        self.assertIn("no_skip", item)

    def test_a_text_card_behind_him_fails_a_drawing_passes(self):
        def run(behind):
            film = film_check.Film.__new__(film_check.Film)  # the two fields no_behind reads, no work dir
            film.ovs = [{"id": "c1", "at": 3.0, "dur": 2.0}]
            film.specs = {"c1": {"id": "c1", "type": "float", "behind": behind}}
            return film.no_behind()
        self.assertFalse(run({"edl": "edl.json"})[0])
        self.assertTrue(run({"edl": "edl.json", "drawing": True})[0])


if __name__ == "__main__":
    unittest.main()
