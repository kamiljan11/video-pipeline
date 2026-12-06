# Architecture: the shorts loop

One recording -> shorts first (ADR-0038), each short one work dir (`~/Dane/work_short*_<date>/`) with its own `gen.py`.
Everything a short goes through runs from `run_short.sh <work dir> [dry]`; a step that fails stops the short by name.

```mermaid
flowchart LR
  R[readiness.py --check] --> G[gen.py: plan.json, gfx_specs.json, scene_map.json]
  G --> SC[gfx/scene_check.mjs] --> SM[scene_map.py] --> E[build_edl.py: edl.json, captions]
  E --> A[accepted.py: Kamil's accepted look, NOTES_LOG rules]
  A --> F[film_check.py . short: style/checklist.json short.*]
  F --> B[music/make_beds.py] --> X[gfx/render.mjs: cards] --> AS[assemble.py: the render]
  AS --> M[music_check / loudness_check / head_check / retake_check / style_diff --plan]
```

| Part | Owns (the one decision it hides) | Data it reads |
|---|---|---|
| `readiness.py` | which Kamil remark / creator lesson has a working gate | `style/readiness_kamil.json`, `style/readiness_refs.json`, `style/NOTES_LOG.md` |
| `gfx/scene_check.mjs` | what a card may look like (clashes, reading time, acts) | `gfx_specs.json` |
| `build_edl.py` | the cut and the captions | `plan.json`, words file, `style/terms.json` |
| `accepted.py` | Kamil's accepted look, one rule per NOTES_LOG row | `style/brand.json`, `style/forbidden_names.json` |
| `film_check.py` | the measured film rules (pacing, hook, variety, music) | `style/checklist.json` (thresholds are data), `style/hook_lint.json` |
| `assemble.py` | turning the EDL into one mp4 (imports `framing`, `color_ref`, starts `breakout.py`) | `edl.json` |
| `review_player.py hub` | the one preview page (port 8790, unit `vp-review-hub`) and the "Wyślij notatki: popraw" inbox (ADR-0041) | `~/.local/state/vp-review/hub.json`, `style/kamil_inbox.jsonl` (local, gitignored) |
| render checks | the render itself: bed under the voice, -14 LUFS, head in frame, no retake, pacing vs 90 ref shorts | the mp4, `assemble.audio.args.json`, `style/` bands |

Where to change what:
- A threshold -> `style/checklist.json` (or the JSON the check names), never the code; readiness `expect` pins thresholds
  that a Kamil remark or a ref lesson sets, so loosening one turns its item open.
- A new Kamil remark -> NOTES_LOG row -> gate + test -> item in `style/readiness_kamil.json` (docs/RUNBOOK.md, ADR-0040).
  A note sent from the preview page arrives in `style/kamil_inbox.jsonl`; the item names it in `"inbox"` (ADR-0041).
- Undo: every gate is a local commit; `git revert <sha>` takes it back, `python3 readiness.py --check` shows which items
  open again.

## Posts and carousels (LinkedIn + YouTube "Posts", ADR-0042, ADR-0043, ADR-0044)

A format per platform: `linkedin.json` for LinkedIn, `youtube.json` (short text, 1-2 picked pictures) for YouTube, each held
against its own refs with proof of reach; the pictures come from data (`grafika.json` / `carousel.json` + own `.svg`).

| Part | Owns (the one decision it hides) | Data it reads |
|---|---|---|
| `gfx/post_gfx.mjs`, `gfx/carousel_gfx.mjs` | the 4:5 page and, with `--square`, its square (`gfx/square_lib.mjs`: kept only when the drawing is not smaller than padded) | `grafika.json`, `carousel.json`, `*.svg` |
| `carousel_ref.py` | how ours compares with refs that have proof of reach (bands need 5 refs and 4 authors) | `style/carousel_bands.json` |
| `cold_read.py` | that a reader without the film understands every slide, graphic and line 1 | `cold_read.json` (sha-bound) |
| `yt_post.py` | the YouTube post: its own words and pictures (or the LinkedIn ones), the film link in the text, square pictures, its gate | `youtube.json`, `linkedin.json`, `style/platform_limits.json`, `style/yt_post_bands.json` |
| `yt_ref.py` | YouTube post refs: public Posts tabs -> proof of reach (likes vs the channel's median) -> bands, closest ref | `~/Dane/ref-yt-posts/<date>`, `style/yt_post_bands.json` |
| `linkedin.py` | publishing on LinkedIn (approval code, queue; refuses `{{LONG_URL}}`; PDF of the drawn slides) | `linkedin.json`, `style/linkedin.json` |
