# Five reference shorts: what the edit is made of (2026-12-01)

Source: 5 Shorts Kamil sent (Distilled AI b73VA1Eu0Cc, Marcin Krupinski sFMFcD1N69A,
morenicksaraev1 eZUMj61PoXo, nicksaraev.daily1 uq9idLJoNnA, Eric Tech g5rrCFTjzVs).
Method: yt-dlp download, scene cuts `ffmpeg select='gt(scene,0.3)'`, contact sheets 1 frame / 1.5 s.

| short | length | scene cuts | cut every | look |
|---|---|---|---|---|
| Distilled AI | 178 s | 49 | 3.6 s | one illustrated world (flat felt/paper, dotted stitch outlines, cream/red/yellow/brown), face cut-ins |
| Krupinski (PL) | 82 s | 14 | 5.9 s | face on keyed bg (EU stars, hex), source cards on top, checklist builds, dotted-particle icons, node timeline |
| morenicksaraev1 | 54 s | 15 | 3.6 s | top card / bottom face in rounded arch, serif captions, pixel mascot acts, counters 0 -> 19 -> 26 |
| nicksaraev.daily1 | 45 s | 11 | 4.1 s | same template as above (same owner), cards with repo name + clip |
| Eric Tech | 61 s | 18 | 3.4 s | UI cards with animated cursor clicks, bold italic word captions, face bottom half |

Scene-cut counts miss in-card animation; something on screen changes roughly every 1-2 s in all five.

## Common rules (all five)
1. Screen split: graphics top half, face bottom half (or full-screen graphic with face cut-ins). Face never covered.
2. One visual language per channel: palette, one font, one card shape, one mascot / one world. Reused across episodes.
3. The graphic shows the literal word being said (door handle -> bot rattling doors; "26 telltale signs" -> counter).
4. Captions: 1-3 words, fixed position, one keyword colored.
5. Cards build in steps (checklist items, counters, list rows), no static slide longer than ~2 s.
6. Sources shown as cards with a small credit line (Krupinski: "THE RECORD - 13.11.2026").

## Tools named in the shorts themselves
- HyperFrames (HeyGen, Apache-2.0): HTML/CSS/GSAP -> deterministic MP4, Claude Code skill. Our gfx/render.mjs already does the same (seek per frame, ProRes 4444 alpha); see style/REF-oss-survey.md.
- anidoodle (alexgreensh, Apache-2.0): code-drawn hand-drawn stills/loops, deterministic.
- mg-styles-15: 15 motion styles from one prompt each (repo not verified from primary source).
- Blender MCP, rembg, Real-ESRGAN (listed by @woodxbt).
No source found on how Distilled AI makes its illustrations.

## Gap vs our pipeline (hypothesis, to test on our scenes)
Not the renderer. Missing: a per-channel visual kit (world + mascot + card set), a word -> visual metaphor step per 1-2 s, and build-in-steps cards.

## Two more (Kamil, same day)
| short | length | cuts | look |
|---|---|---|---|
| Nick Automates lTeXpOArIAI | 30 s | 11 | light grey grid bg, cards with Figma-style blue selection handles, face tile with the same handles, blue keyword pill in captions |
| morensaraev VjT3X9sLOI4 | 40 s | 8 | cream/coral skin, pixel mascot with props (hard hat, warning sign), counter 117,861 -> 120,000+, checklist 0/4 -> 4/4 with a "Built" stamp |

Same presenter in 4 of 7 shorts across 4 channel names (morenicksaraev1, nicksaraev.daily1, Nick Automates, morensaraev):
one template system, several skins (cream/coral, grey grid/blue, dark/serif). Cards are crisp HTML-like UI
(browser frames, GitHub pages rebuilt, checklists), not AI video: the code-render route (HyperFrames/Remotion/GSAP).

## Motion, frame by frame (10 fps strips)
- Distilled AI 0-2 s: one big illustrated world, the camera flies from inside a house out to the street and into the hacker's house (continuous zoom/pan, no cut). Teal dotted path draws on.
- Distilled AI 15-17 s: cut-out puppet: the thief's arm rotates on a shoulder pivot and lifts the key, holds; then the camera pulls back to the whole town.
- Distilled AI 40-42 s: a paper panel with a stitched red edge slides across the face as a wipe; badges 1-2-3 pop in with stagger, then shrink into a corner list ("GRANDMA").
- Saraev counter: slot-machine digits with vertical motion blur, eases out on 120,000, then 3 micro-events in a row: "+" pops, star fills yellow, pill turns coral, button turns "Starred".
- Every visual beat lands on the spoken word (word timestamps), not on the sentence.

## Our side (code check, gfx/scene_lib.mjs)
Pieces are generic UI widgets (win, file, term, chip, node, chat, bar, stat, check...), one toon (gfx/toons/cat_typing.svg).
No illustrated world kit, no puppet rig (pivots), no camera through a large scene, no rolling counter, no micro-event chains.

## Two more (Kamil, round 3)
- Distilled AI DvDrsEyBm3U (179 s, 15 cuts): no illustrations at all in this one. Pinned paper notes (red pin, slight tilt, source line
  "darioamodei.com - Nov 2026") holding the real source text; a yellow highlighter sweeps phrase by phrase IN SYNC with the spoken words
  (6 fps strip 6-9 s: "to alignment" -> "security," -> "monitoring, and" while he says them). Caption box grows word by word.
  Face full-bleed when there is no card. So the illustrated world is a series format, news = quote cards.
- Krupinski PSLB0bEeG50 (71 s, 7 cuts): hook = 7 numbered demo thumbnails fly in one by one around the head, then each demo clip
  plays in a card top half, face bottom, 2-3 word captions with a cyan keyword.

Cheapest high-impact move found so far: source quote card + word-synced highlighter (we already have word timestamps).

## Three more (Kamil, round 4)
| short | length | cuts | new detail |
|---|---|---|---|
| Nivedan Rathi LdWm86EA7_Y | 47 s | 14 | dark glass cards; rebuilt Claude Code terminal with live progress bars per row (mascot per row), README pages with a blue highlight on the spoken phrase, serif italic word captions, blur cross-dissolves; shows Lemo-Opuscar and anidoodle |
| morensaraev e2VGcXSizWc | 48 s | 15 | card deck fans out 1-5, big numbered tile "Course Number One" with a 5-step progress bar, quote card with word-synced highlight, counter 261,288 -> 1,000,000+, checklist 3/5, mascot props change per topic |
| Nick Automates Z9QW-0s9fSA | 33 s | 9 | rebuilt terminal types the prompt, todo list ticks on the words "build", "and", "lighting" while the Blender frame behind gets lit; blur-in word captions; end CTA "Pin Comment" |

Pattern: UI is rebuilt as HTML replicas (terminal, GitHub README, course page), not screen-recorded, so every element can move on a word.
Lemo-Opuscar (lemomo-ai/lemo-opuscar, MIT per typingmind): Claude Code skill, 43+ film styles, each a short film made in code, tuned for Opus.

## Round 5 (Kamil: "they share some elements")
| short | length | cuts | look |
|---|---|---|---|
| Jack Roberts oBZC02GR5zE | 36 s | 24 | dark gradient bg (green/violet), glowing ring of portraits ("council"), SKILL.md card, book shelf, pricing cards, pixel crab mascot in the middle |
| Dawid Banaszek (PL) aajTE0aXyic | 41 s | 10 | same template as Saraev in Polish: coral serif italic keyword ("ambitny", "fachowiec"), pixel crab mascot, terminal replica labelled "SYMULACJA", checklist ticks on words, calendar card |
| Tech With Tim cutv5WGp1jg | 39 s | 2 | gold-on-black monochrome glow diagrams with corner brackets, gauge, context bar filling 0 -> 17 -> 66 %, active word white / rest grey captions, progress bar at the bottom |

Shared elements = the Claude brand look (coral #D97757 accent, serif italic, the 16-bit Claude crab). NOT proven which tool they use; a kit that reproduces this look:
ctskool/claude-edit (MIT, kit default look "ivory" uses #d97757; look "sky" = "a 16-bit Claude acts the short out", README.md:58;
reference-look.md = procedure to measure a reference reel and save it as a named look). Vet: ~/Dane/ref-styles/2026-12-01/VET-systems.md.
