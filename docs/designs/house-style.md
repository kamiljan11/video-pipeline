# House style for Shorts: fixed frame, content drawn per beat (DRAFT 2026-12-01)

Source: component reports C2, C4, C5, C6, C7 (measured on 8 reference channels, 80 Shorts; bands p10/p50/p90) and
5 channel profiles. Raw reports live outside git (~/Dane/ref-styles/2026-12-01/components/). Drawn channels + arjay_the_dev: section 8.
Plan and checks: docs/designs/2026-12-01-style-clone-plan.md.

## 1. The rule
The FRAME is fixed per brand and repeats in every Short. The CONTENT of every screen is new: it shows the literal
object of the sentence and is made for this film. Measured: 87 % of a Short's non-face screens have no layout twin in
another Short of the same channel (C4, p10-p90 62-96 %); in the drawn channel 0.3 % of frames repeat across films vs
16 % inside one film (C6). What repeats across films is the kit (card shell, end card, mascot, highlighter), never the picture.

Per film: film bible (world, props, metaphors for this topic) -> per beat a new object or a new STATE of the current
scene (C6: one scene ~40 states in a Distilled film), not a full new drawing every sentence.

## 1b. Common grammar of all 12 channels (Kamil 2026-12-01: "wspolna wyciagnac z tych wszystkich") and where our mock misses it
Source: grid of 36 mid-film frames (3 per channel) + C6 G1-G7 (measured). Rules held by >= 6 of 8 talking channels unless noted.
| # | common rule | evidence | our mock v2 |
|---|---|---|---|
| 1 | the picture is the REAL object of the sentence: UI window, app screenshot, tweet, source page, product card; drawings only in drawn channels | C6 G4 8/8; grid: Saraev/Eric/Nick/nivedan UI cards, Krupinski source cards, arjay tables + browser | drawn generic pieces, no screenshot of the named thing -> wire `webshot` into scenes |
| 2 | one white card floating on an off-white base, soft shadow, radius ~16-30 px, ~88 % wide, CENTRED over the seam | C6 G2 6/8, Saraev card x 64-1016 of 1080 | pieces flat on paper, left-aligned (arjay only), no shadow -> card shell with shadow, centred |
| 3 | accent only on fixed places: title plate, card border/handles, badge, mascot, one caption keyword | C6 G3 6/8 | accent on rules and numbers, OK; add card border / handles |
| 4 | background never empty-flat for long: faint grid (Nick 25.5 px), leaf shadow, paper fiber, glow | C6 G7 7/8 | flat paper -> faint grid or tone shift token |
| 5 | face always big, graphic above, caption sits on the seam, bold, 1-3 words, keyword in accent or serif italic. Colour follows the ground (re-measured 2026-12-01, 100 px grid on full frames): on paper/grid = DARK ink, no box (Nick, Eric); over the face = white box with thin border and dark text (arjay) or dark pill with white text (Marcin) | C1 split 41-52 %, C2 keyword 7/11, grid | mock caption OK, real ASS still one Montserrat style -> build |
| 6 | one signature element across films (mascot, handles, end card, hook tile) | C6 G5 7/8 | none -> own mascot decision (Kamil) |
| 7 | content changes every ~1.1 s inside the card (rows tick, values count, cursor clicks) | C1 p50 1.1 s, C5 | scene_beat gate exists; mock stills cannot show it |

## 2. Fixed frame (per brand skin)
| slot (values: the theme JSON is the source of truth) | kamiljan (style/themes/kamiljan.json) | dworak (style/themes/dworak.json) | reference basis |
|---|---|---|---|
| base | paper #FAFAF8 (light skin) / #06101A (dark skin) | paper #F3F7F9 / #102A43 | light base 80-91 % of graphic px in 6/8 channels (C6 G1) |
| one accent | teal #0A7D8C on paper, #22D3EE on dark | coral #A9492F on paper, #EF8F76 on dark | accent 2-7 % of px, only on fixed places (C6 G3) |
| accent places | title plate, card border, badge, mascot, one caption keyword | same | C6 G3 |
| card | flat white on base, soft shadow, radius ~30 px, border 6 px accent, width ~88 % | same | C6 #7-8 (Saraev, 1 frame) |
| fonts | Syne head, Inter body, Newsreader italic = keyword voice | Outfit head, Figtree body, serif italic keyword (font TBD) | serif-italic keyword in Saraev family (C2) |
| background | flat or faint texture; paper fiber only for the drawn look | same | C6 G7 |
| signature (ours) | own mascot (proposal: simple geometric figure in the accent, prop per topic; NOT the Claude crab), own face-tile shape, own highlighter + tick sound | same kit, other colors | C6 G5: 7/8 channels have one signature element |

## 3. Captions (C2)
| item | target | our code |
|---|---|---|
| words per screen | p50 2-3, max 5 | build_edl caps 3 words / 18 chars (OK, check 5-word cases) |
| case | as said, never CAPS (0/8 channels) | `caption_case: "as_said"` exists, default is "upper" (build_edl.py:583) -> house default as_said |
| step | word lands with speech, 0.2-0.4 s per word; upcoming words dim (~0.35 opacity) | `caption_ahead: "dim"` exists (build_edl.py:586) |
| keyword | 1 word in 40-60 % of screens, accent colour; serif italic variant | missing: one ASS style `Cap` Montserrat only (build_edl.py:552) |
| position | 45-56 % of H over a card, 66-70 % over full face, never on face, never bottom 15 % | check vs face_track box |
| hook | 2 lines, <= 5 words each, line 2 serif italic on accent bar/pill | missing in captions (build_edl.py has one caption style `Cap`, line 552) |
| contrast | >= 7:1 | add check |

## 4. Screen types = frame shells (C4, 19 types; content slot new every time)
Most used: face 17 %, ui_mock 15 %, clip_card 12.5 %, page_replica 8.7 %, quote_card 7.7 %, deck_grid 6.1 %, counter 4.1 %,
mascot_scene 4.0 %, compare_rows 3.7 %, chart 3.5 %, checklist 3.2 %, drawn_scene 2.9 %, diagram 2.8 %, terminal 2.6 %,
headline_chip, cta_follow, social_post, numbered_tile, timeline_map.
Trigger from speech: list of N -> deck_grid + numbered_tile; ordinal -> numbered_tile; number -> counter (price: compare_rows);
tool/repo/site named -> page_replica; quote/source -> quote_card or social_post; steps -> ui_mock/terminal; old vs new ->
compare_rows; verb -> mascot_scene; "show you" -> clip_card; A feeds B -> diagram; end -> cta_follow.
Targets: >= 6 types per Short (band 2.3/6/8), top type <= 43 % of screen time, type run median ~3 s, ~17 type changes / min.
Every card builds in steps (rows, ticks, counters).

## 5. Motion (C5, 946 measured entrances; frames at 30 fps)
| token | target | ours now (gfx/motion_tokens.mjs:9-12) |
|---|---|---|
| card entrance t90 | 8 frames (3-16.5), ease-out family >= 55 %, ease-in-out <= 20 % | F.base 12 + land reaches 90 % in ~4 frames -> add F.card 24 |
| overshoot | > 1.10 in <= 5 % of card entrances; scale-in starts ~0.46 | pop ~8 % overshoot -> stamps/stickers only |
| marks, caption words | snap 1-4 frames; exits instant (Distilled) | check |
| scene change | hard cut or 2-12 frame cross-fade, 5-9 / min; blur-dip 100-167 ms (Saraev) | no transition primitive -> build |
| camera | push-in 4-8 %, whip 19 frames; many channels no camera | 25 % punch, 0.9 s -> reduce |
| counter | 50 frames ease-out-quad, digit roll with blur | missing -> build |
| micro chain after a landing | links ~3 frames apart, chain ~10-12 frames | missing -> build |
| stagger | speech-locked 12-17 frames (follows words); fixed 2-5 frames | check vs C3 |
| static hold top 42 % | p50 1.1-2.2 s, p90 <= 2.9 s (drawn 4.6 / 6.5) | check |

## 6. Audio (C7, 80 Shorts)
Loudness -14.5 LUFS (target -14 .. -14.6), LRA <= 4 LU, true peak <= -1.5 dBTP (ours, safer than refs).
Bed 20-25 dB under voice, steady (moves 2.5-8 dB) -> our ducked bed moves more: flatten.
Pauses: longest <= 0.6 s, <= 3 per min >= 0.3 s. SFX: optional; when used, short pop (rise >= 21 dB in 20 ms, decay 0.1 s),
starts 0..+40 ms after the changing frame, on cuts/landings only. gfx has no event -> SFX list: add.

## 7. Drawing route (C6, assessment, to be TESTED on localhost before choosing)
1. flat geometric SVG pictograms written per beat inside tokens (cheapest; felt look = 3 filters: fiber, fuzzy edge, stitch)
2. line drawing with draw-on (`scdraw`, `rough_lib.mjs` wobble)
3. puppets: most expensive, contradicts per-film uniqueness -> no
No AI video clips (Kamil 2026-11-07).

## 2b. Layout + pacing (C1, 119 Shorts in 12 channels; measure with style_measure.py)
| metric | face + cards family (Shorts 1-2) | drawn world (Short 3) | ours now |
|---|---|---|---|
| time split full face / split / graphic | 18-27 / 41-52 / 27-37 % (Saraev band) | graphic 79-100 % | layout fixed per card, no switching over time |
| layout switches / min | 6.4 / 16.8 / 22.8 | 0 / 2.9 / 8.9 | none |
| scene cuts / min | 15-18 | 5-9 | check |
| major visual change interval p50 | 1.1 s (band 0.7-2.3) | 1.5-1.9 s | check |
| longest static hold (major) | <= 5 s | <= 5-10 s | no pacing check in scene_check.mjs |
| graphic height in split | 0.54 / 0.67 / 0.77 of H | n/a | check |
| face tile width | 866-1062 px | n/a | 820 px (narrower than all measured) |
| tile radius | ~20 px or 0 (3 channels measured by hand) | n/a | 40 |
| opening | already in the working layout (split on frame 0), first overlay move at 0.1 s | graphic | check hook |
| safe zones | overlay motion stays out of bottom 20 % and right 14 % (7/8) | same | check |

## 6b. Word sync (C3, 28 videos, 11 channels, whisper word times)
- Most visual events are free, not word-locked: locked share median 19 % (0-57 %); >= 60 % free in 10/11 channels.
  -> lock only the key moments (keyword caption, tick, counter start, quote highlight); the rest rides the beat.
- Locked events start 0-50 ms BEFORE the word (median lag -53..+10 ms, never later than +50 ms) -> lead token 0-1.5 frames.
- Cuts sit in pauses: next word starts 73-100 ms after the cut (6/10); 0-22 % of cuts inside a word vs 32-48 % by chance.
- Entrances build 6-20 frames; the word lands at the START of the build.
- Ours: piece times are hand-typed or evenly spread (gfx/scene_lib.mjs:278, gfx/maxim_lib.mjs:22-30), no link to the word list.

## 8. Speech visualised (arjay_the_dev) + drawn channels (top-up 2026-12-01, 40 Shorts)
Kamil: arjay "wizualizuje to co gada" -> the main model for the content slot.
| item | measured | for us |
|---|---|---|
| split | paper square 1080x1080 on top, face band 1080x840 below, hard seam y 1077 (7/7 split films); no rounded tile, no gutter | our vertical `sceneSafe` 960x930/1010 (gfx/scene_lib.mjs:23) is almost that square -> option: full-width face band, radius 0 |
| sentence -> picture | one new picture per clause, built one step per phrase: number said -> big serif number; noun -> its logo; process -> diagram node by node; "many" -> filling grid; quote -> highlighter sweep; previous step dims, current = ink | covered by scene kinds `table`, `code`, `big`, `flow`, `grid`, `bars`, `quiz`; missing: quote card + sweep, chart curve, gauge, struck-out "vs" pair |
| decoration | 0 stock / AI / decorative pictures in 459 sheet cells | every picture names the sentence (literalness check) |
| uniqueness | 96 % (p50) of a film's screens have no layout twin in the other 9 films; ~24 distinct compositions per film | drawn-only Short: 1-3 types but >= 20 distinct compositions |
| skin | paper + ink fixed, accent chosen per film (6 accents in 10 films); no intro/end template, no mascot | accent per film = option for kamiljan (theme JSON stays the source) |
| captions | lowercase phrase 2-4 words on top of the face band, swap in 1 frame | matches section 3 (as said) |
| audio | about -26 LUFS in 7/10 (source level) | keep our -14 gate |

Drawn channels (kurzgesagt, ExtraHistory, CasuallyExplained): camera pans/zooms 4.5-5.5 runs/min; a static graphic up to 9.9 s passes when the caption keeps moving
(CasuallyExplained); short pauses 7-8/min, never > 0.7 s; ExtraHistory no burned-in captions (3/10 checked). Caption bands widen: keyword accent in 7/11
captioned channels, whole-phrase swap allowed as a second mode, caption y 44-84 %, words per screen p90 6.
Code route, cheapest first: UI diagram on paper (arjay) -> flat geometric pictograms -> line drawing on white -> puppets (no).
Gaps: no ms word sync for these (C3), fonts guessed, CasuallyExplained "30 % unique" is an artefact of its fixed white frame.
Sources (outside git): PROFILE-arjay_the_dev.md, COMPONENT-C2/C4-C7 "Top-up" sections.

## 9. Measured gap, mock v4 vs references (2026-12-01, full 1080x1920 frames, 100 px grid)

Three screen types (C1 shares): speaker only 18-27 %, speaker at the bottom 41-52 %, screen only 27-37 %; 6.4 / 16.8 / 22.8
switches a minute (p10/p50/p90). Measured on EricWTech 4REGIFWaDMI 9 s, arjay_the_dev 8rTde5s0Eq0 15.5 s, nickautomates FHe5aDxOCCU 3 s.

| what | references | ours (v4) | fix |
|---|---|---|---|
| layouts in 9:16 | all 3, switching ~17/min | split + corner only; no "speaker only", no "screen only" layout; layout fixed per card | layouts `face` + `full` in render/assemble + a switch plan per beat, checked against the C1 bands |
| what the screen shows | ONE detail of the real thing, zoomed until its text is 40-70 px (Eric: one Star 3.5k button fills the card, blue focus ring) | the whole page shrunk, body text ~10 px, unreadable on a phone | `panel` gets `crop` (region of the screenshot) + `ring` on it; scene_check: text in a screenshot >= 28 px |
| graphic fill | top band filled from y ~120 to the caption; screen-only stacks 2 cards down to ~0.85 H | card floats mid band, empty strips above and below; screen-only ends at ~0.27 H | camera fit fills the band (zmax), screen-only safe area to 0.85 H |
| face tile | 47 % of H (Eric), head ~45 % of tile width, rounded top corners; arjay = cut-out person over the card | 35 % of H, head ~20 % of tile width (wide wall shot) | tighter crop by face_w (color_ref) + taller tile option |
| caption | dark on paper, boxed over face (rule 5 above) | white in v3 (wrong on paper); v4 mock follows rule 5, real ASS not yet | ASS styles per ground |
| depth | cursor, selection handles, cut-out over card, mascot | none yet | cursor/ring pieces exist; cut-out = later |

Fixed now: a wide screenshot in `panel` was cut on the left by object-fit cover ("tem e-Faktur"); now full width, top aligned.
