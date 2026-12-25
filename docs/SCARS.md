# Scars: faults we met and what catches them now

One line per fault: what happened, which check stops it from coming back, when. A fault enters the list together with its
check; the file named in the second column has to exist (`tests/test_scars.py`).

## Publishing

| what happened | caught by | date |
|---|---|---|
| Three series of Shorts, 41 films, went out with a random frame instead of their cover | `tests/test_yt_publish.py` (a Short without a cover is refused; the picture is measured) | 2026-12-19 |
| Films were put on days that already had one | `tests/test_yt_slots.py`, `tests/test_yt_publish.py` (the live schedule is read before the first byte) | 2026-12-24 |

## News

| what happened | caught by | date |
|---|---|---|
| Some feeds carry years of old items, so old stories came back as news | `news/tests/test_daily.py` (only the last 7 days are ranked) | 2026-12-24 |
| A feed that broke off in the middle would have ended the whole run: Python does not count that as a network error | `news/tests/test_daily.py` (the feed is named as failed, the day goes on). Found by reading the code, before it happened | 2026-12-24 |
| The afternoon run replaced the morning's list instead of adding to it, so headlines that had left a feed were lost. Found in review | `news/tests/test_daily.py` (two runs on one day) | 2026-12-24 |

## Music and sound

| what happened | caught by | date |
|---|---|---|
| Sound effects were in the mix and nobody heard them | `tests/test_sfx_audible.py` (each minute needs sounds that are really heard) | 2026-12-14 |
| One swoosh for everything: paper, a stamp and a phone all sounded the same | `tests/test_sfx_audible.py` (a drawn thing sounds of what it is made of, one sound may not repeat) | 2026-12-14 |
| Music described as "soft pads, no rhythm" came out as a drone that swells and distracts | `tests/test_bed_scale.py`, `tests/test_music_brief.py` (a style card with a beat, only styles somebody heard and accepted) | 2026-12-13 |
| The music of a long was gone for minutes and loud in others, while its average looked fine | `tests/test_music_check.py` (one level under the voice, 30 s by 30 s) | 2026-12-14 |
| A 20 minute film carried 345 sound effects, and in no minute could two of them be heard | `tests/test_sfx_audible.py` (two heard sounds in every minute of a long) | 2026-12-14 |
| The music model wrote its own ending: 30 s of music and 6 s of silence under a 36 s film | `tests/test_ace_bed.py` (a bed is asked for longer than the film and cut to it) | 2026-12-18 |
| The fade at the end of a bed was judged as a swell and good music was refused | `tests/test_bed_scale.py` | 2026-12-18 |
| The music model was started beside other heavy work and took the machine's memory, twice in a row | `tests/test_ace_bed.py` (its peak is declared to the queue) | 2026-12-18 |
| The limits set for one voice and one microphone were constants of five programs, so nobody else could use them. Found in review | `tests/test_limits.py` (one file of limits, your own beside it) | 2026-12-24 |
| A film with a date was compared with nobody's music when no other film had one, and passed. Found in review | `tests/test_film_check.py` (then with the last film made) | 2026-12-24 |
| Music in shorts was too loud at the very level the rule allowed | `tests/test_accepted.py`, `tests/test_music_check.py` (24-31 dB under the voice) | 2026-12-24 |

## Cuts

| what happened | caught by | date |
|---|---|---|
| A cut left one letter of a word although a pause was right beside it | `tests/test_edges_running_speech.py` | 2026-12-14 |
| A cut kept a word in two halves, so it was heard twice | `tests/test_edges_floor.py` | 2026-12-14 |
| Made milder for clean words, the same check let a whole word said twice through. Found in review | `tests/test_edges_floor.py` (a word heard in both halves more often than the plan says it) | 2026-12-24 |
| A moved cut edge could eat the only copy of a sentence, and nothing looked at moved edges. Found while checking a cut | `tests/test_transcript_check.py` (what is skipped must be said again next to it) | 2026-12-14 |
| A second take said the same thing in other words, so the viewer heard both | `tests/test_transcript_check.py` (each cut sentence mapped to kept words) | 2026-12-15 |
| The end of a cut word ran over the second take: the shot started 1.9 s late and a sentence was gone | `tests/test_build_edl_prev_word.py` | 2026-12-16 |
| Every automatic repair added zooms that a still stretch could not use, so the film changed after each dry run and the full render was refused | `tests/test_critic_timing.py` | 2026-12-17 |

## Words and captions

| what happened | caught by | date |
|---|---|---|
| A third of the words of a film ended after 50 ms: pauses looked longer than they were and captions flashed | `tests/test_word_tools.py` (a word ends at the next one or at the silence) | 2026-12-15 |
| A brand's name stood in the captions in a dozen wrong ways | `tests/test_terms.py` (repaired in its place, a list of banned forms) | 2026-12-15 |
| Whisper went round in circles on a film of more than two hours and named 128 words as lost that were there | `tests/test_words_windows.py` (heard minute by minute, settled by the sound) | 2026-12-17 |
| On a busy machine whisper took 37 minutes for 57 seconds of sound | `tests/test_whisper_bin.py` (fewer threads when the cores are taken) | 2026-12-23 |
| The build and the word check each repaired a misheard name in an order of its own, so no repair could satisfy both. Found in review | `tests/test_word_tools.py`, `tests/test_terms.py` (one function for both) | 2026-12-24 |
| Whole shots of a film had no captions | `tests/test_accepted.py` (every spoken word is in a caption or on a card at that moment) | 2026-12-23 |
| The check for missing captions looked for the word as it was misheard, not as the captions repair it. Found in a trial on a real short | `tests/test_accepted.py` (one function for the build and every check) | 2026-12-24 |
| A caption went out for 7 frames where a card left, and came back | `tests/test_captions_continuity.py` | 2026-12-24 |

## Recording

| what happened | caught by | date |
|---|---|---|
| Pops in the microphone went into the film | `tests/test_mic_repair.py`, `tests/test_voice_clean.py` | 2026-12-16 |
| The microphone check ran for long films and never for shorts. Found in review | `tests/test_run_short_gates.py` | 2026-12-24 |
| The repair of doubled frames repaired the frame beside each of them: 11,058 became 2,627 instead of 0 | `tests/test_ingest_check.py` (both decode the recording the same way) | 2026-12-16 |

## Picture and face

| what happened | caught by | date |
|---|---|---|
| A card came one frame before the face under it and left one frame before it: a card with nobody, or two heads | `tests/test_assemble_frame_grid.py`, `tests/test_short_shots.py` (one set of frames for all three; no shot of 10 frames or fewer) | 2026-12-24 |
| The plan said the chin was fine, the film said it was not: two ways of measuring one head gave 53 and 85 px | `tests/test_tile_head.py` (one measurement for both sides, on the worst third of a second) | 2026-12-19 |
| A correct face was set in the plan and the film went on with the old crop from its cache | `tests/test_crop_face.py` (the cached piece is named by the face it was cut on) | 2026-12-19 |
| An insert was baked into the recording, and the outline of one person lay over the next for two frames | `tests/test_breakout.py` (the matte starts again at a cut inside the source) | 2026-12-24 |
| An end card of 2 seconds was cut to 0.04 | `tests/test_snap_to_cuts.py` (lengths in whole frames, as the film has them) | 2026-12-16 |
| The subscribe card showed a frame of the film instead of the channel | `tests/test_film_check_round2.py`, `tests/test_channel_avatar.py` | 2026-12-16 |

## The run itself

| what happened | caught by | date |
|---|---|---|
| A run script was edited an hour into a render, and bash read the new text in the middle of the old | `tests/test_precheck_short.py` (a run reads a copy of its own) | 2026-12-14 |
| Eight shorts failed a check only after their music and cards had been made | `tests/test_precheck_short.py` (every check that needs no graphics card runs before it) | 2026-12-19 |
| A copy of the precheck with one check taken out said OK | `tests/test_precheck_short.py` (only the checks as they stand in the commit say it) | 2026-12-19 |
| Two person mattes at once on 32 cores: a load of 95, and everything stood still | `tests/test_heavy_slot.py` (one at a time) | 2026-12-19 |
| A run that failed left its music behind, which held the graphics card while the other films waited | `tests/test_run_short_gates.py` (the music goes with the run) | 2026-12-18 |
| The same cut was refused as changed after the preview, because the music had been written into it | `tests/test_review_gate.py` | 2026-12-18 |
| A stranger was asked again until the answer was "ok" | `tests/test_film_check_round2.py` (the first read of a cut counts) | 2026-12-19 |
| A long went out with automatic captions only and four links in a line | `tests/test_publish_check.py`, `tests/test_desc_check.py` (read back from YouTube) | 2026-12-18 |

## Private data

| what happened | caught by | date |
|---|---|---|
| Captures of an app were blurred by hand and nothing read them. Found before the film went out | `tests/test_privacy.py` (every capture is read before the render) | 2026-12-14 |
| One frame a second was read from a recording, so an address shown for a third of a second passed. Found in review | `tests/test_privacy.py` (a frame each 0.25 s and at every change) | 2026-12-14 |
| Three kinds of picture were read; a screenshot in a browser window, a logo and b-roll went past the check, and it said OK. Found in review | `tests/test_privacy.py` (one list of the keys that carry a picture, held against the code) | 2026-12-24 |
| A blurred screenshot saved under its old name never reached the film: the card kept the readable one, the check read the new file and said OK. Found in review | `gfx/test/cache.test.mjs` (the bytes of every picture are in the key of its card) | 2026-12-24 |
| The check knew one of the many ways to write a picture in html, and found 0 words in a screenshot saved as svg. Found in review | `tests/test_privacy.py` (a real parser with Chrome as the referee; an svg is an icon or a prop, a capture is a PNG) | 2026-12-24 |
| A list of first names without a name in it switched the check for names off. Found in review | `tests/test_privacy.py` | 2026-12-24 |
| A phone number glued to its label or written in brackets was not seen, and one whose 1 was read as a bracket. Found in review | `tests/test_privacy.py` (43 ways people write numbers, 29 lines that hold none) | 2026-12-24 |

## Drawings and screens

| what happened | caught by | date |
|---|---|---|
| The film spoke of the author's own calculator and showed a drawing of one | `tests/test_own_screen.py` (words about an own tool need a recording of it) | 2026-12-14 |
| Clicks in a recorded screen came 0.2 to 0.75 s before their words: timed in one take, used in the next, and no two takes are equally fast | `tests/test_own_screen.py` (each take is corrected by the one before) | 2026-12-24 |
| A sentence about salaries got a chart with no source | `tests/test_data_research.py` (numbers with at least two sources, shown on screen) | 2026-12-14 |
| Words lay under the drawing's own bar, and the measures of boxes saw nothing | `gfx/test/scene_check_cover.test.mjs` (what the browser paints over each line of words) | 2026-12-07 |
| A thing was on screen 5 seconds before anybody spoke of it | `tests/test_scene_map.py` (a card at its first mention, a piece and a value on their own words) | 2026-12-07 |
| The marker swept over words nobody was saying | `tests/test_scene_map.py` (a marker within 1 s of its words) | 2026-12-07 |
| A sign hung in the air over the pile it named, and stayed there after the pile fell | `gfx/test/scene_check_support.test.mjs` (a thing at rest stands on something, a label leaves with its thing) | 2026-12-14 |
| A title that grew on its word came down over the line under it | `gfx/test/scene_check_verb.test.mjs` (measured at its grown size) | 2026-12-18 |
| The drawings of a short stood in the left half and the rest was bare. The check measured boxes, not what is painted | `gfx/test/compose.test.mjs` (the area is one composition) | 2026-12-24 |
| The camera went to a drawing, back, to the same drawing again, and hid the row being said | `tests/test_card_camera.py` (only to the piece said, onto each once, back once at the end) | 2026-12-24 |
| A card between a late drawing and a page that cannot move was given -1.93 s on screen. Found in review | `tests/test_scene_fit.py` (random films: it waits only as long as every card up to the next fixed screen can still be read) | 2026-12-25 |
| A screenshot nobody could read, because the reading program was missing, passed as one without numbers. Found in review | `gfx/test/scene_check.test.mjs` | 2026-12-25 |
| A label was measured half its width to the right, so the camera backed away for a drawing that fitted | `gfx/test/scene_check_camera.test.mjs` | 2026-12-24 |
| "0 zł" was read as the letters "o zł": the figures of that font are old-style | `gfx/test/digit_font.test.mjs` | 2026-12-24 |
| A drawing vanished the moment its last part arrived | `tests/test_scene_finished_hold.py`, `tests/test_scene_fit.py` (a finished screen stays 2.5 s, the next card waits) | 2026-12-14 |
| One small drawing alone on a full screen, the rest empty | `gfx/test/scene_check_alone.test.mjs` | 2026-12-14 |
| Two layers of one change of screen came in at different moments | `tests/test_switches.py` | 2026-12-14 |
| The full-screen face stood still for whole minutes | `tests/test_zoom_breath.py` | 2026-12-14 |

## Films drawn from a script

| what happened | caught by | date |
|---|---|---|
| Effects were placed by the clock of the voice, not of the picture: a click came long after the button had moved | `film3d/sounds.py`, `tests/test_film3d.py` (every sound is measured in the finished mix, at most 40 ms from its event) | 2026-12-24 |
| A film opened on one frame of its second scene. Players show that frame before the film starts | `film3d/picture_gates.py` first_frame, `tests/test_film3d.py` | 2026-12-24 |
| The 3D picture stood still for seconds while the voice went on | `film3d/picture_gates.py` standing, `tests/test_film3d.py` | 2026-12-23 |
| A headline lay over a lit sign of the 3D set, another one stood white on white | `film3d/picture_gates.py` text_clear, `tests/test_film3d.py` | 2026-12-24 |
| Shots in the middle of a film had no captions | `film3d/captions.py`, `tests/test_film3d.py` (every spoken word must be readable on the page while it is said) | 2026-12-23 |
| A finished file had its index at the end, so the player started late | `film3d/picture_gates.py` playable, `tests/test_film3d.py` | 2026-12-24 |

## Judging and agreeing

| what happened | caught by | date |
|---|---|---|
| An agreement to publish stayed valid after the film or its cover was replaced. Found in review | `tests/test_desk.py` (checksums, compared again by `agreed`) | 2026-12-24 |
| A question withdrawn while the agreement was being saved came back as agreed. Found in review | `tests/test_desk.py` (one writer per set) | 2026-12-24 |
| In an old tab the button "take it back" gave the agreement. Found in review | `tests/test_desk.py` (the page says which of the two it means) | 2026-12-24 |
| A key pressed while the last one was being saved was lost without a word. Found in review | `tests/desk_ui.mjs` (two keys, a slow server) | 2026-12-24 |
