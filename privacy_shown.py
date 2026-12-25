"""privacy_shown.py: every picture and clip a film can show (privacy.py, gate privacy.ocr). SHOWN is the one list of the keys of a card and of
the EDL that carry one; the rest follows an address to its file: a card's spec, typed svg and html, the pages of web cards, the
recorded windows and the b-roll of the EDL, and everything in <work>/app_screens/."""
from __future__ import annotations

import base64
import binascii
import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote, unquote_to_bytes, urlsplit

import news_frame
from privacy_markup import pictures_in
from privacy_patterns import ROOT
from privacy_read import DRAWING_EXT, IMAGE_EXT, KIND_UNKNOWN, VIDEO_EXT

# THE list of the keys that can put a picture or a clip on the screen, and how the gate reads each. A key that takes a file or
# an address and is missing here is a hole: tests/test_privacy.py finds such keys in the code and fails until they stand here.
#   app      a screen of an app: read, and one without a single readable word stops the film (it was not checked)
#   picture  any other picture or clip: read; it may hold no words (a drawing, a face, a street)
#   markup   svg or html typed in the spec: the pictures inside it are read, the words typed in it are the author's own
#   page     the address of a page: gfx/webshot.mjs takes its picture, and that is read
# and why the rest is not read:
#   cards    a card's own film: what stands on it is read in the specs
#   drawn    the news bar, made of words of the plan: left out when this film's own run drew it (news_frame.drawn_here), else read
#   recording, sound, text, library (a name in a catalogue of this repository, never a path)
SHOWN: dict[str, dict[str, str]] = {
    "card": {"shots": "app", "img": "picture", "avatar": "picture", "logo": "picture", "src": "picture", "svg": "markup",
             "html": "markup", "url": "page", "meme": "library", "toon": "library"},
    "edl": {"srcwin": "app", "broll": "picture", "overlays": "cards", "sources": "recording", "music": "sound", "sfx": "sound",
            "subs": "text", "frames": "drawn"},
}
NOT_LOCAL = "not a local file, cannot be read offline (save the capture into app_screens/)"


@dataclass
class Shown:
    """one picture or clip a film shows"""
    what: str                 # where: "card ch6 phone shots", "source window kalk", "b-roll broll_12"
    ref: str                  # as the spec or the EDL has it
    path: Path | None         # None: it cannot be read, `why` says so
    app: bool = False         # a screen of an app: at least one word must be readable
    listed: bool = True       # client names can be on it: the film says so in privacy_names.txt
    key: str = ""             # the id a plan's exemption names it by; "" = always read whole
    public: bool = False      # opened with no account, or a clip of a public library: may be left out whole
    span: tuple[float, float] | None = None
    why: str = ""


def from_data(ref: str, tmp: Path) -> Path | None:
    """a data: picture written to a file, None when it cannot be decoded"""
    m = re.match(r"data:image/([a-z0-9.+-]+)((?:;[^;,]*)*),(.*)$", ref, re.DOTALL | re.IGNORECASE)
    if not m: return None
    ext = {"jpeg": ".jpg", "svg+xml": ".svg"}.get(m.group(1).lower(), "." + m.group(1).lower())
    try: raw = base64.b64decode(re.sub(r"\s", "", unquote(m.group(3))), validate=True) if "base64" in m.group(2).lower() else unquote_to_bytes(m.group(3))
    except (binascii.Error, ValueError): return None
    f = tmp / f"data{len(list(tmp.iterdir()))}{ext}"; f.write_bytes(raw)
    return f


def resolve(ref: str, base: Path, tmp: Path) -> tuple[Path | None, str]:
    """an address in a spec -> (its file, "") or (None, why it cannot be read). base = the folder of the specs"""
    if ref[:5].lower() == "data:":
        f = from_data(ref, tmp)
        return f, "" if f else "a data: picture that cannot be decoded"
    u = urlsplit(ref)
    if u.scheme == "file":  # file:///abs.png, and a prop's file:pp/box.png next to the specs
        p = Path(unquote(u.path))
        return p if p.is_absolute() else base / p, ""
    if u.scheme and "://" in ref: return None, NOT_LOCAL
    p = base / ref  # an absolute one stays as it is
    return p if p.exists() else base / unquote(u.path), ""


def picture(what: str, ref: str, base: Path, tmp: Path, deep: int = 0, **kw) -> list[Shown]:
    """the picture and, when it is an svg file, the pictures inside it (a drawing in a drawing in a drawing is one too many)"""
    path, why = resolve(ref, base, tmp)
    out = [Shown(what, ref, path, why=why, **kw)]
    if path is None or path.suffix.lower() not in DRAWING_EXT or not path.is_file(): return out
    inside, _ = pictures_in(path.read_text(encoding="utf-8", errors="replace"))  # the drawing itself is read as Chrome shows it
    if inside and deep >= 2: return [Shown(what, ref, None, why="drawings inside drawings: flatten it to a .png", **kw)]
    for r in inside: out += picture(f"{what}, inside", r, path.parent, tmp, deep + 1, **kw)
    return out


def card_pictures(specs, base: Path, tmp: Path) -> list[Shown]:
    """every picture of the cards in a specs file, whatever kind of card or piece carries it (SHOWN["card"]). An address (file:,
    data:image) under a key nobody listed is read too"""
    how, out = SHOWN["card"], []

    def walk(v, where: str):
        if isinstance(v, list):
            for x in v: walk(x, where)
            return
        if not isinstance(v, dict): return
        here = " ".join(str(x) for x in (where, v.get("id") or v.get("k") or v.get("type")) if x)
        for k, x in v.items():
            kind = how.get(k)
            refs = [r for r in (x if isinstance(x, list) else [x]) if isinstance(r, str) and r.strip()]
            what = f"card {here} {k}"
            if kind == "markup":
                for found, odd in map(pictures_in, refs):  # an address in a card's markup counts from gfx/template.html
                    for q in found: out.extend(picture(what, q, ROOT / "gfx", tmp, listed=False))
                    out.extend(Shown(what, "", None, why=x, listed=False) for x in odd)
            elif kind == "app" or k == "img":  # a web card's own "img" is the author's capture of a page he cites: the names on it may be public
                for r in refs: out.extend(picture(what, r, base, tmp, app=kind == "app", key=str(v.get("id") or "") if v.get("type") == "web" else ""))
            elif kind == "picture" and k != "src":
                for r in refs: out.extend(picture(what, r, base, tmp, listed=False))
            elif kind is None or k == "src":  # "src" of a card is the words of its source line, of a prop its file
                for r in refs:
                    if re.match(r"(?i)(?:file:|data:image/)", r): out.extend(picture(what, r, base, tmp, listed=k != "src"))
            if not isinstance(x, str): walk(x, here)
    walk(specs, "")
    return out


def page_pictures(specs_path: Path, cards: Path) -> list[Shown]:
    """the page of every web card, as gfx/webshot.mjs took it into the folder of the cards (the file's name is the script's to know)"""
    specs = json.loads(specs_path.read_text())
    if not any(isinstance(s, dict) and s.get("type") == "web" and not s.get("img") for s in (specs if isinstance(specs, list) else [])): return []
    r = subprocess.run(["node", str(ROOT / "gfx" / "webshot.mjs"), "--where", str(specs_path), str(cards)], capture_output=True, text=True, timeout=60, check=False)
    if r.returncode: raise ValueError(f"gfx/webshot.mjs --where: {r.stderr.strip()[-200:]}")
    out = []
    for c in json.loads(r.stdout):
        f = Path(c["file"])
        out.append(Shown(f"web card {c['id']}", str(c["url"]), f if f.is_file() else None, app=True, listed=False, key=str(c["id"]), public=True,
                         why="" if f.is_file() else f"its page is not taken yet: node gfx/webshot.mjs {specs_path.name} gfx"))
    return out


def edl_of(plan_path: Path, plan: dict) -> dict:
    return json.loads((plan_path.resolve().parent / plan.get("edl_out", f"edl_{plan.get('name', plan_path.stem.removeprefix('plan_'))}.json")).read_text())


def shown(plan_path: Path, tmp: Path) -> list[Shown]:
    """every picture and clip of the film the plan makes (SHOWN); tmp holds the pictures written inside a spec as data:"""
    work = plan_path.resolve().parent
    plan = json.loads(plan_path.read_text())
    out: list[Shown] = []
    app = work / "app_screens"
    for f in sorted(p for p in app.rglob("*") if p.is_file()) if app.is_dir() else []:
        known = f.suffix.lower() in IMAGE_EXT + VIDEO_EXT + DRAWING_EXT
        out.append(Shown("app_screens", f.name, f if known else None, app=True,
                         why="" if known else f"{KIND_UNKNOWN}: save it as .png or .mp4, or move it out of app_screens/"))
    if plan.get("gfx_specs"):
        sp = work / plan["gfx_specs"]
        out += card_pictures(json.loads(sp.read_text()), sp.parent, tmp) + page_pictures(sp, work / plan.get("gfx_dir", "gfx"))
    edl = edl_of(plan_path, plan)
    for w in edl.get("srcwin") or []:
        f = Path(w["file"]); cited = "demo" not in w
        out.append(Shown(f"source window {w.get('id')}", w["file"], f if f.is_absolute() else work / f, app=True,
                         key=str(w.get("id")) if cited else "", public=cited))
    for fr in edl.get("frames") or []:  # the news bar: only words of the plan when this film's own run drew it; any other picture is read
        f = Path(fr["png"]); f = f if f.is_absolute() else work / f
        if not news_frame.drawn_here(f, work): out.append(Shown("news frame", fr["png"], f))
    for b in edl.get("broll") or []:
        f = Path(b["file"])
        stock = re.fullmatch(r"[a-z]+_\d+_\d+x\d+\.mp4", f.name) is not None  # stock.py's name for a clip of a public library
        out.append(Shown(f"b-roll {b.get('id')}", b["file"], f if f.is_absolute() else work / f, listed=not stock,
                         key=str(b.get("id")) if stock else "", public=stock, span=(float(b.get("ss", 0.0)), float(b["dur"]))))
    return out
