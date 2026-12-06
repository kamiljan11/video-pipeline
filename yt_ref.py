#!/usr/bin/env python3
"""yt_ref: refs for the YouTube post (channel "Posts" tab) as a format of its own (Kamil 2026-12-06: "posty i karuzele
(osobno format na yt i linkedin)"). LinkedIn has gfx/li_ref.mjs + carousel_ref.py; YouTube posts get the same chain here:
capture with proof of reach -> measure -> bands (style/yt_post_bands.json) -> gate (yt_post.check).

    python3 yt_ref.py capture <out dir> <@handle>...   the public Posts tab (no login, no cookies): <out>/posts.jsonl +
                                                       <out>/<handle>/<post id>/image_NN.jpg (the original, not the feed crop)
    python3 yt_ref.py bands <out dir> [--out style/yt_post_bands.json] [--force]   refuses a band below 5 refs / 4 channels
    python3 yt_ref.py closest <out dir> <item dir>     the proven ref nearest to our post (for the comparison table)

Proof of reach (the LinkedIn rule's shape, numbers [PROP]): likes >= LIKES_MIN and > LIFT x the median likes of >= 2
other posts of the same channel on the same page. Only image posts (one or more pictures) make the bands: polls, video
shares and text-only posts are another format. One page per channel (the ~10 newest posts), a pause between channels."""
from __future__ import annotations

import json
import re
import statistics
import sys
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BANDS = ROOT / "style" / "yt_post_bands.json"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
PAUSE_S = 4
TIMEOUT_S = 25
LIKES_MIN = 100  # [PROP] a post with fewer likes proves nothing about the format
LIFT = 1.2       # [PROP] above the channel's own median: the format worked, not only the channel's size
MAX_BYTES = 16 * 2**20  # a Posts page is ~1 MB, a picture under YouTube's 16 MB: anything bigger is not what we asked for
POST_ID = re.compile(r"^[\w-]{8,64}$")  # a post id becomes a folder name: never a path (review 2026-12-06 security-1)
HANDLE = re.compile(r"^@[\w.-]{3,40}$")
WORD = re.compile(r"[\w%+/-]+")
# metric -> the direction that counts for ours ("max": stay under p75, "range": inside p25-p75), the same reading as carousel_ref
DIRS = {"text_words": "max", "line1_chars": "max", "paragraphs": "max", "hashtags": "max", "images": "range", "img_aspect": "range"}


def _get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"})
    with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:
        body = r.read(MAX_BYTES + 1)
    if len(body) > MAX_BYTES: raise ValueError(f"{url}: response over {MAX_BYTES // 2**20} MB")
    return body


class Refused(Exception):
    """YouTube says stop (429 / 5xx): the rest of the run would only deepen the block"""


def _walk(o, key: str, acc: list) -> list:
    if isinstance(o, dict):
        for k, v in o.items():
            if k == key: acc.append(v)
            _walk(v, key, acc)
    elif isinstance(o, list):
        for v in o: _walk(v, key, acc)
    return acc


def _num(s: str | None) -> int | None:
    """'1,388' / '1.3K' / '2M' -> int"""
    if not s: return None
    m = re.search(r"(\d[\d,.]*)\s*([KM]?)", s)
    if not m: return None
    v = float(m.group(1).replace(",", ""))
    return int(v * {"K": 1e3, "M": 1e6}.get(m.group(2), 1))


def _text(runs: dict | None) -> str:
    return "".join(r.get("text", "") for r in (runs or {}).get("runs", []))


def parse(html: str, handle: str) -> list[dict]:
    """the posts of one Posts-tab page"""
    m = re.search(r"var ytInitialData = (\{.*?\});</script>", html, re.DOTALL)
    if not m: raise ValueError(f"{handle}: no ytInitialData (consent page or another layout)")
    data = json.loads(m.group(1))
    subs = re.search(r'"([\d.,]+[KM]?) subscribers"', html)
    out = []
    for p in _walk(data, "backstagePostRenderer", []):
        att = p.get("backstageAttachment") or {}
        imgs = [i["image"] for i in _walk(att, "backstageImageRenderer", [])]
        kind = ("image" if imgs else "poll" if "pollRenderer" in att else "video" if "videoRenderer" in att
                else "text" if not att else next(iter(att)))
        like_lbl = ((_walk(p.get("actionButtons"), "likeButton", []) or [{}])[0].get("toggleButtonRenderer", {})
                    .get("accessibility", {}).get("label", ""))
        likes = _num(re.sub(r".*along with ", "", like_lbl)) if "along with" in like_lbl else _num(p.get("voteCount", {}).get("simpleText"))
        reply = (_walk(p.get("actionButtons"), "replyButton", []) or [{}])[0].get("buttonRenderer", {}).get("text", {})
        out.append({
            "id": p["postId"], "handle": handle, "url": f"https://www.youtube.com/post/{p['postId']}",
            "author": _text(p.get("authorText")), "subscribers": _num(subs.group(1)) if subs else None,
            "published": _text(p.get("publishedTimeText")), "likes": likes,
            "comments": _num(reply.get("simpleText") or _text(reply)), "kind": kind, "text": _text(p.get("contentText")),
            # the original picture: the base URL without the feed's square crop parameters
            "image_urls": [t["thumbnails"][-1]["url"].split("=")[0] + "=s1600" for t in imgs if t.get("thumbnails")],
        })
    return out


def capture(out: Path, handles: list[str]) -> tuple[int, list[str]]:
    """(posts captured, channels that failed); posts.jsonl is the capture history (a re-run appends new numbers, as
    li_ref.mjs does); the latest <handle>/<id>/post.json is what load() measures"""
    import urllib.error
    out.mkdir(parents=True, exist_ok=True)
    n, failed = 0, []
    with (out / "posts.jsonl").open("a", encoding="utf-8") as log:
        for k, h in enumerate(handles):
            if not HANDLE.match(h): print(f"skip {h!r}: not a @handle", file=sys.stderr); failed.append(h); continue
            if k: time.sleep(PAUSE_S)
            try: posts = parse(_get(f"https://www.youtube.com/{h}/posts").decode("utf-8", "replace"), h)
            except urllib.error.HTTPError as e:
                if e.code == 429 or e.code >= 500:
                    failed += handles[k:]
                    print(f"{h}: HTTP {e.code}, stopping (the rest of the channels not asked)", file=sys.stderr); break
                print(f"{h}: HTTP {e.code}", file=sys.stderr); failed.append(h); continue
            except (OSError, ValueError) as e: print(f"{h}: {e}", file=sys.stderr); failed.append(h); continue
            for p in posts:
                if not POST_ID.match(p["id"]): print(f"{h}: skip post id {p['id']!r}", file=sys.stderr); continue
                d = out / h.lstrip("@") / p["id"]
                d.mkdir(parents=True, exist_ok=True)
                p["images"] = []
                for i, u in enumerate(p["image_urls"], 1):
                    if not u.startswith("https://yt3.ggpht.com/"): continue
                    try: (d / f"image_{i:02d}.jpg").write_bytes(_get(u)); p["images"].append(f"image_{i:02d}.jpg")
                    except (OSError, ValueError) as e: print(f"{h} {p['id']} image {i}: {e}", file=sys.stderr)
                p["captured"] = datetime.now(UTC).date().isoformat()
                (d / "post.json").write_text(json.dumps(p, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
                log.write(json.dumps(p, ensure_ascii=False) + "\n"); n += 1
            print(f"{h}: {len(posts)} posts ({sum(p['kind'] == 'image' for p in posts)} image)")
    return n, failed


def count_words(text: str) -> int:
    return len([w for w in WORD.findall(text or "") if any(c.isalnum() for c in w)])


def metrics(text: str, sizes: list[tuple[int, int]]) -> dict:
    """one function for a ref and for ours: the words and the pictures as YouTube shows them"""
    lines = [ln.strip() for ln in (text or "").splitlines()]
    body = re.sub(r"https?://\S+|\{\{\w+\}\}", "", text or "")  # a link and its placeholder count the same: nothing
    return {"text_words": count_words(body), "line1_chars": len(next((ln for ln in lines if ln), "")),
            "paragraphs": len([b for b in re.split(r"\n\s*\n", text or "") if b.strip()]),
            "hashtags": len(re.findall(r"(?<!\w)#\w+", body)), "images": len(sizes),
            "img_aspect": round(sizes[0][0] / sizes[0][1], 3) if sizes else None,
            "link": bool(re.search(r"https?://|youtu\.?be|\{\{LONG_URL\}\}", text or ""))}


def _sizes(d: Path, names: list[str]) -> list[tuple[int, int]]:
    from PIL import Image
    out = []
    for n in names:
        try:
            with Image.open(d / n) as im: out.append(im.size)
        except OSError: pass
    return out


def load(out: Path) -> list[dict]:
    """the latest capture of each post, measured"""
    posts: dict[str, dict] = {}
    for f in sorted(out.glob("*/*/post.json")):
        p = json.loads(f.read_text(encoding="utf-8"))
        p["metrics"] = metrics(p.get("text", ""), _sizes(f.parent, p.get("images", [])))
        p["dir"] = str(f.parent)
        posts[p["id"]] = p
    return list(posts.values())


def proven(posts: list[dict]) -> list[dict]:
    """the image posts whose likes beat both the floor and their channel's own median"""
    by: dict[str, list[int]] = {}
    for p in posts:
        if p.get("likes") is not None: by.setdefault(p["handle"], []).append(p["likes"])
    keep = []
    for p in posts:
        if p["kind"] != "image" or not p.get("images") or p.get("likes") is None: continue
        others = list(by[p["handle"]]); others.remove(p["likes"])
        if len(others) >= 2 and p["likes"] >= LIKES_MIN and p["likes"] > LIFT * statistics.median(others): keep.append(p)
    return keep


def _q(vals: list[float], q: float) -> float:
    s = sorted(vals)
    if len(s) == 1: return s[0]
    i = q * (len(s) - 1); lo = int(i)
    return s[lo] + (s[min(lo + 1, len(s) - 1)] - s[lo]) * (i - lo)


def bands(out: Path) -> dict:
    posts = load(out)
    refs = proven(posts)
    b = {}
    for k, how in DIRS.items():
        vals = [p["metrics"][k] for p in refs if p["metrics"].get(k) is not None]
        if vals: b[k] = {"p25": round(_q(vals, .25), 4), "med": round(_q(vals, .5), 4), "p75": round(_q(vals, .75), 4), "dir": how, "n": len(vals)}
    return {"mode": "calibration", "captured": len(posts), "image_posts": sum(p["kind"] == "image" for p in posts),
            "proven": len(refs), "authors": len({p["handle"] for p in refs}),
            "rule": f"image post, likes >= {LIKES_MIN} and > {LIFT} x the median of >= 2 other posts of the channel",
            "source": str(out).replace(str(Path.home()), "~"), "bands": b, "refs": sorted(p["id"] for p in refs)}


def problems(m: dict, bf: dict) -> list[str]:
    """ours (metrics()) against the bands: 'max' above p75, 'range' outside p25-p75"""
    out = []
    for k, band in bf.get("bands", {}).items():
        v = m.get(k)
        if v is None: continue
        if band["dir"] == "max" and v > band["p75"]: out.append(f"{k} {v} above the refs' p75 {band['p75']}")
        if band["dir"] == "range" and not band["p25"] <= v <= band["p75"]: out.append(f"{k} {v} outside the refs' p25-p75 {band['p25']}-{band['p75']}")
    return out


def closest(out: Path, m: dict) -> dict | None:
    """the proven ref nearest to ours in the banded metrics, each scaled by the refs' spread"""
    refs = proven(load(out))
    if not refs: return None
    spread = {k: (statistics.pstdev([r["metrics"][k] for r in refs if r["metrics"].get(k) is not None]) or 1) for k in DIRS}
    def dist(r):
        return sum(((r["metrics"][k] - m[k]) / spread[k]) ** 2 for k in DIRS if r["metrics"].get(k) is not None and m.get(k) is not None)
    return min(refs, key=dist)


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[0] not in ("capture", "bands", "closest"): print(__doc__); return 2
    cmd, out = argv[0], Path(argv[1]).expanduser()
    if cmd == "capture":
        n, failed = capture(out, argv[2:])
        print(f"{n} posts; {len(failed)} of {len(argv) - 2} channels failed{': ' + ' '.join(failed) if failed else ''}")
        return 1 if failed or not n else 0
    if cmd == "bands":
        from carousel_ref import BANDS_MIN_AUTHORS, BANDS_MIN_N
        dst = Path(argv[argv.index("--out") + 1]) if "--out" in argv else BANDS
        b = bands(out)
        if (b["proven"] < BANDS_MIN_N or b["authors"] < BANDS_MIN_AUTHORS) and "--force" not in argv:  # review ops: a weak capture
            print(f"{b['proven']} proven posts from {b['authors']} channels: a band needs {BANDS_MIN_N} / {BANDS_MIN_AUTHORS}; "
                  f"{dst} kept (--force to write it anyway)", file=sys.stderr)
            return 1
        dst.write_text(json.dumps(b, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"{dst}: {b['proven']} proven image posts from {b['authors']} channels (of {b['captured']} captured)"); return 0
    import yt_post
    item = Path(argv[2])
    yt = json.loads((item / yt_post.FILE).read_text(encoding="utf-8"))
    r = closest(out, metrics(yt["text"], _sizes(item, yt["images"])))
    print(json.dumps({k: r[k] for k in ("url", "author", "likes", "metrics")} if r else None, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
