# Engine stack for auto-edited Shorts, 2026-12-05

Question from Kamil: "maybe it's a matter of picking the right engines, because then we get strong tools that whole teams
worked on". This doc tests that hypothesis per component and picks one engine to test first per component.

Inputs: seven component reports written today (music, sfx, character, drawing, motion-engine, speaker, text-anim) plus one
note on Craft Anything / EffectCraft. They are kept outside this repo in `ref-styles/2026-12-05/engines/<key>.md`. Every URL,
star count, licence and push date below comes from those reports (GitHub API, Hugging Face API and web pages read today).
Earlier surveys extended here, not redone: `research/REPO-SURVEY-2026-11-22.md`, `research/MOTION-GAP-2026-11-22.md`,
`docs/designs/2026-12-05-animation-repos-review.md`, `docs/designs/2026-12-04-drawing-bakeoff.md`.

Method limits: nothing was installed, cloned or run. Nobody listened to or watched the candidates' demos, except Kamil's
Nick Automates reference short, which was read frame by frame. Every "better quality" claim for a candidate is the vendor's
claim until our own test runs. Hard constraints: free, local on Linux (32 cores, 107 GB unified RAM, AMD Strix Halo iGPU, no
CUDA), licence OK for monetised YouTube with the weight licence checked separately from the code licence, headless, maintained.

## 1. The hypothesis, per component

Short answer: partly true. A mature engine is the real fix in two places, music timbre and drawing throughput. A team-made
asset library is the fix for sound effects. Everywhere else, our engine is already in the same class as the best free
option (Chrome for motion and text, RVM for matting), and the gap to the reference creators is assets, grammar and per-beat
decisions. No engine makes those.

| Component | Engine fixes it? | Where an engine really helps | Where the gap is not the engine |
|---|---|---|---|
| Music | **Partly, yes** | Our numpy synth (`music/gen_music.py`) cannot sound produced, and Kamil has heard "the same music" twice (`style/NOTES_LOG.md`). ACE-Step 1.5 (MIT code and weights) would give real timbre and unlimited genre variety. Recorded sample banks through FluidSynth fix timbre with no AI risk | Bed level and pumping target (refs sit 20-25 dB under voice, move 2.5-8 dB), mood per spoken beat, silence on confession beats, bass hit on cuts, variety ledger. Ducking is already solved (`assemble.py` sidechaincompress, `music_check.py`) |
| SFX | **Partly** (assets, not an engine) | Designed sample libraries (Kenney CC0, Sonniss GDC) and studio processing (pedalboard) beat band-passed noise | Biggest measured gap is wiring: `gfx_events.py` and `gfx/prop_acts.mjs` know every move and act to the frame, `music/make_beds.py` ignores them. The last short had 4 sounds in 57 s. Video-to-audio models are the wrong tool and none is licence-clean |
| Character (guru) | **Mostly no** | Bones, mesh deformation and blended state machines (Rive is the only candidate that passes the constraints on paper) | `gfx/guru_rig.mjs` has no per-part groups or pivots, so nothing can animate it in any engine. Blink, breathe, head tilt and settle are plain CSS/GSAP. Which beat gets which expression, and when the guru appears at all, is grammar. The guru is not yet wired into `scene_lib.mjs` or `render.mjs` |
| Drawing (props) | **Partly, yes** | Z-Image-Turbo (Apache-2.0, already on disk) plus palette snap and vtracer can draw any noun, which removes the 3-hand-coded-props bottleneck. Fluent Emoji (MIT) adds about 3,100 ready objects | Which object fits which beat, what it does (acts are generic), layout (guru about 10-15 % of frame width, 2 of 6 D3 frames had no drawn object, props outside cards). A single style comes from our post-processing (snap, trace, `paperSvg`, style gate), not from the generator |
| Motion engine | **No** | Three narrow helpers: motion blur, morph between arbitrary shapes, true springs. All three fit inside our renderer (GSAP plugins are already a dependency, CSS `linear()` needs nothing) | HyperFrames, Remotion, Revideo and huashu-motion are the same machine as ours (Chrome, seek per frame, ProRes 4444 alpha). The Nick Automates short is 0 % engine: real screenshots, a moving highlight box, one-word captions with a keyword pill, speaker in a tile |
| Speaker (matting, layout) | **No** | Three narrow places: hair edges on stills (BiRefNet-matting, MIT weights), edge colour cleanup (pymatting), speed on the AMD GPU (MIGraphX) | RVM is already a mature team-built video matter, and every newer one that may look better has non-commercial weights. The Richard Eve head-breaks-out-of-tile look is a compositing grammar we have not built. Pointing and gaze from MediaPipe never reach layout |
| Text / captions | **Mostly no, one exception** | The weak engine is libass (captions burned in through ASS). Moving captions into our own Chrome renderer is the one engine gain, and it needs no new library | Refs' text "depth" is a soft shadow or halo, a key word in a filled pill, sentence case, a display serif, layering in front of tilted cards. Those are style decisions and font assets |

Cross-cutting finding: in four components the signal already exists and does not reach the decision. Visual events do not
reach SFX, MediaPipe gaze does not reach layout, the guru rig is not wired into scenes, and captions live in a second type
system. That is wiring, and it is cheaper than any engine.

## 2. Recommended stack

One engine to test first per component, and the fallback that stays if the test fails.

| Component | Test first | Fallback (kept) | Licence (code / weights or assets) | GPU / local notes |
|---|---|---|---|---|
| Music | FluidSynth + GeneralUser GS / VSCO-2-CE driving our existing composition (palettes, moods, bar grid, ledger). Then ACE-Step 1.5 as the variety engine | Our numpy synth for anything the tests reject; YouTube Audio Library only if both tests fail | FluidSynth LGPL-2.1 (tool); GeneralUser GS allows commercial music creation; VSCO-2-CE CC0. ACE-Step MIT / MIT; training data not disclosed, so each track needs a Content ID check | FluidSynth CPU, seconds per bed. ACE-Step: docs say CUDA recommended, ROCm listed; Linux on Strix Halo unverified (open ROCm issues). 2B model under 4 GB VRAM; runs in our existing ComfyUI ROCm docker image (native ACE nodes) |
| SFX | Own event wiring (acts, moves, zooms -> `make_beds.py`), then Kenney CC0 packs as the sample bank | Current 16 numpy sounds, optionally through pedalboard | Kenney CC0; Sonniss royalty-free, no redistribution, no AI training; pedalboard GPL-3.0 (internal tool, not distributed) | CPU only |
| Character | Our own rig cut into groups with pivots, animated in our renderer (blink, breathe, tilt, anticipation, settle). Rive in parallel as the engine test | Current pose-swap guru | Rive runtime MIT; editor and CLI proprietary freemium, free exports may play a splash screen (must be checked frame by frame) | Rive plays in Chrome canvas/WebGL, no GPU needed. CLI is Linux x86_64 but the documented install is `curl | bash` (red flag, needs a signed download or Kamil's call) |
| Drawing | ComfyUI + Z-Image-Turbo -> palette snap -> vtracer -> `paperSvg` | LLM-authored SVG kit (`gfx/prop_art.mjs`) plus Fluent Emoji via Iconify for common nouns | Z-Image Apache-2.0; ComfyUI GPL-3.0 used as a tool; vtracer MIT; Fluent Emoji MIT; Iconify licence per set, allowlist in code | Existing ROCm docker image (kyuz0 Strix Halo ComfyUI); speed unverified (the earlier variant C run stalled at "waiting models", models now on disk). vtracer CPU |
| Motion | GSAP MorphSVG / DrawSVG / MotionPath + CSS `linear()` springs inside `gfx/render.mjs` | Today's cubic-bezier tokens and same-command morphs | GSAP standard no-charge licence (not OSI; commercial use allowed, video not named in the text); `linear()` is web platform | CPU. No engine switch |
| Speaker | RVM tuning (downsample ratio, clean settings), then pymatting edge colour for tile compositing | RVM as it is today | RVM GPL-3.0 code and weights (videos made with it are ours); pymatting MIT | RVM CPU ONNX today; the same file could run on MIGraphX (AMD lists gfx1151 for ORT 1.29; needs ROCm install) |
| Text | Captions rendered by our own Chrome renderer instead of libass | libass ASS (stays until parity passes) | ours; fonts OFL | CPU. WebGL (three.js) only if needed: GPU through ANGLE or SwiftShader with `--enable-unsafe-swiftshader`, since we launch with `--disable-gpu` |

Decision on a conflict between reports: the motion-engine report rates Rive BORROW IDEAS (GUI authoring), the character
report rates it TEST (new RML text format plus headless CLI). The character report read the newer agent docs, so Rive is a
TEST, but only after our own rig version A exists, because the cut-apart rig is needed by any engine.

## 3. Ordered test plan

Rules for every test (from existing working rules): real clips of our scenes, side by side on localhost; correction round =
previews only, no full render; heavy jobs through `systemd-run --user` with MemoryMax; outputs stay in the local `out/`
folder until Kamil has watched them; blind A/B labels where taste decides; junk moved to the dated to-delete folder.

Order = no-install tests first, then cheap installs, then heavy model tests. Effort: S = under half a day, M = about a day,
L = several days or a heavy install.

| # | Test | Input (our scene) | What we compare | Pass criterion | Effort | Install |
|---|---|---|---|---|---|---|
| 1 | SFX event wiring | short "AI zmyśla" (work_short_loop_2026-12-04), 57 s | sfx.wav before vs after mapping acts to sounds (strike->impact, enter->swoosh, hop->pop, exit->reverse swoosh) plus scene moves and zooms | at least 1 sound per act and per move; `sfx_classify` lock excess not worse; Kamil prefers wired version blind on >= 2 of 3 10 s clips | S | none |
| 2 | GSAP plugins + spring easing | same short: a prop morphs into another prop, an arrow flies along a curve to the speaker tile, a handwritten underline; every prop enter/hop act | A = opacity swap, straight move, `scdraw`, `EASE.pop`; B = GSAP paused timeline seeked per frame and `linear()` from a damped spring (z 0.5, settles in <= 18 frames) | B byte-identical across 2 renders; no morph glitch frame; one overshoot ending at zero velocity; `motionProblems` clean; render time <= 1.3x; Kamil prefers B on >= 2 of 3 beats | S | none (GSAP already a dependency); ADR-0003 widened beyond the count card |
| 3 | Captions in Chrome | work_short_bakeoff_D3, 0-15 s and 40-55 s | A = current ASS; B = HTML parity; C = ref style (as-said case, no outline, soft-lift shadow, key word in an accent pill, per-word rise 0.18 s) | B vs A word-on frames 0-diff over 105 events; Kamil picks C blind; gfx wall time +40 % at most; `scene_check` finds no caption over the face; 2 renders byte-identical | M | none |
| 4 | RVM knobs + head-out-of-tile composite | 10 s 1080x1920 clip of the speaker | ratio 0.2 / 0.25 / 0.4, clean on/off; hair at 200 % crop; flicker in 10 px edge band; seconds per frame | finer hair, flicker no worse, at most 2x time | S | none |
| 5 | Sampled music beds | short "AI zmyśla", 53.1 s, current bed ambient key 1 | ambient palette exported to MIDI, rendered with GeneralUser GS and VSCO-2-CE, vs our numpy bed; same mix, same gates | `music_check` 14-28 dB; Kamil prefers a sampled bed in >= 2 of 3 blind pairs | S | fluidsynth CLI + 2 sample banks |
| 6 | AI props pipeline | "AI zmyśla" short, 8 beat nouns, 4 fixed seeds each, "flat paper cut-out" prompt | palette snap -> vtracer cutout -> `paperSvg`, variant C2 next to D3 | Kamil names >= 6 of 8 objects without captions; on a shuffled sheet of 3 generated + 3 hand-coded props he picks generated ones no better than chance (<= 4 of 6); 100 % of fills in palette; <= 120 s per prop; SVG < 200 KB, no speckles | M | vtracer (models and docker image already present) |
| 7 | SFX sample bank + processing | same short, 3 clips of 10 s | v2 synth vs Kenney bank vs Sonniss folders vs synth through pedalboard (room IR, compression, soft saturation, +-1 semitone jitter), same loudness | Kamil picks a bank on >= 2 of 3 clips; licence logged per file; same file never repeats within 10 s | M | Kenney packs, selected Sonniss folders, pedalboard |
| 8 | Guru acting A vs Rive B | one real 4 s shock beat of the current short, 1080x1920, 30 fps | A = guru cut into groups with pivots, CSS/GSAP blink, breathe, calm->shock with anticipation, settle; B = same guru in RML (bones, sleeve mesh, idle/shock/settle state machine at the word timestamp) played by rive-wasm, 1/30 s per frame | no splash in any frame; identical hashes across 2 renders; clean alpha; RML expresses bones and state machine; agent authoring cost <= 2x A; Kamil picks B blind. A ships regardless | L (A alone = M) | `@rive-app/canvas` (npm), Rive CLI |
| 9 | Motion blur + ported blocks | fast web-card entrance and a `canvas_zoom` punch-in | A = ours; B = sub-frame blur in premultiplied alpha (8 and 16 samples) only where a piece moves > 40 px/frame; C = ported HyperFrames camera-rig or hand-drawn callout block, recoloured | no alpha fringe at 200 %; blur only on fast frames; <= 2x time on blurred frames; Kamil picks B or C | M | none (code ported by hand with Apache-2.0 notice) |
| 10 | ACE-Step beds | same short as test 5 | 2 prompts (dark ambient no drums; minimal lofi) x 3 seeds at 56 s, 70 BPM, C# minor, plus one tension->resolve via repaint, vs our bed and the winner of test 5 | Kamil picks ACE in >= 2 of 3 blind pairs; `music_check` passes; bed floor -30..-22 dB re voice, moves <= 8 dB; beat_this BPM within +-2; exact duration; no vocals; <= 3 min per 60 s track; same seed = same audio; best preview passes YouTube Studio Checks on a private upload | L | ACE-Step weights, beat_this |
| 11 | Edge colour + still matting + GPU speed | RVM alpha on a flat theme tile (5 frames); 3 sticker stills from `cutout.py`; the 10 s clip | pymatting foreground colour vs raw; BiRefNet-matting vs RVM on stills; MIGraphX vs CPU | halo gone on 5 of 5 frames at <= 1 s per frame; BiRefNet wins >= 2 of 3 stills; MIGraphX alpha diff < 1/255 on 99 % of pixels and >= 3x faster | M | pymatting, BiRefNet ONNX, ROCm MIGraphX wheel |
| 12 | Text depth tokens + variable fonts | D3 title "AI zmyśla" (0-3 s), one say line, key words "ZGADŁO I PODAŁO" | flat / soft-lift / extrude-6 / tilt-in; Montserrat wght pulse vs Roboto Flex wght+wdth vs Anybody wdth | OCR reads every word; byte-identical reruns; readable at 360 px wide; no fallback Polish glyphs; no overflow while width animates; Kamil picks 1-2 house tokens | S | font files (OFL) |
| 13 | Pointing and gaze to layout | 10 beats labelled by hand | card side taken from MediaPipe gaze or pointing | correct side on >= 9 of 10; < 1 side switch per 2 s after smoothing | M | none (MediaPipe already installed) |
| 14 | Lottie object, Fluent Emoji, later options | one "AI thinks" beat; same 8 nouns as test 6 | Lottie file with saved commercial licence vs paper prop; Fluent Emoji Flat snapped to palette | deterministic seek; palette inside theme; Fluent finds >= 5 of 8 and reads as our look; if Lottie breaks the paper style, reject it for good | S each | lottie-web, Iconify JSON |

Conditional, only if an earlier test leaves a clear gap: FLUX.2 klein 4B multi-reference props (if test 6 fails on style
consistency), three.js extruded hero word (if test 12 leaves Kamil wanting 3D), Stable Audio Open as an offline SFX library
maker (after Kamil confirms revenue under USD 1M and accepts the gated model himself), Rhubarb mouth shapes (only if the guru
gets his own spoken line), EffectCraft (After-Effects-style puppet pins and Lottie import, headless ProRes alpha; alpha
software about 2 months old with Linux interaction bugs, so recheck later rather than test now).

### Installs that need Kamil's OK

Format: source | publisher | verification | permissions. Nothing below is installed yet.

| For test | Item | source | publisher | verification | permissions |
|---|---|---|---|---|---|
| 5 | fluidsynth CLI | Ubuntu universe repo (2.4.8) | FluidSynth project, packaged by Ubuntu | apt signed repo; `libfluidsynth3` already installed | none beyond file read/write |
| 5 | GeneralUser GS SoundFont | GitHub mrbumpy409/GeneralUser-GS | S. Christian Collins | git repo, no signature; licence text in repo (author notes unknown origin of a few samples) | data file only |
| 5 | VSCO-2-CE samples | GitHub sgossner/VSCO-2-CE | Versilian Studios | git repo, CC0-1.0; SFZ needs conversion (sfizz is archived) | data files only |
| 6 | vtracer | PyPI / crates.io | visioncortex | MIT, 7695 stars, pushed 2026-12-01; pip wheel | CPU, no network at run time |
| 7 | Kenney Interface + Impact Sounds | kenney.nl | Kenney | CC0 stated on each pack page; zip download | data files only |
| 7 | Sonniss GDC bundle (selected folders) | sonniss.com/gameaudiogdc | Sonniss | official site; large zip (2024 part 23.5 GB) | data files only; no redistribution, no AI training |
| 7 | pedalboard | PyPI | Spotify | GPL-3.0, 6533 stars, pushed 2026-11-09; pip wheel | CPU, numpy in/out |
| 8 | @rive-app/canvas | npm | Rive Inc | MIT, 1050 stars, pushed 2026-12-05 | runs inside our Chrome page |
| 8 | Rive CLI | rive.app | Rive Inc | documented install is `curl | bash` = red flag; find a signed or static download first | proprietary freemium; account likely |
| 10 | ACE-Step 1.5 weights | Hugging Face ACE-Music/Ace-Step1.5 (Comfy-Org repack) | ACE-Music | MIT weights per model card; 15498 stars on code repo, pushed 2026-11-08 | runs in the existing ComfyUI docker container with GPU device access |
| 10 | beat_this | GitHub CPJKU/beat_this (pip) | CPJKU (JKU Linz) | MIT code and weights, 511 stars, pushed 2026-05-28 | CPU fallback |
| 11 | pymatting | PyPI | pymatting | MIT, 1925 stars, pushed 2026-09-08 | CPU (numba) |
| 11 | BiRefNet-matting ONNX | Hugging Face onnx-community / ZhengPeng7 | Zheng Peng | MIT weights per model card | CPU or GPU through ONNX Runtime |
| 11 | MIGraphX execution provider | AMD ROCm docs, pip `migraphx-libs` | AMD | official AMD docs; ROCm on an iGPU can be fragile | needs ROCm runtime and GPU device access |
| 12 | Roboto Flex, Anybody, Bricolage Grotesque | GitHub googlefonts / google/fonts | Google Fonts | OFL-1.1, METADATA.pb read today | font files only |
| 14 | lottie-web / dotlottie-web, Iconify JSON | npm | Airbnb / LottieFiles / Iconify | MIT runtimes; Iconify licence per set read from its API | runs inside our Chrome page |

## 4. What we keep because it is already as good or better

- **Chrome renderer** (`gfx/render.mjs`): deterministic seek, ProRes 4444 alpha. HyperFrames, Remotion, Revideo and
  huashu-motion are the same class. `gfx/scene_check.mjs` (overlap, cut words, holes) is ahead of every engine reviewed.
- **Prop acts** (`gfx/prop_acts.mjs`): seekable keyframe tracks with anticipation; the base for every character test.
- **RVM matting** (`behind.py`): mature, temporally stable; no commercial-clean replacement beats it on video.
- **Music mechanisms**: moods on a bar grid, variety ledger (`music/make_beds.py`), voice-keyed ducking and gates
  (`assemble.py`, `music_check.py`). They work with any audio source, so a new engine only replaces the timbre.
- **SFX timing**: frame-exact and zero licence risk. Only the vocabulary and the event list change.
- **Blender headless** for prop stills (ADR-0037): rejected 2026-12-05 (Kamil: no 3D); props are drawn 2D paper in gfx/prop_art.mjs.
- **MediaPipe** (ADR-0020): already installed; it needs a placement rule, not a new engine.
- **LLM-authored SVG kit** (`gfx/prop_art.mjs`): the only source with named, movable parts and exact palette colours.

## 5. Rejected, with reason

| Candidate | Component | Reason |
|---|---|---|
| MusicGen / AudioGen (AudioCraft) | music, sfx | weights CC-BY-NC |
| YuE / YuE2 | music | NVIDIA 24 GB only; CC BY-NC weights with an unclear company exception |
| DiffRhythm | music | song-first, last push a year ago, mixed VAE licence |
| HeartMuLa | music | no instrumental mode, CUDA only (recheck if a BGM mode ships) |
| Stable Audio Open for music | music | model card says it is better at SFX; max 47 s (kept as a conditional SFX library maker) |
| Tencent SongGeneration | music | repo 404, weight licence unknown |
| Pixabay Music, Incompetech | music | unpredictable Content ID or attribution needed; no better than YouTube Audio Library |
| SuperCollider / Csound | music | better synthesis, but the gap is sound-design hours, not the engine |
| madmom | music | model files CC-BY-NC-SA; beat_this does the same under MIT |
| MMAudio, ThinkSound, AudioX, AudioLDM2, TangoFlux | sfx | non-commercial or unclear weights; video-to-audio is the wrong problem (we know event times) |
| HunyuanVideo-Foley | sfx | licence territory excludes the EU |
| BBC Sound Effects, Mixkit | sfx | non-commercial / licence unreadable |
| jsfxr | sfx | same retro synth class as ours |
| Spine, Live2D, Moho | character | paid editor or proprietary licence, GUI rigging |
| Synfig, OpenToonz, Blender Grease Pencil, Glaxnimate | character | second drawing stack or GUI frame work; 2D paper already chosen |
| Meta Animated Drawings | character | archived 2025-09, body motion only |
| LivePortrait / SadTalker | character | raster reenactment clashes with vector style; licence unasserted; NVIDIA |
| OmniSVG, StarVector, SVGDreamer | drawing | no named parts to animate, CUDA, weak on illustrations or stale |
| FLUX.1 dev | drawing | non-commercial weights (use FLUX.2 klein, Apache) |
| unDraw, Lordicon free, OpenMoji, Twemoji / Streamline free | drawing | AI-use or scraping bans, attribution, share-alike |
| potrace | drawing | black and white only; vtracer covers colour |
| LoRA training now | drawing | about 110 GB VRAM reported for Z-Image on Strix Halo (more than 107 GB here), no dataset yet; revisit at 30+ approved props |
| Remotion, Revideo, Motion Canvas, theatre.js | motion | engine rewrite for nothing visible; licence change, telemetry, or dead projects |
| anime.js v5 | motion, text | duplicates GSAP; v5.0.0 is 4 days old |
| Unreal skills, Blender MCP, Audio2Face, Claude Code Game Studios | motion | GUI-bound, CUDA, 3D realism, or not video tools |
| MatAnyone 1/2, RMBG-2.0, VideoMaMa, SAM2Matting | speaker | non-commercial weights |
| GVM | speaker | no licence, about 80 GB VRAM |
| CorridorKey, MODNet, SAM 3, rembg and wrappers | speaker | green screen + NVIDIA, older than RVM, overkill, or no gain |
| troika-three-text, Nabla, Splitting.js, SplitType, Blotter, captacity | text | no gain over CSS, stale or abandoned |
| libass (long term) | text | its ceiling is the caption gap; kept only as fallback until test 3 passes |

## Status

UNVERIFIED for every quality claim about candidates: no demo was listened to or watched. Licences, stars and push dates are
as read today in the component reports. GPU support on Strix Halo (ROCm) is unverified for every model-based candidate.
Next step: tests 1-4 need no install and can start now.
