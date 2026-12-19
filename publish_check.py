#!/usr/bin/env python3
"""publish_check: after the long's upload, the publish step is proven, not remembered (Kamil 2026-12-08).

    python3 publish_check.py <out>      exit 1 with every gap; film_check item out.published (phase "publish") runs the same

<out>/publish.json, written by the packaging role (team/roles/pakowanie.md) as each step is done:
  {"youtube":  {"video_id": "Y9b6oxJnbE0", "privacy": "unlisted"},
   "ab_test":  {"pairs": 3, "proof": "publish/ab_test.png"},           # YT Studio: Test & Compare, title + thumbnail
   "yt_posts": [{"id": "p1", "at": "2026-12-10T08:30+01:00",              # YouTube Posts tab, scheduled, with the
                 "linkedin": "/abs/path/posty/p1/linkedin.json"}, ...],  #   LinkedIn post it goes out with
   "linkedin": ["/abs/path/posty/p1/linkedin.json", ...],                # specs in the LinkedIn queue (or published)
   "shorts":   [{"video_id": "DRqKcY0JsOk", "publish_at": "2026-12-19T16:00:00Z"}, ...],  # the film's shorts on YouTube
   "blog":     {"url": "https://kamiljan.com/blog/...", "http": 200, "checked_at": "2026-12-09T20:10Z"}}
Rules: >= 3 A/B pairs with a proof file; every YouTube post at the time of its queued LinkedIn post (same instant; one
already published counts as gone out); every
LinkedIn spec queued or published (linkedin.published.json next to it); the blog seen live (HTTP 200) with the time;
what goes where (style/crosspost.json, Kamil 2026-12-19): every listed short has its LinkedIn video post on its YouTube day
and the blog post has a LinkedIn article card with a thumbnail (crosspost.py owns both rules).
Why: on 2026-12-08 the A/B test was "zapisany" in one report and "not set" in a later one; the k1 carousel never reached
the LinkedIn queue and nobody saw it. A file with proof is checked; a memory is not.
"""
import datetime
import json
import os
import sys
from pathlib import Path

import crosspost

AB_PAIRS = 3
QUEUE = Path(os.environ.get("VP_LINKEDIN_QUEUE", "~/.local/state/vp-linkedin/queue.jsonl")).expanduser()


def instant(s: str) -> datetime.datetime | None:
    try:
        t = datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return t if t.tzinfo else None  # a time without a zone is not one instant


def norm(spec: str) -> str:
    """one name per spec file: linkedin.py queues resolved paths, publish.json may hold a relative or linked one"""
    return str(Path(spec).expanduser().resolve())


def queued(queue: Path = QUEUE) -> dict[str, str]:
    """spec path (resolved) -> "when" of every item in the LinkedIn queue; a broken line raises ValueError naming it, as
    linkedin.read_queue stops on one (pg-review 2026-12-09: it was skipped and showed up as a missing post)"""
    if not queue.is_file(): return {}
    out = {}
    for n, line in enumerate(queue.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip(): continue
        try:
            it = json.loads(line)
        except ValueError as e:
            raise ValueError(f"{queue}:{n} is not JSON ({e})") from e
        if isinstance(it, dict) and it.get("spec"): out[norm(str(it["spec"]))] = str(it.get("when", ""))
    return out


def problems(out: Path, queue: Path = QUEUE) -> list[str]:
    p = out / "publish.json"
    if not p.is_file(): return [f"no {p}: write it while publishing (team/roles/pakowanie.md)"]
    try:
        pub = json.loads(p.read_text(encoding="utf-8"))
    except ValueError as e:
        return [f"{p.name} is not JSON ({e})"]
    if not isinstance(pub, dict): return [f"{p.name} is not an object: see the shape in publish_check.py"]
    want = {"youtube": dict, "ab_test": dict, "blog": dict, "yt_posts": list, "linkedin": list, "shorts": list}
    shape = [f"{k} is {type(pub[k]).__name__}, want {w.__name__}" for k, w in want.items() if pub.get(k) is not None and not isinstance(pub[k], w)]
    shape += [f"{k}[{i}] is not an object" for k in ("yt_posts", "shorts") if isinstance(pub.get(k), list)
              for i, y in enumerate(pub[k]) if not isinstance(y, dict)]
    if shape: return [f"{p.name}: {s} (shape in publish_check.py)" for s in shape]
    bad = []
    if not (pub.get("youtube") or {}).get("video_id"): bad.append("youtube.video_id missing: the long is not uploaded")
    ab = pub.get("ab_test") or {}
    pairs = ab.get("pairs", 0)
    if not isinstance(pairs, int) or pairs < AB_PAIRS: bad.append(f"ab_test.pairs {ab.get('pairs', 0)} < {AB_PAIRS} (YT Studio: Test & Compare, title + thumbnail)")
    if not ab.get("proof") or not (out / ab["proof"]).is_file(): bad.append("ab_test.proof: no screenshot of the set A/B test")
    try:
        q = queued(queue)
    except ValueError as e:
        return [*bad, f"linkedin queue: {e} (linkedin.py stops on it too)"]
    specs = [norm(str(s)) for s in pub.get("linkedin") or []]
    if not specs: bad.append("linkedin: no post listed (the queue is not filled)")
    for s in specs:
        if s not in q and not (Path(s).parent / "linkedin.published.json").is_file():
            bad.append(f"linkedin: {s} neither in the queue nor published")
    posts = pub.get("yt_posts") or []
    if not posts: bad.append("yt_posts: no YouTube post scheduled")
    for y in posts:
        name, t, li = y.get("id", "?"), instant(str(y.get("at", ""))), norm(str(y["linkedin"])) if y.get("linkedin") else ""
        if t is None: bad.append(f"yt_posts {name}: 'at' {y.get('at')!r} is not a time with a zone"); continue
        if li not in specs: bad.append(f"yt_posts {name}: its LinkedIn post {li or '(none)'} is not in the linkedin list"); continue
        if li in q and instant(q[li]) != t: bad.append(f"yt_posts {name}: {y['at']} != its LinkedIn time {q[li]}")
    blog = pub.get("blog") or {}
    if not blog.get("url"): bad.append("blog.url missing")
    elif blog.get("http") != 200 or not blog.get("checked_at"): bad.append(f"blog {blog['url']}: not seen live (want http 200 + checked_at)")
    return bad + crosspost_problems(pub, queue)


def crosspost_problems(pub: dict, queue: Path) -> list[str]:
    """style/crosspost.json on the long's side: the listed shorts and the blog's article card are on LinkedIn"""
    rule, bad = crosspost.rules(), []
    try:
        items = crosspost.linkedin_items(queue)
    except ValueError as e:  # a queue line with a bad time: named, like a broken line
        return [f"linkedin queue: {e}"]
    if "shorts" in rule["linkedin"]:
        shorts = pub.get("shorts") or []
        if not shorts: bad.append("shorts: none listed (every short on YouTube goes to LinkedIn too: crosspost.py short <id> <publishAt>)")
        for sh in shorts:
            vid, at = sh.get("video_id"), instant(str(sh.get("publish_at", "")))
            if not vid or at is None: bad.append(f"shorts: {sh} needs video_id and publish_at with a zone"); continue
            if p := crosspost.short_problem(str(vid), at, items, rule): bad.append(p)
    url = (pub.get("blog") or {}).get("url")
    if "article" in rule["linkedin"] and url and (p := crosspost.article_problem(url, items)): bad.append(p)
    return bad


def main(argv: list[str]) -> int:
    if len(argv) != 1: print(__doc__); return 2
    bad = problems(Path(argv[0]))
    for b in bad: print(f"FAIL publish: {b}")
    print(f"publish_check {argv[0]}: {'FAIL' if bad else 'OK'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
