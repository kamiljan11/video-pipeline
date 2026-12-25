# Uploading a film to YouTube through the API

Code: `yt_publish.py` (upload), `yt_slots.py` (when a film may go out). Decision: [ADR-0059](adr/0059-youtube-api-per-channel.md).
It needs Python and ffprobe, which comes with ffmpeg (`install/ffmpeg.sh`, README › Quick start), and no Python packages. It costs nothing: the YouTube Data API has a free daily quota.

## What the program holds you to

- `upload` without `--send` is a **dry run**: no network, no secrets. It shows what would go out, every broken limit, the quota
  and a **confirmation code**.
- `--send --approve CODE` sends exactly what the dry run showed, once. Any change (file, title, description, tags, privacy, time,
  thumbnail, playlist) changes the code, and a film file that changes afterwards is not sent. The same film goes to a channel once, also
  under another title or time; a second time needs `--again`. The code says "this is the command I saw"; the decision to publish is still yours.
- A film is **private** unless you ask for something else.
- The token has to belong to the channel in the profile. Another channel = refused before the first byte.
- A Short needs its own cover (`--thumb`), or `--no-thumb REASON`.
- One film a day, a new one at the end of the queue, news beside it (below).

## Set it up once (about 20 minutes)

1. **Google Cloud.** With the Google account that owns the channel: a new project, YouTube Data API v3 switched on, the consent
   screen set to *External* and **published ("In production")**, then an OAuth client of the type **Desktop app**. Download its JSON.
   In "Testing" the sign-in expires after 7 days (`invalid_grant`).
2. **Your channel's profile.**
   ```bash
   cp style/youtube_channels.json style/youtube_channels.local.json   # yours, git ignores it
   ```
   Fill in `id`, `name`, `expected_handle` (without @), the language and the hours in `slots`.
3. **The client's JSON** goes into a folder only you can read, under the name from `client_secret_json_env`:
   ```bash
   mkdir -p -m 700 ~/.config/vp-youtube
   install -m 600 ~/Downloads/client_secret_XXXX.json ~/.config/vp-youtube/YT_MINE_CLIENT_SECRET_JSON
   rm ~/Downloads/client_secret_XXXX.json
   ```
4. **Consent.**
   ```bash
   python3 yt_publish.py auth --channel mine
   ```
   Open the link, choose the channel, allow. The program checks which channel the token belongs to, stores the token beside the
   client's JSON (mode 600) and prints the channel's id: put it in the profile as `expected_channel_id`.
   You allow two things: uploading, and `youtube.force-ssl`, which Google asks for playlists and which would also let a program edit
   or delete films. This one never does. To take the permission back: https://myaccount.google.com/permissions.

**The owner of the channel is somewhere else?** `auth --remote` prints a link to send them. They allow it, their browser ends on an
error page at `127.0.0.1:8771` (expected), they send you that whole address and you paste it. Keep the terminal open meanwhile.

**Other places for the secrets.** An environment variable of the same name wins over the folder. `VP_YT_SECRETS` moves the folder.
What was sent is written down in `~/.local/state/vp-youtube/sent.jsonl` (`VP_YT_SEEN`). For anything else the environment is the easy way. `VP_INFISICAL_DIR` (our own set-up) names a folder with an `infisical_bridge.py` when you keep secrets in an Infisical vault, `INFISICAL_PROJECT` its
project.

## Send a film

The text comes from `out/youtube/long.md` or `out/youtube/shorts/<id>.md`, the files the other checks read. Their headings are
Polish: `## Tytuły` (titles), `## Opis` (description), `## Tagi` (tags), and if you like `## Kategoria` (the number of the
category, 28 = Science & Technology), `## Język` (a code such as `en`), `## Przypięty komentarz` (pinned comment).

```bash
python3 yt_publish.py slots --channel mine        # what is scheduled, the next free times
python3 yt_publish.py upload --channel mine out/long.mp4 --md out/youtube/long.md --thumb out/thumbnails/long_A.jpg --publish-at 2027-01-14T16:00:00Z
# look at what it shows, then the same command with:  --send --approve CODE
```

- `--short` for a Short: the thumbnail waits until YouTube has processed the film, because a cover set earlier does not reach the
  Shorts shelf.
- `--synthetic` declares a generated voice or picture of a real person. A person decides that, not the program.
- **Pinned comment:** the API cannot pin. The program prints the text; paste it in YouTube Studio.
- The thumbnail or the playlist failed after the upload? The film is there. Finish with
  `yt_publish.py finish --channel mine --thumb ... --send -- VIDEO_ID`, for a Short with `--short`.
- The upload broke in the middle? Look in Studio whether the film exists, then repeat with `--again`. It starts from the beginning.

## The publishing rule (`slots`)

| in the profile | meaning |
|---|---|
| `zone` | the day and the hours are counted in this time zone, also when the clocks change |
| `hour` | the hour of the queue: one film a day, a new one on the day after the last one |
| `news_hour` | `--news`: this hour on the nearest free day, beside the film of the queue. News do not make the queue longer |
| `news_gap_h` | hours between news and any other film |

YouTube keeps no mark for news, so the program knows them by their hour. Another film cannot take that hour, and a film you set to
it by hand in Studio counts as news.

A taken day, or a day inside the queue, is refused and the answer names the right time. On purpose: `--same-day REASON`.
A film that already went out today has taken today. A later time than the rule gives is accepted with a `NOTE`.
The schedule is read from the channel at `--send`, so a dry run cannot check it; `slots` can. A film without `--publish-at` and a
profile without `slots` have no rule.

## Privacy

Films stay private unless you ask for something else, or until the time in `--publish-at`. Until 2026-11-02 YouTube kept every film
from an unverified API project private for good; that rule is gone
([revision history](https://developers.google.com/youtube/v3/revision_history), read on 2026-12-24), but older guides still repeat
it. After each upload the program compares what YouTube set with what you asked for and prints `WARN` and
ends with 3 when they differ.

## Limits (Google's documentation, read on 2026-11-29)

100 uploads a day, and 10,000 units a day for everything else: `thumbnails.set` 50, `playlistItems.insert` 50, `videos.list`,
`playlistItems.list` and `channels.list` 1 each. Thumbnail: jpeg or png, 50 MB at most.

## Checked and not checked

Checked with a stand-in for Google, no network: the dry run, the code, every limit, the wrong channel, resuming by the server's
count, repeated calls, two runs at once, the consent link, where the token is stored, the publishing rule.
**Not checked: this program has not sent a real film yet.** Make the first one short and private, and look at it in Studio.
