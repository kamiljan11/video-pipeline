#!/usr/bin/env python3
"""source_window.py: the source a long cites, as a live page in a window with the speaker in the corner circle.

Kamil 2026-12-11: when the film cites a page, do not cut a small snippet of it; show the recorded screen of that page in a
window, with the fact marked on it (like the monthly AI news, path 4), but not full screen: the speaker stays in the corner
(the 16:9 PiP circle) and the page sits in a browser window beside him. This module owns that one decision (how a source
window looks and when it is on screen); build_edl.py, assemble.py and run_v4.sh only call it.

Plan key (16:9 only), one entry per cited page:
  "source_windows": [{"id": "cennik", "url": "https://claude.com/pricing", "word": 812, "end_word": 870,
                      "label": "Cennik Claude", "marks": [{"text": "$20", "word": 815}]}]
  word / end_word = the first and last word said over the window (transcript indices); marks = the exact text on the page
  that gets the marker stroke when its word is said (at most MAX_MARKS).
  His own tool (own_screen.py): "demo": {allow, steps, address} instead of "url" and "marks": the tool itself is opened and
  clicked through by ~/.claude/tools/screen-demo, each step with a "word" landing on that word.

Flow: build_edl.py -> place() puts each entry on the cut (output seconds) in edl["srcwin"] -> run_v4.sh runs
`source_window.py record edl_<n>.json`: gfx/source_rec.mjs records each page (live Chrome, the cursor, the marks swept in
on their words) into <work>/sources/<id>.webm, kept while its job is the same -> assemble.py draws filters(): the theme
background, the window with its address bar, the page clip inside, the source name in the free corner, and adds the window
time to the PiP spans, so the corner circle with the speaker is drawn over it.

CLI:
  source_window.py record edl.json   record every srcwin page whose clip is missing or made for another job
  source_window.py check plan.json   the plan's entries, checked without the transcript order (exit 1 on a bad one)
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import signal
import subprocess
import sys
from pathlib import Path

import own_screen  # his own tool recorded and clicked through: a window with "demo" instead of "url"
import switches  # next to this script: how a window fades and how long it is held for the next screen

HERE = Path(__file__).resolve().parent
RECORDER = HERE / "gfx" / "source_rec.mjs"
FONT = HERE / "fonts" / "Montserrat-VF.ttf"  # the window layer's text (gfx/source_rec.mjs embeds it)
MAX_MARKS = 4
DUR = (3.0, 90.0)  # s a window may stay on screen: shorter is a flash, longer is a screen recording, not a cited source
REC_TIMEOUT = 300  # s for one page (load + the window's length + saving the video)
ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,39}")


def layout(W: int = 2560, H: int = 1440, pip_size: int = 600, margin: int = 72) -> dict:
    """Window geometry on the frame, clear of the PiP circle (assemble.py: pip at W-PS-M, H-PS-M-20, its frame 40 px
    around it at 600 px). The page fills the left part; the column above the circle holds the source name."""
    if W < H:
        raise ValueError("source windows are 16:9 only (the vertical films have no PiP circle beside a window)")
    k = W / 2560
    fpad = round(pip_size * 40 / 600)
    pip_x, pip_y = W - pip_size - margin, H - pip_size - margin - 20
    x, y = round(100 * k), round(96 * k)
    right = pip_x - fpad - round(48 * k)  # 48 px of air between the window and the circle's frame
    bottom = H - round(96 * k)
    bar = round(56 * k)
    border = max(2, round(3 * k))
    win = {"x": x, "y": y, "w": right - x, "h": bottom - y}
    content = {"x": x + border, "y": y + bar, "w": (right - x - 2 * border) // 2 * 2, "h": (bottom - y - bar - border) // 2 * 2}
    side = {"x": right + round(56 * k), "y": y + round(40 * k), "w": W - margin - right - round(56 * k)}
    return {"W": W, "H": H, "win": win, "bar": bar, "border": border, "content": content, "side": side,
            "pip": {"x": pip_x, "y": pip_y, "size": pip_size, "pad": fpad}}


def viewport(geom: dict, zoom: float = 1.5) -> dict:
    """Browser viewport of the recording = the content box, pixel for pixel (Playwright records at the viewport size; a
    bigger video size only pads it grey), and the page drawn at CSS zoom `zoom`, so its text is 1.5x the size it would
    have at 1:1 (readable on a phone)."""
    c = geom["content"]
    return {"width": c["w"], "height": c["h"], "zoom": zoom, "video": {"width": c["w"], "height": c["h"]}}


def check_item(it, n_words: int | None = None) -> str | None:
    """None when a plan entry is usable, else why not (plan data comes from an editor: nothing reaches ffmpeg unchecked)."""
    if not isinstance(it, dict):
        return "entry is not an object"
    if not isinstance(it.get("id"), str) or not ID.fullmatch(it["id"]):
        return f"id {it.get('id')!r}: lowercase letters, digits, _ or -, at most 40"
    url = it.get("url")
    demo = "demo" in it
    if demo and (bad := own_screen.item_problem(it)):
        return f"{it['id']}: {bad}"
    if not demo and (not isinstance(url, str) or not url.startswith("https://") or len(url) > 400 or any(c in url for c in " '\"\\\n")
            or "@" in url.split("/")[2]):
        return f"{it['id']}: url must be a plain https:// address (no user:password@)"
    for k in ("word", "end_word"):
        v = it.get(k)
        if type(v) is not int or v < 0 or (n_words is not None and v >= n_words):
            return f"{it['id']}: {k} must be a transcript word index" + (f" (0..{n_words - 1})" if n_words else "")
    if it["end_word"] < it["word"]:
        return f"{it['id']}: end_word before word"
    label = it.get("label", "")
    if not isinstance(label, str) or len(label) > 40 or "\n" in label:
        return f"{it['id']}: label: one line, up to 40 characters (drawn escaped in HTML)"
    marks = it.get("marks", [])
    if not isinstance(marks, list) or len(marks) > MAX_MARKS:
        return f"{it['id']}: marks: a list of at most {MAX_MARKS}"
    for m in marks:
        if not isinstance(m, dict) or not isinstance(m.get("text"), str) or not 1 <= len(m["text"].strip()) <= 120:
            return f"{it['id']}: a mark needs the page text to mark (1..120 characters)"
        w = m.get("word")
        if type(w) is not int or not it["word"] <= w <= it["end_word"]:
            return f"{it['id']}: mark {m['text'][:30]!r}: word must lie between word and end_word"
    return None


def host(url: str) -> str:
    return re.sub(r"^www\.", "", url.split("/")[2]) if url.count("/") >= 2 else url


def place(items, words, segments, overlays, work: str | Path, src2out, total: float) -> tuple[list[dict], list[dict]]:
    """EDL entries [{id, url, label, at, dur, marks: [{text, t}], file}] in output seconds, and the skipped ones with a
    reason. src2out(t) = output second of source second t (build_edl's clock, timeline.src2out with its EXACT).
    An entry is skipped when it is bad (check_item), its first or last word was cut, it is shorter or longer than DUR,
    it overlaps a card (a card would cover the window) or another window."""
    out, skipped = [], []
    if not isinstance(items, list):
        return [], [{"id": None, "reason": "source_windows is not a list"}]
    cards = [(o["at"], o["at"] + o["dur"]) for o in overlays if "dur" in o]
    kept = lambda t: any(s["in"] <= t <= s["out"] for s in segments)
    for it in sorted((i for i in items if isinstance(i, dict)), key=lambda i: i.get("word", 0) if type(i.get("word")) is int else 0):
        bad = check_item(it, len(words))
        if bad:
            skipped.append({"id": it.get("id"), "reason": bad}); continue
        t0, t1 = words[it["word"]][0], words[it["end_word"]][1]
        if not (kept(t0) and kept(t1)):
            skipped.append({"id": it["id"], "reason": "its first or last word was cut"}); continue
        at, end = round(src2out(t0), 3), round(min(src2out(t1) + 0.4, total), 3)
        dur = round(end - at, 3)
        if not DUR[0] <= dur <= DUR[1]:
            skipped.append({"id": it["id"], "reason": f"{dur:.1f} s on screen, allowed {DUR[0]:g}..{DUR[1]:g} s"}); continue
        if any(at < b and end > a for a, b in cards):
            skipped.append({"id": it["id"], "reason": "a card is on screen in its time (move the card or the window)"}); continue
        if out and at < out[-1]["at"] + out[-1]["dur"]:
            skipped.append({"id": it["id"], "reason": f"overlaps window {out[-1]['id']}"}); continue
        marks = []
        for m in it.get("marks", []):
            t = words[m["word"]][0]
            if kept(t):
                marks.append({"text": m["text"].strip(), "t": round(max(0.0, src2out(t) - at), 3)})
        e = {"id": it["id"], "url": it.get("url"), "label": it.get("label") or host(it.get("url") or it["id"]), "at": at, "dur": dur,
             "marks": marks, "file": str(Path(work).resolve() / "sources" / f"{it['id']}.webm")}
        if "demo" in it:  # his own tool: the steps on the film's clock (a step whose word was cut follows the one before)
            del e["url"]
            e["demo"] = own_screen.placed(it, lambda w: round(src2out(words[w][0]), 3) if kept(words[w][0]) else None, at)
        out.append(e)
    return out, skipped


def job(entry: dict, geom: dict, theme: dict | None = None) -> dict:
    """What gfx/source_rec.mjs makes for one EDL entry: the page clip and the still window layer (its key decides whether
    the files on disk are still good). theme: themes.load() of the work dir ({"acc", "ink"}), None = kamiljan colours."""
    th = theme or {"acc": "#22D3EE", "ink": "#06101A"}
    if "demo" in entry:  # the tool's own pages are part of the key: an edited tool is recorded again
        adr = entry["demo"].get("address") or entry["label"]
        return {"demo": entry["demo"], "content": own_screen.content_key(entry["demo"]), "dur": entry["dur"],
                "view": viewport(geom, own_screen.SCALE), "out": entry["file"],
                "frame": {"out": frame_of(entry), "geom": geom, "label": entry["label"], "host": adr, "address": adr,
                          "tag": own_screen.TAG, "acc": th["acc"], "bg": th["ink"], "font": str(FONT)}}
    return {"url": entry["url"], "dur": entry["dur"], "marks": entry["marks"], "view": viewport(geom), "out": entry["file"],
            "frame": {"out": frame_of(entry), "geom": geom, "label": entry["label"], "host": host(entry["url"]),
                      "acc": th["acc"], "bg": th["ink"], "font": str(FONT)}}


def frame_of(entry: dict) -> str:
    """the still window layer of an entry (made with its clip by gfx/source_rec.mjs)"""
    return str(Path(entry["file"]).with_suffix(".frame.png"))


def job_key(j: dict) -> str:
    rec = RECORDER.read_bytes() if RECORDER.is_file() else b""
    if "demo" in j:
        rec += Path(own_screen.__file__).read_bytes()
    return hashlib.sha256(json.dumps(j, sort_keys=True).encode() + rec).hexdigest()[:16]


def clip_ok(entry: dict, geom: dict, theme: dict | None = None) -> bool:
    """the clip and its meta exist and were recorded for this very job (same page, length, marks, viewport, recorder)"""
    meta = Path(entry["file"]).with_suffix(".json")
    if not (Path(entry["file"]).is_file() and meta.is_file() and Path(frame_of(entry)).is_file()):
        return False
    try:
        m = json.loads(meta.read_text())
    except (OSError, ValueError):
        return False
    try:
        key = job_key(job(entry, geom, theme))
    except own_screen.KeyError_ as e:  # the take's inputs cannot be keyed: named, and never a clip taken for good
        print(f"source_window {entry.get('id')}: {e}", file=sys.stderr)
        return False
    return isinstance(m, dict) and m.get("key") == key and not not_marked(m) and not view_problems(m)


def not_marked(meta: dict) -> list[str]:
    """the marks the recorder did not find on the page: a window without its fact is not a finished clip"""
    return [m.get("text", "?") for m in meta.get("marks", []) if not (isinstance(m, dict) and m.get("found") is True)]


BLANK_MAX = 0.2  # of the window's height with nothing drawn when the window opens (the TechRadar clip: 0.32, an empty ad slot)


def view_problems(meta: dict) -> list[str]:
    """what the film would show wrong although every fact was found (Kamil 2026-12-14, NOTES_LOG 200: "artykulu nie
    przewijales ... z podkreslaniem rzeczy i tez jest biale miejsce nad"): a marked fact that was not in view when it was
    marked (the page did not scroll to it), an empty band over the page. The recorder measures both (gfx/source_rec.mjs)"""
    out = [f"the fact {m.get('text', '?')!r} was marked outside the view: the page did not scroll to it"
           for m in meta.get("marks", []) if isinstance(m, dict) and m.get("found") is True and m.get("seen") is not True]
    blank = meta.get("blank")
    if not isinstance(blank, (int, float)) or isinstance(blank, bool):
        out.append("the recorder did not measure the empty band of the view (an older clip: record it again)")
    elif blank > BLANK_MAX:
        out.append(f"{blank:.0%} of the window's height is an empty band when it opens (at most {BLANK_MAX:.0%}): an empty ad "
                   f"slot or a page that did not load; open the window lower on the page or pick another source")
    return out


def trim_of(entry: dict) -> float:
    """seconds at the start of the clip before the page was ready (load, consent layers hidden): cut off in the film"""
    meta = json.loads(Path(entry["file"]).with_suffix(".json").read_text())
    t = meta.get("trim")
    if not isinstance(t, (int, float)) or isinstance(t, bool) or not 0 <= t <= 60:
        raise ValueError(f"{entry['file']}: meta trim {t!r} is not 0..60 s")
    return float(t)


def _end(e: dict) -> float:
    """film second the window leaves: its own length, or "end" from switches.join (held for the next screen)"""
    return e.get("end", e["at"] + e["dur"])


def inputs(entries: list[dict]) -> list[str]:
    """assemble.py input arguments: per window its still layer (looped) and its page clip (read up to what is used)"""
    args = []
    for e in entries:  # the still layer on the film's clock, only while its window is on (a card's -itsoffset, assemble.py)
        args += ["-loop", "1", "-framerate", "30", "-itsoffset", f"{e['at']:.3f}", "-t", f"{_end(e) - e['at']:.3f}", "-i", frame_of(e)]
        args += ["-f", "matroska", "-protocol_whitelist", "file", "-t", f"{e['ss'] + e['dur'] + 0.5:.3f}", "-i", e["file"]]
    return args


def filters(entries: list[dict], first_input: int, geom: dict, last: str, E: str = "\\") -> tuple[list[str], str]:
    """filter graph parts that draw every window over `last` (the picture before the cards); entries carry "ss" (the
    clip's trim). Input numbers: window k = first_input + 2k (still layer), +1 (clip). Returns (parts, new last label)."""
    fc, c = [], geom["content"]
    for k, e in enumerate(entries):
        i_fr, i_clip = first_input + 2 * k, first_input + 2 * k + 1
        a, b = e["at"], _end(e)
        en = f"between(t{E},{a:.3f}{E},{b:.3f})"
        fc.append(f"[{i_clip}:v]setpts=PTS-STARTPTS,trim=start={e['ss']:.3f}:duration={min(e['dur'], b - a):.3f},setpts=PTS-STARTPTS+{a:.3f}/TB,"
                  f"scale={c['w']}:{c['h']}:force_original_aspect_ratio=increase:flags=lanczos,crop={c['w']}:{c['h']}:0:0,"
                  f"setsar=1,fps=30,format=yuv420p[sw{k}]")
        # the window and its page are one layer that fades like a card (switches.py: it cut in hard, Kamil 2026-12-14); the
        # page's last frame stays while the window is held for the next screen
        fade = (f",fade=t=in:st={a:.3f}:d={switches.SWITCH_S}:alpha=1" if e.get("fade_in", True) else "") \
            + (f",fade=t=out:st={b - switches.SWITCH_S:.3f}:d={switches.SWITCH_S}:alpha=1" if e.get("fade_out", True) else "")
        fc.append(f"[{i_fr}:v]format=yuva444p[swf{k}]")
        fc.append(f"[swf{k}][sw{k}]overlay={c['x']}:{c['y']}:eof_action=repeat:format=auto,format=yuva444p{fade}[swl{k}]")
        fc.append(f"[{last}][swl{k}]overlay=enable={en}:eof_action=pass:format=auto[swv{k}]")
        last = f"swv{k}"
    return fc, last


def edl_problems(entries) -> list[str]:
    """what edl_guard.py refuses in edl["srcwin"]: every value here reaches an ffmpeg command line or a browser"""
    if not isinstance(entries, list):
        return ["srcwin: a list"]
    out = []
    num = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool) and x >= 0
    for e in entries:
        ok = (isinstance(e, dict) and isinstance(e.get("id"), str) and ID.fullmatch(e["id"])
              and check_item({"id": e["id"], "word": 0, "end_word": 0, "label": e.get("label", ""),
                              **({"demo": e["demo"]} if "demo" in e else {"url": e.get("url")})}) is None
              and num(e.get("at")) and num(e.get("dur")) and DUR[0] <= e["dur"] <= DUR[1]
              and isinstance(e.get("file"), str) and e["file"].startswith("/") and e["file"].endswith(".webm") and "'" not in e["file"]
              and Path(e["file"]).parent.name == "sources" and Path(e["file"]).stem == e.get("id")
              and os.path.normpath(e["file"]) == e["file"]
              and isinstance(e.get("marks"), list) and len(e["marks"]) <= MAX_MARKS
              and all(isinstance(m, dict) and isinstance(m.get("text"), str) and 1 <= len(m["text"].strip()) <= 120
                      and num(m.get("t")) and m["t"] <= e["dur"] for m in e["marks"]))
        if not ok:
            out.append(f"srcwin {e.get('id') if isinstance(e, dict) else e!r}: id, https url, label, numeric at / dur "
                       f"({DUR[0]:g}..{DUR[1]:g} s), an absolute, normalised sources/<id>.webm file and marks [{{text 1..120, t <= dur}}]")
    return out


def for_plan(P: dict, words, segments, busy: list[dict], work: str | Path, src2out, total: float) -> list[dict] | None:
    """build_edl.py: the plan's source_windows as EDL entries (None = the plan has none); a film that cannot carry
    them, or an entry that cannot be placed, stops here by name (a source the film cites must not vanish)"""
    if "source_windows" not in P:
        return None
    if P.get("vertical"):
        sys.exit("source_windows: 16:9 films only (no PiP circle beside a window in 9:16)")
    if P.get("head_track") is False:
        sys.exit("source_windows: needs head_track (the PiP circle is cut from the recording)")
    entries, skipped = place(P["source_windows"], words, segments, busy, work, src2out, total)
    if skipped:
        sys.exit("source_windows: " + "; ".join(f"{x['id']}: {x['reason']}" for x in skipped))
    return entries


def for_assemble(edl: dict, W: int, H: int) -> list[dict]:
    """assemble.py: the EDL's windows with their trim (ss), each with a clip recorded for this very job, or a stop"""
    entries = [dict(e) for e in edl.get("srcwin", [])]
    if not entries:
        return entries
    if edl.get("head_track") is not True:  # the old PiP path crops the circle from the picture, here the window
        sys.exit("assemble: source windows need \"head_track\": true (edl_guard refuses it too)")
    geom = layout(W, H, edl.get("pip_size", 600))
    for e in entries:  # a clip recorded for another job (other marks, length, theme) is not used silently
        if not clip_ok(e, geom, edl.get("theme")):
            sys.exit(f"assemble: source window {e['id']}: no recording for this job {e['file']} (python3 source_window.py record <edl>)")
        e["ss"] = trim_of(e)
    return entries


def run_recorder(job_file: Path, timeout: float | None = None) -> tuple[int | None, str]:
    """node RECORDER job_file in its own process group: on a timeout the whole group (node, Chrome, the proxy) is
    killed, not node alone, so no browser is left behind on the render laptop. (None, text) = timed out"""
    p = subprocess.Popen(["node", str(RECORDER), str(job_file)], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         text=True, start_new_session=True)
    try:
        out, err = p.communicate(timeout=REC_TIMEOUT if timeout is None else timeout)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:  # the group ended between the timeout and the kill
            pass
        p.communicate()
        return None, ""
    return p.returncode, (err or out)


def pip_spans(entries: list[dict]) -> list[dict]:
    """the windows as PiP spans for assemble.py: the corner circle with the speaker is drawn over every window"""
    return [{"at": e["at"], "dur": e["dur"], "pip": True, "srcwin": e["id"]} for e in entries]


def record(edl_path: str) -> int:
    import themes  # the work dir's theme.json, as build_edl / assemble read it
    edl = json.loads(Path(edl_path).read_text())
    theme = themes.load(Path(edl_path).resolve().parent)
    entries = edl.get("srcwin") or []
    geom = layout(edl.get("w", 2560), edl.get("h", 1440), edl.get("pip_size", 600))
    bad = 0
    for e in entries:
        if clip_ok(e, geom, theme):
            print(f"source_window: {e['id']} kept ({e['file']})"); continue
        Path(e["file"]).parent.mkdir(parents=True, exist_ok=True)
        try:
            j = job(e, geom, theme); job_key(j)
        except own_screen.KeyError_ as err:  # the take cannot be keyed: this window fails by name, the others are still recorded
            print(f"FAILED source_window {e['id']} (own tool): {err}", file=sys.stderr); bad += 1; continue
        jf = Path(e["file"]).with_suffix(".job.json")
        jf.write_text(json.dumps({**j, "key": job_key(j)}, ensure_ascii=False, indent=1))
        what = e.get("url") or "demo"
        rc, text = run_recorder(jf)  # a demo job: the recorder draws the window layer only
        if rc == 0 and "demo" in e and (why := own_screen.record(e, j["view"], job_key(j))):
            print(f"FAILED source_window {e['id']} (own tool): {why}", file=sys.stderr); bad += 1; continue
        if rc is None:
            print(f"FAILED source_window {e['id']}: recording took over {REC_TIMEOUT} s ({what})", file=sys.stderr); bad += 1; continue
        for line in text.splitlines():  # what the recorder could not do on the page, named
            if line.startswith(("nomark", "missing", "warn", "info collapsed")):
                print(f"source_window {e['id']}: {line}", file=sys.stderr)
        if rc or not clip_ok(e, geom, theme):
            try:
                lost = not_marked(json.loads(Path(e["file"]).with_suffix(".json").read_text()))
            except (OSError, ValueError):
                lost = []
            try:
                view = view_problems(json.loads(Path(e["file"]).with_suffix(".json").read_text()))
            except (OSError, ValueError):
                view = []
            why = f"fact not found on the page: {', '.join(lost)} (fix the mark text in the plan)" if lost and not rc \
                else "; ".join(view) if view and not rc else f"exit {rc}: {text.strip()[-400:]}"
            print(f"FAILED source_window {e['id']} ({what}): {why}", file=sys.stderr)
            bad += 1; continue
        print(f"source_window: {e['id']} recorded ({e['dur']:.1f} s, {len(e['marks'])} marks)")
    return 1 if bad else 0


def check(plan_path: str) -> int:
    items = json.loads(Path(plan_path).read_text()).get("source_windows", [])
    if not isinstance(items, list):
        print("source_windows: not a list", file=sys.stderr); return 1
    probs = [p for p in (check_item(i) for i in items) if p]
    ids = [i.get("id") for i in items if isinstance(i, dict)]
    probs += [f"id {x!r} twice" for x in sorted({x for x in ids if ids.count(x) > 1}, key=str)]
    for p in probs:
        print(f"source_windows: {p}", file=sys.stderr)
    print(f"source_windows: {len(items)} entries, {len(probs)} problems")
    return 1 if probs else 0


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("record", "check"):
        sys.exit((__doc__ or "").split("CLI:")[-1])
    sys.exit(record(sys.argv[2]) if sys.argv[1] == "record" else check(sys.argv[2]))
