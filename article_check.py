"""article_check.py: a blog article for kamiljan.com made from one film (team/roles/artykul.md), checked before it is
published (publish_post.py) so the site's own tests (comfy-container src/data/posts.test.ts) cannot fail on it.

The article lives in out/blog/<slug>/article.json, next to its pictures:
  {"slug", "date": "YYYY-MM-DD", "youtube": "https://www.youtube.com/watch?v=..." | null,
   "cover": {"src": "cover.png", "width", "height", "alt": {"pl", "en"}},
   "sources": [{"label", "url"}],            # what the article adds beyond the film (Kamil 2026-11-07: "dodatkowe rzeczy")
   "body": {"pl" | "en": {"title", "description", "lead", "blocks": [{"t": "p"|"h2"|"list"|"code"|"img", ...}]}}}
Blocks are the site's (posts.ts Block); an "img" src is a file in the article folder, the publisher moves it to /blog/<slug>/.

Rules: the site's (both languages complete, description 50-300 chars, > 5 blocks, unique heading ids, alt > 20 chars,
pictures on disk, no em/en dash, no hype words) plus ours: detailed (MIN_WORDS Polish words, MIN_H2 sections, English at
least EN_RATIO of the Polish length), the film linked in both languages once it has a URL, at least one outside source
linked in the body, every number in the Polish text said in the film or sitting in a block with a source link, and no
phrase from style/voice.md "## Zakazane". Structure (PLAN 3.1-3.8, creator-study 2026-11-07): the film linked in the lead or
before the first h2, a lead of at most MAX_LEAD words with a digit, at least MIN_H2 sections ("Krok N" sections equal the N
the lead promises), the ending = a recap list + the film link + a last paragraph ending with "?", a number in the Polish title
said in the film. Soft rule (printed as WARN, never a failure, see warnings()): at least one picture per two sections.

  python3 article_check.py out/blog/<slug> [--words <film words json>]   prints the problems, rc 1 when there are any
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

# style/voice.md "## Zakazane": one reader for posts and articles
from count_check import WORD_N
from post_check import banned_phrases, hook_count

MIN_WORDS = 1200    # Kamil 2026-11-07: "raczej szczegółowy"; a 20 min film says ~2500 words, the article goes deeper per part
MIN_H2 = 3
HOWTO_WORDS, HOWTO_H2 = 1500, 5  # a how-to (the lead promises N steps): creator study 5/5 > 1300 words, one h2 per step (PLAN 3.3, 3.8)
MAX_LEAD = 80       # lead = promise + number of parts + one measured credibility line
IMG_PER_H2 = 0.5    # warn below one picture per two sections
EN_RATIO = 0.6      # the English body may be tighter, not a summary
DESC = (50, 300)    # posts.test.ts
MIN_BLOCKS = 6      # posts.test.ts: more than 5
MIN_ALT = 21        # posts.test.ts: more than 20
HYPE = re.compile(r"\b(revolutionary|game-chang|seamless|unlock|rewolucyjn|przełomow)", re.IGNORECASE)  # posts.test.ts
DASH = re.compile(r"[–—]")
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
LINK = re.compile(r"\[[^\]]+\]\((https://[^)\s]+)\)")
YT = re.compile(r"^https://(?:www\.)?(?:youtube\.com/watch\?v=|youtu\.be/)[A-Za-z0-9_-]{11}(?:[&?][A-Za-z0-9_=&.-]*)?$")
NUM = re.compile(r"\d+(?:[.,]\d+)?")
STEPS = re.compile(r"\b(\d+)\s+(?:krok(?:i|ach|ów|ami|iem)?|steps?)\b", re.IGNORECASE)  # "w 4 krokach", "4 kroki", "in 4 steps"
STEP_H2 = re.compile(r"^\s*(?:krok|step)\s+\d+\b", re.IGNORECASE)
KINDS = {"p": ("text",), "h2": ("id", "text"), "list": ("items",), "code": ("code",), "img": ("src", "alt", "caption", "width", "height"),
         "youtube": ("id", "title", "poster")}  # the site's video block (posts.ts, site ADR 0009); "id": null = the slot until the long is up
STATUSES = ("draft", "ready")  # "ready" only through blog_ready.py mark: needs the long's URL and the slot filled


def block_text(b: dict) -> str:
    return " ".join(b.get("items", [])) if b.get("t") == "list" else str(b.get("text", b.get("code", b.get("caption", ""))))


ONE_N = {w: 1 for w in ("jeden", "jedna", "jedno", "jednego", "jednej", "jednym", "jedną")}


def said_numbers(words_file: Path | None) -> set[str] | None:
    """numbers the film says: digits (whisper writes most numbers as digits) and Polish number words in any case (count_check
    WORD_N 2-12, ONE_N for 1); None = no transcript given, the check is skipped"""
    if not words_file: return None
    try:  # whisper.cpp json, as film_check.word_times reads it
        text = " ".join(str(w.get("text", "")) for w in json.loads(words_file.read_text(encoding="utf-8"))["transcription"])
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        raise ValueError(f"{words_file}: not a whisper.cpp words json with \"transcription\" ({e!r})") from e
    spelled = {str(ONE_N.get(w) or WORD_N[w]) for w in re.findall(r"\w+", text.lower()) if w in WORD_N or w in ONE_N}
    return {n.replace(",", ".") for n in NUM.findall(text)} | spelled  # "trzech", "pięciu": whisper often leaves counts as words


def inside(folder: Path, src: object) -> bool:
    """a picture is a file IN the article folder: no absolute path, no ../ (publish_post hands it to ffmpeg)"""
    f = (folder / str(src)).resolve()
    return f.is_file() and f.is_relative_to(folder.resolve())


COPY_DIFF = 6.0  # mean grey difference (0-255) of two pictures shrunk to 32x18 under which one is a copy of the other


def thumbnail_twin(folder: Path, cover: Path) -> str | None:
    """Kamil 2026-11-08 on out_v3: "18% LECI NA ŚLEPO ... bardzo bez sensu i zdjecie i tekst na bloga, musisz zmienic logiki":
    the blog cover was the long's thumbnail A copied (face + a feed hook). The name of the thumbnail in <out>/thumbnails that
    the cover copies (also resized or re-encoded), None when it is its own picture or the article is not in <out>/blog/<slug>"""
    import cv2  # only here: the rest of the check needs no picture library (frame_pick.py reads pictures with it too)
    thumbs = folder.parent.parent / "thumbnails"
    if folder.parent.name != "blog" or not thumbs.is_dir(): return None
    def small(p: Path):
        im = cv2.imread(str(p), cv2.IMREAD_GRAYSCALE)
        return None if im is None else cv2.resize(im, (32, 18), interpolation=cv2.INTER_AREA).astype("float32")
    c = small(cover)
    if c is None: return None
    for t in sorted(x for x in thumbs.iterdir() if x.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")):
        if (g := small(t)) is not None and float(abs(c - g).mean()) < COPY_DIFF: return t.name
    return None


def meta_problems(a: dict, folder: Path) -> list[str]:
    out: list[str] = []
    slug = a.get("slug", "")
    if not (isinstance(slug, str) and SLUG.match(slug) and len(slug) <= 80): out.append(f"slug {slug!r}: lowercase words joined by '-', at most 80 chars")
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", str(a.get("date", ""))): out.append(f"date {a.get('date')!r}: YYYY-MM-DD")
    yt = a.get("youtube")
    if yt is not None and not (isinstance(yt, str) and YT.match(yt)): out.append(f"youtube {yt!r}: a youtube.com/watch?v= or youtu.be link, or null before the film is up")
    cov = a.get("cover") or {}
    if not inside(folder, cov.get("src", "")): out.append(f"cover {cov.get('src')!r}: no such file in {folder}")
    elif (twin := thumbnail_twin(folder, folder / cov["src"])):
        out.append(f"cover {cov['src']!r} is the thumbnail {twin}: make a cover for the article (its title and subject), not a copy of a film thumbnail")
    for lang in ("pl", "en"):
        if len(str((cov.get("alt") or {}).get(lang, ""))) < MIN_ALT: out.append(f"cover alt ({lang}): describe the picture, more than {MIN_ALT - 1} chars")
    st = a.get("status", "draft")
    if st not in STATUSES: out.append(f"status {st!r}: one of {', '.join(STATUSES)}")
    if st == "ready" and not yt: out.append('status "ready" without the long\'s URL in "youtube": the blog is ready only with its film (blog_ready.py mark)')
    return out


def video_id(url: object) -> str | None:
    m = re.search(r"(?:v=|youtu\.be/)([A-Za-z0-9_-]{11})", url) if isinstance(url, str) and YT.match(url) else None
    return m.group(1) if m else None


def video_problems(x: dict, i: int, folder: Path, tag: str, yt_id: str | None) -> list[str]:
    """the video slot: empty (id null) while "youtube" is null, then exactly the long's id; its poster is a file here"""
    out = []
    if x.get("id") is None:
        if yt_id: out.append(f"block {i} {tag}: the video slot is empty but \"youtube\" is set: run blog_ready.py fill")
    elif x.get("id") != yt_id: out.append(f"block {i} {tag}: video id {x.get('id')!r} is not the film in \"youtube\" ({yt_id})")
    if not inside(folder, x.get("poster", "")): out.append(f"block {i} {tag}: video poster {x.get('poster')!r} not in {folder}")
    if len(str(x.get("title", ""))) < 10: out.append(f"block {i} {tag}: video title, at least 10 chars")
    return out


def block_problems(blocks: list, folder: Path, tag: str, howto: bool = False, yt_id: str | None = None) -> list[str]:
    out: list[str] = []
    if len(blocks) < MIN_BLOCKS: out.append(f"blocks {tag}: at least {MIN_BLOCKS}, got {len(blocks)}")
    ids = [x.get("id") for x in blocks if x.get("t") == "h2"]
    want = HOWTO_H2 if howto else MIN_H2
    if len(ids) < want: out.append(f"sections {tag}: at least {want} h2{' (a how-to: one per step)' if howto else ''}, got {len(ids)}")
    if len(set(ids)) != len(ids): out.append(f"heading ids {tag}: not unique {ids}")
    for i, x in enumerate(blocks):
        need = KINDS.get(x.get("t"))
        if need is None: out.append(f"block {i} {tag}: type {x.get('t')!r}, want one of {sorted(KINDS)}"); continue
        if any(k not in x for k in need): out.append(f"block {i} {tag} ({x['t']}): needs {', '.join(need)}")
        if x["t"] == "youtube":
            out += video_problems(x, i, folder, tag, yt_id)
            continue
        if x["t"] != "img": continue
        if not inside(folder, x.get("src", "")): out.append(f"block {i} {tag}: picture {x.get('src')!r} not in {folder}")
        if len(str(x.get("alt", ""))) < MIN_ALT: out.append(f"block {i} {tag}: alt more than {MIN_ALT - 1} chars")
    return out


def loose_numbers(blocks: list, said: set[str], srcs: list[str]) -> list[str]:
    """numbers neither said in the film nor next to a link from "sources" (the film's own link backs nothing new)"""
    out: list[str] = []
    for x in blocks:
        t = block_text(x)
        if x.get("t") in ("code", "img") or any(u in srcs for u in LINK.findall(t)): continue
        loose = sorted({n for n in NUM.findall(t) if n.replace(",", ".") not in said and len(n) > 1})
        if loose: out.append(f"(pl) numbers not said in the film and without a source link: {', '.join(loose)} in {t[:60]!r}")
    return out


def structure_problems(b: dict, tag: str, yt: str | None) -> list[str]:
    """PLAN 3.1 film link up front, 3.2 lead, 3.3 promised steps, 3.5 ending"""
    out: list[str] = []
    blocks = b.get("blocks", [])
    lead = str(b.get("lead", ""))
    h2s = [i for i, x in enumerate(blocks) if x.get("t") == "h2"]
    head = lead + " " + " ".join(block_text(x) for x in blocks[: h2s[0] if h2s else len(blocks)])
    slot = has_slot(blocks)
    # the filled player above the first h2 is the reader meeting the film; a link there too says it twice (Kamil 2026-12-08)
    embed_up_front = bool(yt) and any(x.get("t") == "youtube" and x.get("id") and x["id"] == film_id(yt) for x in blocks[: h2s[0] if h2s else len(blocks)])
    if (yt or slot) and not embed_up_front and not film_linked(head, yt): out.append(f"{tag}: the film {yt or FILM_MARK} is not linked in the lead or before the first h2 (the reader meets it at once)")
    n_lead = len(lead.split())
    if n_lead > MAX_LEAD: out.append(f"lead {tag}: {n_lead} words, at most {MAX_LEAD} (promise, number of parts, one measured line)")
    if not re.search(r"\d", lead): out.append(f"lead {tag}: no digit (the promise carries a number: parts, minutes or a measured result)")
    promised = STEPS.search(lead)
    if promised:
        want, got = int(promised.group(1)), sum(1 for x in blocks if x.get("t") == "h2" and STEP_H2.match(str(x.get("text", ""))))
        if got != want: out.append(f"steps {tag}: the lead promises {want} steps, the text has {got} \"Krok N\" sections")
    tail = blocks[h2s[-1] + 1:] if h2s else blocks
    last = blocks[-1] if blocks else {}
    if last.get("t") != "p" or not block_text(last).rstrip().endswith("?"): out.append(f"ending {tag}: the last block must be a paragraph ending with '?' (the one question to the reader)")
    if not any(x.get("t") == "list" for x in tail[:-1]): out.append(f"ending {tag}: no recap list before the closing question (after the last h2)")
    if (yt or slot) and not film_linked(" ".join(block_text(x) for x in tail), yt): out.append(f"ending {tag}: the film {yt or FILM_MARK} is not linked in the ending")
    return out


FILM_MARK = "](#film)"  # "[label](#film)": the film's link in a draft, before the long is up (blog_ready.py fill puts the URL in)


def has_slot(blocks: list) -> bool:
    return any(isinstance(x, dict) and x.get("t") == "youtube" for x in blocks)


def film_linked(text: str, yt: str | None) -> bool:
    """the film's URL as a link, or before the film is up the #film marker"""
    return any(same_film(u, yt) for u in LINK.findall(text)) if yt else FILM_MARK in text


def is_howto(b: object) -> bool:
    """a how-to = the lead promises N steps ("w 5 krokach"): stricter length and sections"""
    return isinstance(b, dict) and bool(STEPS.search(str(b.get("lead", ""))))


def film_id(yt: str | None) -> str | None:
    """the 11-character video id of a youtube.com/watch?v= or youtu.be link"""
    m = re.search(r"(?:[?&]v=|youtu\.be/)([A-Za-z0-9_-]{11})", yt or "")
    return m.group(1) if m else None


def same_film(url: str, yt: str) -> bool:
    return url.split("&")[0] == yt.split("&")[0]


def image_density(blocks: list, tag: str) -> list[str]:
    h2 = sum(1 for x in blocks if x.get("t") == "h2")
    img = sum(1 for x in blocks if x.get("t") == "img")
    return [f"pictures {tag}: {img} for {h2} sections, want at least one per two (stills, post graphics)"] if img < IMG_PER_H2 * h2 else []


def body_problems(b: dict, lang: str, folder: Path, yt: str | None, srcs: list[str]) -> tuple[list[str], str]:
    tag = f"({lang})"
    out: list[str] = []
    if len(str(b.get("title", ""))) <= 10: out.append(f"title {tag}: more than 10 chars")
    if not DESC[0] <= len(str(b.get("description", ""))) <= DESC[1]: out.append(f"description {tag}: {DESC[0]}-{DESC[1]} chars, got {len(str(b.get('description', '')))}")
    blocks = b.get("blocks", [])
    out += block_problems(blocks, folder, tag, is_howto(b), video_id(yt))
    whole = json.dumps(b, ensure_ascii=False)
    if DASH.search(whole): out.append(f"{tag}: an em or en dash (the site's test fails on it)")
    hype = HYPE.search(whole)
    if hype: out.append(f"{tag}: hype word {hype.group(0)!r} (the site's test fails on it)")
    text = " ".join(block_text(x) for x in blocks) + " " + str(b.get("lead", ""))
    links = LINK.findall(text)
    if yt and not any(same_film(u, yt) for u in links): out.append(f"{tag}: the film {yt} is not linked in the text")
    if yt and FILM_MARK in whole: out.append(f"{tag}: a {FILM_MARK} link is left after the film went up: run blog_ready.py fill")
    out += structure_problems(b, tag, yt)
    if not any(u in srcs for u in links): out.append(f"{tag}: no source from \"sources\" is linked in the text")
    return out, text


def problems(folder: Path, words_file: Path | None = None) -> list[str]:
    f = folder / "article.json"
    try:
        a = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        return [f"{f}: {e}"]
    out = meta_problems(a, folder)
    srcs = [str(s.get("url", "")) for s in a.get("sources", []) if isinstance(s, dict)]
    if not srcs or not all(u.startswith("https://") for u in srcs): out.append('"sources": at least one https source the article adds beyond the film')
    try:
        said = said_numbers(words_file)
    except ValueError as e:
        return [*out, str(e)]
    words = {}
    for lang in ("pl", "en"):
        b = (a.get("body") or {}).get(lang)
        if not isinstance(b, dict): out.append(f"body.{lang}: missing"); continue
        bad, text = body_problems(b, lang, folder, a.get("youtube"), srcs)
        out += bad
        words[lang] = len(text.split())
        if lang != "pl": continue
        seen = f"{b.get('title', '')} {b.get('description', '')} {text}".lower()  # title and description go to the page head too
        hits = [p for p in banned_phrases() if p and p in seen]
        if hits: out.append(f"(pl): phrases Kamil never writes (style/voice.md): {', '.join(map(repr, hits))}")
        if said is not None:
            out += loose_numbers(b.get("blocks", []), said, srcs)
            title_loose = sorted({n for n in NUM.findall(str(b.get("title", ""))) if n.replace(",", ".") not in said})
            if title_loose: out.append(f"title (pl): numbers not said in the film: {', '.join(title_loose)} in {str(b.get('title', ''))!r}")
    want = HOWTO_WORDS if is_howto((a.get("body") or {}).get("pl")) else MIN_WORDS
    if words.get("pl", 0) < want: out.append(f"(pl) {words.get('pl', 0)} words, want at least {want} (detailed: each part of the film deeper)")
    if "en" in words and words["en"] < EN_RATIO * words.get("pl", 0): out.append(f"(en) {words['en']} words, want at least {EN_RATIO:.0%} of the Polish {words.get('pl', 0)}")
    return out


MAX_PARA = 80  # round 2 A8: a paragraph over this many words reads as a wall on a phone (one note per language)
NUMBERED_H2 = re.compile(r"^\s*(?:\d+[.)]|(?:krok|step|część|part)\s+\d+\b)", re.IGNORECASE)
CALLOUTS = ("**Uwaga:**", "**Zasób:**")  # round 2 A3: a warning box and a resource box (pl body)


def shape_warnings(b: dict, tag: str) -> list[str]:
    """round 2 A1, A3, A4, A8 (creator study, observe): soft structure rules of one language body"""
    blocks = [x for x in b.get("blocks", []) if isinstance(x, dict)]
    out: list[str] = []
    h2 = [x for x in blocks if x.get("t") == "h2"]
    n = hook_count(str(b.get("lead", "")))
    numbered = sum(1 for x in h2 if NUMBERED_H2.match(str(x.get("text", ""))))
    if n is not None and numbered and numbered != n: out.append(f"promise {tag}: the lead promises {n}, the text has {numbered} numbered sections")
    if tag == "(pl)":
        whole = " ".join(block_text(x) for x in blocks)
        missing = [c for c in CALLOUTS if c not in whole]
        if missing: out.append(f"callouts {tag}: no {' / '.join(missing)} paragraph (a warning and a resource the reader can use)")
    last_h2 = max((i for i, x in enumerate(blocks) if x.get("t") == "h2"), default=-1)
    recap = next((x for x in blocks[last_h2 + 1:] if x.get("t") == "list"), None)
    if recap is not None:
        k, parts = len(recap.get("items", [])), max(len(h2) - 1, 3)  # the last h2 is the closing one; never ask for fewer than 3
        if k < 3 or k > parts: out.append(f"recap {tag}: {k} points, want 3 to {parts} (no more than the sections it sums up)")
    long_paras = sum(1 for x in blocks if x.get("t") == "p" and len(block_text(x).split()) > MAX_PARA)
    if long_paras: out.append(f"paragraphs {tag}: {long_paras} over {MAX_PARA} words (split them for the phone)")
    title_nums = set(NUM.findall(str(b.get("title", ""))))
    first = next((i for i, x in enumerate(blocks) if x.get("t") == "h2"), len(blocks))
    after = " ".join(block_text(x) for x in blocks[first:])
    gone = sorted(x for x in title_nums if x not in NUM.findall(after))
    if gone: out.append(f"title {tag}: the number {', '.join(gone)} from the title does not come back after the first section")
    return out


def warnings(folder: Path) -> list[str]:
    """soft rules: never fail the article (publish_post and film_check read problems() only)"""
    try:
        body = json.loads((folder / "article.json").read_text(encoding="utf-8")).get("body") or {}
    except (OSError, json.JSONDecodeError):
        return []
    langs = [lang for lang in ("pl", "en") if isinstance(body.get(lang), dict)]
    return [w for lang in langs for w in image_density(body[lang].get("blocks", []), f"({lang})") + shape_warnings(body[lang], f"({lang})")]


def main(argv: list[str]) -> int:
    words = Path(argv[argv.index("--words") + 1]) if "--words" in argv else None
    dirs = [Path(x) for i, x in enumerate(argv) if not x.startswith("--") and (i == 0 or argv[i - 1] != "--words")]
    if not dirs: print(__doc__); return 2
    bad = 0
    for d in dirs:
        for p in problems(d, words): print(f"{d.name}: {p}"); bad += 1
        for w in warnings(d): print(f"{d.name}: WARN {w}")
    if not bad: print("article OK")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
