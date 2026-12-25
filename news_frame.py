"""news_frame.py: the bar of a news short, along the top of the whole film (plan key "news_frame").

For the first seconds it stands still with the name of the series and the date; then a block with the topic stays at the left and a
line of text runs beside it like a ticker: the source of the card on screen, or of what is said to the face, with short facts in
between. It lies under the buttons of the Shorts app, over cards and face alike (Kamil 2026-12-24, on stills: one bar at the top, as
in the long, not one glued across the middle).

"news_frame": {"name": "News of the week", "date": "DD.MM.YYYY", "label": "ENERGY", "sources": ["Daily Paper, 21.12.2026", ...],
 "card_source": {"<card id>": <index into sources>}, "face_source": <index>, "facts": ["price per kWh: 0.80", ...],
 "source_word": "Source", "top_y": 160, "speed": 120, "intro_s": 3.0}

items() and windows() are pure; render() runs gfx/news_frame.mjs once per content, in a folder named by its hash."""
import hashlib
import json
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).parent
TOP_Y, BAR_H, SPEED, INTRO_S = 160, 76, 120, 3.0  # BAR_H = gfx/news_frame.mjs BAR_H; TOP_Y: under the buttons of the Shorts app
NEWS_SAFE_Y, NEWS_SAFE_H = 250, 690  # = gfx/scene_lib.mjs NEWS_SAFE: a news page starts under the bar (top_y <= NEWS_SAFE_Y - BAR_H)
LATE_WARN_S = 1.5  # a source that comes in this much later than its card is named in the build log
FACE_GAP_S = 2.0  # the face for this long between two cards: the ticker names the source of what is said
PICTURES = ("bg.png", "intro.png", "label.png", "strip.png")
SOURCE_WORD = "Źródło"  # before every source; "source_word" in the plan for another language


def problems(nf: dict, card_ids: list[str]) -> list[str]:
    bad = [f'news_frame "{k}" = {why}' for k, why in (("name", "the name of the series"), ("label", "the topic, in the block at the left"), ("source_word", "the word before a source"))
           if not (isinstance(nf.get(k, SOURCE_WORD if k == "source_word" else None), str) and nf.get(k, SOURCE_WORD).strip())]
    if not re.fullmatch(r"\d{2}\.\d{2}\.\d{4}", str(nf.get("date", ""))):
        bad.append('news_frame "date" = DD.MM.YYYY')
    src = nf.get("sources")
    if not (isinstance(src, list) and src and all(isinstance(s, str) and s.strip() and len(s) <= 60 for s in src)):
        return [*bad, 'news_frame "sources" = 1+ source lines (outlet, date), each <= 60 characters']
    ok = lambda i: isinstance(i, int) and not isinstance(i, bool) and 0 <= i < len(src)
    cs = nf.get("card_source", {})
    if not isinstance(cs, dict) or not all(ok(i) for i in cs.values()):
        bad.append('news_frame "card_source" = {"<card id>": index into "sources"}')
    else:
        bad += [f'news_frame "card_source": no card {k!r}' for k in cs if k not in card_ids]
        bad += [f'news_frame: card {c!r} has no source (every news card names where its claim comes from)' for c in card_ids if c not in cs]
    if not ok(nf.get("face_source")):
        bad.append('news_frame "face_source" = index into "sources" (the ticker on the face beats)')
    facts = nf.get("facts", [])
    if not (isinstance(facts, list) and all(isinstance(s, str) and s.strip() and len(s) <= 60 for s in facts)):
        bad.append('news_frame "facts" = short lines (<= 60 characters) between the sources')
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
    for k, lo, hi in (("top_y", 100, NEWS_SAFE_Y - BAR_H), ("speed", 40, 300), ("intro_s", 0, 6)):
        if k in nf and not (num(nf[k]) and lo <= nf[k] <= hi):  # present = a number in range (null is not "unset")
            v = nf[k]
            bad.append(f'news_frame "{k}" = {lo}..{hi}, not {v!r}')
    return bad


def items(ovs: list[dict], nf: dict, end_ids: frozenset[str] | set[str] = frozenset()) -> list[dict]:
    """-> [{"t", "text"}]: the source of each card at its start, the face source on a face beat of FACE_GAP_S or more; the
    same source twice in a row is said once. end_ids = the ids whose spec is "type": "end" (they carry no source)"""
    cards = sorted((o for o in ovs if o["id"] not in end_ids), key=lambda o: o["at"])
    src, out, t = nf["sources"], [], 0.0
    for o in cards:
        if o["at"] - t >= FACE_GAP_S:
            out.append((round(t, 3), nf["face_source"]))
        out.append((round(o["at"], 3), nf["card_source"][o["id"]]))
        t = max(t, o["at"] + o["dur"])
    if not cards:
        out.append((0.0, nf["face_source"]))
    keep = [x for i, x in enumerate(out) if i == 0 or x[1] != out[i - 1][1]]
    intro = nf.get("intro_s", INTRO_S)
    return [{"t": max(a, intro), "text": f"{nf.get('source_word', SOURCE_WORD)}: {src[i]}"} for a, i in keep]


def windows(nf: dict, end: float, label_w: int) -> list[dict]:
    """-> the EDL frames, bottom to top: the bar's ground for the whole film, the intro over it for intro_s, then the running
    strip (assemble moves it: x = x0 - speed * (t - t0)) and the label block over the strip's left end"""
    y, intro, end = nf.get("top_y", TOP_Y), nf.get("intro_s", INTRO_S), round(end, 3)
    out = [{"png": "bg", "y": y, "t0": 0.0, "t1": end}]
    if intro > 0:
        out.append({"png": "intro", "y": y, "t0": 0.0, "t1": intro})
    if end > intro:
        out += [{"png": "strip", "y": y, "t0": intro, "t1": end, "scroll": {"x0": label_w, "t0": intro, "speed": nf.get("speed", SPEED)}},
                {"png": "label", "y": y, "t0": intro, "t1": end}]
    return out


def _name(raw: str) -> str:
    """the folder of one content; a change of the drawing renders the pictures again"""
    return hashlib.sha256(raw.encode() + (HERE / "gfx" / "news_frame.mjs").read_bytes()).hexdigest()[:12]


def drawn_here(png: Path, work: Path) -> bool:
    """True for a picture render() made of the words of this film's plan: work/news_frame/<hash of its frame.json>/<name>.png"""
    d = png.resolve().parent
    raw = d / "frame.json"
    return png.name in PICTURES and d.parent == (work / "news_frame").resolve() and raw.is_file() and d.name == _name(raw.read_text())


def render(nf: dict, its: list[dict], end: float, work: Path) -> tuple[Path, dict]:
    spec = {"name": nf["name"], "date": nf["date"], "label": nf["label"], "speed": nf.get("speed", SPEED),
            "intro_s": nf.get("intro_s", INTRO_S), "items": its, "facts": nf.get("facts", []), "end": round(end, 3)}
    raw = json.dumps(spec, ensure_ascii=False, sort_keys=True)
    d = work / "news_frame" / _name(raw)
    if not all((d / f).exists() for f in (*PICTURES, "layout.json")):
        d.mkdir(parents=True, exist_ok=True)
        (d / "frame.json").write_text(raw)
        subprocess.run(["node", str(HERE / "gfx" / "news_frame.mjs"), str(d / "frame.json"), str(d)], check=True, timeout=300)
    return d, json.loads((d / "layout.json").read_text())


def frames(ovs: list[dict], nf: dict, end: float, work: Path, end_ids: frozenset[str] | set[str] = frozenset()) -> list[dict]:
    d, lay = render(nf, items(ovs, nf, end_ids), end, work)
    for x in late(lay, nf):  # queued behind long lines: named, not late without a word
        print(f"news_frame: the ticker names {x['text']!r} {x['late_s']:.1f} s after its card (shorter source lines or fewer cards)")
    return [{**w, "png": str(d / f"{w['png']}.png")} for w in windows(nf, end, lay["label_w"])]


def late(lay: dict, nf: dict) -> list[dict]:
    """the sources the strip brings in more than LATE_WARN_S after their time (enter = right edge at t, gfx/news_frame.mjs)"""
    speed, intro, x0 = nf.get("speed", SPEED), nf.get("intro_s", INTRO_S), lay["label_w"]
    out = []
    for x in lay["items"]:
        if x.get("kind") == "source" and x.get("t") is not None:
            lag = (x["p"] - (lay["enter_x"] - x0 + speed * (x["t"] - intro))) / speed
            if lag > LATE_WARN_S:
                out.append({"text": x["text"], "late_s": round(lag, 2)})
    return out


def frames_ok(frames) -> bool:
    """edl_guard: every frame a local .png that exists, y and times numbers, t0 < t1, a scroll with numbers and speed > 0"""
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
    scroll_ok = lambda s: s is None or (isinstance(s, dict) and all(num(s.get(k)) for k in ("x0", "t0", "speed")) and s["speed"] > 0)
    return isinstance(frames, list) and all(
        isinstance(f, dict) and isinstance(f.get("png"), str) and f["png"].endswith(".png") and ":" not in f["png"]
        and Path(f["png"]).is_file() and num(f.get("y")) and 0 <= f["y"] < 1920 and num(f.get("t0")) and num(f.get("t1")) and f["t0"] < f["t1"]
        and scroll_ok(f.get("scroll"))
        for f in frames)
