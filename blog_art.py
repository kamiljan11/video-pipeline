"""blog_art.py: the blog article's pictures re-used from the film's posts and carousels, in a blog format, plus fresh
drawings where no post graphic fits (Kamil 2026-12-06: "do niego mozesz sobie dopasowac te tresci obrazkowe ktore ci
produkuja posty i karuzele tylko w formacie bardziej blogowym dzieki czemu nie trzeba wymyslac bedzie od zera wszystkiego
a bedzie mozna reusowac (to tez wazny update w systemie)"; ADR-0043).

What is re-used is the DRAWING, not the slide: a carousel slide / post graphic names its own drawing in its spec
("art": "s03.svg" in carousel.json, "art": "art.svg" in grafika.json, gfx/carousel_gfx.mjs + gfx/post_gfx.mjs contract), so
the slide's words (which the article says in its own text) never get burnt into the blog picture. One to three drawings
are laid out side by side on the theme's paper in a landscape frame (W x H), rasterised by Inkscape.

The article folder holds art_plan.json:
  {"theme": "kamiljan",
   "pictures": [{"out": "mapa.png", "from": ["<social>/karuzele/k1/carousel.json#1"], "alt": {"pl": "...", "en": "..."}},
                {"out": "dwa.png", "from": ["<...>/carousel.json#7", "<...>/posty/p2/grafika.json"]},
                {"out": "nowy.png", "fresh": "nowy.svg", "why": "no post graphic shows the X, drawn for this section"}]}
"#N" = slide N (1-based) of a carousel; a grafika.json has one drawing. "~" is expanded. A missing "alt" takes the
carousel's own alt text of that slide (caption.json "alt"), the English alt must then come from the plan.

    python3 blog_art.py build <article folder>   draw every picture, write art_manifest.json (origin, source sha256, alt)
    python3 blog_art.py check <article folder>   rc 1: a picture of article.json without a reuse/fresh record, a stale
                                                 source, a fresh drawing without a reason, a missing alt, a portrait picture
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
W, H = 1600, 900          # the site's pictures are landscape (posts.ts MONITOR 1600 x 970); 16:9 like the film
MARGIN, GAP = 70, 60      # px around and between the drawings
MAX_FROM = 3              # more drawings in one frame read as icons
MIN_WHY = 20              # chars: a fresh drawing says why no post graphic fits
MIN_ALT = 21              # article_check / posts.test.ts: alt > 20
INKSCAPE_S = 120
MANIFEST = "art_manifest.json"
PLAN = "art_plan.json"

# the same rules as gfx/art_lib.mjs artProblems (posts branch, ADR-0042): a drawing, nothing that loads or runs
ART_TAGS = {"svg", "g", "path", "circle", "ellipse", "rect", "line", "polyline", "polygon", "text", "tspan", "defs",
            "lineargradient", "radialgradient", "stop", "clippath", "title", "desc"}
ART_MAX = 400_000


def art_problems(svg: str) -> list[str]:
    """the problems of one drawing (empty = fine to inline); mirrors gfx/art_lib.mjs artProblems"""
    if not re.match(r"^\s*<svg[\s>]", svg) or not re.search(r"</svg>\s*$", svg): return ["the art file = one <svg>...</svg>"]
    bad = []
    if len(svg) > ART_MAX: bad.append(f"the art file is {len(svg)} bytes, at most {ART_MAX}")
    if re.search(r"<!|<\?", svg): bad.append("no doctype, entity, comment or processing instruction in the art")
    bad += [f"<{m}> is not a drawing element" for m in re.findall(r"</?\s*([a-zA-Z][\w:-]*)", svg) if m.lower() not in ART_TAGS]
    for a in re.findall(r"[\s/\"']([a-zA-Z_:][\w:.-]*)\s*=", svg):
        al = a.lower()
        if al.startswith("on") or al == "href" or al.endswith(":href") or al == "src": bad.append(f"attribute {a} is not allowed in the art")
    if re.search(r"url\s*\(\s*['\"]?(?!#)", svg, re.IGNORECASE): bad.append("url() pointing outside the drawing")
    if re.search(r"\\|&#|@import|expression\s*\(", svg, re.IGNORECASE): bad.append("no escapes, character references or css imports in the art")
    if re.search(r"&(?!(?:amp|lt|gt|quot|apos);)", svg, re.IGNORECASE): bad.append("no named character references in the art")
    if re.search(r"image-set\s*\(|(?:^|[^\w-])src\s*\(", svg, re.IGNORECASE): bad.append("no image-set() / src() in the art")
    return list(dict.fromkeys(bad))


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def resolve(ref: str) -> tuple[Path, Path, str | None]:
    """'<spec>.json[#N]' -> (spec file, drawing file, the carousel's own alt of that slide or None)"""
    spec_s, _, n = ref.partition("#")
    spec = Path(spec_s).expanduser()
    try:
        data = json.loads(spec.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise ValueError(f"{ref}: not a readable spec ({e})") from e
    alt = None
    if "slides" in data:  # carousel.json
        if not n.isdigit() or not 1 <= int(n) <= len(data["slides"]): raise ValueError(f"{ref}: a carousel needs #<slide 1-{len(data['slides'])}>")
        item = data["slides"][int(n) - 1]
        cap = spec.parent / "caption.json"
        if cap.exists():
            alts = json.loads(cap.read_text(encoding="utf-8")).get("alt") or []
            alt = alts[int(n) - 1] if int(n) <= len(alts) else None
    else:  # grafika.json: one drawing
        if n: raise ValueError(f"{ref}: a post graphic has one drawing, no #N")
        item = data
    name = item.get("art")
    if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,60}\.svg", name):
        raise ValueError(f"{ref}: that slide / post has no own drawing (\"art\"), nothing to re-use")
    return spec, spec.parent / name, alt


def viewbox(svg: str) -> tuple[float, float, float, float]:
    m = re.search(r'viewBox="([-\d.\s,]+)"', svg[: svg.index(">")])
    if not m: raise ValueError("the drawing has no viewBox: its size is unknown")
    x, y, w, h = (float(v) for v in re.split(r"[\s,]+", m.group(1).strip()))
    if w <= 0 or h <= 0: raise ValueError("viewBox with no area")
    return x, y, w, h


def layout(boxes: list[tuple[float, float]]) -> list[tuple[float, float, float, float]]:
    """(x, y, w, h) per drawing: one row, one common height that fits the frame, centred; aspect kept"""
    aw, ah = W - 2 * MARGIN - GAP * (len(boxes) - 1), H - 2 * MARGIN
    ratio = sum(w / h for w, h in boxes)
    hh = min(ah, aw / ratio)
    x = (W - (hh * ratio + GAP * (len(boxes) - 1))) / 2
    out = []
    for w, h in boxes:
        ww = hh * w / h
        out.append((x, (H - hh) / 2, ww, hh))
        x += ww + GAP
    return out


def frame(svgs: list[str], paper: str) -> str:
    """one landscape SVG: the paper and the drawings in a row (each inner <svg> keeps its own viewBox)"""
    boxes = [viewbox(s)[2:] for s in svgs]
    parts = []
    for s, (x, y, w, h) in zip(svgs, layout(boxes), strict=True):
        open_tag = s[: s.index(">") + 1]
        tag = re.sub(r'\s(width|height|x|y|preserveAspectRatio)="[^"]*"', "", open_tag)
        tag = tag.replace("<svg", f'<svg x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" preserveAspectRatio="xMidYMid meet"', 1)
        parts.append(tag + s[len(open_tag):])
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
            f'<rect width="{W}" height="{H}" fill="{paper}"/>{"".join(parts)}</svg>')


def paper_of(theme: str) -> str:
    if not re.fullmatch(r"[a-z0-9_-]{1,40}", str(theme)): raise ValueError(f"theme {theme!r}: a bare theme name")
    try:
        css = json.loads((ROOT / "style" / "themes" / f"{theme}.json").read_text(encoding="utf-8"))["css"]
    except (OSError, ValueError, KeyError) as e:
        raise ValueError(f"theme {theme!r}: not in style/themes ({e})") from e
    paper = css.get("--paper", "#FAFAF8")
    if not re.fullmatch(r"#[0-9A-Fa-f]{3,8}", str(paper)): raise ValueError(f"theme {theme!r}: --paper {paper!r} is not a hex colour")
    return paper


def rasterise(svg: str, dst: Path) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "f.svg"
        src.write_text(svg, encoding="utf-8")
        dst.unlink(missing_ok=True)  # a picture from an earlier build must not pass as this one
        try:
            r = subprocess.run(["inkscape", str(src), "--export-type=png", f"--export-filename={dst}"],
                               capture_output=True, text=True, check=False, timeout=INKSCAPE_S)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise RuntimeError(f"inkscape for {dst.name}: {e}") from e
        if r.returncode or not dst.exists(): raise RuntimeError(f"inkscape for {dst.name}: rc {r.returncode} {r.stderr[-400:]}")


def build_one(folder: Path, p: dict, paper: str) -> dict:
    out = p.get("out", "")
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,60}\.png", str(out)): raise ValueError(f"\"out\" {out!r}: a bare .png name")
    alt = dict(p.get("alt") or {})
    if "fresh" in p:
        f = folder / str(p["fresh"])
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,60}\.svg", str(p["fresh"])) or not f.is_file(): raise ValueError(f"{out}: fresh drawing {p['fresh']!r} not in the folder")
        sources = [{"art": str(f), "sha256": sha(f)}]
        svgs, rec = [f.read_text(encoding="utf-8")], {"origin": "fresh", "why": str(p.get("why", ""))}
    else:
        refs = p.get("from") or []
        if not isinstance(refs, list) or not 1 <= len(refs) <= MAX_FROM: raise ValueError(f"{out}: \"from\" = 1-{MAX_FROM} spec refs")
        sources, svgs = [], []
        for ref in refs:
            spec, art, own_alt = resolve(str(ref))
            svgs.append(art.read_text(encoding="utf-8"))
            sources.append({"ref": str(ref), "spec": str(spec), "art": str(art), "sha256": sha(art)})
            if own_alt and "pl" not in alt: alt["pl"] = own_alt
        rec = {"origin": "reuse"}
    for s, src in zip(svgs, sources, strict=True):
        if bad := art_problems(s): raise ValueError(f"{out}: {src['art']}: {'; '.join(bad)}")
    rasterise(frame(svgs, paper), folder / out)
    return {"out": out, **rec, "sources": sources, "alt": alt, "width": W, "height": H, "sha256": sha(folder / out)}


def build(folder: Path) -> list[dict]:
    spec_plan = json.loads((folder / PLAN).read_text(encoding="utf-8"))
    paper = paper_of(spec_plan.get("theme", "kamiljan"))
    recs = [build_one(folder, p, paper) for p in spec_plan.get("pictures", [])]
    (folder / MANIFEST).write_text(json.dumps({"pictures": recs}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return recs


def check(folder: Path) -> list[str]:
    """every picture of article.json (blocks of both languages) is in the manifest, made from sources that did not change
    since, re-used or fresh with a reason, landscape, with an alt in every language the article has"""
    try:
        art = json.loads((folder / "article.json").read_text(encoding="utf-8"))
        man = {r["out"]: r for r in json.loads((folder / MANIFEST).read_text(encoding="utf-8"))["pictures"]}
    except (OSError, ValueError, KeyError) as e:
        return [f"{folder}: article.json or {MANIFEST} not readable ({e}); run blog_art.py build"]
    bad = []
    for lang, b in (art.get("body") or {}).items():
        for x in b.get("blocks", []):
            if x.get("t") != "img": continue
            r = man.get(x.get("src"))
            if r is None: bad.append(f"({lang}) picture {x.get('src')!r}: not made by blog_art (no reuse / fresh record)"); continue
            png = folder / str(x.get("src"))
            if not png.is_file() or sha(png) != r.get("sha256"): bad.append(f"({lang}) picture {x['src']}: missing or changed since the build (run blog_art.py build)")
            if len(str(x.get("alt", ""))) < MIN_ALT: bad.append(f"({lang}) picture {x['src']}: alt more than {MIN_ALT - 1} chars")
            if not x.get("width", 0) > x.get("height", 0): bad.append(f"({lang}) picture {x['src']}: landscape for the blog, got {x.get('width')} x {x.get('height')}")
    for r in man.values():
        if r["origin"] == "fresh" and len(r.get("why", "").strip()) < MIN_WHY:
            bad.append(f"{r['out']}: a fresh drawing says why no post / carousel drawing fits (\"why\", >= {MIN_WHY} chars)")
        for s in r["sources"]:
            p = Path(s["art"])
            if not p.is_file(): bad.append(f"{r['out']}: source {p} is gone"); continue
            if sha(p) != s["sha256"]: bad.append(f"{r['out']}: source {p.name} changed since the build: run blog_art.py build")
        for lang in (art.get("body") or {}):
            if len(str(r.get("alt", {}).get(lang, ""))) < MIN_ALT: bad.append(f"{r['out']}: no alt ({lang}) in the plan or the carousel")
    return bad


def reuse_share(folder: Path) -> tuple[int, int]:
    """(re-used, all) pictures of the manifest: what the report shows"""
    recs = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))["pictures"]
    return sum(1 for r in recs if r["origin"] == "reuse"), len(recs)


def main(argv: list[str]) -> int:
    if len(argv) == 2 and argv[0] == "build":
        try:
            recs = build(Path(argv[1]))
        except (OSError, ValueError, RuntimeError) as e:
            print(f"blog_art: {e}", file=sys.stderr); return 1
        for r in recs: print(f"{r['origin']:6} {r['out']}  <- {', '.join(Path(s['art']).parent.name + '/' + Path(s['art']).name for s in r['sources'])}")
        return 0
    if len(argv) == 2 and argv[0] == "check":
        bad = check(Path(argv[1]))
        for b in bad: print(b)
        if not bad:
            n, total = reuse_share(Path(argv[1]))
            print(f"blog_art: OK, {n}/{total} pictures re-used from posts and carousels")
        return 1 if bad else 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
