"""keeps_check.py: the list the cards are timed on is the list the cut keeps."""
import json
import tempfile
import unittest
from pathlib import Path

import keeps_check


def wd(gen: str, keeps: list) -> Path:
    d = Path(tempfile.mkdtemp())
    (d / "gen.py").write_text(gen)
    (d / "plan.json").write_text(json.dumps({"keeps": keeps}))
    return d


class KeepsCheckTest(unittest.TestCase):
    def test_same_words_pass_with_plan_times(self):
        self.assertEqual(keeps_check.main(wd("KEEPS = [(7921, 7926), (7938, 8012)]\n", [[7921, 7926, {"t0": 3244.05}], [7938, 8012]])), 0)

    def test_a_word_kept_in_the_plan_only_fails(self):
        self.assertEqual(keeps_check.main(wd("KEEPS = [(7921, 7926), (7939, 8012)]\n", [[7921, 7926], [7938, 8012]])), 1)

    def test_no_literal_keeps_is_not_checked(self):
        self.assertEqual(keeps_check.main(wd("KEEPS = make()\n", [[1, 2]])), 0)


if __name__ == "__main__":
    unittest.main()
