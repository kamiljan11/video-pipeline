#!/usr/bin/env python3
"""crosspost: what goes on YouTube and what goes on LinkedIn, checked, not remembered (Kamil 2026-12-19, ADR-0027).

    python3 crosspost.py short <video_id> <publishAt>   right after a short's YouTube upload: exit 1 until its LinkedIn
                                                        video post is in the queue (the same day, not before YouTube)
    python3 crosspost.py channel                        every short of the channel going public in the next days (or just
                                                        gone public): exit 1 for each one without its LinkedIn post,
                                                        or when the queue timer is off (systemd timer vp-crosspost-check)
    exit 2 = the check could not run (no network, YouTube token, unreadable queue), not a verdict about a short
    python3 crosspost.py matrix                         the rule (style/crosspost.json)

The rule (style/crosspost.json): YouTube gets the long, the shorts and the Posts tab (posts and carousels); LinkedIn gets
the posts, the carousels, the shorts (as video posts) and the article (the blog post as a link card with a thumbnail).
publish_check.py checks the long's side (posts, carousels, article, the listed shorts) in <out>/publish.json; this file
owns the short rule, because shorts are uploaded one by one, days apart, by scripts outside the repo (yt_schedule.py
per film, upload.sh of a course) and nobody writes publish.json for them.

Why: on 2026-12-19 none of the 11 shorts of the film "Ile kosztuje AI" (YouTube 19-29.12) and none of the course shorts
had a LinkedIn post, although ADR-0027 (2026-11-15) said so in words. A rule only in an ADR was not followed.
A LinkedIn post is matched to a short by the short's video id in its first comment or text (youtu.be/<id>,
youtube.com/shorts/<id>, watch?v=<id>), so the check needs no extra field in linkedin.json.
"""
from __future__ import annotations

import datetime
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

import linkedin

ROOT = Path(__file__).resolve().parent
RULES = ROOT / "style" / "crosspost.json"
YT_ID = re.compile(r"(?:youtu\.be/|youtube\.com/(?:shorts/|watch\?v=|live/))([A-Za-z0-9_-]{11})")
TOKEN_URI = "https://oauth2.googleapis.com/token"  # fixed: the refresh token and client secret go nowhere else
YT_API = "https://www.googleapis.com/youtube/v3"
QUEUE_TIMER = "vp-linkedin-run-due.timer"  # publishes the queue; off = queued posts stay unposted
YT_TOKEN = Path(os.environ.get("VP_YT_TOKEN", "~/.config/youtube-upload/token.json")).expanduser()
FIX = ("write <dir>/linkedin.json with \"video\": \"short.mp4\" (a copy of the uploaded file) and the short's link in "
       "\"first_comment\", then linkedin.py publish <spec> (dry run, code) and linkedin.py queue add <spec> --at "
       "\"<that day, after YouTube>\" --approve <code> (README: Post z obrazem, post z wideo, kolejka)")


def rules(path: Path = RULES) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def utc_now() -> datetime.datetime:
    """the clock, in one place: a test sets it to the day of its fixture"""
    return datetime.datetime.now(datetime.UTC)


def instant(s: str) -> datetime.datetime:
    """an ISO time with a zone (YouTube publishAt) -> aware datetime; no zone = a named stop, never a guessed one"""
    t = datetime.datetime.fromisoformat(s.strip().replace("Z", "+00:00"))
    if not t.tzinfo: raise ValueError(f"time {s!r} has no zone (want e.g. 2026-12-19T16:00:00Z)")
    return t


def norm_url(u: str) -> str:
    """the same article with or without UTM tags or a trailing slash"""
    p = urllib.parse.urlsplit(u.strip())
    return f"{p.scheme}://{p.netloc.lower()}{p.path.rstrip('/')}"


def dead_reason(item: dict, now: datetime.datetime, attempts: dict) -> str | None:
    """why a queued item will not go out by itself (it then does not count as the short's post); None = done, waiting or due.
    The same states as linkedin.py run-due skips: stuck mid-publish, late past MAX_LATE_H, out of attempts."""
    state = linkedin.item_state(item, now)
    if state.startswith("stuck") or state == "late": return state
    if state != "done" and attempts.get(item["spec"], 0) >= linkedin.MAX_ATTEMPTS: return "out of publish attempts"
    return None


def queue_attempts(queue: Path) -> dict:
    """{spec: publish attempts} from attempts.json next to this queue (the file linkedin.py run-due counts in)"""
    f = queue.with_name("attempts.json")
    try: return json.loads(f.read_text(encoding="utf-8"))
    except FileNotFoundError: return {}
    except ValueError as ex: raise ValueError(f"{f}: not JSON ({ex})") from ex


def queue_timer_off(items: list[dict], now: datetime.datetime) -> str | None:
    """posts that still wait need vp-linkedin-run-due.timer; off = they never go out, so the check names it (pg-review
    2026-12-19 ops). None = running, or nothing waits"""
    if not any(i.get("at") and i["at"] > now - datetime.timedelta(hours=linkedin.MAX_LATE_H) and not i.get("dead") for i in items):
        return None
    try:
        up = subprocess.run([os.environ.get("VP_SYSTEMCTL", "systemctl"), "--user", "is-active", "--quiet", QUEUE_TIMER],
                            timeout=30, check=False).returncode == 0
    except (OSError, subprocess.TimeoutExpired) as ex:
        return f"cannot ask systemd about {QUEUE_TIMER} ({type(ex).__name__}: {ex})"
    return None if up else (f"{QUEUE_TIMER} is not active: queued LinkedIn posts will not go out. Fix: Kamil decides, "
                            f"then bash deploy/install-units.sh --enable-timer")


def linkedin_items(queue: Path | None = None, now: datetime.datetime | None = None) -> list[dict]:
    """every LinkedIn queue item (waiting or done) with what the matrix needs; a spec that cannot be read is an item with
    "error", so the check names it instead of calling the short missing; "dead" = the item will not publish by itself"""
    q = queue or linkedin.QUEUE
    if not q.is_file(): return []
    now = now or utc_now()
    attempts = queue_attempts(q)
    out = []
    for n, line in enumerate(q.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip(): continue
        try:
            it = json.loads(line); at = linkedin.parse_when(it["when"]); p = Path(it["spec"])
        except (ValueError, KeyError, TypeError) as ex:
            raise ValueError(f"{q}:{n}: not a queue item ({type(ex).__name__}: {ex})") from ex
        try:
            spec = json.loads(p.read_text(encoding="utf-8"))
            if not isinstance(spec, dict): raise TypeError("not a JSON object")
        except (OSError, ValueError, TypeError) as ex:
            out.append({"spec": str(p), "at": at, "error": f"{p}: {type(ex).__name__}: {ex}"}); continue
        art = spec.get("article")
        if not isinstance(art, dict): art = {}
        text = f"{spec.get('first_comment', '')}\n{spec.get('text', '')}"
        out.append({"spec": str(p), "at": at, "kind": linkedin.kind(spec), "yt_ids": set(YT_ID.findall(text)),
                    "dead": dead_reason(it, now, attempts),
                    "article_url": norm_url(art["url"]) if isinstance(art.get("url"), str) else None,
                    "thumbnail": (p.parent / linkedin.IMAGE).is_file()})
    return out


def short_problem(video_id: str, publish_at: datetime.datetime, items: list[dict], rule: dict | None = None) -> str | None:
    """None = the short has its LinkedIn video post on the day it goes public on YouTube, not before; else what is wrong"""
    r = (rule or rules())["short"]
    tz = ZoneInfo(r["same_day_tz"])
    day = publish_at.astimezone(tz)
    head = f"short {video_id} (YouTube {day:%Y-%m-%d %H:%M} {r['same_day_tz']})"
    broken = [i["error"] for i in items if "error" in i]
    mine = [i for i in items if video_id in i.get("yt_ids", ())]
    if not mine:
        return f"{head}: no LinkedIn post links it" + (f" (unreadable queue specs: {'; '.join(broken)})" if broken else "") + f". Fix: {FIX}"
    vids = [i for i in mine if i["kind"] == "video"]
    if not vids:
        return f"{head}: LinkedIn post {', '.join(i['spec'] for i in mine)} links it, but no video post: the short itself goes to LinkedIn. Fix: {FIX}"
    why = []
    for i in vids:
        at = i["at"].astimezone(tz)
        if i.get("dead"):
            why.append(f"{i['spec']} will not go out ({i['dead']}), see docs/RUNBOOK.md (LinkedIn queue)")
        elif r["linkedin_not_before_yt"] and i["at"] < publish_at:
            why.append(f"{i['spec']} at {at:%Y-%m-%d %H:%M} is before YouTube (its link would not work yet)")
        elif at.date() != day.date():
            why.append(f"{i['spec']} at {at:%Y-%m-%d %H:%M} is not on {day:%Y-%m-%d}")
        else:
            return None
    return f"{head}: " + "; ".join(why) + ". Fix: linkedin.py queue remove <spec>, then queue add at the right time"


def article_problem(url: str, items: list[dict]) -> str | None:
    """None = the article (blog post) has a LinkedIn link card with a thumbnail in the queue"""
    cards = [i for i in items if i.get("kind") == "article" and i.get("article_url") == norm_url(url)]
    if not cards:
        return (f"article {url}: no LinkedIn article post (link card) in the queue. Fix: <dir>/linkedin.json with \"article\": "
                f"{{\"url\", \"title\", \"description\"}} + <dir>/{linkedin.IMAGE} as the thumbnail, publish (dry run), queue add")
    if not any(i["thumbnail"] for i in cards): return f"article {url}: {cards[0]['spec']} has no {linkedin.IMAGE} (the thumbnail)"
    return None


# --- YouTube, read only: which shorts of the channel go public soon -----------------------------------------------------

def _get(url: str, access: str | None = None, data: bytes | None = None) -> dict:
    req = urllib.request.Request(url, data=data, headers={"Authorization": f"Bearer {access}"} if access else {})
    with urllib.request.urlopen(req, timeout=30) as r:  # fixed https hosts above
        return json.load(r)


def _access(token: Path | None = None) -> str:
    """a fresh access token from the upload token's refresh token; the file is never rewritten or printed"""
    t = json.loads((token or YT_TOKEN).read_text(encoding="utf-8"))
    form = urllib.parse.urlencode({"client_id": t["client_id"], "client_secret": t["client_secret"],
                                   "refresh_token": t["refresh_token"], "grant_type": "refresh_token"}).encode()
    return _get(TOKEN_URI, data=form)["access_token"]


def seconds(iso: str) -> int:
    """ISO 8601 duration of the Data API (PT1M5S, PT45S, P0D) -> seconds"""
    m = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", iso or "")
    if not m: raise ValueError(f"duration {iso!r} is not ISO 8601")
    d, h, mi, s = (int(x or 0) for x in m.groups())
    return ((d * 24 + h) * 60 + mi) * 60 + s


def shorts_in(videos: list[dict], now: datetime.datetime, rule: dict) -> list[tuple[str, datetime.datetime, str]]:
    """(id, when it goes or went public, title) of each short in the window; private without publishAt and unlisted never
    go public, so they need no post"""
    lo = now - datetime.timedelta(days=rule["channel"]["back_days"])
    hi = now + datetime.timedelta(days=rule["channel"]["ahead_days"])
    out = []
    for v in videos:
        st, sn = v.get("status", {}), v.get("snippet", {})
        if seconds(v.get("contentDetails", {}).get("duration", "")) > rule["short"]["max_s"]: continue
        if st.get("privacyStatus") == "private" and st.get("publishAt"): at = instant(st["publishAt"])
        elif st.get("privacyStatus") == "public" and sn.get("publishedAt"): at = instant(sn["publishedAt"])
        else: continue
        if lo <= at <= hi: out.append((v["id"], at, sn.get("title", "")))
    return sorted(out, key=lambda x: x[1])


def channel_videos(access: str, pages: int = 4) -> list[dict]:
    """the newest 50 x pages uploads of the token's channel with status, duration and title"""
    ch = _get(f"{YT_API}/channels?part=contentDetails&mine=true", access)["items"][0]
    uploads, token, ids = ch["contentDetails"]["relatedPlaylists"]["uploads"], "", []
    for _ in range(pages):
        page = _get(f"{YT_API}/playlistItems?part=contentDetails&maxResults=50&playlistId={uploads}" + (f"&pageToken={token}" if token else ""), access)
        ids += [x["contentDetails"]["videoId"] for x in page.get("items", [])]
        if not (token := page.get("nextPageToken")): break
    out = []
    for k in range(0, len(ids), 50):
        out += _get(f"{YT_API}/videos?part=status,contentDetails,snippet&id={','.join(ids[k:k + 50])}", access).get("items", [])
    return out


def channel_problems(videos: list[dict], items: list[dict], now: datetime.datetime, rule: dict | None = None) -> tuple[list[str], int]:
    rule = rule or rules()
    shorts = shorts_in(videos, now, rule)
    bad = [f"{p} [title: {title}]" for vid, at, title in shorts if (p := short_problem(vid, at, items, rule))]
    return bad, len(shorts)


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in ("short", "channel", "matrix") or (argv[0] == "short" and len(argv) != 3):
        print(__doc__, file=sys.stderr); return 2
    rule = rules()
    if argv[0] == "matrix":
        print(f"YouTube: {', '.join(rule['youtube'])}\nLinkedIn: {', '.join(rule['linkedin'])}"); return 0
    try:
        items = linkedin_items()
        if argv[0] == "short":
            if "shorts" not in rule["linkedin"]: return 0
            p = short_problem(argv[1], instant(argv[2]), items, rule)
            print(f"FAIL crosspost: {p}" if p else f"crosspost short {argv[1]}: OK (LinkedIn video post queued)")
            return 1 if p else 0
        if "shorts" not in rule["linkedin"]: print("crosspost channel: shorts are not in the LinkedIn rule, nothing to check"); return 0
        bad, n = channel_problems(channel_videos(_access()), items, utc_now(), rule)
    except (OSError, ValueError, KeyError, IndexError, urllib.error.URLError) as ex:  # no network, token, queue: named, exit 2 (the check could not run)
        print(f"FAILED crosspost {argv[0]}: {type(ex).__name__}: {ex}", file=sys.stderr); return 2
    if off := queue_timer_off(items, utc_now()): bad.append(off)
    for b in bad: print(f"FAIL crosspost: {b}")
    print(f"crosspost channel: {n} short(s) in the window, {len(bad)} problem(s): {'FAIL' if bad else 'OK'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
