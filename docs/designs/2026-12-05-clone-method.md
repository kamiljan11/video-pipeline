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
