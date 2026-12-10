> Copied from the video sessions' shared notes 2026-12-05 so it survives sessions. Fixed in i3 since it was written: face zoom gate (framing.flat_under_cards), speaker tile + head breakout (breakout.py), Obsidian logo prop, sparse SFX, one face-only beat, ambient music, guru 170 px no float, prompt typed with speech.

# Short "zrobione" iteration 3 vs research and Kamil's decisions: regression audit (2026-12-05, laptop, read-only)

Audited: `~/Dane/work_short2_2026-12-05/{gen.py,plan.json,gfx_specs.json,edl.json,edl.log,captions.ass,g/,pp/}`, pipeline `~/Dane/video-pipeline`
(`build_edl.py`, `assemble.py`, `music/*`, `gfx/*`). Sources: video1-transfer note, C1-C7 + BRIEF, ref-full-study, engine-stack, study/{speaker,critic}.md,
r5/NOTES.md, DIRECTION.md, NOTES_LOG.md, memory/*, v13 `work_short_loop_2026-12-04/gen.py`, D3 `work_short_bakeoff_D3/gen.py`.

## 0. Findings about the state itself (read first)

| # | finding | evidence |
|---|---|---|
| S1 | `final.mp4` (03:25) is OLDER than the current build: `edl.json` 03:28:51, `gen.py` 03:28:57. Frames of `final.mp4` show CAPS captions with black outline, face box edge to edge, hair cut, caption on the seam: it is not the as_said / zoom-flatten build. Anything Kamil saw is not what gen.py now produces. | `ls -l --time-style=full-iso`; 10-frame sheet of final.mp4 |
| S2 | `plan.json` is STALE vs `gen.py`: gen.py has 8 `seg_zoom` keys (320.23, 347.70, 357.56, 364.23 added at 03:28:57), plan.json and edl.json only 4. Re-run `run.sh` before any send. | `gen.py:122` vs `plan.json` seg_zoom |
| S3 | Face-zoom fix exists only as a pipeline patch (commit 0a8392b, `build_edl.py:411-420`, log line "face zoom 1.0 under a split card"). It is NOT a gate: `film_check` cannot fail a plan that sets zoom under split. | `edl.log`, `git log` |
| S4 | After the patch the film has ZERO visible face zoom and ZERO full-face seconds: cards run back to back (0-8.57, 8.21-15.22, 14.77-30.88, 30.61-40.47, 40.55-45.97, 46.14-58.7). Remaining zoom values (1.08, 1.15->1.2, 1.05->1.0, 1.15) all sit under `prosba_dowod` (layout full = no face on screen) = dead keys. | `edl.json` segments vs overlays (computed) |
| S5 | `research_gate`/ledger: study ledger-import.json never imported (0 rows `wf-2026-12-05` in `creator-study/round2/ledger.jsonl`, 460 rows total). No clone_test, no beat_lint, no style bible: none of plan steps 1-3 exist (`ls tools/clone_test.py beat_lint.py style/bible.json` = absent). So no gate could have caught this. | grep ledger; ls |
| S6 | `style/NOTES_LOG.md` has 1 December row (i1 "straciłeś styl"). All other December remarks (video1-transfer sec. 1) are not logged -> the next session cannot see them. | `grep -c 2026-12 NOTES_LOG.md` = 1 |

## 1. Audit table

Status: OK / VIOLATED / MISSING / N/A (+ PARTIAL where half done). "Kamil" quotes are verbatim from video1-transfer.md with date.

### 1.1 Face zoom, layouts, speaker

| rule / finding | source | status i3 | evidence in i3 | fix |
|---|---|---|---|---|
| Face zoom/punch-in ONLY when face is full screen, never on split | Kamil 2026-12-05 (as quoted in `build_edl.py:411` comment: "zoomy na podzielonym ekranie ... nikt tak nie robi"); C5 G6 (only quick face push-in, 4-8 % total) | OK in code (patch), VIOLATED in the render Kamil saw (S1) | `edl.log`: "face zoom 1.0 under a split card: 305.95 308.62 320.23 331.59 342.81 347.70 357.56"; but see S4 | add `film_check` gate: any `zoom != 1` segment overlapping split/split_full/corner overlay = FAIL (not only a flatten). Delete dead `seg_zoom` keys from gen.py:122 |
| Zoom size / rate (how big, how often) | C5 X5 + step 9: punch-in 1.06-1.08, default 25 % wrong, push-in total p50 4-8 % (K p90 23 %); critic sec.3 item 4 + gap: "face punch-in scale/rate across 9 face channels NOT measured" | VIOLATED (values) + UNKNOWN (rule) | `plan.json` seg_zoom 1.08-1.2; auto zoom 1.15->1.2 in edl; `zoom_every_cut: true` (gen.py:121) forces a zoom change at every cut | cap face zoom 1.04-1.10, drop `zoom_every_cut` for shorts that have full-face runs; measure ref face punch-ins first (open gap) |
| 3 screen types: face only / face bottom / screen only | Kamil 2026-12-01 "sa tez 3 typy ekranow sam mowca, mowca w dole i sam ekran"; C1 G4-G7 (full 14.5-23-46 %, split 41-52, graphic 27-37); C4 G5 face-only 7/17/28 % | VIOLATED (type 1 absent) | gen.py layouts: 3x `split_full`, 3x `full`, end. Time: split 30.1 s (~50 %), screen-only 29.4 s (~50 %), face-only 0 s. v13 had one 1.4 s face-only run (23.8-25.4) | leave gaps between cards on turn/metaphor/human-role lines: e.g. "No i co z tym zrobić?" (w814-819) and "Poproś o dowód." (w832-834) as full face (+ optional 1.06 push); target 10-30 %, runs 1.4-4.6 s (speaker F5, R4); last card -> face is N/A, end card kept |
| Full <-> split switch = hard cut on a sentence start (-0.24..+0.28 s of first word) | speaker F4/R3 (57/63 hard, RE 5/5) | OK (hard), timing PARTIAL | `no_fade_in/out` all scenes (gen.py:17); cards start at their sentence word, lead -0.12 (gen.py:14) | none; add R3 gate later |
| Speaker cut out: head breaks out of rounded tile (IVRhHcmFAcE) | Kamil 2026-12-05 "jak na dole fajnie gosc jest wyciety" + "staraj sie mnie wycinac tlo na dole" -> "Tak, oba"; speaker F1/F2/R1: breakout 180-340 px, RE 215/225/261 | MISSING | `assemble.py:413-423` alpha = rounded box only, no matte (grep behind/Matter/matte in assemble.py = 0 hits); `edl.json` overlay `face_box [0,960,1080,960]`, `face_anchor 0.4`: edge ~250 px above eyes, hair clipped (speaker sec.5 lack #1-2). Plan step 6 (effort L) never started | `assemble.py:413-423`: reuse `behind.py:128` Matter + `:175` clean_edges, draw matte over tile top edge for y < box_top; new `SPLIT_BREAKOUT` in `gfx_types.py:44-52` |
| Tile geometry like RE: x 90, w 900, top ~1330, r 40, bleeds off bottom; width 80-100 % | speaker sec.4 table, RE | VIOLATED | `SPLIT_FULL = (0,960,1080,960)` (`gfx_types.py:49`): half-screen face, tile top 0.50 H (ref 0.65-0.77 H, p50 1330), face box 960 tall vs ref 333-560 | new default box; card band then ends >= 40 px above matte top (R5) |
| Tile edge treatment: soft shadow blur 24-30 / 4-6 px accent border; no outline on head | speaker F7/R6 | MISSING | assemble.py only `alphamerge`+`overlay` | shadow layer under the tile in the same block |
| Stage never moves: one tile geometry per Short | speaker F3/R2, plan step 5 | OK (accidentally) | one `face_box` for all 3 split cards (`options_used split_full`) | keep; add gate |
| Caption never on face/hair, never under the title | Kamil (DIRECTION "Captions never on faces or under the title"); speaker F6/R5: on chest inside tile (~y1580) or 0-90 px above the hair | VIOLATED | `captions.ass`: all 74 events `\pos(540,960)`; `caption_y: 960` = the seam = hair top (`gfx_types.py:49`, split_full); in `full` scenes the same y 960 sits in the middle of the card (code card, form) | position per layout: split_full -> y = box_top - 40 or chest (box_top+150); full scene -> lower third or within the card's free band; add ASS-vs-matte overlap lint (step 19) |
| Graphic never covers the head | speaker F6 (RE 0 overlaps in 774 frames) | UNVERIFIED | cannot check without a current render (S1) | render + YuNet check |
| Corner circle only on request | speaker R8 (0 circles in 12 channels) | OK | no `corner` layout used | keep |
| Face-only for CTA/metaphor/human role/turn; last 2 s full face with CTA | speaker F5/R4 (75/80 end on full face) | PARTIAL | end = existing full-screen end card 2.0 s ("Obejrzyj pełny odcinek", Kamil 2026-12-04 accepted) | OK as is; the face-only gaps above are the missing part |
| Too many jumps to a separate screen; "things appear around him" | memory pipeline-mistakes-log #2 (long 2026-11-05) | N/A for shorts (refs show 27-37 % screen-only) but i3 screen-only ~50 % | 3 full scenes = 29.4 s | cut one `full` scene to `split_full` or shorten (target screen-only 27-37 %) |

### 1.2 Pacing, cuts, transitions

| rule | source | status | evidence | fix |
|---|---|---|---|---|
| Hard cuts, no soft cross-fades (refs 20.6 hard/min vs 1 fade) | ref-full-study cause 3; C5 G5 | OK | `no_fade_in/out` every scene; `SPLIT_OUT` not applied when `no_fade_out` (`assemble.py:419`) | none |
| Cut/change rate 14-18/min; layout switches 14-22/min (band 6.4-22.8); major change ~1.1 s | C1 G1/G6; step 8 | VIOLATED | EDL: 5 layout switches + 4 jump cuts in 57.4 s ~ 10 picture cuts/min (not pixel-measured); layout switches ~5.3/min (< band floor 6.4); card holds 5.4-16.1 s | more, shorter cards (one per sentence), jump cuts `min_seg`; measure with `style_measure.py` |
| Longest static hold <= 5 s (graphic half <= 2.5 s w/o caption motion) | C1 G2, C5 G7, step 8 | VIOLATED | `spis_350`: after `spis` gone (3.08) only the static "350+" until `kafle` at 8.23 = 5.1 s; `meldunek_0`: form idle 0.36-6.4, `big` at 2.84 then static to 6.38 = 3.5 s | add a piece change every <= 2.5 s; `gfx_specs.json` spis_350 |
| Hook: something moves on frame 0, working layout (split) on frame 0 | C1 G3/G7 | OK | hook card `at 0.0`, chat at 0.0, split_full | none |
| Cards overlap in time | plan "one card at a time" (`gfx_events.overlap_problems`) | RISK / UNVERIFIED | overlay times: hook ends 8.57 vs mozg starts 8.208 (0.36 s); spis ends 30.88 vs meldunek 30.612 (0.27 s) | trim `dur` of hook/spis by the overlap; check z-order of the face box during overlap |
| Cut placed 70-110 ms before next word | C3 R2, step 8 | PARTIAL | gfx_lead -0.12 global, keeps cut by word index | per-class lead bands (step 4), not built |

### 1.3 Captions

| rule | source | status | evidence | fix |
|---|---|---|---|---|
| As-said case, not CAPS | C2 G2 (8/8); ref-study cause 9 | OK in plan (caption_case as_said), VIOLATED in the render seen | `plan.json` caption_case; `final.mp4` frames CAPS (S1) | re-render |
| 2-3 words per screen, split on clause | C2 G1/G8 | OK | `captions.ass` lines 1-3 words | none |
| Two type voices (serif italic / pill / colour) on the key word | C2 G6 (6/8), step 19 | MISSING (colour only) | `captions.ass` style `Cap`: Montserrat 92 bold, outline 7, active word `&HC4E22D&`; `caption_emph`, `caption_ahead dim`, `caption_pop` unset | plan keys `caption_emph:"key"` (+scale), `caption_pop:true`; serif accent (Newsreader) needs Chrome captions (engine-stack test 3) |
| Text depth (soft shadow/halo, not flat) | Kamil 2026-12-05 "teksty ... maja taka glebie ... nie sa takie platkie"; engine-stack test 12 | MISSING | ASS black outline 7 = flat sticker look; text cards flat | depth tokens (soft-lift shadow) in HTML captions; test 12 not run |
| Product proper names spelled right in captions | Kamil today ("mention a proper name like Obsidian") | VIOLATED | `captions.ass`: "Mam obsydianę" (ASR) while the tag says "Obsidian = baza notatek" (`gfx_specs.json` mozg_notatek) | `words.txt`/cw.json lexicon fix (Obsidian) before build_edl; add a name list to the plan |
| Words land in step with speech; items never shown before said (ITEM_EARLY 0.05 s) | C2 G3, `build_edl.py:158` | VIOLATED for typed code | `prosba_dowod` `code`, `cps 22`, lines timed sequentially (`scene_lib.mjs:646`): "Punkt bez dowodu" typed ~5.5-6.2 s but said at 7.5 s; "oznacz jako niesprawdzony" typed 6.2-7.4 s, said 8.9-10.1 s (1.3-2.7 s early) | per-line `at` (no key exists) or `cps` ~12 + split into 2 code pieces timed by `rel(c6, w)` |
| Counter lands 100-350 ms BEFORE the number word | text-drawing P1, step 13 | VIOLATED (mild) | `ile` count to 350, d 0.9 from 2.57 -> ends 3.47; word "350" (w762) at 3.13 s -> lands +0.34 s after | start count at `rel(c3,761,-0.55)` |

### 1.4 Drawing, props, composition, motion

| rule | source | status | evidence | fix |
|---|---|---|---|---|
| Props 2D paper with depth, not 3D | Kamil 2026-12-05 "nie 3d ... 2d z glebia"; ADR-0037 rejected | OK | `P("box-open")` etc. = `pp/*.svg` from `gfx/prop_art.mjs` (03:15) | none |
| Props small (~20 % W; <= 0.35 W), cards wide (~88 % W) | Kamil "ogromne"; ref-full-study step 7; DIRECTION rule | PARTIAL | props w 220-400 world vs card slot 560 (box 0.61, brain 0.71 of slot; in old frames ~0.30-0.33 W); cards 0.67-0.78 W (ref 0.88) | enlarge cards to the full slot, keep props <= 0.35 W |
| Fixed stage: title strip, main slot, guru dock, one face_box | Kamil 2026-12-05 "mysl o kompozycji - zdefiniuj kompozycje"; plan step 5 | PARTIAL | main slot identical (x0 y0 w560) in cards, but props at ad-hoc x/y per scene; no stage declaration in gen.py | declare `STAGE = {title, main, dock}` in gen.py, read by every scene |
| Fill the band: coverage p50 0.21, largest object 0.48-0.86 W | text-drawing P9/P10, cause 1 | VIOLATED (visible in old sheet) | `full` scenes (`mozg_notatek`, `prosba_dowod` start, `na_slowo` start) = one prop + empty paper ~55-65 % | add a card behind the prop (card = wide, prop small ON it) |
| Elements appear/disappear in a pattern, no holes | Kamil 2026-12-05 "usunac jeden element i zostawic dzire" | PARTIAL | swaps: chat->box gap 0.05 s but different slots (chat 560 wide at y0 vs box 340 at y80): half-empty 3.73-4.3; question->chat 0.05; shield->code 0.05 (same slot OK); `holeProblems` still observe-only (`scene_check.mjs:71`) | same-slot swap or `dim` instead of `gone`; promote hole check to fail (step 12) |
| Objects do the verb of the sentence (79 % object-specific refs) | object-motion F1; step 10 | PARTIAL ~25 % | object-specific: lupa searches, broom sweeps; generic: brain `hop` x2, shield `hop`, question `roll`, box `shake` | PROP_VERBS table (step 10); brain "cleans itself" = sweep over brain only; shield = check stamp |
| After the act the prop HOLDS (no idle) | object-motion F2 | OK for props (`idle: none`), VIOLATED for guru (`idle: float`) | gen.py props vs guru_* `"idle": "float"` | guru idle none or breathing in dock |
| Icons must act, not hang | Kamil 2026-12-05 | PARTIAL | see above | see above |
| Morph / transform in place instead of replace | text-drawing P4 (12/12 channels) | PARTIAL | in-place: check -> X (`x_at`), form value set, grid fill; none prop->prop | step 12 morph primitive |
| One saturated accent, rest neutral (style bible) | C6 G1/G3; step 22 | VIOLATED | old frames: orange box, pink brain, orange question, teal chips/stat, green zero = 4+ hues; `style/bible.json` absent | palette snap in `prop_art.mjs` to teal + neutrals |
| Withhold then reveal | Kamil 2026-12-05 "rzeczy zamazane ... odkrywamy"; reveal F1-F8 | PARTIAL | 1 device: form "Status ..." lit at "wszystko gra" (`meldunek_0`); nothing else withheld | ghost row / slots for the proof list (step 17) |
| Facts -> screenshot/recording + zoom/highlight | Kamil 2026-12-04 "pokazac nagranie ekranu ... podkreslic zoomowac fakty"; memory short-feedback-2026-12-04 | MISSING | no `img`, `web`, `clip` piece in gfx_specs.json; capability exists (`scene_lib.mjs:205-212` card `img` + `crop`, `webshot.mjs`) | Obsidian vault screenshot (spis 350 notes) cropped in `spis_350` instead of a rebuilt file card; real chat screenshot in the hook |
| Brand logo when a named product is said ("Obsidian") | Kamil 2026-12-05 (today) | MISSING | no logo piece kind in `scene_lib.mjs` KINDS (:34); only end-card `logo` (`render.mjs:42`); `mozg_notatek` shows a text tag only | add `logo` piece (SVG via local brand-asset folder, Simple Icons CC0 where licence allows; ask before installing a package) next to "Obsidian" tag |
| Guru look: older Kamil with hair, brand colours | Kamil 2026-12-05 | OK | `g/*.svg` contain #0891B2 + hair #cfd3d8 (regenerated 03:23 after guru_rig 02:16) | none |
| Guru acts with a PURPOSE, not randomly; docked on the tile edge, 0.10-0.16 W, feet on tile top, 20-60 px beside head | Kamil "ten AI guru wlasciwie nic nie robi ... randomowo"; speaker F9/R7; step 15 | VIOLATED (dock, size) / PARTIAL (purpose) | 3 appearances at ad-hoc spots: (330,760) shock 0.9 s at the very end of `meldunek_0`, (330,200) `think-point`, (330,620) `smile-point`; w 260 of slot 560 = 0.46 slot (~0.24 W in old frame) vs 0.10-0.16 W; mascot not on tile (no tile anchor in `guru_rig.mjs`/`prop_acts.mjs`); `idle: float` | one dock rect in STAGE; guru only on beats with a role (shock at "zepsuty spis i meldunek", point at "Poproś o dowód"); size 0.12 W |
| Guru "2-3 pose changes per beat" | critic S4: UNSUPPORTED (sprite pose count, not measured) | N/A | | do not gate on it |
| Look glow / glow drawing style | memory glow-drawing-style (Kamil 2026-11-23) | N/A (superseded by paper B) | | |
| Fixed frame, content new per beat (unique screens) | memory unique-screens-per-beat; ADR-0035 | OK | scene_map 10 thoughts, 10 ideas | none |

### 1.5 Sound

| rule | source | status | evidence | fix |
|---|---|---|---|---|
| Music: own per short, NOT syncbeat, no drums | Kamil 2026-12-04 "tendencje robienia muzyki w jednym stylu syncbeat"; C7 (refs: no pulse acf 0.03-0.06, dark bed); `gen_music.py:33-35` comment | VIOLATED | `plan.json` `music_palette: tech, key -2`; PALETTES tech = 120 bpm, kick [0,1,2,3], snare, hat_div 4 (`gen_music.py:24-26`). v13 used `ambient` (no kick). `music_ledger.json`: tech written 03:23 | palette `ambient` key != 1 (ledger forbids repeat?) or a new drumless palette (cinematic has kick [0] only); engine-stack test 5/10 for real timbre |
| No mood switches inside one short | Kamil 2026-12-04 "muzyka sie zmienia dziwnie pare razy"; memory | OK | no `music_moods` key | none |
| Bed 20-25 dB under voice, moves <= 8 dB | C7 G6/G7, memory (v13 21.1 dB) | UNVERIFIED | `music_db -9`, duck 0.04/2.5 copied from v13, but palette changed (tech pad_gain 0.014 vs ambient 0.032) so the level differs; no `music_check` in run.sh | run `music_check.py` on the new build |
| SFX sparse: <= 0.7 per 10 s, one repeated pop, no whoosh/riser/ticks | sfx F1-F7, cause 10, step 20 | PARTIAL | `scene_sfx.events(sparse)`: 7 sounds (6 pop + 1 drop) = 1.2/10 s; PLUS `make_beds.py:177` `if ty == "end": whoosh 0.3 s before the end card` is not gated by SPARSE -> 8 = 1.4/10 s | gate the `end` whoosh with `not SPARSE`; one pop per film, not per scene |
| SFX on a cut = same pop +60 ms after frame (the_distilledai 7/12 cuts) | sfx F3-F4 | MISSING | no sound at the 5 layout cuts/jump cuts | one cue list from cut times (optional, family A) |
| Impact only on physical hits | sfx F8, step 21 | OK (none needed) | no `strike` acts | none |
| Loudness -14 LUFS, true peak ~-1 | C7 G1-G3 | UNVERIFIED | `master` key not in plan; assemble default master | check with `master_audio`/ffmpeg ebur128 on the new render |

### 1.6 Structure, end card, process

| rule | source | status | evidence | fix |
|---|---|---|---|---|
| End card: full-screen "Obejrzyj pełny odcinek" + @kamiljan11 | Kamil 2026-12-04 (x2); memory short-feedback | OK | `END` card + `tail: 2.0`, `end_card` key (gen.py:97,120) | none |
| Marker/underline never before its text | Kamil 2026-12-04 "najpierw podkreslenie a potem tekst" | OK | `ul` ring at 4.26 s, chat at 3.78; code marks at word start after line typed (5.76/8.14/10.13 vs typed 4.7/6.2/7.4) | none |
| Retakes always cut | Kamil 2026-12-04 "ucieciu pomylek"; memory | UNVERIFIED | keeps chosen by hand by word index (gen.py:16); `retake_check.py`/`retakes.py` not in `run.sh`/`prep.sh`; dropped ranges are content (w698-708, w724-752), "No po prostu" w829-831 | run retake_check over keeps |
| Each short autonomous (full thought + payoff) | Kamil 2026-11-28/2026-12-04; memory shorts-standalone-value | OK | hook -> cause -> case -> fix (prompt) in 57 s | none |
| Short cover/thumbnail, A/B (>= 2 variants per short) | Kamil 2026-12-04 "thumbnaila zeby sie zgrywalo"; memory ab-thumbnails-always | MISSING | no `cover/` in work dir (v13 had `cover/`, `covers.png`) | run cover step before send |
| Real fact claims proven by source | memory + Kamil | see 1.4 | | |
| Watch frames at 12 fps, not stills | Kamil 2026-12-05 + trap list | UNVERIFIED | no 12 fps strip of i3 in the work dir | strips after next render |
| Regression checklist (guru regenerated, plan keys vs last accepted plan, scene_map 0 problems) | DIRECTION.md bottom | PARTIAL | guru regenerated (OK); plan keys differ from v13: `music_palette` ambient->tech (regression), `seg_zoom` dead, `sfx_density` new; scene_map has 10 thoughts | add keys diff to `run.sh` (print v13-vs-current plan keys) |

## 2. Engine research verdicts (engine-stack.md sec.2-3) vs reality

Kamil's approvals: 2026-12-04 "Tak, wszystko" = Blender, Inkscape, icon npm, ComfyUI + Z-Image; 2026-12-05 "Tak, test" = EffectCraft; "Tak, workflow". The five engine picks below are RECOMMENDED only: "each install needs his OK" (video1-transfer sec.3, open question).

| engine | verdict (engine-stack) | approved by Kamil? | installed? | used in i3? | action |
|---|---|---|---|---|---|
| ACE-Step 1.5 (music, MIT) | test #10, after sampled beds | no (open question) | no: `~/.cache/huggingface/hub/models--ACE-Step--Ace-Step1.5` = 12 KB stubs | no | needs OK; this is the real fix for "same music / syncbeat"; i3 used numpy palette `tech` (drums) |
| FluidSynth + GeneralUser GS / VSCO-2-CE | test #5 first for music | no | `which fluidsynth` = none | no | needs OK (Ubuntu repo, low risk) |
| Kenney CC0 / Sonniss SFX | test #7; own event wiring first | no | no files found | no (own numpy sounds + `scene_sfx.py`) | wiring done in part (commit 0d72982), sample bank not |
| pedalboard (SFX processing) | test #7 | no | `import pedalboard` fails | no | |
| Rive (mascot) | TEST #8 after own rig cut into groups | no | no | no | prerequisite not done: `guru_rig.mjs` has no per-part groups/pivots |
| Fluent Emoji + vtracer | test #6/#14 | no | vtracer: no; Fluent: no | no | |
| Phosphor + Tabler (ADR-0036 "proponowane") | variant B of bake-off, "flat icons look corporate/empty" | yes (04.12 "Tak, wszystko") | yes, in `node_modules/@phosphor-icons/core` | no (paper props instead) | fine, B rejected by look |
| ComfyUI + Z-Image-Turbo (variant C) | test #6 | yes | yes: `~/Dane/comfy/models/diffusion_models/z_image_turbo_bf16.safetensors` (20 GB models) | no; variant C "NEVER rendered" | candidate for objects without a paper SVG (e.g. Obsidian-like metaphors) after palette snap |
| GSAP MorphSVG / DrawSVG / MotionPath | test #2, no install (free) | n/a | `node_modules/gsap` present | no: 0 hits for MorphSVG/DrawSVG/MotionPath in `gfx/*.mjs` | the missing morph primitive (plan step 12) |
| CSS `linear()` springs | test #2 | n/a | web platform | no (cubic-bezier tokens; `prop_acts` enter OUT 1.15 overshoot) | step 9: no overshoot per measurements |
| EffectCraft 0.26.0 | test, then recheck later | yes (05.12 "Tak, test") | yes `~/Apps/effectcraft-0.26.0` | no (one headless test only) | not needed for i3 |
| Blender 3D props | ADR-0037 | installed 04.12 | yes | rejected 05.12 | closed |
| RVM (`behind.py`) head breakout | engine-stack "keep; tune" | n/a | yes | NOT used for the speaker (only card text behind speaker) | the breakout (speaker F1) |
| Captions in Chrome renderer | test #3, "the one engine gain" | n/a | no work | no (libass) | blocks second type voice + text depth |

Engine-stack headline: engines are not the main gap (music timbre, drawing throughput, SFX bank yes; rest = grammar/wiring). In i3 the wiring items that cost nothing and were not done: breakout (RVM exists), captions voice, gfx events -> SFX cue list (partial), guru dock.

## 3. Research items marked but never implemented: top 15 by impact

| # | item | source | why it matters here |
|---|---|---|---|
| 1 | Speaker breakout tile (RVM matte over tile top edge, RE geometry) | speaker F1-F2, plan step 6 | Kamil's explicit "Tak, oba" request; the main visual "cloned" signal; ours clips the hair |
| 2 | Full-face screen type + face-zoom gate (3 screen types, 10-30 % face-only) | C1 G4-G7, C4 G5, speaker F5 | i3 has 0 s face-only; face zoom has nothing to act on |
| 3 | Fixed stage declaration (title strip, main slot, guru dock, face_box) + guru docked on the tile edge | step 5, step 15, speaker R7 | composition + guru "random" complaint |
| 4 | Real-source pieces: screenshot/recording cards + brand logo | Kamil 2026-12-04, 2026-12-05 today; C4 types V/B/N | facts shown as rebuilt fake cards; Obsidian only as text |
| 5 | Clone-test harness + ledger import + beat lint (steps 1-3) | ref-full-study sec.3 | no measurement exists; research_gate passes a render that uses none of the research |
| 6 | Caption voice + position + depth (second voice, chest/above-hair position, soft shadow, Chrome captions) | C2 G6, speaker R5, engine-stack test 3/12 | captions on the hair seam; flat outline |
| 7 | Music engine: drumless palette now, sampled beds (FluidSynth) / ACE-Step later | Kamil 2026-12-04, C7, engine-stack tests 5/10 | i3 "tech" = 120 bpm kick every beat |
| 8 | Word-bound event resolver per class (`on: word`, lead bands) | step 4, C3 | code lines and counter are timed by seconds, ahead of speech |
| 9 | Morph primitive + hole check as FAIL + same-slot swaps | step 12, text-drawing P4/P5/P7 | "dziura na kompozycji" |
| 10 | Prop verb table + named part groups (lid, pane) | step 10, object-motion F1-F2 | 75 % of acts are generic hop/roll/shake |
| 11 | Pacing gates: `short.max_gap` 8 -> 5, `short.changes` 14/min, `style_measure` wired into `film_check` | step 8 | 5-16 s cards, 5 s static holds |
| 12 | Reveal grammar (ghost row, slots, mask, zoom-out reveal) by film type | reveal F1-F8, steps 16-18 | Kamil "rzeczy zamazane ... odkrywamy"; only 1 device |
| 13 | SFX budget/signature + one cue list from gfx frame events | step 20, C7 | 1.2-1.4 per 10 s incl. an un-gated end whoosh; no cut pop |
| 14 | Style bible (one accent, stroke widths) + paper fibre texture | step 22, C6 G1/G3 | 4+ hues in props; flat paper |
| 15 | Short cover A/B + retake check in `run.sh` | memory ab-thumbnails-always, retake rule | no cover for i3; retakes unverified |

## 4. Fix order for iteration 4 (smallest change that moves what Kamil sees)

1. Re-run `run.sh` (S1/S2) and watch it before anything else.
2. Insert face-only gaps (w814-819, w832-834) + drop `zoom_every_cut`, cap zoom 1.06-1.10, add the film_check zoom-on-split gate.
3. Breakout tile + caption position (items 1, 6 of the list) in `assemble.py` / `gfx_types.py`.
4. Music palette: drumless; SFX: gate the end whoosh; counter and code line timing.
5. Obsidian: screenshot + logo piece; fix "obsydianę" via lexicon.
6. Stage dock for the guru; guru idle none; props <= 0.35 W on wide cards.

Status: VERIFIED for rows with file:line / command evidence; UNVERIFIED rows are marked (no current render exists: `final.mp4` predates the build).
