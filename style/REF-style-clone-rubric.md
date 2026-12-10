# Style clone rubric: angles to take a reference Short apart (2026-12-01)

Use: one filled sheet per reference channel (10 Shorts each), then one spec per our brand.
Every answer needs evidence: timestamp, frame, measured number or hex. "Looks like" is not an answer.

| # | angle | what to measure | how (tool) |
|---|---|---|---|
| A | Structure | length, hook in first 2 s (what is on screen), number of segments, payoff, CTA wording, series tag | contact sheet 1 frame / 1.5 s, transcript |
| B | Layout grid | split ratio graphic/face, face tile shape (full, rounded, arch, circle), face background (real, keyed, blurred), safe zones, max elements at once | frames at 3 points, pixel measure |
| C | Pacing | scene cuts / min, interval between ANY visual change, share of time face vs graphic, longest static hold | ffmpeg scene filter + frame diff per 0.1 s |
| D | Word sync | which events land on a word (highlight, tick, counter start, prop swap), lead/lag in ms vs word start | 10 fps strip + whisper word times |
| E | Captions | font, weight, italic/serif accent, size vs frame, case, words per screen, keyword treatment (color, pill, highlighter), box, entrance (pop, blur-in) | frame crops |
| F | Visual kit | palette (hex, count), background texture (paper, grid, dark glass), card shape (radius, border, shadow), icon set, mascot (design + props), illustration style (flat, felt, stitched, line), grain/fiber overlays | color quantize per frame, crops |
| G | Card catalogue | every card type + count (quote/source card, browser replica, terminal replica, counter, checklist, numbered tile, card deck, stat, comparison, timeline, map, demo clip in card) | contact sheets, tally |
| H | Motion grammar | entrances (scale-pop, slide, blur-in, draw-on, fold), easing (overshoot, expo), durations, stagger, exits, camera (push-in, pan through world), scene transitions (blur dissolve, paper wipe, mascot wipe), chains of micro-events, idle motion | 10 fps strips at 3-5 moments |
| I | Characters | rig (cut-out pivots), loops (blink, walk), acting per beat, reuse across episodes | 10 fps strips |
| J | Proof | real screenshots vs rebuilt HTML UI, source credit line, quote cards from originals | frames + description |
| K | Audio | music type and level, SFX per event (pop, whoosh, tick), ducking, silence beats | loudness per 0.1 s, listen |
| L | Face footage | framing, light, background, punch-in zooms, jump cuts | frames |
| M | Template vs skin | what stays the same across the 10 Shorts and across sister channels, what changes | compare sheets |
| N | Feasibility | code-renderable in gfx/render.mjs, needs drawn assets, needs AI images, effort per Short | our capability map style/capabilities.json |
| O | Brand mapping | which palette / font slot maps to ours (table below) | style/themes/*.json |

## Our brands (read from live CSS)
| slot | kamiljan.com (site-B55-tGUN.css, 2026-12-01) | arkadiuszdworak.pl (style/themes/dworak.json, 2026-11-22) |
|---|---|---|
| dark bg / surface | #06101A / #0E1E2A | #102A43 / #173650 |
| accent | teal #0891B2, bright #22D3EE | coral #EF8F76 |
| paper (light skin) | #FAFAF8, line #E3E3DF, ink #23272D | #F3F7F9, line #C9D7E0, ink #102A43 |
| accent on paper | #0A7D8C, second rust #B4442E | #A9492F |
| fonts | Syne (head), Inter (body), Newsreader (serif accent) | Outfit (head), Figtree (body) |

Note: Dworak coral is close to the morensaraev cream/coral skin; Kamil's Newsreader serif fits the serif italic keyword accent.
