# ADR-0043 — The dry run cuts the film's pieces at full quality, keyed by the recording's content

Data: 2026-12-09 | Status: przyjete (agent, zadanie A-H z 2026-12-08, punkt B) | Drzwi: dwukierunkowe | Przeglad: 2027-01-09

**Kontekst:** 2026-12-08: 5 full 2K renders of the long failed, each on something the 640 px dry run could not see, and
each full render cut every piece again. Two faults in the piece cache (`render/<film>/segs`): (1) the name held the times,
zoom and face, not the recording, so a recording repaired or replaced under the same path kept its old pieces; (2) the dry
run and the full render share `segs/`, and the dry run's pieces were ultrafast crf 20 under the same names as the full
render's veryfast crf 12: a full render after a dry run could join the dry run's coarse pieces.

**Kryteria:** (1) no stale piece after a recording changes; (2) the full render never joins a lower-quality piece; (3) the
full render does as little as possible after a passed dry run; (4) the dry run stays quick enough to repeat.

| Kryterium (waga %) | A: dry at 640 px, separate `segs_dry/` | B: dry cuts full-quality pieces, name keyed by content + quality | C: whole dry at 2K |
|---|---|---|---|
| No stale piece (30 %) | 2: still no source in the name | 5: `_s<content key>` (ingest_check.content_key) | 2 |
| No coarse piece in a film (30 %) | 5 | 5: only the panel's `--proxy` cuts quick pieces, named `_pv` | 5 |
| Full render does little (25 %) | 1: cuts everything again | 4: joins the dry run's pieces, then stage 2 | 5 |
| Dry stays quick (15 %) | 5 | 4: stage 1 ~2x (60 s of the 2K recording: 6.9 s -> 13.9 s, 193 -> 252 MB) | 1: a full render |
| **Suma wazona** | 3.10 | 4.60 | 3.20 |

**Decyzja:** B. `assemble.py`: `SEG_PROXY` (panel `--proxy` only) picks the quick piece encode, the dry run cuts with the
full render's `SEG_ENC`; every piece name ends `_s<8 hex of the recording's content key>` (+ `_pv` for a preview piece).
Measured in tests/test_assemble_mix.py: dry then full = the same piece files, a preview adds its own, a recording repaired
in place gets a new piece. The dry run's picture stays 640 px (stage 2 scales).

**Nie zrobione (F):** stage-2 windows are still keyed by rough.mkv's size and mtime (chunks.key), and run_v4.sh makes
rough.mkv again each run, so a re-run makes every window again even when one chapter changed. Keying a window by the pieces
it covers is the next step.

Design for F (not built 2026-12-09, why): `chunks.key` would take, for rough.mkv, the names (now content-keyed) and exact
lengths of the pieces the window covers instead of rough.mkv's size+mtime. Two things make that alone not enough: (1) the
frame-for-frame tracks a window also reads (pip/head squares, breakout tiles) name their pieces with rough.mkv's mtime
(`assemble.py` `stamp`, ~line 317), so they are cut again on every run and their files change; they need the same piece
key first. (2) A chapter that changes length moves every later window's times and cards, so only windows before the change
(or after a change of the same length) can be reused. Measured value therefore depends on where corrections land; build it
with a test of "one card changed in chapter 3 -> only its window is made again".

**Koszt cykliczny:** the first run after this change cuts every piece once more (new names); `disk_room.py prune` moves the
old ones off the disk. The panel repo's `tests/test_pipeline_compat.py` names a piece: update it with the new suffix.
