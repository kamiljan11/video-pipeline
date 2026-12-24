#!/usr/bin/env python3
"""own_screen.py: his own tool on screen is the real tool, recorded and clicked through, never a drawing of it.

Kamil 2026-12-14 (NOTES_LOG 210): "mowie o narzedziu a masz przeciez dostep do wszystkich artefaktow to czemu nie pokazesz
tego artefaktu nagranego ekranu i nie przeklikasz tego jak o tym gadasz ... musisz rozpoznawac jak mowie ze cos
przygotowalem to inna bramka przejmuje robote". The koszt AI long drew the calculator he made as a paper form.

This module owns that decision: which words mean "my own tool" (OWN_CUES), what a recorded walk through it is (a "demo"
source window: plan steps played by ~/.claude/tools/screen-demo in a headless browser, each step that has a "word" landing
on that word), and the gate that refuses a drawing where the tool itself exists.

Plan, in "source_windows" (source_window.py places it and draws the window; no "url", no "marks"):
  {"id": "kalkulator", "word": 2821, "end_word": 2858, "label": "Kalkulator kosztów AI", "demo": {
     "allow": ["file:/abs/folder/of/the/tool"], "address": "link w opisie filmu",
     "steps": [{"goto": "file:///abs/folder/of/the/tool/index.html"},
               {"click": "#sub-fee", "word": 2824}, {"type": "500"}, {"highlight": {"text": "Skąd wziąć"}, "word": 2842}]}}
  A step is a screen-demo step (goto, click, hover, type, press, scroll, wait, caption, zoom, highlight); "word" = the
  transcript word it must land on. Client data on a real page: "privacy": {"blur": [selectors]} beside "steps".

Scene map: a thought whose words name his own tool carries "screen": "<id of the demo window, or of the piece of its card
that shows real screenshots (an element with "shots")>", or "screen": null with "screen_why" when no tool exists to show.

CLI:
  own_screen.py need plan.json    the thoughts whose words name his own tool and have no real screen yet (exit 1 when any)
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

TOOL = Path(os.environ.get("VP_SCREEN_DEMO") or Path.home() / ".claude/tools/screen-demo/bin/screen-demo.mjs")  # not in this repository (README)
PROFILES = Path.home() / ".local" / "share" / "screen-demo" / "profiles"
FIT = Path(__file__).resolve().parent / "gfx" / "page_fit.mjs"
ASPECT_TOL = 0.01  # the take may differ from the window's shape by rounding only; more would be cut off without a word
PROFILE_RX = re.compile(r"[a-z0-9-]{1,40}")  # screen-demo's own rule for a profile name: never a path
FIT_TIMEOUT = 90  # s for the page to load and be measured
HOST_ENTRY_RX = re.compile(r"(?=.{3,253}$)([a-z0-9-]+\.)+[a-z0-9-]+", re.IGNORECASE)  # as screen-demo safety.allowEntryOk: no bare TLD
URL_RX = re.compile(r"(?:https?://[A-Za-z0-9.-]+(?::\d{1,5})?|file://)(?:/[A-Za-z0-9._~!$&'()*+,;=:%/?#-]*)?")
ENCODE_TIMEOUT = 600  # s for ffmpeg to fit one take into its window
KEY_FILES_MAX = 2000  # files of a local tool's folder; more is an error (a tool lives in a folder of its own)
STEP_KINDS = ("goto", "click", "hover", "type", "press", "scroll", "wait", "caption", "zoom", "highlight")
MAX_STEPS = 60
LATE_S = 0.35     # a step may land this long after its word (a click a third of a second late still reads as "on the word")
EARLY_S = 0.15
AIM_S = (LATE_S - EARLY_S) / 2  # the middle of what is allowed
TAKES = 6         # corrected takes at most: one take differs from the next by up to half a second on a busy computer (measured 2026-12-24)
TAKE_TIMEOUT = 600
SCALE = 1.8       # video pixels per CSS pixel of the tool's page: its text reads on a phone (a cited page is drawn at 1.5)
TAG = "MOJE NARZĘDZIE"

# "I made this": the verb, or his own / this very tool named. Not every "narzędzie": the film talks about AI tools all the time
OWN_CUES = re.compile(
    r"(?i)\bprzygotował(?:em|am|iśmy)\b"
    r"|\b(?:który|którą|które|co)\s+(?:sam\s+)?(?:z?budowałem|zrobiłem|napisałem|stworzyłem)\b"
    r"|\bmo(?:ja|ją|jej|im|jego|je|ją)\s+(?:\w+\s+)?(?:aplikacj\w*|narzędzi\w*|kalkulator\w*|artefak\w*)"
    r"|\b(?:tym|tego|ten)\s+kalkulator\w*|\baplikacj\w+\s+warsztatow\w+")


def item_problem(it: dict) -> str | None:
    """None when a plan entry's "demo" is usable, else why not (the steps reach a browser: nothing unchecked)"""
    d = it.get("demo")
    if not isinstance(d, dict):
        return "demo: an object {allow, steps}"
    if it.get("url") is not None or it.get("marks"):
        return "a demo window has no url and no marks (its steps mark what is said)"
    allow = d.get("allow")
    if not isinstance(allow, list) or not allow or not all(isinstance(a, str) and allow_entry_ok(a) for a in allow):
        return "demo.allow: the hosts or file:/abs/folder the take may open"
    adr = d.get("address", "")
    if not isinstance(adr, str) or len(adr) > 60 or "\n" in adr:
        return "demo.address: one line, up to 60 characters (the window's address bar)"
    steps = d.get("steps")
    if not isinstance(steps, list) or not 1 <= len(steps) <= MAX_STEPS:
        return f"demo.steps: 1..{MAX_STEPS} steps"
    last = it.get("word", 0)
    for n, s in enumerate(steps, 1):
        if not isinstance(s, dict) or len([k for k in s if k in STEP_KINDS and k not in ("caption", "zoom")] or [k for k in s if k in STEP_KINDS]) != 1:
            return f"demo step {n}: one of {'/'.join(STEP_KINDS)}"
        if "word" in s:
            w = s["word"]
            if type(w) is not int or not it.get("word", 0) <= w <= it.get("end_word", -1):
                return f"demo step {n}: word must lie between word and end_word"
            if w < last:
                return f"demo step {n}: its word comes before the word of an earlier step"
            last = w
    if "goto" not in steps[0]:
        return "demo step 1: goto (the page of the tool)"
    if "profile" in d and not (isinstance(d["profile"], str) and PROFILE_RX.fullmatch(d["profile"])):
        return "demo.profile: the name of a screen-demo login profile (a-z, 0-9, '-'; never a path)"
    for n, s in enumerate(steps, 1):
        if "goto" in s and not allowed(first_url(s), allow):
            return f"demo step {n}: goto opens a page outside demo.allow"
    served = any("goto" in s and local_path(first_url(s) or "") is None for s in steps)
    rev = d.get("rev")
    if rev is not None and not (isinstance(rev, str) and 1 <= len(rev) <= 40):
        return "demo.rev: a short text naming the version of the served tool"
    if served and rev is None:
        return ("demo.rev: the tool is served over the network, its content cannot be read to key the recording: name its "
                "version (a date, a commit) and change it when the tool changes")
    return None


def first_url(step: dict) -> str | None:
    """the address of a goto step, written as a string or as {url: ...}"""
    u = step.get("goto")
    u = u.get("url") if isinstance(u, dict) else u
    return u if isinstance(u, str) else None


def allow_entry_ok(a: str) -> bool:
    """one demo.allow entry, by screen-demo's own rule (safety.allowEntryOk): file:/abs/folder that is not the whole disk,
    localhost, or a host with a dot"""
    if a.startswith("file:"):
        d = a[5:]
        return d.startswith("/") and ".." not in Path(d).parts and not Path.home().is_relative_to(Path(d))  # not the disk, not home
    return a == "localhost" or bool(HOST_ENTRY_RX.fullmatch(a))


def local_path(url: str) -> Path | None:
    """the file a file:// address opens, as Chrome reads it (percent-decoded); None when it climbs with '..' or is
    encoded twice: such an address is never compared, it is refused"""
    u = urlsplit(url)
    if u.scheme != "file" or u.netloc not in ("", "localhost"):
        return None
    path = unquote(u.path)
    if "%" in path or ".." in Path(path).parts or "\x00" in path:
        return None
    return Path(path)


def plain_url(url: str) -> bool:
    """an address every parser reads the same way: scheme://host[:port]/path or file:///path, no user@, no backslash, no
    control or space. Python's urlsplit and Chrome's URL parser disagree on the rest ('https://a\\@b/' is host b here and
    host a in Chrome), so the rest is refused instead of compared"""
    return bool(URL_RX.fullmatch(url))


def allowed(url: str | None, allow: list[str]) -> bool:
    """True when url is a page demo.allow names: a host (or its subdomain) over http(s), or a file under a
    file:/abs/folder entry. The fit check opens the page before screen-demo runs its own allow-list, so it is held here
    by the same rules (screen-demo safety.hostAllowed) and once more inside gfx/page_fit.mjs with Chrome's own parser"""
    if not url or not plain_url(url):
        return False
    ok = [a for a in allow if isinstance(a, str) and allow_entry_ok(a)]
    u = urlsplit(url)
    if u.scheme == "file":
        path = local_path(url)
        return path is not None and any(a.startswith("file:") and path.is_relative_to(Path(a[5:])) for a in ok)
    if u.scheme in ("http", "https") and u.hostname:
        h = u.hostname.lower()
        return any(not a.startswith("file:") and (h == a.lower() or h.endswith("." + a.lower())) for a in ok)
    return False


def placed(it: dict, word_t, at: float) -> dict:
    """the plan's demo as an EDL value: each step's "word" becomes "t", seconds from the window's start. word_t(w) =
    output second of word w, None when it was cut (the step then follows the one before it)"""
    d = it["demo"]
    steps = []
    for s in d["steps"]:
        s2 = {k: v for k, v in s.items() if k != "word"}
        if "word" in s and (t := word_t(s["word"])) is not None:
            s2["t"] = round(max(0.0, t - at), 3)
        steps.append(s2)
    return {"allow": list(d["allow"]), "address": d.get("address", ""), "steps": steps,
            **({"privacy": d["privacy"]} if isinstance(d.get("privacy"), dict) else {}),
            **({"profile": d["profile"]} if isinstance(d.get("profile"), str) else {}),
            **({"rev": d["rev"]} if isinstance(d.get("rev"), str) else {})}


class KeyError_(ValueError):
    """the inputs of a take cannot be keyed (the tool's folder is too big to hash): named, never a silent stale clip"""


def _tree_hash(root: Path, h) -> None:
    files = []
    for f in root.rglob("*"):  # stops at the limit: a folder far too big (a home folder) is not walked to its end
        if f.is_file():
            files.append(f)
            if len(files) > KEY_FILES_MAX:
                raise KeyError_(f"the tool's folder {root} holds over {KEY_FILES_MAX} files: keep the tool in a folder "
                                "of its own, so an edit to it is seen and it is recorded again")
    files.sort()
    for f in files:
        h.update(f"{f.relative_to(root)}\0".encode())
        with f.open("rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        h.update(b"\0")


def recorder_key() -> str:
    """the recorder itself: screen-demo's version and its own code (bin, src), so a changed recorder records again"""
    h = hashlib.sha256()
    root = TOOL.parent.parent
    for f in [root / "package.json", *sorted((root / "bin").glob("*.mjs")), *sorted((root / "src").rglob("*.mjs"))]:
        if f.is_file():
            h.update(f"{f.relative_to(root)}\0".encode()); h.update(f.read_bytes())
    return h.hexdigest()[:16]


def content_key(demo: dict) -> str:
    """ONE key over everything a take is made from besides the plan's own demo object (which the job key holds):
    - a local tool: every file of the folder its page lies in (page, css, js, pictures), read whole; a folder over
      KEY_FILES_MAX files raises KeyError_ (no silent cut-off);
    - a tool served over http(s) / localhost: its address and demo "rev" (its content cannot be read from here: the editor
      bumps "rev" when the served tool changed; item_problem asks for it);
    - the recorder: screen-demo's version and code (recorder_key).
    The same inputs always give the same key; a change to any of them gives another, and the clip is recorded again."""
    h = hashlib.sha256()
    seen: set[Path] = set()
    for s in demo["steps"]:
        u = first_url(s)
        if not isinstance(u, str):
            continue
        p = local_path(u)
        if p is None:
            h.update(f"url:{u}\0".encode())
        elif p.is_file() and p.parent not in seen:
            seen.add(p.parent); h.update(f"dir:{p.parent}\0".encode()); _tree_hash(p.parent, h)
    h.update(f"rev:{demo.get('rev', '')}\0recorder:{recorder_key()}".encode())
    return h.hexdigest()[:16]


def script(name: str, demo: dict, view: dict, waits: dict[int, float]) -> dict:
    """the screen-demo script of a window: the page laid out so that SCALE video pixels show one CSS pixel; waits[n] =
    seconds of rest put before step n (0-based) so that it lands on its word"""
    steps = []
    for n, s in enumerate(demo["steps"]):
        if waits.get(n, 0) > 0.02:
            steps.append({"wait": round(waits[n], 3), "pause": 0})
        steps.append({k: v for k, v in s.items() if k != "t"})
    even = lambda x: 2 * round(x / 2)
    return {"name": name, "title": name, "allow": demo["allow"],
            "video": {"width": even(view["width"] / SCALE), "height": even(view["height"] / SCALE), "resolution": "2160p", "fps": 30},
            "pace": {"beat": 0.25, "cps": 13}, "captions": "timeline", "max_seconds": 240,
            **({k: demo[k] for k in ("privacy", "profile") if k in demo}), "steps": steps}


def fit_problem(demo: dict, sc: dict) -> str | None:
    """the page at the recording's layout size: a document wider than the view or an element crossing the right edge
    is a page shown wrong (half of it would be outside the frame), named before a second is recorded"""
    url = first_url(demo["steps"][0])
    if not allowed(url, demo.get("allow", [])):
        return "the page of step 1 is outside demo.allow: not opened"
    v = sc["video"]
    cmd = ["node", str(FIT), str(url), str(v["width"]), str(v["height"]), "--allow", json.dumps([a for a in demo.get("allow", []) if isinstance(a, str) and allow_entry_ok(a)])]
    if "profile" in demo:
        if not (isinstance(demo["profile"], str) and PROFILE_RX.fullmatch(demo["profile"])):
            return "demo.profile is not the name of a login profile: not opened"
        cmd += ["--profile", str(PROFILES / demo["profile"])]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, check=False, timeout=FIT_TIMEOUT)
    except subprocess.TimeoutExpired:
        return f"the page did not load in {FIT_TIMEOUT} s, so its fit could not be checked"
    if r.returncode:
        return f"the page could not be opened to check that it fits: {r.stderr.strip()[-200:]}"
    try:
        got = json.loads(r.stdout)
    except ValueError:
        return f"the fit check answered no JSON: {r.stdout.strip()[:120]!r}"
    return fit_verdict(got, v["width"])


def fit_verdict(got: dict, width: int) -> str | None:
    if got["scrollWidth"] > got["width"] + 1:
        return (f"the page is {got['scrollWidth']} px wide in a {width} px view: its right side would be outside the frame "
                "(a page made for a wider screen: give the tool a layout for this width)")
    if got["cut"]:
        return f"the right edge of the {width} px view cuts: {'; '.join(got['cut'])}"
    return None


def shape_problem(tl: dict, view: dict) -> str | None:
    """the take has the window's shape (the fill crop below may only trim rounding, never content)"""
    out = tl["video"]
    if not (out.get("width") and out.get("height")):
        return None
    a, b = out["width"] / out["height"], view["video"]["width"] / view["video"]["height"]
    return None if abs(a / b - 1) <= ASPECT_TOL else (
        f"the take is {out['width']}x{out['height']}, the window {view['video']['width']}x{view['video']['height']}: "
        "fitting one into the other would cut the page")


def take(script_d: dict, out: Path) -> tuple[dict | None, str]:
    """one take: (timeline with "dir", "") or (None, why)"""
    out.mkdir(parents=True, exist_ok=True)
    f = out / f"{script_d['name']}.yaml"
    f.write_text(json.dumps(script_d, ensure_ascii=False, indent=1))  # JSON is YAML
    try:
        r = subprocess.run(["node", str(TOOL), "run", str(f), "--out", str(out / "takes")], capture_output=True, text=True,
                           timeout=TAKE_TIMEOUT, check=False)
    except subprocess.TimeoutExpired:
        try:
            subprocess.run(["node", str(TOOL), "stop"], check=False, capture_output=True, timeout=30)
        except subprocess.TimeoutExpired:
            pass  # the take is already reported as run over; the next take starts its own browser
        return None, f"the take ran over {TAKE_TIMEOUT} s"
    if r.returncode:
        return None, f"screen-demo exit {r.returncode}: {(r.stderr or r.stdout).strip()[-400:]}"
    try:
        res = json.loads(r.stdout.strip().splitlines()[-1])
        tl = json.loads(Path(res["timeline"]).read_text())
    except (ValueError, KeyError, IndexError, OSError) as e:
        return None, f"screen-demo gave no timeline ({e})"
    tl["dir"] = str(Path(res["timeline"]).parent)
    return tl, ""


def step_times(tl: dict, script_d: dict, n_steps: int) -> dict[int, float]:
    """{plan step index: second of its event}; the script's inserted waits shift the take's step numbers"""
    own = [k for k, s in enumerate(script_d["steps"], 1) if not ("wait" in s and s.get("pause") == 0)]
    back = {k: n for n, k in enumerate(own)}
    out: dict[int, float] = {}
    for e in tl.get("events", []):
        n = back.get(e.get("step"))
        if n is not None and n < n_steps and n not in out:
            out[n] = float(e["t"])
    return out


def fit(targets: dict[int, float], got: dict[int, float]) -> tuple[dict[int, float], list[str]]:
    """waits that move every step with a target onto it, from a take made without waits: ({step: wait}, problems). A step
    that already comes later than its word cannot be moved earlier: what is before it takes too long"""
    waits, shift, bad = {}, 0.0, []
    for n in sorted(targets):
        if n not in got:
            bad.append(f"step {n + 1} left no event in the take (a wait or a caption cannot carry a word)"); continue
        need = targets[n] - (got[n] + shift)
        if need > 0.02:
            waits[n] = round(need, 3); shift += need
        elif need < -LATE_S:
            bad.append(f"step {n + 1} lands {-need:.1f} s after its word: the steps before it take too long (fewer steps, "
                       f"shorter typing, or an earlier start of the window)")
    return waits, bad


def refit(targets: dict[int, float], got: dict[int, float], waits: dict[int, float]) -> dict[int, float]:
    """the waits for the next take, from where the steps landed with these ones; a wait moves every later step along"""
    new, shift = {}, 0.0
    for n in sorted(targets):
        before = waits.get(n, 0.0)
        new[n] = round(max(0.0, before + targets[n] + AIM_S - (got[n] + shift)), 3)
        shift += new[n] - before
    return new


def off_word(targets: dict[int, float], got: dict[int, float]) -> list[str]:
    return [f"step {n + 1} left no event in the take" if n not in got else f"step {n + 1} lands {got[n] - t:+.2f} s off its word"
            for n, t in sorted(targets.items()) if n not in got or not -EARLY_S <= got[n] - t <= LATE_S]


def record(entry: dict, view: dict, key: str) -> str | None:
    """Records the entry's demo into entry["file"] (+ .json meta). One take to measure where the steps land, then takes with
    the waits that put them on their words, each corrected by the one before, until all steps are on their words or TAKES
    are used up. None = done, else why not."""
    if not TOOL.is_file():
        return (f"screen-demo is not installed ({TOOL}). It is the author's own recorder and not public yet; without it "
                "record the page yourself and use it as b-roll, or set \"screen\": null with a \"screen_why\"")
    demo = entry["demo"]
    targets = {n: s["t"] for n, s in enumerate(demo["steps"]) if "t" in s}
    work = Path(entry["file"]).with_suffix(".demo")
    sc = script(entry["id"], demo, view, {})
    if why := fit_problem(demo, sc):
        return why
    tl, why = take(sc, work)
    if tl is None:
        return why
    if why := shape_problem(tl, view):
        return why
    waits, bad = fit(targets, step_times(tl, sc, len(demo["steps"])))
    if bad:
        return "; ".join(bad)
    got = step_times(tl, sc, len(demo["steps"]))
    off = off_word(targets, got)
    for _ in range(TAKES):
        if not off:
            break
        sc = script(entry["id"], demo, view, waits)
        tl, why = take(sc, work)
        if tl is None:
            return why
        got = step_times(tl, sc, len(demo["steps"]))
        off = off_word(targets, got)
        if any(n not in got for n in targets):
            break
        waits = refit(targets, got, waits)
    if off:
        return "; ".join(off) + f" (after {TAKES} takes)"
    dur = float(tl["video"]["duration"])
    last = max(got.values(), default=0.0)  # the rest after the last step may be cut by the window's end, a step may not
    if last > entry["dur"] - 0.3:
        return f"the last step of the walk comes at {last:.1f} s, the window is {entry['dur']:.1f} s: drop steps or give it more words"
    v = view["video"]
    vf = (f"scale={v['width']}:{v['height']}:force_original_aspect_ratio=increase:flags=lanczos,crop={v['width']}:{v['height']}:0:0,"
          f"tpad=stop_mode=clone:stop_duration={max(0.0, entry['dur'] + 1.0 - dur):.3f},fps=30")
    try:
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(Path(tl["dir"]) / tl["video"]["file"]), "-an", "-vf", vf,
                            "-c:v", "libvpx-vp9", "-crf", "18", "-b:v", "0", "-row-mt", "1", "-deadline", "good", "-cpu-used", "4",
                            "-f", "matroska", entry["file"]], capture_output=True, text=True, check=False, timeout=ENCODE_TIMEOUT)
    except subprocess.TimeoutExpired:
        return f"ffmpeg did not fit the take into its window in {ENCODE_TIMEOUT} s"
    if r.returncode:
        return f"ffmpeg: {r.stderr.strip()[-300:]}"
    shutil.copy2(Path(tl["dir"]) / "contact.jpg", Path(entry["file"]).with_suffix(".contact.jpg"))
    Path(entry["file"]).with_suffix(".json").write_text(json.dumps(
        {"key": key, "trim": 0.0, "marks": [], "blank": 0.0, "demo": True, "duration": dur,
         "steps": {str(n + 1): round(t, 3) for n, t in sorted(got.items())}}, indent=1))
    return None


def real_pieces(els: dict) -> set[str]:
    """ids of a card's elements that show real screenshots of the tool (an element with "shots": image files)"""
    return {i for i, e in els.items() if isinstance(e.get("shots"), list) and e["shots"]}


def thought_problem(tag: str, b: dict, els: dict, said: str, demos: dict[str, tuple[int, int]]) -> str | None:
    """the gate, called by scene_map.problems per thought. demos = {demo window id: (word, end_word)} of the plan"""
    m = OWN_CUES.search(said)
    if "screen" not in b:
        if not m:
            return None
        return (f"{tag}: he speaks of his own tool ({m.group(0).strip()!r}): show the real thing, recorded and clicked through "
                f"(a demo source window, own_screen.py), and name it in \"screen\"; or \"screen\": null with \"screen_why\" when "
                f"there is nothing to record. A drawing of his own tool is not it (Kamil 2026-12-14)")
    s = b["screen"]
    if s is None:
        why = b.get("screen_why")
        return None if isinstance(why, str) and len(why.strip()) >= 20 else f"{tag}: \"screen\": null needs \"screen_why\" (why no real screen)"
    if s in demos:
        w0, w1 = demos[s]
        near = w0 - 60 <= b["w"][0] <= w1 + 60  # the window may open a sentence later than the words that announce it
        return None if near else f"{tag}: screen {s!r} is a window on words {w0}-{w1}, far from this thought ({b['w'][0]}-{b['w'][1]})"
    if s in real_pieces(els) and s in (b.get("pieces") or []):
        return None
    return f"{tag}: screen {s!r} is neither a demo source window of the plan nor a piece of this thought that shows real screenshots (\"shots\")"


def demos_of(plan: dict) -> dict[str, tuple[int, int]]:
    return {w["id"]: (w["word"], w["end_word"]) for w in plan.get("source_windows", [])
            if isinstance(w, dict) and isinstance(w.get("demo"), dict) and type(w.get("word")) is int and type(w.get("end_word")) is int}


def main(argv: list[str]) -> int:
    if len(argv) != 3 or argv[1] != "need":
        sys.exit((__doc__ or "").split("CLI:")[-1])
    import scene_map  # the words and the thoughts as the film's own check reads them
    d = Path(argv[2]).resolve().parent
    plan = json.loads(Path(argv[2]).read_text())
    words = scene_map.word_texts(json.loads((d / plan["words"]).read_text()))
    smap = json.loads((d / plan.get("scene_map", "scene_map.json")).read_text())
    n = 0
    for k, b in enumerate(smap.get("thoughts", [])):
        said = "".join(words[b["w"][0]:b["w"][1] + 1])
        if "screen" not in b and (m := OWN_CUES.search(said)):
            n += 1
            print(f"own_screen: thought {k} (w {b['w']}, card {b.get('card')}): {m.group(0).strip()!r} in \"{said.strip()[:140]}\"")
    print(f"own_screen: {n} thought(s) wait for a real screen")
    return 1 if n else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
