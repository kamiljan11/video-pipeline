# Phase B: our short vs the refs, rubric A-O (2026-12-05)

Subject: short "bramka" (`~/Dane/work_short3_2026-12-05/final.mp4`, the last short sent to Kamil, built before the phase A
gates). Refs: 90 measured ref shorts (`style_diff` bands), closest styles by metrics inside the band: marcinkrupinski 9/15,
the_distilledai 9/15, arjay_the_dev 8/15. Measured 2026-12-05 on the laptop:
`style_diff.py final.mp4` (rc 0, report mode), `film_check.py . short` (rc 1), `loudness_check.py final.mp4` (rc 0).

**Verdict: worse than the refs -> fix first (DIRECTION.md B).** 3 of 15 style metrics OUT, 15 short gates FAIL.
The fixes are pipeline work (gates exist since phase A: the next short cannot repeat these), not a rework of short 3.

| # | angle | ours (evidence) | refs | score |
|---|---|---|---|---|
| A | Structure | hook not on screen from frame 1 (`short.hook_lint`: empty hook_text); last sentence does not return to the hook (`short.callback`); first word in time | hook text from frame 1, callback payoff | worse |
| B | Layout grid | tile 61 % of time, face full 6 %, explanation 33 %; drawing height 0.74 H | p50 46 % / 21 % / 28 %; 0.68 H | equal (all inside band) |
| C | Pacing | format changes 5.55/min, hard cuts 5.55/min, longest hold 13.5 s (OUT), explanation shot median 8.75 s (OUT); panels still 5.5-15.8 s (`short.panel_moves`) | p50 16.0/min, 15.8/min, 4.8 s, 3.0 s | worse |
| D | Word sync | cards on the word, gfx_lead 0.0 s (`short.gfx_lead` wants -0.5..-0.1 s) | graphic up ~0.12 s before its word (R47) | worse |
| E | Captions | CAPS one level, accepted.py rules pass; `short.captions` FAIL | one line, keyword accent | partly worse |
| F | Visual kit | glow drawing look, flow bg (accepted) | paper / dark glass kits | equal (Kamil accepted the look, NOTES_LOG 111) |
| G | Card catalogue | 6 scenes, 1 clash, `short.capabilities` lists unused required types | 5+ screen types, <= 43 % one type (R38) | worse |
| H | Motion grammar | scenes stand still 3.0-4.6 s (`short.scene_beat`), pieces up < 3 s (`short.scene_hold`) | change every <= 2.5 s, pieces held to be read | worse |
| I | Characters | props with acts (strike, barrier) | rare in refs | n/a |
| J | Proof | no source screen for the fact claimed ("100 razy") | real screenshots + credit | worse (deferred K29, phase C form) |
| K | Audio | -14.6 LUFS, peak -2.3 dBTP (OK); bed under the voice (music_check) | -14 LUFS, rare SFX | equal |
| L | Face footage | first second split (78 % of refs), last second graphic (OUT: refs end on the face 86 %) | ends on the face | worse |
| M | Template vs skin | one gen.py per short; frame repeats, drawing new per beat (scene_unique) | same frame, new content | equal |
| N | Feasibility | all code-rendered; stills sheet not made (`short.stills`), no content review (`short.meaning`) | n/a | process gaps |
| O | Brand mapping | kamiljan.com teal/Syne mapped (style/themes) | n/a | equal |

## Point by point vs the 3 closest refs (style/REF-style-clone-rubric.md, orchestrator 2026-12-05)

Evidence: `style_diff.py final.mp4 --creator <name>` (per-creator band, rc 0), contact sheets 1 frame / 1.5 s (session
scratchpad phB: ours.jpg, ref_*.jpg), `docs/designs/2026-12-05-ref-motion-catalog.md`, `style/REF-shorts-arjay.md`.
Out of band per creator: marcinkrupinski 5/15, the_distilledai 6/15, arjay_the_dev 4/15.
Score: = equal, + ours better, - ours worse.

| # | angle | ours (short 3) | the_distilledai | marcinkrupinski | arjay_the_dev | vs D / M / A |
|---|---|---|---|---|---|---|
| A | Structure | hook not on screen (hook_text empty), no callback to the hook; first word 0.0 s; ends on "Obejrzyj pełny odcinek" board | big 2-line title from frame 1 ("6 YEARS OF 'DON'T PANIC'"), thesis payoff "a human at both ends" | question hook "na AI w Europie?" on the face, list of facts, payoff on the face | product hook ("Advent of System Design"), ends on the product title | - / - / - |
| B | Layout grid | split tile 61 %, full face 6 %, explanation 33 %; 3 near-empty frames (form over an empty band 3.3 s, one chip 2.2 s) | face full 28 % (ours OUT), split 33 %, paper board always filled | face full 41 % (ours OUT), overlays sit above the head | panel top, cut-out face bottom 100 % | - / - / = |
| C | Pacing | 5.55 format changes/min, explanation shot 8.75 s, longest hold 13.5 s | 9.08/min, longest 10.35 s (ours OUT), tile shot 4.6 s (ours 16.5 OUT) | 7.04/min, explanation 2.4 s (ours OUT) | 0/min format changes (ours OUT above), longest 5.7 s (ours OUT) | - / - / - |
| D | Word sync | cards on the word, gfx_lead 0.0 | stitched label grows word by word, key word box with the word | key word cyan moves along the pill; badges on the name | key word blue in the chip, panel changes every 0.5-1 s | - / - / - |
| E | Captions | CAPS, one line, one level, teal key word | stitched phrase labels, yellow highlight | black pill, cyan key word | white chip, blue key word | = / = / = |
| F | Visual kit | paper skin + flow bg, flat glow props (accepted by Kamil, NOTES_LOG 111) | paper cut-out world, pins and tape | dark blue studio, cut-out people, logos | white product UI | = / = / = |
| G | Card catalogue | 6 scenes, 5 types (code, prop, fan, flow, form+chat), 1 clash | charts, calendar, quote-paper, people icons (5+) | person badges, logos, globe counter, letter screenshot, tweet, stock (7+) | real app screens, calculator, quiz, calendar grid | - / - / = |
| H | Motion grammar | acts on props (barrier close, fan flip), flow fail; scenes stand 3-4.6 s | same chart grows a point per word (state change in one object) | blur-in badges, card expands to full screen | panel state changes every 0.5-1 s | - / - / - |
| I | Characters | none (mascot removed by Kamil 2026-12-05) | chicken mascot on wipes | none | none | n/a / = / = |
| J | Proof | none: "100 razy" has no source screen (imagined form case, named) | real charts with credits (BLS, METR, NOTUS) | real letter + tweet screenshots with highlight | his real product | - / - / - |
| K | Audio | -14.6 LUFS, -2.3 dBTP, one calm bed, sparse SFX | music bed, few SFX | bed + whoosh on overlays | voice-led | = / = / = |
| L | Face footage | tile at the bottom almost always, ends on the board (OUT) | full face for the hook and between charts | full face 41 %, ends on the face | cut-out face, ends on the title | - / - / = |
| M | Template vs skin | one frame family, drawing new per beat | one frame, new content per beat | same studio, new overlay per name | same panel, new screen | = / = / = |
| N | Feasibility | all code-rendered | drawn assets + real charts | real photos, stock | screen captures of own app | n/a |
| O | Brand mapping | kamiljan.com teal / Syne | n/a | n/a | n/a | n/a |

**Verdict: worse than all 3 on A, C, D, H, J (structure, pacing, word sync, motion inside a card, proof); worse than D and M
on B and L (too little full face, ends on a board, near-empty frames); equal on E, F, K, M.** Not equal yet, so the
fixes below come before phase C.

## Fix list before phase D (each is a gate that already fails; the fix is in the authoring step that feeds it)
1. **Hook + payoff (A):** gen.py writes `hook_text` (<= 8 words, on screen from frame 1) and the last sentence returns to it
   (callback) -> `short.hook_lint`, `short.callback`.
2. **Pacing (C, H):** a picture change every <= 2.5 s inside a scene (acts, lit rows, counters on words), explanation shots
   <= 6 s, a format change at least every 5 s -> `short.scene_beat`, `short.panel_moves`, `short.max_gap` (5 s), style_diff.
3. **Lead (D):** card times 0.1-0.5 s before the word (card_clock) -> `short.gfx_lead`.
4. **End on the face (L):** the last sentence on the face, no card over it -> `short.last_face`, style_diff end state.
5. **Variety (G):** >= 5 screen types per short -> `short.screen_types` (phase C forms widen the menu).
6. **Process (N):** stills sheet + content review in the loop before the render -> `short.stills`, `short.meaning`.

## Deferred items closed by this phase (readiness `defer_phase: B`, 2026-12-05)
| item | closure |
|---|---|
| K61, N55 (NOTES_LOG 55) | gate `short.standalone` (film_check, run by run_short.sh): a stranger reads only the words of the cut (content_review.py `__standalone__`: hook, thought, payoff, verdict + why; a changed cut is read again) and the first sentence does not lean back (`shorts.LEANS_BACK`). Short 3 would fail it: no read existed |
| R48 entrance easing | measured on our 7 short work dirs: only the tokens `drop` passed 1.05 (pop curve peaks 1.10). `motionProblems` now fails an entrance 90 % there after 16.5 frames or peaking > 1.05 outside stamps / bursts / toggle knobs; tokens `drop` rides `land` |
| R50 hard cuts | shorts already cut hard between cards (gen `no_fade_in/no_fade_out`); `style_diff --plan` fails a render below the refs' hard-cut band (p10 3.9/min) |
| R61 clone coverage | per short = every style_diff metric in the refs' band or waived with a reason (`style_ok`), run by run_short.sh; the 70 % / holdout numbers stay a catalogue study |
| K50 text depth | moved to C with the measure: paper-look text has no depth layer (text-shadow only on glow `.fsx`), a missing form (kinetic_word), not a threshold |
| N68 drawing effort | moved to C: the look is equal (angle F), the gap is variety and motion (G, H), closed by the phase C forms and their gates |

Readiness after phase B: done 104, deferred 16 (all phase C), open 0 of 142.

## Why no re-render of short 3 in phase B (measured 2026-12-05, fresh copy, moved to ~/Dane/_to_delete/2026-12-05/work_short3b_2026-12-05)
The unchanged short 3 run through the pre-render half of run_short.sh after the phase B gates: scene_check 3 CLASH (no hero
word, `stop` near empty 0-2.2 s, `formularz` near empty 0-3.4 s), film_check 17 FAIL (scene_beat, scene_visual, stills,
hook_lint, captions, reading, gfx_lead, music_new, callback, standalone, attention_reset, last_face, scene_hold,
panel_moves, meaning, capabilities, scenes). So every "worse" point of the table stops this short before the render:
the pipeline fix of phase B is that refusal. A re-authored short that passes is not made here because
(1) `short.stills` needs Kamil's look at the stills sheet (stills.py accept), a phase D step;
(2) G, H, J (card variety, motion inside a card, proof screens) need the phase C forms (K29 proof screen, R42 morph,
R45 withhold-and-reveal, R46 prop acts), so a short authored now would be authored again after C.
The proof of "equal or better" on a render is the first phase D short: run_short.sh + `style_diff --creator` for the 3
refs above, reported per angle.
