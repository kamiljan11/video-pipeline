# Reference shorts: motion catalog (2026-12-05)

Goal: record HOW the reference shorts move, not how they look in a still. Earlier analysis sampled one frame per 6 s and saw no motion. This one sampled 12 fps windows of 1.0 to 1.5 s.

## Method and limits

- Source: the reference downloads of 2026-12-01 (1080x1920). Ids below are `channel/video_id@second`.
- Per short: ffmpeg per-frame scene score at 12 fps, windows with the highest sustained change (score capped at 0.15 per frame so single hard cuts do not dominate), plus scene-cut moments. Each window rendered as 12-18 frames in a grid and looked at frame by frame.
- Coverage: 19 shorts looked at (the_distilledai 3, morensaraev 1, nicksaraev.daily1 2, morenicksaraev1 1, nickautomates 2, arjay_the_dev 1, marcinkrupinski 2, EricWTech 1, kurzgesagt 2, ExtraHistory 2, CasuallyExplained 1, nivedan.ai25 1). the_distilledai/b73VA1Eu0Cc was studied in depth (about 10 windows). Other shorts have 2-4 windows each. Counts in "how often" are out of the shorts looked at, not out of every short on the channel. Treat them as rough.
- 12 fps limit: one frame = 83 ms. Anything faster than 2 frames (a snap, a 1-frame shake, spring overshoot of under 3 frames) is reported as "1-2 frames, shape unclear". The auto window picker preferred face motion in talking-head shorts, so graphic-only moments are under-sampled for the saraev, arjay and marcin shorts.
- Not seen at all, so not claimed: real multi-layer parallax in the talking-head channels, per-letter text animation, 3D extruded text outside kurzgesagt, camera moves inside a 3D scene outside kurzgesagt.

## 1. Motion patterns

Legend for frames: f = frames at 12 fps (1 f = 83 ms).

### 1.1 Object and UI entrances

| Name | What moves, how | Type | Where seen | How often |
|---|---|---|---|---|
| Blur-fade-settle card | Card or screenshot starts blurred and at about 30% opacity, sharp and opaque by f2-f3, scale about 0.96 to 1.0, tiny rise. No bounce. | object | morensaraev/AZjB3d3pDgU@25.6 (settings cards), morenicksaraev1/AHnu2aWEiX0@4.0 (web page blurs in), @19.3 (laptop mock rises from below, 4 f), nickautomates/OQ8X6011cD0@11.6 (video card rises 3 f), marcinkrupinski/5mGclkmxaIE@5.2 (name badge: blurred f3, sharp f4) | 7 of 19, almost only the saraev and marcin family |
| Slide-up from bottom with blur | CTA card ("Nick Saraev / Follow") comes up from below the frame edge, 3 f, blurred at start, button fills orange on f3-f4 | object | morensaraev/AZjB3d3pDgU@31.7 | 1 of 19 (end card), likely standard on that channel |
| Fan of tilted cards | 5 cards fanned with different rotations (about -12 to +12 deg), titles with serif italic accent | object | morenicksaraev1/AHnu2aWEiX0@4.0 | 1 of 19, static after entrance |
| Paper-cutout pop with tilt | Caption label or object appears 1-2 f larger (about 1.2-1.3x), slightly rotated, with raised drop shadow, then settles flat | object/text | the_distilledai/b73VA1Eu0Cc@8.9 ("You", "mat", "Or" labels), @158.9 | 3 of 3 distilledai shorts |
| Staggered badge pop | Badges 1, 2, 3 appear one per frame (stagger 1 f = 83 ms), the active one turns yellow | object | the_distilledai/b73VA1Eu0Cc@3.9 | 3 of 3 distilledai |
| Peek-a-boo rise | Items rise from behind a foreground shape, staggered 1-2 f apart, each takes about 3 f (forks first, then faces). Overshoot unclear at 12 fps | object/character | ExtraHistory/8195u7zcVfM@33.6 | 1 of 2 ExtraHistory looked at |
| Character rises in | Figure enters from below the frame, ease-out, shadow ellipse follows, settles in about 6 f | character | kurzgesagt/39Hc0MZtE4w@58.2 | 1 of 2 kurzgesagt |

### 1.2 Objects acting

| Name | What moves, how | Type | Where seen | How often |
|---|---|---|---|---|
| Draw-on tendrils plus tags plus cut | Red threads grow from a mailbox in about 2 f (stroke draw), tags pop on their ends within 2 f, scissors close over about 4 f, the cut tag falls with rotation over about 4 f and swings | object | the_distilledai/b73VA1Eu0Cc@145.3 | 1 of 3 distilledai (one dense sequence) |
| Red slash draw-on | Diagonal red slash is drawn across a logo tile in 2-3 f, bottom-left to top-right | object | nivedan.ai25/72cSYgxPDFw@5.2 | 1 of 1 looked at |
| Small robots rolling | Grey bot sprites cross the doorway right to left to right, about 120 px per 4 f (about 3 f of dwell at door) while the camera is punched in | object/character | the_distilledai/b73VA1Eu0Cc@12.8 | 1 sequence |
| Door opens, bot hover | Door state changes between two drawn states (yellow door closed to dark opening) at 1 f. Drone hovers with propeller blur, bobs about 3 px | object | the_distilledai/b73VA1Eu0Cc@12.8, @30.3 | 2 sequences |
| Pendulum shield deflect | Shield swings about +/-15 deg, virus bounces off, light beam sweeps diagonally across 6 f | object | kurzgesagt/39Hc0MZtE4w@46.5 | 1 of 2 kurzgesagt |
| Swing and hit | Club on a hand swings from top-left, about 6 f from entry to exit across the frame, rotating about 60 deg, the arena then cuts to open sand | object | ExtraHistory/07Qj9nj_ynk@21.7 | 1 of 2 ExtraHistory |
| Flying sprite with trail | Pony flies top-right to left with rainbow trail and snowflake sparkles for 6 f, handheld device drifts out right | object/character | kurzgesagt/35No369rmq0@2.7 | 1 sequence |
| Face drawn on object | Sun gets eyes and mouth appearing in 2-3 steps (dots first, then smile) | character | kurzgesagt/35No369rmq0@2.7 (late in the window) | 1 sequence |
| Chop loop | Knife rises and falls about 4 f per chop, carrot slices accumulate | object | ExtraHistory/8195u7zcVfM@8.8 (after the wipe) | 1 sequence |
| Steam and lens-flare trail | Translucent circles drift up, slow, about 1-2 px per f | object | ExtraHistory/8195u7zcVfM@33.6 | 1 sequence |
| Number counter | Counter increments each frame (about +40 per f) while the map scrolls | text | kurzgesagt/39Hc0MZtE4w@58.2 | 1 sequence |
| Idle drift | Pinned notes or floating cards shift about 2-4 px and rotate about 1 deg over a window, no easing visible | object | the_distilledai/b73VA1Eu0Cc@145.2 (pinned notes), marcinkrupinski/PSLB0bEeG50@8.7 (card cluster at top drifts about 4 px per f) | 2 of 19, ambient only |
| Cursor and live UI | Real screen recording: cursor glides on a curved path, calculator types digits, panels change state | object | arjay_the_dev/8rTde5s0Eq0@9.8 and @29.9 | main motion of arjay |
| Selection handles and highlight | Blue Figma-like selection box with corner handles around an element; text highlight sweeps across a heading over 3-4 f | object/text | nickautomates/OQ8X6011cD0@3.1 (handles) and @11.6 (sweep); nickautomates/FHe5aDxOCCU@28.7 | 2 of 2 nickautomates |
| Typewriter in a field | Text typed into a search pill letter by letter ("Tw" at f2) | text | nickautomates/FHe5aDxOCCU@4.4 | 1 |

### 1.3 Characters and mascots

| Name | What moves, how | Type | Where seen | How often |
|---|---|---|---|---|
| Pixel critter sprite (saraev) | Red/orange pixel creature, 2-3 pose steps (walk, blink, wave), slides about 3 px per f along a card edge or caption, pops in from the speaker's finger with scale from 0, tiny steam puffs above it; variants with glasses, headphones, popcorn | character (frame-by-frame sprite) | morensaraev/AZjB3d3pDgU@3.5 (pop from finger), @25.6; nicksaraev.daily1/0RcN_Ujbs90@13.1; morenicksaraev1/AHnu2aWEiX0@19.3, @28.8; nickautomates not seen | 4 of 4 saraev shorts looked at |
| Chicken mascot fly-through | Pixel plus paper chicken enters from left about 3 f before the wipe sheet, passes over the face in about 4 f with a slight vertical bob, leaves at f9 (see 1.6). Same sprite reused every transition | character | the_distilledai/b73VA1Eu0Cc@40.0, @101.0, @158.8; the_distilledai/5KwN0XZkpgU@71.0 | 3 of 3 distilledai (all transitions seen) |
| Stick-figure walk cycle | 3 limb poses, about 4 f per step, body moves 1-2 px per f. Held 2-frame idles (hands tremble) for scared crowd | character (frame-by-frame) | ExtraHistory/8195u7zcVfM@8.8 (walk), ExtraHistory/07Qj9nj_ynk@21.7 (crowd) | 2 of 2 ExtraHistory |
| Puppet-like figure | Drawn character as one rigid piece with rotation and translation (shield-bearer, bike rider), no limb animation | character | kurzgesagt/39Hc0MZtE4w@46.5, CasuallyExplained/-jXUOsVlS0s@9.5 | 2 |

### 1.4 Camera

| Name | What moves, how | Type | Where seen | How often |
|---|---|---|---|---|
| Hard punch-in cut | Same framing, cropped 1.1-1.15x on the next cut; face jumps in size between frames | camera | the_distilledai/AHaimWTEKkw@68.2 and @119.3 (head size differs across cuts), arjay_the_dev/8rTde5s0Eq0@18.6 (cutout person scaled between cuts), CasuallyExplained/-jXUOsVlS0s@17.8 (3x punch to the helmet in 1 f) | at least 3 of the 12 talking-head shorts, probably more (cuts under-sampled) |
| Fast zoom to detail | Wide street to one house in 1-2 f (hard cut or very fast push; unclear at 12 fps) | camera | the_distilledai/b73VA1Eu0Cc@12.8 | 2 sequences in b73 |
| Push-in inside a fixed card | Card frame stays, its content scales about 1.0 to 2.5x over 6 f with ease-out, blur on f1 | camera-in-card | EricWTech/4lDRYC5ynXI@1.8 (leaderboard) | 1 of 1 Eric |
| Card to fullscreen expand | Small floating card flies from the cluster toward centre, scales up about 3x over 4 f with about 3 deg rotation, fills the frame | object/camera | marcinkrupinski/PSLB0bEeG50@8.7 | 1 of 2 marcin |
| Pan | Horizontal pan across a face to a hand holding a card, about 160 px in 4 f, then zoom in 1.0 to 1.6 over 5 f | camera | ExtraHistory/07Qj9nj_ynk@8.2 | 1 of 2 ExtraHistory |
| Scroll as camera | Map or page scrolls vertically about 10 px per f, items on it travel with it | camera | kurzgesagt/39Hc0MZtE4w@58.2, morenicksaraev1/AHnu2aWEiX0@28.8 (gallery auto-scroll) | 2 |
| Exponential zoom into planet or marker | Earth grows 1x to 6x in 3 f (accelerating), then the landscape cross-fades while the view tilts down over about 6 f; map marker label grows 1x to 2.5x in 4 f, view flies into the marker | camera | kurzgesagt/35No369rmq0@56.0, @69.7 | 1 of 2 kurzgesagt, 2 sequences |
| Real parallax | Not seen in any sampled window | camera | n/a | 0 |

### 1.5 Text

| Name | What moves, how | Type | Where seen | How often |
|---|---|---|---|---|
| Phrase label with accumulating words | One stitched label per phrase (about 6 words); new words are appended every 1-3 f in sync with speech; first word of a new label pops larger (see 1.1); key words get a yellow highlight box that appears with the word | text | the_distilledai/b73VA1Eu0Cc@0.0, @8.8, @22; the_distilledai/5KwN0XZkpgU@71.0 | 3 of 3 distilledai |
| Per-word fade caption | Each word fades from about 30% to 100% over 2 f (no scale), lines of 1-3 words centred on the chest; key word in serif italic or orange | text | morensaraev/AZjB3d3pDgU@17.6, nicksaraev.daily1/0RcN_Ujbs90@13.1, nicksaraev.daily1/DWkwZGyhnAA@3.8, morenicksaraev1/AHnu2aWEiX0@19.3 | 4 of 4 saraev |
| Single-word replace caption | Bold sans word replaces the previous one; key word sits in a blue pill ("free", "beat") that appears with it | text | nickautomates/FHe5aDxOCCU@4.4, nickautomates/OQ8X6011cD0@3.1 | 2 of 2 nickautomates |
| Chip caption with coloured word | Rounded white chip under the person; words swap per phrase; key word blue; colour moves word by word | text | arjay_the_dev/8rTde5s0Eq0@3.6; marcinkrupinski/5mGclkmxaIE@5.2 (black pill, cyan key word that moves along the phrase) | 3 of 3 (arjay, marcin) |
| Kinetic line slide-up | New big bold line enters from below with blur at f1 and is sharp at f2, rise about 40 px; old line stays | text | nicksaraev.daily1/0RcN_Ujbs90@35.2 ("Finally," then "skip the") | 1 of 19 (white card, likely recurring) |
| Wipe reveal with label | Word reveals left to right over about 4 f ("Impec" to "Impeccable") on an orange label with a sprite at the end of the reveal | text | morenicksaraev1/AHnu2aWEiX0@19.3 | 1 |
| Underline to box | Blue underline grows from the left over 3 f, then fills into a blue box holding the quoted phrase ("Pinned Comment") on f4-f5 | text | nickautomates/FHe5aDxOCCU@34.9 | 1 |
| Headline blur-in | Serif italic title fades in from blur within 2-3 f, at the top above a card | text | morensaraev/AZjB3d3pDgU@3.5, @17.6 | 3 |
| Extruded 3D gradient title | Text with yellow to pink gradient and a solid extruded side; "SUN" scales about 1x to 4x over 5 f while sliding off the bottom, "30% Cooler" drifts up and out | text | kurzgesagt/35No369rmq0@2.7 | 1 sequence; not in any talking-head channel |
| Pill grows from a line | Label pill width grows from a thin vertical line to full width in about 3 f ("Infrared Photon") | text | kurzgesagt/35No369rmq0@25.2 | 1 |
| Block caption without per-word timing | Whole 3-line caption appears at once | text | ExtraHistory/07Qj9nj_ynk@8.2, CasuallyExplained/-jXUOsVlS0s@9.5 | 2 |
| Big number and label | Bold number scales with a slight overshoot, label slides over a stripe | text | morenicksaraev1/AHnu2aWEiX0@28.8 ("39 website demos", glitch before cut) | 1 |

### 1.6 Transitions

| Name | What moves, how | Type | Where seen | How often |
|---|---|---|---|---|
| Paper-sheet wipe led by a mascot | Chicken enters left f2-f3 before the sheet; a cream paper sheet with an orange stitched edge covers the frame left to right in about 5 f, full cover for 1 f, then uncovers (sheet leaves right) over about 5-7 f; total about 11-13 f (about 1 s). Under the cover the scene changes. Direction can be reversed (right to left, see 5KwN0XZkpgU@71.0) | transition | the_distilledai/b73VA1Eu0Cc@40.0, @101.0, @158.8; the_distilledai/5KwN0XZkpgU@71.0 | 3 of 3 distilledai, every transition |
| Hard cut with caption continuity | Cut between talking head and graphic with the caption label unchanged across the cut; title overlay stays | transition | the_distilledai/b73VA1Eu0Cc@0.5, @8.9; the_distilledai/AHaimWTEKkw@68.2 | all talking-head channels |
| Cross-dissolve through black | Out 4 f, in 3 f, globe or stock clip fades up | transition | marcinkrupinski/5mGclkmxaIE@5.2 | 2 of 2 marcin |
| Glitch slice | RGB or slice displacement for 3 f, then next card blurs in | transition | morenicksaraev1/AHnu2aWEiX0@28.8 | 1 |
| Circle zoom-through | A circle scales from 100 to 1200 px over 6 f (ease-in) and becomes the next scene | transition | kurzgesagt/35No369rmq0@25.2 | 1 of 2 kurzgesagt |
| Radial rotational blur | Swirl blur for 3 f between the Iceland marker and the springs scene | transition | kurzgesagt/35No369rmq0@69.7 | 1 |
| Diagonal wipe | A diagonal line crosses the frame top-left to bottom-right in about 2 f | transition | ExtraHistory/8195u7zcVfM@8.8 | 1 of 2 ExtraHistory |
| Head to split layout | Same hard cut, but the head drops into a stitched frame at the bottom and the graphic fills the top | transition | the_distilledai/5KwN0XZkpgU@71.0, the_distilledai/AHaimWTEKkw@68.2 | 2 of 3 distilledai |

### 1.7 Timing relative to the spoken word

- Captions: word appears as the word starts, to the frame as far as 12 fps shows (distilled b73VA1Eu0Cc@8.8: one word per about 2 f, matching a normal speech rate).
- Graphic changes: new graphic appears with the first word of the phrase that names it (b73VA1Eu0Cc@12.8: "key" highlighted on the frame the key tag shows; @145.2: tendrils appear on "Keep", tags on "your", cut on "login").
- Badges and list markers: sequential pops follow the spoken "one, two, three" (b73VA1Eu0Cc@40.9, @101.2, @159).
- Sprite acting is not tied to words (idle loops), except the entrance which lands within 1-3 f of the phrase start (morensaraev/AZjB3d3pDgU@3.5).
- Cuts land mostly on phrase boundaries; punch-in cuts on sentence boundaries (AHaimWTEKkw@68.2).

## 2. Per channel motion signature

- the_distilledai: paper-cutout and stitched world; constant hard cuts between talking head and illustration, joined by a chicken-led paper sheet wipe; captions are stitched labels that grow word by word with yellow key-word boxes; numbered badges pop in sequence and shrink into a top-left legend along an arc. Inside an illustration, motion is small (bots rolling, drone hover, tendrils drawn, scissors cut, drifting notes). Camera is hard cuts and zooms, no smooth pan.
- morensaraev: white or cream cards with orange accents on blurred silhouette backgrounds; cards blur-fade in, UI mock states change (button turns orange with a check, badge "You" pops); a pixel critter walks along card edges and pops from the speaker's finger; serif-italic headline blurs in; per-word fading captions; CTA card slides up at the end.
- nicksaraev.daily1: same family as morensaraev plus kinetic type on pure white ("Finally," / "skip the" slide-up with blur), glossy rounded "app icon" step cards with segmented progress bar, dark scene with glowing diagram boxes, serif per-word captions with orange key words, sprite with steam puffs sitting on the caption.
- morenicksaraev1: busy full-bleed screenshots that blur in, wipe-reveal of a brand word, 5-card fan, auto-scrolling gallery with glitch cut, laptop mock rising in; the sprite wears props (glasses, popcorn).
- nickautomates: grey-grid canvas with Figma-style selection boxes and handles, typewriter pill, text-highlight sweep on web pages, captions as single bold words with a blue pill on the key word; underline-to-box morph for links.
- arjay_the_dev: matte-cut person over full-bleed live screen recordings (cursor, typing, calculator), person scaled between cuts; chip captions with a blue key word. Motion is the recording itself and hand gestures; very few designed entrances.
- marcinkrupinski: dark blue studio, name and logo badges that blur in with a slight tilt, a drifting cluster of cards at the top that one card leaves to fill the screen, stock clips and screen clips that cross-dissolve through black, small black caption pill with a cyan key word.
- EricWTech: paper textured card on top, rounded-corner head on the bottom; screenshots push in inside a fixed frame with a yellow highlighter bar sweeping a title; caption words in bold with orange accent on the key word.
- CasuallyExplained: nearly static MS-Paint-like drawings; all "motion" is 1-frame punch-in cuts to a detail with an arrow, and hard pop-in or pop-out of photos. Comic type caption blocks.
- kurzgesagt: the only channel with true camera and 3D-feel: extruded gradient title that zooms through, exponential zoom into a planet, zoom into a map marker, circle-grows scene change, radial blur, vertical scroll with counters, pendulum and bounce object physics, flat characters that rise in.
- ExtraHistory: hand-animated 2D: stick walk cycles, held 2-frame idles, diagonal wipes, pans and zooms on a flat painted background, club and arm swings, staggered peek-a-boo rises; block captions.
- nivedan.ai25: cream backdrop with logo tiles swapping by hard cut, drop shadows, a red slash drawn over a logo, serif italic one-word captions, head and screen recordings cut hard.

## 3. Top 10 patterns to build first

Ranked by how often they appeared in the talking-head set looked at (saraev x3 accounts, distilledai, nickautomates, arjay, marcin; 12 shorts). Frame numbers at 12 fps; give each easing as a CSS cubic-bezier.

| # | Pattern | Seen in | Implementation hint (HTML/CSS keyframes, Blender where noted) |
|---|---|---|---|
| 1 | Word-timed caption with key-word highlight | 12 of 12 | Use word timestamps from the transcript. Per word a span with `animation: wordIn 2f steps` from `opacity .3` to `1`. Key word gets a highlighter box (background-size from 0 to 100% over 3 f). First word of a new phrase: `scale(1.25) rotate(-1.5deg)` to `scale(1) rotate(0)` in 2 f, `cubic-bezier(.2,1.4,.4,1)`, plus a raised shadow for those 2 f. |
| 2 | Hard cut with caption and title continuity, split-layout variant, punch-in jump cuts | 12 of 12 | Keep caption and title in a layer above the cut. Punch-in: a clip variant with `scale(1.12)` anchored on the face, switch at sentence boundaries. Split layout: graphic top 55%, head in a stitched or rounded frame at the bottom. |
| 3 | Blur-fade-settle entrance for cards, screenshots, badges | about 7 of 12 | Keyframes over 3 f: `opacity 0.3 to 1`, `filter blur(10px) to 0`, `translateY(12px) scale(.96) to none`, `cubic-bezier(.16,1,.3,1)`. Reuse the same class for text lines, laptop mocks (start 40 px lower) and end card (start from below the frame edge). |
| 4 | Staggered list and badge pop with leader | distilled 3 of 3, saraev fan and step cards | Each item gets `animation-delay: n*83ms` (1 f), pop from scale 0 to 1.15 to 1 over 3 f. Active item fills with the accent colour. Shrink to a legend corner along an arc over 4 f (translate plus a 2 deg rotate), `cubic-bezier(.5,0,.2,1)`. |
| 5 | Mascot sprite acting (pixel sprite, frame-by-frame, idle loop) | saraev 4 of 4, distilled chicken 3 of 3 | Sprite sheet with 2-3 poses played by `steps()` at 6 fps; walk along an edge at 3 px per f; entrance pops from scale 0 near a gesture; props swapped per scene. Blender is not needed here. Our current fade or float is replaced by pose changes. |
| 6 | Mascot-led sheet wipe transition | distilled 3 of 3 | Mascot crosses left to right over 9 f; the sheet (cream with an orange stitched border element) translates from -100% to 0 over 5 f, holds 1 f, translates 0 to +100% over 5 f; the cut happens at full cover. Edge ahead of the mascot by about 3 f. Mirror it for the reverse direction. |
| 7 | UI-demo motion: highlight sweep, selection handles, typewriter, cursor | nickautomates 2 of 2, arjay 1, eric 1 | Highlight: an absolutely positioned bar whose `scaleX` goes 0 to 1 over 3-4 f behind a text span. Typewriter: `steps(n)` width reveal. Selection box: 1 px accent border and four 6 px handles that pop in on the element. Cursor: a path along a curve with `cubic-bezier(.4,0,.2,1)`, 8-12 f per move, click = scale .85 for 2 f. |
| 8 | Kinetic type line (slide-up with blur) and wipe-reveal label | saraev 2 of 4 | Line enters at `translateY(40px)` with blur(8px) to 0 over 2 f, `cubic-bezier(.16,1,.3,1)`, previous line stays. Wipe: `clip-path: inset(0 100% 0 0)` to `inset(0)` over 4 f with the sprite on the leading edge. Underline-to-box morph: a bar `scaleX` 0 to 1 over 3 f then `height` grows to a box over 2 f. |
| 9 | Draw-on lines and linked objects (threads, slashes, tags) | distilled 1, nivedan 1 | SVG paths with `stroke-dasharray` and `stroke-dashoffset` from length to 0 over 2 f. Attach tags with a pop (as 4) at path ends. Cut: scissors rotate 2 poses over 4 f, the cut tag falls with `rotate` to 45 deg and a swing back, 4 f, ease-in. Red slash: one dash-draw over 3 f. |
| 10 | Card push-in, card-to-fullscreen expand, ambient drift | eric 1, marcin 1, distilled ambient 1 | Push-in: inner element `scale(1)` to `scale(2.2)` over 6 f, `cubic-bezier(.2,.8,.2,1)`, blur on f1, origin on the crop point. Expand: FLIP a small card to 100% width and 3 deg rotation to 0 over 4 f. Ambient: infinite `translate(+-3px)` and `rotate(+-1deg)` with 2-3 s period on notes, cards and badges. |

Notes for the build:

- Pattern 1 is the most visible gap in our output (we fade and float props, the refs act and time to the word); patterns 5, 6 and 9 are where "objects act" happens in the best example (the_distilledai/b73VA1Eu0Cc).
- Blender (the existing prop renderer) fits the objects that need depth: 3D extruded title (only seen in kurzgesagt, so lower priority for talking-head work), planet or map zoom, pendulum and bounce physics (kurzgesagt/39Hc0MZtE4w@46.5). For the sprite and paper style a sprite sheet in HTML is cheaper and matches the refs.
- Unclear at 12 fps (do not copy blindly): the exact easing of the punch-in at the_distilledai/b73VA1Eu0Cc@12.8 (cut or very fast zoom), spring overshoot of sub-3-frame pops, whether the kurzgesagt zoom into the planet is a single exponential curve or two stages, whether any slow camera drift runs under the paper illustrations (none visible in the windows looked at).
