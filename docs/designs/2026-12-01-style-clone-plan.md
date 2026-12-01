# Style clone plan: reference Shorts -> our house style, 2 brand skins (2026-12-01)

Kamil 2026-12-01: no tests on real material until his new long (kamiljan.com channel) is recorded; then cut it into
3 test Shorts, each testing a different family of effects. Work day: Saturday 2026-12-06 (weekly limit resets
2026-12-05 03:00 UTC; it was at 80 % on 2026-12-01). Until then: research and a plan that makes "did the clone work"
checkable with numbers.

## Inputs (on disk, not in git)
- ~/Dane/ref-styles/2026-12-01/<channel>/ : 10 newest Shorts + info.json per channel, 11 channels
  (the_distilledai, marcinkrupinski, morenicksaraev1, morensaraev, nickautomates, nicksaraev.daily1, nivedan.ai25,
  EricWTech; drawn styles: kurzgesagt, ExtraHistory, CasuallyExplained).
- PROFILE-<channel>.md (per channel, rubric A-O), VET-systems.md (9 ready systems vetted).
- Rubric: style/REF-style-clone-rubric.md. Breakdown notes: style/refs/2026-12-01-five-shorts-edit-level.md.

## Step 1: component analysts (one agent per component, all channels, fresh context, read-only)
A video is made of separate parts; one agent per part goes deep instead of one agent skimming everything.
| agent | component | output (measured, with video id + time) |
|---|---|---|
| C1 | Layout + pacing | split ratios, face tile shapes, cut interval, visual-change interval, max static hold |
| C2 | Captions + typography | fonts (read), sizes, words per screen, keyword treatment, entrance |
| C3 | Word sync | which events land on words, lag in ms (needs whisper word times of the references) |
| C4 | Card catalogue | every card type, frequency, how each builds (steps) |
| C5 | Motion grammar | entrances, easing, durations, stagger, camera, transitions, micro-event chains |
| C6 | Visual kit + drawing | palette per channel, textures, mascot/props, 3 drawn styles (felt cut-out, flat vector, cut-out puppets, line drawing) |
| C7 | Audio | music level, SFX per event, ducking |
Each writes COMPONENT-<C>.md with: "general grammar" (in >= 6 of 11 channels), "variants", "numbers to hit".

## Step 2: house style spec (one doc)
docs/designs/house-style.md = general grammar from C1-C7 + 2 skins + our own signature details:
- skin kamiljan (source of truth: style/themes/kamiljan.json): dark --ink #06101A / --acc #22D3EE (--acc-dim #0891B2); paper --paper #FAFAF8 / --pen #0A7D8C, --alert #B4442E; Syne, Inter, Newsreader serif accent.
- skin dworak: #102A43 / coral #EF8F76; paper #F3F7F9 / #A9492F; Outfit, Figtree (style/themes/dworak.json).
- own details instead of copying: our mascot (not the Claude crab), our face-tile shape, our highlighter + tick sound.
New theme file style/themes/kamiljan.json from the live CSS (values in the rubric).

## Step 3: build list in gfx (our renderer, ideas from claude-edit MIT, no foreign code with GPL)
Pieces we do not have yet (gfx/scene_lib.mjs has win/file/term/chip/... and 1 toon):
quote card + word-synced highlighter, rolling counter + micro-event chain, checklist tick on word, browser/terminal
replica that types, numbered tile + step bar, card deck fan-out, split layout with shaped face tile, caption keyword
accent (serif italic / pill), blur dissolve transition, mascot with props, paper look (torn edge, fiber; idea from
papermotion MIT). Each piece = test + scene_check rule.

## Step 4: how we check the clone worked (numbers, not taste)
Built: style_measure.py <video> -> JSON (layout + pacing, 2026-12-01; ADR-0035); the other rows still need their tool. Run it on the references (baseline) and on our test Shorts.
| metric | how | pass |
|---|---|---|
| cut interval, visual-change interval | ffmpeg scene + frame diff per 0.1 s | inside the reference band (C1) |
| longest static hold | frame diff | <= reference p90 |
| word-sync lag | event frames vs whisper word start | median within reference band (C3) |
| caption words per screen, keyword share | OCR on frames | inside band (C2) |
| card types used | scene spec vs catalogue | see type spread below (>= 6 per Short) |
| palette | quantized frames vs brand skin | every dominant color within dE 6 of the skin |
| layout split | face box (detector) vs frame | inside band (C1) |
| blind viewer | agent gets contact sheets of ours + 2 references shuffled, picks "which is not from the channel family" | ours not picked more than chance |
Kamil watches the 3 Shorts locally before anything is published (memory: watch locally).

## Logic change (Kamil 2026-12-01): fixed frame, every screen drawn for what is said
Problem today: the planner picks from a short menu of pieces (gfx/scene_lib.mjs KINDS + 1 toon), so screens repeat
("kilka mozliwosci na krzyz"), same complaint as the dworak film ("nuda", dry8: 2 screen types).
Reference channels: the FRAME repeats (grid, skin, card shapes, motion tokens, caption style), the CONTENT of each
screen is new and literal to the sentence (door handle -> bot rattling doors).
New split:
| fixed per brand (house-style.md, theme json, motion_tokens.mjs) | new per beat (generated) |
|---|---|
| layout grid, face tile, safe zones, palette, fonts, card radius/shadow, easing + durations, caption style, SFX set | what is drawn: objects, metaphor, props, the scene composition, which words trigger which event |
How: per beat (1-2 s of speech) the model reads the words, writes a one-line visual metaphor, then composes the scene
from primitives (shapes, icons, text, UI parts, drawn props) or writes a bespoke SVG/HTML piece inside the skin
tokens. Screen types (quote card, counter, checklist, UI replica, drawn world...) stay as a frame, not as the content.
Refinement from C6 (measured on the_distilledai, 799 frames): near-duplicate layouts across films 0.3 %, inside one film 16 %;
~90 % of drawn prop families are new per film, and one scene is changed state by state (~40 states in cLg5). So per film:
a film bible (world, props, metaphors for this topic) -> per beat a new STATE of the scene or a new object, not a full new
drawing every sentence. Cheapest drawing route: flat geometric SVG pictograms per beat + 3 paper filters (fiber, fuzzy edge, stitch).
New checks (added to step 4):
| metric | how | pass |
|---|---|---|
| repeat | perceptual hash + layout signature of every screen vs all screens in this Short and the last 5 Shorts | no pair under the duplicate threshold (set from references) |
| literalness | judge agent gets the words of the beat + the frame, scores "does the picture show what is said" 0-2 | median 2, no 0 |
| per-film uniqueness | same signature across our last 10 Shorts (reference channels: template shared, compositions made per film; band from C4) | share of screens unique to one film inside the reference band (C4: p10/p50/p90 = 62/87/96 %) -> ours >= 62 % |
| type spread | screen types per Short | C4 band (44 Shorts): p10/p50/p90 = 2.3/6/8 types, top type 22/35/71 % (card+face channels 21-43 %) -> ours >= 6 types, top type <= 43 %, type run median ~3 s |
Risk: generated SVG can break the skin or look cheap -> scene_check keeps the token rules (palette dE, fonts, safe zones),
and a bad piece falls back to a frame type with new content, never to an old screen.

## Step 5: Saturday run (Kamil's long -> 3 test Shorts)
- Short 1: quote/source cards + highlighter + checklist + counter (Saraev/Distilled news family), skin kamiljan dark.
- Short 2: rebuilt UI (terminal/browser) typing + word ticks + numbered tiles (Nick/Nivedan family), skin kamiljan paper.
- Short 3: drawn world (paper cut-out pieces + mascot acting on words, Distilled series family).
Each: style_measure.py report + blind viewer + Kamil's verdict -> NOTES_LOG.

### Ready-to-test checklist (state 2026-12-01, commit c2639cc)
Ready now:
- work dir `theme.json` = `{"theme": "kamiljan"}` (style/themes/kamiljan.json); scenes `"canvas": "v", "layout": "split", "look": "paper"`.
- plan keys for captions: `"caption_case": "as_said"`, `"caption_ahead": "dim"` (house-style 3; the global default stays "upper" for old plans).
- screen content per beat from the house-style 4 triggers; scene kinds incl. the new `quote` (`sweep_at`); every scene built for its sentence.
- gates (warn): `scene_beat`, `scene_visual`, `scene_variety`, `scene_concrete`, `scene_unique` (>= 62 % no layout twin, no text twice).
- after render: `python3 style_measure.py out/<short>.mp4 -o <work>/measure.json`, compare with house-style 2b bands.
- Kamil watches locally before anything is published.
Not run on Kamil's real material yet (non-goal until his long is recorded); `scene_unique` 62 % = C4 p10 band (p50 87 %, arjay 96 %), raise after the test.
Known gaps found on the mock sheet (7 fake scenes, 2026-12-01): `flow` (col) and `bars` draw small in the 9:16 split -> set
`size`/`w` per scene or scale them; motion F.card token, blur-dip transition, caption keyword accent in ASS, SFX on landings not built yet.

## Budget
Step 1 = 7 sonnet agents (Kamil asked for one agent per scope). Steps 2-4 code in the main session. Run step 1 after
the reset or on the second account; per-channel profiles (3 agents) were already started 2026-12-01.
