"""privacy_markup.py: the pictures a browser draws from svg or html typed in a card (privacy.py, gate privacy.ocr): the addresses in attributes
however they are written, in srcset and in css. What it finds but does not understand is named, and stops the film. So is an svg that is more
than an icon or a prop: one that moves, holds html or a script, or is larger than a card."""
from __future__ import annotations

import re
from html.parser import HTMLParser

# tag -> the attributes that hold the address of what is drawn there
DRAWS = {"img": ("src", "srcset"), "source": ("src", "srcset"), "image": ("href", "xlink:href"), "feimage": ("href", "xlink:href"), "video": ("src", "poster"),
         "embed": ("src",), "object": ("data",), "input": ("src",), "use": ("href", "xlink:href"), "link": ("href",)}
ALWAYS = ("img", "source", "image", "feimage", "embed", "object")  # nothing else is their purpose: one without an address was not understood
PAGES = ("iframe", "frame", "portal")  # a page inside a card: a "web" card shows a page
TAG = re.compile(rf"<(?:\w+:)?(?:{'|'.join([*DRAWS, *PAGES])})\b", re.IGNORECASE)
COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
ODD_COMMENT = re.compile(r"<!--(?:-?>|.*?--!>)", re.DOTALL)  # a browser ends these earlier than the parser does
CARD = (2560, 1440)  # px, long and short side: gfx/render.mjs
SVG_HOLDS = {"animate": "moves", "set": "moves", "animatetransform": "moves", "animatemotion": "moves", "foreignobject": "holds html", "script": "holds a script"}
SVG_MOVES = re.compile(r"@keyframes|\banimation\b|\btransition\b", re.IGNORECASE)
FONT = re.compile(r"\.(?:ttf|otf|ttc|woff2?|eot)(?:[?#]|$)|^data:(?:font/|application/(?:x-)?(?:font|vnd\.ms-fontobject))", re.IGNORECASE)

_STR = r"\"((?:[^\"\\\n]|\\.)*)\"|'((?:[^'\\\n]|\\.)*)'"
CSS_URL = re.compile(rf"url\(\s*(?:{_STR}|((?:[^\s\"'()\\]|\\[0-9a-fA-F]{{1,6}}\s?|\\.)*))\s*\)", re.IGNORECASE | re.DOTALL)
CSS_SET = re.compile(r"(?:image-set|cross-fade|image)\(", re.IGNORECASE)  # take an address as a bare string too
CSS_WORDS = re.compile(r"url\(|image-set\(|cross-fade\(|image\(|@import", re.IGNORECASE)
CSS_CALL = re.compile(rf"(?:url|type|format)\(\s*(?:{_STR}|[^()]*)\s*\)", re.IGNORECASE)


def _plain(css: str) -> str:
    """an address without the escapes of css"""
    return re.sub(r"\\(?:([0-9a-fA-F]{1,6})\s?|(.))", lambda m: chr(min(int(m[1], 16), 0x10FFFF)) if m[1] else m[2], css, flags=re.DOTALL)


def css_pictures(css: str) -> tuple[list[str], list[str]]:
    """(addresses, what was not understood)"""
    css = re.sub(rf"{_STR}|/\*.*?\*/", lambda m: " " if m[0].startswith("/*") else m[0], css, flags=re.DOTALL)  # /* in quotes is no comment
    got = [next((g for g in m.groups() if g is not None), "") for m in CSS_URL.finditer(css)]
    odd = ["an url() that could not be understood"] if len(re.findall(r"url\(", css, re.IGNORECASE)) != len(got) else []
    if len(CSS_WORDS.findall(_plain(css))) > len(CSS_WORDS.findall(css)): odd.append("css written with escapes")
    if re.search(r"@import\b", css, re.IGNORECASE): odd.append("@import: a style sheet from elsewhere is not read")
    for m in CSS_SET.finditer(css):
        depth, end = 1, m.end()
        while end < len(css) and depth: depth += {"(": 1, ")": -1}.get(css[end], 0); end += 1
        got += [a or b for a, b in re.findall(_STR, CSS_CALL.sub(" ", css[m.end():end]))]
    return [_plain(x).strip() for x in got], odd


def too_large(svg: dict[str, str]) -> bool:
    """an svg larger than a card, by its size or by the size of its drawing board"""
    def px(v: str) -> float:
        m = re.fullmatch(r"\s*([\d.]+)(?:px)?\s*", v); return float(m[1]) if m else 0.0
    board = (re.split(r"[\s,]+", svg.get("viewbox", "").strip()) + [""] * 4)[2:4]
    return any(max(a, b) > CARD[0] or min(a, b) > CARD[1] for a, b in ((px(svg.get("width", "")), px(svg.get("height", ""))), (px(board[0]), px(board[1]))))


def srcset(value: str) -> list[str]:
    """the addresses of "a.png 1x, b.png 2x": an address ends at a space, and may hold commas (data:)"""
    out, pos = [], 0
    while m := re.compile(r"[\s,]*(\S+)").match(value, pos):
        out.append(m[1].rstrip(",")); pos = m.end()
        if not m[1].endswith(","): pos = (value.find(",", pos) + 1) or len(value)
    return out


class _Markup(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.got: list[str] = []; self.odd: list[str] = []; self.tags = 0; self.style = False; self.svg = 0

    def css(self, text: str) -> None:
        got, odd = css_pictures(text); self.got += got; self.odd += odd

    def no_icon(self, why: str) -> None: self.odd.append(f"an svg is an icon or a prop, and this one {why}: save the capture as PNG")

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        name, given = tag.rsplit(":", 1)[-1], [(k, v or "") for k, v in attrs]
        at = dict(reversed(given))  # an attribute written twice: the browser takes the first
        self.style = name == "style"; self.tags += name in DRAWS or name in PAGES
        if name == "svg":
            self.svg += 1
            if too_large(at): self.no_icon("is larger than a card")
        if self.svg and name in SVG_HOLDS: self.no_icon(SVG_HOLDS[name])
        if self.svg and SVG_MOVES.search(_plain(at.get("style", ""))): self.no_icon("moves")
        if name in PAGES: self.odd.append(f"<{name}>: a page inside a card is not read (a \"web\" card shows a page)")
        self.odd += [f"<{name} {k}>: a script can change the picture" for k, v in given if k.startswith("on") and v.strip()]
        picture = name in DRAWS and (name != "input" or at.get("type", "").lower() == "image") and (name != "link" or "stylesheet" in at.get("rel", "").lower())
        here = [x for k in DRAWS.get(name, ()) if picture and k in at for x in (srcset(at[k]) if k == "srcset" else [at[k].strip()]) if x]
        if picture and not here and (name in ALWAYS or name == "input"): self.odd.append(f"<{name}>: a picture whose address could not be understood")
        self.got += [*here, *([at["background"].strip()] if at.get("background") else [])]
        for k, v in given:
            if "(" in v and k not in DRAWS.get(name, ()): self.css(v)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "style": self.odd.append("<style/>: a browser reads what follows as css")
        super().handle_startendtag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        self.style = False; self.svg = max(0, self.svg - (tag.rsplit(":", 1)[-1] == "svg"))

    def handle_data(self, data: str) -> None:
        if not self.style: return
        self.css(data)
        if self.svg and SVG_MOVES.search(_plain(data)): self.no_icon("moves")


def pictures_in(markup: str) -> tuple[list[str], list[str]]:
    """(the addresses of the pictures, what could not be understood). "#name" (a gradient, a symbol of the same drawing) and a font are
    no pictures"""
    p = _Markup(); p.feed(markup); p.close()
    if p.tags < len(TAG.findall(COMMENT.sub(" ", markup))): p.odd.append("a picture tag that could not be understood")
    if ODD_COMMENT.search(markup): p.odd.append("a comment that a browser ends earlier than it looks")
    return [r for r in p.got if r and not r.startswith("#") and not FONT.search(r)], p.odd
