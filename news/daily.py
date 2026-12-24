#!/usr/bin/env python3
"""Daily headlines from open feeds, grouped by story and ranked by how many outlets write about it. No AI model, no cost, read only.

The monthly collector (collect.py) is too slow for a short about today's news; this one keeps a list of the last DAYS days.
Writes <NEWS_DATA>/collect/daily/YYYY-MM-DD.json (everything read that day) and latest.json (stories, most outlets first).

  daily.py          read the feeds and rank
  daily.py --rank   rank again from the saved days, no network
Exit 1 when fewer than `min_feeds` of the config answered: nothing is saved, latest.json keeps the old list with its date.
A headline is not a fact yet: open the sources (two at least) before a script says it.
"""
from __future__ import annotations

import html
import http.client
import json
import os
import re
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import paths

DATA = paths.COLLECT / "daily"
CONFIG = json.loads(Path(os.environ.get("NEWS_DAILY_CONFIG") or paths.CODE / "daily_feeds.json").read_text(encoding="utf-8"))
FEEDS = {f["name"]: (f["url"], f["all_ai"]) for f in CONFIG["feeds"]}
ABOUT = re.compile(CONFIG["about"], re.IGNORECASE)
STOP = set(CONFIG["skip_words"])
UA = "video-pipeline-news-daily"  # an honest name, never a browser string
MIN_FEEDS = CONFIG["min_feeds"]
DAYS, SHARED = 7, 3
MAX_BYTES = 10_000_000            # a feed is under 1 MB; more is not a feed
SILENCE_S, FEED_S = 15, 25        # one feed: silence between two pieces, and the time after which no further piece is read
RUN_S = 200                       # no new feed is begun later; with the last one still under way that stays below the 300 s of the timer in DAILY.md


def parse(name: str, raw: bytes, all_ai: bool) -> list[dict]:
    """RSS and Atom -> items; a feed that is not on the subject as a whole is filtered by words in title and summary.
    ValueError when there is not one dated entry: the feed is broken or has moved, which is not the same as a quiet day."""
    out, dated = [], 0
    for entry in ET.fromstring(raw).iter():
        if entry.tag.split("}")[-1] not in ("item", "entry"):
            continue
        fields: dict[str, str] = {}
        for child in sorted(entry, key=lambda c: c.attrib.get("rel", "alternate") != "alternate"):    # Atom: the page before its comments
            fields.setdefault(child.tag.split("}")[-1], (child.text or "").strip() or child.attrib.get("href", ""))
        when = fields.get("pubDate") or fields.get("published") or fields.get("updated") or fields.get("date") or ""
        try:
            at = datetime.fromisoformat(when.replace("Z", "+00:00")) if re.match(r"\d{4}-", when) else parsedate_to_datetime(when)
            at = (at if at.tzinfo else at.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)
        except (TypeError, ValueError, OverflowError):
            continue
        dated += 1
        outlet = fields.get("source", "") or name
        title = re.sub(r"\s+", " ", html.unescape(html.unescape(fields.get("title", "")))).strip().removesuffix(" - " + outlet)
        summary = re.sub(r"<[^>]*>", " ", html.unescape(fields.get("description") or fields.get("summary") or fields.get("content") or ""))
        if title and (all_ai or ABOUT.search(title + " " + summary[:400])):
            out.append({"title": title, "outlet": outlet, "link": fields.get("link", ""), "at": at.isoformat(timespec="minutes")})
    if not dated:
        raise ValueError("no dated entries")
    return out


def fetch(url: str) -> bytes:
    """a whole feed within FEED_S seconds; the timeout of urlopen counts only the silence between two pieces"""
    end, raw = time.monotonic() + FEED_S, b""
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=SILENCE_S) as r:
        while piece := r.read1(1 << 16):
            raw += piece
            if len(raw) > MAX_BYTES:
                raise ValueError(f"over {MAX_BYTES} bytes")
            if time.monotonic() > end:
                raise TimeoutError(f"not read in {FEED_S} s")
    return raw


def words(title: str) -> set[str]:
    return {w[:7] for w in re.findall(r"[^\W_]+(?:[.-][^\W_]+)*", title.lower()) if w not in STOP and (len(w) > 2 or w.isdigit())}


def group(items: list[dict]) -> list[dict]:
    """One story = titles that share SHARED word stems with its first title. Rank: number of outlets, then the newest."""
    stories: list[dict] = []
    for i in sorted(items, key=lambda x: x["at"]):
        stems = words(i["title"])
        hit = max(stories, key=lambda story: len(story["words"] & stems), default=None)
        if hit and len(hit["words"] & stems) >= SHARED:
            hit["items"].append(i)
        else:
            stories.append({"words": stems, "items": [i]})
    out = [{"title": s["items"][0]["title"], "link": s["items"][0]["link"], "first": s["items"][0]["at"], "last": s["items"][-1]["at"],
            "outlets": sorted({i["outlet"] for i in s["items"]})} for s in stories]
    return sorted(out, key=lambda s: (len(s["outlets"]), s["last"]), reverse=True)


def rank(now: datetime, collected: str, failed: list[str]) -> int:
    since, seen = (now - timedelta(days=DAYS)).isoformat(timespec="minutes"), {}
    for path in sorted(DATA.glob("????-??-??.json"))[-DAYS - 1:]:
        for i in json.loads(path.read_text(encoding="utf-8"))["items"]:
            if i["at"] >= since:
                seen[(i["outlet"], i["title"])] = i
    stories = group(list(seen.values()))
    paths.write_json(DATA / "latest.json", {"collected": collected, "failed": failed, "stories": stories[:60]})
    return len(stories)


def main(argv: list[str]) -> int:
    now = datetime.now(timezone.utc)
    if "--rank" in argv:
        days = sorted(DATA.glob("????-??-??.json"))
        if not days:
            print(f"no saved days in {DATA}: run without --rank first", file=sys.stderr)
            return 1
        last = json.loads(days[-1].read_text(encoding="utf-8"))
        print("stories", rank(now, last["collected"], last["failed"]))
        return 0
    items, failed, end = [], [], time.monotonic() + RUN_S
    for name, (url, all_ai) in FEEDS.items():
        try:
            if time.monotonic() > end:
                raise TimeoutError(f"not begun, the {RUN_S} s of this run are over")
            items += [i for i in parse(name, fetch(url), all_ai) if i["at"] >= (now - timedelta(days=DAYS + 1)).isoformat(timespec="minutes")]      # some feeds carry years
        except (OSError, http.client.HTTPException, ValueError, LookupError, ET.ParseError) as error:      # one broken feed must not cost the day, but it is said
            failed.append(name)
            print(f"feed {name}: {error!r}", file=sys.stderr)
    if len(FEEDS) - len(failed) < MIN_FEEDS:
        print(f"only {len(FEEDS) - len(failed)} of {len(FEEDS)} feeds answered: nothing saved", file=sys.stderr)
        return 1
    day = DATA / f"{now:%Y-%m-%d}.json"
    if day.exists():                                               # a later run of the same day adds to it
        new = {(i["outlet"], i["title"]) for i in items}
        items = [i for i in json.loads(day.read_text(encoding="utf-8"))["items"] if (i["outlet"], i["title"]) not in new] + items
    paths.write_json(day, {"collected": now.isoformat(timespec="minutes"), "failed": failed, "items": items})
    print(f"items {len(items)}, stories {rank(now, now.isoformat(timespec='minutes'), failed)}, failed feeds {failed or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
