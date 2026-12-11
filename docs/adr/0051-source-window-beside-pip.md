# ADR-0051 — A cited page as a live window beside the PiP circle; the paper cut-out stays the one drawing look

Data: 2026-12-11 | Status: source window: proposed (Kamil judges it at the film "Ile naprawdę kosztuje AI"); drawing look: accepted (Kamil 2026-12-11) | Doors: two-way | Review: after the first long that uses it

**Context:** Kamil 2026-12-11: when a film cites a page, do not cut a small snippet of it (a `panel`/`post` piece with a
`crop` of a screenshot); show the recorded screen of that page with the fact marked, as the monthly AI news does (path 4),
but not full screen: Kamil stays in the corner and the page sits in a window beside him. Separately: explore other drawing
looks than the paper cut-out, without changing the drawing logic, and wire nothing before Kamil picks.

**Options (source):**
- Reuse the news recorder (`news/record.mjs`): refused, `news/` is isolated from the root (ADR-0050, test_isolation).
- A card piece that plays a video inside the card renderer: the cards are drawn frame by frame in Chrome, a `<video>` in
  them does not step with the frame clock.
- **A layer in `assemble.py` under the cards, like the b-roll: the page clip (recorded live by `gfx/source_rec.mjs` with the
  network guard of `webshot.mjs`) in a window drawn once as a still (`<id>.frame.png`), and the window time added to the PiP
  spans, so the existing corner circle with the speaker sits over it.**

**Decision:** the third option, owned by `source_window.py` (geometry, plan check, placement on the cut, the ffmpeg graph,
the EDL guard rules, the clip cache by job key). Plan key `source_windows` (16:9 only; `style/capabilities.json`
`plan.source_windows`: long required, short never). build_edl places, `run_v4.sh` records (`source_window.py record`),
assemble draws. A window is never under a card or b-roll; an entry that cannot be placed stops the film by name.

**Look (explored, not kept):** the same two drawings were restyled in six looks (flat, riso, lino, blueprint, chalk,
line) beside the paper cut-out on comparison boards (`~/Dane/work_long_2026-12-11_koszt-ai/look_boards/`). The code that
drew them (`gfx/look_style.mjs`, `gfx/look_board.mjs`) is in commit 96258bc only: after Kamil's pick it had no user
(pg-review 2026-12-11: gold-plating), so it was removed from the branch before merge.

**Kamil's pick (2026-12-11, after the boards):** "wycinanka raczej działa najlepiej dla mnie": the paper
cut-out stays the one look for every long, short, post and carousel, at full quality ("a nie szedł na jakąś ubogą
wersję wycinanki"). No other look is drawn, and no form may draw a
reduced paper look (fewer drawings, plain shapes) to save time.

**Consequences:** + the source is the real page, marked on the word, the speaker stays on screen; + no change to films
without the key (tests: vertical EDLs, assemble_mix); − a live page can change or block a headless browser: the clip is
cached by job key, a failed recording stops the film by name (`FAILED source_window`), and so does a fact not found on the page (a window
without its marked fact is not a finished clip);
− Playwright video is VP8 at modest quality, the page is drawn at CSS zoom 1.5 to keep text readable.

**Recurring cost:** one headless Chrome recording per window (about the window's length plus ~10 s, network through the
webshot guard), cached by job key, so a re-render records nothing; a page that changes or blocks bots needs a new mark
text or another source (RUNBOOK). No metric yet: the first long that uses it is judged by Kamil (window readable at
1x, fact visible), then this ADR is reviewed.

**Rollback:** remove `source_windows` from the plan (the film renders as before); revert the commit for the code.
