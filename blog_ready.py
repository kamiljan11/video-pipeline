"""blog_ready.py: one answer to "is the blog article done?" and the long's video slot (Kamil 2026-12-06: "pamietaj zeby
blog dostal tez embedded video (pokaja sie to jak juz longa zakceptujemy i go wrzucimy)").

The article (out/blog/<slug>/article.json) carries a video SLOT from the first draft: a `youtube` block with "id": null,
"title" and "poster" (the site's block, posts.ts) where the reader should meet the film. It stays empty until the long is
accepted and on YouTube; "status" stays "draft" until then, and article_check fails a "ready" without the URL.

    python3 blog_ready.py status <folder> [--words <film words json>]   every gate in one list; rc 1 on a blocking problem
    python3 blog_ready.py fill <folder> <youtube url>                     the long is up: its URL into "youtube" and the slot
    python3 blog_ready.py mark <folder> [--words <json>]                  "status": "ready", only with every gate green and
                                                                          the slot filled (otherwise rc 1, nothing written)

Gates: article_check (site rules + ours), blog_ref (structure vs refs with proof of reach), blog_art (every picture re-used
from the posts/carousels or fresh with a reason, sources unchanged, alt), the slot (present in every language; filled = the
long's id). Publishing: publish_post.py --no-video before the film, --update after fill (Kamil's merge phrase = live).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import article_check
import blog_art
import blog_ref

YT = re.compile(r"^https://(?:www\.)?(?:youtube\.com/watch\?v=|youtu\.be/)([A-Za-z0-9_-]{11})(?:[&?#].*)?$")


def load(folder: Path) -> dict:
    return json.loads((folder / "article.json").read_text(encoding="utf-8"))


def save(folder: Path, a: dict) -> None:
    (folder / "article.json").write_text(json.dumps(a, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def slots(a: dict) -> dict[str, list[dict]]:
    return {lang: [x for x in b.get("blocks", []) if x.get("t") == "youtube"] for lang, b in (a.get("body") or {}).items()}


def embed_state(a: dict) -> tuple[list[str], str]:
    """(problems, "pending" | "filled"): one slot per language, all empty before the URL, all the long's id after"""
    bad, filled = [], []
    for lang, s in slots(a).items():
        if len(s) != 1: bad.append(f"({lang}) video slot: want exactly one youtube block, got {len(s)}")
        filled += [x.get("id") is not None for x in s]
    return bad, "filled" if a.get("youtube") and filled and all(filled) else "pending"


def gates(folder: Path, words: Path | None) -> tuple[list[str], list[str], str]:
    """(blocking, warnings, embed state) of every gate"""
    a = load(folder)
    bad = [f"article_check: {p}" for p in article_check.problems(folder, words)]
    warn = [f"article_check: {w}" for w in article_check.warnings(folder)]
    try:
        bands = json.loads(blog_ref.BANDS.read_text(encoding="utf-8"))
        b, w = blog_ref.check(a, bands)
        bad += [f"blog_ref: {x}" for x in b]; warn += [f"blog_ref: {x}" for x in w]
    except (OSError, ValueError) as e:
        bad.append(f"blog_ref: {blog_ref.BANDS} not readable ({e})")
    bad += [f"blog_art: {x}" for x in blog_art.check(folder)]
    eb, state = embed_state(a)
    bad += [f"embed: {x}" for x in eb]
    return bad, warn, state


def fill(folder: Path, url: str) -> str:
    m = YT.match(url)
    if not m: raise ValueError(f"{url!r}: a youtube.com/watch?v= or youtu.be link of the long")
    a = load(folder)
    if any(len(s) != 1 for s in slots(a).values()): raise ValueError("no video slot in every language: add one youtube block (id null) first")
    a["youtube"] = url
    for s in slots(a).values():
        for x in s: x["id"] = m.group(1)
    link = f"]({url})"  # the draft's [label](#film) links become the film's URL
    for b in (a.get("body") or {}).values():
        b["lead"] = str(b.get("lead", "")).replace(article_check.FILM_MARK, link)
        for x in b.get("blocks", []):
            if "text" in x: x["text"] = str(x["text"]).replace(article_check.FILM_MARK, link)
            if "items" in x: x["items"] = [str(i).replace(article_check.FILM_MARK, link) for i in x["items"]]
            if "caption" in x: x["caption"] = str(x["caption"]).replace(article_check.FILM_MARK, link)
    save(folder, a)
    return m.group(1)


def mark(folder: Path, words: Path | None) -> list[str]:
    bad, _, state = gates(folder, words)
    if state != "filled": bad.append("embed: the slot is empty, the long is not up yet (blog_ready.py fill <url> once it is)")
    if bad: return bad
    a = load(folder)
    a["status"] = "ready"
    save(folder, a)
    return []


def main(argv: list[str]) -> int:
    words = Path(argv[argv.index("--words") + 1]) if "--words" in argv else None
    args = [x for i, x in enumerate(argv) if not x.startswith("--") and (i == 0 or argv[i - 1] != "--words")]
    if len(args) == 2 and args[0] == "status":
        bad, warn, state = gates(Path(args[1]), words)
        for x in bad: print(f"FAIL {x}")
        for x in warn: print(f"WARN {x}")
        print(f"blog_ready: {len(bad)} blocking, {len(warn)} warnings, embed {state}, status {load(Path(args[1])).get('status', 'draft')}")
        return 1 if bad else 0
    if len(args) == 3 and args[0] == "fill":
        try:
            print(f"blog_ready: slot filled with {fill(Path(args[1]), args[2])}")
        except (OSError, ValueError) as e:
            print(f"blog_ready: {e}", file=sys.stderr); return 1
        return 0
    if len(args) == 2 and args[0] == "mark":
        bad = mark(Path(args[1]), words)
        for x in bad: print(f"FAIL {x}")
        print("blog_ready: not ready, nothing written" if bad else "blog_ready: status ready")
        return 1 if bad else 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
