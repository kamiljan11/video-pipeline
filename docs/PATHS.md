# Production paths: which rules a film follows

Read this before touching a film. Kamil 2026-12-11: "opisz ścieżki, żeby AI nie mieszało, co do czego używa".
A path is a kind of film with its own input, look and entry point. A rule, gate or default of one path is never applied to
another unless this table says the step is shared.

## Paths

| # | path | input | rules and look | entry | status |
|---|---|---|---|---|---|
| 1 | Podcast, two people, one camera + its shorts | one camera, two faces (`content_kind.py` -> `talk`, or plan `"podcast": true`) | `podcast.py` framing (virtual multicam, 9:16 stack), ADR-0031, ADR-0032; channel ArkadiuszDworak.pl, theme `dworak` | `run_v4.sh` / `run_short.sh` with a `talk` plan | in use |
| 2 | Kamil's shorts (9:16) | Kamil to camera (`solo`) | shorts loop `docs/DIRECTION.md`, `accepted.py` (Kamil's accepted look), `style/ZASADY-KAMILA-SHORTY.md`, ADR-0038 (shorts before the long); theme `kamiljan` | `run_short.sh <work>` | in use |
| 3 | Kamil's longs (16:9) | Kamil to camera (`solo`), script read from the teleprompter | `film_check.py` long items, ADR-0025 (long-lite), theme `kamiljan` | `run_v4.sh` | in use |
| 4 | Monthly AI news ("Nowości ze świata AI") | no camera: news collected from sources, cloned voice (VoxCPM, `~/Dane/avatar-test`), browser screen recordings and cards | `news/STYLE.md`, `news/AUTOMAT.md`, own gates B1-B3 and G1-G6, ADR-0050 | `news/new_episode.sh YYYY-MM`, then `pre_gates.sh` and `gates.sh` in the episode folder | in use since 2026-12 |
| 5 | Style clone (a short drawn in another creator's frame) | Kamil's recording + a reference film | ADR-0035 (proposed), `docs/designs/2026-12-05-clone-test.md` | shorts loop with the clone plan keys | proposed, tests only |
| 6 | Shorts by Kamil's AI clone (avatar) | cloned voice + avatar video | not built (`~/Dane/avatar-test`) | none | future |
| 7 | Films drawn from a script (9:16), with a 3D set or without | no recording: a script in beats, a generated or recorded voice, a set in Blender or pictures, a page with the texts | `film3d/README.md`, ADR-0061, own gates (voice heard against the script, captions read off the page, sound on its event, picture) | `film3d/make_film.py <film folder> --out <folder>` | public version with a runnable example since 2026-12; it is the method written again: the author's own films so far come from a private project |

## What a path never takes from another

| path | never use |
|---|---|
| 1 podcast | solo framing (`face_track.py` single speaker), Kamil's shorts look (`accepted.py`) on Arek's channel |
| 2, 3 Kamil | `podcast.py`, theme `dworak`, anything in `news/` |
| 4 news | `content_kind`, `build_edl`, `face_track`, `critic`, `film_check` long/short items, the teleprompter. Nothing in the repo root imports `news/`, and `news/` imports nothing from the root (test: `news/tests/test_isolation.py`). It runs two shared root tools as separate programs only: `whisper_bin.py` (speech to text) and `music/make_beds.py` (music bed) |
| 7 script | `build_edl`, `face_track`, `critic`, `film_check`, `accepted.py`, the plan keys of paths 1-3. `film3d/` imports one thing from the rest of the repo: the sound library (`music/sfx_lib.py`) |
| 5, 6 | not decided yet: add a row here before the first film |

## Shared outputs (same tool for every path that makes them)

| output | tool | paths |
|---|---|---|
| YouTube long description and chapters | `desc_check.py`, `style/platform_limits.json` `long_desc` | 1, 3 (4 writes its own in `news/description.py` with the same limits: <= 5000 bytes, chapters from 0:00) |
| Short description | `desc_check.py` `short_desc` | 1, 2 |
| Long thumbnails A/B/C | `gfx/thumbs.mjs`, `thumb_check.py` | 1, 3. Path 4 has ONE fixed series thumbnail (`news/thumb.mjs`, only the month changes; Kamil 2026-12-11) |
| Short covers | `gfx/thumbs.mjs` (cover per short), `frame_pick.py` | 1, 2 |
| LinkedIn post, Instagram carousel, blog article | `linkedin.py`, `ig_carousel.py`, `article_check.py` | 2, 3 (1 and 4: not yet decided) |
| Upload to YouTube | `yt_publish.py` with one profile per channel and `yt_slots.py` for the day and hour ([youtube-upload.md](youtube-upload.md)); YouTube Studio by hand works too | all |

## Palettes (themes) and channels

| theme | file | used for |
|---|---|---|
| `kamiljan` | `style/themes/kamiljan.json` (teal #22D3EE on #06101A) | Kamil's channel: paths 2, 3, 4 |
| `dworak` | `style/themes/dworak.json` (#102A43, accent #EF8F76) | ArkadiuszDworak.pl channel: path 1 |
| `cetus` | `style/themes/cetus.json` (colours only, ADR-0004) | Cetus Automation client cards |
| none | no `work/theme.json` | the defaults in `gfx/theme_lib.mjs` |

A film picks its theme with `<work>/theme.json` `{"theme": "<name>"}`. YouTube channels: `kamiljan` (@kamiljan11) and
`arek` (Dylematy).

## Outside this repo
- Teleprompter: the scripts Kamil reads for paths 2-3. The news path never writes to it.
- `~/Dane/avatar-test`: voice clone (path 4 voice) and the future avatar (path 6).
- `~/Dane/nowosci-ai`: data of path 4 (block registry, notes, history, collected candidates, episode folders).

## Machine paths of path 4 (the owner's laptop, not the repo)
`~/Dane/nowosci-ai` (data, `NEWS_DATA`), `~/Dane/avatar-test` (voice clone and its venv, `NEWS_AVATAR`), `~/Videos`
(finished episode `Nowosci-AI-YYYY-MM.mp4`), `~/.local/share/fonts` (fonts of the intro page copied into each episode),
`/usr/bin/google-chrome` (`NEWS_CHROME`), `~/.local/bin/gpu-job` (the GPU queue). The series thumbnail takes its font from
the repo (`fonts/Montserrat-VF.ttf`, OFL).
