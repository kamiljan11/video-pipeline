# Clone test: one top short per creator rebuilt with our pieces (2026-12-05)

Kamil 2026-12-05: "weź od każdego kreatora po jednym filmiku najwyżej ocenianym ... porównywać i odtwarzać; style się różnią,
ale dzięki temu będziemy mieli wiedzę i możliwości, które są składową wszystkich twórców".

**Method.** Top short by `view_count` (`*.info.json`) per creator in `~/Dane/ref-styles/2026-12-01`. One signature frame each,
rebuilt as a 9:16 scene with our pieces only (`~/Dane/work_clone_2026-12-05/gen.py`, `gfx/render.mjs --stills`), laid next
to the ref frame (`compare.sh` -> `pairs/*.jpg`, `sheet_{a,b,c}.jpg`). Then text size measured on the whole videos
(`text_scale.py`, tesseract word boxes, frame every 1 s, px of a 1080-wide frame).

| creator | top short (views) | signature frame | our rebuild | closest | missing capability |
|---|---|---|---|---|---|
| EricWTech | svZWnyA_rYc (32k) | grey studio, white cards with soft shadow, model pills, red stamp, serif caption | win + ticks + stamp + say | 2/3 | light glass skin on a grey gradient; model pill tabs |
| marcinkrupinski | eUC3M7AwCSU (95k) | real Gemini chat screenshot ~90 % W, yellow highlight, red underline | dark chat replica | 1/3 | light chat skin (or the real screenshot as `panel`); highlight inside a bubble |
| morenicksaraev1 | AHnu2aWEiX0 (21k) | "5 design skills", serif italic on a coral band, fan of 5 numbered cards | text + chip + flow (flow hidden: wider than 960) | 1/3 | headline with a coloured band; card fan |
| morensaraev | VjT3X9sLOI4 (6k) | "Works with 25+ other agents", real logo grid, "+23" tile | text + chip + 3 icon nodes + big | 1/3 | real brand logos (we have 1 logo file); tile grid |
| nickautomates | V7NNbF2JYgM (53k) | stacked option cards Opus / Sonnet / Haiku, one selected blue, $ badges, ~90 % W | small table | 1/3 | option stack (big rows as cards, select state, connector) |
| nicksaraev.daily1 | 0RcN_Ujbs90 (3k) | progress segments, coral number tile "1 of 3", line with serif accent | steps pill + big + text | 1/3 | number tile (3D-ish card); progress segments |
| nivedan.ai25 | orOZ1l1AkFs (144k) | full-screen product logo | icon node | 1/3 | real logo full screen |
| the_distilledai | cLg5GmPEKpc (608k) | felt world, 2x2 payoff matrix with big cells | table (hidden: wider than 960) + file | 0/3 | 2x2 matrix with big cells; felt texture world |
| arjay_the_dev | TJWr9AbQb_Q (322k) | light grey, checklist with a boxed row, area chart | win + ticks + hl + flow | 2/3 | line / area chart |

**The gap common to all 9 is size, not kind.** Tallest word per frame (text_scale.py):

| | tallest word p50 / p90 px | frames with a word >= 60 px |
|---|---|---|
| refs (9 top shorts) | 50-84 / 85-146 | 28-89 % (median ~50) |
| ours, short "zrobione" i6b | 48 / 54 | 5 % |

Every ref card carries 1-3 hero words at 70-110 px (Opus, "5 design skills", "1", "+40", "GETS LOST") and small detail
next to them. Ours: one medium size everywhere, and `cam: grow` zooms OUT when a second piece enters (i6b hook chat at
z ~0.74 -> 31 px text). Also confirmed on i6b frames: chat "Gotowe!" ~30 px, form "Meldunek" ~28 px.

**Composite capability list (from the 9, by how many creators use it):**
1. Hero type in every scene (9/9): one 70-110 px word/number per card; the 9:16 readability floor of 30 px (scene_check
   MIN_TEXT_PX.v, derived from 16:9) is far under the refs. -> next iteration i7 + gate in observe.
2. Light card skin, white cards with a soft shadow on a light ground (6/9: Eric, marcin, nick, morens, daily, arjay):
   we have `look: paper`; missing the grey-gradient ground.
3. Real brand logos (3/9: morens, nivedan, Eric pills): `prop` with a `file:` logo works (Obsidian, i3); missing a logo source
   + gate "a named product shows its logo".
4. Option stack with a selected row (nick) and number tile (daily, morenick fan): 2-3/9.
5. Headline with a coloured band behind the serif italic words (morenick, morens, daily): 3/9; `head` has the serif accent,
   not the band.
6. Line / area chart (arjay, distilled): 2/9; we have bars, grid, timeline.
7. 2x2 matrix with big cells (distilled) 1/9; felt texture world 1/9 (illustration, not code: later).

Files: `~/Dane/work_clone_2026-12-05/` (gen.py, specs.json, gfx/stills, pairs, sheet_*.jpg, ocr/*.json, ref/m*.jpg).
