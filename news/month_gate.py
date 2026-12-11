#!/usr/bin/env python3
"""month_gate.py: the one place that decides whether a story belongs to this episode's month.

Rules (the only module that knows them; check_done.py and collect.py import from here):
  - script.json has top-level "month": "YYYY-MM".
  - every segment without "sources_exempt" has "event_date": "YYYY-MM-DD" or "YYYY-MM"
    (when the story happened / was published, from the source, not when we found it).
  - an event_date outside the month needs "outside_month": "<why>" (background, preview);
    the gate lists those so the reason is visible, and fails segments with no reason.
  - no story may repeat one from an earlier episode: its URLs (url + goto) and card title are
    compared with history.json (one entry per story of every published episode).

    python3 month_gate.py check              # exit 0 = pass
    python3 month_gate.py record             # after publishing: write this episode into history.json
"""
import difflib
import json
import re
import sys

import paths

ROOT = paths.EPISODE  # episode folder (ADR-0050)
HISTORY = paths.HISTORY
TITLE_SIMILAR = 0.8


def load_history(path=HISTORY):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def norm_url(u):
    return re.sub(r"^https?://(www\.)?", "", u or "").split("#")[0].split("?")[0].rstrip("/").lower()


def segment_urls(seg):
    urls = [seg.get("url", "")]
    urls += [a["goto"] for a in seg.get("actions", []) if isinstance(a, dict) and a.get("goto")]
    return {norm_url(u) for u in urls if u}


def similar(a, b):
    return bool(a and b) and difflib.SequenceMatcher(None, a.lower(), b.lower()).ratio() >= TITLE_SIMILAR


def seen_before(urls, title, month, history):
    """Return the history entry this story repeats (from another month), or None."""
    for h in history:
        if h["month"] == month:
            continue
        if urls & set(h.get("urls", [])) or similar(title, h.get("title", "")):
            return h
    return None


def check(script, history):
    month = script.get("month", "")
    if not re.fullmatch(r"\d{4}-\d{2}", month):
        return False, 'script.json has no "month": "YYYY-MM"', []
    bad, outside = [], []
    for s in script["segments"]:
        if s.get("sources_exempt"):
            continue
        d = s.get("event_date", "")
        if not re.fullmatch(r"\d{4}-\d{2}(-\d{2})?", d):
            bad.append(f"{s['id']}: no event_date")
        elif d[:7] != month:
            if s.get("outside_month"):
                outside.append(f"{s['id']} {d}: {s['outside_month']}")
            else:
                bad.append(f"{s['id']}: event_date {d} is outside {month} and has no outside_month reason")
        rep = seen_before(segment_urls(s), (s.get("card") or {}).get("title", ""), month, history)
        if rep:
            bad.append(f"{s['id']}: repeats {rep['month']} story {rep['id']} ({rep.get('title', '')})")
    msg = f"{len(bad)} problem(s); outside the month with a reason: {len(outside)}"
    return not bad, msg, bad + [f"(ok, reason given) {o}" for o in outside]


def record(script, path=HISTORY):
    month = script["month"]
    hist = [h for h in load_history(path) if h["month"] != month]
    for s in script["segments"]:
        if s.get("sources_exempt"):
            continue
        hist.append({"month": month, "id": s["id"], "title": (s.get("card") or {}).get("title", ""),
                     "event_date": s.get("event_date", ""), "urls": sorted(segment_urls(s))})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(hist, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return len(hist)


def main():
    script = json.loads((ROOT / "script.json").read_text(encoding="utf-8"))
    if sys.argv[1:] == ["record"]:
        print(f"history.json: {record(script)} stories")
        return
    ok, msg, det = check(script, load_history())
    print(f"[{'PASS' if ok else 'FAIL'}] month: {msg}")
    for d in det:
        print("  -", d)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
