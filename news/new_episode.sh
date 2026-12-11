#!/usr/bin/env bash
# Start the episode folder of a month (ADR-0050): ~/Dane/nowosci-ai/episodes/YYYY-MM with the editable templates
# (intro, voice reference choice), CODE_VERSION = the commit the episode is made with. Code is never copied: every step
# runs news/<tool> from this repo with the episode folder as the working directory.
# Usage: news/new_episode.sh YYYY-MM
set -euo pipefail
CODE="$(cd "$(dirname "$0")" && pwd)"
M="${1:?usage: news/new_episode.sh YYYY-MM}"
[[ "$M" =~ ^[0-9]{4}-(0[1-9]|1[0-2])$ ]] || { echo "month must be YYYY-MM, got $M" >&2; exit 2; }
DATA="${NEWS_DATA:-$HOME/Dane/nowosci-ai}"
EP="$DATA/episodes/$M"
[ -e "$EP" ] && { echo "$EP exists: an episode folder is never overwritten" >&2; exit 1; }
if [ -n "$(git -C "$CODE" status --porcelain -- .)" ]; then
  echo "news/ has uncommitted changes: commit them first, the episode must name the code it was made with" >&2; exit 1
fi
mkdir -p "$EP/intro"
cp "$CODE/intro/intro.html" "$EP/intro/"
git -C "$CODE" rev-parse HEAD > "$EP/CODE_VERSION"
echo "$EP (code $(cut -c1-9 "$EP/CODE_VERSION")); next: write script.json, then $CODE/pre_gates.sh $M from that folder"
