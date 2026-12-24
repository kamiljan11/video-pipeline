#!/usr/bin/env python3
"""The review desk: a person judges samples of voice and picture with keys, whoever asked reads the verdicts from a file.

  desk.py ask FOLDER|FILES|SET.json --question "..." [--ab] [--wait MIN]
        prints the address and the id; with --wait it also waits and prints the verdicts (exit 4 = not yet)
  desk.py results ID [--json]    verdicts so far            desk.py list         every set and its state
  desk.py agreed ID              for a script that publishes: prints the film and the time and ends with 0 only when the person agreed
                                 and the film and its cover are still the very files they saw (1 = no agreement)
  desk.py withdraw ID            stop asking (nothing is deleted; asking again brings it back)
  desk.py queue [FILE.json]      set the queue of work, the week and the plan; without a file: print it with the remarks
  desk.py serve                  the page itself (`ask` starts it when it is not running)

A set file: {"samples": [{"file", "label", "note", "start", "end", "pair"}]}; paths relative to that file or with ~.
A finished film waiting for "publish or fix": add "publish": {"when", "title", "description", "cover"} to its sample. The page then shows
these and two buttons, "Go, publish" (G) and "Fix" (T), instead of the marks. One film = one set. The desk itself publishes nothing.
A film that comes back after a fix may carry "publish": {..., "fixed": [{"second", "remark", "done"}]}: what was asked for and what was done,
seconds counted in the NEW file ("second": null = the whole film). The page shows it on top, each line jumps to its place.
Two samples with the same "pair" are compared as A and B. In a folder, names that differ only in a final _A/_B make a pair.
Samples are only read, never copied or changed. The page listens on 127.0.0.1 only.
DESK_STATE = where sets and verdicts are kept, DESK_PORT, DESK_LANG = a file in lang/ (en needs none).
"""
from __future__ import annotations

import argparse
import contextlib
import fcntl
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, build_opener

HERE = Path(__file__).resolve().parent
PAGE, SCRIPT = HERE / "page.html", HERE / "page.js"
STATE = Path(os.environ.get("DESK_STATE") or Path.home() / ".local/state/vp-desk").expanduser()
PORT = int(os.environ.get("DESK_PORT") or 8794)
LANG = os.environ.get("DESK_LANG") or "en"
DIRECT = build_opener(ProxyHandler({}))      # our own page is never behind a proxy
TYPES = {".mp4": "video/mp4", ".m4v": "video/mp4", ".mov": "video/mp4", ".webm": "video/webm", ".wav": "audio/wav", ".mp3": "audio/mpeg",
         ".flac": "audio/flac", ".ogg": "audio/ogg", ".opus": "audio/ogg", ".m4a": "audio/mp4"}
IMAGES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png"}
PUBLISH, TAKE_BACK = "publish", "take back"      # the person agrees that this very file goes out at the time shown beside the button
TAGS = ("robot", "wrong accent", "stutter", "cut-off end", "super")
BOTH = ("both good", "both bad")
QUIETEST = -30.0            # LUFS; nothing is turned down further than this for the sake of one very quiet sample
WAITING, DONE, WITHDRAWN = "waiting", "done", "withdrawn"


class Refused(ValueError):
    """A request that cannot be carried out; the text goes to the person or session that asked."""


class Unknown(Refused):
    """a set that is not there; the page says it in its own words"""


class Damaged(Refused):
    """a state file that cannot be read; the text names it, so it goes to the command line and the log, never to the page"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.part")
    with part.open("w", encoding="utf-8") as f:
        f.write(json.dumps(data, ensure_ascii=False, indent=1))
        f.flush()
        os.fsync(f.fileno())                               # a power cut must not leave an empty file under the good name
    part.replace(path)


# ---------------------------------------------------------------- sets

def has_sound(path: str) -> bool:
    """raises Refused for a file that is no recording at all, whatever its name says"""
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", path], capture_output=True, text=True, timeout=60, check=False)
    if out.returncode or not out.stdout.strip():
        raise Refused(f"ffprobe cannot read {path}: {out.stderr.strip()[-200:] or 'no picture and no sound in it'}")
    return "audio" in out.stdout


def loudness(sample: dict) -> float | None:
    """Integrated loudness (LUFS) of the played part, None when there is no sound to measure."""
    if not has_sound(sample["file"]):
        return None
    cut = [arg for key, flag in (("start", "-ss"), ("end", "-to")) if sample.get(key) is not None for arg in (flag, str(sample[key]))]
    argv = ["nice", "-n19", "ffmpeg", "-hide_banner", "-nostats", *cut, "-i", sample["file"], "-map", "0:a:0", "-af", "ebur128", "-f", "null", "-"]
    out = subprocess.run(argv, capture_output=True, text=True, timeout=300, check=False)
    found = re.findall(r"I:\s+(-?[\d.]+) LUFS", out.stderr)
    if out.returncode or not found:
        raise Refused(f"ffmpeg cannot measure {sample['file']}: {out.stderr.strip()[-200:]}")
    return float(found[-1]) if float(found[-1]) > -69 else None


def level(samples: list[dict]) -> None:
    """Volume 0..1 for each sample, so that all sound as loud as the quietest one (turning down never distorts)."""
    known = [s["lufs"] for s in samples if s["lufs"] is not None]
    target = max(min(known), QUIETEST) if known else 0.0
    for s in samples:
        s["volume"] = 1.0 if s["lufs"] is None else round(min(1.0, 10 ** ((target - s["lufs"]) / 20)), 4)


def read_input(sources: list[str], as_pair: bool) -> list[dict]:
    first = Path(sources[0]).expanduser()
    if len(sources) == 1 and first.suffix == ".json":
        rows = json.loads(first.read_text(encoding="utf-8")).get("samples") or []
        rows = [{**r, "file": str((first.parent / Path(r["file"]).expanduser()).resolve())} for r in rows]
    else:
        files = sorted(p for p in first.iterdir() if p.suffix.lower() in TYPES) if len(sources) == 1 and first.is_dir() else [Path(s).expanduser() for s in sources]
        stems = {p.stem for p in files}
        rows = []
        for p in files:
            half = re.fullmatch(r"(.+)[_-]([AB])", p.stem, re.IGNORECASE)
            other = half and {s.lower() for s in stems} >= {f"{half[1]}{p.stem[len(half[1])]}{x}".lower() for x in "ab"}
            rows.append({"file": str(p.resolve()), "label": p.stem} | ({"pair": half[1]} if half and other else {}))
    if as_pair:
        rows = [{**r, "pair": "A/B"} for r in rows]
    if not rows:
        raise Refused("No recording here (known: " + " ".join(TYPES) + ").")
    pairs: dict[str, int] = {}
    for r in rows:
        path = Path(r["file"])
        if path.suffix.lower() not in TYPES or not path.is_file():
            raise Refused(f"Cannot play {path}: no such file, or a format browsers do not know.")
        start, end = r.get("start"), r.get("end")
        if any(x is not None and not (type(x) in (int, float) and 0 <= x < 1e6) for x in (start, end)) or (end is not None and end <= (start or 0)):
            raise Refused(f"{path.name}: start and end are seconds (numbers), and end comes after start.")
        if r.get("publish") is not None:
            r["publish"] = publishing(r["publish"], first.parent)
            if r.get("pair"):
                raise Refused("A film to publish cannot be half of a pair.")
            if r.get("start") is not None or r.get("end") is not None:
                raise Refused("A film to publish is judged whole: without start and end.")
        if r.get("pair"):
            pairs[r["pair"]] = pairs.get(r["pair"], 0) + 1
    if wrong := [name for name, count in pairs.items() if count != 2]:
        raise Refused(f"A pair has exactly two recordings: {', '.join(wrong)}.")
    return rows


def sha256(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def publishing(info: dict, base: Path) -> dict:
    """What the person agrees to with "Go, publish": without a time and a title there is nothing to agree to."""
    if not isinstance(info, dict):
        raise Refused('"publish" is an object with "when" and "title".')
    out = {k: str(info.get(k) or "").strip() for k in ("when", "title", "description")}
    if not out["when"] or not out["title"]:
        raise Refused('A film to publish needs "when" and "title".')
    cover = (base / Path(info["cover"]).expanduser()).resolve() if info.get("cover") else None
    if cover and (cover.suffix.lower() not in IMAGES or not cover.is_file()):
        raise Refused(f"No cover: {cover}")
    done = fixes(info.get("fixed"))
    # the key is left out when there is nothing: an empty one would change the id of a set already asked about, and lose the consent
    return out | {"cover": str(cover) if cover else "", "cover_sha256": sha256(str(cover)) if cover else ""} | ({"fixed": done} if done else {})


def fixes(rows: object) -> list[dict]:
    """The "what we fixed since the last version" list of a film."""
    wrong = Refused('"fixed" is a list of {"second": number or null, "remark": text, "done": text}.')
    if rows is None:
        return []
    if not isinstance(rows, list):
        raise wrong
    out = []
    for row in rows:
        if not isinstance(row, dict) or set(row) - {"second", "remark", "done"}:
            raise wrong
        second, remark, done = row.get("second"), row.get("remark"), row.get("done")
        if not isinstance(remark, str) or not isinstance(done, str) or not remark.strip() or not done.strip():
            raise wrong
        if second is not None and not (type(second) in (int, float) and 0 <= second < math.inf):
            raise wrong
        out.append({"second": second, "remark": remark.strip(), "done": done.strip()})
    return out


@contextlib.contextmanager
def alone(sid: str):
    """One writer per set, across processes too: the page saves an agreement while a command line withdraws the question."""
    folder = STATE / sid
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / ".lock").open("a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def withdraw(sid: str) -> None:
    load(sid)                                              # an unknown id is refused before a folder is made for it
    with alone(sid):
        save_results(sid, {**load(sid)["results"], "state": WITHDRAWN})


def make_set(sources: list[str], question: str, as_pair: bool = False) -> str:
    """Write the set down and return its id. The same files with the same question give the same id, so asking twice is harmless."""
    rows = read_input(sources, as_pair)
    samples = []
    for number, r in enumerate(rows, 1):
        if r.get("publish"):                               # an agreement is to this content, not to a name or a date
            r["publish"]["sha256"] = sha256(r["file"])
        stat = Path(r["file"]).stat()
        if re.fullmatch(r"\d+", r.get("pair") or ""):    # a pair called "01" would be taken for recording 01
            r["pair"] = f"pair {r['pair']}"
        samples.append({"id": f"{number:02d}", "file": r["file"], "label": str(r.get("label") or Path(r["file"]).stem), "note": str(r.get("note") or ""),
                        "start": r.get("start"), "end": r.get("end"), "pair": r.get("pair"), "size": stat.st_size, "mtime": stat.st_mtime_ns,
                        "video": TYPES[Path(r["file"]).suffix.lower()].startswith("video")} | ({"publish": r["publish"]} if r.get("publish") else {}))
    if len(samples) > 1 and any("publish" in s for s in samples):
        raise Refused("One film to publish = one set.")
    # another time or title is another question: an old consent must not count for it
    key = json.dumps([question, [[s[k] for k in ("file", "start", "end", "pair", "size", "mtime")] + ([s["publish"]] if "publish" in s else []) for s in samples]])
    sid = hashlib.sha256(key.encode()).hexdigest()[:8]
    if not (STATE / sid / "set.json").exists():
        for s in samples:
            s["lufs"] = loudness(s)
        level(samples)
    write_set(sid, question, samples)
    if "publish" in samples[0]:                            # a new question about a film takes the place of the older ones, with their agreement
        for old in every():
            film = old["samples"][0]
            same = "publish" in film and (film["file"] == samples[0]["file"] or film["publish"]["title"] == samples[0]["publish"]["title"])
            if same and old["id"] != sid and old["results"]["state"] != WITHDRAWN:
                withdraw(old["id"])
                print(f"desk: the older question {old['id']} about this film is withdrawn: {old['question']}", file=sys.stderr)
    return sid


def write_set(sid: str, question: str, samples: list[dict]) -> None:
    with alone(sid):
        if (STATE / sid / "set.json").exists():
            results = load(sid)["results"]
            if results["state"] == WITHDRAWN:              # asked again: an agreement from before the question was taken back does not count
                save_results(sid, {**results, "state": WAITING, "rows": [r for r in results["rows"] if r["kind"] != "decision"]})
            known = json.loads((STATE / sid / "set.json").read_text(encoding="utf-8"))
            texts = {s["id"]: {"label": s["label"], "note": s["note"]} for s in samples}
            write_json(STATE / sid / "set.json", {**known, "samples": [s | texts[s["id"]] for s in known["samples"]]})     # a corrected label or note
            return
        save_results(sid, {"format": 1, "id": sid, "question": question, "state": WAITING, "rows": [], "skipped": []})
        write_json(STATE / sid / "set.json", {"format": 1, "id": sid, "question": question, "created": now(), "samples": samples})   # last: with it the set exists


def load(sid: str) -> dict:
    if not re.fullmatch(r"[0-9a-f]{8}", sid) or not (STATE / sid / "set.json").exists():
        raise Unknown(f"No set {sid}. All of them: desk.py list")
    data = json.loads((STATE / sid / "set.json").read_text(encoding="utf-8"))
    try:
        data["results"] = json.loads((STATE / sid / "results.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise Damaged(f"the verdicts of {sid} are damaged: {STATE / sid / 'results.json'} ({error}). Without the folder {STATE / sid} the question can be asked again.") from None
    return data


def every() -> list[dict]:
    out = []
    for path in STATE.glob("*/set.json"):
        try:
            out.append(load(path.parent.name))
        except (OSError, ValueError, KeyError) as error:   # one broken set must not hide the others
            print(f"desk: cannot read {path}: {error!r}", file=sys.stderr)
    return sorted(out, key=lambda s: s["created"], reverse=True)


# ---------------------------------------------------------------- queue of work

STAGES = ("now", "next", "later")    # is somebody working on it now, is it next, or has it not started
QUEUE_KEYS = {"id": 40, "stage": 10, "series": 60, "title": 200, "state": 200, "eta": 60, "link": 200, "link_title": 200, "text": 12000}
CALENDAR_KEYS = ("when", "place", "kind", "title", "series")   # when = "YYYY-MM-DD HH:MM", place = "YouTube", "LinkedIn", ...

WEEK_KEYS = ("day", "time", "lane", "title", "what")    # the week plan: which film gets which machine, when; lane "you" = a person has to look


def queue() -> dict:
    """What is being made, in order, and the remarks written on each piece."""
    path, notes = STATE / "queue.json", STATE / "queue-remarks.jsonl"
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"updated": "", "items": [], "calendar": [], "week": []}
    rows = []
    for number, line in enumerate(notes.read_text(encoding="utf-8").split("\n") if notes.exists() else [], 1):
        try:
            rows += [json.loads(line)] if line.strip() else []
        except ValueError:                             # a line cut by a full disk must not hide the queue
            print(f"desk: {notes} line {number} is damaged, skipped", file=sys.stderr)
    return {"week": [], **data, "items": [{**i, "remarks": [r for r in rows if r["id"] == i["id"]]} for i in data["items"]]}


def set_queue(source: Path) -> None:
    data = json.loads(source.read_text(encoding="utf-8"))
    rows, plan, week = (data.get("items"), data.get("calendar", []), data.get("week", [])) if isinstance(data, dict) else (None, None, None)
    if not isinstance(rows, list) or not isinstance(plan, list) or not isinstance(week, list) or not all(isinstance(r, dict) for r in rows + plan + week):
        raise Refused('A queue is {"items": [...], "calendar": [...], "week": [...]}')
    for part, keys in ((plan, CALENDAR_KEYS), (week, WEEK_KEYS)):
        if any(set(r) != set(keys) or not all(isinstance(v, str) and len(v) <= 200 for v in r.values()) for r in part):
            raise Refused(f"Every row has exactly these texts: {', '.join(keys)}")
    out = []
    for r in rows:
        if set(r) - set(QUEUE_KEYS) or not all(isinstance(v, str) and len(v) <= QUEUE_KEYS[k] for k, v in r.items()):
            raise Refused(f"Item {r.get('id')}: the texts it may have: {', '.join(QUEUE_KEYS)}")
        if not re.fullmatch(r"[A-Za-z0-9-]+", r.get("id", "")) or not r.get("title") or not r.get("state") or r.get("stage") not in STAGES:
            raise Refused(f"Item {r.get('id')} needs an id (letters, digits, dashes), title, state and a stage: {', '.join(STAGES)}")
        if r.get("link") and not re.fullmatch(r"https://[^\s\"<>]+", r["link"]):
            raise Refused(f"Item {r['id']}: a link starts with https://")
        out.append({k: r.get(k, "") for k in QUEUE_KEYS})
    if len({r["id"] for r in out}) != len(out):
        raise Refused("Two items have the same id")
    write_json(STATE / "queue.json", {"updated": now(), "items": out, "calendar": plan, "week": week})


def note_queue(body: dict) -> dict:
    """A remark on a piece of work that is not made yet, e.g. on the text before the voice reads it."""
    text = body.get("remark")
    if not isinstance(text, str) or not text.strip() or len(text) > 4000:
        raise Refused("Empty or too long a remark")
    if body.get("id") not in [i["id"] for i in queue()["items"]]:
        raise Refused("This piece is no longer in the queue")
    with (STATE / "queue-remarks.jsonl").open("a", encoding="utf-8") as f:
        f.write("\n" + json.dumps({"id": body["id"], "remark": text.strip(), "time": now()}, ensure_ascii=False) + "\n")
    return queue()


# ---------------------------------------------------------------- verdicts

def save_results(sid: str, results: dict) -> None:
    write_json(STATE / sid / "results.json", {**results, "updated": now()})


def items(data: dict) -> list[str]:
    """What needs a verdict: every single sample and every pair, in order."""
    return list(dict.fromkeys(s["pair"] or s["id"] for s in data["samples"]))


def judged(data: dict, item: str) -> bool:
    # in a pair the choice is the verdict; a remark on one of the two carries that recording's id, so it does not count
    return any(r["sample"] == item for r in data["results"]["rows"])


def finish(data: dict) -> dict:
    """The person is through. Paging along without one verdict is not an answer: the question keeps waiting; a withdrawn one stays withdrawn."""
    results = data["results"]
    skipped = [i for i in items(data) if not judged(data, i)]
    state = results["state"] if results["state"] == WITHDRAWN else DONE if len(skipped) < len(items(data)) else WAITING
    return {**results, "state": state, "skipped": skipped}


def agree(data: dict, sample: dict, row: dict) -> dict | None:
    """The row of an agreement, None when it is taken back. The page says which of the two it means: pressing twice, or in an old tab, changes nothing."""
    if row["verdict"] == TAKE_BACK:
        return None
    if data["results"]["state"] == WITHDRAWN:              # an old tab: nobody reads this set any more
        raise Refused("This question was withdrawn, open the current one from the list")
    if changed(sample) or sha256(sample["file"]) != sample["publish"]["sha256"]:
        raise Refused("The film changed after it was prepared, this consent would be for another film")
    return row | {"second": None, "when": sample["publish"]["when"], "sha256": sample["publish"]["sha256"]}


def mark(sid: str, body: dict) -> dict:
    load(sid)
    with alone(sid):
        return mark_alone(sid, body)


def mark_alone(sid: str, body: dict) -> dict:
    """One key or button. score and choice: the newest replaces the old one; tag: the second press removes it; remark: as many as you like."""
    if not isinstance(body, dict):
        raise Refused("Unknown verdict or recording")
    data = load(sid)
    results, rows = data["results"], data["results"]["rows"]
    kind, value, second = body.get("kind"), body.get("value"), body.get("second")
    if kind == "done":
        save_results(sid, finish(data))
        return load(sid)["results"]
    if second is not None and not (type(second) in (int, float) and 0 <= second < 1e6):
        raise Refused("Unknown verdict or recording")
    sample = next((s for s in data["samples"] if s["id"] == body.get("sample")), None)
    pair = {s["id"]: s for s in data["samples"] if s["pair"] and s["pair"] == body.get("sample")}
    row: dict | None = {"sample": body.get("sample"), "file": sample["file"] if sample else "", "kind": kind, "verdict": value,
                        "second": None if second is None else round(second, 2), "remark": "", "time": now()}
    mine = [r for r in rows if r["sample"] == body.get("sample")]
    replaced = [r for r in mine if r["kind"] == kind]
    if kind == "choice" and pair and (value in pair or value in BOTH):
        row |= {"file": pair[value]["file"] if value in pair else "", "second": None}
    elif kind == "score" and sample and type(value) is int and 1 <= value <= 5:
        row["second"] = None
    elif kind == "decision" and sample and "publish" in sample and value in (PUBLISH, TAKE_BACK):
        row = agree(data, sample, row)
    elif kind == "tag" and sample and value in TAGS:
        replaced = [r for r in replaced if r["verdict"] == value]
        row = None if replaced else row
    elif kind == "remark" and sample and str(value or "").strip():
        row |= {"verdict": "remark", "remark": str(value).strip()[:2000]}
        replaced = [r for r in mine if r["kind"] == "decision"]   # something to fix = no longer agreed
    elif kind == "remove" and (sample or pair):
        replaced, row = [r for r in mine if r["time"] == body.get("time") and r["remark"] == value], None
    else:
        raise Refused("Unknown verdict or recording")
    save_results(sid, {**results, "rows": [r for r in rows if r not in replaced] + ([row] if row else [])})
    return load(sid)["results"]


def agreed(sid: str) -> tuple[dict | None, str]:
    """may this film go out now? The files are compared under the lock, so a withdrawal waits and is not overlooked"""
    load(sid)
    with alone(sid):
        return agreement(load(sid))


def agreement(data: dict) -> tuple[dict | None, str]:
    """(the film's sample, "") when it may go out now, else (None, why not). Reads the files again: they may have changed since."""
    sample = data["samples"][0]
    if "publish" not in sample:
        return None, "this set does not ask whether to publish"
    if data["results"]["state"] == WITHDRAWN:
        return None, "the question was withdrawn"
    if not any(r["kind"] == "decision" for r in data["results"]["rows"]):
        return None, "nobody agreed"
    return (None, "the film or its cover is not the one the person agreed to: ask again") if changed(sample, True) else (sample, "")


def told(data: dict) -> str:
    """The verdicts as text."""
    names = {s["id"]: s for s in data["samples"]}
    out = [f"{data['id']} · {data['question']} · {data['results']['state']}"]
    for item in items(data):
        for r in [r for r in data["results"]["rows"] if r["sample"] == item or names.get(r["sample"], {}).get("pair") == item]:
            what = f"remark: {r['remark']}" if r["kind"] == "remark" else f"mark {r['verdict']}/5" if r["kind"] == "score" else str(r["verdict"])
            if r["kind"] == "decision":
                what = f"PUBLISH: {names[r['sample']]['publish']['when']}"
            if r["kind"] == "choice":
                what = f"chosen {r['verdict']} ({names[r['verdict']]['label']})" if r["verdict"] in names else what
            at = f" @ {r['second']:.2f} s" if r["second"] is not None else ""
            name = f"{r['sample']} {names[r['sample']]['label']}" if r["sample"] in names else r["sample"]
            out.append(f"  {name}: {what}{at}" + (f"  [{r['file']}]" if r["file"] else ""))
    if data["results"]["skipped"]:
        out.append("  no verdict: " + ", ".join(data["results"]["skipped"]))
    out += [f"  CAREFUL: the file changed after the set was made, the verdict is about another one: {s['file']}" for s in data["samples"] if changed(s, True)]
    return "\n".join(out)


def listed(data: dict) -> dict:
    """One line of the start page; "result" is a text the page translates and fills with the number of remarks."""
    rows = data["results"]["rows"]
    film = "publish" in data["samples"][0]
    remarks = sum(r["kind"] == "remark" for r in rows)
    if any(r["kind"] == "decision" for r in rows):
        result = "agreed to publish"
    elif remarks:
        result = "to fix: {0}" if film else "judged, remarks: {0}"
    else:
        result = "judged"
    return {"id": data["id"], "question": data["question"], "count": len(data["samples"]), "state": data["results"]["state"], "created": data["created"],
            "film": film, "result": result, "remarks": remarks, "judged": max((r["time"] for r in rows), default=data["results"].get("updated", ""))}


def changed(sample: dict, whole: bool = False) -> bool:
    """Is it still the file the set was made of? whole = compare the content of a film to publish too, not only size and time."""
    film = sample.get("publish")
    try:
        stat = Path(sample["file"]).stat()
        if (stat.st_size, stat.st_mtime_ns) != (sample["size"], sample["mtime"]):
            return True
        if film and film["cover"] and sha256(film["cover"]) != film["cover_sha256"]:
            return True
        return bool(film and whole and sha256(sample["file"]) != film["sha256"])
    except OSError:
        return True


def address(sid: str = "") -> str:
    return f"http://127.0.0.1:{PORT}/" + (f"s/{sid}" if sid else "")


# ---------------------------------------------------------------- the page

def byte_range(header: str | None, size: int) -> tuple[int, int] | None:
    found = re.fullmatch(r"bytes=(\d*)-(\d*)", header or "")
    if not found or found[0] == "bytes=-" or not size:
        return None
    if not found[1]:
        return max(0, size - int(found[2])), size - 1
    start, end = int(found[1]), min(int(found[2] or size - 1), size - 1)
    return (start, end) if start <= end else None


def shown(results: dict) -> dict:
    """verdicts for the page: without the paths of the recordings"""
    return {"state": results["state"], "rows": [{k: v for k, v in row.items() if k != "file"} for row in results["rows"]]}


def public(data: dict) -> dict:
    """The set as the page needs it: no paths, and which recordings are gone or were replaced."""
    samples = [{k: s[k] for k in ("id", "label", "note", "start", "end", "pair", "video", "volume")} | {"gone": not Path(s["file"]).is_file(), "changed": changed(s),
                "publish": {k: s["publish"][k] for k in ("when", "title", "description")} | {"cover": bool(s["publish"]["cover"]), "fixed": s["publish"].get("fixed")} if "publish" in s else None}
               for s in data["samples"]]
    return {"id": data["id"], "question": data["question"], "samples": samples, "items": items(data), "tags": TAGS, "both": BOTH,
            **shown(data["results"])}


def page(lang: str) -> bytes:
    """the page with the texts of one language in it"""
    texts = HERE / "lang" / f"{lang}.json"
    words = "{}"
    if lang != "en":
        if not re.fullmatch(r"[a-z]{2}(-[A-Z]{2})?", lang) or not texts.is_file():
            raise Refused(f"No texts for {lang!r}. There are: {', '.join(['en', *sorted(p.stem for p in (HERE / 'lang').glob('*.json'))])}")
        words = json.dumps(json.loads(texts.read_text(encoding="utf-8")), ensure_ascii=False).replace("<", "\\u003c")
    return PAGE.read_text(encoding="utf-8").replace("/*LANG*/ {}", words).encode()


class Page(BaseHTTPRequestHandler):
    lock = threading.Lock()

    def log_message(self, format, *args):
        pass

    def answer(self, code: int, body: bytes | dict | list, ctype: str = "application/json") -> None:
        raw = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        for name, value in (("Content-Type", ctype), ("Content-Length", str(len(raw))), ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"),
                            ("X-Frame-Options", "DENY"), ("Referrer-Policy", "no-referrer")):
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(raw)

    def ours(self) -> bool:
        """Another web page may reach 127.0.0.1 under its own name (DNS rebinding) or post here: both carry a foreign Host or Origin."""
        port = self.connection.getsockname()[1]
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        origin = self.headers.get("Origin")
        # a picture or a film that another page embeds comes without an Origin; a link somebody clicks is a "navigate"
        if self.headers.get("Sec-Fetch-Site", "none") not in ("none", "same-origin") and not (self.command == "GET" and self.headers.get("Sec-Fetch-Mode") == "navigate"):
            return False
        return self.headers.get("Host") in hosts and (origin is None or origin.removeprefix("http://") in hosts)

    def handle_safely(self, work) -> None:
        if not self.ours():
            return self.answer(403, {"error": "another address"})
        try:
            work()
        except Damaged as error:
            print(f"desk: {self.path}: {error}", file=sys.stderr, flush=True)
            self.answer(400, {"error": "not saved, see the log of the desk"})
        except Unknown:
            self.answer(404, {"error": "This question is not here, see the list"})
        except Refused as error:
            self.answer(400, {"error": str(error)})
        except (ValueError, KeyError, TypeError, AttributeError) as error:   # a damaged file or a request the page never sends
            print(f"desk: {self.path}: {error!r}", file=sys.stderr, flush=True)
            self.answer(400, {"error": "not saved, see the log of the desk"})
        except (BrokenPipeError, ConnectionResetError):
            pass                                       # the player drops the old request when it seeks
        except OSError as error:
            print(f"desk: {self.path}: {error!r}", file=sys.stderr)
            self.answer(500, {"error": "not saved, see the log of the desk"})

    def do_GET(self):
        self.handle_safely(self.get)

    def do_POST(self):
        self.handle_safely(self.post)

    def get(self) -> None:
        if self.path == "/" or re.fullmatch(r"/s/[0-9a-f]{8}", self.path):
            return self.answer(200, page(LANG), "text/html; charset=utf-8")
        if self.path == "/page.js":
            return self.answer(200, SCRIPT.read_bytes(), "text/javascript; charset=utf-8")
        if self.path == "/api/desk":
            return self.answer(200, WHO)
        if self.path == "/api/sets":
            return self.answer(200, [listed(s) for s in every()])
        if self.path == "/api/queue":
            return self.answer(200, {**queue(), "page": (PAGE.stat().st_mtime_ns + SCRIPT.stat().st_mtime_ns) // 1000000})   # a changed page reloads itself
        if found := re.fullmatch(r"/api/([0-9a-f]{8})", self.path):
            return self.answer(200, public(load(found[1])))
        if found := re.fullmatch(r"/media/([0-9a-f]{8})/(\d+)", self.path):
            sample = next((s for s in load(found[1])["samples"] if s["id"] == found[2]), None)
            if sample and Path(sample["file"]).is_file():
                return self.media(Path(sample["file"]))
        if found := re.fullmatch(r"/cover/([0-9a-f]{8})/(\d+)", self.path):
            cover = next((s["publish"]["cover"] for s in load(found[1])["samples"] if s["id"] == found[2] and "publish" in s), "")
            if cover and Path(cover).is_file():
                return self.answer(200, Path(cover).read_bytes(), IMAGES[Path(cover).suffix.lower()])
        self.answer(404, {"error": "nothing here"})

    def media(self, path: Path) -> None:
        with path.open("rb") as f:
            size = os.fstat(f.fileno()).st_size
            part = byte_range(self.headers.get("Range"), size)
            start, end = part or (0, size - 1)
            self.send_response(206 if part else 200)
            for name, value in (("Content-Type", TYPES[path.suffix.lower()]), ("Accept-Ranges", "bytes"), ("Content-Length", str(end - start + 1)), ("Cache-Control", "no-store")):
                self.send_header(name, value)
            if part:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.end_headers()
            f.seek(start)
            left = end - start + 1
            while left > 0 and (chunk := f.read(min(1 << 18, left))):
                self.wfile.write(chunk)
                left -= len(chunk)

    def post(self) -> None:
        found = re.fullmatch(r"/api/([0-9a-f]{8})/mark", self.path)
        length, to_queue = int(self.headers.get("Content-Length") or 0), self.path == "/api/queue"
        if not (found or to_queue) or not 0 < length <= 20000:
            return self.answer(413 if found or to_queue else 404, {"error": "nothing here"})
        body = json.loads(self.rfile.read(length))
        with self.lock:
            if not found:
                return self.answer(200, note_queue(body))
            results = shown(mark(found[1], body))
        self.answer(200, results)


def who() -> dict:
    """what tells this desk from another one on the same port: its state folder and its code"""
    return {"state": str(STATE.resolve()), "language": LANG, "code": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()[:12]}


WHO = who()                                            # as it was when this process began: after an update the old server shows itself


def serve() -> int:
    page(LANG)                                         # a missing language is said now, not on the first click
    STATE.mkdir(parents=True, exist_ok=True)
    STATE.chmod(0o700)
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Page)
    server.daemon_threads = True
    print(f"desk: {address()}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


def alive() -> bool:
    """is OUR desk there? Another one on the port would answer too, without knowing the set"""
    try:
        with DIRECT.open(address() + "api/desk", timeout=3) as r:
            there = json.loads(r.read(10000))
    except HTTPError:
        there = None
    except (URLError, TimeoutError):
        return False
    except (OSError, ValueError):
        there = None
    if there != who():
        kind = "a desk with another state folder, language or older code" if isinstance(there, dict) else "another program"
        raise Refused(f"Port {PORT} is taken by {kind}. Stop it (systemctl --user restart vp-desk, or pkill -f 'desk.py serve'), or set DESK_PORT.")
    return True


def ensure_running() -> None:
    if alive():
        return
    STATE.mkdir(parents=True, exist_ok=True)
    log = STATE / "server.log"
    with log.open("ab") as out:                        # on its own: it stays when the command that asked is done
        subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "serve"], stdin=subprocess.DEVNULL, stdout=out, stderr=out, start_new_session=True)
    for _ in range(40):
        if alive():
            return
        time.sleep(0.25)
    raise Refused(f"The page did not start. Why: {log}")


# ---------------------------------------------------------------- command line

def ask(o: argparse.Namespace) -> int:
    if missing := [tool for tool in ("ffmpeg", "ffprobe") if not shutil.which(tool)]:
        raise Refused(f"no {' and no '.join(missing)}, without it the samples cannot be made equally loud")
    sid = make_set(o.source, o.question, o.ab)
    ensure_running()
    print(f"{address(sid)}\nset: {sid}\nverdicts: desk.py results {sid}", flush=True)
    until = time.monotonic() + o.wait * 60
    while o.wait and load(sid)["results"]["state"] == WAITING:
        if time.monotonic() > until:
            print("No answer yet. Later: desk.py results " + sid)
            return 4
        time.sleep(min(5, o.wait * 60))
        ensure_running()                                   # a page that died meanwhile would look like a person who does not answer
    if o.wait:
        print(told(load(sid)))
    return 0


def print_queue() -> None:
    for i in queue()["items"]:
        print(f"{i['id']:8}  {i['stage']:6}  {i['title']}: {i['state']}  {i['eta']}" + "".join(f"\n          remark {r['time'][:16]}: {r['remark']}" for r in i["remarks"]))


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="desk.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    a = sub.add_parser("ask")
    a.add_argument("source", nargs="+")
    a.add_argument("--question", required=True)
    a.add_argument("--ab", action="store_true", help="two files are A and B of one pair")
    a.add_argument("--wait", type=float, default=0, metavar="MIN")
    b = sub.add_parser("results")
    b.add_argument("id")
    b.add_argument("--json", action="store_true")
    sub.add_parser("agreed").add_argument("id")
    sub.add_parser("withdraw").add_argument("id")
    sub.add_parser("queue").add_argument("file", nargs="?", type=Path)
    sub.add_parser("list")
    sub.add_parser("serve")
    o = ap.parse_args(argv)
    try:
        if o.command == "ask":
            return ask(o)
        if o.command == "serve":
            return serve()
        if o.command == "list":
            for s in every():
                print(f"{s['id']}  {s['results']['state']:9}  {s['created'][:16]}  recordings {len(s['samples'])}  {s['question']}")
        elif o.command == "results":
            data = load(o.id)
            print(json.dumps({**data["results"], "changed": [s["file"] for s in data["samples"] if changed(s, True)]}, ensure_ascii=False, indent=1) if o.json else told(data))
        elif o.command == "agreed":
            film, why = agreed(o.id)
            print(json.dumps({"file": film["file"], **film["publish"]}, ensure_ascii=False) if film else f"desk: no: {why}", file=sys.stdout if film else sys.stderr)
            return 0 if film else 1
        elif o.command == "withdraw":
            withdraw(o.id)
        else:
            if o.file:
                set_queue(o.file)
            print_queue()
        return 0
    except (Refused, OSError, ValueError, LookupError, AttributeError, TypeError, subprocess.SubprocessError) as error:
        print(f"desk: {error if isinstance(error, Refused) else repr(error)}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
