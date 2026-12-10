# DIRECTION: the shorts loop (read at the start of every turn and after every compaction)

Source: Kamil 2026-12-04 / 2026-12-05 (brief `2026-12-05-video2-brief.md` of the orchestrator session). Kept here so the
direction survives compaction and new sessions.

## Current directive (Kamil 2026-12-05 ~09:30, via orchestrator) — phases in order, none skipped
Full text: `~/.config/Claude/side-session-notes/local_5ee5e675-fce9-4fa1-af48-d5f47a0e4b25/2026-12-05-video2-full-production.md`.
A. `docs/PRODUCTION-READINESS.md`: every Kamil remark + every lesson of the creator analyses -> a gate with proof; no gate = not done.
   Gates built 2026-12-05 (ADR-0040; the deferred items (count: `python3 readiness.py --check`) go to B/C with `defer_phase`; a deferred Kamil remark closes only with a gate in the shorts loop, or a skip with `measure_proof`; phase D starts only at `readiness.py --phase D` = 0): `python3 readiness.py` writes it; `run_short.sh` runs `readiness.py --check` first; `--phase D`
   fails while an item is "deferred" (its gate comes with a phase B/C form). A new Kamil remark: NOTES_LOG row -> gate + test
   -> item in `style/readiness_kamil.json`.
B. Rubric score vs refs (`style/REF-style-clone-rubric.md`): equal or better -> go on, worse -> fix first.
C. Creative palette in numbers: forms of showing an idea now; new ones from iconography / infographics turned into animations driven
   by the sentence's meaning; ideation may branch to subagents / side sessions; no template repeats within a short.
D. Only after A-C: full production of shorts at full quality, each through every gate, each to Kamil (+ 3 lines). 3 report lines per phase.

## Goal in one line
Shorts made first from Kamil's recordings (the long comes after them, ADR-0038), edited so close to the reference creators (arjay_the_dev, morensaraev, David Zedan)
that we can honestly say "cloned", with drawings that follow what is said, not 2-3 fixed drawing modes.

## What Kamil wants to see
- Finished shorts, one per iteration: full 1080x1920 mp4, sound (voice + music + SFX), captions, end card
  ("Obejrzyj pełny odcinek" + @kamiljan11). Not previews, not designs, not questions.
- He watches how they change between iterations. Every iteration changes something you can SEE (no micro-tweaks).
- Real creativity: the drawing listens to the sentence and draws THAT (object, metaphor, comparison, proof), not a template
  card that fits any sentence. "rysuj, obserwuj, sprawdzaj i ulepszaj" until "sklonowane" is a fair word.
- 2026-12-05 restart: a NEW fragment of `~/Nagrania/2026-12-04_14-59-46.mp4` (not "AI zmyśla" v5-v13), so changes are
  visible on fresh material. Switch fragment again when changes become small.

## Order of work (Kamil 2026-12-05, ADR-0038)
Shorts first, the long after them: a short is a quality gate (small context = better decisions); the long reuses the
accepted short scenes and every rule found on the shorts.

## Loop (one iteration)
1. Read this file. Pick / keep the fragment (one complete thought, ~45-60 s, standalone value: setup + payoff).
2. Transcript -> thoughts -> per thought: picture + device (scene_map.json) -> specs.
3. Render full quality. Watch it at 10-12 fps frames vs the refs (rubric `style/REF-style-clone-rubric.md`).
4. Send to Kamil (SendUserFile) + 3 lines: what changed; rubric score vs refs; creativity numbers
   (distinct visual ideas, % drawings matching what was said = sync, template drawings %, repeats).
5. Fix the biggest gap seen, next iteration. If the last 2 iterations moved the numbers < ~5 %: change approach
   (another bake-off variant, other drawing engine, another fragment).
6. Branch into side sessions for independent experiments; merge the winner myself.

## Autonomy
- Do not ask Kamil. Decide, log the one-line reason in the report / style/NOTES_LOG.md.
- Ask only for: money, irreversible deletion of Kamil's files, push/publish, installs from a red-flag source.
- Local commits only, no push. Tests green before commit; pg-review T2 on significant changes, fix findings myself.
- Never delete `~/Nagrania/*`, `~/Dane/ref-styles`, `~/Dane/shorts-final-2026-11-30`.
- `df /` before each render; < 8 GB free = no render. Heavy jobs via `systemd-run --user` with MemoryMax.
- Use the whole weekly limit; checkpoint + HANDOVER (side-session-notes) about every 5 % and at 98 %.

## Standing taste rules (from Kamil's earlier corrections, see memory + style/NOTES_LOG.md)
- Style = paper B (gfx/paper_style.mjs + gfx/prop_art.mjs + guru). NO Blender 3D props (Kamil 2026-12-05: "straciłeś styl,
  dziwne 3d"). Not oversized: grow_zmax <= 1.3, props ~220-340 px world ("nie lubię, że jest taki jebitnie duży").
- Every frame has a drawn element doing something; no empty paper beats; nothing hangs still.
- Props sit ON what they picture or fill their own beat.
- Mascot (guru, older Kamil look, paper style B) only with a job tied to the spoken beat; never random.
- A marker/underline never comes before its text. Real facts -> screenshot of the source, zoom/highlight.
- Music per short, >= 20 dB under voice; SFX on visual events. Retakes always cut.
- Short stands alone: full thought + payoff without the long.
- Full-screen explanation: pieces above AND under the caption line (only the band stays empty); the space under it gets a NEW form
  that adds to the sentence (flow, bars, table ...), never the same pieces spread out (Kamil 2026-12-05, NOTES_LOG 94/98).
- Screen choice (Kamil 2026-12-05, NOTES_LOG 100): the format follows how much there is to show. One exchange (AI says
  "Gotowe!", you ask for proof) stays on one screen; full screen only with something above AND under the captions, every
  piece drawn from the sentence (nothing invented); else the speaker tile. No prop turns around itself (row 99).
- Composition: neighbours keep >= 24 px of air (scene_check AIR); nothing edge to edge or a few px over each other.
- Captions never on faces or under the title. CAPS (v13, accepted), one line, ONE height for the whole short (plan
  caption_level, 864..1190: refs' band and above every platform UI; 1090 now); "as said" from the ref study was a regression for Kamil
  (2026-12-05), do not switch case again without his word.
- Face zoom / punch-in ONLY while the face is full screen; never under a split card (Kamil 2026-12-05 "nikt tak nie robi";
  enforced by framing.flat_under_cards in build_edl).
- The speaker is cut out: tile at the bottom + head breaking out over its top edge (spec keys face_box/breakout, breakout.py).
- A named product / tool (Obsidian, ChatGPT ...) shows its real logo when it is said (Kamil 2026-12-05). Manual today: a prop
  with the official logo file in gen.py (short zrobione: logo_obs); no gate checks it yet.

## What the reference study measured (docs/designs/2026-12-05-ref-full-study.md, 10 causes; VIDEO 1 transfer 2026-12-05)
Kamil's 05.12 words: props "2d z głębią ... nie 3d ... są ogromne, myśl o kompozycji"; icons must ACT, not hang; guru = older
Kamil with hair, brand colours, acts with a purpose; speaker cut out at the bottom, head breaking out of a rounded tile
(IVRhHcmFAcE, "Tak, oba"); texts have depth; some ideas withheld and revealed; watch refs at 12 fps, not stills.
Gaps vs refs, by size: (1) sparse stage: cards ~88 % W in refs, ours 39-56 %, props small inside card slots; (2) objects do the
spoken verb and then HOLD (79 % vs 0 %); (3) 14-18 hard cuts/min vs our 3.3, no soft cross-fades; (4) speaker tile + head
breakout; (5) morph in place instead of replace; (6) guru docked on the tile edge, 0.10-0.16 W; (7) no overshoot, settle;
(8) reveal grammar per film type; (9) captions as said (not CAPS), key word in a second voice, never on hair; (10) SFX sparse:
<= 0.7 per 10 s, one repeated pop + impacts on physical hits only, no whoosh/riser/ticks/typing.
Rule: card = wide (fills the slot), prop = small (<= 0.35 W) inside or on its card. Sparse SFX supersedes "sound on every event".
Open for Kamil (do not block on it): 2D paper vs Zedan 3D+2D A/B; EffectCraft next test; engine installs.

## Open items carried over (read before each iteration; tick them off in the files)
- docs/designs/2026-12-05-clone-test.md: 9 top shorts rebuilt with our pieces. The gap common to all is SIZE: refs have a
  word >= 60 px in ~50 % of frames (28-89 %), ours 5 % (text_scale.py). Next iteration i7: hero type (70-110 px) per scene,
  no zoom-out under 1 when a second piece enters. Then the composite capability list (light skin ground, logos, option stack,
  number tile, band headline, line chart, 2x2 matrix).
- docs/designs/2026-12-05-ref-format-shares.md: refs spend ~23 % on the full face (ours 3 %), ~40 % tile, ~35 % full
  explanation; start on the tile, end on the full face; full-face shots ~2 s with at most one punch-in. Next iteration target.
- docs/designs/2026-12-05-video1-review-carryover.md: VIDEO 1 reviewers + content critic. The critic REFUTED 3 claims of the
  ref-study step plan (reveal = word START not end; VjT3 count lands 3.75-5.50 s on 120,000; mascot moves nearly every frame,
  not "2-3 poses per beat") and lists uncovered parts: ending/loop, hook content, face grade, music choice, memes, b-roll source.
- docs/designs/2026-12-05-video2-regression-audit.md: i3 vs research (captions, guru dock, one accent colour, cut rate,
  screenshots of real sources, cover/A-B thumbnails, unused approved engines: ComfyUI Z-Image, GSAP MorphSVG/DrawSVG, EffectCraft).

## Baseline numbers (v13 "AI zmyśla", 2026-12-04, scene_map.py)
12 thoughts, 9 distinct ideas, sync 100 %, template drawings 37.5 % (22.2 % with Blender props in E2), 8 main kinds,
3 face-only thoughts. Sent as 360x640 preview; from now on full 1080x1920.

## Iterations (new fragment "AI: zrobione, a nic nie zrobiło", work ~/Dane/work_short2_2026-12-05)
| it | change | numbers (scene_map) | Kamil |
|---|---|---|---|
| i1 | new fragment, Blender 3D props, column 560 (zoom 2.6), scene SFX 39 | 10 ideas, sync 100 %, template 20 % | rejected: 3D + too big |
| i2 | paper props drawn in prop_art (box, brain, broom, question, shield, report), zoom <= 1.3 | 10 ideas, sync 100 %, template 20 %, 39 SFX | sent 2026-12-05 03:18 |
| i3 | speaker tile + head breakout (RVM), zoom only on full face (gate), Obsidian logo, sparse SFX (7), as-said captions, hard cuts, face-only beat, ambient music, guru 170 px | 11 thoughts, 10 ideas, sync 100 %, template 20 %, 1 face-only | sent 2026-12-05 03:57 |
| i2b | regression check vs v13/D3: guru SVGs were stale (pre-4cedbaf) -> regenerated; face punch-ins (seg_zoom) were missing -> added | same | sent |

| i4 | captions back to v13 CAPS, one level for the whole short (caption_level), 13 clashes fixed, acts end >= 0.6 s before their piece goes (scene_check seenProblems), run_short.sh + accepted.py | 11 thoughts, 10 ideas, sync 100 %, template 20 % | sent 04:24 with captions at 1740: "za nisko, niewidoczne na social media" -> i4b at 1090 |

| i5 | composition air 24 px between neighbours (scene_check), full-screen scenes draw above AND under the captions (caption_band, fixed camera) with NEW forms under them (flow, bars, table), bare-face flash fixed (snap_to_cuts + r_no_flash) | 11 thoughts, 13 ideas (flow, bars, table new), sync 100 % | sent 2026-12-05 |
| i6 / i6b | no spin (r_no_spin), s6 on one screen (chat goes on: Gotowe! -> Pokaż dowód. -> the prompt typed, cps 20), shield + unsaid table removed | 11 thoughts, 12 ideas, sync 100 %, accepted 13/13 | sent 2026-12-05 |
| i7 | hero type (clone test): cam grow_zmax 2.0 + cards 480-540 wide, hero text in full screens (Obsidian = *mózg AI*, *Meldunek* AI), underline on the bubble | text_scale: word >= 60 px in 53 % of frames (i6b 5 %, refs ~50 %), tallest p50 70 px; style_diff i6b 3/15 OUT (full face 3 %, last second graphic) | sent 2026-12-05 |
| i8 / i8b | face-only shots ("pewnego dnia AI zapisało...", payoff "miałem zepsuty spis i meldunek..." to the camera), s3 split stat / grid, s4 tile, prompt cps 40 + code 600 wide (i8 cut a line: new scene_check clippedWords) | style_diff 1/15 OUT (only the end card, Kamil's), closest the_distilledai 12/15; hero words 34 % of frames; accepted 13/13 | sent 2026-12-05 |
| i9 | transitions frame-clean (card_hold, cut-aware breakout matte), music bed from ACE-Step 1.5 (lo-fi Rhodes, 84 BPM, D minor) instead of the synth | frames at 14.79 / 19.6 / 30.4 s checked one by one | built, to send |
| i10-i11 | Kamil on i9/i10: 0:46 'Gotowe' came in twice, one prompt split in two, a letter cut by the box, OBSIDIANĘ -> one screen for the chat (replayProblems), one code block, clippedWords in px, style/terms.json | i11 frames 44-56 s checked, accepted 13/13, style_diff 1/15 out (end card) | sent (i11) |

Run every short with `run_short.sh <work dir>` (scene_check is a step there; a work dir's own run.sh skipped it in i3).
Regression checklist before every send: guru/props regenerated from current code (never copied from an old work dir); plan keys vs the last accepted plan (seg_zoom, music palette, end card, no_fade_in, caption_case, caption_y); scene_check 0 clashes; scene_map 0 problems; frames checked at 10-12 fps for captions on faces and pieces that flash.

Next (found 2026-12-05 on i12, frames 14.76-14.83 s): the breakout matte leaves a light rim on the hair for ~3 frames after a
jump cut over the paper background (RVM state settles after Matter.reset); same in i11, so not from the seg_starts fix. Fix
idea: warm the reset on 6 frames of the new shot before the first written frame, check those frames again.
DONE i13: Matter.reset runs the next WARM_AHEAD=8 frames of the shot (last to first) before its first frame; frames
444-450 clean (scratchpad rim_before_after.jpg), tests/test_breakout.py look-ahead tests.

## Roadmap after the shorts (Kamil 2026-12-05 ~15:20-17:10, via the orchestrator)

Source with his words: `~/.config/Claude/side-session-notes/local_5ee5e675-fce9-4fa1-af48-d5f47a0e4b25/2026-12-05-video2-roadmap-after-shorts.md`.
Order, no skipping:
1. Shorts to a dry preview. Since 2026-12-05 evening: ONE short accepted by Kamil before the batch; every run waits for the inbox (NOTES_LOG 126).
2. The long with the new logic, audio NOT touched, palette kamiljan (not Arek's), to a dry preview.
3. Posts and carousels with drawings, saved in one place, sorted, no review step. Refs only with proof of reach (followers, reactions, comments, URL, date), broken down by angle like the shorts refs; format rules as checks; each graphic drawn for its post; side by side with the closest ref before saving.
4. Blog by the torzeszow-artykul pipeline.
5. Every film: description, A/B thumbnails, titles.
6. Then the system to GitHub with a README (secret and private-path scan first; CI on our VM if Actions cost minutes). Push = Kamil's call.
7. Case study on kamiljan.com: draft only.

Every format gets the shorts' loop: REF file with proof, rubric, each remark as gate + test + readiness item, a diff against the refs, an iteration log; "better" only after a blind side-by-side by a fresh reader. The ref gate blocks until N items in a row are at ref level (N and thresholds as data), then runs on a sample; a sample below the threshold puts the format back into blocking.
