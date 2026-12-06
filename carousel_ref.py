#!/usr/bin/env python3
"""carousel_ref: the same measurements for a ref carousel / post image and for ours, so ours is compared with the refs metric
by metric (Kamil 2026-12-05 "porównuj nasze z przykładem", roadmap step 3; the shorts have style_diff, posts get this).

    python3 carousel_ref.py measure <ref dir>...            ref dirs of gfx/li_ref.mjs: writes metrics.json next to post.json
    python3 carousel_ref.py bands <refs root> [--out style/carousel_bands.json]   ref metrics -> the bands file (data, evidence)
    python3 carousel_ref.py diff <our carousel dir> [--bands style/carousel_bands.json]   ours vs the bands, rc 1 below a band
    python3 carousel_ref.py mode <item dir>... [--apply]   calibration / maintenance from the items' ref_diff.json (in order)

What is measured (one function for both sides, metrics()):
  per slide   words (the drawn words: slide_NN.txt for ours, the LinkedIn transcript for a ref, OCR when neither),
              text_area (share of the slide covered by OCR word boxes), art_area (share of the slide's grid cells holding pixels
              that are neither the background colour nor inside a word box: the drawing, the diagram, the screenshot), bg_light (background
              luminance > 0.5)
  per item    slides, hook_words (slide 1), words_med / words_max (content slides = all but the first and the last),
              art_med (median art_area of the content slides), art_slides (share of content slides with art_area >= ART_MIN),
              cta_last (the last slide asks for one action), caption_words, line1_chars, caption_repeat (share of the
              slides' words that the caption repeats)
The bands file keeps, per metric, the refs' p25 / median / p75, the direction that counts ("min": ours must reach p25,
"max": ours must stay under p75, "range": inside p25-p75) and the ids of the refs it came from. Thresholds are data, not code."""
from __future__ import annotations

import json
import os
import re
import shutil
import statistics
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BANDS = ROOT / "style" / "carousel_bands.json"
BANDS_ENV = "VP_CAROUSEL_BANDS"  # another bands file (tests point it at a missing file: their stub slides are not compared)
ART_MIN = 0.08  # [PROP] a slide "has a picture" when 8 % of it is drawn content outside the words (calibrated on the refs, bands file)
GRID = 27       # art cells across a slide (40 px on a 1080 px slide)
CELL_MIN = 0.02  # a cell is drawn when 2 % of its pixels are drawing (a 6 px line through a 40 px cell is ~15 %)
QUANT = 24      # colour quantisation step for the background colour (jpeg noise and soft gradients fall into one bin)
CTA = re.compile(r"\b(repost|follow|save|share|comment|subscribe|zapisz|obserwuj|udost[eę]pnij|skomentuj|napisz|wy[sś]lij)\b", re.IGNORECASE)
WORD = re.compile(r"[\w%+/-]+")
SLIDE = re.compile(r"^slide_(\d\d)\.(png|jpg)$")
DIRS = {"slides": "range", "hook_words": "max", "words_med": "range", "words_max": "max", "art_med": "min",
        "art_slides": "min", "cta_last": "min", "caption_words": "max", "line1_chars": "max", "caption_repeat": "max"}
# caption_words = "max": the refs run long (median ~270 words), Kamil's own rule is 60-130 words (post_check, 2026-11-07):
# longer than the refs is a gap, shorter is his rule's business


def count_words(text: str) -> int:
    return len([w for w in WORD.findall(text or "") if any(c.isalnum() for c in w)])


def _pixels(img: Path):
    import numpy as np
    from PIL import Image
    with Image.open(img) as im:
        return np.asarray(im.convert("RGB"), dtype=np.uint8)


def ocr_boxes(img: Path) -> list[tuple[int, int, int, int, str]]:
    """word boxes (x, y, w, h, text) from tesseract, sparse mode (psm 11) so words around a drawing are found too. The
    picture goes to tesseract as a PNG of its first frame: LinkedIn serves some post images as (animated) GIF under .jpg"""
    import tempfile

    from PIL import Image
    if not shutil.which("tesseract"): raise RuntimeError("no tesseract: sudo apt install tesseract-ocr tesseract-ocr-pol")
    with tempfile.TemporaryDirectory() as tmp, Image.open(img) as im:
        png = Path(tmp) / "frame.png"
        im.convert("RGB").save(png)
        side = max(im.size)  # the long side: a wide post image is low, its headline still tall
        r = subprocess.run(["tesseract", str(png), "-", "-l", "pol+eng", "--psm", "11", "tsv"], capture_output=True, text=True, check=True, timeout=120)
    return parse_boxes(r.stdout, side)


def parse_boxes(tsv: str, side: int) -> list[tuple[int, int, int, int, str]]:
    """tesseract tsv -> word boxes; a "word" taller than WORD_MAX_H of the long side is a drawing it misread (a loop arrow
    read as "LL", 2026-12-06), not text: kept, it would mask the whole drawing out of art_area"""
    out = []
    for row in tsv.splitlines()[1:]:
        f = row.split("\t")
        if len(f) < 12 or not f[11].strip() or float(f[10]) < 40: continue
        if int(f[9]) > WORD_MAX_H * side: continue
        out.append((int(f[6]), int(f[7]), int(f[8]), int(f[9]), f[11]))
    return out


def cell_cover(art) -> float:
    """share of a GRID x GRID*1.25 grid whose cells hold drawn pixels (>= CELL_MIN of the cell): a line drawing on white fill
    covers its whole outline, not only its ink (the fill is the background colour), so a drawing and a screenshot of the
    same size measure the same"""
    import numpy as np
    h, w = art.shape
    gx, gy = GRID, round(GRID * h / w)
    ys, xs = np.linspace(0, h, gy + 1).astype(int), np.linspace(0, w, gx + 1).astype(int)
    cells = [art[ys[j]:ys[j + 1], xs[i]:xs[i + 1]].mean() for j in range(gy) for i in range(gx)]
    return float(np.mean(np.array(cells) >= CELL_MIN))


def slide_metrics(img: Path, text: str | None) -> dict:
    """one slide image: words, text_area, art_area, bg_light (see the module doc)"""
    import numpy as np
    px = _pixels(img)
    h, w, _ = px.shape
    boxes = ocr_boxes(img)
    mask = np.zeros((h, w), dtype=bool)
    for x, y, bw, bh, _t in boxes:  # a word box grown by a quarter of its height: anti-aliased edges are text too
        g = max(2, bh // 4)
        mask[max(0, y - g):y + bh + g, max(0, x - g):x + bw + g] = True
    q = (px // QUANT).reshape(-1, 3)
    keys = q[:, 0].astype(np.int32) * 4096 + q[:, 1].astype(np.int32) * 64 + q[:, 2].astype(np.int32)
    vals, cnt = np.unique(keys, return_counts=True)
    bg = vals[cnt.argmax()]
    near = np.abs(q.astype(np.int32) - np.array([bg // 4096, (bg // 64) % 64, bg % 64])).max(axis=1) <= 1  # bg and its neighbour bins
    art = cell_cover((~near.reshape(h, w)) & ~mask)
    rgb = (np.array([bg // 4096, (bg // 64) % 64, bg % 64]) * QUANT + QUANT / 2) / 255
    read = text if text is not None else " ".join(b[4] for b in boxes)  # the drawn words: given, or what OCR reads
    return {"file": img.name, "text": read, "words": count_words(read),
            "text_area": round(float(mask.mean()), 4), "art_area": round(art, 4),
            "bg_light": bool(float(rgb @ np.array([0.2126, 0.7152, 0.0722])) > 0.5)}


def metrics(slides: list[dict], caption: str | None) -> dict:
    """per carousel (or one image post: a single slide) from slide_metrics() rows and the post text"""
    content = slides[1:-1] if len(slides) > 2 else slides
    words = [s["words"] for s in content]
    art = [s["art_area"] for s in content]
    texts = " ".join(s.get("text") or "" for s in slides).lower()
    cap = caption or ""
    lines = [ln.strip() for ln in cap.splitlines() if ln.strip()]
    sw = {w for w in WORD.findall(texts) if len(w) > 3}
    cw = {w for w in WORD.findall(cap.lower()) if len(w) > 3}
    return {"slides": len(slides), "hook_words": slides[0]["words"] if slides else 0,
            "words_med": statistics.median(words) if words else 0, "words_max": max(words, default=0),
            "art_med": round(statistics.median(art), 4) if art else 0.0,
            "art_slides": round(sum(a >= ART_MIN for a in art) / len(art), 3) if art else 0.0,
            "cta_last": 1 if slides and CTA.search(slides[-1].get("text") or "") else 0,
            "caption_words": count_words(cap), "line1_chars": len(lines[0]) if lines else 0,
            "caption_repeat": round(len(sw & cw) / len(sw), 3) if sw else 0.0}


def measure_ref(d: Path) -> dict:
    """a gfx/li_ref.mjs folder: slides from the document transcript, or the single image of an image post"""
    p = json.loads((d / "post.json").read_text(encoding="utf-8"))
    files = [(d / s["file"], s.get("text")) for s in p.get("slides", [])] or [(d / f, None) for f in p.get("images", [])[:1]]
    rows = []
    for f, t in files:
        if not f.exists(): raise ValueError(f"{d.name}: {f.name} listed in post.json is missing (capture again)")
        rows.append(slide_metrics(f, t))  # its "text" = OCR when the post has no transcript: caption_repeat compares like with like
    out = {"id": p.get("id"), "url": p.get("url"), "author": p.get("author"), "date": p.get("date"), "media": p.get("media"),
           "followers": p.get("followers"), "reactions": p.get("reactions"), "comments": p.get("comments"),
           "per_slide": [{k: v for k, v in r.items() if k != "text"} for r in rows], **metrics(rows, p.get("text"))}
    (d / "metrics.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def measure_ours(d: Path) -> dict:
    """our carousel folder (ig_check layout: slide_NN.png + slide_NN.txt + caption.json) or a post folder (grafika.png)"""
    sl = sorted((p for p in d.iterdir() if SLIDE.match(p.name)), key=lambda p: p.name)
    if not sl and (d / "grafika.png").exists(): sl = [d / "grafika.png"]
    rows = []
    for f in sl:
        t = f.with_suffix(".txt").read_text(encoding="utf-8") if f.with_suffix(".txt").exists() else None
        rows.append(slide_metrics(f, t))
    cap = None
    for name, key in (("caption.json", "text"), ("linkedin.json", "text")):
        if (d / name).exists():
            cap = json.loads((d / name).read_text(encoding="utf-8")).get(key)
            break
    return {"per_slide": [{k: v for k, v in r.items() if k != "text"} for r in rows], **metrics(rows, cap)}


def quantile(xs: list[float], q: float) -> float:
    xs = sorted(xs)
    if not xs: return 0.0
    k = (len(xs) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(xs) - 1)
    return round(xs[lo] + (xs[hi] - xs[lo]) * (k - lo), 4)


def bands(rows: list[dict], kind: str) -> dict:
    """the refs of one kind ("document" carousels or "image" posts) -> {metric: {p25, med, p75, dir, n}}"""
    out = {}
    for k, d in DIRS.items():
        if kind == "image" and k in ("slides", "hook_words", "cta_last", "art_slides"): continue  # one picture: no slide order
        xs = [float(r[k]) for r in rows if r.get(k) is not None]
        if not xs: continue
        if kind == "image" and k in ("words_med", "words_max"): d = "max"  # an infographic packs words; fewer words is no gap
        out[k] = {"p25": quantile(xs, .25), "med": quantile(xs, .5), "p75": quantile(xs, .75), "dir": d, "n": len(xs)}
    return out


BANDS_MIN_N = 5     # [PROP] refs of one kind before its band gates anything (a band of 1 ref is that ref's numbers, review 2026-12-06)
BANDS_MIN_AUTHORS = 4  # [PROP] different authors behind a band before it gates: fewer = one creator's style copied (orchestrator 2026-12-06)
EXIT_N = 3          # items in a row at the refs' level before calibration -> maintenance (Kamil 2026-12-05)
WORD_MAX_H = 0.12  # [PROP] an OCR word box taller than this share of the picture is a misread drawing (hook text ~0.07)
REACH_MIN = 300     # [PROP] a ref has at least this many reactions (task 2026-12-06: proof of reach, numbers or no ref)
ABOVE_TYPICAL = 1.2  # [PROP] and beats the median of the author's other captured posts by more than 20 %
TYPICAL_MIN = 2     # [PROP] other posts of the author needed to know their typical post (review 2026-12-06 round 2)


def qualifying(posts: list[dict], pool: list[dict] | None = None) -> tuple[list[dict], list[dict]]:
    """the refs with proof of reach: (kept, dropped with "why"). One post per id; followers and reactions known;
    reactions >= REACH_MIN and > ABOVE_TYPICAL x the median of the author's OTHER posts (an author's typical post is
    not a ref); fewer than TYPICAL_MIN other posts = the typical post is unknown, so no proof it went above it.
    pool = every captured post (video and text ones too, review r3): the typical post is the author's, not only the
    measurable ones; default = posts"""
    seen, uniq, dropped = set(), [], []
    for p in posts:
        if not p.get("id"): dropped.append({**p, "typical": 0, "why": "no id: the ref cannot be traced"}); continue
        if p["id"] in seen: continue
        seen.add(p["id"]); uniq.append(p)
    by_author: dict[str, dict] = {}
    for p in (posts if pool is None else pool):
        if p.get("id") and p.get("reactions") is not None and p.get("author"): by_author.setdefault(p["author"], {})[p["id"]] = p["reactions"]
    kept = []
    for p in uniq:
        r, f = p.get("reactions"), p.get("followers")
        if not p.get("author"): dropped.append({**p, "typical": 0, "why": "no author: the typical post is unknown"}); continue
        others = [x for i, x in by_author.get(p["author"], {}).items() if i != p["id"]]
        typical = statistics.median(others) if others else 0
        why = ("no follower count" if f is None else "no reaction count" if r is None else
               f"{r} reactions < {REACH_MIN}" if r < REACH_MIN else
               f"{len(others)} other posts of the author captured, the typical post needs {TYPICAL_MIN}" if len(others) < TYPICAL_MIN else
               f"{r} reactions <= {ABOVE_TYPICAL} x author median {typical:g}" if r <= ABOVE_TYPICAL * typical else "")
        (dropped if why else kept).append({**p, "typical": typical, "why": why} if why else {**p, "typical": typical})
    return kept, dropped


def build_bands(root: Path) -> dict:
    """<refs root>/<id>/metrics.json (measure first) -> the bands file content, with the evidence ids per kind"""
    rows = [json.loads(f.read_text(encoding="utf-8")) for f in sorted(root.glob("*/metrics.json"))]
    pool = [json.loads(f.read_text(encoding="utf-8")) for f in sorted(root.glob("*/post.json"))]
    kept, dropped = qualifying(rows, pool + rows)
    out = {"mode": "calibration", "captured": len(pool), "measured": len(rows), "exit": "maintenance after 3 items in a row at the refs' level (Kamil 2026-12-05)",
           "source": str(root).replace(str(Path.home()), "~"), "rule": f"reactions >= {REACH_MIN} and > {ABOVE_TYPICAL} x the median of >= {TYPICAL_MIN} other posts of the author", "bands": {}, "evidence": {},
           "dropped": [{"id": p.get("id"), "why": p["why"]} for p in dropped]}
    for kind in ("document", "image"):
        ks = [r for r in kept if r.get("media") == kind and r.get("per_slide")]
        if not ks: continue
        out["bands"][kind] = bands(ks, kind)
        out.setdefault("authors", {})[kind] = len({r.get("author") for r in ks})  # a count only: names stay in the ref folder
        # ids + numbers only: names and links stay in the ref folder (README.md there), the repo is public
        out["evidence"][kind] = [{k: r.get(k) for k in ("id", "date", "followers", "reactions", "comments", "typical")} for r in ks]
    return out


def diff(ours: dict, band: dict) -> list[str]:
    """the metrics where ours falls outside the refs' band in the direction that counts (empty = at the refs' level)"""
    out = []
    for k, b in band.items():
        if k not in ours: continue
        v, d = float(ours[k]), b["dir"]
        if d in ("min", "range") and v < b["p25"]: out.append(f"{k} {v:g} below the refs (p25 {b['p25']:g}, median {b['med']:g}, n={b['n']})")
        if d in ("max", "range") and v > b["p75"]: out.append(f"{k} {v:g} above the refs (p75 {b['p75']:g}, median {b['med']:g}, n={b['n']})")
    return out


def load_bands(path: Path = BANDS) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("bands"), dict) or not data["bands"]: raise ValueError(f"{path}: no \"bands\" table")
    if data.get("mode", "calibration") not in ("calibration", "maintenance"): raise ValueError(f"{path}: \"mode\" = calibration or maintenance")
    return data


def repeated_art(d: Path) -> list[str]:
    """Kamil 2026-12-05 "create, do not replay": two slides of one item with the same drawing = a problem"""
    import hashlib
    seen: dict[str, str] = {}
    out = []
    for f in sorted(d.glob("*.svg")):
        h = hashlib.sha256(f.read_bytes()).hexdigest()
        if h in seen: out.append(f"{f.name} is the same drawing as {seen[h]}: draw each idea fresh")
        seen.setdefault(h, f.name)
    return out


def gate(d: Path, bands_file: Path | None = None) -> tuple[list[str], list[str]]:
    """the ref gate of one carousel or post folder: (problems, warnings). Mode "calibration" (bands file) = a metric under
    the refs is a problem; "maintenance" = a warning (Kamil 2026-12-05: the gate blocks until N items in a row reach the
    refs, then it only watches; a drop sends the format back, `mode` command). Fail closed while calibrating: a broken
    bands file or slides that cannot be measured are a problem; only a missing bands file (a repo or a test without refs)
    and a kind with fewer than BANDS_MIN_N refs or BANDS_MIN_AUTHORS authors stay a warning. Writes <d>/ref_diff.json (the `mode` command reads it).
    One result per folder state: problems() and warnings() of a check call this twice."""
    bf = bands_file or Path(os.environ.get(BANDS_ENV) or BANDS)
    stamp = (str(d.resolve()), str(bf), *(f.stat().st_mtime_ns for f in sorted(d.glob("*")) if f.name != "ref_diff.json"),
             bf.stat().st_mtime_ns if bf.exists() else 0)
    if stamp not in _GATE: _GATE[stamp] = _gate(d, bf)
    return _GATE[stamp]


_GATE: dict[tuple, tuple[list[str], list[str]]] = {}


def _gate(d: Path, bf: Path) -> tuple[list[str], list[str]]:
    (d / "ref_diff.json").unlink(missing_ok=True)  # an old result must not count in `mode` when this run does not compare
    out = repeated_art(d)
    if not bf.exists(): return out, [f"no ref bands file {bf.name}: the item is not compared with the refs"]
    try: data = load_bands(bf)
    except (OSError, ValueError) as e: return [*out, f"the ref bands cannot be read ({e})"], []
    calibrating = data.get("mode", "calibration") == "calibration"
    try: ours = measure_ours(d)
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
        msg = f"the slides cannot be measured against the refs ({type(e).__name__}: {str(e)[:120]})"
        return ([*out, msg], []) if calibrating else (out, [msg])
    if not ours["per_slide"]: return out, ["no slide or grafika.png to compare with the refs"]
    kind = "document" if ours["slides"] > 1 else "image"
    band = data["bands"].get(kind)
    n = len(data.get("evidence", {}).get(kind, []))
    if not band or n < BANDS_MIN_N: return out, [f"{n} {kind} refs in {bf.name}, a band needs {BANDS_MIN_N}: not compared"]
    if not isinstance(data.get("authors"), dict):  # an old or hand-made bands file: no author count is not "few authors"
        msg = f'{bf.name} has no "authors" count: rebuild it (python3 carousel_ref.py bands <refs root>)'
        return ([*out, msg], []) if calibrating else (out, [msg])
    a = data["authors"].get(kind, 0)
    if a < BANDS_MIN_AUTHORS: return out, [f"{kind} refs in {bf.name} come from {a} author(s), a band needs {BANDS_MIN_AUTHORS}: not compared"]
    gaps = [f"ref gap: {g}" for g in diff(ours, band)]
    (d / "ref_diff.json").write_text(json.dumps({"kind": kind, "mode": data.get("mode"), "ours": ours, "gaps": gaps}, ensure_ascii=False, indent=1), encoding="utf-8")
    return (out + gaps, []) if calibrating else (out, gaps)


def mode_status(items: list[Path], bands_file: Path | None = None) -> tuple[str, str]:
    """(mode the bands file should be in, why) from the ref_diff.json of the items in publishing order (Kamil 2026-12-05:
    calibration until EXIT_N items IN A ROW are at the refs' level, then maintenance; one item below in maintenance sends
    it back). An item never gated (no ref_diff.json) breaks the row."""
    data = load_bands(bands_file or BANDS)
    res = []
    for d in items:
        f = d / "ref_diff.json"
        res.append((d.name, json.loads(f.read_text(encoding="utf-8"))["gaps"] if f.exists() else None))
    if data.get("mode", "calibration") == "maintenance":
        bad = [n for n, g in res if g]
        return ("calibration", f"{bad[0]} fell below the refs") if bad else ("maintenance", "no item below the refs")
    row = 0
    for _n, g in res: row = row + 1 if g == [] else 0
    return ("maintenance", f"the last {row} items in a row at the refs' level") if row >= EXIT_N else \
        ("calibration", f"{row} of {EXIT_N} items in a row at the refs' level")


def main(argv: list[str]) -> int:
    if not argv: print(__doc__); return 2
    cmd, rest = argv[0], argv[1:]
    if cmd == "measure":
        rc = 0
        for d in map(Path, rest):
            try: m = measure_ref(d)
            except (OSError, ValueError) as e: print(f"{d.name}: NOT MEASURED ({e})", file=sys.stderr); rc = 1; continue
            print(f"{d.name}: slides={m['slides']} hook={m['hook_words']} words_med={m['words_med']} art_med={m['art_med']} art_slides={m['art_slides']} cta={m['cta_last']}")
        return rc
    if cmd == "bands":
        out = Path(rest[rest.index("--out") + 1]) if "--out" in rest else BANDS
        data = build_bands(Path(rest[0]))
        if out.exists():  # a rebuild keeps the mode reached with `mode --apply` and its log (review r3)
            try: old = json.loads(out.read_text(encoding="utf-8"))
            except ValueError: old = {}
            if isinstance(old, dict):
                data["mode"] = old.get("mode", data["mode"])
                if old.get("mode_log"): data["mode_log"] = old["mode_log"]
        out.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        for kind, b in data["bands"].items():
            print(f"{kind}: n={len(data['evidence'][kind])} " + " ".join(f"{k}={v['p25']:g}/{v['med']:g}/{v['p75']:g}" for k, v in b.items()))
        print(f"dropped {len(data['dropped'])} (no proof of reach or a typical post) -> {out}")
        return 0
    if cmd == "mode":
        bf = Path(rest[rest.index("--bands") + 1]) if "--bands" in rest else BANDS
        items = [Path(a) for a in rest if a not in ("--bands", "--apply", str(bf))]
        want, why = mode_status(items, bf)
        data = load_bands(bf)
        print(f"mode {data.get('mode')} -> {want}: {why}")
        if "--apply" in rest and want != data.get("mode"):
            import datetime
            data["mode"] = want
            data.setdefault("mode_log", []).append({"at": datetime.datetime.now(datetime.UTC).date().isoformat(), "mode": want, "why": why, "items": [d.name for d in items]})
            bf.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        return 0
    if cmd == "diff":
        bf = Path(rest[rest.index("--bands") + 1]) if "--bands" in rest else BANDS
        d = Path(rest[0])
        problems, warnings = gate(d, bf)  # the same path as ig_check / post_check: min refs, fail closed, ref_diff.json
        for g in problems: print(f"{d.name}: {g}")
        for g in warnings: print(f"{d.name}: WARN {g}")
        if not problems and not warnings: print(f"{d.name}: at the refs' level")
        return 1 if problems else 0
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
