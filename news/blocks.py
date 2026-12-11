"""Topic blocks that grow with the news, not a fixed list (Kamil 2026-12-11: "kategorie też się mogą rozwijać",
a strong story must never be dropped because it fits no box).

Order of work each month:
  1. rank   every candidate by strength, blind to blocks: reputable publishers carrying it, wire agencies and papers of
            record x2, divided by the strongest story of its own pool (Poland / world) -> rel 0..1 -> tier:
            glowny >= 0.6 (60-100 s), sredni >= 0.3 (30-50 s), krotki (10-20 s, the "W skrócie" round);
  2. pick   the top N stories;
  3. assign each picked story to a block by keywords; strong stories that fit none and share a topic word OPEN A NEW
            BLOCK by themselves (November: "Roboty" from Amazon Ring + Meta humanoid + Amazon home robot); a lone one
            stays "unplaced" and is never dropped from the pick;
  4. record which blocks were used this month (blocks.json in ~/Dane/nowosci-ai): blocks used often stay,
            blocks unused for DORMANT_AFTER months are reported as dormant (kept, not deleted).

    python3 blocks.py plan collect/candidates-2026-11.json collect/candidates-pl-2026-11.json --month 2026-11 [--top 25]
    python3 blocks.py gate <same files> --month 2026-11 --top 30   # B2: exit 1 if an unplaced story has no note
    python3 blocks.py add <id> "<Name>" kw1,kw2,...      # accept a new block (after a NEW candidate appeared)
The block list is data (blocks.json), not code: the editor adds or merges blocks there.
"""
import json
import re
import sys
from pathlib import Path

import paths

REGISTRY = paths.REGISTRY
DORMANT_AFTER = 3  # months without a story

SEED = {"blocks": [
    {"id": "polska", "name": "Polska", "keywords": [], "months": []},
    {"id": "pieniadze", "name": "Pieniądze", "keywords": ["ipo", "giełd", "nasdaq", "stock", "shares", "akcj", "earnings",
                                                          "revenue", "przychod", "valuation", "wycen", "invest", "funding", "ceo", "nvidia", "huang"], "months": []},
    {"id": "modele", "name": "Modele", "keywords": ["model", "gpt", "claude", "gemini", "llm", "mythos", "fable", "deepseek",
                                                    "benchmark", "openrouter"], "months": []},
    {"id": "dla-kazdego", "name": "Dla każdego", "keywords": ["chatgpt", "app", "aplikac", "voice", "głos", "images", "gif",
                                                              "wallet", "phone", "telefon", "feature", "funkcj"], "months": []},
    {"id": "bezpieczenstwo", "name": "Bezpieczeństwo", "keywords": ["attack", "atak", "hack", "fbi", "cyber", "breach", "scam",
                                                                    "oszust", "deepfake", "malware", "lawsuit", "pozew"], "months": []},
    {"id": "prawo", "name": "Prawo", "keywords": ["ai act", "regulat", "law", "ustaw", "court", "sąd", "wyrok", "komisj",
                                                  "omnibus", "rząd", "government"], "months": []},
]}


def load(path=REGISTRY):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else json.loads(json.dumps(SEED))


def save(reg, path=REGISTRY):
    paths.write_json(path, reg)


# Wire agencies and papers of record carry more weight: their story was checked by an editor before it ran.
HEAVY = {"reuters", "associated press", "ap news", "bloomberg", "financial times", "the wall street journal",
         "the new york times", "pap", "polska agencja prasowa sa", "rzeczpospolita"}
HEAVY_WEIGHT = 2

# Air time by tier (Kamil 2026-12-11: stronger = longer on screen and in words, weaker but still meaningful = quick).
# rel = story score / strongest story in its own pool (Poland or world), so the two pools compare fairly.
TIERS = (("glowny", 0.6), ("sredni", 0.3), ("krotki", 0.0))
TIER_SECONDS = {"glowny": (60, 100), "sredni": (30, 50), "krotki": (10, 20)}
TIER_NAME = {"glowny": "główny: pełny ekran, kontekst, wniosek", "sredni": "średni: ekran i 2-3 zdania",
             "krotki": "krótki: runda „W skrócie”, jedno zdanie i jeden ekran"}


def publishers(story):
    """{publisher: url} as collect.py writes it; also accepts a list of {publisher: url} or a bare count."""
    p = story.get("publishers") or {}
    if isinstance(p, list):  # [{publisher: url}, ...] or [publisher, ...]
        out = {}
        for i, d in enumerate(p):
            out.update(d if isinstance(d, dict) else {f"{d}#{i}": ""})
        return out
    return p if isinstance(p, dict) else {}


def strength(story):
    """How strong a story is: reputable publishers carrying it, agencies and papers of record counting double."""
    p = story.get("publishers") or 0
    if isinstance(p, int):
        return p
    return sum(HEAVY_WEIGHT if name.lower() in HEAVY else 1 for name in publishers(story))


def pool(story):
    return "pl" if story.get("source") and not story.get("aggregator") else "world"


def rate(stories):
    """Set score, rel (score / best in the same pool) and tier on every story; an editor's tier stays."""
    best = {}
    for s in stories:
        best[pool(s)] = max(best.get(pool(s), 0), strength(s))
    for s in stories:
        s["score"] = strength(s)
        s["rel"] = round(s["score"] / best[pool(s)], 2) if best[pool(s)] else 0.0
        if not s.get("tier_by_editor"):
            s["tier"] = next(t for t, floor in TIERS if s["rel"] >= floor)
    return stories


def assign(story, reg):
    """Best block by keyword hits in the title; None when no block fits.
    Stories from the Polish collector (collect_pl.py writes "source", not "aggregator") go to the Polish block,
    whatever their topic: we talk to Poles, Poland comes first (STYLE.md)."""
    if story.get("source") and not story.get("aggregator"):
        return "polska"
    title = story.get("title", "").lower()
    best, hits = None, 0
    for b in reg["blocks"]:
        n = sum(1 for k in b["keywords"] if re.search(r"(?<!\w)" + re.escape(k), title))
        if n > hits:
            best, hits = b["id"], n
    return best


STOP = {"build", "turns", "makes", "hits ", "shuts", "about", "after", "their", "which", "where", "sztuc", "intel",
        "polsk", "może ", "nowy ", "firmy", "inacz", "zmien"}
NAMES = {"robot": "Roboty", "humanoid": "Roboty", "outag": "Awarie", "praca": "Praca", "rynek": "Praca", "zdrow": "Zdrowie",
         "szkoł": "Edukacja", "educa": "Edukacja", "chip": "Chipy", "energ": "Energia"}
AUTO_MIN_STORIES = 2   # a new block needs at least two unplaced stories sharing a stem...
AUTO_MIN_STRENGTH = 6  # ...carried together by at least this many publishers


def words(title):
    """Lower-case content words of a title (names, written capitalised, are not topics: "Amazon" is no block)."""
    return [w.lower() for w in re.findall(r"(?<![\w-])[a-ząćęłńóśźż]{5,}", title)]


def stem(word: str) -> str:
    return word[:5]


def plan(stories, reg, month, top=25):
    """Strongest stories first; blocks follow the stories. Returns {blocks: {id: [stories]}, new: [stories], dormant: [ids]}."""
    live = rate([s for s in stories if not str(s.get("status", "")).startswith("REPEAT")])
    picked = sorted(live, key=lambda s: (s["rel"], s["score"]), reverse=True)[:top]
    out = {"blocks": {}, "new": [], "dormant": []}
    for s in picked:
        b = assign(s, reg)
        if b:
            out["blocks"].setdefault(b, []).append(s)
        else:
            out["new"].append(s)
    # stems shared by unplaced strong stories become new blocks by themselves (Kamil: "sam powinieneś dodawać")
    groups = {}
    for st in out["new"]:
        for w in {stem(w) for w in words(st.get("title", ""))} - STOP:
            groups.setdefault(w, []).append(st)
    out["created"] = []
    for w, ss in sorted(groups.items(), key=lambda kv: -sum(strength(x) for x in kv[1])):
        ss = [x for x in ss if x in out["new"]]
        if len(ss) >= AUTO_MIN_STORIES and sum(strength(x) for x in ss) >= AUTO_MIN_STRENGTH:
            name = NAMES.get(w) or w.capitalize()
            bid = name.lower()
            if not any(b["id"] == bid for b in reg["blocks"]):
                reg["blocks"].append({"id": bid, "name": name, "keywords": [w], "months": [], "auto": month})
                out["created"].append(bid)
            else:
                next(b for b in reg["blocks"] if b["id"] == bid)["keywords"].append(w)
            out["blocks"].setdefault(bid, []).extend(ss)
            out["new"] = [x for x in out["new"] if x not in ss]
    used = set(out["blocks"])
    for b in reg["blocks"]:
        recent = [m for m in b["months"] if m < month][-DORMANT_AFTER:]
        if b["id"] not in used and b["months"] and len(recent) and _months_between(recent[-1], month) > DORMANT_AFTER:
            out["dormant"].append(b["id"])
    return out


NOTES = paths.NOTES  # one notebook for every episode folder


def undecided(unplaced, notes, month):
    """B2: picked stories that fit no block and have no note deciding about them this month (ref = story title).
    A strong story may stay out of the episode or be placed by hand, but never silently."""
    decided = {n.get("ref") for n in notes if n.get("month") == month}
    return [s for s in unplaced if s["title"] not in decided]


def read_notes(path=NOTES):
    if not path.exists():
        return []
    out = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError as e:  # a torn append: name the line so it can be fixed by hand
            raise SystemExit(f"{path}:{n}: not JSON ({e.msg}); fix or remove that line") from e
    return out


def _months_between(a, b):
    ya, ma = map(int, a.split("-"))
    yb, mb = map(int, b.split("-"))
    return (yb - ya) * 12 + mb - ma


def record(out, reg, month):
    for b in reg["blocks"]:
        if b["id"] in out["blocks"] and month not in b["months"]:
            b["months"].append(month)
    return reg


def add(reg, bid, name, keywords):
    if any(b["id"] == bid for b in reg["blocks"]):
        raise ValueError(f"block {bid} exists")
    reg["blocks"].append({"id": bid, "name": name, "keywords": [k.strip().lower() for k in keywords if k.strip()], "months": []})
    return reg


def main(argv):
    reg = load()
    if argv[0] == "add":
        save(add(reg, argv[1], argv[2], argv[3].split(",")))
        print("added", argv[1])
        return
    files = [a for a in argv[1:] if a.endswith(".json")]
    month = argv[argv.index("--month") + 1]
    top = int(argv[argv.index("--top") + 1]) if "--top" in argv else 25
    stories = [s for f in files for s in json.loads(Path(f).read_text(encoding="utf-8"))]
    out = plan(stories, reg, month, top)
    for bid, ss in out["blocks"].items():
        print(f"== {bid} ({len(ss)})")
        for s in ss:
            print(f"   {strength(s):>2} {s.get('rel', 0):.2f} {s.get('tier', ''):7} {s['title'][:90]}")
    if out["created"]:
        print("new blocks created this month:", out["created"], "(saved with --record; rename or merge in blocks.json)")
    if out["new"]:
        print(f"== UNPLACED ({len(out['new'])} stories, too few to open a block; place by hand if picked)")
        for s in out["new"]:
            print(f"   {strength(s):>2} {s.get('rel', 0):.2f} {s.get('tier', ''):7} {s['title'][:90]}")
    if out["dormant"]:
        print("dormant blocks (no story for", DORMANT_AFTER, "months):", out["dormant"])
    if argv[0] == "gate":
        left = undecided(out["new"], read_notes(), month)
        for st in left:
            print(f"FAIL no decision for unplaced story: {st['title']} -> dashboard_data.note(kind, why, month, ref=title)")
        print(f"B2 {'OK' if not left else 'FAILED'}: {len(out['new'])} unplaced, {len(left)} without a decision")
        sys.exit(1 if left else 0)
    if "--record" in argv:
        save(record(out, reg, month))
        print("recorded", month)


if __name__ == "__main__":
    main(sys.argv[1:])
