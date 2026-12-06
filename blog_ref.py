"""blog_ref.py: blog articles with proof of reach as refs, measured by the same code that measures our article, and the
bands that hold our article to them (Kamil 2026-12-05: "te przyklady realnie maja byc z kanalow z wysokimi zasiegami z
duza iloscia komentarzy ... proof ze quality jest zajebiste"; roadmap "Refs = proven reach": no numbers = not a ref).

Proof of reach for a blog = its best Hacker News submission (points + comments, public API, with date and id) against the
median of the other submissions of the same site (the author's typical post). A ref qualifies with >= MIN_POINTS points and
more than OVER_MEDIAN x that median over >= MIN_OTHERS other submissions.

    python3 blog_ref.py capture <dir> <url> [<url> ...]  fetch the HN numbers and the page, measure it -> <dir>/<slug>.json
                                                         (raw page in <dir>/raw/, never executed, parsed with html.parser)
    python3 blog_ref.py measure <dir>                    re-measure the saved raw pages (after a change of measure_html)
    python3 blog_ref.py bands <dir> [--out style/blog_bands.json]   bands from the qualifying refs
    python3 blog_ref.py check out/blog/<slug> [--bands style/blog_bands.json]   our article vs the bands, rc 1 on a block

The same metrics (METRICS) come out of a ref's HTML (measure_html) and our article.json (measure_article), so the gate
compares like with like. Which metric blocks and which only warns is data in the bands file ("block"), not code.
"""
from __future__ import annotations

import datetime
import json
import re
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BANDS = ROOT / "style" / "blog_bands.json"
HN = "https://hn.algolia.com/api/v1/search"
UA = "video-pipeline-blog-ref/1.0"
TIMEOUT_S = 30
MAX_PAGE = 8_000_000  # bytes: a page, not a download
MIN_POINTS, OVER_MEDIAN, MIN_OTHERS = 200, 1.5, 3
LEAD_MIN = 8  # words: the first paragraph with at least this many is the lead (skips bylines and dates)
CTA = re.compile(r"\b(subscribe|newsletter|sign up|join|follow|zapisz się|subskryb|obserwuj)\b", re.IGNORECASE)
METRICS = ("words", "h2", "words_per_h2", "visuals_per_1000", "lead_words", "para_median", "para_max", "lists", "cta", "ends_question")
SKIP_TAGS = {"script", "style", "nav", "footer", "header", "aside", "form", "noscript", "button", "svg", "template"}
CLOSES_P = {"p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "ul", "ol", "table", "pre", "blockquote", "figure", "section", "hr"}
MIN_MEASURABLE = 400  # words: under this the page is an index, a teaser or rendered by JS, its numbers say nothing
VOID = {"img", "br", "hr", "meta", "link", "input", "source", "area", "base", "col", "embed", "param", "track", "wbr"}


# ---------------------------------------------------------------- the page
class _Tree(HTMLParser):
    """a minimal element tree: tag, attrs, children (elements or text); enough to pick the article and count its parts"""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = {"tag": "#root", "attrs": {}, "kids": []}
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        if tag in CLOSES_P:  # an open <p> ends where a block starts (HTML's implied end tag); else it swallows the page
            for i in range(len(self.stack) - 1, 0, -1):
                if self.stack[i]["tag"] == "p": del self.stack[i:]; break
                if self.stack[i]["tag"] not in ("a", "span", "em", "strong", "b", "i", "code"): break
        el = {"tag": tag, "attrs": dict(attrs), "kids": []}
        self.stack[-1]["kids"].append(el)
        if tag not in VOID: self.stack.append(el)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):  # close up to the matching open tag (html in the wild is loose)
            if self.stack[i]["tag"] == tag: del self.stack[i:]; return

    def handle_data(self, data):
        self.stack[-1]["kids"].append(data)


def _text(el) -> str:
    if isinstance(el, str): return el
    if el["tag"] in SKIP_TAGS: return ""
    return " ".join(_text(k) for k in el["kids"])


def _walk(el):
    if isinstance(el, str): return
    yield el
    if el["tag"] in SKIP_TAGS: return
    for k in el["kids"]: yield from _walk(k)


def _words(s: str) -> int:
    return len(re.findall(r"\w+", s))


def content_root(html: str):
    """the element that holds the article: the <article> (or <main>) with the most paragraph words, else <body>"""
    t = _Tree()
    t.feed(html)
    cands = [e for e in _walk(t.root) if e["tag"] in ("article", "main")]
    def pwords(e) -> int: return sum(_words(_text(p)) for p in _walk(e) if p["tag"] == "p")
    best = max(cands, key=pwords, default=None)
    if best is None or pwords(best) < 200:
        best = next((e for e in _walk(t.root) if e["tag"] == "body"), t.root)
    return best


def _metrics(paras: list[str], items: list[str], h2: int, visuals: int, lists: int, cta: int) -> dict:
    words = sum(map(_words, paras)) + sum(map(_words, items))
    lens = [_words(p) for p in paras if _words(p)]
    lead = next((n for n in lens if n >= LEAD_MIN), 0)
    last = next((p.strip() for p in reversed(paras) if p.strip()), "")
    return {"words": words, "h2": h2, "words_per_h2": round(words / h2) if h2 else words,
            "visuals_per_1000": round(1000 * visuals / words, 2) if words else 0.0, "lead_words": lead,
            "para_median": statistics.median(lens) if lens else 0, "para_max": max(lens, default=0), "lists": lists,
            "cta": cta, "ends_question": last.endswith("?")}


def measure_html(html: str) -> dict:
    """METRICS of a published page: paragraphs and list items of the article element, h2 (h3 when the page has no h2:
    some blogs style their sections as h3), pictures and embedded videos, lists, call-to-action links/words"""
    root = content_root(html)
    els = list(_walk(root))
    paras = [_text(e) for e in els if e["tag"] == "p"]
    items = [_text(e) for e in els if e["tag"] == "li"]
    h2 = sum(1 for e in els if e["tag"] == "h2") or sum(1 for e in els if e["tag"] == "h3")
    vids = sum(1 for e in els if e["tag"] in ("video", "iframe") or (e["tag"] == "img" and not _is_icon(e)))
    lists = sum(1 for e in els if e["tag"] in ("ul", "ol"))
    cta = sum(1 for e in els if e["tag"] == "a" and CTA.search(_text(e)))
    return _metrics(paras, items, h2, vids, lists, cta)


def _is_icon(img: dict) -> bool:
    """an avatar, a logo or a tracking pixel is not a picture of the article"""
    a = img["attrs"]
    try:
        if 0 < int(a.get("width") or 999) < 120 or 0 < int(a.get("height") or 999) < 120: return True
    except ValueError:
        pass
    return bool(re.search(r"avatar|logo|icon|pixel|emoji|badge", f"{a.get('src', '')} {a.get('class', '')}", re.IGNORECASE))


# ---------------------------------------------------------------- our article
def _block_text(b: dict) -> str:
    return " ".join(b.get("items", [])) if b.get("t") == "list" else str(b.get("text", ""))


def measure_article(article: dict, lang: str = "pl") -> dict:
    """METRICS of out/blog/<slug>/article.json (lead = its own field, then the blocks; a youtube block or slot = a visual)"""
    b = (article.get("body") or {}).get(lang) or {}
    blocks = [x for x in b.get("blocks", []) if isinstance(x, dict)]
    paras = [str(b.get("lead", ""))] + [_block_text(x) for x in blocks if x.get("t") == "p"]
    items = [str(i) for x in blocks if x.get("t") == "list" for i in x.get("items", [])]
    h2 = sum(1 for x in blocks if x.get("t") == "h2")
    vis = sum(1 for x in blocks if x.get("t") in ("img", "youtube"))
    lists = sum(1 for x in blocks if x.get("t") == "list")
    cta = sum(1 for x in paras + items if CTA.search(x))
    return _metrics(paras, items, h2, vis, lists, cta)


# ---------------------------------------------------------------- proof of reach
RETRY_S = 3  # pause before the one retry

def _get(url: str, limit: int = MAX_PAGE) -> bytes:
    if not url.startswith("https://"): raise ValueError(f"{url}: https only")
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    data = b""
    for attempt in (1, 2):  # one retry: a passing DNS or network hiccup is not a missing ref
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:  # https checked above
                if not r.geturl().startswith("https://"): raise ValueError(f"{url}: redirected off https to {r.geturl()}")
                data = r.read(limit + 1)
            break
        except urllib.error.HTTPError as e:  # a 4xx is the answer (no retry), a 5xx or 429 may pass
            if attempt == 2 or (e.code < 500 and e.code != 429): raise
            time.sleep(RETRY_S)
        except urllib.error.URLError:
            if attempt == 2: raise
            time.sleep(RETRY_S)
    if len(data) > limit: raise ValueError(f"{url}: over {limit} bytes")
    return data


def hn_hits(query: str, n: int = 50) -> list[dict]:
    q = urllib.parse.urlencode({"tags": "story", "restrictSearchableAttributes": "url", "query": query, "hitsPerPage": n})
    return json.loads(_get(f"{HN}?{q}", 5_000_000))["hits"]


def qualifies(points: int, others: list[int]) -> tuple[bool, str]:
    """the rule of a ref: enough points and well above the site's own typical submission"""
    if points < MIN_POINTS: return False, f"{points} HN points < {MIN_POINTS}"
    if len(others) < MIN_OTHERS: return False, f"only {len(others)} other submissions of the site (< {MIN_OTHERS}): no typical post to beat"
    med = statistics.median(others)
    if points <= OVER_MEDIAN * med: return False, f"{points} points <= {OVER_MEDIAN} x the site's median {med}"
    return True, f"{points} points = {points / max(med, 1):.0f} x the site's median {med} over {len(others)} submissions"


def proof(url: str) -> dict:
    """the best HN submission of the url and the median of the other submissions of its site"""
    norm = lambda u: (u or "").rstrip("/").split("#")[0]
    hits = [h for h in hn_hits(url, 20) if norm(h.get("url")) == norm(url)]
    if not hits: return {"url": url, "hn": None, "ok": False, "why": "never submitted to Hacker News"}
    best = max(hits, key=lambda h: h.get("points") or 0)
    site = urllib.parse.urlsplit(url).netloc.removeprefix("www.")
    mine = {h["objectID"] for h in hits}
    others = [h.get("points") or 0 for h in hn_hits(site, 100)
              if h["objectID"] not in mine and urllib.parse.urlsplit(h.get("url") or "").netloc.removeprefix("www.") == site]
    ok, why = qualifies(best.get("points") or 0, others)
    return {"url": url, "ok": ok, "why": why,
            "hn": {"id": best["objectID"], "points": best.get("points"), "comments": best.get("num_comments"),
                   "date": best.get("created_at", "")[:10], "title": best.get("title"),
                   "link": f"https://news.ycombinator.com/item?id={best['objectID']}"},
            "site_median_points": statistics.median(others) if others else None, "site_others": len(others)}


def slug_of(url: str) -> str:
    p = urllib.parse.urlsplit(url)
    return re.sub(r"[^a-z0-9]+", "-", f"{p.netloc.removeprefix('www.')} {p.path}".lower()).strip("-")[:90]


def capture(folder: Path, urls: list[str]) -> list[dict]:
    (folder / "raw").mkdir(parents=True, exist_ok=True)
    out = []
    for u in urls:
        try:
            rec = proof(u)
        except (OSError, ValueError, KeyError) as e:  # URLError is an OSError
            rec = {"url": u, "hn": None, "ok": False, "why": f"Hacker News API not readable: {e}"}
        try:
            html = _get(u).decode("utf-8", "replace")
            (folder / "raw" / f"{slug_of(u)}.html").write_text(html, encoding="utf-8")
            rec["metrics"] = measure_html(html)
        except (OSError, ValueError) as e:
            rec["metrics"], rec["ok"], rec["why"] = None, False, f"page not readable: {e}"
        rec["captured"] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
        (folder / f"{slug_of(u)}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        out.append(rec)
    return out


# ---------------------------------------------------------------- bands and the gate
def spread(vals: list) -> tuple[float, float]:
    """the 10th to 90th percentile (one odd ref does not open the band), min-max under 5 refs"""
    if len(vals) < 5: return min(vals), max(vals)
    q = statistics.quantiles(vals, n=10, method="inclusive")
    return round(q[0], 2), round(q[-1], 2)


def measurable(r: dict) -> bool:
    return bool(r.get("metrics")) and r["metrics"]["words"] >= MIN_MEASURABLE


def bands(refs: list[dict]) -> dict:
    """per numeric metric the p10-p90 of the qualifying, measurable refs (the ref range, not an average to copy)"""
    good = [r for r in refs if r.get("ok") and measurable(r)]
    out = {}
    for m in METRICS:
        vals = [r["metrics"][m] for r in good]
        if not vals: continue
        if isinstance(vals[0], bool): out[m] = {"share_true": round(sum(vals) / len(vals), 2), "n": len(vals)}
        else:
            lo, hi = spread(vals)
            out[m] = {"lo": lo, "hi": hi, "median": statistics.median(vals), "n": len(vals)}
    return {"refs": [{"url": r["url"], "hn": r["hn"]["link"], "points": r["hn"]["points"], "comments": r["hn"]["comments"]} for r in good],
            "bands": out}


def check(article: dict, b: dict, lang: str = "pl") -> tuple[list[str], list[str]]:
    """(blocking problems, warnings): a metric outside its ref band; "block" in the bands file names the blocking ones,
    "fixed" overrides a band with Kamil's own rule (e.g. ends_question: our articles end with a question, ADR-0015)"""
    m = measure_article(article, lang)
    block, warn = set(b.get("block", [])), []
    bands = b.get("bands", {})
    # fail closed: a blocking metric with no band (or no measure) is a broken bands file, not a pass
    bad = [f"{k}: blocking, but no band (or no measure) for it in the bands file" for k in sorted(block)
           if k not in m or (k not in b.get("fixed", {}) and "lo" not in bands.get(k, {}))]
    for k, band in bands.items():
        if k not in m: continue
        if k in b.get("fixed", {}):
            want = b["fixed"][k]
            if m[k] != want: (bad if k in block else warn).append(f"{k} = {m[k]}, our rule: {want}")
            continue
        if "lo" not in band: continue
        lo, hi = band["lo"], band["hi"]
        if not lo <= m[k] <= hi:
            (bad if k in block else warn).append(f"{k} = {m[k]}, the refs {lo}-{hi} (median {band['median']}, n {band['n']})")
    return bad, warn


def main(argv: list[str]) -> int:
    if len(argv) >= 3 and argv[0] == "capture":
        got = capture(Path(argv[1]), argv[2:])
        for r in got:
            hn = r.get("hn") or {}
            print(f"{'REF ' if r['ok'] else 'no  '} {hn.get('points')} pts {hn.get('comments')} comm  {r['url']}  ({r['why']})")
        return 0 if any(r.get("hn") for r in got) else 1  # every URL failed (network down?) is not a refresh
    if len(argv) == 2 and argv[0] == "measure":  # re-measure the saved pages after a change of measure_html
        for f in sorted(Path(argv[1]).glob("*.json")):
            r = json.loads(f.read_text(encoding="utf-8"))
            raw = f.parent / "raw" / f"{f.stem}.html"
            if not raw.exists(): continue
            r["metrics"] = measure_html(raw.read_text(encoding="utf-8"))
            f.write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            print(f"{'REF ' if r['ok'] and measurable(r) else 'no  '} {r['metrics']['words']:>5} words  {f.stem}")
        return 0
    if len(argv) >= 2 and argv[0] == "bands":
        refs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(Path(argv[1]).glob("*.json"))]
        dst = Path(argv[argv.index("--out") + 1]) if "--out" in argv else BANDS
        old = json.loads(dst.read_text(encoding="utf-8")) if dst.exists() else {}
        new = {**{k: v for k, v in old.items() if k not in ("refs", "bands")}, **bands(refs)}
        if not new["refs"]:
            print(f"blog_ref: 0 qualifying refs of {len(refs)}, {dst} left as it was", file=sys.stderr); return 1
        dst.write_text(json.dumps(new, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"blog_ref: {len(new['refs'])} qualifying refs of {len(refs)} -> {dst}")
        return 0
    if len(argv) >= 2 and argv[0] == "check":
        dst = Path(argv[argv.index("--bands") + 1]) if "--bands" in argv else BANDS
        art = json.loads((Path(argv[1]) / "article.json").read_text(encoding="utf-8"))
        bad, warn = check(art, json.loads(dst.read_text(encoding="utf-8")))
        for x in bad: print(f"FAIL {x}")
        for x in warn: print(f"WARN {x}")
        print(f"blog_ref: {len(bad)} blocking, {len(warn)} warnings vs the refs")
        return 1 if bad else 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
