#!/bin/bash
# precheck_short.sh <work dir>: everything a short can fail before the graphics card is needed, in one go on the CPU: the checks
# run_short.sh makes before its first render, then the cut-out of the head in the face tile, doubled frames in the cut, the sound
# effects in the mix and the pace of the picture. Prints PRECHECK_OK, or every check that failed. run_short.sh makes them all
# again; this brings them forward (2026-12-19: three shorts lost the top of the head in the tile and one had a doubled frame, each
# found only after the music and the cards had been made).
# Lowest priority, a memory limit where there is a systemd user session, and never in a folder another run works in.
set -u
_here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"  # from a copy in render/ (freeze.sh): an edit cannot break a run in progress
if [ "${_here##*/}" = render ] && [ -f "$_here/../freeze.sh" ]; then P="${_here%/render}"; else _copy="$(bash "$_here/freeze.sh" "${BASH_SOURCE[0]}")" || exit 2; exec bash "$_copy" "$@"; fi
WD=$(cd "${1:?usage: precheck_short.sh <work dir>}" && pwd) || exit 1
# PRECHECK_OK means the checks of the commit: this script and every file it calls. A copy with one check taken out said OK for a film
# that was not (2026-12-19). New files, docs and tests change no check; style/NOTES_LOG.md does, readiness.py reads it
head_blob="$(git -C "$P" rev-parse --verify --quiet HEAD:./precheck_short.sh 2>/dev/null)"
if [ -z "$head_blob" ]; then echo "note: precheck_short.sh is not in a git commit here, so it is not compared with one"
elif [ "$(git -C "$P" hash-object --no-filters "$_here/$(basename "$0")")" != "$head_blob" ]; then
  echo "FAIL copy: precheck_short.sh differs from the one in the commit. Commit the change, then run it again"; exit 1
fi
if [ -n "$head_blob" ]; then
  diff=(git -C "$P" diff --name-only --relative HEAD --)
  changed="$({ "${diff[@]}" . ':!docs' ':!tests' ':!gfx/test' ':!news' ':!*.md'; "${diff[@]}" style/NOTES_LOG.md; } | head -5 | paste -sd' ')"
  [ -z "$changed" ] || { echo "FAIL copy: $changed differ(s) from the commit. Commit the change, then run it again"; exit 1; }
fi
if [ -z "${PRECHECK_SCOPE:-}" ]; then
  if systemctl --user show-environment > /dev/null 2>&1; then
    exec env PRECHECK_SCOPE=1 systemd-run --user --scope -q -p MemoryMax=12G nice -n 19 bash "$0" "$WD"
  fi
  echo "note: no systemd user session, so no memory limit"; renice -n 19 $$ > /dev/null
fi
cd "$WD" || exit 1
exec 8> .run.lock; flock -n 8 || { echo "FAIL busy: another precheck or run_short.sh works in $WD"; exit 1; }
# step = something later steps read: when it fails, nothing after it means anything. gate = a judge: its failure is kept and the
# precheck goes on, so one report names every check that failed (one round per check cost ten minutes each)
FAILS=()
run() {
  local n=$1 rc; shift; timeout -k 30 "${STEP_TIMEOUT:-1800}" "$@" > "$n.log" 2>&1; rc=$?
  [ "$rc" -eq 0 ] && { echo "ok $n"; return 0; }
  case $rc in 124|137) echo "FAIL $n: TIMEOUT or killed (rc $rc, limit ${STEP_TIMEOUT:-1800} s)";; *) echo "FAIL $n (rc $rc)";; esac
  tail -n 25 "$n.log"; return 1
}
step() { run "$@" || { [ ${#FAILS[@]} -gt 0 ] && echo "FAILS before it: ${FAILS[*]}"; exit 1; }; }
gate() { run "$@" || FAILS+=("$1"); }
rm -f edl.json  # as run_short.sh: the first pass of gen.py must not read the last run's cut
gate readiness python3 "$P/readiness.py" --check
step gen python3 gen.py
gate ingest "$P/.venv/bin/python" "$P/ingest_check.py" gate . short
STEP_TIMEOUT="${MIC_TIMEOUT:-3600}" gate mic "$P/.venv/bin/python" "$P/mic_repair.py" --gate plan.json
step edl1 python3 "$P/build_edl.py" plan.json
step gen2 python3 gen.py
gate keeps python3 "$P/keeps_check.py" .
step on_word python3 "$P/scene_map.py" plan.json --on-word
rm -f scene_cam.json  # card_camera reads the camera scene_check measures now, never a last run's
gate scene_check node "$P/gfx/scene_check.mjs" gfx_specs.json --cam scene_cam.json
gate compose_check node "$P/gfx/compose_check.mjs" gfx_specs.json
gate scene_map python3 "$P/scene_map.py" plan.json
step edl python3 "$P/build_edl.py" plan.json
gate card_camera python3 "$P/card_camera.py" plan.json
gate head_plan python3 "$P/tile_head.py" .  # head_check's rule, from the recording: the chin, the hair and the sides of the head
gate cut_edges python3 "$P/edges.py" plan.json edl.json
gate captions_continuity python3 "$P/captions_continuity.py" edl.json
if grep -q '"type": *"web"' gfx_specs.json; then step webshot node "$P/gfx/webshot.mjs" gfx_specs.json gfx; fi
STEP_TIMEOUT="${PRIVACY_TIMEOUT:-2400}" gate privacy python3 "$P/privacy.py" check plan.json
gate accepted python3 "$P/accepted.py" .
ln -sf plan.json plan_short.json
gate film_check python3 "$P/film_check.py" . short
gate change_gap python3 "$P/change_gap.py" .
ln -sf edl.json edl_short.json
# the cut and the head's outline as the test render makes them (assemble.py ASM_UNTIL=breakout); run_short.sh takes both from here
rm -f rough.mkv  # a cut that fails must not leave the last run's for tile_fit to measure
if ASM_UNTIL=breakout VP_ROUGH_SMOOTH=off run asm_breakout python3 "$P/assemble.py" edl.json . --dry; then
  gate rough_smooth python3 "$P/smooth_check.py" rough.mkv --doubled-only
else
  if grep -aq "head touches the top of the crop" asm_breakout.log && [ -s rough.mkv ]; then  # the hair is cut: print the values that keep it
    timeout -k 30 1800 "$P/matte/.venv/bin/python" "$P/tile_fit.py" . > tile_fit.log 2>&1; trc=$?
    grep -a "^tile_fit" tile_fit.log || { echo "tile_fit gave no values (rc $trc), $WD/tile_fit.log:"; tail -n 8 tile_fit.log; }
  fi
  FAILS+=(asm_breakout); echo "skip rough_smooth: the cut failed"
fi
gate sfx_audible "$P/.venv/bin/python" "$P/sfx_precheck.py" .  # when it fails, its log names the sfx_db to set
gate style python3 "$P/style_precheck.py" .  # the picture of the test render, without sound, in .precheck_style/
if [ ${#FAILS[@]} -gt 0 ]; then echo "PRECHECK FAILS (${#FAILS[@]}): ${FAILS[*]}"; exit 1; fi
echo PRECHECK_OK
