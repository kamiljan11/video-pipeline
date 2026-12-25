#!/usr/bin/env python3
"""review_gate.py: no full render of a film Kamil has not watched as a preview (NOTES_LOG 122).

    python3 review_gate.py <work> <film>      rc 0 = reviewed, 1 = not yet (the reason on stdout)

Kamil 2026-11-15: a preview pops up before the full render, he comments at the pause, then the render. run_v4.sh (long) did
it, run_short.sh did not: shorts 1-3 (2026-12-04/05) went to full render unseen; Kamil 2026-12-05 "czy już zapomniałeś o
tym, żeby otwierać podglądy z możliwością zostawiania komentarzy? przed pełnym renderem?". Now run_short.sh <work> dry
opens review_player.py on the dry film and run_short.sh <work> (full) runs this first.

Passes when review_notes_<film>.json has "done": true (Kamil pressed "Git" or "Wyślij notatki: popraw") and either
- no notes: the cut he saw is the cut now ("edl_sha" saved by the button == the hash of edl_<film>.json without the keys the music
  adds to it), or
- notes: every note carries "fixed": what the editor changed for it (>= 5 chars). The cut changed with the fixes, so it is
  not compared; a fix Kamil should see again = a new dry run and a new review.
A new dry run with another cut starts a new review: review_player.py moves the old notes aside (review_notes_<film>.<sha8>.json),
so notes fixed on an earlier cut never pass a cut Kamil has not seen (pg-review r4).
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

# music/make_beds.py writes these into the EDL after the cut: the dry run is watched with them, the full run asks here before it has
# them. They are no part of "the cut he saw": one short was refused as changed with every overlay the same (2026-12-18)
BEDS_KEYS = ("music", "sfx", "music_source")


def edl_sha(work: Path, film: str) -> str:
    p = work / f"edl_{film}.json"
    if not p.exists():
        return ""
    raw = p.read_bytes()
    try:
        edl = json.loads(raw)
    except ValueError:
        return hashlib.sha256(raw).hexdigest()  # not JSON: another check names the file
    if isinstance(edl, dict):
        edl = {k: v for k, v in edl.items() if k not in BEDS_KEYS}
    return hashlib.sha256(json.dumps(edl, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def open_notes(notes: list[dict]) -> list[dict]:
    """the notes nobody has dealt with yet: no "fixed" that says what was changed (review_player.py takes no "Git" while there is one)"""
    return [n for n in notes if not (isinstance(n.get("fixed"), str) and len(n["fixed"].strip()) >= 5)]


def check(work: Path, film: str) -> tuple[bool, str]:
    nf = work / f"review_notes_{film}.json"
    if not nf.exists():
        return False, f"no preview review: run_short.sh {work} dry opens it (review_player.py), Kamil presses Git"
    try:
        st = json.loads(nf.read_text())
    except ValueError as e:
        return False, f"{nf.name} is not valid JSON ({e})"
    notes = st.get("notes", []) if isinstance(st, dict) else None
    if not (isinstance(notes, list) and all(isinstance(n, dict) for n in notes)):
        return False, f"{nf.name}: \"notes\" is not a list of notes"
    if st.get("done") is not True:
        return False, f"{nf.name}: Kamil has not pressed Git or sent the notes yet ({len(notes)} notes so far)"
    open_ = [f"{n.get('t', 0):.1f} s {str(n.get('text', ''))[:60]!r}" for n in open_notes(notes)]
    if open_:
        return False, f"{len(open_)} of Kamil's notes without \"fixed\": " + "; ".join(open_[:6])
    if not notes and st.get("edl_sha") != edl_sha(work, film):
        return False, "the cut changed since Kamil watched it (edl sha): a new dry run and review"
    return True, f"reviewed: {len(notes)} notes, all fixed" if notes else "reviewed: no notes on this cut"


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: review_gate.py <work> <film>"); return 2
    ok, why = check(Path(argv[0]), argv[1])
    print(("OK " if ok else "FAIL review_gate: ") + why)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
