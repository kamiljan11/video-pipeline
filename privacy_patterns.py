"""privacy_patterns.py: what a client's data looks like in a line of text (privacy.py, gate privacy.ocr): e-mail, phones, plates, national and tax
numbers with their checksums, written the ways people write them. Which of them count, and patterns of your own country, are
data: style/privacy.json. A value never leaves here whole: mask()."""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SETTINGS = json.loads((ROOT / "style" / "privacy.json").read_text(encoding="utf-8"))  # languages, kinds of data, own patterns

# Patterns run on one OCR line (words joined by single spaces). A number that goes on (an order total, a part number, a time, a
# date, an address on the net) is not a phone: no digit next to the match, and no digit behind punctuation next to it. Punctuation
# after a letter is a label glued to its value ("tel:361234567", "NIP.0004563214"): it does not hide the number
_ND = r"(?<!\d)(?<!\d[/.,:–-])"
_NA = r"(?![\d/]|[.,:–-]\d)"
_S = r"[ –-]?"  # what people put between the groups of a number
_PL = r"(?:\(?(?:\+|00) ?48\)?[ .–-]?|48)?"  # +48, 0048, (+48), or 48 with nothing between
BUILT_IN = {
    "email": re.compile(r"[A-Za-z0-9._%+-]+\s?@\s?[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}"),
    # 361 234 567, 361-234-567, 361.234.567, 361 23 45 67; 36 123 45 67, (36) 123 45 67, (0-36) 123-45-67, 036 1234567
    "phone_pl": re.compile(_ND + _PL + r"(?:[1-9]\d{2}(?:" + _S + r"\d{3}" + _S + r"\d{3}|\.\d{3}\.\d{3}| \d{2} \d{2} \d{2})"
                           + r"|(?:\((?:0[ -]?)?[1-9]\d\) ?|(?:0[ -]?)?[1-9]\d[ /–-])\d{3}" + _S + r"\d{2}" + _S + r"\d{2})" + _NA),
    # 800 0012, 800-0012, +354 800 0012, (+354) 8000012, 3548000012; "800.0012" only right after a label (phone_ok)
    "phone_is": re.compile(_ND + r"(?:\(?(?:\+|00) ?354\)?[ .–-]?|354)?[4-8]\d{2}[ .–-]?\d{4}" + _NA),
    "nip": re.compile(_ND + r"(?:PL ?)?(?:\d{3}[ -]?\d{3}[ -]?\d{2}[ -]?\d{2}|\d{3}[ -]\d{2}[ -]\d{2}[ -]\d{3})" + _NA),
    "pesel": re.compile(_ND + r"\d{6}[ -]?\d{5}" + _NA),
    "kennitala": re.compile(_ND + r"\d{6}" + _S + r"\d{4}" + _NA),
    # Polish: voivodeship letter + 1-2 letters, then 4-5 characters with digits (RZ 12345, KR 7G123, WPI 1A23)
    "plate_pl": re.compile(r"(?<![A-Za-z0-9])([BCDEFGKLNOPRSTWZ][A-Z]{1,2})[ -]?([0-9A-Z]{4,5})(?![A-Za-z0-9])"),
    # Icelandic: two letters, then a letter or digit and two digits (AB 123, AB C12)
    "plate_is": re.compile(r"(?<![A-Za-z0-9])([A-Z]{2})[ -]?([A-Z0-9]\d{2})(?![A-Za-z0-9])"),
}


def patterns(settings: dict) -> dict[str, re.Pattern]:
    """the patterns this checkout looks for: the built-in "kinds" of style/privacy.json and its own "extra" ones"""
    unknown = [k for k in settings["kinds"] if k not in BUILT_IN]
    if unknown: raise SystemExit(f"privacy: style/privacy.json \"kinds\" {unknown}: known are {sorted(BUILT_IN)}")
    return {**{k: BUILT_IN[k] for k in settings["kinds"]}, **{k: re.compile(v) for k, v in settings["extra"].items()}}


RX = patterns(SETTINGS)
CHECKSUMMED = ("nip", "pesel", "kennitala")


def digits(s: str) -> str:
    return "".join(c for c in s if c.isdigit())


def nip_ok(s: str) -> bool:
    d = [int(c) for c in digits(s)]
    if len(d) != 10: return False
    c = sum(w * x for w, x in zip((6, 5, 7, 2, 3, 4, 5, 6, 7), d)) % 11
    return c != 10 and c == d[9]


def pesel_ok(s: str) -> bool:
    d = [int(c) for c in digits(s)]
    if len(d) != 11: return False
    month = (d[2] * 10 + d[3]) % 20
    if not 1 <= month <= 12 or not 1 <= d[4] * 10 + d[5] <= 31: return False
    return (10 - sum(w * x for w, x in zip((1, 3, 7, 9, 1, 3, 7, 9, 1, 3), d)) % 10) % 10 == d[10]


def kennitala_ok(s: str) -> bool:
    d = [int(c) for c in digits(s)]
    if len(d) != 10: return False
    day, month = d[0] * 10 + d[1], d[2] * 10 + d[3]
    if not (1 <= day <= 31 or 41 <= day <= 71) or not 1 <= month <= 12 or d[9] not in (0, 8, 9): return False
    r = 11 - sum(w * x for w, x in zip((3, 2, 7, 6, 5, 4, 3, 2), d)) % 11
    return (0 if r == 11 else r) == d[8]


def plate_pl_ok(m: re.Match) -> bool:
    pre, rest = m.group(1), m.group(2)
    if len(pre) == 2 and len(rest) != 5: return False
    return sum(c.isdigit() for c in rest) >= 2 and rest[-1].isdigit() or sum(c.isdigit() for c in rest) >= 3


def plate_is_ok(m: re.Match) -> bool:
    return m.group(1) not in ("PL", "IS", "OK", "NR", "ID", "TV", "PC", "AI", "UK", "EU", "US")


# an amount or a measure is written like a phone number now and then: money or a unit next to it says which it is
MONEY = r"(?:zł|zl|pln|gr|kr|isk|eur|euro|usd|gbp|chf|€|\$|£)"
UNIT_AFTER = re.compile(rf"(?i)^ ?(?:{MONEY}|%|km|kg|szt|px|[kmgt]?b)(?![^\W\d_])")
MONEY_BEFORE = re.compile(rf"(?i)(?<![^\W\d_]){MONEY}\.? ?$")
PHONE_LABEL = re.compile(r"(?i)(?:\b(?:tel|telefon|kom|komórka|mob|mobile|gsm|sími|simi|farsími|s|phone)|☎|📞|✆)\W{0,3}$")


def phone_ok(m: re.Match) -> bool:
    """not an amount; "800.0012" (one dot, as in a decimal number) only when a label says it is a phone"""
    before, after = m.string[max(0, m.start() - 16):m.start()], m.string[m.end():m.end() + 8]
    if UNIT_AFTER.search(after) or MONEY_BEFORE.search(before): return False
    return m.group(0).count(".") != 1 or bool(PHONE_LABEL.search(before)) or "354" in m.group(0)[:5]


# An id is a match when its checksum holds, or when its label stands right before it: OCR misreads a digit now and then
# (Montserrat "3" read as "5", 2026-12-14), and a misread PESEL under the word "PESEL" is still a PESEL on screen
LABEL = {"nip": re.compile(r"(?i)\bnip\W{0,3}(?:pl ?)?$"), "pesel": re.compile(r"(?i)\bpesel\W{0,3}$"),
         "kennitala": re.compile(r"(?i)\b(?:kennitala|kt)\W{0,3}$")}


def id_ok(kind: str, ok) -> object:
    return lambda m: ok(m.group(0)) or bool(LABEL[kind].search(m.string[max(0, m.start() - 16):m.start()]))


VALID = {"nip": id_ok("nip", nip_ok), "pesel": id_ok("pesel", pesel_ok), "kennitala": id_ok("kennitala", kennitala_ok),
         "plate_pl": plate_pl_ok, "plate_is": plate_is_ok, "phone_pl": phone_ok, "phone_is": phone_ok}


def mask(v: str) -> str:
    """the first and last letter or digit stay, every other one is a star; separators (@ . - space) stay"""
    idx = [i for i, c in enumerate(v) if c.isalnum()]
    keep = {idx[0], idx[-1]} if len(idx) > 3 else set()
    return "".join(c if (not c.isalnum() or i in keep) else "*" for i, c in enumerate(v))


def fold(s: str) -> str:
    """lower case without diacritics (Ł -> l too): a name read by OCR without its accents still matches"""
    s = s.lower().replace("ł", "l").replace("ð", "d").replace("þ", "th").replace("æ", "ae")
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


@dataclass
class Word:
    text: str
    box: tuple[int, int, int, int]  # x, y, w, h in the picture's pixels


@dataclass
class Hit:
    kind: str
    masked: str
    box: tuple[int, int, int, int]


def union(boxes: list[tuple[int, int, int, int]]) -> tuple[int, int, int, int]:
    x0 = min(b[0] for b in boxes); y0 = min(b[1] for b in boxes)
    x1 = max(b[0] + b[2] for b in boxes); y1 = max(b[1] + b[3] for b in boxes)
    return x0, y0, x1 - x0, y1 - y0


# OCR reads a 0 as an O and a 1 as an l, a bar or a bracket now and then ("800 OO12", "36] 234 567", 2026-12-24)
LOOKS_LIKE = str.maketrans("OolI|![]", "00111111")
NUMBER_KINDS = ("phone_pl", "phone_is", "nip", "pesel", "kennitala")


def mend(text: str) -> str:
    """the line with such letters put back to digits, only inside a word that is otherwise a number; the length stays"""
    def word(m: re.Match) -> str:
        w = m.group(0); n = sum(c.isdigit() for c in w)
        return w.translate(LOOKS_LIKE) if n and (n >= 2 or not re.search(r"[|!\[\]]", w)) and not ("[" in w and "]" in w) and re.fullmatch(r"[\dOolI|!\[\]+()./–-]+", w) else w
    return re.sub(r"\S+", word, text)
