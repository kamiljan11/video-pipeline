#!/usr/bin/env python3
"""Decisions of the owner that must reach the scripts, not only the notes.

A register row holds the decision and how to see that it is applied. It never says "done": the status is worked out each time.
  proven  a command shows the behaviour (exit 0)
  wired   the line that enforces it stands in the named script (comments do not count, see code_lines)
  BROKEN  the check fails: the decision is not applied
  HOLE    nobody has said yet where it is enforced
  ERROR   the check itself did not run (too slow, missing command): nobody knows

  register.py check SCOPE [--before STAGE] [--receipt OUT.json]   for a script: stop the film when this is not 0
  register.py list [SCOPE]                                        for a person

Exit of check: 0 = applied, 1 = a blocking decision is BROKEN or HOLE, 2 = a blocking check could not run, nothing was checked, or a wrong call.
The register is decisions/decisions.local.json (not in git); DECISIONS_REGISTER or --register names another. Without one, list shows
the example and check refuses: a gate that judges somebody else's decisions would let everything through.
Commands and paths in it are run and read from the register's folder. They run as you: treat a register like a script.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import contextlib
import datetime
import json
import os
import re
import signal
import subprocess
import sys
import tokenize
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOCAL, EXAMPLE = HERE / "decisions.local.json", HERE / "decisions.example.json"
CHECK_TIMEOUT_S = 90
WORKERS = 6                     # side by side: one after the other a long register takes half a minute
NOT_APPLIED = ("BROKEN", "HOLE", "ERROR")
KEYS = {"id", "decision", "date", "scope", "checks", "blocking", "from_stage", "note"}


class WrongCall(ValueError):
    """a register or a call that cannot be judged; never taken for "nothing to check" """


def code_lines(path: Path) -> str:
    """The script without its comments. Python: also comments after code, and docstrings. Other languages: only whole-line
    comments (# and //), so a comment after code or a /* block */ still counts there; use a command for those."""
    lines = path.read_text(encoding="utf-8").splitlines()
    if path.suffix != ".py":
        return "\n".join(line for line in lines if not line.lstrip().startswith(("#", "//")))
    alone = (tokenize.NEWLINE, tokenize.NL, tokenize.INDENT, tokenize.DEDENT, tokenize.COMMENT)
    before = tokenize.NEWLINE
    with path.open("rb") as f:
        for token in tokenize.tokenize(f.readline):
            if token.type == tokenize.COMMENT:
                row, column = token.start
                lines[row - 1] = lines[row - 1][:column]
            elif token.type == tokenize.STRING and before in (*alone, tokenize.ENCODING):    # a string that is a statement: a docstring
                for row in range(token.start[0], token.end[0] + 1):
                    lines[row - 1] = ""
            before = token.type
    return "\n".join(lines)


def text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def load(path: Path) -> list[dict]:
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))["decisions"]
    except (OSError, ValueError, LookupError, TypeError) as error:
        raise WrongCall(f"cannot read the register {path}: {error!r}") from None
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise WrongCall(f'{path}: "decisions" is a list of objects')
    seen = set()
    for row in rows:
        name = row.get("id", "?")
        if unknown := set(row) - KEYS:      # a typo in "blocking" would quietly switch the row to its default
            raise WrongCall(f"{name}: unknown {', '.join(sorted(unknown))}")
        if wrong := [key for key in ("id", "decision", "date") if not text(row.get(key))]:
            raise WrongCall(f"{name}: needs a text in {', '.join(wrong)}")
        if not isinstance(row.get("scope"), list) or not row["scope"] or not all(text(s) for s in row["scope"]):
            raise WrongCall(f'{name}: "scope" is a list of names')
        if type(row.get("blocking", True)) is not bool:
            raise WrongCall(f'{name}: "blocking" is true or false')
        if "from_stage" in row and not text(row["from_stage"]):
            raise WrongCall(f'{name}: "from_stage" is a name')
        checks = row.get("checks", [])
        if not isinstance(checks, list) or not all(isinstance(c, dict) and set(c) in ({"cmd"}, {"file", "regex"}) and all(map(text, c.values())) for c in checks):
            raise WrongCall(f'{name}: "checks" is a list of {{"cmd"}} or {{"file", "regex"}}')
        if name in seen:
            raise WrongCall(f"{name}: twice in the register")
        seen.add(name)
    return rows


def run(command: str, base: Path) -> int | None:
    """exit code of a check, None when it was too slow; nothing it started keeps running"""
    with subprocess.Popen(["bash", "-c", command], cwd=base, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True) as process:
        try:
            return process.wait(CHECK_TIMEOUT_S)
        except subprocess.TimeoutExpired:
            return None
        finally:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGKILL)


def status(decision: dict, base: Path) -> tuple[str, str]:
    """(status, reason), worked out now"""
    if not decision.get("checks"):
        return "HOLE", "no check named"
    level = "proven"
    for check in decision["checks"]:
        if "cmd" in check:
            what = check["cmd"][:80]
            code = run(check["cmd"], base)
            if code is None or code == 124:                    # 124 = its own `timeout`
                return "ERROR", f"too slow: {what}"
            if code < 0 or code in (126, 127) or code > 128:   # killed, or no such command
                return "ERROR", f"did not run to its end (exit {code}): {what}"
            if code:
                return "BROKEN", f"exit {code}: {what}"
            continue
        level = "wired"
        path = base / Path(check["file"]).expanduser()
        try:
            found = re.search(check["regex"], code_lines(path), re.MULTILINE)
        except FileNotFoundError:
            return "BROKEN", f"no file {check['file']}"
        except (OSError, UnicodeDecodeError, SyntaxError, tokenize.TokenError, re.error) as error:
            return "ERROR", f"{check['file']}: {error}"
        if not found:
            return "BROKEN", f"not in {path.name}: {check['regex']}"
    return level, "ok"


def evaluate(register: list[dict], base: Path, scope: str | None = None, before: str | None = None) -> tuple[list[dict], int]:
    """(rows with their status, how many were left for the later stage)"""
    known = {s for row in register for s in row["scope"]}
    if scope is not None and scope not in known:       # an empty answer would look like "all applied"
        raise WrongCall(f"unknown scope {scope!r}, known: {', '.join(sorted(known))}")
    stages = {row["from_stage"] for row in register if row.get("from_stage")}
    if before is not None and before not in stages:
        raise WrongCall(f"unknown stage {before!r}, known: {', '.join(sorted(stages)) or 'none'}")
    rows = [row for row in register if scope is None or scope in row["scope"]]
    wanted = [row for row in rows if before is None or row.get("from_stage") != before]
    with concurrent.futures.ThreadPoolExecutor(WORKERS) as pool:
        results = list(pool.map(lambda row: status(row, base), wanted))
    out = [{"id": row["id"], "status": state, "blocking": row.get("blocking", True), "decision": row["decision"], "date": row["date"], "reason": reason}
           for row, (state, reason) in zip(wanted, results, strict=True)]
    return out, len(rows) - len(wanted)


def judge(rows: list[dict], left: int) -> tuple[int, str]:
    """(exit code, the last line)"""
    open_rows = [row for row in rows if row["status"] in NOT_APPLIED]
    unknown = [row["id"] for row in open_rows if row["blocking"] and row["status"] == "ERROR"]
    bad = [row["id"] for row in open_rows if row["blocking"] and row["status"] != "ERROR"]
    parts = [f"{len(rows) - len(open_rows)} of {len(rows)} applied"]
    if bad:
        parts.append(f"not applied: {', '.join(bad)}")
    if unknown:
        parts.append(f"could not check: {', '.join(unknown)}")
    if waiting := len(open_rows) - len(bad) - len(unknown):
        parts.append(f"open, not blocking: {waiting}")
    if left:
        parts.append(f"left for the later stage: {left}")
    if not rows:
        return 2, "nothing was checked; " + "; ".join(parts)
    return (1 if bad else 2 if unknown else 0), "; ".join(parts)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--register", type=Path, default=os.environ.get("DECISIONS_REGISTER"))
    sub = ap.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check")
    check.add_argument("scope")
    check.add_argument("--before", metavar="STAGE", help='leave rows marked "from_stage": STAGE for the later check')
    check.add_argument("--receipt", type=Path)
    listing = sub.add_parser("list")
    listing.add_argument("scope", nargs="?")
    a = ap.parse_args(argv)
    before, receipt = getattr(a, "before", None), getattr(a, "receipt", None)
    register = Path(a.register or (LOCAL if LOCAL.is_file() or a.command == "check" else EXAMPLE)).expanduser()
    try:
        if receipt:
            receipt.unlink(missing_ok=True)      # an old "applied" must not outlive a check that fails to run
        if register == LOCAL and not LOCAL.is_file():
            raise WrongCall(f"no register of yours: cp {EXAMPLE.name} {LOCAL.name} in {HERE}, or name one with --register")
        rows, left = evaluate(load(register), register.resolve().parent, a.scope, before)
        code, last = judge(rows, left)
        if receipt:
            at = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
            receipt.write_text(json.dumps({"register": str(register), "scope": a.scope, "before": before, "at": at, "applied": code == 0, "decisions": rows},
                                          ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    except (WrongCall, OSError) as error:
        print(f"decisions: {error}", file=sys.stderr)
        return 2
    for row in rows:
        print(f"{row['status']:7} {row['id']:24} {row['decision']}" + ("" if row["reason"] == "ok" else f"  [{row['reason']}]"))
    print(f"{last}  ({register})")
    if a.command == "list":
        return 0
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
