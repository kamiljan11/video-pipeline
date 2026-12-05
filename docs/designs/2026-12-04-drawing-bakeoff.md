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

## Results, night 2026-12-04 (renders in ~/Videos/bakeoff-*.mp4, same cut/voice/music as v13)
| variant | what changed | seen on frames | next |
|---|---|---|---|
| A v13 | baseline code cards | UI cards only | — |
| B library props | gavel (card 1), die (card 2), new card "Skąd to wiesz?" with a magnifying glass on a face-only thought | clean but flat thin icons, lots of empty space, die too small | B alone looks like corporate icons: not enough |
| E Blender 3D | the same icons extruded + lit in Blender (gfx/blender_prop.py), PNG props | clearly more premium, toy-like 3D icons in our palette | keep as the prop renderer |
| E2 | E + recomposed: big die centred, then it leaves before the quotes; magnifying glass laid "over" the AI answer | card 2 filled, story readable; lens card still small in frame | lens card bigger; glass material (two materials: rim + glass) |
Learned: a prop alone floats in empty space; a prop works when it sits on the thing it pictures (over) or fills its own beat.
Gates added: prop src must exist (render stops), prop "over" exempt from clash, scene_map counts props as story drawings
(template drawings 37.5 % -> 22.2 %).
Not done tonight: C (AI props: Z-Image text encoder still downloading, ~0.6-0.9 MB/s with resets), D (mascot), hybrids H1-H4.

## Side-by-side with the reference shorts (2026-12-05, 8 evenly spaced frames per short)
E4 strip vs 5 talking-head reference channels + 2 illustration channels (ref-styles 2026-12-01).
| gap | references | E4 | next |
|---|---|---|---|
| empty beats | every frame has a drawn element over the face tile | 2 of 8 frames show only captions on blank paper | gate: no frame without a drawn piece (scene_map coverage per second, not per thought) |
| scale | card/headline fills the top half (~90 % width) | gavel ~15 % width, lots of air | prop min width 40 % of frame unless laid "over" a card |
| one card system | white rounded cards, one accent border, soft shadow; props live INSIDE cards | props float on paper, cards and props are two languages | prop inside a card slot (card = frame, prop = content) |
| recurring mascot | small pixel-art critter beside the face tile in most frames, doing actions (holding props, peeking) | none | variant D = small own pixel/toy mascot sitting on the face tile edge, reacting per beat (not a big guru) |
| headline type | big title with serif italic highlight + big numbers / sliders | small italic text that fades | big-number + slider pieces exist (count card); use them on numbers |
| face tile | rounded tile with accent border, cards overlap its top edge | full-width face, hard edge | try tile + overlap in H-variants |
Illustration channels (full scene art) are out of reach with props; not a target for talking-head shorts.

## Motion, 12 fps (2026-12-05, Kamil: stills miss all the movement)
- the_distilledai b73VA1Eu0Cc: one tall drawn world, the camera travels through it without a cut (house -> street -> hacker's house),
  a dotted path draws on, small robots roll along the street the whole time, a thief walks into frame. Nothing hangs still.
- Richard Eve IVRhHcmFAcE (Kamil's pick for the speaker tile): the speaker sits in a rounded tile under the card, cut out so his
  head and cap break out ABOVE the tile's top edge; on emphasis lines a hard cut to the full room, sometimes with one UI chip
  (an "Approve" button clicked by a cursor) over his head. Tile <-> full is a cut, not a zoom.
- Built now: prop acts (enter/move/hop/strike/roll/shake/spin/exit, gfx/prop_acts.mjs) and the pixel guru mascot
  (style/mascot/guru.json). D2 render = acts + guru on the same short.
- Next (from docs/designs/2026-12-05-mg-styles-mechanics.md): spring/wobble/kick curves for every act, impact stack,
  guru pose state machine (blink, breathe, crouch before a hop), layered caption depth, speaker tile with the head breaking out.
