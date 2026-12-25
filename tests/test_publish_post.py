"""publish_post.py writes a post into both kinds of site: one that builds its sitemap from the posts, and the older one with lists of its own."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import publish_post as pp

ENTRY = '  {"slug": "klon-ai"},'
LISTED = 'const PAGES = [\n  "/blog/old-post",\n];\n'
COUNTED = 'import { postsOut, today } from "../src/server/blog.server";\nconst PAGES = [\n  "/blog",\n  ...postsOut(today()).map((p) => `/blog/${p.slug}`),\n];\n'
SITEMAP = "<urlset>\n</urlset>\n"


@pytest.fixture
def site(tmp_path: Path) -> Path:
    for rel, text in ((pp.POSTS, f"{pp.ANCHOR}\n];\n"), (pp.OG_SPEC, COUNTED)):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(text, encoding="utf-8")
    return tmp_path


def write(site: Path) -> None:
    pp.write_post({"slug": "klon-ai", "date": "2027-01-14"}, site, site, [], ENTRY)


def test_site_that_builds_its_lists_gets_only_the_post(site: Path) -> None:
    write(site)
    assert ENTRY in (site / pp.POSTS).read_text(encoding="utf-8")
    assert not (site / pp.SITEMAP).exists()
    assert (site / pp.OG_SPEC).read_text(encoding="utf-8") == COUNTED


def test_older_site_gets_its_line_in_both_lists(site: Path) -> None:
    (site / pp.OG_SPEC).write_text(LISTED, encoding="utf-8")
    (site / pp.SITEMAP).parent.mkdir(parents=True, exist_ok=True)
    (site / pp.SITEMAP).write_text(SITEMAP, encoding="utf-8")
    write(site)
    assert "https://kamiljan.com/blog/klon-ai</loc>" in (site / pp.SITEMAP).read_text(encoding="utf-8")
    assert '"/blog/klon-ai",' in (site / pp.OG_SPEC).read_text(encoding="utf-8")


def test_a_list_that_is_neither_still_stops(site: Path) -> None:
    (site / pp.OG_SPEC).write_text("const PAGES = [];\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="page list"):
        write(site)


def test_a_missing_list_of_previews_is_not_swallowed(site: Path) -> None:
    (site / pp.OG_SPEC).unlink()
    with pytest.raises(FileNotFoundError):
        write(site)
