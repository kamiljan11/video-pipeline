"""out.content_yield (K166): every stretch of a long over 200 words is in a post, in a short or skipped with a reason"""
import json
import tempfile
import unittest
from pathlib import Path

import film_check

# the word ranges of a real long of 3065 words: its posts and its shorts
POSTS = ["0-270", "599-916", "965-1239", "810-884", "387-561", "2101-2219, 2726-2820", "2233-2344", "1569-1832", "271-386", "1315-1568"]
SHORTS = ["997-1123", "387-443 + 472-561", "2101-2219", "1124-1229", "1569-1700", "599-691", "0-79"]


def work(n: int, posts: list[str], shorts: list[str], skip: list[dict] | None = None) -> Path:
    d = Path(tempfile.mkdtemp(prefix="yield-"))
    (d / "base.cw.json").write_text(json.dumps({"transcription": [{"text": "x"}] * n}))
    (d / "plan_long.json").write_text(json.dumps({"words": "base.cw.json"}))
    body = {"items": [{"id": f"p{i}", "make": True, "words": w} for i, w in enumerate(posts)]}
    if skip is not None: body["yield_skip"] = skip
    (d / "posts.json").write_text(json.dumps(body))
    rows = "\n".join(f"| S{i + 1} | {w} (1-2) | t | p | s | candidate |" for i, w in enumerate(shorts))
    (d / "shorts_map.md").write_text("| # | words (s) | thought | payoff | source | status |\n|---|---|---|---|---|---|\n" + rows + "\n")
    return d


def run(d: Path) -> tuple[bool, str]:
    return film_check.Out(d, d / "out").content_yield()


class ContentYieldTest(unittest.TestCase):
    def test_three_stretches_nobody_used_are_named(self):
        ok, why = run(work(3065, POSTS, SHORTS))
        self.assertFalse(ok)
        for gap in ("1833-2100", "2345-2725", "2821-3064"): self.assertIn(gap, why)
        self.assertNotIn("1240-1314", why)  # 75 words: under the limit

    def test_new_posts_and_a_named_outro_close_it(self):
        skip = [{"words": "2821-3064", "why": "calculator walk-through and outro: the calculator link is in every post"}]
        ok, why = run(work(3065, POSTS + ["1833-2100", "2345-2725"], SHORTS, skip))
        self.assertTrue(ok, why)

    def test_a_skip_without_a_reason_does_not_count(self):
        ok, why = run(work(3065, POSTS + ["1833-2100", "2345-2725"], SHORTS, [{"words": "2821-3064", "why": " "}]))
        self.assertFalse(ok)
        self.assertIn("has no why", why)
        self.assertIn("2821-3064", why)

    def test_exactly_the_limit_passes(self):
        self.assertTrue(run(work(400, ["0-199"], []))[0])  # 200 unused words left, not over 200
        self.assertFalse(run(work(401, ["0-199"], []))[0])

    def test_no_words_file_fails(self):
        d = work(10, [], [])
        (d / "base.cw.json").unlink()
        self.assertFalse(run(d)[0])


if __name__ == "__main__":
    unittest.main()
