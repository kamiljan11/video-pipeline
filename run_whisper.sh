#!/bin/bash
# run_whisper.sh WORKDIR  -> word-level JSON per wav (whisper.cpp; GPU or CPU build: whisper_bin.py)
W="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"  # whisper.cpp/ and models/ live in the checkout
case "$W" in *[[:space:]]*) echo "FAILED: the checkout path has a space ($W); clone it to a path without spaces" >&2; exit 2;; esac
cd "$1" || { echo "FAILED: no work dir $1" >&2; exit 2; }
shopt -s nullglob; wavs=(*.wav)
[ ${#wavs[@]} -gt 0 ] || { echo "FAILED: no .wav in $1" >&2; exit 2; }
mapfile -t wavs < <(ls -S -r -- "${wavs[@]}")  # smallest first, as before
failed=()
for f in "${wavs[@]}"; do
  b="${f%.wav}"
  [ -f "$b.words.json" ] && continue
  T=$(date +%s)
  nice -n 10 python3 "$W/whisper_bin.py" \
    -ml 1 -sow -oj -of "$b.words" --prompt "Yyy, eee, no więc, tak jakby. Nagranie na YouTube." "$f" > "$b.whisper.log" 2>&1
  rc=$?
  echo "$b $(( $(date +%s) - T ))s" >> whisper_times.log
  [ $rc -eq 0 ] && [ -f "$b.words.json" ] || { echo "FAILED $b (rc $rc, $b.whisper.log)" >> whisper_times.log; failed+=("$b"); }
  # one process per wav: a GPU run that fell back keeps the rest of the files on the CPU build (no second hang, no mixed builds)
  grep -q "the GPU build failed" "$b.whisper.log" && export VP_WHISPER=cpu
done
echo ALL_DONE >> whisper_times.log
[ ${#failed[@]} -eq 0 ] || { echo "FAILED_FILES ${failed[*]}" >> whisper_times.log; exit 1; }
