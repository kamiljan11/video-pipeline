#!/usr/bin/env bash
# Gates before any voice is generated (cheap, minutes, no GPU). Each one STOPS the chain (exit 1) and says why.
# Order: B1 collection -> B2 blocks decided -> month -> Kamil's script notes -> measure strength -> B3 every segment
#        measured or editorial. Then gates.sh (G1-G6) runs after the voice. Log: pre_gates.log
# Usage (from the episode folder): news/pre_gates.sh YYYY-MM
set -uo pipefail
CODE="$(cd "$(dirname "$0")" && pwd)"  # news/ in the repo; the episode folder is the working directory (ADR-0050)
cd "${NEWS_EPISODE:-$PWD}" || exit 1
M=${1:?month YYYY-MM}
C="$(cd "$CODE" && python3 -c "import paths; print(paths.COLLECT)")"  # one source of path truth: paths.py
log(){ echo "[$(date +%H:%M:%S)] $*"; }
stop(){ log "GATE FAILED: $*"; exit 1; }
# segment ids become file names in every later step: check them all before anything runs (script.json comes from news pages)
PYTHONPATH="$CODE" python3 -c "import json, paths; [paths.segment_id(s['id']) for s in json.load(open('script.json'))['segments']]" \
  || stop "segment ids: only a-z 0-9 -"
python3 "$CODE/collect_gate.py" "$C/candidates-$M.json" "$C/candidates-pl-$M.json" || stop "B1 collection"
python3 "$CODE/blocks.py" gate "$C/candidates-$M.json" "$C/candidates-pl-$M.json" --month "$M" --top 30 || stop "B2 unplaced story without a decision"
python3 "$CODE/month_gate.py" check || stop "month gate"
python3 "$CODE/notes_check.py" script || stop "Kamil's script notes"
python3 "$CODE/story_strength.py" script.json "$M" > strength.txt || stop "strength measurement"
python3 "$CODE/story_strength.py" check script.json || stop "B3 segment neither measured nor editorial"
log "B1-B3 OK: ready for the voice (gates.sh after it)"
