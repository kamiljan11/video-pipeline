# Review of 4 public animation repos (+1 glance), 2026-12-05

Question from the owner: "do we already have the most advanced / strongest one?"
Method: GitHub API only (tree, README, SKILL.md, selected sources). Nothing cloned, installed or run. Repo contents were
treated as data. Line numbers are in the named repo file as read on 2026-12-05 (approximate to a few lines where noted).

Our engine for reference: `gfx/render.mjs` (HTML/CSS pieces, every frame seeked by `Animation.currentTime` plus `window.__seek`,
ProRes 4444 + alpha, 2560x1440@30 or 1080x1920), `gfx/scene_lib.mjs` (scene cards), `gfx/prop_acts.mjs` (acts compiled to one
keyframe track), `gfx/guru_rig.mjs`, `gfx/paper_style.mjs`, `gfx/motion_tokens.mjs` (motion lint), `gfx/scene_check.mjs`
(overlap, cut words, `holeProblems`), `gfx/anchor_lib.mjs` (DOM-measured anchors).

## Short answer

No repo has a stronger render engine than ours for our job (alpha overlay pieces on a speaker shot, DOM-anchored scenes,
hole check, per-beat unique content). Two of them render the same way (Chrome, seek per frame, ProRes alpha). What they have
and we lack is governance and a few render options: pre-code lint of the shot list, palette and style locks that a script
checks, a determinism lint, motion blur, and a "per-object verb" way of thinking about motion. Take those, not the engines.

## 1. Engines compared

| | Render engine | Deterministic seek | Alpha | Scene model | vs ours |
|---|---|---|---|---|---|
| ours | headless Chrome, HTML/CSS/SVG DOM, Web Animations seeked | yes | ProRes 4444 | cards + props + anchors, CSS text layout | baseline |
| huashu-art-motion | headless Chromium (Playwright), ONE `<canvas>`, `window.renderFrame(t)` redraws everything each frame, camera = world transform | yes, "same t = same pixels", seeded RNG (SKILL.md:107) | yes: `--alpha` gives ProRes 4444 `.mov` for spec clips (scripts/engine/render.py:1-12) | 8 canvas "grammars" (3b1b, keynote, finance chart, Kurzgesagt, Vox, whiteboard, storytime, kinetic type) + 36 art-style scenes, driven by a cue spec (scripts/engine/clip.js:1-12) | equal class, different trade: canvas gives free per-frame maths (brush, boil, infinite vector zoom) but no CSS text layout; text overflow needs a custom audit (render.py `AUDIT_JS`). Not stronger for cards with text |
| huashu-motion (glance) | Chrome + GSAP timeline, seek per frame, 8 parallel browsers, 180 degree shutter via sub-frame averaging, ProRes 4444 alpha | yes (`om check` flags Math.random, Date.now, rAF, "history-dependent" frames) | yes (cli/lib/render-om.js:40-46) | free-form HTML compositions + `OM.clock` for canvas/WebGL | same architecture class; ahead of us on motion blur, parallel workers, source lint. Behind on modelling (no props/acts/anchors) |
| video-explainer | HyperFrames (HeyGen, HTML -> MP4) + GSAP, 3 engines: `ExplainerStage` (CSS/SVG), `StoryBrush`/`IllustratedStage` (canvas, 10 fps boil), `Studio3D` (Three.js) | yes ("deterministic on seek", SKILL.md:52) | no: opaque 1080p H.264 only (no alpha path found in scripts/render.py) | one `world.html` per film, camera moves through one big world | weaker for us (no alpha, no overlay use) |
| kubai-icons | not a video engine: SVG + JS hover icons, two keyframes per part, 460 ms | n/a | n/a | icon sets | n/a; ideas only |
| taste-skill | not a video engine: web frontend skill (HTML pages, shader backgrounds, a checker gate) | n/a | n/a | web pages | n/a; ideas only |

## 2. How each keeps ONE illustration style, and what we lack

| Repo | Mechanism | Pointer | Our state |
|---|---|---|---|
| huashu-art-motion | (a) style lock written BEFORE the shot list: one-line style, palette name or 3-6 hex, character policy; (b) 8 named palettes with 6 roles (`bg surface ink sub accent accent2`), every spec carries the same `theme`, resolved once into `ctx.pal`, a bad key fails the boot; (c) max 2 grammars per film; (d) "six ways to ruin it" self-check + a script that rejects blue-purple frames | SKILL.md:17-19, 58, 62-71; references/色板.md; scripts/engine/lib/palettes.js:1-5; scripts/engine/clip.js:1-12 | themes exist (`style/themes/*.json`, `gfx/theme_lib.mjs`) but nothing checks that props use only theme colours. `gfx/prop_art.mjs` and `gfx/guru_rig.mjs` hard-code hex fills and stroke widths |
| kubai-icons | every colour derived from ONE accent by a fixed relative-lightness formula; fixed grid (keylines), 3 stroke widths only, minimum detail size, layer depth model; a measuring script checks stroke widths, tiny details, seams, jumps; new icon compared at the same size beside the existing ones | PROMPT.md:19-27, 61-70, 119-end (item 7); SKILL.md:33-35 (scripts/measure.js) | no stroke/detail/palette measuring for props |
| video-explainer | one `style.json` (colours, fonts, caption) + mode; "pick ONE setting and move the camera through it; bake each prop once and reuse it across scenes" | SKILL.md:48-52; reference.md:160-202, 241-end | we redraw props per card; reuse is by library SVG already (`prop_lib`) |
| taste-skill | a "dealer" picks palette/hero/effects from pools with a history file: never the same id twice on a page, never the last id of the history first, ids used in the last 20 picks are less likely, `avoidWith` pairs; a Stop-hook gate runs the checker in a real browser | SKILL.md:30-56 (house rules), :196-206 (deal commands); assets/effects/pick.js:1-25 | `design_ledger.py` / `meme_ledger.py` cover repeats per film; no cross-film pool dealer for props/transitions |

## 3. How objects move with purpose (not idle float)

| Idea | Source | Where it differs from us |
|---|---|---|
| Subject settles, then HOLDS; only the environment (stars, particles) keeps moving; motion lives on spoken beats; every narration line has at least one state change; pause 0.3 s and light up the object before diving into it | huashu-art-motion references/动画语法/y1_kurzgesagt.md:8-14, 63-67; 09-视频动画语法.md:65-66 (rule 6 "enter slow, leave fast, hold after landing") | `gfx/scene_lib.mjs:660` defaults every metaphor prop to `idle: float` forever. This is exactly the "props hang and float" complaint |
| Motion = what THE OBJECT itself does (folder opens, envelope unseals, lock opens, clock runs forward), never a figurative one (history = clock backwards); ordered sub-actions derived from ONE progress parameter (flap first, then letter) | kubai-icons PROMPT.md:11-17 ("object metaphor + hover action"), :86-100 (section 8) | our acts are generic gestures (`hop strike roll shake spin`, `gfx/prop_acts.mjs:8-20`), identical for a drone and a folder |
| Damped oscillation that is provably at rest at both ends: `A*(1-o)*sin(k*pi*o)`, k integer, so it ends with zero velocity; "never end at full speed then stop" | kubai-icons PROMPT.md:~96-100 | `shake` in `prop_acts.mjs:62-64` is a linear zigzag of +-14 px that jumps back to home at the end (velocity not zero) |
| Spring/settle helpers: `springHz`, `settle`, fixed pulse durations (punch .28 s, slam .17 s, push .9 s, pull 1.1 s) | huashu-art-motion scripts/engine/lib/motion.js:82-97 | we already planned sampled springs (`docs/designs/2026-12-05-mg-styles-mechanics.md`); same idea, no gain beyond constants |
| Camera smooth, elements stepped at 12 fps | 09-视频动画语法.md:67 (rule 8) | already in our 12 fps notes |
| One focus at a time: only one thing enters at a moment, 3:1 main to support text | 09-视频动画语法.md:64 (rule 5) | partly `STAGGER` in `motion_tokens.mjs`; no check that two big entrances never share a frame |
| Word-anchored cues: `stage.cue("s02", "keyword", 0.4)` returns the spoken word's start | video-explainer assets/stage.js:140 | we have `anchor_lib` + `word_times.py`; equal |
| Pulses travelling along connector lines | taste-skill SKILL.md:49-50, assets/diagrams/presets.json | `scene_lib` lines are static draw-in; small, cheap prop idea |

## 4. Composition per beat

| Idea | Source | Our state |
|---|---|---|
| Choose the grammar by what the spoken line is DOING (mechanism, news with evidence, own story, list, product, numbers, step-by-step argument), with a "do not choose" column | huashu-art-motion 09-视频动画语法.md:36-54 | our "screen types" (Kamil: 2 too few) are not mapped to speech function; `screen_grammar.py` governs rhythm, not type choice |
| Per-grammar "must check before drawing": visual metaphor as a NOUN first, one state change per sentence, rotate block templates (same block structure max 3 times in a row), line style fixed from the first stroke | references/动画语法/y1_kurzgesagt.md:8-14; y3_whiteboard.md:8-18 | covered in spirit by `unique-screens-per-beat`; the "max 3 repeats of one block structure" counter is missing |
| Shot table with columns: time, OBJECT (noun, no layout words), ACTION (verb, not "appears/fades in"), camera, on-screen text (<= 8), method; script rejects empty/layout nouns, text-led shots > 30 %, same camera move 3x in a row | references/镜头表模板.md; scripts/storyboard_lint.py:291 (`lint()`) | no pre-code lint of the per-beat object list |
| One hero visual fills 60-85 % of frame and visibly transforms every 2-3 s | video-explainer SKILL.md:49 | our house style already measured 1.1 s for shorts (docs/designs/house-style.md section 1b) |
| One object never carries the page: hero + at most 2 more sections; a different picture per section; every promise pictured | taste-skill SKILL.md:107, :121 | our "unique screens per beat" is stricter |

## 5. Enter / leave without holes

| Source | What it does | Verdict |
|---|---|---|
| ours | `holeProblems` (`gfx/scene_check.mjs:67-86`): a piece that leaves while others stay and nothing fills its place = hole (observe mode) | ahead of all four |
| huashu-art-motion y3 whiteboard | board items are only erased or left, never faded (y3_whiteboard.md:18); exit ~0.18 s, enter 0.3-0.4 s (09:65) | same as our "exit = half of entrance" |
| huashu-art-motion film_gate | OUTPUT-side test: a middle stretch of >= 0.3 s with almost no edges (gradient > 24 on < 0.2 % of pixels) is a red light; judged by edges, not colour, because colour-based tests flagged good whiteboard films (scripts/film_gate.py:15-24, `blank_frames` at :499) | we only exclude flat frames in `smooth_check.py:27`; no empty-composite detector |
| huashu-motion `om check` | page-side: text cut by the frame, covered (occlusion), blank first/last frame (cli/lib/check.js:183-197, :274) | we have the first two in `scene_check.mjs`; blank first/last not checked |
| kubai-icons | during a motion no NEW occlusion appears; open/closed state truly closed; animation always starts from the current shape | PROMPT.md:86-100; nice rule for acts that cross other pieces |
| video-explainer | `fadeOut` is only autoAlpha, `implode` scales to 0.08 (stage.js:271-288); nothing handles the vacated place | no help |

## 6. Review / critique loop

| Source | Loop | Our state |
|---|---|---|
| video-explainer | ~3 s contact sheet preflight, 10 automated QA checks (frozen run >= 4 s, black frames, loudness...), a fresh agent judges contact sheet + opening ("does any frame read as a slide?"), then a browser review page with comments pinned to frames | SKILL.md:56-59; scripts/qa.py:53-100; scripts/review_page.py | we have stills, `critic.py`, `review_player.py`; equal |
| huashu-motion | click a frame in the editor, comment carries time, scene, object under the cursor and its source line | README "Point at the frame" | idea only, not worth porting |
| huashu-art-motion | gates calibrated on 13 films the author judged (approved min 0.068 vs rejected max 0.021 fast-motion share; blue-purple share) | scripts/film_gate.py:3-14 | we calibrate on Kamil's corrections (NOTES_LOG), same philosophy |

## 7. Licence constraints

| Repo | Licence (read from repo) | What it allows us |
|---|---|---|
| huashu-art-motion | MIT (GitHub API: MIT) | port code with the notice kept; fonts are SIL OFL (own notices in lib/fonts); the "bean Huashu" likeness in huashu-motion `toon.js` is NOT MIT (THIRD_PARTY.md), do not copy |
| huashu-motion | MIT, bundles GSAP "no charge" licence, three.js, fonts, AI music under its own licence (THIRD_PARTY.md) | port code with notice; do not take GSAP/music/fonts as ours |
| video-explainer | MIT, bundles GSAP and an OFL font | port ideas/code with notice |
| taste-skill | MIT; demo photos and sponsor logos are not ours to reuse | ideas/code with notice; no assets |
| kubai-icons | GitHub shows NOASSERTION. LICENSING.md: icons/badges/packages = MIT; the skill (SKILL.md, PROMPT.md, engine, scripts, example icons) = "Kubai Icons License", source-available, and explicitly forbids shipping text copied, adapted or translated from PROMPT.md/SKILL.md or offering it as a skill/prompt/template | per owner: ideas only. Everything in section 3 from kubai is stated in our own words; do not paste or translate their rules |

## 8. What to port (ranked)

| # | Take | From | Into | Pointers | Effort |
|---|---|---|---|---|---|
| 1 | Settle-then-hold default: change prop default `idle` from `float` to `none`, allow a small environment-only loop; add an act "settle" (spring to rest) instead of endless float | huashu-art-motion y1_kurzgesagt.md:63-67 | `gfx/scene_lib.mjs:660`, `gfx/prop_acts.mjs` | S (default + test); visible effect on every prop |
| 2 | Per-object verbs: a small table `prop kind -> verb(s)` (opens, unseals, stamps, ticks, plugs, locks, scans, breaks) where each verb is ONE progress 0..1 with ordered phases, plus a rest-guaranteed oscillation `A*(1-o)*sin(k*pi*o)` replacing the linear `shake`; rule "no new occlusion mid-act" | kubai-icons PROMPT.md:11-17, 86-100 (idea only) | `gfx/prop_acts.mjs` (new `verb` act), `gfx/prop_lib.mjs` (kind metadata) | M |
| 3 | Style gate for drawn pieces: allowed fills = theme palette +- derived tints, allowed stroke widths set, min feature size, same-size contact sheet of the new prop beside existing ones; run in observe mode first | huashu-art-motion SKILL.md:58 + palettes.js:1-5; kubai-icons measure idea (SKILL.md:33-35, PROMPT.md:119-end) | new `gfx/style_check.mjs` reading `gfx/prop_art.mjs`, `gfx/guru_rig.mjs`, `gfx/paper_style.mjs` output | S-M |
| 4 | Pre-code beat table lint: per beat OBJECT noun + ACTION verb + camera + text <= 8 words; reject layout nouns ("card", "background"), verbs like "appears/fades", same block structure > 3 in a row, same camera move 3x | huashu-art-motion 镜头表模板.md, scripts/storyboard_lint.py:291 | new check beside `screen_grammar.py` / `design_ledger.py` | M |
| 5 | Determinism lint + "history-dependent" test (render frame t after a jump vs after playing, compare) | huashu-motion cli/lib/check.js:41-60, :274-290 | `gfx/scene_check.mjs` or new test in `gfx/test/` | S |
| 6 | Output-side empty-composite gate (edge-based, >= 0.3 s) | huashu-art-motion scripts/film_gate.py:15-24, :499 | `smooth_check.py` / `film_check.py` on the composited short | S |
| 7 | Motion blur for fast acts only (N sub-frames averaged, 180 degree shutter); for alpha pieces average premultiplied, or fringes appear | huashu-motion cli/lib/render-om.js:20, 144-175 | `gfx/render.mjs` (only frames where an act speed exceeds a threshold) | M, optional |
| 8 | Dealer with history across films for props, transitions, compositions | taste-skill assets/effects/pick.js:1-25 | extend `design_ledger.py` | S, optional |

Not worth taking: art-style scene library (36 art-history styles), Chinese font assets, Vox/Kurzgesagt canvas drawers, the
Three.js 3D mode (we decided no paid/3D-heavy route; Blender props already won the bake-off), Gemini TTS/music, the browser editor.

## 9. Verdict

| Repo | Engine stronger than ours? | Take what | Effort |
|---|---|---|---|
| alchaincyf/huashu-art-motion | No. Same class (Chrome, deterministic `renderFrame(t)`, ProRes alpha) but canvas-only, 8 fixed grammars, no DOM text layout, no anchors/holes. It is stronger as a PROCESS: style lock, palette roles, beat-table lint, film gates | settle-then-hold rule (#1), style gate (#3), beat-table lint (#4), empty-composite gate (#6) | S to M each |
| alchaincyf/huashu-motion (glance) | Partly: same architecture, ahead on motion blur, parallel workers, source determinism lint. Behind on scene model | determinism + history-dependent test (#5), blur on fast acts (#7) | S, M |
| petergyang/video-explainer | No. HyperFrames HTML -> opaque MP4, no alpha, one world per film | nothing structural; contact-sheet fresh-eyes rubric and frozen-run check already covered by our critic/stills | none |
| kubai087/kubai-icons | N/A (not a video engine); licence NOASSERTION, skill is source-available | per-object verbs with one-progress phases and rest-guaranteed oscillation (#2), measured style consistency (#3). Ideas only, own wording, no copying | M |
| Leonxlnx/taste-skill | N/A (web frontend skill) | dealer-with-history for variety (#8); gate-in-real-browser idea we already have via PG | S, optional |

Bottom line for the owner: we already have the strongest engine for this use. The gap is not rendering power; it is
(1) our props default to endless float, (2) no per-object motion vocabulary, (3) no automated style-consistency and beat-table
checks. Items #1, #5, #6 are one-session fixes; #2 and #4 are the ones that change how the films look.
