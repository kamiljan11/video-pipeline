"""meme_ledger.py: the next film picks other meme templates (Kamil 2026-11-22 "te same memy ciagle")."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import meme_ledger as ml

SPECS = {"m1": {"type": "meme", "meme": "drake"}, "m2": {"type": "sticker", "meme": "change_my_mind"},
         "t1": {"type": "sticker", "meme": "drake", "toon": "cat"}, "k1": {"type": "kw", "text": "x"}}


class Ledger(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()); self.led = self.d / "meme_ledger.json"

    def film(self, name: str, memes: list[str]) -> Path:
        w = self.d / name; w.mkdir(); e = w / "edl_long.json"
        ml.record(e, name, memes, self.led)
        return w

    def test_used_takes_meme_cards_only_and_keeps_repeats(self):
        gfx = [{"id": "m1"}, {"id": "k1"}, {"id": "m2"}, {"id": "t1"}, {"id": "m1"}]
        self.assertEqual(ml.used(gfx, SPECS), ["drake", "change_my_mind", "drake"])  # a toon is our own drawing

    def test_a_template_of_a_recent_film_or_twice_in_one_film_is_named(self):
        self.film("a", ["drake"]); self.film("b", ["always_has_been"])
        w = self.d / "new"; w.mkdir()
        bad = ml.problems(["drake", "drake", "distracted_boyfriend"], ml.recent(w, self.led))
        self.assertEqual(len(bad), 2)
        self.assertIn("twice", bad[0]); self.assertIn("'drake' was in a", bad[1])
        self.assertEqual(ml.problems(["distracted_boyfriend"], ml.recent(w, self.led)), [])

    def test_only_the_last_films_count_and_the_own_folder_does_not(self):
        import time
        for i, m in enumerate(["drake", "a1", "a2", "a3"]):
            self.film(f"f{i}", [m]); time.sleep(1.01)  # entries keep second stamps
        seen = ml.recent(self.d / "f3", self.led, n=3)  # f3 is this film's own folder (its long and shorts)
        self.assertEqual(set(seen), {"drake", "a1", "a2"})
        self.assertNotIn("drake", ml.recent(self.d / "x", self.led, n=3))

    def test_a_fragment_test_writes_no_entry(self):
        w = self.d / "frag"; w.mkdir(); (w / "FRAGMENT.json").write_text("{}")
        ml.record(w / "edl_long.json", "frag", ["drake"], self.led)
        self.assertFalse(self.led.exists())

    def test_a_build_in_a_temp_folder_never_writes_the_real_ledger(self):
        before = ml.LEDGER.read_bytes() if ml.LEDGER.exists() else None
        w = self.d / "t"; w.mkdir(); ml.record(w / "edl_long.json", "t", ["drake"])
        self.assertEqual(ml.LEDGER.read_bytes() if ml.LEDGER.exists() else None, before)

    def test_the_entry_of_a_film_is_replaced_on_a_new_build(self):
        w = self.film("a", ["drake"]); ml.record(w / "edl_long.json", "a", ["always_has_been"], self.led)
        led = json.loads(self.led.read_text())
        self.assertEqual([v["memes"] for v in led.values()], [["always_has_been"]])

    def test_a_film_is_its_folder_not_its_entries(self):  # data review: a long + 5 shorts must not push films out
        import time
        self.film("old", ["drake"]); time.sleep(1.01)
        w = self.d / "busy"; w.mkdir()
        for i in range(5): ml.record(w / f"edl_s{i}.json", "busy", [f"b{i}"], self.led)
        seen = ml.recent(self.d / "new", self.led, n=2)
        self.assertIn("drake", seen); self.assertIn("b4", seen)

    def test_a_broken_ledger_is_named(self):
        self.led.write_text("{not json")
        with self.assertRaises(ValueError) as c: ml.recent(self.d / "x", self.led)
        self.assertIn("_to_delete", str(c.exception))
        self.led.write_text("[]")
        with self.assertRaises(TypeError): ml.recent(self.d / "x", self.led)


if __name__ == "__main__":
    unittest.main()
