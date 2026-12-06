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
State 2026-12-06 (second batch, 331 posts captured and measured): the image band has 41 refs from 14 authors and blocks;
the document band (carousels) has 6 refs from 3 authors. Added the same day: a band also needs BANDS_MIN_AUTHORS = 4
different authors (one author's habits are not a format), so carousels still only get warnings until a fourth author's
carousel with proof of reach is captured.

**Dopisek 2026-12-06 (Kamil: LinkedIn + YouTube, "wspólny format", bez kosztu tokenów):** one text source per item,
`linkedin.json`; `yt_post.py` makes the YouTube "Posts" version (same words, the first-comment line becomes the film link,
images square). The renderers draw the square from the same data (`--square`, `gfx/square_lib.mjs`: stack or side layout)
and keep it only when its drawing covers at least the share it covers in the 4:5 page padded to a square; a carousel uses
one form for all slides. Measured on VIDEO 2: the drawings are wide (~1.6:1), so the native square lost on 31 of 34 pictures
(9-30 % vs 19-35 % padded) and every item goes out padded; the code keeps the choice per item. `linkedin.py` takes a
carousel drawn by `carousel_gfx` (`"carousel": {"title", "from": "slides"}`: the PDF pages = the drawn `slide_NN.png`,
`render` refuses to overwrite it) and refuses any `{{PLACEHOLDER}}` left in the text or the first comment; `yt_post.py fill`
fills both files. Post graphics with a drawing take the largest text scale that leaves the drawing ART_PREFER_PX = 600
(fallback ART_MIN_PX 520) and the drawing may use the side margins: at the bare minimum the drawings sat at 23-26 % of the
graphic, under the refs' p25 (26 %).

**Koszt cykliczny:** a new ref batch = one `li_ref.mjs` run (~15 s per post) + `measure` + `bands`, when the format changes or
the bands are older than ~3 months. Per post: OCR of the slides inside `ig_check.py` / `post_check.py` (seconds).
