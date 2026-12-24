# Daily headlines: `news/daily.py`

A list of what is being written about right now, for shorts from this week's news. Part of path 4 ([docs/PATHS.md](../docs/PATHS.md)),
independent of the monthly episode: neither reads the other's files.

It reads the open feeds of `daily_feeds.json`, joins headlines that tell the same story and puts the stories that most
outlets write about first. No AI model, no key, no account, no cost; it only reads.

```bash
python3 news/daily.py          # read the feeds and rank (a few seconds)
python3 news/daily.py --rank   # rank again from the saved days, no network
```

| what | where |
|---|---|
| ranked stories of the last 7 days, 60 at most | `$NEWS_DATA/collect/daily/latest.json` (`title`, `link`, `first`, `last`, `outlets`), when it was collected and which feeds `failed` |
| everything read on one day (a later run adds to it), with the feeds that failed in the last run | `$NEWS_DATA/collect/daily/YYYY-MM-DD.json` |

`NEWS_DATA` is `~/Dane/nowosci-ai` unless you set it.

## Make it yours

Copy `daily_feeds.json`, change it and point `NEWS_DAILY_CONFIG` at the copy: the feeds, `about` (what counts as your subject in
a general feed), `skip_words` (too common to join two headlines) and `min_feeds`.

## Why it works this way

- **Rank = number of outlets.** The one signal that needs no model and that anybody can check by hand. It favours loud
  stories: a good story that one outlet has stays low, so read the list, do not only take the top.
- **One story = three shared word stems** with its first headline. Headlines in two languages stay two stories.
- **A headline is not a fact.** Before a script says it, open the sources, two at least.
- **Too few feeds = nothing is saved** (exit 1). `latest.json` keeps the old list with its own date, so nobody takes half
  a day for a whole one.

## Twice a day by itself (systemd)

`~/.config/systemd/user/vp-news-daily.service`, with the path of your checkout:

```ini
[Unit]
Description=Daily headlines from open feeds (read only)
StartLimitIntervalSec=2h
StartLimitBurst=4

[Service]
Type=oneshot
ExecStart=/usr/bin/python3 %h/video-pipeline/news/daily.py
Nice=15
TimeoutStartSec=300
# right after a start or a wake-up the network may not be there yet
Restart=on-failure
RestartSec=10min
```

`~/.config/systemd/user/vp-news-daily.timer`:

```ini
[Unit]
Description=Daily headlines twice a day

[Timer]
OnCalendar=*-*-* 06:20
OnCalendar=*-*-* 15:20
Persistent=true
RandomizedDelaySec=120

[Install]
WantedBy=timers.target
```

On: `systemctl --user daemon-reload && systemctl --user enable --now vp-news-daily.timer`. Off: `disable --now`.
What went wrong: `journalctl --user -u vp-news-daily -n 20`.
Nobody reads a journal every day: give the unit an `OnFailure=` of your own, or look at `collected` in `latest.json`. If you
set `NEWS_DATA` or `NEWS_DAILY_CONFIG`, add them to the unit as `Environment=` lines.
