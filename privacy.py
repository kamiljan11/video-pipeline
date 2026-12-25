#!/usr/bin/env python3
"""privacy.py: no client data readable on an app screen the film shows (gate privacy.ocr).

Kamil 2026-12-14 (NOTES_LOG 212): "narysuj telefon i na nim niech sie pojawiają ekrany z real aplikacji ... blurruj dane
klientow". The captures were blurred by hand and nothing in code read them. This reads every capture with local OCR
(tesseract, no network) and fails on text that looks like a client's data: e-mail, phone, licence plate, national and tax
numbers, names from a local client list when one is given, and a person's name with no list (person_name: a capitalised
first name of style/first_names_pl.txt next to another capitalised word, so no client data has to be copied to disk for the
gate; style/privacy_allow.txt and plan "privacy_allow" name who may be read: the author, the people a cited article names).
Which numbers count is data: style/privacy.json (built in: Poland and Iceland; "extra" adds patterns of your country). A match
is reported by type and box; the value is always masked, never printed whole (the log is not a place for client data either).

What a film can show, all of it read (SHOWN in privacy_shown.py is the one list of the keys that take a file or an address):
  - every picture and clip in <work>/app_screens/ (the captures taken for the film);
  - every picture a card shows: "shots" of the drawn phone, "img" of any piece or web card, an avatar, a logo, a prop from a
    file, a picture inside inline svg or html, the page a web card opens (taken by gfx/webshot.mjs);
  - every source window of the EDL (a page, or the author's own tool recorded): frames sampled with ffmpeg;
  - every b-roll clip of the EDL, the part the film plays.
A picture that cannot be read here (on the web, missing, an unknown kind of file) stops the film like a readable name.
Not read: the main recording itself, and what the author types on a card (docs/PRIVACY.md, "What it cannot do").

CLI:
  privacy.py check plan.json [--names FILE] [--json]   every capture the film shows; work = the plan's folder
  privacy.py scan FILE... [--names FILE] [--json]       the same patterns on given pictures or videos
Names: --names FILE (one name per line), else <work>/privacy_names.txt. `check` FAILS when a film shows a capture and the
list is missing: an empty list is written on purpose as "# none: <reason>". The list stays in the work folder, never in git. Exit 0 = nothing readable, 1 = a match or a capture that cannot be read, 2 = bad input / no tesseract.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from privacy_names import People, load_names, load_people, names_problem, people_problem
from privacy_patterns import mask
from privacy_read import TESSERACT, Result, scan
from privacy_shown import Shown, shown

GATE = "privacy.ocr"
NAMES_FILE = "privacy_names.txt"

DATED = re.compile(r"\b20\d\d-\d\d-\d\d\b")


def dated_reason(v: object) -> str:
    """one rule for every exemption a plan makes: "YYYY-MM-DD: why", ten characters of why or more; "" = no exemption"""
    v = v.strip() if isinstance(v, str) else ""
    return v if DATED.search(v) and len(DATED.sub("", v).strip(" :,-")) >= 10 else ""


@dataclass
class Exemptions:
    """what the plan leaves out, each with its dated reason: a page (privacy_public), the names on a page
    (privacy_people_public), a name (privacy_allow). A row without one leaves nothing out and is named"""
    public: dict[str, str]
    people: dict[str, str]
    allow: dict[str, str]
    bad: list[str]


def exemptions(plan: dict) -> Exemptions:
    bad: list[str] = []

    def rows(key: str, given: object, show: Callable[[str], str] = str) -> dict[str, str]:
        given = dict.fromkeys(given, "") if isinstance(given, list) else given if isinstance(given, dict) else {}
        bad.extend(f"{key} {show(str(k))!r}: no dated reason (\"YYYY-MM-DD: why\", ten characters or more), so it leaves nothing out"
                   for k, v in given.items() if not dated_reason(v))
        return {str(k): dated_reason(v) for k, v in given.items() if dated_reason(v)}
    return Exemptions(rows("privacy_public", plan.get("privacy_public")), rows("privacy_people_public", plan.get("privacy_people_public")),
                      rows("privacy_allow", plan.get("privacy_allow"), mask), bad)  # a name goes to the log masked, like every other


def report(results: list[Result], bad: list[Shown], as_json: bool, names_bad: str = "", notes: list[str] | None = None,
           people: People | None = None) -> int:
    """bad: what could not be read at all; notes: the plan's exemptions with their reasons; people: whose names were let through"""
    failed = bool(bad) or bool(names_bad) or any(r.hits or r.error for r in results)
    let = [f"{mask(x)}: {people.why.get(x) or ALLOWED_HERE}" for x in sorted(people.let)] if people else []
    if as_json:
        print(json.dumps({"gate": GATE, "ok": not failed, "unread": [{"where": s.what, "ref": s.ref[:80], "why": s.why} for s in bad],
                          "names": names_bad or "ok", "exempt": notes or [], "let_through": let,
                          "captures": [{"capture": r.capture, "where": r.where, "words": r.words, "error": r.error,
                                        "hits": [{"kind": h.kind, "masked": h.masked, "box": h.box} for h in r.hits]}
                                       for r in results]}, ensure_ascii=False, indent=1))
        return 1 if failed else 0
    if names_bad: print(f"FAIL {GATE} client names: {names_bad}")
    for n in notes or []: print(f"{GATE}: {n}")
    for s in bad: print(f"FAIL {GATE} {s.what} {s.ref[:80]}: {s.why}")
    by: dict[str, list[Result]] = {}
    for r in results: by.setdefault(r.capture, []).append(r)
    for cap, rs in by.items():
        hits = [(r, h) for r in rs for h in r.hits]
        errs = [r for r in rs if r.error]
        for r in errs: print(f"FAIL {GATE} {cap}{' ' + r.where if r.where else ''}: {r.error}")
        for r, h in hits:
            x, y, w, hh = h.box
            print(f"FAIL {GATE} {cap}{' ' + r.where if r.where else ''}: {h.kind} {h.masked!r} at x={x} y={y} w={w} h={hh}"
                  " (readable: blur it in the capture and take it again)")
        if not hits and not errs:
            n = max(r.words for r in rs)
            print(f"OK {GATE} {cap}: {n} words read{f' in {len(rs)} frames' if len(rs) > 1 else ''}, no client data" + ("" if n else " (a picture without words)"))
    for line in let: print(f"{GATE}: a name was read and let through, {line}")
    print(f"{GATE}: {'FAIL' if failed else 'OK'} ({len(by)} capture(s) read)")
    return 1 if failed else 0


ALLOWED_HERE = "style/privacy_allow.txt"


def check(plan_path: Path, names_file: Path | None, as_json: bool) -> int:
    plan = json.loads(plan_path.read_text())
    ex = exemptions(plan)
    with tempfile.TemporaryDirectory(prefix="privacy_") as d:
        film = shown(plan_path, Path(d))
        if not film:
            print(json.dumps({"gate": GATE, "ok": True, "unread": [], "captures": []}) if as_json else f"{GATE}: OK (the film shows no picture or clip)")
            return 0
        notes = [f"{s.what} not read: {ex.public[s.key]}" for s in film if s.public and s.key in ex.public]
        film = [s for s in film if not (s.public and s.key in ex.public)]
        notes += [f"names on {s.what} not read as clients: {ex.people[s.key]}" for s in film if s.key in ex.people]
        notes += [f"{mask(x)!r} may be read: {w}" for x, w in ex.allow.items()] + ex.bad
        nfile = names_file or plan_path.resolve().parent / NAMES_FILE
        names, people = load_names(nfile), load_people(extra=ex.allow)
        whole = {s.path.resolve() for s in film if s.path and s.key not in ex.people}  # a file used twice: the strictest use counts
        results, done = [], set()
        for s in film:
            if s.path is None: continue
            once = (s.path.resolve(), s.span)
            if once in done: continue
            done.add(once)
            results += scan(s.path, names, people if s.path.resolve() in whole else None, s.app, s.span)
        need = any(s.listed for s in film)  # a logo, a drawing, a stock clip or a public page alone needs no list of clients
        if not as_json: print(f"{GATE}: {len(done)} picture(s) and clip(s), {len(names)} client name(s) from {nfile.name}")
        return report(results, [s for s in film if s.path is None], as_json,
                      "; ".join(x for x in (names_problem(nfile) if need else "", people_problem(people)) if x), notes, people)


def main(argv: list[str]) -> int:
    as_json = "--json" in argv
    argv = [a for a in argv if a != "--json"]
    names_file: Path | None = None
    if "--names" in argv:
        i = argv.index("--names")
        if i + 1 >= len(argv): print("privacy: --names needs a file", file=sys.stderr); return 2
        names_file = Path(argv[i + 1]); del argv[i:i + 2]
        if not names_file.is_file(): print(f"privacy: names file not found: {names_file}", file=sys.stderr); return 2
    if len(argv) < 2 or argv[0] not in ("check", "scan"):
        print(__doc__, file=sys.stderr); return 2
    if not shutil.which(TESSERACT) or not shutil.which("ffmpeg"):
        print(f"privacy: {TESSERACT} or ffmpeg not found: the gate cannot read the captures (apt install tesseract-ocr "
              "tesseract-ocr-pol)", file=sys.stderr)
        return 2
    if argv[0] == "scan":
        names, people = load_names(names_file), load_people()
        return report([r for a in argv[1:] for r in scan(Path(a), names, people)], [], as_json, people_problem(people), people=people)
    try: return check(Path(argv[1]), names_file, as_json)
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired) as e:
        print(f"privacy: cannot read the film's plan, specs or EDL ({argv[1]}): {e}", file=sys.stderr); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
