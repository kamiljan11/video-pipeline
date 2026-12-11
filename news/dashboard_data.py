"""Data for the system's own dashboard (claude.ai artifact "Nowości AI: dziennik systemu").

    python3 dashboard_data.py --month 2026-11 [--episode <folder with script.json>]
    -> dash/blocks.json, dash/pool.json, dash/episode.json, dash/notes.json   (rows, uploaded to the artifact)

blocks   = block registry (blocks.json) + how many stories each block got per month
pool     = every collected candidate of the month: strength (publishers), block, picked for the top or not
episode  = the stories that went into the episode: block, title, date, every source link
notes    = the system's notebook (notes.jsonl): decisions, rejections with reason, new blocks; append with note()
"""
import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

import blocks as bl
import paths

OUT = paths.DATA / "dash"
NOTES = paths.NOTES


def note(kind, text, month=None, ref=None):
    """Append one line to the system's notebook (kind: decision | rejected | new-block | quality | todo).
    ref: the story title the note decides about (blocks.py gate looks for it)."""
    row = {"at": datetime.now(UTC).isoformat(timespec="seconds"), "month": month, "kind": kind, "text": text}
    if ref:
        row["ref"] = ref
    with open(NOTES, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def load_candidates(month):
    rows = []
    for name in (f"candidates-{month}.json", f"candidates-pl-{month}.json"):
        p = paths.COLLECT / name
        if p.exists():
            d = json.loads(p.read_text(encoding="utf-8"))
            rows += d if isinstance(d, list) else d.get("stories", [])
    return rows


def pool_rows(cands, reg, month, top):
    plan = bl.plan(cands, json.loads(json.dumps(reg)), month, top=top)
    picked = {id(s): b for b, ss in plan["blocks"].items() for s in ss}
    picked.update({id(s): "" for s in plan["new"]})
    out = []
    for s in sorted(cands, key=bl.strength, reverse=True):
        out.append({"month": month, "title": s.get("title", ""), "publishers": bl.strength(s),
                    "block": picked.get(id(s)) or (bl.assign(s, reg) or ""), "top": id(s) in picked,
                    "source": "pl" if s.get("source") and not s.get("aggregator") else "world",
                    "link": s.get("link", "")})
    return out


def episode_rows(script, month):
    out = []
    for s in script["segments"]:
        for i, url in enumerate(s.get("sources", [])):
            out.append({"month": month, "segment": s["id"], "block": s.get("block", ""),
                        "story": (s.get("card") or {}).get("title", s["id"]), "date": s.get("event_date", ""),
                        "rank": i + 1, "url": url})
    return out


def block_rows(reg, pool, episode):
    rows = []
    for b in reg["blocks"]:
        rows.append({"block": b["id"], "name": b.get("name", b["id"]), "months_used": len(b.get("months", [])),
                     "last_month": max(b.get("months", []), default=""), "auto_created": b.get("auto", ""),
                     "pool_top": sum(1 for r in pool if r["block"] == b["id"] and r["top"]),
                     "episode_stories": len({r["segment"] for r in episode if r["block"].lower() == b["name"].lower()}),
                     "keywords": ", ".join(b.get("keywords", [])[:8])})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--month", required=True)
    ap.add_argument("--episode", default=str(paths.EPISODE))
    ap.add_argument("--top", type=int, default=30)
    a = ap.parse_args()
    reg = bl.load()
    pool = pool_rows(load_candidates(a.month), reg, a.month, a.top)
    episode = episode_rows(json.loads((Path(a.episode) / "script.json").read_text(encoding="utf-8")), a.month)
    notes = [json.loads(x) for x in NOTES.read_text(encoding="utf-8").splitlines()] if NOTES.exists() else []
    OUT.mkdir(exist_ok=True)
    for name, rows in (("blocks", block_rows(reg, pool, episode)), ("pool", pool), ("episode", episode), ("notes", notes)):
        (OUT / f"{name}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=0), encoding="utf-8")
        print(f"dash/{name}.json: {len(rows)} rows")


if __name__ == "__main__":
    main()
