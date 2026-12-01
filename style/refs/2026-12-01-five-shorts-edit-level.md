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
