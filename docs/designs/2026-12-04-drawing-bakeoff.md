# Drawing bake-off: one short, many approaches (plan, 2026-12-04)

Goal: the short "AI zmyśla" rendered in several drawing approaches; Kamil picks by watching, metrics only support.
Same cut, voice, music and timings in every variant; only the drawn layer changes.

## Variants
| id | approach | tools (all local, free) |
|---|---|---|
| A | baseline: code cards (v13) | gfx/scene_lib.mjs |
| B | library props: icons + CC0 illustrations, recoloured to the palette, animated | Phosphor, Tabler (MIT), Open Peeps / Open Doodles (CC0), GSAP |
| C | AI props: one metaphor object per thought, generated in a locked style, cut out, animated | ComfyUI + Z-Image-Turbo (Apache-2.0), rembg-free alpha via a flat background key |
| D | mascot guru: SVG rig reacting / explaining next to the speaker | Inkscape drawing, GSAP paused timelines |
| E | Blender scenes: Grease Pencil / 2.5D props rendered headless with alpha | Blender 5.0 (`blender -b -P scene.py`) |

Hybrids:
| id | mix | why |
|---|---|---|
| H1 | A + C | UI cards stay for proof (posts, filings, code); AI props draw the ideas (metaphors) |
| H2 | B + D | cheapest full illustration: library props, guru reacts |
| H3 | C + D | AI props + guru as teacher: closest to the reference shorts |
| H4 | H1 + D | everything where it fits: cards for proof, AI props for ideas, guru for reactions |

## Style held (no "misz-masz")
Style lives in data, not in prompts: `style/bible.json`
- palette 5 colours + 1 accent, stroke width, corner radius, shadow, font, line cap
- AI: one prompt template + fixed seed range + one style reference image; output colour-snapped to the palette
- SVG library: every fill/stroke snapped to the nearest palette colour, stroke width normalised
Gate `style_check` (exit 1): asset colours outside palette (ΔE > threshold), stroke width off, more than one illustration family per short.

## Nothing skipped
scene_map thought gets `asset`: {id, source, licence}. Gates:
- a drawn thought with device metaphor/object and no asset -> FAIL
- asset with unknown licence or a banned source (unDraw automated) -> FAIL
- style_check FAIL -> render refused

## Measure
Per variant: contact sheet of the drawn frames, template_pct, distinct assets, style ΔE, render time, disk.
Kamil watches all variants; his pick + reason -> style/NOTES_LOG.md.

## Order (after the weekly limit reset)
1. installs (Kamil OK) 2. smoke tests: ComfyUI one 1024 px image, Blender headless one frame with alpha
3. bible.json + style_check 4. variants B, C, D, E on the same short 5. hybrids from the two best singles.
