# Scars: faults we met and what catches them now

One line per fault: what happened, which check stops it from coming back, when. A fault enters the list together with its
check; the file named in the second column has to exist (`tests/test_scars.py`).

## News

| what happened | caught by | date |
|---|---|---|
| Some feeds carry years of old items, so old stories came back as news | `news/tests/test_daily.py` (only the last 7 days are ranked) | 2026-12-24 |
| A feed that broke off in the middle would have ended the whole run: Python does not count that as a network error | `news/tests/test_daily.py` (the feed is named as failed, the day goes on). Found by reading the code, before it happened | 2026-12-24 |
| The afternoon run replaced the morning's list instead of adding to it, so headlines that had left a feed were lost. Found in review | `news/tests/test_daily.py` (two runs on one day) | 2026-12-24 |

## Judging and agreeing

| what happened | caught by | date |
|---|---|---|
| An agreement to publish stayed valid after the film or its cover was replaced. Found in review | `tests/test_desk.py` (checksums, compared again by `agreed`) | 2026-12-24 |
| A question withdrawn while the agreement was being saved came back as agreed. Found in review | `tests/test_desk.py` (one writer per set) | 2026-12-24 |
| In an old tab the button "take it back" gave the agreement. Found in review | `tests/test_desk.py` (the page says which of the two it means) | 2026-12-24 |
| A key pressed while the last one was being saved was lost without a word. Found in review | `tests/desk_ui.mjs` (two keys, a slow server) | 2026-12-24 |
