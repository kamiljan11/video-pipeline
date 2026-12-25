"""publish_post.py writes a post into both kinds of site: one that builds its sitemap from the posts, and the older one with lists of its own."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import publish_post as pp

ENTRY = '  {"slug": "klon-ai"},'
LISTED = 'const PAGES = [\n  "/blog/old-post",\n];\n'
COUNTED = 'import { postsOut, today } from "../src/server/blog.server";\nconst PAGES = [\n  "/blog",\n  ...postsOut(today()).map((p) => `/blog/${p.slug}`),\n];\n'
SITEMAP = "<urlset>\n</urlset>\n"


class WritePost(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.site = Path(folder.name)
        self.put(pp.POSTS, f"{pp.ANCHOR}\n];\n")
        self.put(pp.OG_SPEC, COUNTED)

    def put(self, rel: str, text: str) -> None:
        (self.site / rel).parent.mkdir(parents=True, exist_ok=True)
        (self.site / rel).write_text(text, encoding="utf-8")

    def read(self, rel: str) -> str:
        return (self.site / rel).read_text(encoding="utf-8")

    def write(self) -> None:
        pp.write_post({"slug": "klon-ai", "date": "2027-01-14"}, self.site, self.site, [], ENTRY)

    def test_site_that_builds_its_lists_gets_only_the_post(self) -> None:
        self.write()
        self.assertIn(ENTRY, self.read(pp.POSTS))
        self.assertFalse((self.site / pp.SITEMAP).exists())
        self.assertEqual(self.read(pp.OG_SPEC), COUNTED)

    def test_older_site_gets_its_line_in_both_lists(self) -> None:
        self.put(pp.OG_SPEC, LISTED)
        self.put(pp.SITEMAP, SITEMAP)
        self.write()
        self.assertIn("https://kamiljan.com/blog/klon-ai</loc>", self.read(pp.SITEMAP))
        self.assertIn('"/blog/klon-ai",', self.read(pp.OG_SPEC))

    def test_a_list_that_is_neither_still_stops(self) -> None:
        self.put(pp.OG_SPEC, "const PAGES = [];\n")
        with self.assertRaisesRegex(SystemExit, "page list"):
            self.write()

    def test_a_missing_list_of_previews_is_not_swallowed(self) -> None:
        (self.site / pp.OG_SPEC).unlink()
        with self.assertRaises(FileNotFoundError):
            self.write()


if __name__ == "__main__":
    unittest.main()
