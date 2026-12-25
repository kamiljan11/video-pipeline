#!/bin/bash
# run_v4.sh WORKDIR OUTDIR name1 name2 ...  — full pipeline with critic gate
# per video: build_edl -> face_track -> critic --fix (auto-fixes) -> rebuild -> face_track -> critic -> beds -> render -> critic --video
_here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"  # from a copy in render/ (freeze.sh): an edit cannot break a run in progress
if [ "${_here##*/}" = render ] && [ -f "$_here/../freeze.sh" ]; then VP="${_here%/render}"; else _copy="$(bash "$_here/freeze.sh" "${BASH_SOURCE[0]}")" || exit 2; exec bash "$_copy" "$@"; fi
WORK=$1; OUT=$2; shift 2
R=$VP/render; PY=$VP/.venv/bin/python  # VP = the checkout this script is in
case "$VP" in *[[:space:]]*) echo "FAILED: the checkout path has a space ($VP); clone it to a path without spaces" >&2; exit 2;; esac
# remarks deferred "to the next long" (readiness.py defer_phase next_long, Kamil 2026-12-07 "nastepnym razem na longu") stop a long before
# any work until each has its gate
_render=(--render); [ "${DRY:-0}" = 1 ] && _render=()  # a dry run is how a fix gets into the film: only the full render waits for it
for _n in "$@"; do
  [ "$_n" = long ] || continue
  python3 $VP/readiness.py --check --film long "${_render[@]}" >> "$R/render.log" 2>&1 || { echo "FAILED readiness long (a remark deferred to this long has no gate, or its fix is not in the film; render/render.log)" | tee -a "$R/render.log" >&2; echo "FAILED_FILMS long" >> "$R/render.log"; exit 1; }
done

# lip_check: the finished film's voice against its lips, measured on the recording (2026-11-09: voice 46 ms late).
# LIP_CHECK=off skips it, logged (a film whose lips cannot be matched, e.g. zoomed in on every piece)
lips_ok() {
  if [ "${LIP_CHECK:-on}" = off ]; then echo "LIP_CHECK=off: lip_check skipped for $1" >> "$R/render.log"; return 0; fi
  python3 $VP/lip_check.py "edl_$1.json" "$2" >> "$R/render.log" 2>&1 || { echo "FAILED lip_check $1" >> "$R/render.log"; return 1; }
}
# music_check (long): the music heard under the voice, from assemble's own audio graph (Kamil 2026-11-14 "muzyka tech
# chyba w tle nie gra": the bed sat 48 dB under the voice). WORDS_CHECK=off does not reach it. MUSIC_CHECK=off = a film
# with no beds at all (no music, no effects: the voice alone), only with a waiver in the plan (Kamil 2026-12-15: "jak mamy
# tania muzyke robic to lepiej zeby jej nie bylo")
music_ok() {
  [ "$2" = long ] || return 0
  if [ "${MUSIC_CHECK:-on}" = off ]; then echo "MUSIC_CHECK=off: no beds, music_check + sfx_audible skipped for $1" >> "$R/render.log"; return 0; fi
  tl "check music $1"; python3 $VP/music_check.py "$R/$1/assemble.audio.args.json" >> "$R/render.log" 2>&1 || { echo "FAILED music_check $1" >> "$R/render.log"; return 1; }
  # the SFX heard in the long's mix (Kamil 2026-12-14 "na longu tez nie ma fx wogole": 3 % heard, median 51 dB under the voice)
  tl "check sfx $1"; $VP/.venv/bin/python $VP/sfx_audible.py "$R/$1" >> "$R/render.log" 2>&1 || { echo "FAILED sfx_audible $1" >> "$R/render.log"; return 1; }
}
# words_check: no word lost by the cut (plan text vs rough) or by the sound (rough vs film). Kamil 2026-11-08 "0:04 uciales
# moje gadanie ... juz ktorys raz". WORDS_CHECK=off skips it, logged (a quick preview render)
words_ok() {
  if [ "${WORDS_CHECK:-on}" = off ]; then echo "WORDS_CHECK=off: words_check skipped for $1" >> "$R/render.log"; return 0; fi
  tl "check words_cut $1"; python3 $VP/words_check.py cut "edl_$1.txt" "$R/$1/rough.mkv" >> "$R/render.log" 2>&1 || { echo "FAILED words_check cut $1" >> "$R/render.log"; return 1; }
  # a retake heard in the cut itself, utterance by utterance (retake_check.py): the source transcript can lose one of two
  # takes (2026-11-14 fragment at 1:00, Kamil "dwa razy powtorzenie ... zle obciete"). Dry run only: the final has its cut
  if [ "${DRY:-}" = 1 ]; then
    tl "check retake $1"; python3 $VP/retake_check.py "$R/$1/rough.mkv" "plan_$1.json" >> "$R/render.log" 2>&1 || { echo "FAILED retake_check $1" >> "$R/render.log"; return 1; }
  fi
  tl "check words_sound $1"; python3 $VP/words_check.py sound "$R/$1/rough.mkv" "$2" >> "$R/render.log" 2>&1 || { echo "FAILED words_check sound $1" >> "$R/render.log"; return 1; }
}
# sound_seen.py: sync, words, retake and music checks are not run again on the sound and cut they already passed (the
# 2026-11-15 long: 78 of 123 min in checks, the full render hearing again what the dry run had passed). The key holds the
# decoded sound, the cut, the words and the commit; only a dry run records (it runs all four), WORDS_CHECK=off carries nothing
sound_key() {
  SND=""; SAME=0
  [ "${WORDS_CHECK:-on}" = off ] && return 0
  SND=$(python3 $VP/sound_seen.py key . "$1" "$R/$1/rough.mkv" "$2" "$R/$1/assemble.audio.args.json" "$START_HEAD" 2>> "$R/render.log") || SND=""
  [ -n "$SND" ] && python3 $VP/sound_seen.py same . "$1" "$SND" >> "$R/render.log" 2>&1 && SAME=1
  return 0
}
sound_pass() {
  [ "${DRY:-}" = 1 ] && [ -n "$SND" ] && python3 $VP/sound_seen.py pass . "$1" "$SND" >> "$R/render.log" 2>&1
  return 0
}
# post_checks: the checks of a finished film run AT ONCE, each its own process (2026-12-08: after assemble they ran one after
# another on 1 of 32 cores, ffprobe of every frame alone 9+ min). The marks go to timeline.log in a fixed order before each
# starts; words + music stay one job (music_check reads what words passed). Every check runs to its end, all failures logged
post_checks() {
  local n=$1 f=$2 rc=0 p; local -a pids=()
  tl "check av $n"
  { python3 $VP/av_check.py "$R/$n/$f" --ref "$R/$n/rough.mkv" >> "$R/render.log" 2>&1 || { echo "FAILED av_check $n" >> "$R/render.log"; exit 1; }; } &
  pids+=($!)
  tl "check smooth $n"
  { $PY $VP/smooth_check.py "$R/$n/$f" >> "$R/render.log" 2>&1 || { echo "FAILED smooth_check $n" >> "$R/render.log"; exit 1; }; } &
  pids+=($!)
  tl "check switches $n"  # no layer cut in or out in one frame at a screen switch (the circle, a window: switches.py frames)
  { python3 $VP/switches.py frames "$R/$n/$f" "edl_$n.json" >> "$R/render.log" 2>&1 || { echo "FAILED switch_frames $n" >> "$R/render.log"; exit 1; }; } &
  pids+=($!)
  sound_key "$n" "$R/$n/$f"
  if [ "$SAME" != 1 ]; then
    tl "check sync $n"
    { python3 $VP/sync_check.py edl_$n.json "$R/$n/rough.mkv" >> "$R/render.log" 2>&1 || { echo "FAILED sync_check $n" >> "$R/render.log"; exit 1; }; } &
    pids+=($!)
  fi
  tl "check lips $n"
  { lips_ok "$n" "$R/$n/$f" || exit 1; } &
  pids+=($!)
  if [ "$SAME" != 1 ]; then { words_ok "$n" "$R/$n/$f" && music_ok "$n" "$form" || exit 1; } & pids+=($!); fi
  for p in "${pids[@]}"; do wait "$p" || rc=1; done
  [ $rc -eq 0 ] && [ "$SAME" != 1 ] && sound_pass "$n"
  return $rc
}
cd "$WORK" || { echo "run_v4: no work folder $WORK" >&2; exit 2; }
# timeline.log in the work folder: when each stage of each film started, so a film's hours are measured, not guessed
# (Kamil 2026-11-10 "ile czasu mniej zejdzie"; watch_render.py reads it for a stalled run too)
tl() { echo "$(date -Is) $*" >> timeline.log; }
# PREVIEW=1 with DRY=1: the dry film (the whole edit, small picture) pops up in review_player.py as soon as it is put
# together, while the checks run: Kamil watches, notes at the pause, the final waits for his notes (2026-11-15). A copy is
# served, so the checks and a next run never pull it from under the player. PREVIEW_RUN="" runs it in this shell's group.
preview() {
  [ "${DRY:-}" = 1 ] && [ "${PREVIEW:-}" = 1 ] || return 0
  cp "$R/$1/$2" "$R/$1/preview_$2" || return 0
  systemctl --user stop "vp-review-$1" 2>/dev/null
  local port=$((8791 + $(printf '%s' "$1" | cksum | cut -d' ' -f1) % 100))  # one port per film: several previews at once
  [ "$1" = long ] && port=8791
  ${PREVIEW_RUN-systemd-run --user --collect --quiet --unit vp-review-$1 -p RuntimeMaxSec=1d --working-directory=$PWD} python3 $VP/review_player.py . "$1" --video "$R/$1/preview_$2" --port "$port" >> "$R/review_$1.log" 2>&1 &
  echo "PREVIEW $1 http://127.0.0.1:$port/ (notes: review_notes_$1.json)" >> "$R/render.log"; return 0
}
tl run "${DRY:+dry }$*"
# the commit this run starts on: a dry run is a pass of THIS code, not of whatever HEAD is when it ends (dry_run.py pass)
# (empty when git cannot read it: dry_run.py pass then refuses the record, never falls back to the HEAD at the end)
START_HEAD=$(git -C "$VP" rev-parse HEAD 2>/dev/null)
# sound_seen keys on the commit: uncommitted edits to the checks would be skipped as "already passed" -> no key, all run
[ -n "$(git -C "$VP" status --porcelain -- '*.py' 2>/dev/null)" ] && START_HEAD=""
# the films are moved to OUT at the very end: a relative OUT counts from WORK (after the cd), so check it before 20 min of
# render (2026-11-05: a finished long failed on mv because OUT was relative to the caller's folder)
{ [ -d "$OUT" ] && [ -w "$OUT" ]; } || { echo "FAILED out: no writable folder $OUT seen from $WORK (a relative OUT counts from the work folder)" | tee -a "$R/render.log" >&2
  echo ALL_DONE >> "$R/render.log"; echo "FAILED_FILMS $*" >> "$R/render.log"; exit 2; }
# the long first: any other film of the recording only after Kamil accepted the long he watched (accept.py, ADR-0025)
for n in "$@"; do
  [ "$n" = long ] && continue
  python3 $VP/accept.py check . >> "$R/render.log" 2>&1 || { echo "FAILED accept: $n waits for the accepted long" >> "$R/render.log"
    echo ALL_DONE >> "$R/render.log"; echo "FAILED_FILMS $*" >> "$R/render.log"; exit 1; }
  break
done
# a gate switched off needs Kamil's words in every film's plan (waivers.py, ADR-0025): no off switch for this check.
# 2026-11-04 v5: LIP_CHECK=off on 5 shorts left only a log line
OFF=(); for g in LIP_CHECK WORDS_CHECK FILM_CHECK SCENE_CHECK RESEARCH_GATE MUSIC_CHECK; do [ "${!g:-on}" = off ] && OFF+=("${g,,}"); done
echo "SKIPPED_GATES: ${OFF[*]:-none}" >> "$R/render.log"
if [ ${#OFF[@]} -gt 0 ]; then
  for n in "$@"; do
    python3 $VP/waivers.py "plan_$n.json" "${OFF[@]}" >> "$R/render.log" 2>&1 || { echo "FAILED waivers $n (gates off: ${OFF[*]})" >> "$R/render.log"
      echo ALL_DONE >> "$R/render.log"; echo "FAILED_FILMS $*" >> "$R/render.log"; exit 1; }
  done
fi
# fail-fast for every film (ADR-0002): a failed step never renders a stale or unclamped EDL, the film gets no DONE
# scenes laid out in Chrome first: two pieces covering each other on screen (labels run together) stop the run, named.
# timeout: a hung Chrome must not hold the run without a log line. SCENE_CHECK=off (logged) only for a clash judged false
# no drawing ahead (Kamil 2026-12-14): pieces placed before their thought move onto their words before anything is checked;
# what the mover cannot place, film_check scene_map names and fails
for n in "$@"; do
  if grep -q '"scene_map"' "plan_$n.json" 2>/dev/null; then
    timeout "${ON_WORD_TIMEOUT:-300}" python3 $VP/scene_map.py "plan_$n.json" --on-word >> "$R/render.log" 2>&1 || {
      # the mover itself broke (it exits 0 when it only could not place a piece): a film is not built on a step that did not run
      echo "FAILED on_word $n (see above)" >> "$R/render.log"; echo ALL_DONE >> "$R/render.log"; echo "FAILED_FILMS $*" >> "$R/render.log"; exit 1; }
  fi
done
if [ -f gfx_specs.json ] && grep -q '"type": *"scene"' gfx_specs.json; then
  if [ "${SCENE_CHECK:-on}" = off ]; then echo "WARN scene_check off" >> "$R/render.log"
  else
    tl scene_check
    timeout "${SCENE_CHECK_TIMEOUT:-600}" node $VP/gfx/scene_check.mjs gfx_specs.json >> gfx.log 2>&1; rc=$?
    if [ $rc -ne 0 ]; then
      why="gfx.log: CLASH lines"; [ $rc -eq 124 ] && why="timeout ${SCENE_CHECK_TIMEOUT:-600} s, Chrome hung"
      echo "FAILED scene_check rc=$rc ($why)" >> "$R/render.log"; echo ALL_DONE >> "$R/render.log"; echo "FAILED_FILMS $*" >> "$R/render.log"; exit 1
    fi
  fi
fi
tl gfx
# a dry run draws draft cards (half size, coarser: the dry film is 640x360); the full render draws them again
if [ -f gfx_specs.json ] && ! GFX_DRAFT=$([ "${DRY:-}" = 1 ] && echo 1 || echo 0) node $VP/gfx/render.mjs gfx_specs.json gfx >> gfx.log 2>&1; then
  # graphics are shared by every film of the project: none renders with missing or stale cards
  echo "FAILED gfx (gfx.log)" >> "$R/render.log"; echo ALL_DONE >> "$R/render.log"; echo "FAILED_FILMS $*" >> "$R/render.log"; exit 1
fi
failed=""  # films with a FAILED step: the .otio below must not come from a stale long EDL; exit 1 at the end
for n in "$@"; do
  L="$R/critic_$n.log"; : > "$L"
  tl plan "$n"
  # ingest_check: the recording itself before any edit (doubled frames in motion < 20, sound present; scan cached by content).
  # 2026-12-08: the phone doubled ~8 % of the frames, found after 5 failed full 2K renders. No off switch: repair it once
  # the scan of a 35-min 2K recording took 159 s (2026-12-09); a hung probe or decoder stops the gate, named, not the night
  tl "check ingest $n"; timeout -k 30 "${INGEST_TIMEOUT:-3600}" $PY $VP/ingest_check.py gate . "$n" >> "$R/render.log" 2>&1; irc=$?
  [ $irc -eq 0 ] || { [ $irc -eq 124 ] || [ $irc -eq 137 ] && echo "FAILED ingest_check $n: TIMEOUT after ${INGEST_TIMEOUT:-3600} s" >> "$R/render.log" \
                       || echo "FAILED ingest_check $n (ingest_check.py repair)" >> "$R/render.log"; failed="$failed $n"; continue; }
  # mic pops (Kamil 2026-12-16 "czy jest bramka, co sprawdzi czy pluję do mikrofonu i to naprawi?"): a recording with more
  # than mic_repair.GATE_PER_HOUR pops needs plan "voice_clean": "repair" (assemble repairs and checks it again after)
  tl "check mic $n"; timeout -k 30 "${MIC_TIMEOUT:-3600}" $PY $VP/mic_repair.py --gate "plan_$n.json" >> "$R/render.log" 2>&1; mrc=$?
  [ $mrc -eq 0 ] || { [ $mrc -eq 124 ] || [ $mrc -eq 137 ] && echo "FAILED mic $n: TIMEOUT after ${MIC_TIMEOUT:-3600} s" >> "$R/render.log" \
                       || echo "FAILED mic $n (mic_repair.py --gate)" >> "$R/render.log"; failed="$failed $n"; continue; }
  # research_gate: research meant for this form must be in the film (done = a film_check item measures it) before a render.
  # Kamil 2026-11-08 "dlaczego nic nie weszlo!?" (0 of 24 Long items in the 2026-11-04 long). RESEARCH_GATE=off = logged
  form=$(python3 -c "import json,sys; print('shorts' if json.load(open(sys.argv[1])).get('vertical') else 'long')" "plan_$n.json" 2>/dev/null || echo long)
  if [ "${RESEARCH_GATE:-on}" = off ]; then echo "RESEARCH_GATE=off: research_gate skipped for $n ($form)" >> "$R/render.log"
  else python3 $VP/research_gate.py "$form" >> "$R/render.log" 2>&1 || { echo "FAILED research_gate $form $n" >> "$R/render.log"; failed="$failed $n"; continue; }
  fi
  # nothing skipped unseen (Kamil 2026-11-09): every feature of the code in style/capabilities.json, every design work item
  # in the ledger (else research_gate cannot see it); film_check long/short.capabilities then asks the film. No off switch:
  # RESEARCH_GATE=off does not reach these two (pg-review 2026-11-09); a feature is skipped per film in the plan, with a reason
  python3 $VP/capabilities.py check >> "$R/render.log" 2>&1 || { echo "FAILED capabilities map $n" >> "$R/render.log"; failed="$failed $n"; continue; }
  python3 $VP/design_ledger.py check >> "$R/render.log" 2>&1 || { echo "FAILED design_ledger $n" >> "$R/render.log"; failed="$failed $n"; continue; }
  # a failed build_edl (e.g. a typo in style/grammar.json) or face_track must not render a stale/unclamped edl_$n.json: no DONE for this film
  # solo or two people (kind.is_talk): measured once per recording, cached in content_kind.json; needs cv2, so the venv python
  $PY $VP/content_kind.py . plan_$n.json >> "$R/render.log" 2>&1 || { echo "FAILED content_kind $n" >> "$R/render.log"; failed="$failed $n"; continue; }
  $PY $VP/color_ref.py . plan_$n.json >> "$R/render.log" 2>&1 || { echo "FAILED color_ref $n" >> "$R/render.log"; failed="$failed $n"; continue; }
  python3 $VP/build_edl.py plan_$n.json >> "$R/render.log" 2>&1 || { echo "FAILED build_edl $n" >> "$R/render.log"; failed="$failed $n"; continue; }
  $PY $VP/face_track.py edl_$n.json >> "$L" 2>&1 || { echo "FAILED face_track $n" >> "$R/render.log"; failed="$failed $n"; continue; }
  for it in 1 2 3; do
    python3 $VP/critic.py plan_$n.json --fix > "$R/crit_tmp.log" 2>&1; cat "$R/crit_tmp.log" >> "$L"
    grep -q " FIX:" "$R/crit_tmp.log" || break
    echo "--- iteracja $it: przebudowa po poprawkach ---" >> "$L"
    python3 $VP/build_edl.py plan_$n.json >> "$R/render.log" 2>&1 || { echo "FAILED build_edl $n" >> "$R/render.log"; failed="$failed $n"; continue 2; }
    $PY $VP/face_track.py edl_$n.json >> "$L" 2>&1 || { echo "FAILED face_track $n" >> "$R/render.log"; failed="$failed $n"; continue 2; }
  done
  # the final EDL against edl_guard.py (ADR-0006) before the heavy steps: a refused value fails now, named, not after behind.py
  python3 $VP/edl_guard.py edl_$n.json >> "$R/render.log" 2>&1 || { echo "FAILED edl_guard $n" >> "$R/render.log"; failed="$failed $n"; continue; }
  # one soft switch between two screens, no face flash under a second (switches.py; Kamil 2026-12-14 "zostaja jakies czesci")
  python3 $VP/switches.py check "edl_$n.json" >> "$R/render.log" 2>&1 || { echo "FAILED switches $n" >> "$R/render.log"; failed="$failed $n"; continue; }
  # a word the cut keeps in two goes (edges.py C15: a false start whisper wrote into one word; Kamil 2026-12-14 at 2:51, 6:12)
  python3 $VP/edges.py --words "plan_$n.json" "edl_$n.json" >> "$R/render.log" 2>&1 || { echo "FAILED broken_words $n" >> "$R/render.log"; failed="$failed $n"; continue; }
  # no caption goes out and comes back inside its own words (a film without burned captions passes)
  python3 $VP/captions_continuity.py "edl_$n.json" >> "$R/render.log" 2>&1 || { echo "FAILED captions_continuity $n" >> "$R/render.log"; failed="$failed $n"; continue; }
  # source windows (source_window.py): each cited page recorded live with its marks; a clip of the same job is kept
  if grep -q '"srcwin"' "edl_$n.json"; then
    python3 $VP/source_window.py record "edl_$n.json" >> "$R/render.log" 2>&1 || { echo "FAILED source_window $n" >> "$R/render.log"; failed="$failed $n"; continue; }
  fi
  # privacy.ocr (privacy.py, NOTES_LOG 216): every picture and clip the film shows (captures on cards, pages, recordings, b-roll)
  # read by local OCR; readable client data stops the film (what counts: style/privacy.json, docs/PRIVACY.md). No off switch
  tl "check privacy $n"
  _prc=0; timeout "${PRIVACY_TIMEOUT:-2400}" python3 $VP/privacy.py check "plan_$n.json" >> "$R/render.log" 2>&1 || _prc=$?
  if [ "$_prc" != 0 ]; then
    _why="FAIL privacy.ocr in render.log"; [ "$_prc" = 124 ] && _why="TIMEOUT after ${PRIVACY_TIMEOUT:-2400} s (PRIVACY_TIMEOUT gives it longer)"
    echo "FAILED privacy_ocr $n rc=$_prc ($_why)" >> "$R/render.log"; failed="$failed $n"; continue
  fi
  # the checklist (style/checklist.json): every feature used or skipped in the plan with a reason; FILM_CHECK=off only for old
  # projects made before the checklist (logged), never to get a film out faster
  if [ "${FILM_CHECK:-on}" = off ]; then echo "WARN film_check off $n" >> "$R/render.log"
  else python3 $VP/film_check.py . "$n" >> "$L" 2>&1 || { echo "FAILED film_check $n ($L)" >> "$R/render.log"; failed="$failed $n"; continue; }
    # research used: a done ledger item's check (most are level "warn") must be OK in THIS film, not only exist in code
    # (Kamil 2026-11-08 "czy realnie wprowadziles nowe logiki??? sprawdzales to"); RESEARCH_GATE=off skips it too (logged above)
    if [ "${RESEARCH_GATE:-on}" != off ]; then
      python3 $VP/film_check.py . "$n" --json > "$R/fc_$n.json" 2>> "$L"
      python3 $VP/research_gate.py "$form" --report "$R/fc_$n.json" >> "$R/render.log" 2>&1 || { echo "FAILED research_used $form $n ($R/fc_$n.json)" >> "$R/render.log"; failed="$failed $n"; continue; }
    fi
    # soft items (checklist "level": "warn") pass, but they must be seen where the render is watched, not only in the critic log
    grep "^WARN" "$L" | sed "s/^/[$n] /" >> "$R/render.log" || true
  fi
  # the full render only after a small one of this film passed every check on this code (dry_run.py, ADR-0025): no off switch
  if [ "${DRY:-}" != 1 ]; then
    python3 $VP/dry_run.py need . "$n" >> "$R/render.log" 2>&1 || { echo "FAILED dry_run $n (run it with DRY=1 first)" >> "$R/render.log"; failed="$failed $n"; continue; }
  fi
  if [ "${MUSIC_CHECK:-on}" = off ]; then  # no beds: assemble mixes the voice alone (edl has no "music"); waiver checked above
    # written whole, then moved into place: a step that fails here leaves the EDL as it was and stops the film
    python3 -c "import json,os,sys; p=sys.argv[1]; e=json.load(open(p)); [e.pop(k, None) for k in ('music', 'sfx')]; json.dump(e, open(p + '.part', 'w'), ensure_ascii=False, indent=1); os.replace(p + '.part', p)" "edl_$n.json" >> "$R/render.log" 2>&1 \
      || { echo "FAILED voice_only $n (music and effects could not be taken out of edl_$n.json)" >> "$R/render.log"; failed="$failed $n"; continue; }
  else
    tl beds "$n"
    $PY $VP/music/make_beds.py edl_$n.json "$R/beds_$n" >> "$R/render.log" 2>&1 || { echo "FAILED make_beds $n" >> "$R/render.log"; failed="$failed $n"; continue; }
  fi
  # "behind" cards of THIS film (behind.py --edl): the speaker cut out on its final EDL (the gfx render above ran before the
  # critic's fixes); a card whose window did not change is skipped
  if [ -f gfx_specs.json ] && grep -q '"behind"' gfx_specs.json; then
    tl behind "$n"
    timeout 3600 $VP/matte/.venv/bin/python $VP/behind.py gfx_specs.json gfx --edl "edl_$n.json" >> "$R/render.log" 2>&1 || { echo "FAILED behind $n" >> "$R/render.log"; failed="$failed $n"; continue; }
    # what the cut-out hides (behind.py <id>.cover.json): text or a drawing behind the head must stay readable
    if [ "${FILM_CHECK:-on}" != off ]; then
      python3 $VP/film_check.py . "$n" --phase behind >> "$L" 2>&1 || { echo "FAILED film_check behind $n ($L)" >> "$R/render.log"; failed="$failed $n"; continue; }
    fi
  fi
  f=$(python3 -c "import json;print(json.load(open('edl_$n.json'))['out_name'])")
  # out_name comes from the plan (Syncthing): a bare file name only, never a path out of OUTDIR
  case "$f" in ""|*/*|.*) echo "FAILED out_name $n" >> "$R/render.log"; failed="$failed $n"; continue;; esac
  # the post-render checks read the plan too (words_check confirms a flag from it): read it now, not after the render
  # (2026-11-10: the long's [w0, w1, {"t1"}] keeps crashed words_check after 50 min of render)
  if [ "${WORDS_CHECK:-on}" != off ]; then
    python3 $VP/words_check.py plan "edl_$n.txt" >> "$R/render.log" 2>&1 || { echo "FAILED words_check plan $n" >> "$R/render.log"; failed="$failed $n"; continue; }
  fi
  rm -f "$R/$n/rough.mkv"
  # av_check: no voice dropped, sound in step with the cut before graphics (film 2026-11-04: 0.65 s lost in long + 4 shorts)
  # sync_check: every piece of the cut where build_edl timed its cards and subtitles (timeline.py; 2026-11-04: up to 287 ms off)
  # lip_check: the finished film's voice vs its lips, against the recording (Kamil 2026-11-09 "dalej long ma opoznienie":
  # voice 46 ms after the lips, max 65 ms, no other gate compared picture with sound)
  dry=(); [ "${DRY:-}" = 1 ] && dry=(--dry)
  # disk_room: free space for the cut before assemble; after a good run the segments of older runs leave the disk
  # (2026-11-23: dry7 of the long died on "No space left on device", render/long/segs = 40 GB of seven dry runs)
  python3 $VP/disk_room.py need edl_$n.json "$R/$n" >> "$R/render.log" 2>&1 || { echo "FAILED disk_room $n" >> "$R/render.log"; failed="$failed $n"; continue; }
  tl assemble "$n"
  if nice -n 15 python3 $VP/assemble.py edl_$n.json "$R/$n" "${dry[@]}" >> "$R/render.log" 2>&1 && tl checks "$n" && preview "$n" "$f" \
    && post_checks "$n" "$f" \
    && { [ "${DRY:-}" = 1 ] || { mv "$R/$n/$f" "$OUT/$f.part" && mv "$OUT/$f.part" "$OUT/$f"; }; }; then
    if [ "${DRY:-}" = 1 ]; then  # the small film is not a film: nothing goes to OUT, no stamp; the record opens the full render
      rm -f "$R/$n/$f"
      if python3 $VP/dry_run.py pass . "$n" "$START_HEAD" >> "$R/render.log" 2>&1; then echo "DRY_OK $n" >> "$R/render.log"
        python3 $VP/disk_room.py prune "$R/$n" >> "$R/render.log" 2>&1 || echo "WARN disk_room prune $n" >> "$R/render.log"
      else echo "FAILED dry_run pass $n" >> "$R/render.log"; failed="$failed $n"; fi
      continue
    fi
    echo "DONE $n" >> "$R/render.log"
    python3 $VP/disk_room.py prune "$R/$n" >> "$R/render.log" 2>&1 || echo "WARN disk_room prune $n" >> "$R/render.log"
    # manifest: the film names the pipeline commit that made it (film_check --out: out.manifest; Kamil 2026-11-08
    # "inne materialy tez nowe logiki robiles czy wszystko po starych poszlo??")
    python3 $VP/manifest.py stamp "$OUT" "$f" >> "$R/render.log" 2>&1 || { echo "FAILED manifest $n" >> "$R/render.log"; failed="$failed $n"; }
    # editing-grammar metric per render (ADR-0002); EDLs get overwritten
    python3 $VP/beatfx.py edl_$n.json >> "$R/beat_stats.log" 2>> "$R/render.log" || echo "WARN beat_stats $n" >> "$R/render.log"
  else
    echo "FAILED assemble $n" >> "$R/render.log"; failed="$failed $n"; continue
  fi
  echo "--- po renderze ---" >> "$L"; nice python3 $VP/critic.py plan_$n.json --video "$OUT/$f" >> "$L" 2>&1
done
# the Kdenlive project only from the long rendered in THIS run (never from a stale edl_long.json)
if [[ "${DRY:-}" != 1 && " $* " == *" long "* && " $failed " != *" long "* ]] && [ -f edl_long.json ]; then
  lf=$(python3 -c "import json;print(json.load(open('edl_long.json'))['out_name'])")
  # stamped like the film: film_check --out out.manifest asks every part of the out folder for its commit (2026-11-14
  # fragment test: "long_do_kdenlive.otio: no stamp" on every long since the Kdenlive project moved into OUT)
  if ! $PY $VP/to_otio.py edl_long.json "$OUT/${lf%.mp4}_do_kdenlive.otio" >> "$R/render.log" 2>&1; then
    echo "FAILED to_otio long" >> "$R/render.log"; failed="$failed long"
  elif ! python3 $VP/manifest.py stamp "$OUT" "${lf%.mp4}_do_kdenlive.otio" >> "$R/render.log" 2>&1; then
    echo "FAILED manifest long_do_kdenlive.otio" >> "$R/render.log"; failed="$failed long"
  fi
fi
tl end "${failed:+failed:$failed}"
echo ALL_DONE >> "$R/render.log"
# any failed film -> exit 1, so a render started from a terminal or a task sees it too (the panel also checks "DONE <film>")
[ -z "$failed" ] || { echo "FAILED_FILMS$failed" >> "$R/render.log"; exit 1; }
