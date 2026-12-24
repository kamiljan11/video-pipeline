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
import ast
import concurrent.futures
import contextlib
import datetime
import io
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import threading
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
    source = path.read_text(encoding="utf-8")
    if path.suffix != ".py":
        return "\n".join(line for line in source.splitlines() if not line.lstrip().startswith(("#", "//")))
    lines = [line.encode() for line in source.split("\n")]          # the parser counts lines by \n and columns in bytes
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        if token.type == tokenize.COMMENT:
            row, column = token.start
            lines[row - 1] = lines[row - 1].decode()[:column].encode()
    alone = [node for node in ast.walk(ast.parse(source)) if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)]
    for node in sorted(alone, key=lambda n: (n.lineno, n.col_offset), reverse=True):     # from the end: a cut does not move what stands before it
        first, last = node.lineno - 1, (node.end_lineno or node.lineno) - 1       # a string that is a whole statement
        head, tail = lines[first][:node.col_offset], lines[last][node.end_col_offset:]
        lines[first:last + 1] = [head + tail] + [b""] * (last - first)
    return b"\n".join(lines).decode()


def text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def check_problem(check: object) -> bool:
    """is it neither {"cmd"} nor {"file", "regex"}, each with a text?"""
    return not isinstance(check, dict) or set(check) not in ({"cmd"}, {"file", "regex"}) or not all(text(v) and "\0" not in v for v in check.values())


def row_problem(row: dict) -> str:
    """what is wrong with a row, "" when nothing"""
    if unknown := set(row) - KEYS:              # a typo in "blocking" would quietly switch the row to its default
        return f"unknown {', '.join(sorted(unknown))}"
    if wrong := [key for key in ("id", "decision", "date") if not text(row.get(key))]:
        return f"needs a text in {', '.join(wrong)}"
    if not isinstance(row.get("scope"), list) or not row["scope"] or not all(text(s) for s in row["scope"]):
        return '"scope" is a list of names'
    if type(row.get("blocking", True)) is not bool:
        return '"blocking" is true or false'
    if "from_stage" in row and not text(row["from_stage"]):
        return '"from_stage" is a name'
    if not isinstance(row.get("checks", []), list) or any(check_problem(c) for c in row.get("checks", [])):
        return '"checks" is a list of {"cmd"} or {"file", "regex"}'
    return ""


def load(path: Path) -> list[dict]:
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))["decisions"]
    except (OSError, ValueError, LookupError, TypeError) as error:
        raise WrongCall(f"cannot read the register {path}: {error!r}") from None
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise WrongCall(f'{path}: "decisions" is a list of objects')
    seen = set()
    for row in rows:
        if wrong := row_problem(row):
            raise WrongCall(f"{row.get('id', '?')}: {wrong}")
        if row["id"] in seen:
            raise WrongCall(f"{row['id']}: twice in the register")
        seen.add(row["id"])
    return rows


RUNNING: set[int] = set()       # sessions of the checks that run now
STOPPING = threading.Event()    # set once: no further check begins


def end(sessions: set[int]) -> None:
    """kill everything these checks started, also what moved to a process group of its own (GNU `timeout` does)"""
    for session in sessions:                     # at once what is still together, then a look at every process for the rest
        with contextlib.suppress(ProcessLookupError):
            os.killpg(session, signal.SIGKILL)
    for _ in range(20):                          # what is killed may just have started something
        left = []
        for stat in Path("/proc").glob("[0-9]*/stat"):
            with contextlib.suppress(OSError, ValueError, IndexError):
                state, _parent, _group, its_session = stat.read_text().rpartition(")")[2].split()[:4]
                if int(its_session) in sessions and state != "Z":
                    left.append(int(stat.parent.name))
        if not left:
            return
        for pid in left:
            with contextlib.suppress(ProcessLookupError):
                os.kill(pid, signal.SIGKILL)


def stop_all(*_: object) -> None:
    """we are being stopped: so are the checks, which live in sessions of their own"""
    STOPPING.set()
    end(set(RUNNING))
    os._exit(130)       # not SystemExit: that would wait for the checks not begun yet


def run(command: str, base: Path) -> tuple[int | None, str]:
    """(exit code, the last line it printed); None = it was too slow. Nothing it started keeps running"""
    if STOPPING.is_set():
        return None, ""
    with tempfile.TemporaryFile() as out, subprocess.Popen(["bash", "-o", "pipefail", "-c", command], cwd=base, stdin=subprocess.DEVNULL, stdout=out, stderr=out, start_new_session=True) as process:
        RUNNING.add(process.pid)
        try:
            code = process.wait(CHECK_TIMEOUT_S)
        except subprocess.TimeoutExpired:
            code = None
        finally:
            end({process.pid})
            RUNNING.discard(process.pid)
        out.seek(0, os.SEEK_END)
        out.seek(max(0, out.tell() - 4000))
        said = [line.strip() for line in out.read().decode("utf-8", "replace").splitlines() if line.strip()]
    return code, f" ({said[-1][:160]})" if said else ""


def status(decision: dict, base: Path) -> tuple[str, str]:
    """(status, reason), worked out now"""
    if not decision.get("checks"):
        return "HOLE", "no check named"
    level = "proven"
    for check in decision["checks"]:
        if "cmd" in check:
            what = check["cmd"][:80]
            code, said = run(check["cmd"], base)
            if code is None or code == 124:                    # 124 = its own `timeout`
                return "ERROR", f"too slow: {what}"
            if code < 0 or code in (126, 127) or code > 128:   # killed, or no such command
                return "ERROR", f"did not run to its end (exit {code}): {what}{said}"
            if code:
                return "BROKEN", f"exit {code}: {what}{said}"
            continue
        level = "wired"
        try:
            path = base / Path(check["file"]).expanduser()
            found = re.search(check["regex"], code_lines(path), re.MULTILINE)
        except FileNotFoundError:
            return "BROKEN", f"no file {check['file']}"
        except (OSError, RuntimeError, UnicodeDecodeError, SyntaxError, tokenize.TokenError, OverflowError, re.error) as error:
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
        if receipt and receipt.resolve() == register.resolve():
            raise WrongCall("the receipt would overwrite the register")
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
    for stop in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):      # stopped, Ctrl+C, a closed terminal
        if signal.getsignal(stop) != signal.SIG_IGN:                  # nohup: a closed terminal is meant to change nothing
            signal.signal(stop, stop_all)
    sys.exit(main(sys.argv[1:]))
