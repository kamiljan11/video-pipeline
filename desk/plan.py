#!/usr/bin/env python3
"""The week worked out from a list of films: what is made when, on which machine, by whom.

  plan.py FILMS.json [--out QUEUE.json] [--now 2027-01-04T08:00]
        prints the week; --out writes it for the desk (desk.py queue QUEUE.json)

Edit the list of films, not the plan. The order of the films is their priority: a film moved up pushes the ones below it.
FILMS.json:
  zone        the clock of the working hours, e.g. "Europe/Warsaw"
  day         [from, to]: hours in which a person or an agent works; a step on such a lane stops in the evening and goes on in the morning
  days        how many days ahead are shown (8)
  buffer      every estimate is multiplied by it (1.4): estimates are too short, always
  answer_h    how long an answer usually takes (4); nothing else of that film happens meanwhile
  night_lanes lanes that also run at night (a graphics card)
  films       [{"id", "title", "series", "after", "steps": [{"lane", "hours", "what"}]}]
              after = the id of a film above it, or a date "2027-01-01T08:00". The lane "you" = a person has to look; its hours do not count.
  calendar    the publishing plan, handed on as it is: [{"when", "place", "kind", "title", "series"}]
A lane does one thing at a time. The hours are your estimates; the plan is only as good as they are.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import NamedTuple
from zoneinfo import ZoneInfo

YOU = "you"
Piece = tuple[datetime, datetime]


class WrongList(ValueError):
    """a list of films that cannot be planned"""


class Rules(NamedTuple):
    zone: ZoneInfo
    day_from: int
    day_to: int
    days: int
    buffer: float
    answer_h: float
    night: frozenset[str]


def read(data: dict) -> tuple[Rules, list[dict]]:
    try:
        day_from, day_to = data["day"]
        rules = Rules(ZoneInfo(data["zone"]), day_from, day_to, data.get("days", 8), data.get("buffer", 1.4), data.get("answer_h", 4), frozenset(data.get("night_lanes", [])))
        films = data["films"]
        seen: set[str] = set()
        for film in films:
            after = film.get("after", "")
            if after and after not in seen:
                datetime.fromisoformat(after)      # not a film above it, so it has to be a date
            if not re.fullmatch(r"[A-Za-z0-9-]{1,40}", film["id"]) or film["id"] in seen:
                raise WrongList(f"{film['id']}: an id is letters, digits and dashes, and stands once in the list")
            seen.add(film["id"])
            if len(film["title"]) > 200 or len(film.get("series") or "") > 60 or any(len(step["what"]) > 200 or len(step["lane"]) > 200 for step in film["steps"]):
                raise WrongList(f"{film['id']}: a title, a lane and what have 200 characters at most, a series 60")
            if not film["title"] or not all(step["lane"] and step["what"] and (step["lane"] == YOU or 0 < step["hours"] <= 1000) for step in film["steps"]):
                raise WrongList(f"{film['id']}: needs a title, and every step a lane, what, and hours above 0 (1000 at most)")
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        raise WrongList(f"the list of films: {error!r}" if not isinstance(error, WrongList) else str(error)) from None
    if not all(type(n) in (int, float) for n in (rules.day_from, rules.day_to, rules.days, rules.buffer, rules.answer_h)) or rules.days <= 0 or rules.answer_h < 0:
        raise WrongList('"day", "days", "buffer" and "answer_h" are numbers')
    if not (type(rules.day_from) is type(rules.day_to) is int) or not 0 <= rules.day_from < rules.day_to <= 23 or rules.buffer <= 0:
        raise WrongList('"day" is [from, to] with 0 <= from < to <= 23, "buffer" is above 0')
    if not (rules.days <= 366 and rules.buffer <= 100 and rules.answer_h <= 1000):
        raise WrongList('"days" is 366 at most, "buffer" 100, "answer_h" 1000')
    return rules, films


def clock(t: datetime, hour: int, rules: Rules) -> datetime:
    """that day at that hour, on the clock of the zone (also on the day the clocks change)"""
    day = t.astimezone(rules.zone).date()
    return datetime(day.year, day.month, day.day, hour, tzinfo=rules.zone).astimezone(timezone.utc)


def awake(t: datetime, rules: Rules) -> datetime:
    """the next moment somebody works"""
    if t < clock(t, rules.day_from, rules):
        return clock(t, rules.day_from, rules)
    if t < clock(t, rules.day_to, rules):
        return t
    tomorrow = clock(t, 12, rules) + timedelta(days=1)
    return clock(tomorrow, rules.day_from, rules)


def pieces(start: datetime, hours: float, lane: str, rules: Rules) -> list[Piece]:
    """a step as stretches of time; a lane that sleeps at night gets several"""
    left = timedelta(hours=hours)
    if lane in rules.night:
        return [(start, start + left)]
    out, t = [], awake(start, rules)
    while left > timedelta(0):
        end = min(t + left, clock(t, rules.day_to, rules))
        out.append((t, end))
        left -= end - t
        t = awake(end, rules)
    return out


def plan(films: list[dict], rules: Rules, now: datetime) -> list[dict]:
    busy: dict[str, list[Piece]] = {}
    done: dict[str, datetime] = {}
    rows = []
    for film in films:
        after = film.get("after", "")
        if after in done:
            t = done[after]
        elif after:
            given = datetime.fromisoformat(after)
            t = max(now, given if given.tzinfo else given.replace(tzinfo=rules.zone))
        else:
            t = now
        for step in film["steps"]:
            lane, row = step["lane"], {"id": film["id"], "title": film["title"], "lane": step["lane"], "what": step["what"]}
            if lane == YOU:
                t = awake(t, rules)
                rows.append({**row, "from": t, "to": t})
                t += timedelta(hours=rules.answer_h)
                continue
            hours = step["hours"] * rules.buffer
            parts = pieces(t, hours, lane, rules)
            # a clash moves the whole step behind the thing in its way, so that a step is not cut by another film
            while clash := next((b1 for a0, a1 in parts for b0, b1 in busy.get(lane, []) if a0 < b1 and b0 < a1), None):
                parts = pieces(clash, hours, lane, rules)
            busy.setdefault(lane, []).extend(parts)
            rows += [{**row, "from": a, "to": b} for a, b in parts]
            t = parts[-1][1]
        done[film["id"]] = t
    end = now + timedelta(days=rules.days)
    return sorted((r for r in rows if r["from"] < end), key=lambda r: (r["from"], r["lane"]))


def week(rows: list[dict], rules: Rules) -> list[dict]:
    """rows for the desk, texts only, on the clock of the zone"""
    out = []
    for r in rows:
        a, b = r["from"].astimezone(rules.zone), r["to"].astimezone(rules.zone)
        night = "" if a.date() == b.date() else f" (+{(b.date() - a.date()).days} d)"
        out.append({"day": f"{a:%Y-%m-%d}", "time": f"{a:%H:%M}" + ("" if a == b else f"–{b:%H:%M}{night}"), "lane": r["lane"], "title": r["title"], "what": r["what"]})
    return out


def queue(films: list[dict], rows: list[dict], now: datetime) -> list[dict]:
    """the films in their order: made now, next, or later (nothing of it in the days shown)"""
    out = []
    for film in films:
        mine = [r for r in rows if r["id"] == film["id"]]
        stage = "now" if any(r["from"] <= now for r in mine) else "next" if mine else "later"
        first = film["steps"][0]["what"] if film["steps"] else "done"
        out.append({"id": film["id"], "stage": stage, "title": film["title"], "state": first} | ({"series": film["series"]} if film.get("series") else {}))
    return out


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("films", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--now", type=datetime.fromisoformat)
    a = ap.parse_args(argv)
    try:
        rules, films = read(json.loads(a.films.read_text(encoding="utf-8")))
    except (OSError, ValueError) as error:
        print(f"plan: {error}", file=sys.stderr)
        return 2
    given = a.now or datetime.now(timezone.utc)
    now = (given if given.tzinfo else given.replace(tzinfo=rules.zone)).astimezone(timezone.utc).replace(second=0, microsecond=0)
    rows = plan(films, rules, now)
    shown = week(rows, rules)
    for r in shown:
        print(r["day"], f"{r['time']:18}", f"{r['lane']:12}", r["title"], "·", r["what"])
    try:
        if a.out:
            a.out.write_text(json.dumps({"items": queue(films, rows, now), "calendar": json.loads(a.films.read_text(encoding="utf-8")).get("calendar", []), "week": shown}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    except OSError as error:
        print(f"plan: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
