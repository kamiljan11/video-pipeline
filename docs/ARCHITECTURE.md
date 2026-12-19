# Architecture: the shorts loop

This file covers the camera paths. The monthly AI news (path 4) is a separate path in `news/` with its own gates
(ADR-0050); the map of all paths and what each never takes from another: `docs/PATHS.md`.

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
| `ingest_check.py` | whether a recording may enter the edit (doubled frames in motion, sound) and its content key | the recording, `~/.cache/vp-ingest/` (ADR-0048) |
| `flowmid.py` | how a dropped frame is redrawn (optical-flow midpoint of its neighbours) | two frames |
| `chunks.py` | how many stage-2 windows run at once (the unit's MemoryMax up the cgroup tree) | `/proc/self/cgroup`, `memory.max` (ADR-0046) |
| `publish_check.py` | when the publish step is proven done | `<out>/publish.json`, the LinkedIn queue |
| `crosspost.py` | which short needs which LinkedIn post (the YouTube/LinkedIn rule), checked per upload and by timer | `style/crosspost.json`, the LinkedIn queue, YouTube Data API (read only) |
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
