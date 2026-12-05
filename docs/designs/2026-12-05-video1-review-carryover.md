> Copied from the video sessions' shared notes 2026-12-05 so it survives sessions. Fixed in i3 since it was written: face zoom gate (framing.flat_under_cards), speaker tile + head breakout (breakout.py), Obsidian logo prop, sparse SFX, one face-only beat, ambient music, guru 170 px no float, prompt typed with speech.

# Video 1 review carry-over check (2026-12-05, laptop, read-only)

Repo `~/Dane/video-pipeline`, branch `feat/podcast-shorts-cards`, HEAD `dfe164d`. Checked against current code and docs.
Re-run evidence this session: `pytest tests/test_scene_map.py` 13 passed; `ruff check music/scene_sfx.py` clean;
`checkActs([exit, hop])` now returns a problem; `scene_sfx.events` with `pulse_at: 3` returns `[]` plus a stderr line (no raise).
Commits outside `git log --oneline -40` are cited by hash anyway (`3abdde5`, `4cedbaf`, `f104659`).
Paths are relative to the repo unless absolute. Run dirs are under `~/.cache/pg-review-<id>`.

## A. pg-review findings

| source run / item | sev | claim | status | evidence | fix suggestion |
|---|---|---|---|---|---|
| scenemap SYNC-WINDOW-REVERSED | major (must_fix) | sync window was reversed vs docstring (piece 1.2 s BEFORE word passed) | FIXED | `scene_map.py:104,108` now `-SYNC_LATE <= s - at <= SYNC_EARLY`, message bounds correct; test `tests/test_scene_map.py:91` `test_sync_window_is_up_to_0_6_s_before_the_word_or_1_2_s_after`; commit `3abdde5` | none |
| scenemap DOMAIN-TERM-COLLISION | minor (must_fix) | "beat" vs scene_map thought, no glossary entry | FIXED | `docs/GLOSSARY.md:134` defines myśl/thought and says "not a beat" | none |
| scenemap UNCHECKED-INDEX | minor | plan gfx word out of range gave IndexError | FIXED | `scene_map.py:59-60` named error `word N is not in the transcript` | none |
| scenemap ADR-NOT-WRITTEN | minor | new file format + gate, no ADR | OPEN | `ls docs/adr` 0001-0037: no scene_map ADR; `grep scene_map docs/adr` 0 hits | short ADR 0038 (format, gate, who writes it) |
| scenemap DATA-HARDCODED | minor | SHAPES/HELPERS/SYNC consts in code, duplicate kinds of `gfx/scene_lib.mjs`, no compat test | OPEN | `scene_map.py:28-47`; no test reads `scene_lib.mjs` kinds | test that every kind in SHAPES exists in scene_lib KINDS, or load SHAPES from JSON |
| scenemap NOT-WIRED-NO-OWNER | minor | gate not wired, no doc owner | FIXED (code) + DOC-ONLY stale | wired: `film_check.py:42,1031-1039`; owner/step: `docs/DIRECTION.md:21,75`. Stale: `README.md:62` still says "observe, not yet in film_check"; `docs/RUNBOOK.md` has no scene_map line | edit README:62; add RUNBOOK step |
| scenemap SYNC-RULE-LOOSE | minor | `at<=0.5` first-beat free pass; any-word window wide | FIXED (free pass) / design choice (window) | `scene_map.py:104` no `at<=0.5` branch any more; window still any word of the whole thought (`:102-104`) | optional: window on first word of the thought only |
| scenemap Q: timed==0 -> `sync None %`, exit 0 | minor | no piece has `at`, gate passes silently | OPEN | `scene_map.py:125` `sync_pct` None when `timed == 0`, no problem appended | emit a problem (rubric 10: cannot measure -> say so) |
| scenemap Q: not in runner/CI; who writes map; beat vs thought | - | - | FIXED | film_check wired, DIRECTION.md:21, GLOSSARY:134 | none |
| loop NONE-IN-OUTPUT | minor | `template drawings None %` printed when no drawn thought | OPEN | `scene_map.py:123` returns None, `:142` and `film_check.py:1039` interpolate it unguarded | `m['template_pct'] if not None else 'n/a'` |
| loop Q: old scene_map.json without picture/device | - | - | N/A | warn only, answered in the review | none |
| layouts Q: `fillProblems` bbox of all solid pieces regardless of time | minor (question) | sequential pieces overestimate fill | OPEN | `gfx/scene_check.mjs:287-296` still takes the box of all `solid` rects, observe-only (FILL, not a clash) | decide: leave (observe) or per-moment box; log decision |
| bakeoff TEST-ASSERTS-IMPLEMENTATION | minor | palette test greps source text | OPEN | `tests/test_music_palette.py:51-59` still `re.search(r'"ambient": \{(.*?)\},\n', src)` | assert on rendered wav (low energy in kick band) |
| bakeoff ADR-STATUS-STALE (0036) | minor | status "proponowane" though deps in use; no cost line | OPEN (half) | `docs/adr/0036-...md:3` still `Status: proponowane`; cost line now present at `:28` | set status "przyjete" |
| bakeoff DECISION-NOT-RECORDED | minor | Kamil's pick not recorded | FIXED | `docs/DIRECTION.md:38` (paper B, no Blender), `docs/DIRECTION.md:71-73` iterations with numbers; ADR-0037 header "odrzucone" | none |
| bakeoff dropped majors (ADR-0037 missing, RUNBOOK gap) | major (dropped) | - | N/A | verifier not_reproduced (ADR-0037 exists since `224cfdc`) | none |
| bakeoff Q: README deps list lacks phosphor/tabler | minor | doc drift | FIXED | `README.md:259-260` names `@phosphor-icons/core`, `@tabler/icons` | none |
| bakeoff Q: `blender_prop.py` no smoke test; Blender required?; 89 files | - | - | N/A | Blender rejected (ADR-0037, DIRECTION:38) | none |
| acts ACTS-AFTER-EXIT-UNCHECKED | minor | `checkActs` accepts an act after `exit` | FIXED | `gfx/prop_acts.mjs:26`; re-run returns `nothing after "exit"`; commit `f104659` | none |
| acts Q: SIDES offsets always fully off 2560x1440? | minor (question) | unverified | OPEN | `gfx/prop_acts.mjs` SIDES fixed px; no test for props near the opposite edge | one test with a prop at the far edge |
| acts Q: `pixel_sprite.mjs` + `guru.json` have no consumer | minor | dead code risk | OPEN | consumers only `gfx/test/pixel_sprite.test.mjs:5,20` and design docs; guru is now vector (`gfx/guru_rig.mjs`) | delete or mark in a README line as bake-off tool |
| gfx STRING-REPLACE-WRONG-TARGET | major (must_fix) | `S.replace('6','3')` hit the colour `#16181d` | FIXED | no `S.replace` left; thin strokes use `inkStroke(3/4)` (`gfx/guru_rig.mjs:24,49,64-69,80`); regression test `gfx/test/paper_style.test.mjs:29-36`; commit `4cedbaf` | none |
| gfx MODULE-LEVEL-MUTABLE-STATE (ROBE) | minor | `let ROBE` global, lap sleeves always kamil colour | FIXED | `gfx/guru_rig.mjs:41-53` robe passed as a parameter (`sleeve(d, robe)`, `lapL = r =>`) | none |
| gfx DUPLICATE-HELPER (INK) | minor | INK defined in 3 files | FIXED | single `INK`, `inkStroke` at `gfx/paper_style.mjs:5-7`, imported by `guru_rig.mjs:8`, `prop_art.mjs:7` | none |
| gfx Q: idle default float -> none changes old scenes | minor | - | N/A | Kamil decision 2026-12-05; test `gfx/test/prop.test.mjs:25-34` | none |
| 031959 ADR-STALE-CONTRADICTION (ADR-0037) | minor (must_fix) | ADR "proponowane" vs DIRECTION "no Blender" | FIXED | `docs/adr/0037-blender-prop-renderer.md:3` "odrzucone 2026-12-05"; `docs/designs/2026-12-05-engine-stack.md:120` "rejected"; commit `70252bf` | none |
| 031959 DUPLICATED-CONSTANT-DRIFT (ACT_DUR) | minor | hand copy of DUR, no CARD_SFX name check | FIXED | `tests/test_scene_sfx.py:66-72` compares `ACT_DUR` to `prop_acts.mjs DUR` and checks every name is a CARD_SFX key | none |
| 031959 ADR-NOT-WRITTEN (paper 2D style) | minor | direction change only in DIRECTION/NOTES_LOG | OPEN (doc) | no ADR for paper style B / props 220-340 px / grow_zmax <= 1.3; only ADR-0037 header note + `docs/DIRECTION.md:38` | ADR 0038 "paper 2D props, supersedes 0037" |
| 031959 GLOSSARY-MISSING-TERM | minor | guru, paper style B, prop_art, template %, sync % not in glossary | OPEN | `GLOSSARY.md` has `look paper` (:112), `rekwizyt` (:139), `bake-off` (:141) but no guru / prop_art / template drawing % / sync %. Also stale: `GLOSSARY.md:139` offers Blender 3D `file:` props, `docs/RUNBOOK.md:45-48` documents Blender as the prop method (both contradict the rejection) | add 4 entries; mark Blender sections of GLOSSARY:139 and RUNBOOK:45-48 as bake-off only |
| 031959 METRIC-MISSING (i2 numbers) | minor | DIRECTION i2 row had no numbers | FIXED | `docs/DIRECTION.md:72` "10 ideas, sync 100 %, template 20 %, 39 SFX" | none |
| 031959 GOLD-PLATING-RISK (engine-stack 14 tests) | minor | no value-vs-cost | DOC-ONLY | `docs/designs/2026-12-05-engine-stack.md` is research, not a decision (ADR-0037 rejected Blender there); no priority criterion added | add "value vs cost" column if tests are run |
| 031959 Q: handover score 7/10 (deploy, logs, secrets not checked) | - | - | N/A | local project | none |
| sfx UNGUARDED-SFX-HOOK / SFX-HOOK-CAN-ABORT-RENDER | minor x2 | malformed `pulse_at` raises TypeError, aborts make_beds | FIXED | `music/scene_sfx.py:97` per-element try, logs to stderr and skips; probe returned `[]`; commit `6543f17` | none |
| sfx Q: ACT_DUR drift check wanted? | - | - | FIXED | `tests/test_scene_sfx.py:66-69` | none |

No run has a recorded outcome file; none of the items above was recorded as "fixed" in the run dirs. Fixes found by reading code, not by outcome records.

## B. Content critic (`~/Dane/ref-styles/2026-12-05/study/critic.md`)

Plan doc = `docs/designs/2026-12-05-ref-full-study.md`. It was last edited 03:05, the critic wrote 03:13, the doc was committed (`718ecc7`) 03:26
and `git status` is clean. A grep of the plan for the critic's terms found none of its corrections. So the plan was NOT corrected for any item below,
and the study reports (`reveal.md`, `sfx.md`) are not corrected either.

| item | sev | claim | status | evidence | fix suggestion |
|---|---|---|---|---|---|
| S1 crack 400 ms on twos, post 0.00 | minor | confirmed, "post 0.00" slightly overstated (one residual frame at 28.20) | OPEN (cosmetic), plan not corrected | critic.md S1; plan quotes object-motion F1/F5 | optional wording "post <= 0.43" |
| S2 lit_at "end of trigger word" | major | timing right, label wrong: lit at word START +0.04 s (= end -0.21 s); 43.7 % of whisper words have e-s <= 50 ms | OPEN, plan not corrected | plan step 17 (`ref-full-study.md:113`) still "lit in 2 f at the end of the trigger word" and gate "lit_at within 0.15 s of the trigger word end"; `reveal.md` section 5 same | change to word START in plan + reveal.md; never gate on whisper word ends |
| S3 VjT3 silent count @7.37-8.2 | major | sfx timestamp 3.6 s off; true roll 3.75-5.50, lands 120,000 at 5.50, 240 ms before the spoken number; "silent" only plausible | OPEN, plan not corrected | `sfx.md:93` still says @7.37-8.2 and 44,375; `text-drawing.md:37` 117,251; plan `ref-full-study.md:139` anchor A1 "0 -> 44,375 silent" | fix A1 to "0 -> 120,000+ @3.75-5.50, lands 240 ms before the word; silent per HF proxy, not listened"; fix sfx.md F7 window |
| S4 mascot "2-3 pose changes per beat" | major | docking confirmed; pose changes unsupported (mascot changes state on 81/92 frames, held share 0.12; source counted sprite poses) | OPEN, plan not corrected | plan step 15 (`ref-full-study.md:111`) keeps "2-3 pose changes per beat", no measured band | replace with measured held share / state-change rate band before coding |
| Gap: ending / loop | major | no ending or loop gate; last 0.3 s, loop correlation (3/115 > 0.9), audio tail families, end-card length not measured | OPEN, not in plan | no hit for ending/loop in the plan; `style/REF-shorts-top.md:283,316` has older T8 tail P1 item | add a plan row + gate (tail audio, last line); measure from `loop.json` in `study/_work_critic/` |
| Gap: hook content first 2 s | minor | no cross-channel hook classification (12/29 open with news claim) | OPEN, not in plan | no row | plan row or explicit "not studied" |
| Gap: face grade / lighting | minor | exposure, WB, wall colour not measured | OPEN, not in plan | no row | plan row (YuNet box -> Lab stats) |
| Gap: music choice (type, ducking, swaps at cuts) | minor | unknown; C7 says type/tempo/key/ducking UNKNOWN | OPEN, not in plan | no row | plan row |
| Gap: memes / reaction clips | minor | never counted (probably ~0) while pipeline inserts memes | OPEN, not in plan | no row | count before more memes |
| Gap: b-roll source split (paid AI banned) | minor | `clip_card` 12.5 % not split by source | OPEN, not in plan | no row | count per channel |
| Gap: information density | minor | nouns/claims per sentence, chars/s | OPEN, not in plan | no row | optional |
| Gap: background texture / paper | minor | hp-std from 1 channel | OPEN, not in plan | plan step 22 (`:118`) still "hp-std ~4" without n | quote as the_distilledai only (n=1) |
| Gap: face camera moves (punch-in) | minor | no face punch-in measurement across 9 face channels | OPEN, not in plan | plan step 9 (`:105`) "punch-in 1.06-1.08" with no cited source | cite n or mark as guess |
| Gap: mascot acting per frame | minor | see S4 | OPEN | same as S4 | measure ROI held share |
| Gap: voice processing | minor | EQ, de-ess, noise floor not compared | OPEN, not in plan | no row | optional |
| Gap: Shorts cover/thumbnail | minor | ref thumbnails never studied | OPEN, not in plan | no row | optional |
| Claim 4: step 9 camera numbers | minor | no ref measurement for faces | OPEN, plan not corrected | `:105` | see above |
| Claim 5: step 22 hp-std ~4 | minor | one channel | OPEN | `:118` | see above |
| Claim 6: object-motion F2 "no floating/bobbing" vs mascot bobbing | minor | rule would freeze the guru | OPEN, not corrected | plan row 2 (`:60`) and object-motion F2 unchanged | exempt the mascot in the rule |
| Claim 7: shadow params from 1 RE frame | minor | step 6 turns them into a spec | DOC-ONLY covered | plan "Limits" lists speaker shadow = one RE frame (`ref-full-study.md` ~line 213) | none (spec stays marked) |
| Claim 8: 103/125 blur candidates unchecked | minor | - | DOC-ONLY covered | plan limits "Held blur reveal ... 103 of 125" | none |
| Claim 9: sfx on 6 channels, images never looked at | minor | - | DOC-ONLY covered | plan limits "Coverage by eye is thin" (`:46-47`, ~197) | none |
| Section 5: step 15 gesture cue needs hand/pose model | major | none on disk, installs banned | OPEN, plan not corrected | `:111` "gesture cue from face/hand detection" | use `face_landmarker.task` head pose or drop the gate |
| Section 5: step 16 no band for withhold events | minor | observe-only with no number | OPEN | `:112` | give a band from reveal.md type table |
| Section 5: step 22 no dE threshold / stroke band | minor | - | OPEN | `:118` "palette dE, stroke widths in band" | add numbers |
| Section 5: step 19 "second type voice" not in lint | minor | - | OPEN | `:115` gate only case + words/screen + caption box | add or drop |
| Section 5: clone-test rows C hand-logged; twin gate (C4 `cross.py`) not ported/banded | minor | not re-runnable | OPEN | plan clone table (`:159`) | note as manual |
| Side note: `music/scene_sfx.py:88` F821 `sys` undefined | minor | crash on error path | FIXED | `music/scene_sfx.py:17` `import sys`; ruff clean; tracked | none |

## C. Other study reports (open / UNKNOWN / not measured)

The plan's "Limits" section (~lines 196-225) carries: trigger-word judgement, 3-per-channel sampling, sub-3-frame detail, held blur, comp.py limits,
SFX unknowns (production identity, scratch, shutter, 10 dB floor), speaker unknowns (matte, shadow, head pose), lead-constant conflict,
spring physics, effort sizes. Items NOT in that section:

| report | item | status | fix suggestion |
|---|---|---|---|
| sfx.md section 8 | per-event share of cuts/card-ins landing on a word start (R6 number) never measured; words exist for 29 refs in `components/_work_C3/words` | OPEN (plan only says "not measured per event") | run the cut-vs-word test before gating R6 |
| sfx.md section 8 | Frame-check images for 6 channels generated but never viewed | DOC-ONLY covered in plan (`:46-47`) | look at them |
| reveal.md section 7 | VjT3 lock never opens: pay-off unknown; device counts per film only for n=1-3 windows | OPEN, not in plan | note in limits |
| text-drawing.md section 8 | pixel hole metric 10/10 false holes (covered), nickautomates/nivedan zone bounds from 3 videos, CasuallyExplained inset exception | OPEN (partly), plan covers hole metric only | add two lines to limits |
| object-motion.md section 9 | SFX on acts unknown; frames-per-minute of acts not estimated; two channels have no acts to time | OPEN (plan: only rate/ASR parts) | none |
| speaker.md section 7 | ASR timing +-0.1 s, 21 of 79 videos with words; RE matte whole-person vs above-edge unknown | DOC-ONLY covered | none |
| audit.md end | D3 not scored on C5 T1-T23 / C3 sync (scripts not ported) | DOC-ONLY covered (plan step 1 baseline) | run baseline first |

## Counts (table rows)

A pg-review (34 rows): FIXED 17, OPEN 11, N/A 5, DOC-ONLY 1 (the NOT-WIRED row is FIXED in code, README:62 stale, counted as FIXED).
B critic (28 rows): OPEN 24 (S2, S3, S4 and 12 gaps among them), FIXED 1 (scene_sfx `sys` import), DOC-ONLY covered 3.
C other studies (7 rows): OPEN 4, DOC-ONLY covered 3.
Plan correction: 0 of the 4 spot-check corrections and 0 of the 12 gaps are in `docs/designs/2026-12-05-ref-full-study.md`.
