# Scars: faults we met and what catches them now

One line per fault: what happened, which check stops it from coming back, when. A fault enters the list together with its
check; the file named in the second column has to exist (`tests/test_scars.py`).

## News

| what happened | caught by | date |
|---|---|---|
| Some feeds carry years of old items, so old stories came back as news | `news/tests/test_daily.py` (only the last 7 days are ranked) | 2026-12-24 |
| A feed that broke off in the middle would have ended the whole run: Python does not count that as a network error | `news/tests/test_daily.py` (the feed is named as failed, the day goes on). Found by reading the code, before it happened | 2026-12-24 |
| The afternoon run replaced the morning's list instead of adding to it, so headlines that had left a feed were lost. Found in review | `news/tests/test_daily.py` (two runs on one day) | 2026-12-24 |
