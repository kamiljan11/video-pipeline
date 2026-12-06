# ADR-0042 — LinkedIn posts and carousels are measured against refs with proof of reach; own drawings inline

Data: 2026-12-06 | Status: przyjete (agent, zlecenie roadmapy VIDEO 2 krok 3) | Drzwi: dwukierunkowe | Przeglad: 2027-01-06

**Kontekst:** roadmap VIDEO 2 step 3 (session 2026-12-06): posts + carousels from the film, refs with proof of reach
("bez liczb = nie ref"), the format rules from the refs as gates in code with tests, every graphic drawn fresh, each
carousel compared with its closest ref, publishing stays Kamil's call. Before: `ig_check.py` / `post_check.py` checked
platform limits and honest numbers, nothing compared our slides with posts that worked.

**Kryteria:** (1) a ref is a post with numbers (followers, reactions, comments, date) above the author's typical post;
(2) one measurement for refs and ours, thresholds = data; (3) a gate, not prose; (4) cost: no paid API, no login.

| Kryterium (waga %) | A: written style guide only | B: same metrics for refs and ours, bands file, gate with calibration/maintenance | C: a model scores each slide against refs |
|---|---|---|---|
| Ref with proof (25 %) | 2 | 5: `gfx/li_ref.mjs` stores the numbers per post, `qualifying()` drops posts without them or at the author's median | 3 |
| One measurement (25 %) | 1 | 4: `carousel_ref.slide_metrics` (OCR boxes, grid cover of the drawing) for both sides | 3: model drift |
| Gate in code (35 %) | 1 | 4: `carousel_ref.gate` in `ig_check.py` and `post_check.py`, fail closed while calibrating | 3 |
| Cost (15 %) | 5 | 4: tesseract + numpy locally, a scrape of the public guest view with pauses | 1: model call per slide |
| **Suma wazona** | 1.85 | 4.2 | 2.7 |

**Decyzja:** B. Refs: `node gfx/li_ref.mjs <dir> <url>...` (https LinkedIn only, 6 s pause, stops at an authwall,
fetch errors in post.json), `carousel_ref.py measure` -> `metrics.json`, `carousel_ref.py bands` -> `style/carousel_bands.json`
(ids and numbers only: the repo is public, names and links stay in the ref folder README). A ref = REACH_MIN 300 reactions
and > 1.2 x the median of >= 2 OTHER captured posts of its author (the post itself never sets its own bar; review
round 2, 2026-12-06: the old rule let 5 typical posts in). A kind needs BANDS_MIN_N = 5
refs before its band gates anything. Mode `calibration`: a gap = problem, unmeasurable slides = problem; after EXIT_N = 3
items in a row at the refs' level `carousel_ref.py mode <items> --apply` switches to `maintenance` (gaps = warnings) and
logs why in `mode_log`; one item below sends it back. Drawings: `"art": "<name>.svg"` on a slide or post graphic,
`gfx/art_lib.mjs` allows drawing elements only (no script, handlers, links, url(), escapes), the page keeps CSP
default-src 'none'; a replayed drawing in one item is a problem (`repeated_art`). Added 2026-12-06 (Kamil): a drawing word that sticks out of
its frame or the drawing stops the render (`ART_TEXT_FIT`); every slide, post graphic and line 1 needs a cold read by a
reader without the film (`cold_read.py`, sha-bound `cold_read.json`), an unclear unit = a problem. Rozbior refow: `style/CAROUSEL_REF.md`.

**Odrzucone:** A (no enforcement, the long already showed prose rules get skipped); C (cost per slide, paid API is not the
answer, Kamil 2026-08-09).

**Ryzyko:** the guest view may block the laptop's IP (the script stops at the first authwall); LinkedIn numbers change, so a
bands file is a snapshot (date in `source`). Pixel metrics do not judge taste: the side-by-side sheet is for a human.
State 2026-12-06: the image band has 26 refs and blocks; the document band (carousels) has 2 refs, under BANDS_MIN_N 5, so
carousels only get warnings until 3 more refs with numbers are captured (Kamil's call who and when).

**Koszt cykliczny:** a new ref batch = one `li_ref.mjs` run (~15 s per post) + `measure` + `bands`, when the format changes or
the bands are older than ~3 months. Per post: OCR of the slides inside `ig_check.py` / `post_check.py` (seconds).
