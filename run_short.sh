#!/bin/bash
# run_short.sh <work dir> [dry]: one short of the shorts loop (docs/DIRECTION.md): gen -> scene_check -> edl -> accepted + film_check
# -> beds and gfx -> assemble -> music_check, loudness_check, head_check, short_shots, retake_check, style_diff on the render.
# Full 1080x1920 unless "dry"; dry opens the preview with comments (review_player.py), full waits for it (review_gate.py). The work dir holds gen.py (writes gfx_specs.json, scene_map.json, plan.json).
# scene_check is a step, not an option: a work dir's own run.sh skipped it and short "zrobione" i3 went to Kamil with 13 clashes
# and acts cut by the card's end (Kamil 2026-12-05 "dziwnie się nakładają", "element na 0.25 sekundy").
# Heavy steps run in systemd-run scopes with MemoryMax (memory render-outside-claude-cgroup).
set -u
_here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"  # from a copy in render/ (freeze.sh): an edit cannot break a run in progress
if [ "${_here##*/}" = render ] && [ -f "$_here/../freeze.sh" ]; then P="${_here%/render}"; else _copy="$(bash "$_here/freeze.sh" "${BASH_SOURCE[0]}")" || exit 2; exec bash "$_copy" "$@"; fi
W=${1:?usage: run_short.sh <work dir> [dry]}
cd "$W" || exit 1
# one run per work dir, precheck_short.sh included. A script of your own that makes several runs in one folder takes the lock itself and
# passes RUN_LOCK_HELD=1
if [ -z "${RUN_LOCK_HELD:-}" ]; then
  exec 6> .run.lock; flock -n 6 || { echo "FAIL busy: another run or precheck works in $W"; exit 1; }
fi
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
# every run, dry too, waits until every note Kamil left on the preview page is learned (rule + gate, or one_off; NOTES_LOG 124, 126)
step readiness python3 "$P/readiness.py" --check
step gen python3 gen.py
# the recording before any cut (ingest_check.py: doubled frames in motion < 20, sound; cached by content, 2026-12-08)
step ingest "$P/.venv/bin/python" "$P/ingest_check.py" gate . short
# pops in the microphone: a recording with too many needs plan "voice_clean": "repair" (mic_repair.py; the limit: style/limits.json)
step mic timeout "${MIC_TIMEOUT:-3600}" "$P/.venv/bin/python" "$P/mic_repair.py" --gate plan.json
# card_clock (short "bramka" i1 2026-12-05): a gen.py that times its cards on the film needs the cut first: pass 1 (source
# seconds) only builds that cut, the checks run on pass 2 (film seconds). Checking pass 1 failed scene_map on its own pauses
# (D2/D3 dry 2026-12-05: "piece comes in at 1.23 s, no word said" on source time, green on the film)
if grep -q 'card_clock' gen.py; then
  step edl1 nice python3 "$P/build_edl.py" plan.json
  step gen2 python3 gen.py
fi
# no drawing ahead (Kamil 2026-12-14): a piece gen.py placed before its thought is moved onto its word, then everything is checked
step on_word python3 "$P/scene_map.py" plan.json --on-word
rm -f scene_cam.json  # card_camera reads the camera scene_check measures now, never a last run's
step scene_check timeout 600 node "$P/gfx/scene_check.mjs" gfx_specs.json --cam scene_cam.json
# the drawing area as ONE composition at the moments of its words (Kamil 2026-12-24 "duzo niewykorzystanej przestrzeni,
# elementy jak by osierocone"): centre of mass, width of a row, largest empty rectangle, a piece alone off the middle
step compose_check timeout 600 node "$P/gfx/compose_check.mjs" gfx_specs.json
# scene_map: the drawing held to the words (sync, one thought per piece, the real source screen, NOTES_LOG 104); a short whose
# plan has no map fails here (required since phase C 2026-12-05; film_check short.scene_map fails too)
step scene_map python3 "$P/scene_map.py" plan.json  # required: a short draws from its thoughts (K28 K29 K39, phase C)
step edl nice python3 "$P/build_edl.py" plan.json
# the camera of every card moves only TO the piece said, once, back wide only as its last move (Kamil 2026-12-24:
# "czasami sie zapętla"); on the cut, so the words are timed on the film
step card_camera python3 "$P/card_camera.py" plan.json
step cut_edges python3 "$P/edges.py" plan.json edl.json  # no cut inside a word (Kamil 2026-12-14 14:03 "rynek prac-", 16:42 a letter left)
step captions_continuity python3 "$P/captions_continuity.py" edl.json  # no caption blinks out and back (Kamil 2026-12-24)
# no client data readable on a picture or a clip the short shows (privacy.py, gate privacy.ocr, NOTES_LOG 216). The pages of its
# "web" cards are taken first, so they are read too; the render reuses these captures
if grep -q '"type": *"web"' gfx_specs.json; then step webshot node "$P/gfx/webshot.mjs" gfx_specs.json gfx; fi
step privacy timeout "${PRIVACY_TIMEOUT:-2400}" python3 "$P/privacy.py" check plan.json
step accepted python3 "$P/accepted.py" .  # Kamil's accepted look (style/NOTES_LOG rows): no regression before the render
# film_check (style/checklist.json "short.*": hook killers, reading time, held pieces, gfx lead, every card read for meaning,
# capabilities): it ran only in the long's loop, so 26 creator lessons and Kamil's short rules failed nothing here (phase A
# 2026-12-05, docs/PRODUCTION-READINESS.md). A short's plan is plan.json; film_check reads plan_<film>.json
ln -sf plan.json plan_short.json
step film_check python3 "$P/film_check.py" . short
ln -sf edl.json edl_short.json  # review_player.py / review_gate.py read edl_<film>.json
# no full render Kamil has not watched as a preview (2026-11-15, NOTES_LOG 122): the dry run opens it below, this waits for it
[ -n "${2:-}" ] || step review_gate python3 "$P/review_gate.py" . short
# The music may wait an hour for the graphics card, so the cards are drawn meanwhile (they read gfx_specs.json only); the mix waits for
# the music. A run that stops before that (a card fails, a timeout, a kill) takes its music down with it: left alone, it would hold the
# graphics card while every other film waits. ace_bed.py makes the bed in a scope of its own, named by its process, so that one is
# killed by name
beds_unit="vp-beds-$$-$(date +%s)"
kill_beds() {
  [ -n "${beds_pid:-}" ] && kill -0 "$beds_pid" 2>/dev/null || return 0
  local cg p
  cg=$(systemctl --user show -p ControlGroup --value "$beds_unit.scope" 2>/dev/null)
  for p in $( [ -n "$cg" ] && cat "/sys/fs/cgroup$cg/cgroup.procs" 2>/dev/null ); do
    systemctl --user kill --signal=KILL "gpu-ace-bed-$p-*.scope" 2>/dev/null
  done
  systemctl --user kill --signal=KILL "$beds_unit.scope" 2>/dev/null
  kill "$beds_pid" 2>/dev/null
  echo "the music was stopped with the run"
}
trap kill_beds EXIT
# its limit is ace_bed's own (the wait and the run), not the 5400 s of the other steps
beds_limit=$(python3 -c "import sys; sys.path.insert(0, '$P/music'); import ace_bed; print(ace_bed.BEDS_STEP_LIMIT_S)") \
  || { echo "FAIL beds: ace_bed.BEDS_STEP_LIMIT_S cannot be read"; exit 1; }
STEP_TIMEOUT=$beds_limit \
  step beds systemd-run --user --scope -q --unit "$beds_unit" -p MemoryMax=6G nice python3 "$P/music/make_beds.py" edl.json . &
beds_pid=$!
step gfx env STILLS=off systemd-run --user --scope -q -p MemoryMax=12G nice node "$P/gfx/render.mjs" gfx_specs.json gfx
wait "$beds_pid" || exit 1  # its own step printed FAIL beds and the end of its log
beds_pid=""  # done: nothing left for kill_beds
step asm systemd-run --user --scope -q -p MemoryMax=8G nice python3 "$P/assemble.py" edl.json . ${2:+--dry}
out=$(python3 -c 'import json; print(json.load(open("edl.json")).get("out_name", "final.mp4"))')
dur=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$out") || { echo "FAIL no playable $out"; exit 1; }
python3 -c "import sys; sys.exit(0 if float('$dur') > 1 else 1)" 2>/dev/null || { echo "FAIL $out has no length ($dur)"; exit 1; }
probe=$(ffprobe -v error -show_entries stream=width,height -of csv=p=0 "$out" | tr '\n' ' ')
probe="$probe $dur"
if [ -n "${2:-}" ] && [ "${PREVIEW:-1}" = 1 ]; then  # the dry film on the ONE preview page of all shorts (NOTES_LOG 123):
  # each short its own title, film and note box; "Wyślij notatki: popraw" = Gotowe + the notes to the learning inbox (124)
  cp "$out" "preview_$out"; port=${REVIEW_PORT:-8790}
  label=$(python3 -c 'import json; p = json.load(open("plan.json")); print(p.get("review_label") or p["name"])')
  id=$(python3 "$P/review_player.py" add . short --video "$PWD/preview_$out" --label "$label") || { echo "FAIL preview: review_player.py add"; exit 1; }
  # the hub that runs is reused only while it runs this review_player.py (pg-review code-3: a 7-day hub kept old code)
  code=$(python3 -c 'import sys; sys.path.insert(0, sys.argv[1]); import review_player as r; print(r.CODE)' "$P")
  running=$(curl -fs --max-time 2 "http://127.0.0.1:$port/hub" | python3 -c 'import json, sys; print(json.load(sys.stdin).get("code", ""))' 2>/dev/null)
  if [ "$running" != "$code" ]; then
    # an old hub, or a hung one that holds the unit name and answers nothing (pg-review ops-1): stop before the new one
    if [ -n "$running" ] || systemctl --user is-active -q vp-review-hub 2>/dev/null; then systemctl --user stop vp-review-hub 2>/dev/null; fi
    ${PREVIEW_RUN-systemd-run --user --collect --quiet --unit vp-review-hub -p RuntimeMaxSec=7d} \
      python3 "$P/review_player.py" hub --port "$port" >> "${XDG_CACHE_HOME:-$HOME/.cache}/vp-review-hub.log" 2>&1 6>&- &  # the page outlives the run, so it must not hold its lock
  fi
  # up = the hub serves THIS work dir under its id (pg-review r5: another server on the port is not ours)
  here=$(pwd -P); up=0; for _ in $(seq 20); do [ "$(curl -fs --max-time 2 "http://127.0.0.1:$port/s/$id/work")" = "$here" ] && { up=1; break; }; sleep 0.5; done
  [ "$up" = 1 ] && echo "PREVIEW http://127.0.0.1:$port/#s-$id ($label; notes: review_notes_short.json; full render waits for 'Git' or for the notes)" \
    || echo "WARN preview of $here not on the hub at port $port (vp-review-hub.log); the full render still waits for review_gate"
fi
# on the render itself: the bed heard under the voice and not over it (Kamil 2026-12-05 "muzyka rozprasza"), the head inside
# the frame, no retake the cut kept (whisper over the cut's own utterances)
step music_check python3 "$P/music_check.py" assemble.audio.args.json
step sfx_audible "$P/.venv/bin/python" "$P/sfx_audible.py" .  # the SFX heard in the mix, not one sound over and over (NOTES_LOG 190)
step loudness_check python3 "$P/loudness_check.py" "$out"  # -14 +- 1 LUFS, true peak <= -1 dBTP (ref lesson R58)
step head_check python3 "$P/head_check.py" "$out" edl.json
# no shot of 10 frames or fewer between two cuts: a card and its face box out of step (Kamil 2026-12-24 "glowa moja pusta")
step short_shots "$P/.venv/bin/python" "$P/short_shots.py" "$out"
# on the voice-only cut: the render has the bed under the voice, so no pause splits it (NOTES_LOG 120, short 1)
step retake_check python3 "$P/retake_check.py" rough.mkv plan.json
# the render against the 90 ref shorts, metric by metric (pacing, format shares, end state): an OUT metric fails unless the
# plan names why in "style_ok" (Kamil's bar: equal or better than the refs, phase B of docs/DIRECTION.md)
step style_diff python3 "$P/style_diff.py" "$out" --plan plan.json
echo "DONE $out $probe"
