"""Polish block collector: Google News PL (aggregator of Polish outlets) -> candidates -> cross-check.
A candidate is CONFIRMED when >=2 distinct reputable Polish publishers cover the same story in the month."""
import collections
import html
import json
import re
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

import month_gate
import paths

if len(sys.argv) != 2 or not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", sys.argv[1]):
    sys.exit("usage: collect_pl.py YYYY-MM")
MONTH = sys.argv[1]
UA = "nowosci-ai-collector"  # honest name, never a browser string (Kamil: no user-agent spoofing)
y, m = map(int, MONTH.split("-")); NEXT = f"{y + (m == 12)}-{(m % 12) + 1:02d}-01"
QUERIES = ['"sztuczna inteligencja" Polska', '"sztucznej inteligencji" ustawa OR rząd OR ministerstwo', 'AI Polska firmy', 'AI oszustwo OR cyberatak Polska', 'AI praca Polacy']
REPUTABLE = {"Polska Agencja Prasowa SA", "PAP", "Rzeczpospolita", "Business Insider Polska", "Money.pl", "TVN24", "Gazeta Prawna", "Dziennik Gazeta Prawna",
             "Puls Biznesu", "Bankier.pl", "wnp.pl", "XYZ", "Spider's Web", "CyberDefence24", "Polskie Radio 24", "Wprost", "Newsweek", "Onet",
             "Wiadomości Onet", "Forsal", "Interia", "Gazeta.pl", "Next Gazeta.pl", "Prawo.pl", "Telepolis.pl", "Antyweb", "gov.pl", "Infor"}
STOP = {"i", "w", "z", "na", "do", "o", "od", "że", "się", "to", "nie", "jak", "co", "dla", "po", "ze", "a", "ale", "czy", "przez", "jest", "są", "już", "oraz", "tylko", "jej", "jego", "ich", "-", "–", "ai", "sztuczna", "inteligencja", "sztucznej", "inteligencji", "polska", "polski", "polsce"}

def gn(q):
    u = "https://news.google.com/rss/search?hl=pl&gl=PL&ceid=PL:pl&q=" + urllib.parse.quote(f"{q} after:{MONTH}-01 before:{NEXT}")
    x = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=20).read()
    out = []
    for i in ET.fromstring(x).iter("item"):
        src = (i.findtext("source") or "").strip(); t = html.unescape(i.findtext("title") or "")
        t = re.sub(r"\s+-\s+" + re.escape(src) + r"$", "", t)
        out.append({"source": src, "title": t, "link": i.findtext("link") or "", "date": (i.findtext("pubDate") or "")[5:16]})
    return out

def keys(t):
    return [w for w in re.findall(r"[\wąćęłńóśźż.%-]+", t.lower()) if w not in STOP and len(w) > 2][:5]

cands, seen = [], set()
for q in QUERIES:
    for it in gn(q):
        k = it["title"].lower()[:60]
        if k in seen: continue
        seen.add(k); cands.append(it)
    time.sleep(1.5)
cands = [c for c in cands if c["source"] in REPUTABLE or c["source"].endswith("gov.pl")]
for c in cands[:60]:
    try:
        pubs = collections.OrderedDict()
        for it in gn(" ".join(keys(c["title"]))):
            if it["source"] in REPUTABLE and it["source"] not in pubs: pubs[it["source"]] = it["link"]
        c["publishers"] = pubs
    except (OSError, ET.ParseError) as e:  # network, HTTP (urllib errors are OSError) or a broken feed
        c["publishers"] = {}; c["error"] = str(e)
    c["status"] = "CONFIRMED" if len(c["publishers"]) >= 2 else ("ONE SOURCE" if c["publishers"] else "UNCONFIRMED")
    time.sleep(1.5)
cands = [c for c in cands if "status" in c]
# stories already covered in an earlier episode stay visible but are marked, never picked again
_hist = month_gate.load_history()
for c in cands:
    rep = month_gate.seen_before({month_gate.norm_url(c["link"])}, c["title"], MONTH, _hist)
    if rep:
        c["status"] = f"REPEAT {rep['month']} {rep['id']}"
paths.COLLECT.mkdir(parents=True, exist_ok=True)
(paths.COLLECT / f"candidates-pl-{MONTH}.json").write_text(json.dumps(cands, ensure_ascii=False, indent=1), encoding="utf-8")
for c in sorted(cands, key=lambda c: -len(c["publishers"])):
    print(f'{c["status"]:11} {len(c["publishers"])} | {c["date"]} | {c["source"][:16]:16} | {c["title"][:85]} | {", ".join(list(c["publishers"])[:3])}')
print(len(cands), "candidates;", sum(c["status"] == "CONFIRMED" for c in cands), "confirmed", file=sys.stderr)
