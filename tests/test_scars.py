"""docs/SCARS.md: every fault names a check that exists."""
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


class Scars(unittest.TestCase):
    def test_every_row_names_an_existing_check_and_a_date(self):
        rows = [line for line in (REPO / "docs/SCARS.md").read_text(encoding="utf-8").splitlines()
                if line.startswith("|") and not re.match(r"\| (what happened|---)|\|---", line)]
        self.assertTrue(rows)
        for row in rows:
            cells = [c.strip() for c in row.strip("|").split("|")]
            self.assertEqual(len(cells), 3, row)
            files = re.findall(r"`([\w./-]+\.(?:py|mjs|sh|yml))`", cells[1])
            self.assertTrue(files, f"no check named: {row}")
            for f in files:
                self.assertTrue((REPO / f).is_file(), f"{f} does not exist: {row}")
            self.assertRegex(cells[2], r"^\d{4}-\d{2}-\d{2}$")


if __name__ == "__main__":
    unittest.main()
