# Architecture: the shorts loop

This file covers the camera paths. The monthly AI news (path 4) is a separate path in `news/` with its own gates
(ADR-0050); the map of all paths and what each never takes from another: `docs/PATHS.md`.

One recording -> shorts first (ADR-0038), each short one work dir (`~/Dane/work_short*_<date>/`) with its own `gen.py`.
Everything a short goes through runs from `run_short.sh <work dir> [dry]`; a step that fails stops the short by name.

```mermaid
flowchart LR
  R[readiness.py --check] --> G[gen.py: plan.json, gfx_specs.json, scene_map.json]
  G --> RC[ingest_check.py, mic_repair.py --gate: the recording] --> SC[gfx/scene_check.mjs, gfx/compose_check.mjs] --> SM[scene_map.py]
  SM --> E[build_edl.py: edl.json, captions] --> CC[card_camera.py, edges.py, captions_continuity.py]
  CC --> PR[privacy.py: every picture and clip] --> A[accepted.py: Kamil's accepted look, NOTES_LOG rules]
  A --> F[film_check.py . short: style/checklist.json short.*]
  F --> B[music/make_beds.py] --> X[gfx/render.mjs: cards] --> AS[assemble.py: the render]
  AS --> M[music_check / loudness_check / head_check / short_shots / retake_check / style_diff --plan]
  PC[precheck_short.sh: all of it up to the music, plus head, effects and pace] -.-> R
```

| Part | Owns (the one decision it hides) | Data it reads |
|---|---|---|
| `readiness.py` | which Kamil remark / creator lesson has a working gate | `style/readiness_kamil.json`, `style/readiness_refs.json`, `style/NOTES_LOG.md` |
| `gfx/scene_check.mjs` | what a card may look like (clashes, reading time, acts) | `gfx_specs.json` |
| `build_edl.py` | the cut and the captions | `plan.json`, words file, `style/terms.json` |
| `accepted.py` | Kamil's accepted look, one rule per NOTES_LOG row | `style/brand.json`, `style/forbidden_names.json` |
| `film_check.py` | the measured film rules (pacing, hook, variety, music) | `style/checklist.json` (thresholds are data), `style/hook_lint.json` |
| `ingest_check.py` | whether a recording may enter the edit (doubled frames in motion, sound) and its content key | the recording, `~/.cache/vp-ingest/` (ADR-0048) |
| `mic_repair.py` | what a pop in the microphone is and how it is lowered; whether a recording needs it (`--gate`) | the recording, `style/limits.json` |
| `transcript_check.py`, `edges.py` | which cut is proven by the sound, and what an exception must carry ([ADR-0055](adr/0055-exceptions-need-proof.md)) | `plan.json`, the recording |
| `words_windows.py` | how a film of hours is compared with its cut, minute by minute (run by hand) | `rough.mkv`, the film |
| `terms.py` | what the captions write for a word whisper misheard; one function for the build and the check | `style/terms.json`, plan `word_fix` |
| `captions_continuity.py` | when a caption blinks | `edl.json` |
| `privacy.py` | when a picture stops the film, what a plan may leave out, and what the report says ([PRIVACY.md](PRIVACY.md)) | plan `privacy_*` |
| `privacy_shown.py`, `privacy_markup.py` | which keys put a picture or a clip on the screen, and how its address is found | `gfx_specs.json`, `edl.json` |
| `privacy_read.py` | how a picture, a drawing (`gfx/draw_svg.mjs`) and a clip are read | tesseract, ffmpeg, Chrome |
| `privacy_patterns.py`, `privacy_names.py` | what in the text is a client's data | `style/privacy.json`, `style/first_names_pl.txt`, `privacy_names.txt` of the film |
| `gfx/local_files.mjs` | which files on this disk belong to a card, so that a replaced picture draws it again | `gfx_specs.json` |
| `audio_mix.py` | the film's sound graph: voice, music and effects in one mix | `edl.json`, `style/limits.json` |
| `music/brief.py`, `music/bed_quality.py` | whether the music fits the film, and whether it is produced well ([ADR-0054](adr/0054-music-bed-quality-against-reference-stems.md)) | `music/style_cards.json`, `music/bed_refs.json` |
| `music_check.py`, `sfx_audible.py` | whether music and effects can be heard and stay under the voice | the mix, `style/limits.json` |
| `gfx/compose_lib.mjs`, `gfx/compose_check.mjs` | how a short's card fills the area over the head, and the layout that does it | `gfx_specs.json`, `style/limits.json` |
| `card_camera.py` | where the camera of a card may go: to the piece being said, once, and back at the end | the camera Chrome plays (`scene_check.mjs --cam`), `style/camera_words.json` |
| `scene_map.py`, `scene_fit.py` | whether each piece comes on its words, and how long a finished screen stays | `scene_map.json`, the words file, `edl.json` |
| `freeze.sh` | what a run reads while somebody edits the checkout: a copy in `render/`, named by commit and content | the run script |
| `precheck_short.sh` | which checks need no graphics card, and which failures end the precheck at once | the short's folder |
| `head_measure.py` | where the head is in a picture: one measurement for the recording and for the film | `style/limits.json` "speaker" |
| `tile_head.py` | how a face tile is framed before the render | the recording, `edl.json` |
| `framing.py` | the crops, and which frames belong to a card | `edl.json` |
| `cpu_budget.py` | how many threads a heavy job gets, and that there is one at a time | the processor |
| `review_player.py`, `review_gate.py` | what a person said about a preview, and which cut a yes belongs to ([ADR-0041](adr/0041-review-hub-and-learning-inbox.md)) | `review_notes_<film>.json` |
| `news_frame.py`, `gfx/news_frame.mjs` | the bar of a news short: which source runs when, and how it looks | plan `news_frame` |
| `media_probe.py` | how a question to ffprobe is written (length, size, frame rate of a file) | the file |
| `limits.py` | the limits that belong to a speaker, a microphone and a taste; the only reader of them (`gfx/limits.mjs` asks it) | `style/limits.json`, your own file in `VP_LIMITS` |
| `flowmid.py` | how a dropped frame is redrawn (optical-flow midpoint of its neighbours) | two frames |
| `chunks.py` | how many stage-2 windows run at once (the unit's MemoryMax up the cgroup tree) | `/proc/self/cgroup`, `memory.max` (ADR-0046) |
| `publish_check.py` | when the publish step is proven done | `<out>/publish.json`, the LinkedIn queue |
| `crosspost.py` | which short needs which LinkedIn post (the YouTube/LinkedIn rule), checked per upload and by timer | `style/crosspost.json`, the LinkedIn queue, YouTube Data API (read only) |
| `assemble.py` | turning the EDL into one mp4 (imports `framing`, `color_ref`, starts `breakout.py`) | `edl.json` |
| `review_player.py hub` | the one preview page (port 8790, unit `vp-review-hub`) and the "Wyślij notatki: popraw" inbox (ADR-0041) | `~/.local/state/vp-review/hub.json`, `style/kamil_inbox.jsonl` (local, gitignored) |
| render checks | the render itself: bed under the voice, -14 LUFS, head in frame, no retake, pacing vs 90 ref shorts | the mp4, `assemble.audio.args.json`, `style/` bands |

Where to change what:
- How loud the music and the effects are, how many effects a minute, how many pops a recording may have, how much of a card may stay
  bare -> `style/limits.json`, or
  your own file in `VP_LIMITS` with only the keys you change (`python3 limits.py` prints what is in force).
- Any other threshold -> `style/checklist.json` (or the JSON the check names), never the code; readiness `expect` pins thresholds
  that a Kamil remark or a ref lesson sets, so loosening one turns its item open.
- A new Kamil remark -> NOTES_LOG row -> gate + test -> item in `style/readiness_kamil.json` (docs/RUNBOOK.md, ADR-0040).
  A note sent from the preview page arrives in `style/kamil_inbox.jsonl`; the item names it in `"inbox"` (ADR-0041).
- Undo: every gate is a local commit; `git revert <sha>` takes it back, `python3 readiness.py --check` shows which items
  open again.
