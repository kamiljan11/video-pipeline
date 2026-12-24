"""privacy_read.py: the text on a picture, a drawing or a clip, and what of it is a client's data (privacy.py, gate privacy.ocr). Reads with
local OCR (tesseract) and ffmpeg, no network."""
from __future__ import annotations

import csv
import html
import io
import os
import re
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from privacy_markup import pictures_in
from privacy_names import People, person_hits
from privacy_patterns import (
    NUMBER_KINDS,
    ROOT,
    RX,
    SETTINGS,
    VALID,
    Hit,
    Word,
    fold,
    mask,
    mend,
    union,
)

TESSERACT = "tesseract"
LANGS = SETTINGS["ocr_langs"]
PSM = "11"            # sparse text: an app screen is chips, fields and buttons, not a page of prose
UPSCALE_BELOW = 1000  # px wide: a phone capture is read once more at 2x, small grey text is missed at 1x
OCR_TIMEOUT = 120     # s per picture
FRAME_EVERY_S = 0.25  # a recording: a frame at least this often ...
SCENE_CHANGE = 0.004  # ... and every frame whose picture changes more than this (ffmpeg scene score; one text line
#                       appearing on a 780x200 frame scored 0.0105, encoder noise ~0.001)
WORKERS = max(1, min(6, (os.cpu_count() or 2) // 4))  # tesseracts side by side on the frames of one recording
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff")
VIDEO_EXT = (".webm", ".mp4", ".mkv", ".mov", ".m4v", ".avi", ".gif")
DRAWING_EXT = (".svg",)  # drawn by Chrome (gfx/draw_svg.mjs), then read like a picture
DRAW_TIMEOUT = 120    # s for one drawing


def lines_of(tsv: str, scale: float = 1.0) -> list[list[Word]]:
    """tesseract TSV -> its text lines, each a list of words with boxes (in the original picture's pixels)"""
    rows = csv.DictReader(io.StringIO(tsv), delimiter="\t", quoting=csv.QUOTE_NONE)
    lines: dict[tuple[str, str, str, str], list[Word]] = {}
    for r in rows:
        if r.get("level") != "5" or not (r.get("text") or "").strip(): continue
        key = (r["page_num"], r["block_num"], r["par_num"], r["line_num"])
        x, y, w, h = (round(int(r[k]) / scale) for k in ("left", "top", "width", "height"))
        lines.setdefault(key, []).append(Word(r["text"].strip(), (x, y, w, h)))
    return list(lines.values())


def line_hits(words: list[Word], names: list[str], people: People | None = None) -> list[Hit]:
    """every pattern on one line; the box covers the words the match touches"""
    text, spans, pos = "", [], 0
    for w in words:
        if text: text += " "; pos += 1
        spans.append((pos, pos + len(w.text))); text += w.text; pos += len(w.text)

    def box(a: int, b: int) -> tuple[int, int, int, int]:
        return union([w.box for w, (s, e) in zip(words, spans) if s < b and e > a] or [words[0].box])

    out: list[Hit] = []
    mended = mend(text)
    for kind, rx in RX.items():
        for m in rx.finditer(mended if kind in NUMBER_KINDS else text):
            if kind in VALID and not VALID[kind](m): continue
            out.append(Hit(kind, mask(m.group(0)), box(m.start(), m.end())))
    folded = fold(text)  # same length per character except the few multi-letter folds: matched on its own words below
    for n in names:
        fn = re.escape(fold(n)).replace(r"\ ", r"\s+")
        if not re.search(r"(?<!\w)" + fn + r"(?!\w)", folded): continue
        toks = fold(n).split()
        hit = [w.box for w in words if fold(w.text).strip(".,:;!?()") in toks] or [w.box for w in words]
        out.append(Hit("client_name", mask(n), union(hit)))
    if people is not None: out += person_hits(words, people)
    return out


def ocr(img: Path, scale: float = 1.0) -> str:
    """tesseract's TSV of one picture. One thread per tesseract (OMP_THREAD_LIMIT=1): on a busy machine its own OpenMP
    threads made one 1694 px frame take 15.7 s against 4.9 s single-threaded (2026-12-14); pictures run side by side instead"""
    env = {**os.environ, "OMP_THREAD_LIMIT": "1"}
    args = [TESSERACT, str(img), "stdout", "-l", LANGS, "--psm", PSM]
    if scale != 1.0:  # tesseract reads the picture as it is: the upscaled copy is made by ffmpeg (no PIL in the venv)
        with tempfile.TemporaryDirectory(prefix="privacy_") as d:
            big = Path(d) / "big.png"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(img), "-vf", f"scale=iw*{scale}:ih*{scale}:flags=lanczos",
                            str(big)], check=True, timeout=OCR_TIMEOUT)
            return subprocess.run([*args[:1], str(big), *args[2:], "tsv"], capture_output=True, text=True, check=True,
                                  timeout=OCR_TIMEOUT, env=env).stdout
    return subprocess.run([*args, "tsv"], capture_output=True, text=True, check=True, timeout=OCR_TIMEOUT, env=env).stdout


def width_of(img: Path) -> int:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width", "-of", "csv=p=0",
                        str(img)], capture_output=True, text=True, timeout=60, check=False)
    try: return int(r.stdout.strip().splitlines()[0])
    except (ValueError, IndexError): return 0


def scan_image(img: Path, names: list[str], people: People | None = None) -> tuple[list[Hit], int]:
    """(hits, words read): read at 1x, and at 2x too for a narrow capture; the same hit twice is reported once"""
    scales = [1.0] + ([2.0] if 0 < width_of(img) < UPSCALE_BELOW else [])
    hits: list[Hit] = []; seen: set[tuple[str, str]] = set(); n = 0
    for s in scales:
        lines = lines_of(ocr(img, s), s)
        n = max(n, sum(len(ln) for ln in lines))
        for ln in lines:
            for h in line_hits(ln, names, people):
                if (h.kind, h.masked) not in seen: seen.add((h.kind, h.masked)); hits.append(h)
    return hits, n


def frames(video: Path, out: Path, span: tuple[float, float] | None = None) -> list[tuple[float, Path]]:
    """frames of a recording with their second: the first, every one where the picture changes (a field opened, a page
    scrolled) and at least one each FRAME_EVERY_S, never fewer on a long clip (one frame per dur/60 s missed a datum that was
    on screen for less than that). span = (start, length) of the part the film plays; [] when nothing in it can be read"""
    sel = f"select='isnan(prev_selected_t)+gte(t-prev_selected_t\\,{FRAME_EVERY_S})+gt(scene\\,{SCENE_CHANGE})',showinfo"
    part = ["-ss", f"{span[0]:.3f}", "-t", f"{span[1]:.3f}"] if span else []
    r = subprocess.run(["ffmpeg", "-v", "info", "-nostats", "-y", *part, "-i", str(video), "-vf", sel, "-fps_mode", "vfr",
                        str(out / "f%05d.png")], capture_output=True, text=True, check=False, timeout=OCR_TIMEOUT * 10)
    if r.returncode: return []
    times = [float(m) + (span[0] if span else 0.0) for m in re.findall(r"Parsed_showinfo.*?pts_time:\s*([\d.]+)", r.stderr)]
    got = sorted(out.glob("f*.png"))
    return [(round(t, 2), p) for t, p in zip(times + [0.0] * (len(got) - len(times)), got)]


@dataclass
class Result:
    capture: str
    where: str            # "" for a picture, "t=3.0s" for a frame of a recording
    hits: list[Hit]
    words: int
    error: str = ""


def scan(path: Path, names: list[str], people: People | None = None, app: bool = True,
         span: tuple[float, float] | None = None) -> list[Result]:
    """app: a screen of an app, where no readable word means it was not checked; any other picture may hold no words"""
    if not path.is_file(): return [Result(str(path), "", [], 0, "not found: a picture the film shows cannot be read")]
    ext = path.suffix.lower()
    try:
        if ext in DRAWING_EXT: return [scan_drawing(path, names, people, app)]
        if ext in VIDEO_EXT:
            with tempfile.TemporaryDirectory(prefix="privacy_") as d:
                got = frames(path, Path(d), span)
                if not got: return [Result(str(path), "", [], 0, "no frames could be read")]
                with ThreadPoolExecutor(WORKERS) as pool:
                    read = list(pool.map(lambda tp: scan_image(tp[1], names, people), got))
                out = [Result(str(path), f"t={t}s", *r) for (t, _), r in zip(got, read)]
                if app and not any(r.words for r in out): out.append(Result(str(path), "", [], 0, UNREAD))
                return out
        if ext not in IMAGE_EXT: return [Result(str(path), "", [], 0, f"{KIND_UNKNOWN}: save it as .png or .mp4")]
        if moves(path): return [Result(str(path), "", [], 0, "a moving picture, and only its first one could be read: save it as .mp4")]
        hits, n = scan_image(path, names, people)
        return [Result(str(path), "", hits, n, UNREAD if app and not n else "")]
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
        return [Result(str(path), "", [], 0, f"OCR failed: {e}")]


def svg_text(svg: str) -> list[str]:
    """the lines of text of an svg: each <text> with its <tspan>s"""
    return [html.unescape(re.sub(r"<[^>]*>", " ", m)).strip() for m in re.findall(r"<text\b[^>]*>(.*?)</text>", svg, re.DOTALL | re.IGNORECASE)]


def drawn(svg: Path, names: list[str], people: People | None) -> tuple[list[Hit], int]:
    """(hits, words read) of an icon or a prop as Chrome shows it, on white and on black"""
    with tempfile.TemporaryDirectory(prefix="privacy_") as d:
        r = subprocess.run(["node", str(ROOT / "gfx" / "draw_svg.mjs"), str(svg), d], capture_output=True, text=True, check=False, timeout=DRAW_TIMEOUT)
        if r.returncode: raise OSError(f"it could not be drawn ({(r.stderr.strip().splitlines() or ['no word from node'])[-1][:200]})")
        seen = [scan_image(Path(d) / f"{ground}.png", names, people) for ground in ("white", "black")]
    return [h for hits, _ in seen for h in hits], max(n for _, n in seen)


def scan_drawing(svg: Path, names: list[str], people: People | None, app: bool) -> Result:
    """an svg as Chrome shows it, and its <text>, which needs no OCR. One that is more than an icon or a prop is not read (privacy_markup.py)"""
    markup = svg.read_text(encoding="utf-8", errors="replace")
    if odd := pictures_in(markup)[1]: return Result(str(svg), "", [], 0, "; ".join(dict.fromkeys(odd)))
    hits, n = drawn(svg, names, people)
    text = [[Word(t, (0, 0, 0, 0)) for t in line.split()] for line in svg_text(markup)]
    hits = hits + [h for ln in text if ln for h in line_hits(ln, names, people)]
    n = max(n, sum(len(ln) for ln in text))
    return Result(str(svg), "", list({(h.kind, h.masked): h for h in reversed(hits)}.values()), n, UNREAD if app and not n else "")


def moves(picture: Path) -> bool:
    """a png or webp with more than one picture in it"""
    b = picture.read_bytes()
    if b[8:16] == b"WEBPVP8X": return bool(b[20] & 2)
    return b.startswith(b"\x89PNG") and b"acTL" in b[:b.find(b"IDAT")]  # the mark stands before the first picture


UNREAD = "no word could be read: the capture cannot be checked (a blank or fully blurred screen has no place in the film)"
KIND_UNKNOWN = "a kind of file this gate cannot read"
