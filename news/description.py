"""YouTube description from the episode data: chapters (from the cut) and the sources, grouped by block and story.

    python3 description.py   # writes opis-youtube.txt (chapters + the most trusted link per story)
                             #    and komentarz-zrodla.txt (pinned comment: every link for every story)

All links do not fit: November had 49 links = 7000 characters, the description takes 5000, a comment 10000.
The first url of a story is its most trusted source (STYLE.md), so that one goes into the description.

Sources live in script.json, per story ("sources": [url, ...], "block": "Polska"); the header is the text above
the "ROZDZIAŁY" line in opis-youtube.txt. YouTube allows 5000 characters: the script fails loudly above that.
"""
import json
import sys

import months
import paths

ROOT = paths.EPISODE  # episode folder (ADR-0050)
LIMIT = 5000           # YouTube description
COMMENT_LIMIT = 10000  # YouTube comment
GAP_S = 0.5  # build.sh: pause between segments


def story_title(seg):
    if seg.get("card", {}).get("title"):
        return seg["card"]["title"]
    return seg["text"].split(".")[0][:70]


def stamp(t):
    t = int(t)
    return f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60}:{t % 60:02d}"


def chapters(segs, meta, month):
    """One chapter per block, at the first story of the block; the intro starts at 0:00."""
    out, t, seen = [("0:00", f"Intro: najgorętsze tematy {months.genitive(month)}")], 0.0, set()
    for s in segs:
        b = s.get("block")
        if b and b not in seen:
            seen.add(b)
            out.append((stamp(t), b))
        if s["id"] == "17-koniec":
            out.append((stamp(t), "Zakończenie"))
        t += meta[s["id"]]["seconds"] + GAP_S
    return out


def sources(segs, every=True):
    lines, block = [], None
    for s in segs:
        if not s.get("sources"):
            continue
        if s["block"] != block:
            block = s["block"]
            lines += ["", block.upper()]
        if every:
            lines.append(f"{story_title(s)}:")
            lines += [f"  {u}" for u in s["sources"]]
        else:
            lines.append(f"{story_title(s)}: {s['sources'][0]}")
            if s.get("url") and s["url"] != s["sources"][0]:  # the page on screen, so the viewer can find it
                lines.append(f"  na ekranie: {s['url']}")
    return lines


def build(script, meta, header):
    segs = script["segments"]
    body = [header.rstrip(), "", "ROZDZIAŁY"]
    body += [f"{a} {b}" for a, b in chapters(segs, meta, script["month"])] if meta else ["(po montażu)"]
    body += ["", "ŹRÓDŁA (główne; wszystkie linki do każdego newsa w przypiętym komentarzu)"] + sources(segs, every=False)
    return "\n".join(body) + "\n"


def comment(script):
    return "\n".join(["Wszystkie źródła z odcinka, news po newsie:"] + sources(script["segments"])) + "\n"


def main():
    script = json.loads((ROOT / "script.json").read_text(encoding="utf-8"))
    mp = ROOT / "video/meta.json"
    meta = json.loads(mp.read_text(encoding="utf-8")) if mp.exists() else None
    if meta and not all(s["id"] in meta for s in script["segments"]):
        meta = None
    opis = ROOT / "opis-youtube.txt"
    header = opis.read_text(encoding="utf-8").split("ROZDZIAŁY")[0]
    text = build(script, meta, header)
    opis.write_text(text, encoding="utf-8")
    com = comment(script)
    (ROOT / "komentarz-zrodla.txt").write_text(com, encoding="utf-8")
    print(f"opis-youtube.txt: {len(text)} chars (limit {LIMIT}), chapters: {'yes' if meta else 'after the cut'}")
    print(f"komentarz-zrodla.txt: {len(com)} chars (limit {COMMENT_LIMIT})")
    if len(text) > LIMIT or len(com) > COMMENT_LIMIT:
        sys.exit("too long for YouTube")


if __name__ == "__main__":
    main()
