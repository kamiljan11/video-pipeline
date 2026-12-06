"""cold_read.py: the "a stranger gets it" gate of a post graphic or a carousel (Kamil 2026-12-06: "osoba bez kontekstu
powinna byc w stanie zrozumiec"; "Najpierw: porcje." on a graphic meant nothing without the film).

Every text unit a feed reader sees without the film (each slide, the post graphic, line 1 of the post) is read by a
reader WITHOUT the film's context (a fresh agent, or a person), who writes what the unit tells them and whether it is
clear. The verdicts sit in <item>/cold_read.json, bound to the texts by a sha: a changed text = a stale read = a problem.

    python3 cold_read.py units <item dir>...                   the units to read, as JSON (give them to the fresh reader)
    python3 cold_read.py record <item dir> <verdicts.json>     [{"id", "clear": true|false, "reader_says"}] -> cold_read.json
    python3 cold_read.py check <item dir>...                   the gate alone (rc 1 on a problem)

post_check.problems() and ig_check.carousel_notes() call problems(). VP_COLD_READ=off turns it off (unit tests of the
other checks, whose fixtures are not real posts)."""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

OFF_ENV = "VP_COLD_READ"
FILE = "cold_read.json"
SLIDE_FIELDS = ("kicker", "num", "head", "title", "text", "prompt", "sub", "call")


def _join(parts: list) -> str:
    return " ".join(str(p).strip() for p in parts if isinstance(p, (str, int)) and str(p).strip())


def units(d: Path) -> list[dict]:
    """[{id, text}] in reading order: slide_NN of carousel.json, or "graphic" of grafika.json; then "line1" of the post"""
    out = []
    cj, gj, lj = d / "carousel.json", d / "grafika.json", d / "linkedin.json"
    if cj.exists():
        for i, s in enumerate(json.loads(cj.read_text(encoding="utf-8")).get("slides", []), 1):
            out.append({"id": f"slide_{i:02d}", "text": _join([s.get(k) for k in SLIDE_FIELDS])})
    elif gj.exists():
        g = json.loads(gj.read_text(encoding="utf-8"))
        # the same fields as gfxWords() in gfx/post_gfx.mjs: every word the picture shows (review r3: a table was read on its title)
        parts = [g.get("kicker"), g.get("title"), g.get("quote"), g.get("note"), *(g.get("head") or [])]
        for r in g.get("rows") or []: parts += r if isinstance(r, list) else []
        for it in g.get("items") or []:
            if isinstance(it, dict):
                parts += [it.get("h"), it.get("t"), it.get("label")]
                if isinstance(it.get("value"), (int, float)): parts.append(f"{it['value']:g}{g.get('unit') or ''}")
        for c in g.get("cols") or []: parts += [c.get("head"), *(c.get("lines") or [])] if isinstance(c, dict) else []
        out.append({"id": "graphic", "text": _join(parts)})
    if lj.exists():
        text = json.loads(lj.read_text(encoding="utf-8")).get("text") or ""
        line1 = next((ln for ln in text.splitlines() if ln.strip()), "")
        if line1: out.append({"id": "line1", "text": line1.strip()})
    return out


def sha(us: list[dict]) -> str:
    return hashlib.sha256(json.dumps(us, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def problems(d: Path) -> list[str]:
    if os.environ.get(OFF_ENV) == "off": return []
    try: us = units(d)
    except (OSError, ValueError, AttributeError, TypeError) as e: return [f"cold read: the texts cannot be read ({e})"]  # a bad shape is a named problem, not a traceback (review r4)
    if not us: return []
    f = d / FILE
    if not f.exists(): return [f"no {FILE}: no reader without the film's context has read the texts (python3 cold_read.py units {d.name})"]
    try: rec = json.loads(f.read_text(encoding="utf-8"))
    except ValueError as e: return [f"{FILE} is not JSON ({e})"]
    if not isinstance(rec, dict) or not isinstance(rec.get("verdicts", []), list): return [f"{FILE} = {{\"sha\", \"units\", \"verdicts\": [...]}} (record it with cold_read.py record)"]
    if rec.get("sha") != sha(us): return [f"{FILE} is stale: the texts changed after the cold read, read them again"]
    got = {str(v.get("id")): v for v in rec.get("verdicts", []) if isinstance(v, dict)}
    out = [f"cold read: {u['id']} was not read" for u in us if u["id"] not in got]
    out += [f"cold read: a reader without context did not get {v['id']} (\"{str(v.get('reader_says', ''))[:140]}\")"
            for u in us if (v := got.get(u["id"])) and v.get("clear") is not True]
    return out


def record(d: Path, verdicts: list[dict]) -> Path:
    us = units(d)
    ids = {u["id"] for u in us}
    missing = ids - {v.get("id") for v in verdicts}
    if missing: raise ValueError(f"no verdict for {', '.join(sorted(missing))}")
    bad = [v for v in verdicts if v.get("id") in ids and (not isinstance(v.get("clear"), bool) or not str(v.get("reader_says", "")).strip())]
    if bad: raise ValueError(f"each verdict needs \"clear\": true|false and what the reader understood (\"reader_says\"): {bad[0]}")
    f = d / FILE
    f.write_text(json.dumps({"sha": sha(us), "units": us, "verdicts": [v for v in verdicts if v.get("id") in ids]},
                            ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return f


def main(argv: list[str]) -> int:
    if not argv: print(__doc__); return 2
    cmd, rest = argv[0], argv[1:]
    if cmd == "units":
        print(json.dumps({str(Path(a)): units(Path(a)) for a in rest}, ensure_ascii=False, indent=1)); return 0
    if cmd == "record":
        print(record(Path(rest[0]), json.loads(Path(rest[1]).read_text(encoding="utf-8")))); return 0
    if cmd == "check":
        bad = [(a, p) for a in rest for p in problems(Path(a))]
        bad += [(a, "nothing to read: no carousel.json, grafika.json or linkedin.json") for a in rest if not units(Path(a))]
        for a, p in bad: print(f"{Path(a).name}: {p}")
        return 1 if bad else 0
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
