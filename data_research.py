#!/usr/bin/env python3
"""The data research step: words that call for data are drawn with real numbers and their sources, not with a drawing.

Kamil 2026-12-14 (dry of the koszt AI long, NOTES_LOG 208): "mowie ile taka osoba zarabia to moglbys zrobic research ...
zamiast rysowac cos bez sensu byle rysowac to pisac jakies liczby oparte na roznych ofertach" and "bramka co robi sobie
research ... na danych prawdziwych i trusted z neta z jakas sensowna liczba badawcza ... przekaze do rysownika". The scene
there was four bars with no number ("źródło 1: podaje -> realnie").

The step, before a scene is drawn:
1. `python3 data_research.py need <plan.json>` lists the thoughts whose words call for data (pay, averages, statistics)
2. the researcher looks the numbers up at the sources themselves and writes <work>/data_research.json:
     {"items": [{"id": "ai_pay", "topic": "...", "found": [{"value": "19 500 zł netto", "what": "średnia z ofert AI/ML, B2B",
       "source": "justjoin.it", "url": "https://...", "period": "2025", "sample": "110 996 ofert", "quote": "<the sentence
       at the source>", "checked": "2026-12-14", "shown": "19,5 tys. zł netto" (optional: the number as the scene writes it)}, ...]}]}
3. the thought takes "data": "<id>" (scene_map.json) and the scene writes each number with its source name
4. scene_map.py fails the film while a thought that calls for data has none, or its scene does not show what was found
   ("data": null + "data_why" for words that only sound like data: "AI zacznie na siebie zarabiać")

  python3 data_research.py need <plan.json>     the thoughts that wait for research (exit 1 while there are any)
  python3 data_research.py check <plan.json>    the research file itself (exit 1 + list)
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

FILE = "data_research.json"
MIN_SOURCES = 2  # findings from this many different sites: one number is an anecdote, two that differ are a range
WHY_MIN = 20  # characters of a "data_why": a reason, not a tick (as own_screen "screen_why")
ROUNDED = 0.05  # "shown" may differ from "value" by this share: 19 500 written as "20 tys." is rounding, 25 is another number
FIELDS = ("value", "what", "source", "url", "period", "quote", "checked")
# words that ask for market data: pay, an average of something countable, statistics, "the sources say"
DATA_CUES = re.compile(
    r"\b(?:średni\w*|przeciętn\w*|median\w*)\s+(?:\w+\s+){0,2}(?:zarobk\w*|płac\w*|pensj\w*|wynagrodze\w*|stawk\w*|cen\w*|koszt\w*)"
    r"|\bile\s+(?:\w+\s+){0,3}zarabia\w*|\bzarobki\s+(?:\w+\s+){0,3}(?:osób|specjalist\w*|pracownik\w*|programist\w*)"
    r"|\bstatystyk\w*|\bwedług\s+(?:danych|GUS\w*)|\bźródła\s+(?:\w+\s+)?podają", re.IGNORECASE)


def load(work: str | Path) -> dict[str, dict]:
    """<work>/data_research.json as {id: item}; no file = no research yet"""
    p = Path(work) / FILE
    if not p.is_file():
        return {}
    try:
        data = json.loads(p.read_text())
    except ValueError as e:
        sys.exit(f"data_research: {p} is not JSON: {e}")
    if not isinstance(data, dict) or not isinstance(data.get("items", []), list):
        sys.exit(f"data_research: {p} must be an object with an \"items\" list")
    bad = [n for n, it in enumerate(data.get("items", []), 1) if not (isinstance(it, dict) and isinstance(it.get("id"), str))]
    if bad:
        sys.exit(f"data_research: {p} item(s) {bad} have no string \"id\"")
    return {it["id"]: it for it in data.get("items", [])}


def _digits(s: str) -> list[str]:
    """the numbers of a text, spaces inside them dropped: "18 000–26 900 zł" -> ["18000", "26900"], "19,5 tys." -> ["19,5"]"""
    return [re.sub(r"[\s  ]", "", m) for m in re.findall(r"\d(?:[\d\s  ,]*\d)?", s)]


UNITS = {"tys": 1_000, "mln": 1_000_000, "mld": 1_000_000_000}
UNIT = r"tys(?:i[aąeę]c\w*)?|mln|milion\w*|mld|miliard\w*"
UNIT_WORD = re.compile(rf"\b({UNIT})\b", re.IGNORECASE)
# a number: thousands apart by one space, a comma only before a decimal ("19 500, 2025 r." is two); not the 2 of "B2B"
NUMBER = re.compile(rf"(?<![^\W_])(?P<n>\d+(?:\s\d{{3}}(?!\d))*(?:,\d+)*)(?:\s*(?P<unit>{UNIT})\b)?", re.IGNORECASE)
YEAR_BEFORE, YEAR_AFTER = re.compile(r"(?:\b(?:w|z|za|od|do|rok|roku)\s|\()$", re.IGNORECASE), re.compile(r"\s*(?:r\.|rok|roku|\))|\s*$", re.IGNORECASE)


def _unit(word: str | None) -> str:
    w = (word or "").lower()
    return "tys" if w.startswith("tys") else "mln" if w.startswith("mil") and "iard" not in w else "mld" if "iard" in w else w


def _written(s: str) -> list[tuple[str, str]]:
    """the numbers of a text, each with its unit: "18–26,9 tys. zł w 2025" -> [("18", "tys"), ("26,9", "tys"), ("2025", "")]"""
    found = [(m, _unit(m["unit"])) for m in NUMBER.finditer(s)]
    out = []
    for k, (m, unit) in enumerate(found):
        if not unit and k + 1 < len(found) and re.fullmatch(r"\s*(?:[-–—]|do)\s*", s[m.end():found[k + 1][0].start()]):
            unit = found[k + 1][1]  # one unit for both ends of a range
        out.append((re.sub(r"\s", "", m["n"]), unit))
    return out


def _shown_numbers(e) -> set[tuple[str, str]]:
    """what a piece writes. A big "20" with its unit on the label beside it ("tys. zł") is 20 thousand; with two different
    units beside it nobody can tell, and it counts as neither"""
    if isinstance(e, str): return set(_written(e))
    parts = list(e.values()) if isinstance(e, dict) else e if isinstance(e, list) else []
    texts = [x for x in parts if isinstance(x, str)]
    beside = {_unit(m[1]) for t in texts if not _written(t) for m in UNIT_WORD.finditer(t)}
    out = {x for p in parts if not isinstance(p, str) for x in _shown_numbers(p)}
    for t in texts:
        alone = not re.search(r"[^\W\d_]", t)  # nothing but the number
        for n, u in _written(t):
            if alone and not u and beside: u = next(iter(beside)) if len(beside) == 1 else "?"
            out.add((n, u))
    return out


def _amounts(s: str) -> list[float]:
    return [float(n.replace(",", ".")) * UNITS.get(unit, 1) for n, unit in _written(s) if n.count(",") <= 1]


def _without_year(s: str) -> str:
    """a year beside the number is no second number: "12 tys. zł w 2025" (2 050 zł and 2050 zł stay)"""
    return re.sub(r"(?<!\d)(?:19|20)\d\d(?!\d)", lambda m: "" if YEAR_BEFORE.search(s[:m.start()]) and YEAR_AFTER.match(s[m.end():]) else m[0], s)


def same_number(value: str, shown: str) -> bool:
    """is every number of "shown" one of "value", written shorter or rounded (19 500 -> 19,5 tys., 20 tys.)?"""
    real, short = _amounts(value), _amounts(shown if _without_year(value) != value else _without_year(shown))
    return bool(short) and all(any(abs(a - b) <= ROUNDED * max(abs(b), 1e-9) for b in real) for a in short)


def item_problems(it: dict) -> list[str]:
    """what a research item lacks to be shown: enough sources, each number with where it stands, a sample"""
    raw = it.get("found", [])
    if not isinstance(raw, list) or not all(isinstance(f, dict) for f in raw):
        return ["\"found\" must be a list of objects (one per source)"]
    out, found = [], list(raw)
    hosts = set()
    for k, f in enumerate(found):
        miss = [x for x in FIELDS if not (isinstance(f.get(x), str) and f[x].strip())]
        if miss:
            out.append(f"finding {k}: no {', '.join(miss)}"); continue
        if f.get("shown") and not same_number(f["value"], str(f["shown"])):
            out.append(f"finding {k}: \"shown\" {f['shown']!r} is not the number of \"value\" {f['value']!r}")
        if not _digits(f["value"]): out.append(f"finding {k}: \"value\" {f['value']!r} carries no number")
        u = urlparse(f["url"])
        if u.scheme != "https" or not u.hostname: out.append(f"finding {k}: \"url\" is not an https address")
        else: hosts.add(u.hostname.removeprefix("www."))
        try: date.fromisoformat(f["checked"])
        except ValueError: out.append(f"finding {k}: \"checked\" = the day the number was read at the source (YYYY-MM-DD)")
    if len(hosts) < MIN_SOURCES:
        out.append(f"{len(hosts)} source site(s), {MIN_SOURCES} needed (one number is an anecdote)")
    if not any(isinstance(f.get("sample"), str) and _digits(f["sample"]) for f in found):
        out.append("no finding states its sample (\"sample\": how many offers / people the number comes from)")
    return out


def _strings(e) -> list[str]:
    """every string a piece writes, one by one (two labels side by side are two texts, not one number)"""
    if isinstance(e, str): return [e]
    if isinstance(e, dict): return [x for v in e.values() for x in _strings(v)]
    if isinstance(e, list): return [x for v in e for x in _strings(v)]
    return []


def not_shown(it: dict, pieces: list[dict]) -> list[str]:
    """the findings whose number or source name the thought's pieces do not write"""
    strings = _strings(pieces)
    low = " ".join(strings).lower()
    seen = {x for p in pieces for x in _shown_numbers(p)}  # whole, with the unit: "500" is not "1500", "20 mln" is not "20 tys."
    out = []
    for f in it.get("found", []):
        if not isinstance(f, dict):
            out.append(f"a finding that is not an object: {f!r}"); continue
        val = f.get("shown") or f.get("value", "")  # "shown": the same number as the scene writes it ("19,5 tys. zł netto")
        nums = _written(str(val))
        if not nums: out.append(f"{val!r} holds no number to look for")
        elif not all(n in seen for n in nums): out.append(f"{val!r} is not written")
        elif str(f.get("source", "")).lower() not in low: out.append(f"{val!r} stands without its source {f.get('source')!r}")
    return out


def thought_problem(tag: str, b: dict, els: dict, said: str, research: dict[str, dict]) -> str | None:
    """a thought whose words call for data: its research item, complete, and every finding written with its source"""
    cue = DATA_CUES.search(said)
    did = b.get("data")
    if did is None:
        if not cue or (isinstance(b.get("data_why"), str) and len(b["data_why"].strip()) >= WHY_MIN):
            return None
        return (f"{tag}: the words call for data ({cue.group(0)!r}): research real numbers first (data_research.py: the step, "
                f"<work>/{FILE}), then \"data\": \"<id>\" and write each number with its source in the scene; or \"data\": null + "
                f"\"data_why\" (the words only sound like data)")
    it = research.get(did) if isinstance(did, str) else None
    if it is None:
        return f"{tag}: \"data\": {did!r} is not an item of {FILE}"
    if bad := item_problems(it):
        return f"{tag}: research {did!r} is not finished: {'; '.join(bad)}"
    if miss := not_shown(it, [els[p] for p in b.get("pieces", []) if p in els]):
        return f"{tag}: the scene does not show what research {did!r} found: {'; '.join(miss)} (the number and its source name on a piece of this thought)"
    return None


def main(argv: list[str]) -> int:
    if len(argv) != 3 or argv[1] not in ("need", "check"):
        print(__doc__, file=sys.stderr); return 2
    plan_p = Path(argv[2]); d = plan_p.parent
    plan = json.loads(plan_p.read_text())
    research = load(d)
    if argv[1] == "check":
        bad = [f"{i}: {p}" for i, it in research.items() for p in item_problems(it)]
        for b in bad: print("data_research:", b)
        print(f"data_research: {len(research)} items, {len(bad)} problems")
        return 1 if bad else 0
    import scene_map
    smap = json.loads((d / plan["scene_map"]).read_text())
    words = scene_map.word_texts(json.loads((d / plan["words"]).read_text()))
    n = 0
    for k, b in enumerate(smap.get("thoughts", [])):
        w = b.get("w")
        if not (isinstance(w, list) and len(w) == 2) or b.get("data") is not None or b.get("data_why"):
            continue
        said = "".join(words[w[0]:w[1] + 1])
        if cue := DATA_CUES.search(said):
            n += 1; print(f"data_research: thought {k} (w {w}, card {b.get('card')}): {cue.group(0)!r} in \"{said.strip()[:160]}\"")
    print(f"data_research: {n} thought(s) wait for research")
    return 1 if n else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
