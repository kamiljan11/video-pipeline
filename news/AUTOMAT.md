# Monthly episode, run by an automatic task (from the November 2026 episode)

Kamil 2026-12-11: the first episode is the template; the next one is produced by a task that runs the same chain,
guards every step and improves the process. A step never passes on a log line: each one has a gate that STOPS the chain
(exit 1, reason in the log). The task uploads the finished episode to YouTube as NOT PUBLIC; making it public stays with
Kamil (standing approval for the non-public upload: Kamil 2026-12-11, "wypuszcza każdy odcinek na not published").

## Order (each step: tool -> gate)

| # | Step | Tool | Gate (stops on) |
|---|---|---|---|
| 1 | Collect the month | `collect.py YYYY-MM`, `collect_pl.py YYYY-MM` (write to `~/Dane/nowosci-ai/collect`) | B1 `collect_gate.py`: < 10 confirmed world or < 10 Polish or < 20 total, or > 20% cross-checks failed |
| 2 | Pick and block | `blocks.py plan --month` | B2 `blocks.py gate`: a picked story that fits no block has no note with `ref` = its title |
| 3 | Month check | `month_gate.py` | story dated outside the month, repeat of an earlier episode |
| 4 | Script | editor (Claude session), STYLE.md, humanizer | `notes_check.py script` (Kamil's notes as rules) |
| 5 | Strength and air time | `story_strength.py script.json YYYY-MM` (one `query` per story) | B3 `story_strength.py check`: segment neither measured (current `query`, > 0 publishers) nor `editorial` with a reason |
| 6 | Voice | `tts.py` + `voice_check.py` under `gpu-job` | G1: every text voiced, fresh `voice_check --dry` = 0 misread |
| 7 | Recording | `voice_joins.py timeline`, `record.mjs` | G2: every scroll anchor found, no page fell back to a card |
| 8 | Picture rules | `notes_check.py video` | G3 |
| 9 | Build + description | `build.sh`, `description.py` | G4 `notes_check.py final` |
| 10 | Done criteria | `check_done.py` under `gpu-job` | G5: speech, OCR banners, -14 LUFS, sources, file, month |
| 11 | Watch the whole | `watch.py sheets` -> look -> `review.json` -> `gates.sh finish` | G6: frozen, black, silence, tier time, repeated phrases + every sheet looked at for THIS film |
| 12 | Dashboard | `dashboard_data.py` -> upload to the artifact | notes written for every decision |
| 13 | YouTube, not public | `description.py`, `yt_md.py` (3 titles, description, sources comment), `thumb.mjs "MIESIĄC RRRR"` (the fixed series thumbnail), upload in YouTube Studio in Kamil's Brave (Claude in Chrome): visibility Unlisted, title A, the title test A/B/C in Studio, sources comment pinned | `thumb.mjs` refuses overlapping text; Brave or the extension not reachable = stop, report "ready in ~/Videos, not uploaded" |
| 14 | Kamil | one full watch, YouTube AI box, make it public | his notes go back into `notes_check.py` as rules |

Steps 1-5 gates = `pre_gates.sh YYYY-MM` (minutes, no GPU; run again by gates.sh after the voice). Steps 6-11 = `gates.sh <voice pid>`; then the reviewer looks at `check/watch/*.png` with the checklist in `watch.log`.

## How to run (from the repo, ADR-0050)
```bash
git -C ~/Dane/vp-news-run pull --ff-only origin main   # the task's own clean checkout of main, never another session's branch
N=~/Dane/vp-news-run/news
$N/new_episode.sh 2027-01                # ~/Dane/nowosci-ai/episodes/2027-01, CODE_VERSION = commit
python3 $N/collect.py 2027-01 && python3 $N/collect_pl.py 2027-01
cd ~/Dane/nowosci-ai/episodes/2027-01    # every step below runs here
# ... script.json (editor) ...
$N/pre_gates.sh 2027-01                   # B1-B3, month, Kamil's notes
~/.local/bin/gpu-job -m 40G -n nowosci-tts -- ~/Dane/avatar-test/venv-voxcpm/bin/python $N/tts.py script.json audio
$N/gates.sh 0                             # G1-G5, G6 sheets -> AWAITING_REVIEW
# look at check/watch/*.png, write check/watch/review.json
$N/gates.sh finish                        # G6 gate -> READY, copy to ~/Videos
```

## The look (G6), what the reviewer must do
- Open every sheet. Answer the checklist per segment honestly: a sheet not opened is not reviewed.
- `review.json`: `{"video": "<fingerprint from watch.log>", "whole": "<one line on the whole film>",
  "segments": {"<id>": {"ok": true|false, "notes": "..."}}}`. Any `ok: false` = fix and rebuild, never edit the verdict.
- Found a problem a measured check could have caught -> add that check to `watch.py` with a test (the gate grows).

## Improving the process (every month)
- Every gate failure: cause, fix, and whether a rule is missing -> note in the dashboard notebook.
- Kamil's review notes become rules in `notes_check.py` (with a test), not one-off fixes.
- Never loosen a gate to get a green run; a threshold change needs a reason in the notebook.

## What the task never does
Make a video public, tick the YouTube AI box, spend money, accept cookie banners, bypass a CAPTCHA or a rate limit (Google News 429:
keep earlier counts), take the GPU out of the `gpu-job` queue, write to ~/Nagrania.

## Claude limit (Kamil 2026-12-11: "a w tokenach albo limicie?")
- Measured: the session that built v2 and the gates (fb7e9063, 10.12 17:41 -> 11.12 11:32, Opus) = ~20% of the week's
  weighted tokens (all sessions), i.e. roughly 8-10% of the weekly all-models limit (43% used at 11.12 11:30).
  Weights used: output x5, cache write x1.25, cache read x0.1 (cache reads were 267 M of the raw tokens).
- That was building the system. A monthly run only executes it: target <= 3% of the weekly limit.
- The task records `get_usage` weekly percent at start and end into the notebook (kind "quality"), so the real cost is known
  after the first run. Writing and routine steps on Sonnet; Opus only if a gate keeps failing.
