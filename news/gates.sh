#!/usr/bin/env bash
# Episode chain after the voice job, every stage behind a gate that STOPS the chain (exit 1) and says why.
# Order: G1 voice -> timeline -> record -> G2 record log -> G3 notes video -> build -> description
#        -> G4 notes final -> G5 check_done -> READY (copy to ~/Videos). Log: gates.log
#        -> G6 watch: measured checks + a sheet of frames per segment, then STOP until the film is looked at
# Usage: ./gates.sh <voice-job-pid>   (or ./gates.sh 0 to start right away)
#        ./gates.sh finish           after check/watch/review.json is written: G6 gate -> READY
set -uo pipefail
CODE="$(cd "$(dirname "$0")" && pwd)"  # news/ in the repo; the episode folder is the working directory (ADR-0050)
cd "${NEWS_EPISODE:-$PWD}" || exit 1
log(){ echo "[$(date +%H:%M:%S)] $*"; }
stop(){ log "GATE FAILED: $*"; rm -f READY; exit 1; }
V="${NEWS_AVATAR:-$HOME/Dane/avatar-test}/venv-voxcpm/bin/python"
rm -f READY
finish(){
  python3 "$CODE/watch.py" gate > watch_gate.log 2>&1 || stop "G6 watch: $(grep -E '^FAIL' watch_gate.log | head -20)"
  month=$(python3 -c "import json; print(json.load(open('script.json'))['month'])")
  [[ "$month" =~ ^[0-9]{4}-[0-9]{2}$ ]] || stop "finish: script.json month '$month' is not YYYY-MM"
  dest=~/Videos/Nowosci-AI-$month.mp4
  [ -f "$dest" ] && mv "$dest" "${dest%.mp4}.prev-$(date +%Y%m%d-%H%M%S).mp4"  # a second finish keeps the older cut
  cp out/odcinek.mp4 "$dest" || stop "finish: copy to $dest failed (disk full? folder missing?)"
  touch READY
  log "READY $dest (G6: film looked at, review.json matches this film)"
  exit 0
}
[ "${1:-}" = finish ] && finish
VOICE_PID=${1:?voice job pid, 0, or finish}
while [ "$VOICE_PID" != 0 ] && kill -0 "$VOICE_PID" 2>/dev/null; do sleep 15; done
log "voice job ended"
# B1-B3 again: the script may have changed while the voice was generated
"$CODE/pre_gates.sh" "$(python3 -c "import json; print(json.load(open('script.json'))['month'])")" > pre_gates.log 2>&1 \
  || stop "pre-gates: $(grep -E 'FAIL|GATE' pre_gates.log | head -5)"

# G1 voice: every segment has its current text spoken, and no sentence is still misread
left=$(python3 -c "import json,os
d=json.load(open('script.json'))
print(','.join(s['id'] for s in d['segments'] if not (os.path.exists('audio/'+s['id']+'.txt') and open('audio/'+s['id']+'.txt').read()==s['text'])))")
[ -z "$left" ] || stop "G1 voice missing for: $left"
# fresh check of the audio as it is now (not an old log): every segment split into its sentences, none misread
~/.local/bin/gpu-job -m 40G -n nowosci-voicecheck -- "$V" "$CODE/voice_check.py" script.json audio --dry > voice_gate.log 2>&1 \
  || stop "G1 voice_check did not run (voice_gate.log)"
skipped=$(grep -a '^skip ' voice_gate.log)
[ -z "$skipped" ] || stop "G1 segments not checked: $skipped"
grep -aq '^0 misread' voice_gate.log || stop "G1 sentences misread (reword them in script.json): $(grep -a '^MISREAD' voice_gate.log)"
log "G1 voice OK"

$V "$CODE/voice_joins.py" timeline script.json audio || stop "timeline"
CHANGED=1 node "$CODE/record.mjs" script.json audio video 2> record.err || stop "record.mjs exit $?"
# G2 record log: every scroll anchor found and marked on the page, no page fell back to a card
bad=$(grep -E '^(missing|nomark|BLOCKED|CARD) ' record.err | grep -vE ' (00-haczyk|17-koniec)( |$)')
[ -z "$bad" ] || stop "G2 record: $bad"
log "G2 record OK"
python3 "$CODE/notes_check.py" video || stop "G3 notes video"
log "G3 video OK"

"$CODE/build.sh" || stop "build"
python3 "$CODE/description.py" || stop "description"
python3 "$CODE/notes_check.py" final || stop "G4 notes final"
~/.local/bin/gpu-job -m 40G -n nowosci-check -- python3 "$CODE/check_done.py" || stop "G5 check_done (report: check/report.md)"
python3 "$CODE/watch.py" sheets > watch.log 2>&1 || stop "G6 measured: $(grep -E '^FAIL' watch.log | head -20)"
rm -f check/watch/review.json
touch AWAITING_REVIEW
log "G6 sheets ready in check/watch: look at every sheet (checklist in watch.log), write check/watch/review.json, then ./gates.sh finish"
