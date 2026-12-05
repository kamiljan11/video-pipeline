# Reference Shorts, full study: why our D3 render is still far from the references, and the plan (2026-12-05)

Synthesis of one audit and five studies done on 2026-12-05 on top of the 2026-12-01 component research. No new video was
measured for this document. It only joins and ranks what those reports measured.

Inputs (outside git, in the reference folder; paths relative to the `ref-styles/` folder):

| key | report | what it is | videos |
|---|---|---|---|
| audit | `2026-12-05/study/audit.md` | research -> code audit, 170 rows: IMPL 50, PART 71, MISS 49; D3 re-measured with `style_measure.py` and `_work_C7/analyze2.py` | D3 + the C1-C7 sets |
| object-motion | `2026-12-05/study/object-motion.md` | what objects do, which verb, on which word; 48 timed acts | 38 refs + D3 |
| reveal | `2026-12-05/study/reveal.md` | withhold and reveal devices, by video type | 123 (auto, incl. RE and D3), 51 refs by eye |
| text-drawing | `2026-12-05/study/text-drawing.md` | text x drawing x speech, composition (`comp.py`) | 121 refs (auto) + 43 by eye + 7 bake-offs |
| sfx | `2026-12-05/study/sfx.md` | what sound plays at a visual event (`sfx_classify.py`, ETA) | 123 refs + 3 extra + D3 |
| speaker | `2026-12-05/study/speaker.md` | speaker tile, head breakout, switches, mascot on the tile | 100 refs + D3 |

Earlier research reused, not redone: `2026-12-01/components/COMPONENT-C1..C7.md`, `2026-12-01/PROFILE-*.md`, and in this repo
`docs/designs/2026-12-05-ref-motion-catalog.md`, `2026-12-05-mg-styles-mechanics.md`, `2026-12-05-animation-repos-review.md`,
`2026-12-04-drawing-bakeoff.md`.

Our render: `bakeoff-D3-guru-paper.mp4`, a 360x640 gfx preview of 55.07 s. Its geometry is x3 with +-3 px error. It had no
assembled sound: `make_beds.py` SFX were not in it.

Evidence format: `channel/videoId@seconds`. "ref p10/p50/p90" = percentiles over reference videos as each study reports them.

## 0. Coverage per channel (videos checked, per study)

| channel | object-motion (15 fps strips) | reveal (auto / by eye 12 fps) | text-drawing (by eye / comp.py) | sfx (auto / frame-checked moments) | speaker |
|---|---|---|---|---|---|
| the_distilledai | 4 | 10 / 3 | 5 / 10 | 10 / 6 | 10 |
| kurzgesagt | 3 | 10 / 6 | 5 / 10 | 10 / 3 | 3 |
| ExtraHistory | 3 | 10 / 5 | 4 / 10 | 10 / 3 | 3 |
| CasuallyExplained | 3 | 10 / 3 | 3 / 10 | 10 / 0 | 3 |
| arjay_the_dev | 3 | 10 / 6 | 4 / 10 | 10 / 3 | 9 |
| EricWTech | 3 | 10 / 4 | 3 / 10 | 10 / 0 | 10 |
| morensaraev | 3 | 10 / 3 | 3 / 10 | 10 / 3 | 10 |
| morenicksaraev1 | 3 | 10 / 3 | 3 / 10 | 10 / 0 | 10 |
| nicksaraev.daily1 | 3 | 11 / 3 | 3 / 11 | 10 (+qm7H3a719MA) / 0 | 11 |
| nickautomates | 3 | 10 / 4 | 3 / 10 | 10 (+ACIHa7A2j9Q) / 0 | 10 |
| marcinkrupinski | 3 | 10 / 5 | 3 / 10 | 10 / 0 | 10 |
| nivedan.ai25 | 3 | 10 / 5 | 3 / 10 | 10 / 3 | 10 |
| Richard Eve (IVRhHcmFAcE) | 0 | 1 / 1 | 1 / 1 | 1 / 0 | 1 (774 frames @12 fps) |
| ours (D3) | 1 | 1 / 1 | 1 (+6 bake-offs) / 7 | 1 / 1 | 1 |

Weak spots in coverage: by-eye motion is 3 videos per channel for 11 of 12 channels. SFX frame checks cover 6 channels; the
images for CasuallyExplained, EricWTech, marcinkrupinski, morenicksaraev1, nickautomates and nicksaraev.daily1 were made but
nobody looked at them. Speaker geometry outside Richard Eve comes from 3 ruler frames per channel.

## 1. Why D3 is still far from the references: the 10 biggest causes, ranked

Ranking = how much of the visible gap each cause explains (size of the measured gap x share of screen time it touches).
Cause 0 sits under all ten: **none of these numbers is measured on our render before anyone watches it.** `style_measure.py`
is not called by `film_check.py`. No motion, word-sync, composition, SFX or speaker measure exists in the pipeline. The 0 ledger
rows for C1-C7, the profiles and the 2026-12-04/05 designs mean `research_gate` passes a render that uses none of this research
(audit section 10).

| # | cause | evidence (ours vs refs) | studies |
|---|---|---|---|
| 1 | **Sparse, scattered stage.** No hero card holds words, a number and a picture together; small pieces float on empty paper. | `comp.py`: zone coverage D3 0.064 vs ref p10/p50/p90 0.09/0.21/0.47 (all 7 bake-offs 0.062-0.066, below ref p10). Largest object D3 0.30 W vs 0.48/0.86/0.98. Peak elements p90 7-9 vs ref p50 6. Cards 420-600 px (39-56 % of W) vs ~88 %. Full-layout scenes leave ~55-65 % empty paper (1 fps sheet 12-23 s, 46-53 s). D3@42.0 true hole (chip, magnifier and guru scattered after a card left). Anchors: morensaraev/VjT3X9sLOI4 coverage 0.26, largest 0.85; the_distilledai/WvyKrUzhe_M 0.231 / 0.71; IVRhHcmFAcE 0.218 / 0.79. | text-drawing P9, P10; audit #2 |
| 2 | **Objects do not do the verb of the sentence.** Our acts are generic whole-body moves (hop, strike, roll, shake, spin), the same for a die and a drone. They are timed in typed seconds, not on words, and props keep moving after the act. | Object-specific acts: ref 79 % (38/48) vs ours 0 %. After the act, refs hold in 83 % (post-act motion median 0.11); ours: dice 0.78 (rolls 3x at 14.41, 15.94, 16.41 s), magnifier 0.73 (42.3-43.1 s). Act onset vs trigger word: ref -422/-100/+63 ms; ours not bound to words. the_distilledai/b73VA1Eu0Cc@27.67: the crack spreads over the window in 400 ms, ends 130 ms after "cracks", then motion 0.00. morensaraev/B95F3F37wIs@4.07: the lid closes in 400 ms and ends 50 ms before "closed". | object-motion F1-F3 |
| 3 | **Too few picture changes, and soft cross-fades where refs hard-cut.** | D3 3.27 cuts/min vs Saraev 15.5-17.8 (ref band 5.8/16.1/24.0). Cut interval p50 12.1 s vs 2.2/3.0/5.9. Longest major hold 7.4 s (target <= 5). Five scenes of 9-13.6 s. 12 fps strip at 27 s: a 4-frame cross-fade (`gfx/template.html:104` `.web{animation:fade .35s}`). Refs: 20.6 hard cuts/min vs 1.0 fades/min (C5 Eric family). Gates are loose: `short.max_gap` 8 s, `short.changes` >= 8/min. | audit #1, #6; C1, C5 T11-T13 |
| 4 | **The speaker is pasted in, not integrated.** SPLIT_FULL puts the face over the whole bottom half; the box edge clips the hair; the caption sits on the hair; there is no breakout, no tile edge treatment. | D3 face box 670 px vs 333-560. D3 box top 957, breakout 0 (hair cut). Ref breakout p10/p50/p90 100/225/320 px; Richard Eve IVRhHcmFAcE 215/225/261 over 774 frames, tile top 1330-1332, x 90-991, std 0. Graphic-to-head gap RE 70/89/286 px, 0 overlaps in 774 frames. 5 of 9 face channels and RE do a breakout. | speaker F1-F2, F5-F6; audit #9 |
| 5 | **Pieces are replaced, never transformed; labels and holes break the picture.** | Morph / in-place transform in 12/12 channels (0.17-0.5 s), ours none: morensaraev/VjT3X9sLOI4@21.83-23.08 stepper accordion, the_distilledai/WvyKrUzhe_M@22.08 staircase becomes a curve on "zoom out", kurzgesagt/39Hc0MZtE4w@74.25 SALT -> IODIZED SALT in place. Label left behind by its prop: D3@16.33 (the die flies, "zgaduje" stays; `.prl` is a sibling of `.pra`, `scene_lib.mjs:661-673`). Same-slot swap gap: ref <= 0.25 s (morensaraev/c84v5VNq9TA@5.83-6.08, 0.17 s) vs our SWAP_S 0.5 and an observe-only hole check. | text-drawing P2, P4, P5, P7 |
| 6 | **The guru floats and freezes.** It is not docked on the tile edge, it is the wrong size, and it does not act. | D3 guru 0.11-0.23 W floating mid-slot vs mascot 0.10-0.16 W docked. Saraev mascot stands on the tile top edge in ~7-9/10 split frames, 20-60 px beside the head, ~150-170 px wide (morensaraev/VjT3X9sLOI4@3, hard hat + blueprint). 12 fps strip 14.0-15.5 s: 18 frames with the same guru pose while the die rolls; ref sprites change pose 2-3 times per beat. | speaker F8; text-drawing P9-P10; audit #3 |
| 7 | **Motion curves read as snap-then-freeze, and paper props slide instead of being drawn.** | Card entrance t90 by tokens 4 f vs ref 3/8/16.5 f (C5 T1, n=946); `F.card` is missing. Prop enter overshoots (`prop_acts.mjs:13` OUT 1.15) vs ref max progress 1.00/1.00/1.05; ref card overshoot > 1.10 in 0.4 %. The strike winds up -38 deg (`:59`) vs 0 of 13 measured ref acts with anticipation. Shake is a linear zigzag that stops at speed (`:68-70`). Paper channel draws on twos: the_distilledai/b73VA1Eu0Cc held-frame share 0.42-0.50 inside acts, drone on ones 0.00. Ours 0.22-0.39, from easing plateaus, not stepping. | object-motion F4-F5; C5 X1-X5; audit #4, #7 |
| 8 | **No withhold or reveal grammar, and gfx does not know the film type.** | Refs withhold by ghost, cover, slot, deck or mask, never by held blur (22/22 blur candidates were entrances or exits). nicksaraev.daily1/0RcN_Ujbs90@14.0-14.83: ghost Do-row lit at 14.75 on "broken,"@14.71. arjay_the_dev/KmALeOL4XLk@19.42-20.75: empty slots 1-3 filled at 20.42/20.58/20.75. morensaraev/QikAO48pHoo@0-0.92: face-down deck flips 3 f each. Hidden time 0.7/1.4/2.0 s. Camera zoom-out reveals 0.9-3.2 s; ours D3@4.0-4.25 is 3 f. News films withhold nothing (marcin, nivedan, RE). `content_kind.py` knows only solo/talk. | reveal F1-F8 |
| 9 | **Captions in the wrong voice and place.** | D3: CAPS Montserrat with a black outline, one type voice, keyword by colour only. Refs: as-said case 11/11 channels, two type voices 6/11 (C2-G2, G6). D3@5: caption across the hair at the seam. Refs put it inside the tile on the chest (RE ~y1580) or 0-90 px above the hair. | audit #5; speaker F5 |
| 10 | **The planned sound design is the opposite of the references.** D3 itself was silent, but what the pipeline would add is wrong. | Locked SFX per 10 s: refs p10/p50/p90 0/0/0.16; densest channel (the_distilledai) 0/0.11/0.69. `make_beds.py:170` puts a whoosh 0.3 s before every scene card, `:169` adds a riser + impact per chapter, and `:161-163` plays up to 32 count ticks. Refs: 0 risers in 133 videos, 0 typing clusters, counts silent (morensaraev/VjT3X9sLOI4@7.37-8.2). The untracked `music/scene_sfx.py` (written by another session) allows 22 sounds per 10 s on the premise "a sound on each event". When refs use a sound, it is one repeated pop, +60 ms after the frame (the_distilledai/WvyKrUzhe_M: 7 of 12 cuts carry the same pop, same-sound share 0.54 vs 0.04 chance). | sfx F1-F7; audit #11 |

### Where the studies disagree, and what this plan does

- **Springs vs no overshoot.** Audit S1 (mg-styles #1) asks for spring/wobble physics. object-motion measured 0 of 13 acts with
  anticipation and max progress <= 1.05 (one 1.05). C5 T5 puts card overshoot > 1.10 at 0.4 %. Decision: settle = critically
  damped ease-out with no visible overshoot. Overshoot is allowed only for stamps (1.5 -> 1 slam, EricWTech/AFBNHW0-2Cs@10.03),
  badges and mascot pops, and pendulum swings of hanging things (the_distilledai/b73VA1Eu0Cc@28.90). The "props hang" look is
  cause 2 (no verb, no hold), not a missing spring.
- **Impact stack vs after-state.** Audit S2 asks for a ring + dust + flash + kick. object-motion: the result of a hit is the
  object's own after-state (hole, crack, lid open), not a decoration. sfx: an impact sound only on physical hits. Decision: drop
  the generic ring. Physical hits get the after-state, a small kick (<= 6-12 f) and one impact sound from the burst time.
- **How much is word-locked.** C3: only 20-40 % of non-caption events are word-locked (most hang on scene structure).
  object-motion / text-drawing: acts, ticks, counts and highlights sit on words. Decision: bind the word-bound classes (an act
  that names its object, a count landing, set items, highlight, stamp, reveal); leave entrances on beats. Target locked share
  20-40 %.
- **Lead per class.** Captions and micro events: -53..+10 ms (C3). Object acts: -422/-100/+63 ms (object-motion). Highlights,
  stamps and reactions: -170..+100 ms (text-drawing). Counters land 110-263 ms before the number word. Cuts: 70-110 ms before the
  next word. One band per class, not one global lead.
- **Held blur reveal.** It was not found (reveal F1). It is not built.

## 2. Step plan

Columns: **U** = keeps or raises "content drawn new per spoken beat"; **O** = keeps the fixed stage (no chaos). Effort: S < 1
session, M 1-2 sessions, L 3+. Every step ends with its gate green and the clone test (section 3) re-run; a step whose clone
metrics do not move toward the band is reverted, not tuned by eye.

| # | group | change | file / module | automatic gate or measure | ref that proves it | effort | U | O |
|---|---|---|---|---|---|---|---|---|
| 1 | process gates | Build the clone-test harness (section 3) and take the baseline: D3 re-rendered at 1080x1920 + the 3 anchor refs | new `tools/clone_test.py`, ports of the scripts named in section 3 next to `style_measure.py` | the 3 anchors score in-band on >= 90 % of the metrics that apply to their form; otherwise a band or port is wrong | all studies | M | - | measures it |
| 2 | process gates | Import the findings into the ledger (`ref-styles/2026-12-05/study/ledger-import.json`: 51 findings = 40 from the studies + 11 audit gaps; 4 audit gaps and 1 study finding were merged into their duplicates) and give this doc a `ledger-forms` line + an order-of-work section after the sync, so `research_gate` blocks a render with open rows | ledger via `ledger.py`, then `design_ledger.py sync` | `design_ledger.py check` exit 0; `research_gate` todo for `shorts` = 0 before a render | audit section 10 (0 rows today) | S | - | - |
| 3 | process gates | Beat table lint before gfx code: per beat {word span, OBJECT noun, ACTION verb, device, prop class, reveal device, stage slot}; generic acts <= 25 % per film; >= 1 morph/set per 15 s of drawn scene; within-film unique compositions >= 0.80 | new `beat_lint.py` next to `screen_grammar.py` / `scene_map.py`; `film_check.py:1004` scene_unique 0.62 -> 0.80 | lint exit 0; scene_unique >= 0.80; no exact twin of our last 5 Shorts | object-motion F1 (79 % object-specific), text-drawing P4 (12/12 morph), C4-U1 | M | yes | yes |
| 4 | process gates + word sync | Word resolver: pieces, acts, counts, set items and reveals take `on: "<word>"` + `lead` from `cw.json`; lead bands per class (section 1, "Lead per class") | `gfx/prop_acts.mjs:28`, `gfx/scene_lib.mjs:94` (pieceAt), `:278-279`, `:543`; new timing check in `gfx/scene_check.mjs` | spec: every word-bound event in its class band, fail list with offsets; render: `c3_sync.py` locked share 20-40 %, locked lag p50 -53..+10 ms; acts >= 75 % in [-300, +100] ms | object-motion F3 (n=48), C3 R1/R4, text-drawing P6 (n=22) | M | yes | yes |
| 5 | speaker + composition | Fixed stage per video: one declaration {title strip, main slot rect, guru dock rect, face_box} read by every scene; one face_box per Short; guru always in the dock | `gfx/scene_lib.mjs:23-27` (sceneSafe), `gfx/guru_rig.mjs:19`, `build_edl.py:251-257` (per-card face_box), `gfx_types.py:44` | spec: main slot identical across scenes (+-2 %), guru box inside the dock in every scene, distinct face_box count = 1; render: tile top +-2 px over all split samples | speaker F2 (RE std 0 over 774 frames, Saraev 30/30 frames), text-drawing P9 | M | content varies inside the slot | this is the stage |
| 6 | speaker | Breakout tile as the default split: RE geometry (x 90, w 900, top 1330, radius 40, bleeds off the bottom); RVM matte of the box source drawn over the tile top edge; head edge feathered 1-2 px, no stroke; soft tile shadow (blur 24-30 px, opacity <= 0.1) or a 4-6 px accent border; caption on the chest (y >= box_top + 150) or 0-90 px above the hair; graphic band ends >= 40 px above the matte top; corner circle only when the plan names it | `assemble.py:413-423`, reuse `behind.py:128` Matter + `:175` clean_edges, `gfx_types.py:44-52`, `gfx/render.mjs:91` WIN_V, `gfx/scene_lib.mjs:26` | YuNet at 4 fps in split segments: box_top - hair_top in [180, 340] for >= 90 % of samples, and >= 60 % changed pixels in the 120 rows above the box over the face span; card alpha AND matte overlap = 0 px; caption AND matte = 0 px | speaker F1, F5, F6, F9; RE IVRhHcmFAcE 215/225/261 px | L | - | yes |
| 7 | text-drawing + composition | Fill by area and size by role: `fillProblems` uses the union AREA of solid pieces and fails below 0.30 of the safe band; a pictorial prop is capped at 0.35 W; a prop > 0.40 W must carry a label, count or tag within 0.5 s; props sit in a card slot (one visual language); guru 0.10-0.16 W | `gfx/scene_check.mjs:286-296` (bbox, FILL_MIN 0.45, observe only), `gfx/scene_lib.mjs:171-178` (EXPLAIN_CHECKS.prop min 80 px), prop/panel drawers | render `comp.py`: zone coverage p50 >= 0.09 (target 0.21), largest object p50 >= 0.48 W, elements p90 <= 9 (target 6), empty band p50 <= 0.29, centroid x offset p50 <= 0.07 | text-drawing P9-P10 (121 refs), audit #2/#10, bake-off B5-B7 | M | yes | yes |
| 8 | motion grammar | Pacing and transitions: card swaps hard-cut by default; a closed transition set {cut, cross-fade 3-6 f, blur-dip, dim-then-cut, paper wipe ~16 f}, one family per film; cuts placed in word gaps 70-110 ms before the next word; `short.max_gap` 8 -> 5 s, `short.changes` 8 -> 14/min; `style_measure.py` wired into `film_check.py` as a gate | `gfx/template.html:104`, `gfx/count_lib.mjs:36` FADE_OUT, `build_edl.py:80-92`, `style/checklist.json`, `film_check.py:380, 1181` | `style_measure.py`: cuts/min >= 5.8 (target 14-18 for the talking-head family), longest major hold <= 5 s; C5 `cuts.py` hard cuts/min, `trn.py` fades/min in the family band (Saraev 4.8-6.1, never above 9.5) and length 67-400 ms; C3 cut -> next word p50 70-110 ms, cuts inside a word <= 22 % | C1-N1, C5 T11-T13 (blur-dip 16-22 of ~33 fades in the Saraev family), C3 R2 | M | more beats -> more new pictures | fixed set, one family per film |
| 9 | motion grammar | Motion tokens and act curves: `F.card` = 24 with `land` (t90 ~8 f); pop only for stamps, badges, mascot; enter max excursion <= 1.05; no wind-up unless the verb is `windup`; shake damped to rest; exit instant or short ease-out; camera move 0.6 s, punch-in 1.06-1.08, zoom in log space with ease-out | `gfx/motion_tokens.mjs:9-16`, `gfx/scene_lib.mjs:66-69, 82-84`, `gfx/prop_acts.mjs:11, 13, 59, 68-70` | sample actsTrack at 30 fps: min progress >= 0, max <= 1.05 (hanging swing and stamp exempt); render C5 `bursts.py`+`fit.py`: entrance t90 p50 6-10 f, ease-out family >= 55 %, `ent.py` overshoot > 1.10 <= 5 % | C5 T1-T5 (946 entrances), object-motion F4 (n=46) | S | - | yes (calmer) |
| 10 | motion grammar | Prop verb table and named parts: `PROP_VERBS[class]` (container open/close/reveal/receive; glass crack/fall-out; sign drop+swing/stamp; agent fly-in/hover/rise/grab; tool snip/press/write; line grow/trace/connect; counter roll/fill; set tick-per-word/flip-chain) + a 1-frame `swap` verb; props drawn with part groups and pivots (lid, pane, needle, door); per-verb lengths (swap 1-2 f ... counter 18-19 f, act <= 18 f unless ongoing); after the act the prop holds; idle motion only for ongoing verbs; the same act at most once per prop per beat | new table in `gfx/prop_lib.mjs`, `gfx/prop_art.mjs:11-33` (flattened SVG today), `gfx/prop_acts.mjs:9-11, 45-75`, `gfx/scene_lib.mjs:175, 662-663` | spec lint: verb in its class, generic <= 25 %, required part id present; render `roi.py` post-act motion share <= 0.15 over 1.5 s (ref median 0.11) unless the verb is ongoing | object-motion F1, F2, F4 (48 acts, 9 channels) | L | yes (verb = the spoken verb) | yes (hold) |
| 11 | text-drawing | Labels move with their prop: `.prl` inside the `.pra` wrapper; tags, lines and rings attach to `id.part`; prop exits transform or dim instead of flying off the frame | `gfx/scene_lib.mjs:661-673`, CSS `:1216-1217`, `gfx/anchor_lib.mjs:8-40`, `gfx/prop_acts.mjs` SIDES | DOM probe: label centre within 0.1 W of the prop centre at every act key time; tag `on` resolves to an existing part | text-drawing P2 (10/12 channels), D3@16.33 | S | - | yes |
| 12 | text-drawing | Morph primitive `morph: {from, at, d}`: piece A becomes B in the same box (FLIP box tween + crossfade, MorphSVG for SVG props), text <-> object allowed; older pieces of the same idea dim instead of exiting; `holeProblems` promoted to fail with SWAP_S 0.5 -> 0.25 | new in `gfx/scene_lib.mjs`; `gfx/scene_lib.mjs:852` dim; `gfx/scene_check.mjs:66-89` | spec: morph d in [0.17, 0.5]; >= 1 morph or set per 15 s of drawn scene; holeProblems = 0 (spec level; the pixel hole tracker is not gate-grade) | text-drawing P4, P5, P7 (12/12, 4 channels text<->object) | M | yes | yes (in place) |
| 13 | text-drawing | Numbers count inside the object they describe: `count` on any piece part (badge on a prop, button, bar); ease-out quad, 0.25-1.3 s (1.6 s above 10,000); lands 100-350 ms before the number word; every spoken number in a drawn scene maps to a count or set; set items act one per word or with a 4 f step | `gfx/scene_lib.mjs:361, 543` (stat only), prop drawer `:661-673`, `gfx/motion_tokens.mjs:16` STAGGER | spec: count end - word start in [-0.35, +0.1] s; d in [0.25, 1.3]; group item times within +-130 ms of word starts or a constant 4 f step | text-drawing P1 (8/12), object-motion F3/F6, C5 T22 | S-M | yes | yes |
| 14 | motion grammar | Paper look drawn on twos: paper props and guru step at 15 drawings/s; machines (drones, vehicles, counters) on ones | `gfx/render.mjs:39`, per-piece `steps` option in `gfx/prop_acts.mjs`; `gfx/guru_rig.mjs:46-54` pose swaps | render `roi.py` held-frame share inside paper acts 0.35-0.55 | object-motion F5 (the_distilledai 0.42-0.50; drone 0.00) | S | - | yes |
| 15 | speaker + motion | Guru acting rig, docked: pose track (talk, blink, react, crouch) with steps(1), 2-3 pose changes per beat while it is on screen; feet on the tile top +-6 px, 20-60 px beside the head span, never over the face; at most 2 gesture beats per Short (raised finger -> guru or card on the same frame) | `gfx/guru_rig.mjs:19, 46-56`, `gfx/prop_acts.mjs` (pose track); gesture cue from face/hand detection | spec vs EDL face box: guru bbox bottom = box top +-6, guru AND (YuNet face + headroom) = 0; gesture act within +-2 frames of the cue, count <= 2 | speaker F7-F8 (morensaraev/AZjB3d3pDgU@3.8-4.1), audit #3, motion catalog #5 | L | yes (acts the beat) | yes (docked) |
| 16 | reveal | Film type as an input: list / myth-buster / tutorial / explainer / story / news, each with its allowed reveal devices; news withholds nothing | `content_kind.py:1-12` (solo/talk only), gfx scene planner | plan: type set; list / myth / tutorial film with 0 withhold events = warn (observe), news with any = warn | reveal section 4 (type table), F8 | S | yes | yes |
| 17 | reveal | Withhold devices in the main slot: `ghost_at` / `lit_at` (enter at 0.3 opacity, lit in 2 f at the end of the trigger word), the myth pair wrong -> strike -> right lit, numbered empty `slots`, a `deck` kind (face-down cards flip 3 f each, 1 f stagger, "i of N" tile per item), `mask` until (A/B, "???") | `gfx/scene_lib.mjs:840-866` (pieces, TIME_KEYS), KINDS `:34-35`, keyframes `:1187` | hidden time in [0.6, 2.5] s; reveal 2-3 f; lit_at within 0.15 s of the trigger word end; every slot filled and every mask lifted before the scene ends | reveal F1-F5 (0RcN_Ujbs90, KmALeOL4XLk, QikAO48pHoo, fragC0Pw4Do, gGkC_JgplQ0) | M | yes | yes (slots fixed) |
| 18 | reveal | Camera reveal and wipes: zoom-out from one piece to the whole over 0.9-1.6 s, ease-out, labels at end + 0..0.1 s; clip-path wipe entrance and a `compare` divider (0.5 s, second label after it stops); spoken question -> answer: visual change 0.2-0.4 s after the answer's first word, keep the 0.2-0.4 s pause | `gfx/scene_lib.mjs:100-136` (camKeyframes linear, zoomStops punch-in only), `:922` (only clip-path use); new reveal checks in `gfx/scene_check.mjs` | camera scale change > 1.5x within a card: duration >= 0.9 s, no piece enters during the move; wipe 2-6 f @12 fps; per "?" sentence a visual change in [answer - 0.1, answer + 0.6] s | reveal F6-F8 (kurzgesagt/oNTaHYXQ4MM@16.9-18.1, ExtraHistory/rSAwLIw9P2Y@2.97, qa.json n=10) | M | yes | yes |
| 19 | text-drawing (captions) | Captions: as-said case by default; a second type voice (serif italic or pill) on the key word; upcoming words dim by alpha; caption never on the face or hair | `build_edl.py:556, 586, 594, 599` | ASS lint: case as-said, 2-3 words per screen; render: caption box AND face/matte box = 0 px | C2-G2 (11/11), C2-G6 (6/11), speaker F5 | S | - | yes |
| 20 | sound effects | SFX budget and signature: retire the per-event premise (`music/scene_sfx.py`), the 0.3 s early whoosh, the chapter riser, count ticks and letter keyticks; one pop/click per film (30-150 ms, centre 0.5-1.2 kHz, jitter <= 1 semitone); start 0..+80 ms after the rendered change frame (one cue list from gfx frame events); level = voice p90 - 6..-12 dB, >= 50 % of cues in a word gap; an impact only from prop strike/roll bursts at 0..+60 ms | `music/make_beds.py:158-218`, `assemble.py:486-488`, `gfx/prop_acts.mjs:39-76` (export bursts), `gfx_events.py` | plan: cues/10 s <= 0.7 (default 0.1-0.3), <= 2 sfx names, no tick/type/riser trains; render `sfx_classify.py`: locked SFX/10 s <= 0.7, onset in [-40, +100] ms, kind in {pop, click, thud}, same-sound share - chance >= 0.15 when >= 6 events | sfx F1-F8 (123 refs; the_distilledai/WvyKrUzhe_M 7/12 cuts one pop) | M | - | yes (fewer sounds) |
| 21 | motion grammar | Hit result = the object's after-state: drop the generic `scburst` ring; physical hits get the after-state (hole, crack, tick), a <= 6-12 f kick and the impact cue of step 20 | `gfx/scene_lib.mjs:666-668, 1201` | spec: no burst without a physical-hit verb; impact cue within 0..+0.06 s of its burst | object-motion section 6, sfx F8 (ExtraHistory/rSAwLIw9P2Y@54.85) | S | yes | yes |
| 22 | composition | Paper texture and style bible: fiber texture (SVG feTurbulence, hp-std ~4), stitch/dashed frame token for paper looks; `style/bible.json` (palette, stroke widths, one accent) + style check on drawn pieces | `gfx/scene_lib.mjs:1343` PAPER_CSS, `gfx/paper_style.mjs`, `gfx/guru_rig.mjs:10-17` (hard-coded hex) | style check: palette dE, stroke widths in band, accent count = 1 per film | C6-N1/N2 (the_distilledai stitched frames 10/10), bake-off B1, repos #3 | M | - | yes |
| 23 | composition | Missing card types: clip-in-card (12.5 % of ref Short time), rebuilt page replica (8.7 %), numbered tile + segment bar, rolling counter with digit blur | `gfx/scene_lib.mjs` KINDS `:34` | `scene_variety` short item: >= 5 distinct non-face types per Short, one type <= 43 % of time | C4-V, C4-B, C4-N, C4-C | L | yes | yes (same frame per type) |

Groups (same steps): motion grammar 8, 9, 10, 14, 21 (+15); reveal 16, 17, 18; text-drawing interaction + composition 7, 11,
12, 13, 19, 22, 23; sound effects 20; speaker integration 5, 6, 15; process gates 1, 2, 3, 4.

Why this order: measure first (1-2), then fix the frame everything sits in (3-7: beat table, word clock, stage, speaker,
fill), then pacing and motion (8-15), then the type-dependent devices (16-18), then captions, sound and look (19-23). Steps 5-7
change the frame the later steps are drawn into, so doing them later would mean redoing the motion work. Step 2 is not done
here: this document has no `ledger-forms` line yet on purpose. `run_v4.sh:122` runs `design_ledger.py check`, and adding the
order-of-work section before the ledger sync would stop every render.

## 3. Clone test: "close to the references" as a number

One command on one of our renders. It compares the render with 3 named reference Shorts and with the pooled reference bands,
using the scripts of the studies. It outputs `clone_report.json` + a markdown table: metric, ours, the 3 anchors, band, verdict.

Anchor Shorts (all have whisper words, and all three have a measured locked SFX):

| anchor | file | why |
|---|---|---|
| A1 morensaraev/VjT3X9sLOI4 (40 s) | `ref-styles/2026-12-01/morensaraev/VjT3X9sLOI4.mp4`, words `components/_work_C3/words/` | talking head + card + tile with breakout, mascot on the tile edge, count inside a card (0 -> 44,375 silent), pen writes, bricks stack per word, ghost slots |
| A2 the_distilledai/WvyKrUzhe_M (103.8 s) | `ref-styles/2026-12-01/the_distilledai/WvyKrUzhe_M.mp4`, words `components/_work_C3/words/` | paper/drawn world like our guru paper look, morph (staircase -> curve @22.08), highlight on the word (@28.58, @29.92), signature pop on 7/12 cuts |
| A3 Richard Eve IVRhHcmFAcE (71.7 s) | `ref-styles/2026-12-05/IVRhHcmFAcE.mp4`, words `2026-12-05/study/_work_text-drawing/words/` | the chosen speaker form: breakout tile, fixed stage, hard cuts on sentence starts, full-face CTA at the end |

Spare for a myth-buster or list film: nicksaraev.daily1/0RcN_Ujbs90 (ghost row lit on the word, counters 3 -> 64 and 0 -> 31).

Input rules: our render at 1080x1920 (not the 360 preview), its `words.json` / `cw.json`, and its `gfx_specs.json` for the
spec-level rows. Run it as `systemd-run --user --scope -p MemoryMax=4G nice -n 19 python3 tools/clone_test.py <render> --refs A1,A2,A3`.

| group | metric | script (today's location) | band (pass) | D3 now | anchors A1 / A2 / A3 |
|---|---|---|---|---|---|
| A pacing | scene cuts / min | `style_measure.py` (repo) | 5.8-24.0; talking-head target 14-18 | 3.27 | baseline run |
| A pacing | longest major static hold | `style_measure.py` | <= 5 s | 7.4 s | baseline run |
| A pacing | face box height in split | `style_measure.py` | 333-560 px | 670 | baseline run |
| A pacing | layout switches / min | `style_measure.py` | 6.4-22.8 | 16.3 | baseline run |
| B motion | card entrance t90 (frames @30) | `components/_work_C5/bursts.py` + `fit.py` | p50 6-10 (ref 3/8/16.5) | unknown (tokens give 4) | baseline run |
| B motion | entrances with overshoot > 1.10 | `_work_C5/ent.py` | <= 5 % | unknown | baseline run |
| B motion | hard cuts / min, fades / min + length | `_work_C5/cuts.py`, `trn.py` | fades in family band (Saraev 4.8-6.1/min, max 9.5), 67-400 ms | 1 fade seen at 27 s (4 f) | baseline run |
| B motion | longest static run, top 42 % | `_work_C5/misc.py` | p90 <= 2.9 s (paper look <= 6.5) | unknown | baseline run |
| C objects | post-act motion share, 1.5 s after the act | `2026-12-05/study/_work_object-motion/roi.py` + prop boxes from DOM rects | <= 0.15 unless the verb is ongoing | 0.78 dice, 0.73 magnifier | A2 family 0.00-0.28 |
| C objects | act onset - trigger word | `roi.py` + words | >= 75 % in [-300, +100] ms | not bound | refs -422/-100/+63 |
| C objects | act length; anticipation; overshoot | `roi.py` / actsTrack sampling | p90 <= 18 f; min progress >= 0; max <= 1.05 | roll 27 f, wind-up -38 deg, OUT 1.15 | refs 2/6/18 f |
| C objects | held-frame share inside paper acts | `roi.py` | 0.35-0.55 | 0.22-0.39 (easing, not steps) | the_distilledai 0.42-0.50 |
| C objects | object-specific verbs | spec lint (`beat_lint.py`, step 3) | >= 75 % | 0 % | refs 79 % |
| D composition | zone coverage p50 | `2026-12-05/study/_work_text-drawing/comp.py` | >= 0.09, target 0.21 | 0.064 | 0.26 / 0.231 / 0.218 |
| D composition | largest object width p50 | `comp.py` | >= 0.48 W | 0.30 | 0.85 / 0.71 / 0.79 |
| D composition | elements p90 | `comp.py` | <= 9, target 6 | 7 | 7 / 4 / 7 |
| D composition | empty band p50 | `comp.py` | <= 0.29 | 0.13 | 0.15 / 0.15 / 0.09 |
| D composition | centroid x offset p50 | `comp.py` | <= 0.07 | 0.047 | 0.009 / 0.072 / 0.046 |
| E word sync | locked share (excess over chance) | `components/_work_C3/c3_events.py` + `c3_sync.py` | 20-40 % | unknown | baseline run |
| E word sync | locked visual lag p50 | `c3_sync.py` | -53..+10 ms | card lead -120 ms by spec | baseline run |
| E word sync | cut -> next word p50; cuts inside a word | `c3_sync.py` | 70-110 ms; <= 22 % | unknown | baseline run |
| F reveal | hidden time; reveal length; lit vs word | spec lint (step 17) + `_work_reveal/detect.py` for zoom/wipe | 0.6-2.5 s; 2-3 f; <= 0.15 s | no devices | A1 ghost slots |
| F reveal | Q -> A visual change | `_work_reveal/qa.py` + cut times | change in [answer - 0.1, +0.6] s | unknown | qa.json gaps 0.03/0.25/0.62 |
| F reveal | camera zoom-out length | `detect.py` | >= 0.9 s | 3 f (D3@4.0) | A2 family 11 f+ |
| G sound | locked SFX per 10 s | `2026-12-05/study/_work_sfx/sfx_classify.py` (+ `sfx_model.npz`) | <= 0.7 (default 0.1-0.3) | 0 (preview silent) | A1 channel 0.17, A2 channel 0.30, A3 0.28 |
| G sound | SFX onset after the frame | `sfx_classify.py` | -40..+100 ms | n/a | A1 +70/+120, A2 +60, A3 +40/+100 |
| G sound | SFX kind; same-sound share - chance | `sfx_classify.py` | pop/click/thud; >= 0.15 when >= 6 events | n/a | A2 0.54, A1 0.33 |
| H speaker | breakout (hair top above tile top) | `_work_speaker/scripts/track_re.py` / YuNet gate | 180-340 px in >= 90 % of samples | 0 (hair clipped) | A1 channel 310-335, A3 215/225/261 (A2 form: clipped, 0) |
| H speaker | tile geometry constancy | `track_re.py` | tile top +-2 px | one box (per-card override possible) | A3 std 0 |
| H speaker | full <-> split switch = hard cut, on a sentence start | `_work_speaker/scripts/switches.py` + `cutcheck.py` + words | >= 90 % hard; >= 80 % within 0.3 s of a sentence start | hard (enable on/off); timing unknown | A3 5/5 |
| H speaker | end on full face; full-face share; graphic/caption vs head overlap | EDL + render matte | last 2 s full face; 10-30 %; 0 px | 19 % full face; caption on the hair | A3 9.5 %, 0 overlaps |
| I captions | case, words per screen, caption vs face | new ASS lint (step 19) | as-said; 2-3 words; 0 px | CAPS; 2-3; overlap at the seam | as-said 11/11 |

Scoring. Each metric is **in** (inside the band), **near** (outside by at most 25 % of the band width) or **far**. A render is
"close to the references" when 0 metrics are far and >= 80 % are in, per group. Forms that do not apply are skipped: there is
no breakout row for a clipped-tile form like A2, and no reveal row for a news film. Calibration: before any of our numbers
count, each anchor must be in-band on >= 90 % of the rows that apply to it. A2 sits at 0.072 on centroid offset, just over the
0.07 band edge; such edge cases are listed, not silently widened. The report keeps every run (date, commit, render) so a step's
effect is the difference between two runs.

What is not in the clone test yet: per-act rows need prop boxes from the DOM (our side only), so on the anchors those rows use
the hand-logged acts of `object-motion.md` section 8. Reaction lag (text-drawing, 22 events) was hand-timed; `c3_sync.py` is
the automatic stand-in.

## 4. Unknowns

- **Our numbers come from a 360x640 preview with no assembled audio.** Motion (C5 T1-T23), word sync (C3) and SFX on a real
  assembled D3 were never measured. Step 1 starts with that baseline.
- **Coverage by eye is thin.** Motion strips: 3 videos per channel for 11 of 12 channels. SFX frame checks: 6 channels plus
  ours. Speaker geometry outside Richard Eve: 3 ruler frames per channel. Shares like "79 % object-specific" rest on 48 acts
  in 9 channels, and the window selection favoured visible motion. Acts per minute were not estimated.
- **Trigger words are a judgement.** The b73 key grab is +163 ms against "human." but +763 ms against the verb "took". b73VA1Eu0Cc,
  5KwN0XZkpgU, ExtraHistory 8195u7zcVfM / R4qejHAvpxI and several kurzgesagt windows have no whisper words (burned captions
  +-67 ms, or no lead at all).
- **Sub-3-frame detail.** 12-15 fps strips and pixel-projection progress cannot see overshoot under 3 frames or rotation
  overshoot. Anticipation was checked on 13 acts only.
- **Held blur reveal** was not found in these refs. It may exist outside the set. Trigger words for the 39Hc wipe, the fragC
  blind A/B, the gGkC "???" and the kurzgesagt / ExtraHistory zoom-outs are unknown (no transcripts). Video type labels are
  judgement. 103 of 125 blur candidates were not checked one by one.
- **Composition metric limits.** `comp.py` blobs are not semantic: a card and its contents count as one object, and full-bleed
  drawn scenes give a largest object near 1.0 W. The pixel hole tracker had 10/10 false holes on sampled refs, so it is not a
  gate. Which scene the "too big" remark meant is unknown; it was read as "big picture with no words on sparse paper".
- **SFX.** Production identity of the sounds (library, sample) is unknown; nothing was listened to. Record scratch is not
  modelled, and the shutter rule fired 0 times: both unknown, not proven absent. SFX quieter than about -10 dB re voice are under
  the detection limit. Per-event level under speech needs stems. Hits in arjay, morenicksaraev1, nicksaraev.daily1,
  nickautomates, Richard Eve and ExtraHistory are near chance (z 2.5-3.4). The share of reference cuts and card-ins that land
  on a word start was not measured per event. The current state of `music/scene_sfx.py` (untracked, another session) is not
  verified.
- **Speaker.** Whether the references matte the whole person or only the part above the edge is unknown (same pixels). Hair-matte
  flicker was not measured. Shadow parameters come from one RE frame. Gaze and pointing come from 21 windows; no head-pose run
  was done. Switch timing uses words for 21 videos (+-0.1 s ASR error).
- **Lead constants conflict between studies** (C3 -53..+10 ms for locked events vs object-motion p50 -100 ms for acts). This plan
  resolves it with per-class bands. Whether one global lead would look the same on screen is untested.
- **The audit's spring physics (mg-styles #1)** has no support in the measured acts (0/13 anticipation, overshoot <= 1.05). Step 9
  follows the measurements. If a later 30 fps crop shows sub-3-frame settles, the decision is reopened.
- **Effort sizes** are estimates. None of the steps has been tried.
