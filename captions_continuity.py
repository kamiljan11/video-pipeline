#!/usr/bin/env python3
"""captions_continuity.py EDL.json: a caption never goes out and returns inside its own words (Kamil 2026-12-24: one
caption gone for 7 frames where a split card left). Reads the burned captions of the EDL ("subs"): FAIL when the
text of one caption comes back after less than GAP_S with no other caption in between. The EDL's overlays only name the
card at the hole. A film without burned captions passes."""
import json
import re
import sys
from itertools import pairwise
from pathlib import Path

GAP_S = 0.5  # s: a shorter absence reads as a blink, not as a new caption
EDGE_S = 0.05  # s: a card edge this close to the hole is named in the report
TAGS = re.compile(r"\{[^}]*\}")


def seconds(stamp: str) -> float:
    h, m, s = stamp.strip().split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def captions(ass: str) -> list[tuple[float, float, str]]:
    """(start, end, text without override tags) of the "Cap" events in time order (the hook title is another style)"""
    out = []
    for line in ass.splitlines():
        if not line.startswith("Dialogue:"):
            continue
        f = line.split(",", 9)
        if f[3] == "Cap":
            out.append((seconds(f[1]), seconds(f[2]), " ".join(TAGS.sub("", f[9]).split())))
    return sorted(out)


def holes(events: list[tuple[float, float, str]]) -> list[tuple[float, float, str]]:
    """(gone at, back at, text) for every blink"""
    return [(a[1], b[0], a[2]) for a, b in pairwise(events)
            if a[2] == b[2] and 0.001 < b[0] - a[1] < GAP_S]


def cards_at(overlays: list[dict], t0: float, t1: float) -> str:
    named = []
    for o in overlays:
        edges = [(o["at"], "comes")] + ([(o["at"] + o["dur"], "leaves")] if "dur" in o else [])  # no length = on screen to the end
        for edge, verb in edges:
            if t0 - EDGE_S <= edge <= t1 + EDGE_S:
                named.append(f"card {o.get('id', '?')} {verb} at {edge:.2f} s")
    return ", ".join(named)


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: captions_continuity.py EDL.json", file=sys.stderr)
        return 2
    path = Path(argv[1])
    edl = json.loads(path.read_text())
    if not edl.get("subs"):
        print("captions_continuity: no burned captions")
        return 0
    events = captions((path.parent / edl["subs"]).read_text())
    if not events:
        print(f"captions_continuity: FAIL no caption event read from {edl['subs']}")
        return 1
    found = holes(events)
    for t0, t1, text in found:
        card = cards_at(edl.get("overlays") or [], t0, t1)
        print(f"captions_continuity: {text!r} gone {t0:.2f}-{t1:.2f} s and back" + (f" ({card})" if card else ""))
    print(f"captions_continuity: {'FAIL' if found else 'ok'} {len(found)} blink(s) in {len(events)} caption events")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
