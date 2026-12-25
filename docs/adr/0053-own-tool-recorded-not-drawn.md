# ADR-0053 — His own tool on screen is a real recording; numbers come from researched sources

Data: 2026-12-14 | Status: accepted (Kamil 2026-12-14) | Doors: two-way | Review: after the first long that ships with a recorded tool

**Context:** Kamil 2026-12-14 on the long "Ile naprawdę kosztuje AI": the calculator he shows was drawn instead of recorded, and a sentence about salaries got a decorative chart with no source. "Jak mówię o swoim narzędziu, to ma być
prawdziwy ekran"; later: 3 good-looking screens are enough, and the recording must not cut half of the page.

**Options (own tool):**
- Keep drawing the tool as a scene piece: refused, the viewer is shown something that does not exist or looks different.
- Kamil records the screen by hand: every correction round needs him again.
- **`own_screen.py`: the plan's `source_windows` entry carries a `demo` (screen-demo steps timed to spoken words) and the
  thought points at it with `"screen"`. Chosen:** it reuses the source window layer of ADR-0051 and the external recorder
  `~/.claude/tools/screen-demo`; `scene_map.py` blocks a film whose words speak of his tool without a screen.

**Options (data):** a drawn number without a source (refused) vs **`data_research.py`: numbers read at the source, at least
two services, kept in `<work>/data_research.json`, the scene writes each with its source. Chosen.**

**Consequences:**
- A dependency outside the repo: `~/.claude/tools/screen-demo` and Chrome. Without them `own_screen.py record` fails with a
  named reason; nothing is drawn in its place.
- A page behind a login needs Kamil once (`screen-demo login <profile> <url>`); the agent never signs in. `profile` is a name
  (`[a-z0-9-]{1,40}`), never a path, and every `goto` must lie inside `demo.allow`: `own_screen.item_problem` and
  `fit_problem` hold both, because `gfx/page_fit.mjs` opens the page before screen-demo runs its own checks.
- The fit gate (`gfx/page_fit.mjs`) measures the page at the recording width before the first take; a page wider than the view
  fails instead of being recorded cut.
- Client data on a recorded page: `privacy.blur` in the demo, then the update below; Kamil sees the recording before anything is published.
- Cost: one more recorded clip per tool thought (seconds each); the key covers every file of a local tool's folder; a served tool
  names its version in `demo.rev`.

**Revisit when:** screen-demo records native apps, or a film needs more than a few tool screens (Kamil: 3 are enough).

**Update 2026-12-14 and 2026-12-24, client data:** every picture and clip of a film but the main recording is read before the render.
`privacy.py` (gate `privacy.ocr`) reads with local OCR what a card can show, the pages of `web` cards, the recorded windows and the
b-roll (a frame each 0.25 s and at each change), and stops the film on a readable e-mail, phone, plate, national or tax number, a
listed client name, or a person's name recognised from a Polish list of first names and not on the allow list. An app screen with no
readable word fails as well: it was not checked. What is looked for is data (`style/privacy.json`),
the values are printed masked, there is no off switch. OCR does not understand what it reads, so a person still looks at each
capture. More in [PRIVACY.md](../PRIVACY.md).
