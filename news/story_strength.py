"""How strong each story of the episode is, measured the same way for every story (Kamil 2026-12-11: "upewnij się,
że logikę, co znaczy mocne, realnie masz").

Why not the collector's number: the collector searches Google News with the newsletter's headline ("Anthropic pulls
off the biggest IPO ever"), which finds few articles, so big stories came out weak. Here every story segment carries a
plain `query` (company + event, written once by the editor, data in script.json) and is counted again:
    reputable publishers in the month (blocks.strength: wire agencies and papers of record x2)
    -> rel = score / strongest story of the same pool (Poland / world) -> tier glowny / sredni / krotki
Segments without a query (round-ups, the outlook, the wrap-up) are editorial: tier "redakcja", no time target.
    python3 story_strength.py <script.json> <YYYY-MM>    # writes segment["strength"], prints the table
    python3 story_strength.py check <script.json>        # B3: exit 1 when a segment is neither measured nor editorial
"""
import html
import json
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

import blocks

WORLD = {"Reuters", "Bloomberg", "Associated Press", "AP News", "Financial Times", "The Verge", "TechCrunch", "Ars Technica",
         "WIRED", "CNBC", "The Wall Street Journal", "The New York Times", "Axios", "Fortune", "Business Insider", "Engadget",
         "9to5Google", "9to5Mac", "Android Authority", "Al Jazeera", "Fox Business", "The Information", "Decrypt", "TechRadar"}
POLAND = {"Polska Agencja Prasowa SA", "PAP", "Rzeczpospolita", "Business Insider Polska", "Money.pl", "TVN24", "Gazeta Prawna",
          "Dziennik Gazeta Prawna", "Puls Biznesu", "Bankier.pl", "wnp.pl", "XYZ", "Spider's Web", "CyberDefence24",
          "Polskie Radio 24", "Wprost", "Newsweek", "Onet", "Wiadomości Onet", "Forsal", "Interia", "Gazeta.pl",
          "Next Gazeta.pl", "Prawo.pl", "Telepolis.pl", "Antyweb", "gov.pl", "Infor"}
PAUSE = 1.5  # seconds between Google News requests


def month_range(month):
    y, m = map(int, month.split("-"))
    return f"{month}-01", f"{y + (m == 12)}-{(m % 12) + 1:02d}-01"


def search(query, month, polish):
    start, end = month_range(month)
    ed = "hl=pl&gl=PL&ceid=PL:pl" if polish else "hl=en-US&gl=US&ceid=US:en"
    url = f"https://news.google.com/rss/search?{ed}&q=" + urllib.parse.quote(f"{query} after:{start} before:{end}")
    req = urllib.request.Request(url, headers={"User-Agent": "nowosci-ai-collector"})
    root = ET.fromstring(urllib.request.urlopen(req, timeout=20).read())
    return [(html.unescape(it.findtext("source") or "").strip(), it.findtext("link") or "") for it in root.iter("item")]


def reputable(hits, polish):
    names = {n.lower(): n for n in (POLAND if polish else WORLD)}
    out = {}
    for src, link in hits:
        name = names.get(src.lower())
        if name and name not in out:
            out[name] = link
    return out


def measure(segments, month, fetch=search):
    """Adds segment["strength"] = {query, pool, publishers, score, rel, tier} to every segment with a query."""
    rated = []
    for seg in segments:
        q = seg.get("query")
        if not q:
            seg["strength"] = {"tier": "redakcja"}
            continue
        polish = seg["id"].startswith("p") or seg.get("pool") == "pl"
        old = seg.get("strength") or {}
        if old.get("query") == q and "publishers" in old:
            pubs = old["publishers"]  # measured before with the same query: Google News limits requests, do not ask twice
        else:
            try:
                pubs = reputable(fetch(q, month, polish), polish)
            except OSError as e:  # HTTP 429 and the like: keep the old count, say so, never retry around the limit
                print(f"{seg['id']}: not measured ({e}); kept {len(old.get('publishers', {}))} publishers", file=sys.stderr)
                pubs = old.get("publishers", {}) if old.get("query") else {}
            if fetch is search:
                time.sleep(PAUSE)
        story = {"title": seg["id"], "publishers": pubs, **({"source": "pl"} if polish else {"aggregator": "x"})}
        rated.append((seg, story))
    blocks.rate([s for _, s in rated])
    for seg, s in rated:
        seg["strength"] = {"query": seg["query"], "pool": blocks.pool(s), "publishers": s["publishers"],
                           "score": s["score"], "rel": s["rel"], "tier": seg.get("tier_by_editor") or s["tier"]}
    return segments


def problems(segments):
    """B3: every segment is either measured with its current query and found in the press, or editorial with a reason."""
    out = []
    for seg in segments:
        q, st, why = seg.get("query"), seg.get("strength") or {}, str(seg.get("editorial", "")).strip()
        if not q and not why:
            out.append(f"{seg['id']}: no query and no editorial reason (round-up, standing point, outlook?)")
        elif q and why:
            out.append(f"{seg['id']}: both a query and an editorial reason, pick one")
        elif q and st.get("query") != q:
            out.append(f"{seg['id']}: not measured with its current query (run story_strength.py)")
        elif q and not st.get("publishers"):
            out.append(f"{seg['id']}: 0 reputable publishers for \"{q}\": a better query, or a story too weak to air")
    return out


def main():
    if sys.argv[1] == "check":
        segs = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))["segments"]
        probs = problems(segs)
        for p in probs:
            print("FAIL", p)
        print(f"B3 {'OK' if not probs else 'FAILED'}: {len(segs)} segments")
        sys.exit(1 if probs else 0)
    path, month = Path(sys.argv[1]), sys.argv[2]
    script = json.loads(path.read_text(encoding="utf-8"))
    measure(script["segments"], month)
    tmp = path.with_suffix(".tmp")  # the voice job reads script.json between segments: never let it see half a file
    tmp.write_text(json.dumps(script, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)
    for seg in script["segments"]:
        st = seg["strength"]
        if st["tier"] == "redakcja":
            print(f"{seg['id']:20} redakcja")
        else:
            print(f"{seg['id']:20} {st['score']:3} {st['rel']:4.2f} {st['tier']:7} {', '.join(list(st['publishers'])[:6])}")


if __name__ == "__main__":
    main()
