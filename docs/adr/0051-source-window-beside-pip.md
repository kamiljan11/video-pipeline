# ADR-0051 — A cited page as a live window beside the PiP circle, and the drawing look as one token

Data: 2026-12-11 | Status: proposed (Kamil decides at the film "Ile naprawdę kosztuje AI") | Doors: two-way | Review: after the first long that uses it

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

**Look:** `gfx/look_style.mjs` `lookSvg(svg, look)`: the same drawing restyled (flat, riso, lino, blueprint, chalk, line);
`'paper'` = `paperSvg` byte for byte and the only look with `picked: true`. `gfx/look_board.mjs` draws the comparison boards.
No renderer imports `look_style.mjs` until Kamil picks a look.

**Kamil's pick (2026-12-11, after the boards `gfx/look_board.mjs`):** "wycinanka raczej działa najlepiej dla mnie": the paper
cut-out stays the one look for every long, short, post and carousel, at full quality ("a nie szedł na jakąś ubogą
wersję wycinanki"). The other looks stay as data on the board only; a film never uses them, and no form may draw a
reduced paper look (fewer drawings, plain shapes) to save time.

**Consequences:** + the source is the real page, marked on the word, the speaker stays on screen; + no change to films
without the key (tests: vertical EDLs, assemble_mix); − a live page can change or block a headless browser: the clip is
cached by job key, a failed recording stops the film by name (`FAILED source_window`), the mark not found is a WARN line;
− Playwright video is VP8 at modest quality, the page is drawn at CSS zoom 1.5 to keep text readable.

**Rollback:** remove `source_windows` from the plan (the film renders as before); revert the commit for the code.
