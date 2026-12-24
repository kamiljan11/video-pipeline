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
