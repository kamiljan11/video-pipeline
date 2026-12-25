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

## Cuts

| what happened | caught by | date |
|---|---|---|
| A cut left one letter of a word although a pause was right beside it | `tests/test_edges_running_speech.py` | 2026-12-14 |
| A cut kept a word in two halves, so it was heard twice | `tests/test_edges_floor.py` | 2026-12-14 |

## Drawings and screens

| what happened | caught by | date |
|---|---|---|
| The film spoke of the author's own calculator and showed a drawing of one | `tests/test_own_screen.py` (words about an own tool need a recording of it) | 2026-12-14 |
| Clicks in a recorded screen came 0.2 to 0.75 s before their words: timed in one take, used in the next, and no two takes are equally fast | `tests/test_own_screen.py` (each take is corrected by the one before) | 2026-12-24 |
| A sentence about salaries got a chart with no source | `tests/test_data_research.py` (numbers with at least two sources, shown on screen) | 2026-12-14 |
| A drawing vanished the moment its last part arrived | `tests/test_scene_finished_hold.py` (a finished screen stays 2.5 s) | 2026-12-14 |
| One small drawing alone on a full screen, the rest empty | `gfx/test/scene_check_alone.test.mjs` | 2026-12-14 |
| Two layers of one change of screen came in at different moments | `tests/test_switches.py` | 2026-12-14 |
| The full-screen face stood still for whole minutes | `tests/test_zoom_breath.py` | 2026-12-14 |

## Judging and agreeing

| what happened | caught by | date |
|---|---|---|
| An agreement to publish stayed valid after the film or its cover was replaced. Found in review | `tests/test_desk.py` (checksums, compared again by `agreed`) | 2026-12-24 |
| A question withdrawn while the agreement was being saved came back as agreed. Found in review | `tests/test_desk.py` (one writer per set) | 2026-12-24 |
| In an old tab the button "take it back" gave the agreement. Found in review | `tests/test_desk.py` (the page says which of the two it means) | 2026-12-24 |
| A key pressed while the last one was being saved was lost without a word. Found in review | `tests/desk_ui.mjs` (two keys, a slow server) | 2026-12-24 |
