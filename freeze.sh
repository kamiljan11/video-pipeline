#!/bin/bash
# freeze.sh <script>: a copy of a run script in render/, its path on stdout. run_short.sh, run_v4.sh and precheck_short.sh run from
# such a copy: bash reads a script while it runs, so an edit to the file broke a run that was already an hour old ("syntax error
# near unexpected token", 2026-12-14). The copy is named by the commit and by its own content: the runs of one version share one.
set -euo pipefail
src=$1; vp="$(cd "$(dirname "$src")" && pwd -P)"; name="$(basename "$src" .sh)"
if sha="$(git -C "$vp" rev-parse --short HEAD 2>/dev/null)"; then git -C "$vp" diff --quiet HEAD -- "$name.sh" || sha="$sha+edits"; else sha=nogit; fi
mkdir -p "$vp/render"
tmp="$(mktemp "$vp/render/.$name.XXXXXX")"; cat "$src" > "$tmp"
copy="$vp/render/$name.$sha.$(sha1sum "$tmp" | cut -c1-8).sh"
mv -f "$tmp" "$copy"  # renamed over the old one: a run that reads it keeps the file it opened
echo "$name.sh: running the copy $copy" >&2
echo "$copy"
