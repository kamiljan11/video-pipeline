"""yt_post.py: the YouTube post (channel "Posts" tab) of a LinkedIn post or carousel, from the SAME words (Kamil
2026-12-06: "jest jakiś wspólny format?" - LinkedIn and Instagram shared linkedin.json, YouTube posts had nothing).

One source: <item>/linkedin.json (post_check / ig_check already hold its numbers against the film). The YouTube text is
that text with one change: the line that points to the first comment ("link w (pierwszym) komentarzu") becomes a line
with the film's link, {{LONG_URL}} until the long is out (the same placeholder as desc_check). Hashtags stay out (the
LinkedIn rule is 0). Images: grafika.png, or the carousel's slide_NN.png in order, each as a square (yt_NN.png): LinkedIn
keeps 4:5, the YouTube feed shows posts square (YouTube Help). The square is the renderer's own square layout
(<name>_1x1.png, gfx/square_lib.mjs: kept only where it shows the drawing at least as big) when it is there and not older
than the 4:5 page; otherwise the 4:5 page padded with its own background, nothing cut.

    python3 yt_post.py make <item dir>...        writes <item>/youtube_post.json {text, images}
    python3 yt_post.py check [--words <film words json>] <item dir>...   the gate alone (rc 1 on a problem)
    python3 yt_post.py fill <url> <item dir>...  the long's URL in place of {{LONG_URL}} (YouTube text + LinkedIn first comment)

Limits: style/platform_limits.json "youtube_post" (YouTube Help "Create a post", read 2026-12-06: up to 10 images,
JPG/PNG/GIF/WEBP, 16 MB each, square shown best; a forum answer says 5, so above images_warn is a warning)."""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent
LIMITS_FILE = ROOT / "style" / "platform_limits.json"
FILE = "youtube_post.json"
SOURCE = "youtube.json"  # the YouTube post's own words and picked pictures (Kamil 2026-12-06: a format of its own per platform)
PLACEHOLDER = "{{LONG_URL}}"
FILM_LINK = re.compile(r"https?://(www\.)?(youtube\.com|youtu\.be)/\S+|\{\{LONG_URL\}\}")
POINTER = re.compile(r"link\w*\s+(jest\s+)?w\s+(pierwszym\s+)?komentarzu", re.IGNORECASE)  # LinkedIn's "link in the first comment"
POINTER_SENTENCE = re.compile(r"[^.!?\n]*" + POINTER.pattern + r"[^.!?\n]*[.!?]?\s*", re.IGNORECASE)
SLIDE = re.compile(r"^slide_\d\d\.png$")
OURS = re.compile(r"^yt_\d\d\.png$")  # the only pictures a youtube_post.json may name: the squares make() wrote next to it
BANDS_ENV = "VP_YT_POST_BANDS"  # another bands file (tests point it at a missing file)
VIDEO_URL = re.compile(r"https://(www\.youtube\.com/watch\?v=|youtu\.be/)[\w-]{11}")  # a video, never a redirect or another page


def limits() -> dict:
    return json.loads(LIMITS_FILE.read_text(encoding="utf-8"))["youtube_post"]


def youtube_text(li_text: str) -> str:
    """the LinkedIn text, its first-comment pointer sentence swapped for a line with the film's link; every other word,
    the rest of that line included, stays word for word (review 2026-12-06 r2: the whole line used to go)"""
    out, swapped = [], False
    for ln in li_text.splitlines():
        if not swapped and POINTER.search(ln):
            rest = POINTER_SENTENCE.sub("", ln).strip()
            out += [rest] if rest else []
            out.append(f"Cały film: {PLACEHOLDER}"); swapped = True
        else:
            out.append(ln)
    if not swapped: out += ["", f"Cały film: {PLACEHOLDER}"]
    return "\n".join(out)


def images(d: Path) -> list[str]:
    if (d / "grafika.png").exists(): return ["grafika.png"]
    return sorted(f.name for f in d.iterdir() if SLIDE.match(f.name))


def source(d: Path) -> tuple[str, list[str]]:
    """(text, pictures) of the YouTube post: <item>/youtube.json {"text", "images": [4:5 picture names]} when the item has
    one (the proven YouTube image posts run ~41 words, 1-2 pictures, yt_ref.py), else the LinkedIn text with the film link
    and every picture (the old one-source rule; the band gate then says where it misses the YouTube refs)"""
    f = d / SOURCE
    if not f.exists():
        li = json.loads((d / "linkedin.json").read_text(encoding="utf-8"))
        return youtube_text(li["text"]), images(d)
    own = json.loads(f.read_text(encoding="utf-8"))
    if not isinstance(own, dict) or not isinstance(own.get("text"), str) or not isinstance(own.get("images"), list):
        raise TypeError(f'{SOURCE} = {{"text": "...", "images": ["grafika.png" | "slide_NN.png", ...]}}')
    picks = own["images"]
    for n in picks:
        if not isinstance(n, str) or not (n == "grafika.png" or SLIDE.match(n)) or not (d / n).exists():
            raise ValueError(f"{SOURCE}: {n!r} is not a grafika.png / slide_NN.png of this item")
    text = own["text"].rstrip()
    if not FILM_LINK.search(text): text += f"\n\nCały film: {PLACEHOLDER}"
    return text, picks


def native(d: Path, name: str) -> Path | None:
    """the renderer's square of this picture, if it is there and made from the current 4:5 page (an older one is stale)"""
    sq = d / name.replace(".png", "_1x1.png")
    if sq.exists() and sq.stat().st_mtime >= (d / name).stat().st_mtime: return sq
    return None


def square(src: Path, dst: Path) -> None:
    """src centred on a square of its own corner colour (the page background): the same picture, no crop"""
    with Image.open(src) as im:
        im = im.convert("RGB")
        side = max(im.size)
        out = Image.new("RGB", (side, side), im.getpixel((2, 2)))
        out.paste(im, ((side - im.width) // 2, (side - im.height) // 2))
        out.save(dst)


def make(d: Path) -> Path:
    li = json.loads((d / "linkedin.json").read_text(encoding="utf-8"))
    text, picks = source(d)
    names = []
    for k, name in enumerate(picks, 1):
        names.append(f"yt_{k:02d}.png")
        sq = native(d, name)
        if sq: shutil.copyfile(sq, d / names[-1])
        else: square(d / name, d / names[-1])
    for old in d.glob("yt_*.png"):  # after the new ones are written: a shorter carousel leaves no old square behind
        if old.name not in names: old.unlink()
    # a link fill() already put in (it fills linkedin.json too) survives a new make: the post never falls back to the placeholder
    if (url := VIDEO_URL.search(str(li.get("first_comment", "")))): text = text.replace(PLACEHOLDER, url.group())
    f = d / FILE
    # "from" = the pictures the squares were made of: a new pick of the same count is drift too (review 2026-12-06 code-1)
    f.write_text(json.dumps({"text": text, "images": names, "from": picks}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return f


def check(d: Path, said: set[str] | None = None) -> tuple[list[str], list[str]]:
    """(problems, warnings); said = the numbers the film says (post_check.article_said), None = not checked"""
    lim = limits()
    f = d / FILE
    if not f.exists(): return [f"no {FILE}: python3 yt_post.py make {d.name}"], []
    try:
        yt = json.loads(f.read_text(encoding="utf-8"))
        li = json.loads((d / "linkedin.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e: return [f"{FILE} / linkedin.json cannot be read ({e})"], []
    if not isinstance(yt, dict) or not isinstance(yt.get("text"), str) or not isinstance(yt.get("images"), list):
        return [f'{FILE} = {{"text", "images": [...]}}'], []
    bad, warn = [], []
    text = yt["text"]
    try: src_text, src = source(d)
    except (OSError, ValueError, TypeError, KeyError) as e: return [f"the YouTube source cannot be read ({e})"], []
    if FILM_LINK.sub(PLACEHOLDER, text) != FILM_LINK.sub(PLACEHOLDER, src_text):  # a filled URL counts as the placeholder
        origin = SOURCE if (d / SOURCE).exists() else "linkedin.json"
        bad.append(f"the YouTube text drifted from {origin}: make it again (python3 yt_post.py make)")
    import post_check  # late: post_check is heavy (OCR helpers)
    bad += post_check.number_problems(FILM_LINK.sub("", text), "", said)  # the video id's digits are not numbers of the post
    if POINTER.search(text): bad.append('the text points to "the first comment": a YouTube post carries the link itself')
    if not FILM_LINK.search(text): bad.append("no link to the film (a YouTube URL or {{LONG_URL}})")
    elif PLACEHOLDER in text: warn.append("{{LONG_URL}} not filled yet: python3 yt_post.py fill <url> after the long is out")
    if "#" in re.sub(r"https?://\S+", "", text): bad.append("hashtags in the text (the LinkedIn rule is 0, the same words go here)")
    li_url = VIDEO_URL.search(str(li.get("first_comment", "")))
    for u in FILM_LINK.finditer(text):
        if li_url and u.group() not in (PLACEHOLDER, li_url.group()):  # review 2026-12-06 r3 code-3: one film, both channels
            bad.append(f"{u.group()} is not the film in the LinkedIn comment ({li_url.group()}): python3 yt_post.py make")
    imgs = yt["images"]
    if not imgs: bad.append("no image: a YouTube post of a graphic or a carousel shows it")
    # review 2026-12-06 r3 code-1/data-1: the squares are made from the current pictures, as linkedin.py holds the PDF
    if yt.get("from") != src: bad.append(f"made from {yt.get('from')}, the source now picks {src}: python3 yt_post.py make")
    elif len(imgs) != len(src): bad.append(f"{len(imgs)} images vs {len(src)} pictures now in the folder: python3 yt_post.py make")
    else:
        for name, s in zip(imgs, src):
            p = d / name
            newest = max((q.stat().st_mtime for q in (d / s, d / s.replace(".png", "_1x1.png")) if q.exists()), default=0)
            if isinstance(name, str) and p.exists() and p.stat().st_mtime < newest:
                bad.append(f"{name} is older than {s}: python3 yt_post.py make")
    if len(imgs) > lim["images_max"]: bad.append(f"{len(imgs)} images, a YouTube post takes {lim['images_max']}")
    elif len(imgs) > lim["images_warn"]: warn.append(f"{len(imgs)} images: above {lim['images_warn']} some accounts cannot post them (check before posting)")
    for name in imgs:
        if not isinstance(name, str) or not OURS.match(name): bad.append(f"{name!r}: not a yt_NN.png that make wrote"); continue
        p = d / name
        if p.suffix.lower() not in lim["formats"]: bad.append(f"{name}: format {p.suffix}, YouTube takes {', '.join(lim['formats'])}"); continue
        if not p.exists(): bad.append(f"{name} is missing"); continue
        if p.stat().st_size > lim["image_mb_max"] * 2**20: bad.append(f"{name}: over {lim['image_mb_max']} MB")
        with Image.open(p) as im: w, h = im.size
        if lim.get("square") and w != h: bad.append(f"{name}: {w}x{h}, the YouTube feed shows posts square (python3 yt_post.py make)")
        if not lim["aspect_min"] <= w / h <= lim["aspect_max"]: bad.append(f"{name}: aspect {w}x{h} outside {lim['aspect_min']}-{lim['aspect_max']}")
    b, w = band_check(d, text, [n for n in imgs if isinstance(n, str) and OURS.match(n)])
    return bad + b, warn + w


def band_check(d: Path, text: str, uploads: list[str]) -> tuple[list[str], list[str]]:
    """ours vs the proven YouTube image posts (yt_ref.py -> style/yt_post_bands.json, Kamil 2026-12-06: a format of its own,
    its own refs). A band of fewer than BANDS_MIN_N refs or BANDS_MIN_AUTHORS channels only warns, as the LinkedIn bands do."""
    import yt_ref
    from carousel_ref import BANDS_MIN_AUTHORS, BANDS_MIN_N
    bf = Path(os.environ.get(BANDS_ENV) or yt_ref.BANDS)
    if not bf.exists(): return [], [f"no {bf.name}: python3 yt_ref.py bands <refs dir>"]
    bands = json.loads(bf.read_text(encoding="utf-8"))
    # the files that get uploaded (yt_NN.png), as the refs are measured on the files their authors uploaded (s1600, not
    # the feed's crop); measured on the 4:5 page instead, ours sits at 0.8, under the refs' p25 0.838: the square is the fit
    sizes = []
    for n in uploads:
        if (d / n).exists():
            with Image.open(d / n) as im: sizes.append(im.size)
    found = yt_ref.problems(yt_ref.metrics(text, sizes), bands)
    weak = bands.get("proven", 0) < BANDS_MIN_N or bands.get("authors", 0) < BANDS_MIN_AUTHORS
    if weak or bands.get("mode") != "calibration":
        return [], [f"(band {bands.get('proven', 0)} refs / {bands.get('authors', 0)} channels, warn only) {x}" for x in found]
    return [f"vs YouTube refs: {x}" for x in found], []


def fill(url: str, d: Path) -> bool:
    """the film's URL in place of {{LONG_URL}}: the YouTube post's text and the LinkedIn first comment (linkedin.py refuses it unfilled)"""
    if not VIDEO_URL.fullmatch(url): raise ValueError(f"not a YouTube video URL (https://www.youtube.com/watch?v=<id> or https://youtu.be/<id>): {url}")
    done = False
    for f in (d / FILE, d / "linkedin.json", d / SOURCE):
        if not f.exists(): continue
        t = f.read_text(encoding="utf-8")
        if PLACEHOLDER not in t: continue
        f.write_text(t.replace(PLACEHOLDER, json.dumps(url)[1:-1] if f.suffix == ".json" else url), encoding="utf-8")
        done = True
    return done


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in ("make", "check", "fill"): print(__doc__); return 2
    cmd, rest = argv[0], argv[1:]
    if cmd == "make":
        for a in rest: print(make(Path(a)))
        return 0
    if cmd == "fill":
        if len(rest) < 2: print("usage: python3 yt_post.py fill <url> <item dir>...", file=sys.stderr); return 2
        url, dirs = rest[0], rest[1:]
        rc = 0
        for a in dirs:
            if not (Path(a) / "linkedin.json").exists():  # review 2026-12-06 r3 code-2: a mistyped folder is an error, not "nothing"
                print(f"{a}: no linkedin.json, not a post folder", file=sys.stderr); rc = 1; continue
            print(f"{Path(a).name}: {'filled' if fill(url, Path(a)) else 'nothing to fill (already filled?)'}")
        return rc
    rc, said = 0, None
    if "--words" in rest:
        import post_check
        i = rest.index("--words")
        said = post_check.article_said(Path(rest[i + 1])); rest = rest[:i] + rest[i + 2:]
    for a in rest:
        bad, warn = check(Path(a), said)
        for w in warn: print(f"WARN {Path(a).name}: {w}")
        for b in bad: print(f"{Path(a).name}: {b}")
        rc |= bool(bad)
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
