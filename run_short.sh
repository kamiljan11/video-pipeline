#!/bin/bash
# run_short.sh <work dir> [dry]: one short of the shorts loop (docs/DIRECTION.md): gen -> scene_check -> edl -> accepted + film_check
# -> beds -> gfx -> assemble -> music_check, loudness_check, head_check, retake_check, style_diff on the render.
# Full 1080x1920 unless "dry"; dry opens the preview with comments (review_player.py), full waits for it (review_gate.py). The work dir holds gen.py (writes gfx_specs.json, scene_map.json, plan.json).
# scene_check is a step, not an option: a work dir's own run.sh skipped it and short "zrobione" i3 went to Kamil with 13 clashes
# and acts cut by the card's end (Kamil 2026-12-05 "dziwnie się nakładają", "element na 0.25 sekundy").
# Heavy steps run in systemd-run scopes with MemoryMax (memory render-outside-claude-cgroup).
set -u
W=${1:?usage: run_short.sh <work dir> [dry]}; P=$(cd "$(dirname "$0")" && pwd)
cd "$W" || exit 1
free=$(df --output=avail -BG . | tail -1 | tr -dc 0-9)  # the disk the work dir and its renders are on (~/Dane is its own mount)
[ "$free" -ge 8 ] || { echo "FAIL disk: ${free} GB free under $W, need 8"; exit 1; }
old_out=$( [ -f edl.json ] && python3 -c 'import json; print(json.load(open("edl.json")).get("out_name", "final.mp4"))' )
rm -f edl.json final.mp4 ${old_out:+"$old_out"}  # a previous run's film must not pass the playable check below
step() {  # a hung step is killed (TERM, KILL 30 s later for Chrome children) and named as a timeout, not a plain failure
  local n=$1 rc; shift
  timeout -k 30 "${STEP_TIMEOUT:-5400}" "$@" > "$n.log" 2>&1; rc=$?
  [ "$rc" -eq 0 ] && { echo "ok $n"; return; }
  [ "$rc" -eq 124 ] || [ "$rc" -eq 137 ] && echo "FAIL $n: TIMEOUT (step limit ${STEP_TIMEOUT:-5400} s or the step's own timeout, rc $rc)" || echo "FAIL $n (rc $rc)"
  tail -n 8 "$n.log"; exit 1
}
# the gates themselves before any work: a gate renamed, deleted or left only reporting turns its item open (readiness.py,
# docs/PRODUCTION-READINESS.md, ADR-0040)
step readiness python3 "$P/readiness.py" --check
step gen python3 gen.py
step scene_check timeout 600 node "$P/gfx/scene_check.mjs" gfx_specs.json
# scene_map: the drawing held to the words (sync, one thought per piece, the real source screen, NOTES_LOG 104); a short whose
# plan has no map fails here (required since phase C 2026-12-05; film_check short.scene_map fails too)
step scene_map python3 "$P/scene_map.py" plan.json  # required: a short draws from its thoughts (K28 K29 K39, phase C)
step edl nice python3 "$P/build_edl.py" plan.json
# card_clock (short "bramka" i1 2026-12-05): a gen.py that times its cards on the film reads the cut it just made, so it runs
# again on this edl.json and the cut is rebuilt with the film-timed cards (same keeps = same segments)
if grep -q 'card_clock' gen.py; then
  step gen2 python3 gen.py
  step scene_check2 timeout 600 node "$P/gfx/scene_check.mjs" gfx_specs.json
  step scene_map2 python3 "$P/scene_map.py" plan.json
  step edl2 nice python3 "$P/build_edl.py" plan.json
fi
step accepted python3 "$P/accepted.py" .  # Kamil's accepted look (style/NOTES_LOG rows): no regression before the render
# film_check (style/checklist.json "short.*": hook killers, reading time, held pieces, gfx lead, every card read for meaning,
# capabilities): it ran only in the long's loop, so 26 creator lessons and Kamil's short rules failed nothing here (phase A
# 2026-12-05, docs/PRODUCTION-READINESS.md). A short's plan is plan.json; film_check reads plan_<film>.json
ln -sf plan.json plan_short.json
step film_check python3 "$P/film_check.py" . short
ln -sf edl.json edl_short.json  # review_player.py / review_gate.py read edl_<film>.json
# no full render Kamil has not watched as a preview (2026-11-15, NOTES_LOG 122): the dry run opens it below, this waits for it
[ -n "${2:-}" ] || step review_gate python3 "$P/review_gate.py" . short
step beds systemd-run --user --scope -q -p MemoryMax=6G nice python3 "$P/music/make_beds.py" edl.json .
step gfx env STILLS=off systemd-run --user --scope -q -p MemoryMax=12G nice node "$P/gfx/render.mjs" gfx_specs.json gfx
step asm systemd-run --user --scope -q -p MemoryMax=8G nice python3 "$P/assemble.py" edl.json . ${2:+--dry}
out=$(python3 -c 'import json; print(json.load(open("edl.json")).get("out_name", "final.mp4"))')
dur=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$out") || { echo "FAIL no playable $out"; exit 1; }
python3 -c "import sys; sys.exit(0 if float('$dur') > 1 else 1)" 2>/dev/null || { echo "FAIL $out has no length ($dur)"; exit 1; }
probe=$(ffprobe -v error -show_entries stream=width,height -of csv=p=0 "$out" | tr '\n' ' ')
probe="$probe $dur"
if [ -n "${2:-}" ] && [ "${PREVIEW:-1}" = 1 ]; then  # the dry film in review_player.py: Kamil comments at the pause, then "Gotowe"
  key=$(printf '%s' "$PWD" | cksum | cut -d' ' -f1); unit="vp-review-short-$key"  # one unit and port per work dir path
  cp "$out" "preview_$out"; systemctl --user stop "$unit" 2>/dev/null
  port=$((8800 + key % 90))
  ${PREVIEW_RUN-systemd-run --user --collect --quiet --unit "$unit" -p RuntimeMaxSec=1d --working-directory="$PWD"} \
    python3 "$P/review_player.py" . short --video "$PWD/preview_$out" --port "$port" >> review_short.log 2>&1 &
  # up = the player of THIS work dir answers (pg-review r5: on a port collision another short's player answered /notes)
  here=$(pwd -P); up=0; for _ in $(seq 20); do [ "$(curl -fs "http://127.0.0.1:$port/work")" = "$here" ] && { up=1; break; }; sleep 0.5; done
  [ "$up" = 1 ] && echo "PREVIEW http://127.0.0.1:$port/ (notes: review_notes_short.json; full render waits for Gotowe)" \
    || echo "WARN preview of $here did not start on port $port (taken by another short? review_short.log); the full render still waits for review_gate"
fi
# on the render itself: the bed heard under the voice and not over it (Kamil 2026-12-05 "muzyka rozprasza"), the head inside
# the frame, no retake the cut kept (whisper over the cut's own utterances)
step music_check python3 "$P/music_check.py" assemble.audio.args.json
step loudness_check python3 "$P/loudness_check.py" "$out"  # -14 +- 1 LUFS, true peak <= -1 dBTP (ref lesson R58)
step head_check python3 "$P/head_check.py" "$out" edl.json
# on the voice-only cut: the render has the bed under the voice, so no pause splits it (NOTES_LOG 120, short 1)
step retake_check python3 "$P/retake_check.py" rough.mkv plan.json
# the render against the 90 ref shorts, metric by metric (pacing, format shares, end state): an OUT metric fails unless the
# plan names why in "style_ok" (Kamil's bar: equal or better than the refs, phase B of docs/DIRECTION.md)
step style_diff python3 "$P/style_diff.py" "$out" --plan plan.json
echo "DONE $out $probe"
