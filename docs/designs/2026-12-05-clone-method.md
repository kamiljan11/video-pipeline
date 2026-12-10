# Clone method v2: whole ref shorts through our pipeline, not single frames (2026-12-05)

Kamil 2026-12-05: "robić shortami, próbować rysować czyjeś rzeczy i sprawdzać jakość, a w miejsce mówiącego wstawiać nas ...
chyba że są jakieś szybsze i dokładniejsze metody?"; earlier: "czy ta liczba wystarczy, żeby mieć duże pokrycie klona? ... czy
technika da efekty wysokiej jakości przy każdym video na automacie bez ciągłego proszenia?".

## Where v1 stands (honest numbers)
- Compared so far: 9 frames, 1 signature frame of the top short of each of 9 creators (`2026-12-05-clone-test.md`).
  Library of refs: 120 shorts in 14 folders (`~/Dane/ref-styles/2026-12-01`). A short has ~15-30 distinct screens, so 9 frames
  cover ~1-2 % of the screens we hold. Not enough for "duże pokrycie".
- Measured on whole videos: 15 style metrics vs 90 refs (`style_diff.py`), word size on every second (`text_scale.py`).
  Our short moved 3/15 -> 1/15 metrics outside the ref bands, hero-word frames 5 % -> 34 % (refs ~50 %).
- Not measured: whether the method itself works. Kamil's corrections per day in NOTES_LOG: 24 on 2026-12-05 alone, so the
  gates catch size/overlap/timing, and quality of craft (card animation, real source screenshot, transitions) still reaches him.
  That count is the metric of the method: corrections per short must fall.

## v2: a ref short through our pipeline, end to end
1. Pick N ref shorts (top 3 by views per creator = 27, from 9 creators; Saraev's 3 channels as one creator).
2. Their transcript (whisper, words with times) = the plan input. Our automatic step decides sentence -> screen type -> pieces
   exactly as for our own recording (no hand edits). This tests the decisions, not only the drawing.
3. Render with the ref's own audio. Speaker: the ref's own face tile (`face_box` crop of the ref video), not us. Putting us in
   would need our face saying their words (lip-sync = a paid/AI video step, NOTES no-paid-ai-video-clips) and adds nothing to the
   graphic comparison; the face area only has to sit where theirs sits.
4. Side by side, synced per second: ref | ours, one sheet per short + a 2-up video.
5. Scoring per screen, automatic first: style_diff / text_scale / scene_check on ours; screen-type match (ref screen detected
   with ffmpeg scene cuts, classified by a vision critic into our screen types); a fresh-context critic answers "which side looks
   produced better, and why" per pair (blind order). Kamil sees only the 3 worst pairs.
6. Every lost pair -> one capability item (piece, motion, rule) -> built -> the same pair re-run. Coverage = share of ref screens
   where ours is judged equal or better. Goal before the next own short: >= 70 % on the 27.

## Why this is faster and more exact than drawing frames by hand
- One command per ref short instead of one hand-written scene per frame; 27 shorts x ~20 screens = ~540 test screens.
- It exercises the same automatic path our real shorts take, so a win here carries over without Kamil asking.
- Cost: CPU only (render ~5 min per short), critic runs on the subscription; no paid APIs.

## Notes kept
NOTES_LOG rows 102-105 (transitions, wire-or-drop, source screen, card craft); this file; DIRECTION i9.

## Scale: how many shorts give a big % "same or better" (Kamil 2026-12-05: "myśl o skali ... ile realnie musisz tej skali wprowadzić")
Two different questions, two numbers.

1. **Which screen types exist** (a type we never saw cannot be cloned). A type used in a share f of shorts is missed in k
   shorts with chance (1-f)^k:

   | shorts looked at | miss a 5 % type | miss a 10 % type |
   |---|---|---|
   | 9 (v1) | 63 % | 39 % |
   | 27 | 25 % | 6 % |
   | 60 | 4.6 % | 0.2 % |
   | 120 (all we hold) | 0.2 % | 0 % |

   -> catalogue ALL 120: scene cuts (ffmpeg) + one critic label per screen, no render. Cheap (frames only), ~2400 screens.
2. **How often ours is equal or better** (the coverage %). Error of the measured share at 80 %, 95 % confidence: 100 screens
   +/-7.8, 270 +/-4.8, 540 +/-3.4, 1200 +/-2.3 points. Screens of one short are alike, so 540 screens of 27 shorts count as
   ~270 -> +/-4.8.
   -> clone-render 27 shorts (top 3 x 9 creators, ~540 screens), fix lost pairs, re-run.
3. **Does it carry over** (not tuned to the 27): 33 more shorts kept aside (holdout, never used for fixes) rendered once at
   the end. Holdout coverage within 5 points of the 27 = the method generalises; lower = we fitted the 27, not the style.

Goal: catalogue 120/120, coverage >= 70 % on the 27 and on the holdout 33, then the own short. Cost: CPU renders ~60 x 5 min
= 5 h in the background (systemd-run), critic on the subscription; nothing paid.

**Stop rule and budget (review 2026-12-05 product-5):** budget = the 5 h of CPU above plus at most 2 sessions of critic work.
After the 27 are cloned and fixed once, the next own short is measured: Kamil's corrections per short must fall from ~28
(2026-12-05) to <= 10. If they do not fall by half, v2 stops and the method is changed (the decision goes into DIRECTION).

## Catalogue result (2026-12-05, 120 shorts, 3055 screens; `ref_catalog.py report ~/Dane/ref-catalog/2026-12-05`)

| type | % screens | % shorts | we draw it |
|---|---|---|---|
| split_graphic_face | 32.5 | 70.8 | yes (split_full tile) |
| graphic_full | 29.9 | 70.0 | yes (layout full) |
| face_full | 13.0 | 72.5 | yes |
| face_text | 4.3 | 22.5 | yes (text / say) |
| broll | 4.1 | 15.0 | no (free stock only, no paid AI clips) |
| real_screenshot | 3.9 | 26.7 | yes (panel) — rarely used by us |
| chart | 2.9 | 11.7 | yes (bars) |
| list_cards | 2.8 | 17.5 | yes (fan, steps, chip) |
| diagram_flow | 1.5 | 13.3 | yes (flow) |
| end_card / number_stat / title_card | 1.3 / 1.2 / 1.2 | 28.3 / 17.5 / 15.8 | yes |
| code_terminal / screen_recording / chat_ui / meme / other | 0.5 / 0.5 / 0.1 / 0.1 / 0.2 | 7.5 / 4.2 / 2.5 / 2.5 / 1.7 | yes / no / yes / no / – |

Coverage (screens of a type we can draw): ~95 % (gate >= 70 % met). Gaps by shorts reach: broll 15 %, screen_recording
4 %, meme 2.5 %. Under-used by us although we have it: real_screenshot (27 % of ref shorts; NOTES_LOG 104 source rule).
Caveat: labels from contact sheets by 6 sonnet passes; split vs graphic_full is a judgement call (agents said so), the
type list mixes layout and content (one label per screen). Next: clone 27 + holdout 33 per this method.
