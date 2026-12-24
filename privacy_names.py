"""privacy_names.py: whose name may not be read on a picture (privacy.py, gate privacy.ocr): the names of the film's own list, and with no list
any person: a capitalised first name of style/first_names_pl.txt beside another capitalised word, a surname by its ending, an
Icelandic patronym. So no client data has to be copied to disk for the gate. style/privacy_allow.txt and plan "privacy_allow" say
who may be read."""
from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from privacy_patterns import ROOT, SETTINGS, Hit, Word, fold, mask, union

FIRST_NAMES = ROOT / "style" / SETTINGS["first_names"]  # one name a line; the file here: the PESEL register (dane.gov.pl, CC0)
ALLOW_FILE = ROOT / "style" / "privacy_allow.txt"     # name-like phrases that are never a client ("Kamil Jan", brands)

NONE_RX = re.compile(r"#\s*none:\s*(.{10,})", re.IGNORECASE)  # an empty list on purpose: "# none: <why there are no names>"


def load_names(path: Path | None) -> list[str]:
    if path is None or not path.is_file(): return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        n = " ".join(line.split())
        if n and not n.startswith("#") and len(fold(n)) >= 3: out.append(n)
    return out


def people_problem(people: People | None) -> str:
    """the first-name list is the only check of a name that is on no client list: without it, or with no name in it, nothing reads names"""
    if people and people.first: return ""
    where = FIRST_NAMES.relative_to(ROOT)
    return (f"{f'no first-name list {where}' if people is None else f'{where} has no name in it'}: a client's name on a capture "
            "could not be found (rebuild it: the file's header says how)")


def names_problem(path: Path) -> str:
    """"" when the film's client list is there: names, or none on purpose with a reason. A missing list is a failure, not a
    quiet "names not checked": a capture with a client's name must not pass because the list was absent"""
    if not path.is_file():
        return (f"no client list {path.name} in the work folder: write it (one client name per line, kept out of git) or an "
                "explicit empty list with one line \"# none: <why no names can be on the captures>\"")
    if load_names(path) or any(NONE_RX.match(ln.strip()) for ln in path.read_text(encoding="utf-8").splitlines()): return ""
    return f"{path.name} has no names and no \"# none: <reason>\" line (at least 10 characters of reason)"


@dataclass
class People:
    """a client's name with no client list (no client data has to be copied to disk for the gate): a capitalised first name of
    the list next to another capitalised word (Jan Kowalski, Kowalski Jan)"""
    first: frozenset[str]
    allow: frozenset[str]
    why: dict[str, str] = field(default_factory=dict)  # allowed phrase -> the plan's reason ("" = style/privacy_allow.txt)
    let: set[str] = field(default_factory=set)  # allowed phrases that were read on a capture: the report names them


def load_people(first_file: Path = FIRST_NAMES, allow_file: Path = ALLOW_FILE,
                extra: Mapping[str, str] | None = None) -> People | None:
    """extra = the plan's own allowed names -> why. None when the first-name list is missing: then a film with captures fails
    (names_problem), never passes unread"""
    if not first_file.is_file(): return None
    first = frozenset(fold(ln.strip()) for ln in first_file.read_text(encoding="utf-8").splitlines()
                      if ln.strip() and not ln.startswith("#"))
    allow = [ln for ln in (allow_file.read_text(encoding="utf-8").splitlines() if allow_file.is_file() else []) if not ln.startswith("#")]
    why = {" ".join(fold(x).split()): w for x, w in (*((ln, "") for ln in allow), *(extra or {}).items()) if x.strip()}
    return People(first, frozenset(why), why)


def _cap(w: str) -> bool:
    """a name as written: Kowalski, Kowalska-Nowak, or all capitals of >= 4 letters (KOWALSKI in an app table; "ZAL", "AI"
    are acronyms or OCR noise: "AI i z AI" was read as "Ali ZAL")"""
    parts = w.split("-")
    return all(len(x) >= 2 and x.isalpha() and ((x.isupper() and len(x) >= 4) or (x[0].isupper() and x[1:].islower()))
               for x in parts)


SURNAME_END = re.compile(r"(?:ski|ska|cki|cka|dzki|dzka|wicz|czyk|czak|szyn)$")  # Kowalski J., Nowacka A.
PATRONYM = re.compile(r"(?:sson|ason|arson|dottir)$")  # Icelandic surnames (folded): Jónsson, Gíslason, Arnarson, Ólafsdóttir;
# their first names are not on a Polish list. Not bare -son and >= 7 letters: "Person", "Reason", "Lesson" are words


def _first(w: str, people: People) -> bool:
    """a first name of the register, also one half of a double name (Anna-Maria)"""
    return any(fold(x) in people.first for x in w.split("-"))


def person_hits(words: list[Word], people: People) -> list[Hit]:
    """two capitalised words side by side with no punctuation between them, one a first name of the register, not on the allow
    list. First name first is tried before surname first ("Wizyta Jan Kowalski" is one hit, on "Jan Kowalski")"""
    clean = [w.text.strip(".,:;!?()[]\"'„”") for w in words]
    joined = [not re.search(r"[,:;!?()]$", w.text) for w in words]  # "Autor: Kamil" is a label and a value, not one name
    used: set[int] = set(); out: list[Hit] = []
    for name_first in (True, False):
        for i in range(len(words) - 1):
            a, b = clean[i], clean[i + 1]
            patro = name_first and len(b) >= 7 and bool(PATRONYM.search(fold(b)))
            # JAN: a short caps first name; JÓN JÓNSSON: a short caps word before a patronym
            ok = [_cap(x) or (x.isupper() and len(x) >= 3 and (_first(x, people) or (x is a and patro))) for x in (a, b)]
            # both words >= 3 letters: a 2-letter surname is rare, 2-letter OCR noise on a transition frame is not ("Me LILLY")
            if i in used or i + 1 in used or not joined[i] or not all(ok) or min(len(a), len(b)) < 3: continue
            if not (_first(a if name_first else b, people) or patro): continue
            used |= {i, i + 1}
            if (phrase := f"{fold(a)} {fold(b)}") in people.allow: people.let.add(phrase)
            else:
                out.append(Hit("person_name", mask(f"{a} {b}"), union([words[i].box, words[i + 1].box])))
    for i in range(len(words) - 1):  # "Kowalski J.", "Guðmundsson J.": a surname by its ending, then an initial
        a, b = clean[i], words[i + 1].text
        sur = SURNAME_END.search(fold(a)) or (len(a) >= 7 and PATRONYM.search(fold(a)))
        if i in used or not _cap(a) or not sur or not re.fullmatch(r"[A-ZĄĆĘŁŃÓŚŹŻÁÐÉÍÚÝÞÆÖ]\.,?", b): continue
        if (phrase := f"{fold(a)} {fold(b[0])}") in people.allow: people.let.add(phrase)
        else:
            out.append(Hit("person_name", mask(f"{a} {b[0]}."), union([words[i].box, words[i + 1].box])))
    return out
