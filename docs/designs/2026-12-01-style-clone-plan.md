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
- skin kamiljan: dark #06101A / teal #0891B2, #22D3EE; paper #FAFAF8 / #0A7D8C, rust #B4442E; Syne, Inter, Newsreader serif accent.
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
Tool to build: tools/style_measure.py <video> -> JSON. Run it on the references (baseline) and on our test Shorts.
| metric | how | pass |
|---|---|---|
| cut interval, visual-change interval | ffmpeg scene + frame diff per 0.1 s | inside the reference band (C1) |
| longest static hold | frame diff | <= reference p90 |
| word-sync lag | event frames vs whisper word start | median within reference band (C3) |
| caption words per screen, keyword share | OCR on frames | inside band (C2) |
| card types used | scene spec vs catalogue | >= 4 types per Short |
| palette | quantized frames vs brand skin | every dominant color within dE 6 of the skin |
| layout split | face box (detector) vs frame | inside band (C1) |
| blind viewer | agent gets contact sheets of ours + 2 references shuffled, picks "which is not from the channel family" | ours not picked more than chance |
Kamil watches the 3 Shorts locally before anything is published (memory: watch locally).

## Step 5: Saturday run (Kamil's long -> 3 test Shorts)
- Short 1: quote/source cards + highlighter + checklist + counter (Saraev/Distilled news family), skin kamiljan dark.
- Short 2: rebuilt UI (terminal/browser) typing + word ticks + numbered tiles (Nick/Nivedan family), skin kamiljan paper.
- Short 3: drawn world (paper cut-out pieces + mascot acting on words, Distilled series family).
Each: style_measure.py report + blind viewer + Kamil's verdict -> NOTES_LOG.

## Budget
Step 1 = 7 sonnet agents (Kamil asked for one agent per scope). Steps 2-4 code in the main session. Run step 1 after
the reset or on the second account; per-channel profiles (3 agents) were already started 2026-12-01.
