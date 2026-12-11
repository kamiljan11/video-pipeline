#!/usr/bin/env bash
# Assemble: each segment (trimmed video + voice) -> out/odcinek.mp4
set -euo pipefail
CODE="$(cd "$(dirname "$0")" && pwd)"  # news/ in the repo; the episode folder is the working directory (ADR-0050)
cd "${NEWS_EPISODE:-$PWD}"
mkdir -p out/parts
# the intro is the first segment itself (00-haczyk on intro/intro.html, drawn while it is spoken); a separate
# silent title card (intro/intro.mp4) is used only when it exists (Kamil 2026-12-11: card + same plate again = a glitch)
: > out/list.txt
if [ -s intro/intro.mp4 ]; then
  cp intro/intro.mp4 out/parts/00-intro.mp4
  echo "file 'parts/00-intro.mp4'" >> out/list.txt
fi
ids=$(python3 -c "import json;[print(s['id']) for s in json.load(open('script.json'))['segments']]") \
  || { echo "script.json unreadable" >&2; exit 1; }  # a failing substitution inside 'for' would not stop set -e
for id in $ids; do
  # script.json is written from news pages: an id is a plain slug, never code, quotes or a path (it lands in python and the concat list)
  [[ "$id" =~ ^[a-z0-9][a-z0-9-]*$ ]] || { echo "BAD SEGMENT ID '$id': only a-z 0-9 -" >&2; exit 1; }
  meta(){ python3 -c "import json,sys;print(float(json.load(open('video/meta.json'))[sys.argv[1]][sys.argv[2]]))" "$id" "$1"; }
  trim=$(meta trim)
  len=$(meta seconds)
  if [ -z "${AUDIO_OFF:-}" ] && [ -f "audio/$id.wav" ]; then AIN=(-i "audio/$id.wav"); else AIN=(-f lavfi -t "$len" -i anullsrc=r=48000:cl=stereo); fi
  len=$(python3 -c "import sys;print(float(sys.argv[1]) + float(sys.argv[2]))" "$len" "${GAP_S:-0.5}")   # gap between segments
  ffmpeg -y -v error -ss "$trim" -i "video/$id.webm" "${AIN[@]}" -t "$len" \
    -filter_complex "[0:v]fps=30,scale=1920:1080:flags=lanczos,format=yuv420p,tpad=stop_mode=clone:stop_duration=${len}[v];[1:a]aresample=48000,apad[a]" -map "[v]" -map "[a]" \
    -c:v libx264 -crf 20 -preset veryfast -c:a aac -ar 48000 -ac 2 "out/parts/$id.mp4"
  echo "file 'parts/$id.mp4'" >> out/list.txt
done
# every part listed must exist and be non-empty before concat
while read -r _ f; do f=${f//\'/}; [ -s "out/$f" ] || { echo "MISSING PART out/$f" >&2; exit 1; }; done < out/list.txt
ffmpeg -y -v error -f concat -safe 0 -i out/list.txt -c copy out/concat.mp4
# music bed + sound effects (beds.py: own synthesis, timed to the intro cues and segment changes); NO_BEDS=1 = voice only
if [ -z "${NO_BEDS:-}" ]; then
  python3 "$CODE/beds.py"
  read -r IE WE < <(python3 -c "import json;l=json.load(open('out/beds/levels.json'));print(l['intro_end'],l['words_end'])")
  # music: 0.32 under the intro and after the last words, 0.11 under the voice, and ducked further while the voice speaks
  ffmpeg -y -v error -i out/concat.mp4 -i out/beds/music.wav -i out/beds/sfx.wav -filter_complex \
    "[0:a]aresample=48000,asplit[v][key];[1:a]aresample=48000,volume='if(lt(t,$IE),0.32,if(gt(t,$WE),0.32,0.11))':eval=frame[m];[m][key]sidechaincompress=threshold=0.02:ratio=5:attack=15:release=450[md];[2:a]aresample=48000,volume=0.55[s];[v][md][s]amix=inputs=3:duration=first:normalize=0,loudnorm=I=-13.5:TP=-1.5:LRA=11,aresample=48000,alimiter=limit=0.79:level=false[a]" \
    -map 0:v -map "[a]" -c:v copy -c:a aac -b:a 192k -ar 48000 -movflags +faststart out/odcinek.mp4
else
  # loudness to the YouTube target (-14 LUFS); the limiter at -2 dBFS keeps the true peak under -1 dBTP after AAC (v2: loudnorm alone gave -0.9); video is copied untouched
  ffmpeg -y -v error -i out/concat.mp4 -c:v copy -af loudnorm=I=-13.5:TP=-1.5:LRA=11,aresample=48000,alimiter=limit=0.79:level=false -c:a aac -b:a 192k -ar 48000 -movflags +faststart out/odcinek.mp4
fi
ffprobe -v error -show_entries format=duration -of csv=p=0 out/odcinek.mp4
