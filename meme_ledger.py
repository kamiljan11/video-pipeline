"""meme_ledger: which meme templates each film used, so the next film picks others.

Kamil 2026-11-22: "memy bez sensu wybierasz te same memy ciagle". The catalogue (style/memes.json) has 19 templates and
nothing remembered what the last films showed. build_edl.py records every film's templates in render/meme_ledger.json
(key = the EDL's path, like render/music_ledger.json); film_check.py `meme_fresh` refuses a template used twice in one
film or by one of the RECENT other films. A fragment test (FRAGMENT.json) is a piece of a film: it writes no entry.
"""
from __future__ import annotations

import fcntl
import json
import os
import sys
import tempfile
import time
from pathlib import Path

LEDGER = Path(__file__).resolve().parent / "render" / "meme_ledger.json"
RECENT = 3  # films (work folders) back whose templates a new film may not repeat: 19 templates, ~3 a film -> ~10 left
MEME_TYPES = ("meme", "sticker")  # a sticker is a meme template cut beside the speaker (screen_grammar.py)


def used(gfx: list[dict], specs: dict[str, dict]) -> list[str]:
    """template slugs of the meme cards the plan places, in placing order (a repeat stays, the check names it)"""
    out = []
    for g in gfx:
        sp = specs.get(str(g.get("id")), {})
        if sp.get("type") in MEME_TYPES and sp.get("meme") and sp.get("toon") is None: out.append(str(sp["meme"]))
    return out


def record(edl_path: Path, film: str, slugs: list[str], ledger: Path = LEDGER) -> None:
    """add or replace this film's entry; the ledger only guards the next film, so a failure is said, not fatal"""
    work = edl_path.resolve().parent
    if (work / "FRAGMENT.json").exists(): return
    # a test's build_edl run in a temp folder is not a film: it would fill the real ledger (2026-11-22: tests/test_meme.py)
    if ledger == LEDGER and work.is_relative_to(Path(tempfile.gettempdir()).resolve()): return
    tmp = ledger.with_name(f"{ledger.name}.{os.getpid()}.tmp")
    try:
        ledger.parent.mkdir(parents=True, exist_ok=True)
        with open(ledger.with_name(ledger.name + ".lock"), "w") as lock:  # two films at once: one update at a time
            fcntl.flock(lock, fcntl.LOCK_EX)
            led = json.loads(ledger.read_text()) if ledger.exists() else {}
            if not isinstance(led, dict): raise TypeError(f"not an object of entries: {type(led).__name__}")
            led[str(edl_path.resolve())] = {"work": str(work), "film": film, "memes": slugs, "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
            tmp.write_text(json.dumps(led, indent=1, ensure_ascii=False)); os.replace(tmp, ledger)
    except (OSError, ValueError, TypeError) as e:
        tmp.unlink(missing_ok=True)
        print(f"meme_ledger: {ledger} not updated: {e}", file=sys.stderr)


def recent(work: Path, ledger: Path = LEDGER, n: int = RECENT) -> dict[str, str]:
    """template -> the film that showed it, over the n latest entries of OTHER work folders (a film's own long and
    shorts share a folder and a recording: they may share a template)"""
    if not ledger.exists(): return {}
    try: led = json.loads(ledger.read_text())
    except ValueError as e: raise ValueError(f"meme_ledger: {ledger} is not JSON ({e}): move it to ~/Dane/_to_delete, the next film starts a new one") from None
    if not isinstance(led, dict): raise TypeError(f"meme_ledger: {ledger}: an object of entries, got {type(led).__name__}")
    others = [v for v in led.values() if isinstance(v, dict) and v.get("work") != str(work.resolve())
              and not (Path(str(v.get("work") or "/nowhere")) / "FRAGMENT.json").exists()]
    # a film = a work folder (its long and its shorts are several entries): the n latest folders
    last: dict[str, str] = {}
    for v in others: last[str(v.get("work"))] = max(last.get(str(v.get("work")), ""), v.get("at", ""))
    keep = set(sorted(last, key=lambda w: last[w], reverse=True)[:n])
    seen: dict[str, str] = {}
    for v in sorted(others, key=lambda v: v.get("at", ""), reverse=True):
        if str(v.get("work")) not in keep: continue
        for m in v.get("memes") or []: seen.setdefault(m, f"{v.get('film')} ({v.get('at', '')[:10]})")
    return seen


def problems(slugs: list[str], seen: dict[str, str]) -> list[str]:
    """a template twice in this film, or shown by a recent film"""
    out = [f"meme {m!r} twice in this film" for m in sorted({m for m in slugs if slugs.count(m) > 1})]
    out += [f"meme {m!r} was in {seen[m]}" for m in dict.fromkeys(slugs) if m in seen]
    return out
