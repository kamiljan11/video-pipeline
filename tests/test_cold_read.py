"""cold_read.py: texts read without the film's context, bound by sha (Kamil 2026-12-06)."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cold_read as R


class ColdReadTest(unittest.TestCase):
    def setUp(self):
        self.was = os.environ.pop(R.OFF_ENV, None)  # other test modules switch it off at import: give it back after
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name)
        (self.d / "grafika.json").write_text(json.dumps({"type": "quote", "title": "AI robi pół listy", "quote": "Wypisz każdy punkt.",
                                                         "items": [{"h": "Najpierw:", "t": "porcje."}]}))
        (self.d / "linkedin.json").write_text(json.dumps({"text": "Daj AI długą listę naraz.\n\nReszta."}))

    def tearDown(self):
        self.t.cleanup()
        if self.was is not None: os.environ[R.OFF_ENV] = self.was

    def test_units_of_a_post_and_of_a_carousel(self):
        self.assertEqual(R.units(self.d), [{"id": "graphic", "text": "AI robi pół listy Wypisz każdy punkt. Najpierw: porcje."},
                                           {"id": "line1", "text": "Daj AI długą listę naraz."}])
        (self.d / "carousel.json").write_text(json.dumps({"slides": [{"type": "hook", "title": "7 miejsc"}, {"type": "step", "num": "1", "head": "Zmyśla", "prompt": "Podaj cytat"}]}))
        self.assertEqual([u["text"] for u in R.units(self.d)][:2], ["7 miejsc", "1 Zmyśla Podaj cytat"])

    def test_a_table_graphic_is_read_with_every_word_it_shows(self):
        (self.d / "grafika.json").write_text(json.dumps({"type": "table", "title": "T", "head": ["Przed", "Po"], "rows": [["porcje", "kawałki"]],
                                                         "note": "Nota", "unit": "%", "items": [{"label": "x", "value": 40}]}))
        self.assertEqual(R.units(self.d)[0]["text"], "T Nota Przed Po porcje kawałki x 40%")

    def test_a_bad_shape_is_a_named_problem_not_a_traceback(self):
        (self.d / "cold_read.json").write_text("[]")
        self.assertIn("record it", R.problems(self.d)[0])
        (self.d / "carousel.json").write_text(json.dumps({"slides": ["x"]}))
        self.assertIn("cannot be read", R.problems(self.d)[0])

    def test_check_of_a_folder_with_nothing_to_read_fails(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(R.main(["check", t]), 1)

    def test_no_read_stale_read_and_an_unclear_unit_are_problems(self):
        self.assertTrue(R.problems(self.d)[0].startswith("no cold_read.json"))
        R.record(self.d, [{"id": "graphic", "clear": False, "reader_says": "nie wiem, co znaczy 'porcje'"},
                          {"id": "line1", "clear": True, "reader_says": "AI nie robi całej listy"}])
        self.assertEqual(R.problems(self.d), ['cold read: a reader without context did not get graphic ("nie wiem, co znaczy \'porcje\'")'])
        g = json.loads((self.d / "grafika.json").read_text())
        g["items"][0]["t"] = "dziel listę na porcje po kilka punktów."
        (self.d / "grafika.json").write_text(json.dumps(g))
        self.assertIn("stale", R.problems(self.d)[0])
        R.record(self.d, [{"id": "graphic", "clear": True, "reader_says": "dzielić listę i kazać wypisać punkty"},
                          {"id": "line1", "clear": True, "reader_says": "AI nie robi całej listy"}])
        self.assertEqual(R.problems(self.d), [])

    def test_record_needs_every_unit_and_what_the_reader_understood(self):
        with self.assertRaises(ValueError): R.record(self.d, [{"id": "graphic", "clear": True, "reader_says": "x"}])
        with self.assertRaises(ValueError): R.record(self.d, [{"id": "graphic", "clear": True, "reader_says": ""}, {"id": "line1", "clear": True, "reader_says": "y"}])

    def test_off_switch_for_other_checks_fixtures(self):
        os.environ[R.OFF_ENV] = "off"
        self.assertEqual(R.problems(self.d), [])
        os.environ.pop(R.OFF_ENV)


if __name__ == "__main__":
    unittest.main()
