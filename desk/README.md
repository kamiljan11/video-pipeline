# The desk: one page to judge, plan and see what is next

A page on your own computer for the moments when a machine needs a person: which voice is better, is this film ready, what should
change. You answer with keys. Whoever asked, a script or an agent, reads the verdicts from a file, so nobody has to describe a
second of a film in a chat.

```bash
python3 desk/desk.py ask samples/ --question "Which voice?"              # a folder, files, or a set file; prints the address
python3 desk/desk.py ask a.wav b.wav --ab --question "Which is better?"
python3 desk/desk.py ask film.json --question "Publish?" --wait 120      # waits; exit 4 = no answer yet
python3 desk/desk.py results ID --json                                  # "changed" lists files that are no longer the ones judged
python3 desk/desk.py agreed ID && ./publish.sh                           # for a script: 0 only for the very film that was agreed to
```

It needs Python 3.12 and ffmpeg, nothing else. It listens on 127.0.0.1 only and refuses requests that come from other web pages.
Your recordings are read, never copied or changed. The page has no password: every program and
every account on this computer can open it, and could also press "Go" in your place. Use it on a computer of your own.

| setting | meaning |
|---|---|
| `DESK_LANG` | `en` (built in) or a file in `desk/lang/`, `pl` is there |
| `DESK_PORT` | 8794 |
| `DESK_STATE` | where sets and verdicts are kept, `~/.local/state/vp-desk` |

## Judging

- **Samples:** a mark from 1 to 5, what you hear (robot, wrong accent, stutter, cut-off end), a remark. A remark keeps the second at
  which you pressed the key. All samples play equally loud, because the louder one always seems better.
- **Pairs:** two files whose names differ only in a final `_A` / `_B` are compared; arrows choose.
- **A finished film:** give its sample a `publish` part (`when`, `title`, `description`, `cover`). You get the cover, the time and two
  buttons: *Go, publish* (G) and *Fix* (T). The desk publishes nothing. "Go" is an agreement to this file and this cover at this
  time, kept with their checksums. Another file, cover or time is a new question. It ends the older
  ones about the same file or the same title; a remark or `withdraw` ends the agreement. A script
  that publishes has to ask `desk.py agreed ID`, which compares the files again, and must not read the verdict files itself. `agreed` keeps
  saying yes after the film went out, so the script has to remember what it sent. It prints the
  `sha256` too: compare it with the file you really send.
- **A film that comes back:** `publish.fixed` lists what was asked for and what was done. Each line jumps to its second.

## The queue, the week, the plan

```bash
cp desk/films.example.json my-films.json                       # your films, their steps, your estimates
python3 desk/plan.py my-films.json --out /tmp/queue.json       # works out the week
python3 desk/desk.py queue /tmp/queue.json                     # shows it; without a file it prints the remarks written there
```

You keep a list of films in the order that matters to you. Each has steps on lanes: an editor, a graphics card, `you`. A lane does one
thing at a time, people sleep and graphics cards do not, and every estimate is multiplied by `buffer`. Move a film up and the week is
worked out again. The hours are estimates, and the page says so.

`calendar` in the same file is the publishing plan: rows with `when`, `place`, `kind`, `title`, `series`.

## Another language

Copy `desk/lang/pl.json`, keep the English on the left, translate the right side, start with `DESK_LANG=xx`. `locale` sets the dates.
A text without a translation stays English.

## Run it all the time (systemd)

`~/.config/systemd/user/vp-desk.service`, with the path of your checkout:

```ini
[Unit]
Description=Review desk on 127.0.0.1:8794

[Service]
ExecStart=/usr/bin/python3 %h/video-pipeline/desk/desk.py serve
Environment=DESK_LANG=en
Restart=on-failure
MemoryMax=300M

[Install]
WantedBy=default.target
```

First stop a page that `ask` started (`pkill -f "desk.py serve"`), then
`systemctl --user daemon-reload && systemctl --user enable --now vp-desk.service`. Without it, `ask` starts the page when it is needed;
stop that one with `pkill -f "desk.py serve"`. After an update of the
code restart the page; `ask` tells you when an old one still runs.

## How it differs from the preview hub

`review_player.py` shows the previews of shorts while they are made and feeds remarks into the learning inbox (ADR-0041). Why there are two: [ADR-0060](../docs/adr/0060-review-desk-agreement-to-a-file.md). The desk knows
nothing about how a film was made: it takes any file, asks one question and hands back the answer.
