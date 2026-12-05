# Motion mechanics from mg-styles-15 (2026-12-05)

Source: github.com/Vincentwei1021/mg-styles-15 (MIT; copying mechanics with attribution is fine, so credit it in CREDITS when we port).
15 ten-second films, each a page with `window.renderAt(t)` captured frame by frame in headless Chrome: the same idea as our
`gfx/render.mjs`. Read through the GitHub API only; nothing was run. Demos studied: 18-hanazi, 19-paperclip, 05-cel-boil,
01-flat-vector, 20-pixel, 06-collage, plus `harness/render.mjs`, `rubric.md` and `prompts/*.md`. Line numbers below are in
their files (`demos/<n>/index.html` unless noted).

Problem to solve (owner): our props hang and float; in good shorts objects ACT, characters animate, text has depth.

## The one idea behind all six films

Nothing is a CSS ease. Every frame is a pure function `f(t)` built from a few closed-form pieces:

1. **Damped spring** for entrances and settles: `1 - e^(-z*w*t) * (cos(wd*t) + z*w/wd * sin(wd*t))`
   (18-hanazi:51-54, z=.517 w=22 gives peak 1.15 at frame 5, 1.01 at frame 8; 01-flat:50 frequency form).
2. **Damped cosine "wobble"** for anything that gets hit: `exp(-k*dt) * cos(2*pi*f*dt)` (19-paperclip:60, `wob(dt,f,k)`).
3. **Damped kick** for camera/shake: `A*exp(-k*u)*sin(2*pi*f*u)` on x, a phase-shifted cos on y, a little on rotation
   (18-hanazi:59-62, `kick(t,t0,A,k,f)`).
4. **Velocity from the same spring drives squash**: `k = springV(t)/(2*pi*f) * amt` then `scale(s*(1+k), s*(1-k))`
   (01-flat:53-57, `pop()`; amt ~ .12 = the "10 % squash and stretch").
5. **Cues**: one JSON of event times that both picture and audio read (see last section).

Everything else (text, stickers, boil, camera) is these pieces plus layered drawing.

## Porting constraint on our side

Our pieces are HTML with CSS keyframes and time-absolute delays; JS closed-form maths is not available inside a keyframe. Two
ways round it, both already half there:

- **Sample at build time** (what `gfx/prop_acts.mjs:actsTrack` already does): evaluate the spring/wobble in JS at 30 fps and emit
  one `@keyframes` with a stop per frame (`animation-timing-function:linear`). A 0.6 s spring = 18 stops. Exact, seekable, and the
  motion lint (`motion_tokens.mjs`) does not need to know.
- **CSS `linear(...)` easing** (Chrome 113+; verify our bundled Chrome first): the same samples as one easing function, so the
  keyframes stay 2 stops. Not verified here; the sampled-keyframes route works everywhere.

A single helper `springKeys(f, z, amt) -> [[t, s, k]...]` in `motion_tokens.mjs` serves every mechanic below.

---

## 1. Text depth (extrude, stacked strokes, sticker border, tilt)

| | |
|---|---|
| Name | Layered "hanazi" text |
| How | `HZ()` 18-hanazi:75-95. Per glyph, back to front: (a) extrude copy at `y+ext` and (b) at `y+ext/2`, both filled AND stroked with a dark colour, stroke width `2*(white+outer)`; (c) outer coloured stroke (`stroke-linejoin:round`); (d) white stroke `2*white`; (e) gradient fill (3 stops, top light to bottom saturated, e.g. `#FFFBD6 > #FFE23A > #FF9A1F`); (f) gloss: white gradient 55 % to 0 over the top 46 %. A soft `feDropShadow` (dy 12, blur 11, opacity .36) on the whole group (:182). Typical numbers at 172 px type: white 13, outer 12, ext 16, extrude colour = a darker shade of the outer colour. `skewX(-7/-8)` for the tilted, comic look (:80). |
| Looks like | Fat sticker lettering with a hard 3D "block" underneath, a white rim and a shiny top. Reads as an object, not as text. |
| Real 3D tilt? | No. The repo has zero `perspective`/`rotateX` (grep over the six demos). "Depth" is the stacked offsets plus shadow plus per-letter rotation. |
| Port | CSS only, no SVG needed: `-webkit-text-stroke` is centred, so use `paint-order: stroke fill` with `-webkit-text-stroke: 26px #fff` (white rim), and build the extrude with a stack of `text-shadow` steps: `0 4px 0 D, 0 8px 0 D, ... 0 16px 0 D` (every 2-4 px; hard shadows, blur 0) plus one soft shadow last. The outer coloured stroke needs a second layer: a pseudo-element `::before{content:attr(data-t)}` behind with a wider stroke. Gloss = `background-clip:text` gradient on a third `::after`. 4 layers per word, all static; only the wrapper animates. Gives us a reusable `.hz` class with CSS variables `--fill --rim --outer --ext`. |

## 2. Per-letter / per-word kinetic text

| | |
|---|---|
| Name | Spring pop with stagger, drop-in, rotate-in, hold wiggle, squash-hop wave |
| How | `charXf()` 18-hanazi:97-108. Per char: scale = spring(u, z .517, w 22) (0 to 1.15 to 1 in ~8 frames); y = `-drop * (1 - spring(u,.55,20))` with drop 90-110 px (falls in from above); rotation = `r0 * (1 - spring(u,.45,18))` with r0 = +-16..24 deg alternating by index (odd chars one way, even the other); after 0.22 s a "hold" ramps in: rotation +-1.8..2.2 deg and y bob 3-4 px at 1.15 Hz, per-char phase `x*.013`, plus 1.2 % breathing scale at 2x frequency. Stagger: 2 frames per char (`title:[.2,.267,.333,.4,.467]` in cues.json). Appear 2-3 frames AFTER the voice/visual moment. Exit: `popOut` 1 to 1.12 over 0.05 s, then cubic shrink to 0 over 0.12 s (:109). Rhythm wave (:431-438): on each beat every letter squash-hops, delayed `i*2` frames: pre-squash .11, parabola hop 40 px (`4k(1-k)`), airborne stretch -.07, landing wobble `.13*exp(-3w)*cos(7.5w)`. |
| Looks like | Letters bounce in one after another, then stay alive (breathing, wiggling) instead of freezing; on the music beat the whole word hops like a chorus line. |
| Port | Wrap each char in `<span style="--i:N">`. One shared `@keyframes pop` sampled from the spring (about 10 stops), `animation-delay: calc(var(--at) + var(--i)*2/30 s)`. The hold wiggle is a second looping keyframe on an inner span (period 0.87 s, `animation-delay` offset by `--i` for phase) so it never fights the pop. Beat hop = the same sampled "hop" track as the prop act `hop`, with delay `i*2` frames. Words: stagger 3 frames (our `STAGGER.word` already). |

## 3. Line boil

| | |
|---|---|
| Name | Re-rolled wobble every 2-3 frames, plus exposure sheet |
| How | `boil()` 05-cel-boil `js/engine.js:154-162`: displace every point by 3D simplex noise `amp * N3(x/scale, y/scale, z)` with `z = seed*2.371`, amp 1-2.4 px, scale 40-140 px; a new seed = a new drawing. Strokes and fills are boiled independently, and the colour fill is drawn off-register (`REG.dx,dy`), like a mis-aligned cel. Which seed: the exposure sheet `SCHED` (`js/scene.js:19-31`): 24 fps, frames 0-8 on twos, 8-24 on ones (fast action), 24-48 on twos, ... end hold on threes; `drawing(f)` returns `{id, step}` and the boil variant is `id % 4` (`id % 3` on threes, :28). So a still object cycles 4 drawings; a fast move gets a new drawing every frame. A paper-tooth image is multiplied at alpha .5 with a random offset per drawing (`drawTooth`, :117-125) so even the paper shimmers. 06-collage does the cheap version: positions quantised to 12 fps, resting pieces to 6 fps, jitter `+-2 px, +-0.4 deg` seeded by `hash(id, step)` (06-collage:46-53, 82). |
| Looks like | Hand-drawn "breathing" outlines; everything feels made by a person. |
| Port | Cheap and good enough for us, no simplex: (a) **SVG filter boil**: 3-4 `<filter>` copies, each `feTurbulence baseFrequency=.012 seed=N` + `feDisplacementMap scale=3-5`, and a keyframe on the piece that steps `filter:url(#b0)` to `#b1` to `#b2` with `steps(1)` every 2-3 frames (discrete property, swaps cleanly). (b) **Transform boil** for HTML props: a 4-stop looping keyframe `translate(+-1px,+-1px) rotate(+-.4deg)` with `steps(1)` every 3 frames (10 fps); set per-piece `animation-delay` offsets so pieces do not boil in unison. Do NOT boil text that must be read at small size, and keep the pixel mascot out of it (hard pixels). Cost: filters on large layers are slow in headless; apply to props and drawings, not full-frame. |

## 4. Squash and stretch, anticipation, overshoot

| | |
|---|---|
| Name | Pop with velocity squash; three-stage hop; smear frames |
| How | **Overshoot curve**: `cubic-bezier(0.34,1.56,0.64,1)` is their "classic MG overshoot" (01-flat:48); spring is preferred (above). We already ship the same curve as `EASE.pop`. **Squash from velocity** (01-flat:53-57): stretch while the spring is fast, squash at the turn, clamp k to +-.3, then blend k and s to exactly 1 after `pin` .9 s so no residual drift. **Hop** (01-flat:313): schedule = anticipation start `a`, take-off `o` (2-3 frames later), landing `l` (on the beat), arc height H (110-520 px); `hump(u)=4u(1-u)` for the arc. **Anticipation** also as a pose: a 2-frame "crouch" before each jump (20-pixel `heroPose`:446-455). **Impact squash**: land frame scale .972, next frame 1.01, then settle (06-collage `slap()`: a piece "drops from the camera": scale `1+.38u^2+.05u`, shadow collapses with `lift`). **Smear**: on a 1-frame exposure, a stretch drawing 150-300 % long along the path, then a "multiples" frame (05-cel `drawStrikeSmear` scene.js:282-300). Rule from the prompt: one main thing moves at a time; stagger 2-4 frames. |
| Looks like | Things have weight: they crouch, launch, stretch in flight, squash on landing, wobble to rest. |
| Port | Our `hop` already has crouch `sy .86`, rise `1.08`, land `.9`. Upgrade: (1) add x-compensation (`sx = 1/sy` approx: crouch is wider) so volume holds; (2) add the 2-frame take-off lead and a landing wobble track `1 - .035*wob` (3 stops); (3) replace `ease-in/ease-out` per segment with sampled arc (parabola) so the hop is a real arc with hang time; (4) smear: one frame at `scaleX(2.2) scaleY(.7)` with the prop's motion-blur ghost, only on fast `move`, `roll`, `strike` (1 frame = 33 ms, so it needs a dedicated 1-frame stop in the keyframe, not an ease). |

## 5. Secondary motion (follow-through, wobble)

| | |
|---|---|
| Name | Layered offsets and tails |
| How | Parts of one thing run the same spring with different phase/damping: title text rotation uses z .45 w 18 while scale uses z .517 w 22 and y z .55 w 20 (hanazi:99-101), so the parts land at different moments. Camera follow-through: kick on every impact (`kick(t, C.drop, 26, 7, 11)`, ie amplitude 26 px, decay 7/s, 11 Hz; weaker kicks 10-14 px on smaller hits, :363). 19-paperclip `jolt(t) = 8*wob(..)+3*wob(..)+...` adds a camera wobble on each sticker landing (:90 region). Pixel mascot hood tail: a separate sprite part chosen by mode (`'hang'` vs run-cycle tail offsets, 20-pixel:173-180): it trails the body by choosing a different tail frame than the body pose. Idle: 2-pose breathe swapped every 12 frames (`idle0/idle1`, :453). Hand-held camera: value noise at .9 Hz (7 px) + 2.3 Hz (2.5 px) + rotation .32 deg (hanazi:57-58, `hand()`). |
| Looks like | Nothing stops dead; the parent moves, the child arrives later and overshoots. |
| Port | (a) **Parent/child nesting**: our prop wrapper (acts) and idle inner (float) already nest; add a third level for "tail/accessory" with the same sampled spring delayed 2-3 frames and z .35 (more wobble). (b) **Impact kick** as a keyframe on the scene wrapper: 12 stops of `A*exp(-k*u)*sin(...)` on translate+rotate, triggered at every `bursts[]` time from `actsTrack` (those already exist). (c) **Hand-held**: one looping 6-8 stop keyframe of +-3-6 px, +-.3 deg, ~3 s period, on the camera wrapper only. |

## 6. Character pose swapping vs puppet rigs

| | |
|---|---|
| Name | State machine of named poses (pixel), brad-joint puppet + replacement frames (collage) |
| How | **20-pixel** (the one that fits our mascot): `heroPose(f)` (film.js:445-455) returns a pose name from state alone: velocity sign gives `up`/`down`; 2 frames before take-off `land` (crouch); run = 6 poses `run0..5` stepped every 3 frames (10 fps at 30); `skid`, `idle0/1` (12-frame breathe), `flinch0/1`, `cheer`, `get0/1` (arms up, flips every 6 frames then 12), blink on fixed frames (2 frames long, :547). A pose is data: `{bob, bf, ff, bh, fh, tail}` (body offset, back/front foot, hand, tail mode; :154-165). Pose offsets are whole pixels. Jump height = parabola `round(112*s*(1-s))` over 18 frames (:440). Outline is generated, not drawn: dilate sprite by 1 px in 4 directions (`outline()`, :116-123). Screen shake = literal arrays `[3,-3,2,-1,1,0]` over 6 frames (:702-703). **06-collage**: puppet with a brad (pin) as pivot, rotated segments, mouth = 2-3 replacement frames opening (`jaw` cues 1.33 / 1.67 / 2.0), all at 12 fps with +-2 px hand jitter. **01-flat**: the prompt names anchor-point rotation under null parents; I did not verify a limb rig in its code. |
| Looks like | Pixel guru reads as a living sprite: runs, crouches, jumps, reacts. Replacement frames feel hand-animated, rigs feel smooth. |
| Port | Our `gfx/pixel_sprite.mjs` already writes one crisp SVG per pose. Add (1) a **pose track**: JSON `[{pose, at}]` compiled to a `steps(1)` keyframe that swaps `background-image`/opacity of stacked pose layers (discrete, so seeking is exact); (2) **state to pose rules** as a tiny build-time function (`jump -> crouch(2f) up down land(2f)`, `talk -> mouth0/mouth1 every 3 frames on speech`, `idle -> idle0/idle1 every 12 frames`, `react -> flinch/cheer`); (3) 10 fps pose rate, but body offset on the 30 fps grid in whole pixels (`image-rendering:pixelated`, integer translate only). Puppet rig only for non-pixel drawn characters; for the pixel guru pose swapping is both cheaper and truer to style. |

## 7. Camera moves (push, pan, parallax)

| | |
|---|---|
| Name | World canvas + camera key list; snap push-ins; zoom with anchor |
| How | **19-paperclip**: one tall world (2400x5900); camera is a key list `{t,x,y,z,r,move,anchor,swing}` in cues.json (long file, 14 keys); move types `drift` (smoothstep `u^2(3-u)/2`, tiny), `fly` (d3 `interpolateZoom` with rho .85 = van Wijk arc: zoom out while panning far, zoom in at arrival), `pull` (rho 1.25), `track`, `hold`. Zoom interpolated in log space (`exp(lerp(log z0, log z1, e))`) so it feels constant-speed. **Anchor trick** (:77-86): the anchor world point travels in screen space, so a pull-out stays centred on one object, plus `swing` = `3.5*sin(pi*e)` deg roll mid-move. Curves: `bezier(.62,0,.22,1)` fly, `(.5,0,.08,1)` pull. Camera jolt added on landings (`jolt`). **18-hanazi**: still photo plates, zoom = scale 1.0 to 1.08 creep; "snap push" = `outExpo` over 2 frames (+ 3 % overshoot gaussian over 1 frame), repeated 3 times at 5.25/5.5/5.75 s with growing kicks (9, 13, 17 px) and growing random shake `lerp(2,8)` px quantised to 30 fps (`plate3`, :159-171); punch-in on the eyes at `outQuart` over 4 frames; each "snap" drifts the focus point toward the subject (`fx,fy` lerp). **20-pixel**: integer zoom steps 8/10/12 on three beats, centred on a point; parallax = 3 layers at different integer speeds. |
| Looks like | Never a static frame; every beat is a decisive move that lands, with a micro-shake. |
| Port | Our `cam_fit` keyframes (scene_lib:1064) cover pan/zoom. Add: (1) **log-space zoom** (our zoom between two keys is linear; log feels even); (2) **snap push** preset = 2-frame `expo-out` + 1-frame 3 % overshoot, tied to `cues`; (3) **anchor-locked zoom** for "look at this prop": compute translate so the prop stays at its screen spot; (4) **roll swing** +-3 deg during big moves; (5) **parallax**: 2-3 background layers moved at 0.3/0.6/1.0 x camera translation (CSS: three wrappers fed the same keyframe with scaled translate). For talking-head vertical shorts keep push-ins <= 8 %, face and captions are the priority. |

## 8. Impact effects (speed lines, dust, shake, flash)

| | |
|---|---|
| Name | Burst, radial focus lines, rings, dust, flash frame, shake |
| How | **Burst "explosion box"**: star polygon with 2n points, outer radius jitter +-13 %, inner radius `1 - spike(.3)` with +-3.5 % jitter, vertex angle jitter `+-.045 rad`, seeded (18-hanazi:118-126, `burstD`), thick dark stroke 9-10 + yellow fill over a pink copy behind. **Focus lines**: 120 thin triangles from inner radius 470-730 to 1600, random width .0035-.0145 rad, vertical stretch 1.18 (`focusD`, :127-135); flash the whole set on the shock word. **Rays**: n alternating wedges `raysD`. **Rings**: circle radius `lerp(r0,r1,outQ(u))`, stroke width `w0*(1-u)^1.15`, 12 frames (01-flat:406, `ring`; on beat 3 + i*6 frames, so a 3-ring ping). **Flash**: a single full-frame white rect on exactly one frame (01-flat:697, frame 105). **Shake**: 2-frame arrival shake with scale 1.03 then .988 and position +9/-7 px (01-flat:700), or the kick above. **Speed lines**: 2 lines, round caps, only drawn while velocity > threshold (01-flat:95, 438). **Paper dust**: fibre flecks puff out for 2 steps (06-collage:102), cut-paper smoke puff = 4 overlapped circles, light rim + grey fill, 6 fps jitter, held 6 steps (:189-199). **Pixel**: coin/spark particles are closed-form parabolas `x0+vx*tau, y0+vy*tau+.5*g*tau^2`, bounce with 40 % restitution (20-pixel:466-478). Their extra: an audio hit and a camera kick on the same frame. |
| Looks like | Each hit has a flash, a ring, a few particles and a shake all within 6-12 frames, then silence. |
| Port | Our `bursts[]` from `actsTrack` is the trigger. Build a small `impact(at, kind)` generator that emits absolutely positioned elements with their own sampled keyframes: ring (`scale 0.3 to 2.2`, border-width `22px to 2px`, opacity out, 12 frames); 6-10 dust dots on parabolic arcs (precompute x,y per frame, `gravity` constant, seeded angle); 12-24 radial line wedges (conic-gradient with `repeating-conic-gradient` as a cheap version) for 4-6 frames; a 1-frame flash at 25 % white; wrapper kick 8-12 px, decay 8/s, 12 Hz. Burst polygon as an inline SVG path from `burstD`-style seeded code (we need ~12 lines of JS). Budget: at most one impact stack per second in a short, otherwise it becomes noise. |

## 9. Sticker / paper look

| | |
|---|---|
| Name | Die-cut sticker border, lifted-paper shadow, torn edges, tooth |
| How | **Sticker outline**: cut out the subject, then white outline of 10 world px: `dist = distance_transform(~mask); ol = clip(OUT + .75 - dist, 0, 1)`, the photo composited over white inside it (19-paperclip `tools/stickers.py`, `cutout()`); 2x asset resolution; remove the largest-component-only and fill holes. Runtime shadow: `drop-shadow(0 (6+34*lift)px (10+34*lift)px rgba(22,34,46,.26 - .08*lift))` (:69), so a lifted sticker has a longer, softer shadow, a landed one a tight dark one. **Slap** (:70-73): over 0.2 s the sticker goes from scale 1.3 and 6 deg rotation with `lift 1` to 1, 0 deg, `lift 0` (ease-in quad), then rings with `wob(dt,4.5,10)` scale `-3.5 %` and rotation `-0.8 deg`. **Collage**: `rimmed(img, r)` = draw the image 28 times around a circle of radius r, `source-in` fill cream `#F4EFE4`, draw the image on top (06-collage:78-83), r = 3.5 px; shadow `shadowBlur 5+34*lift, offset (3+24*lift, 5+34*lift)` colour `rgba(34,20,8,.36 + .08*lift)` (:63-66); torn strips = jittered polyline edges (`tornStrip`, :94-101); cut quads = corners jittered +-5 px (`cutQuad`); paper textures as repeating patterns (red riso, newsprint, kraft); 05-cel multiplies a paper-tooth image at alpha .5 with random offset per drawing. **Hanazi** stickers: stamp = scale 2.5 to 1 with `inQuad` in 0.13 s, rotation -24 to -14, then `1 - .09*exp(-16w)*cos(44w)` settle (:517-519). |
| Looks like | Cut-out pieces slapped on a surface: white rim, soft contact shadow, a little jolt, and a wobble as they settle. |
| Port | For props that are PNG/SVG: `filter: drop-shadow(0 0 0 #fff)` stacked 8 times does not give a clean rim; do it at asset time instead (our Blender prop renderer or a one-off script: dilate alpha by N px with Pillow, fill white, composite under). Then CSS only: `filter:drop-shadow(0 6px 10px rgba(0,0,0,.26))` on the static state, and a keyframe on the same `filter` from `drop-shadow(0 40px 44px rgba(0,0,0,.18))` to the resting one during the slap (filter animates per frame in headless, cost is OK for 1-3 props). Paper texture: one multiply-blend overlay `mix-blend-mode:multiply; opacity:.12-.15` image swapped between 3 offsets every 3 frames (`steps(1)`). Slap act: `scale 1.3 -> 1`, `rotate 6deg -> 0`, then the sampled wobble (-3.5 %, -.8 deg), shadow collapses at the landing frame. |

## 10. Cue sync

| | |
|---|---|
| Name | One cue sheet read by picture and sound |
| How | Every demo has `cues.json`: seconds (18-hanazi, 20-pixel, 19-paperclip) or integer frames (01-flat), with `fps`, `bpm`, `beat`, named events, per-char lists (`title:[.2,.267,.333,.4,.467]` = 2-frame stagger), and for 05 an `exposure` list. The page fetches it (18-hanazi:174), `audio.py` reads the same file (`json.load(open('cues.json'))`) and places every sound on the same time, so a visual hit and its sound are the same number. Rules in the prompt: visual appears 2-3 frames after the audio/voice moment; bed music on the 16th grid (120 bpm: 1 beat = 15 frames, a 16th = 3.75 frames; 05 uses 24 fps so a 16th = 3 frames); events on the beat get a kick, events between get none. Frame lookups: `F = t => Math.round(t*FPS)` and arrays indexed by frame for shakes (20-pixel:14, :702). The rubric (`rubric.md`) is a review pass: contact sheet every .5 s, strip around fast moves, score 7 dimensions, 5-10 fixes with timecodes; useful as our "second pair of eyes" before a render. Motion blur in the harness (`render.mjs:214-262`): `--mb 4 --shutter .5` renders 4 sub-frames per frame at `f + shutter*((s+.5)/MB - .5)` and averages them with ffmpeg `tmix`. |
| Port | We already map cue words to times (`wordTimes`, `markTimes`). Add a `cues` object per short: `{hit: [t...], beat: t0, punch: [...]}` derived from the transcript word times plus +2..3 frame offset, and feed `acts`, impacts, text pops and camera snaps from it so they are not hand-typed. Motion blur is the cheap win: render 3-4 sub-frames only on frames where a prop speed exceeds a threshold, average, and the fast `enter`/`roll`/`strike` stop strobing. |

---

## Ranked top 8 to port first (talking-head shorts, props, pixel guru mascot)

Ranking = visible gain per hour of work, given what exists (`prop_acts.mjs` tracks, `pixel_sprite.mjs` poses, `EASE.pop`).

1. **Sampled spring + wobble helper** (`springKeys`, `wob`, `kick` in `motion_tokens.mjs`) and use it in every act: `enter` overshoots and wobbles to rest, `hop`/`strike`/`roll` land with a damped settle instead of stopping. This is the root fix for "props hang": it replaces eases with physical settle. (sections 4, 5)
2. **Impact stack on every `bursts[]` time**: ring + 6-10 parabolic dust dots + 1-frame flash + 8-12 px camera/wrapper kick decaying 8/s at 12 Hz. Makes "strike", "roll", landings read as hits. (section 8)
3. **Pixel guru pose state machine**: pose track compiled to `steps(1)` swaps; rules `crouch(2f) -> up -> down -> land(2f)`, `talk` mouth swap every 3 frames on speech, `idle0/idle1` every 12 frames, blink 2 frames, `react` poses; whole-pixel offsets. (section 6)
4. **Layered "hanazi" text class `.hz`**: stacked hard `text-shadow` extrude (every 2-4 px), white rim via `paint-order` + text-stroke, coloured outer stroke on a pseudo layer, gradient fill + gloss, soft shadow, alternating +-16..24 deg rotate-in. Gives every caption/keyword depth with zero per-card work. (section 1)
5. **Per-letter spring pop + hold wiggle + beat hop**: 2-frame stagger, drop-in 90 px, rotate-in, then 1.8 deg wiggle and 3-4 px bob with per-letter phase so text never freezes; beat hop with 2-frame letter delay. (section 2)
6. **Sticker slap + shadow lift** for props and fact screenshots: scale 1.3 and 6 deg to rest in 0.2 s, shadow from long/soft to tight, then wobble `-3.5 %`; add die-cut white rim at asset time. (section 9)
7. **Camera snap push + hand-held drift + roll swing**: 2-frame `expo-out` snap with 3 % overshoot on key words, +-3-6 px looping hand-held drift, +-3 deg swing on big moves, log-space zoom. Cap at 8 % in talking-head shots. (section 7)
8. **Boil on props/drawings (transform steps, optionally SVG displacement) + cue-driven timing**: 10 fps `steps(1)` jitter on drawn props and doodles so they live while talking; plus a per-short `cues` object (+2-3 frames after the spoken word) feeding acts, impacts, pops and camera. (sections 3, 10)

Later / only if time: smear frames on fast moves, motion-blur supersampling (`--mb` idea), parallax layers, paper-tooth multiply, torn-edge shapes, brad-joint puppet rigs (not needed with pose swapping).

## Caveats

- Nothing here was run; behaviour is read from source. Numbers are quoted from their code; the look on our CSS pieces is untested until a localhost clip exists (see "test alternatives for real"): first clip to render should be mechanic 1 + 2 on one prop and one caption.
- Chrome `linear()` easing and `paint-order` on HTML text need a check against the Chrome our renderer uses before relying on them.
- Their demos are 10 s landscape/portrait films with hand-tuned frames; we port the maths and the layering, not the scenes.

Attribution (for CREDITS.md when ported): mechanics adapted from Vincentwei1021/mg-styles-15 (MIT).
