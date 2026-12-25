#!/usr/bin/env python3
"""readiness.py: is the pipeline ready for full production of shorts? (Kamil 2026-12-05, phase A of docs/DIRECTION.md)

"upewnij się, że bramki są wyczulone na problemy, które zgłaszam + ponad to, co wychodzi z analiz tych innych kreatorów":
every Kamil remark and every lesson of the creator analyses is an item; an item is DONE only when a gate that fails a render
or a spec enforces it. A gate = {"file", "token"}: the file exists in the repo and the token (a test name, a function, a rule
id) occurs in it, checked here every run, so a gate that is renamed or deleted turns its item red instead of staying "done"
on paper. An item may be "skipped" only with a reason (listed, never silent).

Items (data, not code):
  style/NOTES_LOG.md          every row; "do zrobienia" or "zrobione" with no item in readiness_kamil.json = open (a gate named
                              only in prose is checked by nothing); "scalone z N" rides on row N
  style/readiness_kamil.json  Kamil's remarks on shorts -> gate   [{"id", "quote", "requirement", "gate": {file, token} | null, "why_no_gate" | "skip"}]
  style/readiness_refs.json   creator lessons -> gate             [{"id", "source", "lesson", "gate": ... | null, ...}]

  python3 readiness.py              -> writes docs/PRODUCTION-READINESS.md, exit 1 while any item is open (no gate, no reason)
  python3 readiness.py --check      -> the same check, no file written (run_short.sh runs it first)
  python3 readiness.py --phase D    -> also exit 1 while an item is "deferred" (to phase B/C): the gate before full production
  every mode                          -> also exit 1 while a note Kamil left on the preview page (style/kamil_inbox.jsonl,
                                       review_player.py) has no item: the system learns from it before
                                       any next run, dry or full (NOTES_LOG 124, 126). An item closes notes with "inbox": [ids] and a gate (the
                                       lesson for every next short) or "one_off": why the note teaches nothing general + "fixed": where that film was
                                       fixed (listed for Kamil)
An item may be "skipped" (rejected) only with a reason, or "deferred" with the phase that builds its gate; both listed.
"""
from __future__ import annotations

import datetime
import fcntl
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STATES = ("missing", "open", "inbox", "deferred", "skipped", "done")  # report order: what blocks first
SKIP_SCOPES = ("long", "publishing", "research")  # where a skipped Kamil remark lives instead of the short's render
DEFER_PHASES = ("B", "C", "next_long")  # docs/DIRECTION.md: B = rubric vs refs, C = creative palette; D (production) needs none left;
# next_long = "nastepnym razem na longu" (Kamil 2026-12-07): the next long does not start while one is left (--film long, run_v4.sh).
# Six such remarks had gone through that next long still deferred
SOURCES = (("kamil", "style/readiness_kamil.json", "quote", "requirement"), ("refs", "style/readiness_refs.json", "source", "lesson"))


# the shorts loop (run_short.sh) runs these; a gate in any other file guards nothing a short goes through. gfx/ (not
# gfx/test/) = the scene libraries render.mjs and scene_check.mjs load. One level deeper: a module a script of the loop
# imports or starts ("import color_ref", "breakout.py" in assemble.py). A test is never in the loop (run_short.sh runs no
# test; CI does): a gate of kind "test" names in "covers" the loop file whose behaviour it pins (pg-review r2 code-2)
LOOP = "run_short.sh"
COMMENT = re.compile(r"(#|//).*$", re.MULTILINE)


def in_loop(file: str, root: Path = ROOT, depth: int = 3) -> bool:
    """file is run by the shorts loop: run_short.sh names it, or a .py it names imports or starts it, followed through
    imports up to depth levels (2026-12-19: voice_clean moved from assemble.py into audio_mix.py, one level deeper)"""
    if file.startswith(("tests/", "gfx/test/")):
        return False
    if file == LOOP or file.startswith("gfx/"):
        return True
    loop = COMMENT.sub("", (root / LOOP).read_text()) if (root / LOOP).exists() else ""
    name = Path(file).name
    if name in loop:
        return True
    stem = re.escape(Path(file).stem)
    wants = re.compile(rf"^\s*(import|from)\s+{stem}\b|[\"'/]{stem}\.py[\"']", re.MULTILINE)
    seen: set[str] = set()
    level = {Path(py).name for py in re.findall(r"[\w/]+\.py", loop)}
    for _ in range(depth):
        nxt: set[str] = set()
        for n in sorted(level - seen):
            seen.add(n)
            p = root / n
            if not p.is_file() or n == name:
                continue
            text = p.read_text(errors="replace")
            if wants.search(text):
                return True
            nxt |= {m + ".py" for m in re.findall(r"^\s*(?:import|from)\s+(\w+)", text, re.MULTILINE) if (root / f"{m}.py").is_file()}
        level = nxt
    return False


def enforced_here(gate: dict, root: Path = ROOT) -> str | None:
    """None when the gate's own switch makes it fail a short; read from the source, not a hand-set flag:
      kind film_check  a style/checklist.json item for shorts with this metric or id that is not "level": "warn"
      kind style_diff  run_short.sh runs style_diff.py with --plan (gate mode; without it the table only reports)"""
    kind = gate.get("kind")
    if kind == "film_check":
        items = [i for i in json.loads((root / "style/checklist.json").read_text())["items"]
                 if gate["token"] in (i.get("metric"), i.get("id")) and i.get("fmt") == "short"]
        if not items:
            return f"no short item of style/checklist.json measures {gate['token']}"
        if all(i.get("level") == "warn" for i in items):
            return f"checklist {', '.join(i['id'] for i in items)} only warns"
    if kind == "style_diff":
        loop = COMMENT.sub("", (root / LOOP).read_text()) if (root / LOOP).exists() else ""
        if not re.search(r"style_diff\.py.*--plan", loop):
            return f"{LOOP} runs style_diff.py without --plan: a report, no gate"
    return None


def threshold_problem(expect: dict | None, root: Path = ROOT) -> str | None:
    """None when the gate's threshold is at least as strict as its remark or lesson (pg-review r4 product-2: K60 "<= 8 words"
    stood done on a 12-word limit). expect = {"item": checklist id | "file": a JSON file, "key": "value" | "args.min_share",
    "max": n | "min": n}: the value read there must be <= max / >= min, so loosening it turns the item open"""
    if not expect:
        return None
    if "item" in expect:
        found = [i for i in json.loads((root / "style/checklist.json").read_text())["items"] if i.get("id") == expect["item"]]
        node, where = (found[0] if found else None), f"style/checklist.json {expect['item']}"
    else:
        node, where = json.loads((root / expect["file"]).read_text()), expect["file"]
    for k in str(expect["key"]).split("."):
        node = node.get(k) if isinstance(node, dict) else None
    if not isinstance(node, (int, float)):
        return f"{where} › {expect['key']} is not a number: the threshold cannot be checked"
    if "max" in expect and node > expect["max"]:
        return f"{where} › {expect['key']} = {node}, looser than the remark's {expect['max']}"
    if "min" in expect and node < expect["min"]:
        return f"{where} › {expect['key']} = {node}, looser than the remark's {expect['min']}"
    return None


def used_elsewhere(token: str, defined_in: Path, root: Path) -> bool:
    """an exported check called from another script of the repo (checkActs from gfx/scene_lib.mjs); tests do not count"""
    rx = re.compile(rf"(?<![\w-]){re.escape(token)}(?![\w-])")
    for p in [*root.glob("*.py"), *root.glob("gfx/*.mjs")]:
        if p.resolve() != defined_in.resolve() and rx.search(COMMENT.sub("", p.read_text(errors="replace"))):
            return True
    return False


def gate_ok(gate: dict | None, root: Path = ROOT) -> str | None:
    """None = the gate works; else why not. The token is a whole word outside comments (a rule whose name is only left in
    a comment, or a longer name holding it, is not the gate: pg-review 2026-12-05); a report-only check is not a gate"""
    if not isinstance(gate, dict) or not gate.get("file") or not gate.get("token"):
        return "no gate"
    f = root / gate["file"]
    if not f.is_file():
        return f"gate file {gate['file']} missing"
    text = f.read_text(errors="replace")
    code = COMMENT.sub("", text) if f.suffix in (".py", ".mjs", ".js", ".sh") else text
    hits = len(re.findall(rf"(?<![\w-]){re.escape(str(gate['token']))}(?![\w-])", code))
    if not hits:
        return f"token {gate['token']!r} not in the code of {gate['file']}"
    # a name the gate file defines (a rule, a check function, a limit) must also be used there: a rule left out of
    # accepted.RULES or a check scene_check never calls fails nothing (pg-review r3 code-1)
    defined = re.search(rf"(?:\bdef|\bfunction|\bconst|\blet|\bclass)\s+{re.escape(str(gate['token']))}\b|^{re.escape(str(gate['token']))}\s*[:=]",
                        code, re.MULTILINE)
    if defined and gate.get("kind") not in ("test", "film_check") and hits < 2 and not used_elsewhere(str(gate["token"]), f, root):
        return f"{gate['file']} defines {gate['token']!r} but never uses it: armed nowhere"  # film_check: its checklist item arms it
    if gate.get("kind") == "test":  # the token names ONE test: an assertion shared by others is no proof (pg-review r2 product-1)
        if hits != 1:
            return f"test token {gate['token']!r} occurs {hits}x in {gate['file']}: name one test, not a shared call"
        if not gate.get("covers"):
            return f"test gate {gate['token']!r} names no loop file in 'covers' (run_short.sh runs no test)"
    if gate.get("enforced") is False:
        return f"{gate['file']} › {gate['token']} only reports, it fails nothing"
    derived = enforced_here(gate, root) or threshold_problem(gate.get("expect"), root)
    if derived:
        return derived
    # a checklist item runs inside film_check; a test pins the loop file it covers
    runner = "film_check.py" if gate.get("kind") == "film_check" else gate["covers"] if gate.get("kind") == "test" else gate["file"]
    if not in_loop(runner, root):
        return f"{runner} is not run by {LOOP} (the shorts loop)"
    return None


def items(root: Path = ROOT) -> list[dict]:
    out = []
    for group, rel, src_key, what_key in SOURCES:
        p = root / rel
        if not p.exists():
            out.append({"group": group, "id": rel, "what": f"{rel} missing", "src": "", "state": "missing", "why": "the item list is not written yet"})
            continue
        rows = json.loads(p.read_text())
        if not rows:  # an empty list is no proof of readiness (pg-review 2026-12-05)
            out.append({"group": group, "id": rel, "what": f"{rel} is empty", "src": "", "state": "missing", "why": "no items listed"})
        for it in rows:
            bad = gate_ok(it.get("gate"), root)
            skip, defer = it.get("skip"), it.get("defer")
            # a deferral names the phase that closes it: that phase turns it into a gate (done) or a skip with a reason, the
            # session decides (docs/DIRECTION.md "decide, don't ask"); a deferral with no phase has no owner (pg-review r2 product-3)
            # a gate looser than its lesson (max_gap 8 s vs the refs' 5 s) is not done: "gap" names the difference and the
            # phase that sets the threshold from our renders vs the refs (pg-review r3 product-1)
            if bad is None and it.get("gap"):
                bad, defer = it["gap"], it["gap"]
            # a Kamil remark about the short itself is never rejected by a session: it is gated or deferred; a skip is for a
            # remark outside the shorts render loop, and it names which (pg-review r4 product-3)
            # a Kamil remark deferred to B/C closes only with a gate: a skip needs "measure_proof" (a measured reason with its
            # file), not an opinion (orchestrator 2026-12-05, pg-review r5 product-3); "defer_phase" stays on the item as history
            if group == "kamil" and skip and bad is not None and it.get("defer_phase") and not it.get("measure_proof"):
                skip, bad = None, "a deferred Kamil remark closes with a gate, or a skip with 'measure_proof' (a measurement, not an opinion)"
            if group == "kamil" and skip and bad is not None and it.get("scope") not in SKIP_SCOPES:
                skip, bad = None, f"a Kamil remark skipped with no 'scope' in {SKIP_SCOPES}: a remark on the short is gated or deferred"
            if defer and it.get("defer_phase") not in DEFER_PHASES:
                defer, bad = None, f"deferred with no 'defer_phase' in {DEFER_PHASES}: nobody closes it"
            if group == "kamil" and it.get("one_off") and it.get("fixed") and it.get("gate") is None and it.get("inbox"):
                skip, bad = f"one film's fix only: {it['one_off']}", "one_off"
            state = "done" if bad is None else "skipped" if skip else "deferred" if defer else "open"
            out.append({"group": group, "id": it.get("id", "?"), "what": it.get(what_key, ""), "src": it.get(src_key, ""), "gate": it.get("gate"),
                        "defer_phase": it.get("defer_phase"), "film_fix": it.get("film_fix"), "notes_log": it.get("notes_log"),
                        "state": state, "scope": it.get("scope", ""), "why": skip or defer or (bad if bad != "no gate" else it.get("why_no_gate", "no gate"))})
    # a NOTES_LOG row is an open Kamil remark unless a kamil item with that notes_log row gates it (or skips/defers it with a
    # reason): "do zrobienia" is plainly open, and "zrobione" with only a rule named in prose is a claim nothing re-checks
    # (Kamil 2026-12-05 "czy jakieś inne zgłoszenia przechodzą bez ulepszenia i pilnowania?": 56 such rows); "scalone" points
    # at the row that carries it
    kamil = root / SOURCES[0][1]
    covered = {i.get("notes_log") for i in (json.loads(kamil.read_text()) if kamil.exists() else [])
               if gate_ok(i.get("gate"), root) is None or i.get("skip") or i.get("defer")}
    why = {"do zrobienia": "NOTES_LOG row still 'do zrobienia' and no item gates it",
           "zrobione": "NOTES_LOG row 'zrobione' but no item names its gate: the rule is prose only, nothing re-checks it"}
    # a note Kamil sent from the preview page is a remark too (NOTES_LOG 124): it waits in the inbox until an item turns it
    # into a gate for every next short, or says why it is one film's fix only ("one_off", listed for him as a rejection)
    rows_k = json.loads(kamil.read_text()) if kamil.exists() else []
    learned = {x for i in rows_k if gate_ok(i.get("gate"), root) is None or (i.get("one_off") and i.get("fixed") and i.get("gate") is None)
               for x in i.get("inbox", [])}
    for n in inbox(root):
        if n.get("id") not in learned:
            out.append({"group": "kamil", "id": f"INBOX {n.get('id')}", "what": f"{n.get('short', '?')} @{n.get('t')}: {n.get('text', '')}",
                        "src": "style/kamil_inbox.jsonl", "state": "inbox",
                        "why": "a preview note not learned yet: an item with this inbox id and a gate, or one_off with why + fixed (where the film was fixed)"})
    for row, st, quote in notes_table(root):
        if st in why and row not in covered:
            out.append({"group": "kamil", "id": f"NOTES_LOG {row}", "what": quote, "src": "style/NOTES_LOG.md", "state": "open", "why": why[st]})
    return out


def inbox(root: Path = ROOT) -> list[dict]:
    """the notes Kamil sent from the preview page (review_player.py); a line that does not parse is kept as an open note"""
    f = root / "style/kamil_inbox.jsonl"
    out = []
    seen = set()  # a note sent twice (its marker not saved after the append) counts once (pg-review r2 data-1)
    text = ""
    if f.exists():
        with f.open() as fh:  # the shared lock: review_player.py appends under an exclusive one, no half line read
            fcntl.flock(fh, fcntl.LOCK_SH); text = fh.read(); fcntl.flock(fh, fcntl.LOCK_UN)
    for i, line in enumerate(text.splitlines()):
        if line.strip():
            try: n = json.loads(line)
            except ValueError: n = None
            if not (isinstance(n, dict) and isinstance(n.get("id"), str) and n["id"]):  # not a note with an id: kept open by its text
                # id from the text, not the position: a line added above must not rename it (pg-review code-4)
                out.append({"id": "bad" + hashlib.sha1(line.encode()).hexdigest()[:10], "text": f"unreadable inbox line {i + 1}"}); continue
            if n["id"] not in seen: seen.add(n["id"]); out.append(n)  # dedup only real ids (pg-review session data-2)
    return out


def notes_table(root: Path = ROOT) -> list[tuple[int, str, str]]:
    """(row, status, Kamil's words) of every NOTES_LOG row; a table that no longer parses is an error, not zero rows"""
    rows = []
    for line in (root / "style/NOTES_LOG.md").read_text().splitlines():
        if re.match(r"^\| \d+ \|", line):
            c = [x.strip() for x in line.strip().strip("|").split("|")]
            rows.append((int(c[0]), c[-1], c[3] if len(c) > 4 else ""))
    if not rows:
        raise SystemExit("readiness: style/NOTES_LOG.md has no '| n | ...' rows: the table format changed, fix notes_table")
    return rows


def notes_rows(root: Path = ROOT) -> dict:
    counts: dict[str, int] = {}
    for _, st, _ in notes_table(root):
        key = "zrobione" if st == "zrobione" else "do zrobienia" if st == "do zrobienia" else "scalone" if st.startswith("scalone") else "other"
        counts[key] = counts.get(key, 0) + 1
    return counts


def report(its: list[dict], notes: dict) -> str:
    n = {s: sum(1 for i in its if i["state"] == s) for s in STATES}
    L = ["# Production readiness (generated by readiness.py, do not edit by hand)", "",
         "Phase A of docs/DIRECTION.md: every Kamil remark and every creator lesson -> a gate that fails a render or a spec (ADR-0040).",
         f"Done {n['done']}, open {n['open']}, preview notes not learned {n['inbox']}, deferred {n['deferred']}, skipped {n['skipped']}, missing lists {n['missing']}.", "",
         ("- **done**: the gate's code holds its token outside comments, it fails (not only reports: checklist level, style_diff --plan) "
          "and run_short.sh runs it (or a script it runs imports or starts it). A gate of kind test names ONE test and the loop file "
          "it pins (`covers`); CI runs the test, not run_short.sh. Done proves the gate is present, armed and in the loop; that it "
          "catches the problem is proven by its test (named in the item's NOTES_LOG row or commit), not by this table."),
         ("- **deferred**: no gate today; `defer_phase` (B or C) names the phase that closes it: a gate (done) or a skip with a "
          "reason, decided by that phase's session. `readiness.py --phase D` fails while any is left: no full production before."),
         "- **skipped**: rejected with a reason (out of the shorts loop, conflicts with a later Kamil rule, no measure).",
         f"- NOTES_LOG rows: {', '.join(f'{k} {v}' for k, v in sorted(notes.items()))}.", ""]
    # a Kamil remark the session rejected is his call to confirm: listed on top, not buried in the table (pg-review r3 product-2)
    rej = [i for i in its if i["group"] == "kamil" and i["state"] == "skipped"]
    L += [f"## Kamil's remarks rejected by the session, for Kamil to confirm or overturn ({len(rej)})", "",
          "Overturn = say so; the remark gets a gate in the next phase. Silence keeps the skip and its reason.", ""]
    L += [f"- **{i['id']}** ({i.get('scope') or '?'}) {i['what']!s}: {i['why']}" for i in sorted(rej, key=lambda i: i["id"])] + [""]
    for group, title in (("kamil", "Kamil's remarks"), ("refs", "Creator lessons")):
        g = [i for i in its if i["group"] == group]
        L += [f"## {title} ({sum(i['state'] == 'done' for i in g)}/{len(g)} with a gate present, armed and in the loop)","", "| id | state | item | gate / why not |", "|---|---|---|---|"]
        for i in sorted(g, key=lambda i: (STATES.index(i["state"]) * -1, i["id"])):
            gt = f"`{i['gate']['file']}` › `{i['gate']['token']}`" if i["state"] == "done" else i["why"]
            what = str(i["what"]).replace("|", "/")
            L.append(f"| {i['id']} | {i['state']} | {what} | {str(gt).replace('|', '/')} |")
        L.append("")
    return "\n".join(L)


DEMO_MAX, DEMO_DAYS = 2, 2  # Kamil 2026-12-05 "zrob mi realnie chociaz dwa shorty ... i wtedy zapauzuj to ogladne": two, not a batch


def demo_fresh(date: str, today: datetime.date | None = None) -> bool:
    """the ask is DEMO_DAYS old at most (an ISO date, not in the future)"""
    try:
        age = ((today or datetime.datetime.now().astimezone().date()) - datetime.date.fromisoformat(date.strip())).days
    except ValueError:
        return False
    return 0 <= age <= DEMO_DAYS


def demo_runs(root: Path = ROOT) -> dict[str, str]:
    """style/demo_runs.json: the work dirs Kamil asked to SEE while the inbox is still open (NOTES_LOG 130). A run there goes
    on with the notes unlearned, named as a demo; every other run still waits (NOTES_LOG 126). {work dir: Kamil's words};
    an entry without his words and a date, a date older than DEMO_DAYS (or unreadable: the ask has run out, a stale entry
    never reopens the gate), or a list longer than DEMO_MAX, lets nothing through (a batch is not a demo)"""
    try:
        rows = json.loads((root / "style/demo_runs.json").read_text())
    except (OSError, ValueError):
        return {}
    if not isinstance(rows, list) or len(rows) > DEMO_MAX:
        return {}
    ok = [r for r in rows if isinstance(r, dict) and all(isinstance(r.get(k), str) and r[k].strip() for k in ("work", "quote", "date"))
          and demo_fresh(r["date"])]
    return {str(Path(r["work"]).expanduser().resolve()): r["quote"] for r in ok} if len(ok) == len(rows) else {}


def main(argv: list[str]) -> int:
    its, notes = items(ROOT), notes_rows(ROOT)  # read at call time: a test points ROOT at its own tree
    if "--check" not in argv:
        (ROOT / "docs/PRODUCTION-READINESS.md").write_text(report(its, notes) + "\n")
    failing = ("open", "missing", "deferred") if "--phase" in argv and argv[argv.index("--phase") + 1:][:1] == ["D"] else ("open", "missing")
    # every note Kamil left is learned before ANY next run, a dry one too (NOTES_LOG 126): dry runs went on with the inbox open
    # and seven shorts repeated the notes of the first two; "--full" is still accepted and changes nothing
    failing = (*failing, "inbox")
    demo = demo_runs(ROOT).get(str(Path.cwd().resolve())) if "--check" in argv else None
    if demo:  # asked for by Kamil before the notes are learned: this work dir only, said out loud in the run's log
        waiting = sum(1 for i in its if i["state"] == "inbox")
        print(f"DEMO run (style/demo_runs.json, Kamil: {demo!r}): {waiting} inbox notes not learned yet, they still block every other run")
        failing = tuple(s for s in failing if s != "inbox")
    film = argv[argv.index("--film") + 1] if "--film" in argv and argv.index("--film") + 1 < len(argv) else None
    bad = [i for i in its if i["state"] in failing or (film == "long" and i["state"] == "deferred" and i.get("defer_phase") == "next_long")]
    # a remark that had to land in THIS long ("film_fix": "long") is not done by its gate alone: its NOTES_LOG row says "zrobione"
    # only once the film carries the fix
    # a dry run is how the fix gets into the film, so only the full render ("--render") waits for it
    full = film == "long" and "--render" in argv
    status = {n: st for n, st, _ in notes_table(ROOT)} if full else {}
    unfixed = [i for i in its if full and i.get("film_fix") == "long" and status.get(i.get("notes_log") or -1) != "zrobione"]
    for i in unfixed:
        print(f"FILM {i['group']} {i['id']}: NOTES_LOG row {i.get('notes_log')} is {status.get(i.get('notes_log') or -1)!r}: the gate exists, "
              "the fix is not in this long yet (set the row to 'zrobione' when the film carries it)")
    bad += unfixed
    for i in bad:
        print(f"{i['state'].upper()} {i['group']} {i['id']}: {i['what']} -> {i['why']}")
    n = {s: sum(1 for i in its if i["state"] == s) for s in STATES}
    print(f"readiness: done {n['done']}, deferred {n['deferred']}, skipped {n['skipped']}, open {n['open']}, inbox {n['inbox']}, missing {n['missing']} "
          f"of {len(its)}; NOTES_LOG {notes}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
