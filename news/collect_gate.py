"""B1, before anything is written: is the month's collection big and healthy enough to make an episode from?
Stops when too few stories are CONFIRMED (>= 2 reputable publishers) in either pool, or when too many cross-checks
failed (a feed down, Google News answering 429): a thin month must be noticed, not filled with weak stories.
    python3 collect_gate.py collect/candidates-YYYY-MM.json collect/candidates-pl-YYYY-MM.json   # exit 0 = pass
"""
import json
import sys
from pathlib import Path

MIN_WORLD = 10      # confirmed world stories (November 2026: 15)
MIN_POLAND = 10     # confirmed Polish stories (November 2026: 22)
MIN_TOTAL = 20
MAX_ERROR_SHARE = 0.2  # share of candidates whose cross-check raised an error


def problems(world, poland):
    out = []
    conf = {"world": sum(s.get("status") == "CONFIRMED" for s in world),
            "poland": sum(s.get("status") == "CONFIRMED" for s in poland)}
    for pool, stories, need in (("world", world, MIN_WORLD), ("poland", poland, MIN_POLAND)):
        if not stories:
            out.append(f"{pool}: no candidates at all (collector did not run or the feed is down)")
            continue
        if conf[pool] < need:
            out.append(f"{pool}: {conf[pool]} confirmed, need {need}")
        errors = sum("error" in s for s in stories)
        if errors > MAX_ERROR_SHARE * len(stories):
            first = next(s["error"] for s in stories if "error" in s)
            out.append(f"{pool}: {errors}/{len(stories)} cross-checks failed (first: {first}); wait and collect again")
    if sum(conf.values()) < MIN_TOTAL:
        out.append(f"total: {sum(conf.values())} confirmed, need {MIN_TOTAL}")
    return out, conf


def main():
    world, poland = (json.loads(Path(p).read_text(encoding="utf-8")) for p in sys.argv[1:3])
    probs, conf = problems(world, poland)
    for p in probs:
        print("FAIL", p)
    print(f"B1 {'OK' if not probs else 'FAILED'}: confirmed world {conf['world']}, poland {conf['poland']}")
    sys.exit(1 if probs else 0)


if __name__ == "__main__":
    main()
