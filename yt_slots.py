"""When a film may go out: one a day, a new one always at the end of the queue, news beside it. Pure rules, no network.

The numbers are data, `slots` in the channel's profile (style/youtube_channels.json); a profile without `slots` has no rule.
yt_publish.py reads what the channel has already scheduled and asks refusal() before the first byte goes out.
"""
from __future__ import annotations

import datetime as dt
from typing import NamedTuple
from zoneinfo import ZoneInfo


class Slots(NamedTuple):
    zone: str             # the day and the hours are counted here, not in UTC
    hour: int             # the hour of the queue
    news_hour: int        # news: this hour on the nearest free day, beside the film of the queue
    news_gap_h: float     # hours between news and any other film


def of(profile: dict) -> Slots | None:
    if not profile.get("slots"):
        return None
    try:
        rule = Slots(**profile["slots"])
        good = bool(ZoneInfo(rule.zone)) and all(type(h) is int and 0 <= h <= 23 for h in (rule.hour, rule.news_hour)) and rule.news_gap_h > 0
    except (TypeError, ValueError, LookupError, OSError) as error:
        raise ValueError(f"slots of channel {profile.get('id', '?')}: {error}") from None
    if not good or abs(rule.hour - rule.news_hour) < rule.news_gap_h:
        raise ValueError(f"slots of channel {profile.get('id', '?')}: hours are 0..23, news_gap_h is above 0, and hour and news_hour are at least that far apart")
    return rule


def parse(at: str, rule: Slots) -> dt.datetime:
    t = dt.datetime.fromisoformat(at.replace("Z", "+00:00"))
    if t.tzinfo is None:
        raise ValueError(f"publish time without a zone: {at}")
    return t.astimezone(ZoneInfo(rule.zone))


def on(day: dt.date, hour: int, rule: Slots) -> dt.datetime:
    return dt.datetime(day.year, day.month, day.day, hour, tzinfo=ZoneInfo(rule.zone))


def midnight(now: dt.datetime, rule: Slots) -> dt.datetime:
    """the beginning of today in the channel's zone: a film that went out since then has taken today"""
    return on(now.astimezone(ZoneInfo(rule.zone)).date(), 0, rule)


def is_news(at: str, rule: Slots) -> bool:
    """by the hour alone: YouTube keeps no other mark, so a film set to that hour by hand in Studio counts as news"""
    t = parse(at, rule)
    return (t.hour, t.minute) == (rule.news_hour, 0)


def clash(at: dt.datetime, taken: list[str], rule: Slots) -> bool:
    # subtraction inside one zone ignores a clock change, so both sides go to UTC
    return any(abs(parse(t, rule).astimezone(dt.timezone.utc) - at.astimezone(dt.timezone.utc)) < dt.timedelta(hours=rule.news_gap_h) for t in taken)


def next_news(taken: list[str], now: dt.datetime, rule: Slots) -> dt.datetime:
    """the nearest news hour that is at least an hour away and has no film within the gap"""
    at = on(now.astimezone(ZoneInfo(rule.zone)).date(), rule.news_hour, rule)
    while at < now + dt.timedelta(hours=1) or clash(at, taken, rule):
        at = on(at.date() + dt.timedelta(days=1), rule.news_hour, rule)
    return at


def next_free(taken: list[str], now: dt.datetime, rule: Slots) -> dt.datetime:
    """the queue's hour on the day after the last scheduled film; empty queue: today, or tomorrow when the hour is under an hour away"""
    today = now.astimezone(ZoneInfo(rule.zone)).date()
    if on(today, rule.hour, rule) < now + dt.timedelta(hours=1):
        today += dt.timedelta(days=1)
    last = max((parse(t, rule).date() for t in taken if not is_news(t, rule)), default=None)  # news do not make the queue longer
    return on(max(today, last + dt.timedelta(days=1)) if last else today, rule.hour, rule)


def show(at: dt.datetime, rule: Slots) -> str:
    return f"{at.astimezone(dt.timezone.utc):%Y-%m-%dT%H:%M:%SZ} ({at:%Y-%m-%d %H:%M} {rule.zone})"


def refusal(at: str, taken: list[str], now: dt.datetime, rule: Slots, news: bool = False) -> str:
    """'' when the time follows the rule, else what is wrong and which time is right"""
    want = parse(at, rule)
    if news:
        if is_news(at, rule) and not clash(want, taken, rule):
            return ""
        return f"news go out at {rule.news_hour}:00, {rule.news_gap_h:g} h away from any other film; nearest free: {show(next_news(taken, now, rule), rule)}"
    free = next_free(taken, now, rule)
    if is_news(at, rule):  # news are known by their hour: another film there would not count as the film of that day
        return f"{rule.news_hour}:00 is the hour of news (--news); next free: {show(free, rule)}"
    empty_today = want.date() == now.astimezone(ZoneInfo(rule.zone)).date() and not any(parse(t, rule).date() >= want.date() for t in taken if not is_news(t, rule))
    if want.date() >= free.date() or empty_today:          # late today is fine when nothing else is there or waits
        if not clash(want, [t for t in taken if is_news(t, rule)], rule):
            return ""
        return f"less than {rule.news_gap_h:g} h from news on {want:%Y-%m-%d}; the hour of the queue is {rule.hour}:00"
    busy = sum(parse(t, rule).date() == want.date() for t in taken)
    why = f"{want:%Y-%m-%d} already has {busy} film(s)" if busy else f"{want:%Y-%m-%d} is before the end of the queue"
    return f"{why}; one film a day, a new one at the end; next free: {show(free, rule)}; on purpose: --same-day REASON"
