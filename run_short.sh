#!/bin/bash
# run_short.sh <work dir> [dry]: one short of the shorts loop (docs/DIRECTION.md): gen -> scene_check -> edl -> beds -> gfx -> assemble.
# Full 1080x1920 unless "dry". The work dir holds gen.py (writes gfx_specs.json, scene_map.json, plan.json).
# scene_check is a step, not an option: a work dir's own run.sh skipped it and short "zrobione" i3 went to Kamil with 13 clashes
# and acts cut by the card's end (Kamil 2026-12-05 "dziwnie się nakładają", "element na 0.25 sekundy").
# Heavy steps run in systemd-run scopes with MemoryMax (memory render-outside-claude-cgroup).
set -u
W=${1:?usage: run_short.sh <work dir> [dry]}; P=$(cd "$(dirname "$0")" && pwd)
cd "$W" || exit 1
free=$(df --output=avail -BG . | tail -1 | tr -dc 0-9)  # the disk the work dir and its renders are on (~/Dane is its own mount)
[ "$free" -ge 8 ] || { echo "FAIL disk: ${free} GB free under $W, need 8"; exit 1; }
rm -f edl.json final.mp4
step() { local n=$1; shift; "$@" > "$n.log" 2>&1 || { echo "FAIL $n"; tail -n 8 "$n.log"; exit 1; }; echo "ok $n"; }
step gen python3 gen.py
step scene_check timeout 600 node "$P/gfx/scene_check.mjs" gfx_specs.json
step edl nice python3 "$P/build_edl.py" plan.json
step accepted python3 "$P/accepted.py" .  # Kamil's accepted look (style/NOTES_LOG rows): no regression before the render
step beds systemd-run --user --scope -q -p MemoryMax=6G nice python3 "$P/music/make_beds.py" edl.json .
step gfx env STILLS=off systemd-run --user --scope -q -p MemoryMax=12G nice node "$P/gfx/render.mjs" gfx_specs.json gfx
step asm systemd-run --user --scope -q -p MemoryMax=8G nice python3 "$P/assemble.py" edl.json . ${2:+--dry}
out=$(python3 -c 'import json; print(json.load(open("edl.json")).get("out_name", "final.mp4"))')
probe=$(ffprobe -v error -show_entries stream=width,height -show_entries format=duration -of csv=p=0 "$out" | tr '\n' ' ') && [ -n "$probe" ] || { echo "FAIL no playable $out"; exit 1; }
echo "DONE $out $probe"
