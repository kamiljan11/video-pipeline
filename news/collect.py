"""Monthly news collector: aggregator feeds -> candidates -> Google News cross-check.
A candidate counts as CONFIRMED when >=2 distinct reputable publishers cover it."""
import html
import json
import re
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

import month_gate
import paths

if len(sys.argv) != 2 or not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", sys.argv[1]):
    sys.exit("usage: collect.py YYYY-MM")
MONTH = sys.argv[1]
UA = "nowosci-ai-collector"  # honest name, never a browser string (Kamil: no user-agent spoofing)
FEEDS = {"The Rundown AI": "https://www.therundown.ai/feed", "Import AI": "https://jack-clark.net/feed/"}
REPUTABLE = ["Reuters", "Bloomberg", "Associated Press", "AP News", "Financial Times", "The Verge", "TechCrunch", "Ars Technica",
             "WIRED", "CNBC", "The Wall Street Journal", "The New York Times", "Axios", "Fortune", "Business Insider", "Engadget",
             "9to5Google", "9to5Mac", "Android Authority", "Al Jazeera", "Fox Business", "The Information", "Decrypt", "TechRadar",
             "PAP", "Rzeczpospolita", "Bankier.pl", "Puls Biznesu", "Spider's Web", "Business Insider Polska", "Gazeta Prawna"]
STOP = {"the", "a", "an", "of", "to", "in", "on", "for", "and", "with", "is", "are", "its", "it", "new", "how", "why", "what", "this", "that", "from", "by", "at", "as", "be", "your", "you", "will", "can", "now", "ai"}

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    return urllib.request.urlopen(req, timeout=20).read()

def items(xml):
    root = ET.fromstring(xml)
    for it in root.iter("item"):
        yield {k: (it.findtext(k) or "") for k in ("title", "link", "pubDate", "description")} | {"source": it.findtext("source") or ""}

def in_month(pub):
    try: return parsedate_to_datetime(pub).strftime("%Y-%m") == MONTH
    except (TypeError, ValueError): return False

def keywords(title):
    words = re.findall(r"[A-Za-z0-9][A-Za-z0-9.\-']+", html.unescape(title))
    return [w for w in words if w.lower() not in STOP][:6]

def cross_check(title):
    y, m = map(int, MONTH.split("-"))
    nxt = f"{y + (m == 12)}-{(m % 12) + 1:02d}-01"
    q = " ".join(keywords(title)) + f" after:{MONTH}-01 before:{nxt}"
    url = "https://news.google.com/rss/search?hl=en-US&gl=US&ceid=US:en&q=" + urllib.parse.quote(q)
    pubs = {}
    for it in items(get(url)):
        src = it["source"].strip()
        if any(r.lower() == src.lower() for r in REPUTABLE) and src not in pubs:
            pubs[src] = it["link"]
    return q, pubs

cands = []
for name, url in FEEDS.items():
    try:
        for it in items(get(url)):
            if in_month(it["pubDate"]):
                cands.append({"aggregator": name, "title": html.unescape(it["title"]), "link": it["link"], "date": it["pubDate"][:16]})
    except (OSError, ET.ParseError) as e:  # network, HTTP (urllib errors are OSError) or a broken feed
        print("FEED ERROR", name, e, file=sys.stderr)

for c in cands:
    try:
        c["query"], c["publishers"] = cross_check(c["title"])
    except (OSError, ET.ParseError) as e:  # network, HTTP (urllib errors are OSError) or a broken feed
        c["publishers"] = {}; c["error"] = str(e)
    c["status"] = "CONFIRMED" if len(c["publishers"]) >= 2 else ("ONE SOURCE" if c["publishers"] else "UNCONFIRMED")
    time.sleep(1.5)

# stories already covered in an earlier episode stay visible but are marked, never picked again
_hist = month_gate.load_history()
for c in cands:
    rep = month_gate.seen_before({month_gate.norm_url(c["link"])}, c["title"], MONTH, _hist)
    if rep:
        c["status"] = f"REPEAT {rep['month']} {rep['id']}"
paths.COLLECT.mkdir(parents=True, exist_ok=True)
(paths.COLLECT / f"candidates-{MONTH}.json").write_text(json.dumps(cands, ensure_ascii=False, indent=1), encoding="utf-8")
for c in sorted(cands, key=lambda c: -len(c["publishers"])):
    print(f'{c["status"]:11} {len(c["publishers"])} | {c["aggregator"][:10]} | {c["title"][:80]} | {", ".join(list(c["publishers"])[:4])}')
print(len(cands), "candidates;", sum(c["status"] == "CONFIRMED" for c in cands), "confirmed", file=sys.stderr)
