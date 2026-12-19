#!/bin/bash
# install-units.sh: the repo's systemd user units and drop-ins as COPIES in ~/.config/systemd/user, then a self-check.
#   bash deploy/install-units.sh                 install + check; the LinkedIn timer keeps its state (on stays on, off stays off)
#   bash deploy/install-units.sh --enable-timer  the same, and turn the LinkedIn queue timer on (Kamil's decision)
#   bash deploy/install-units.sh --check         only the check (exit 1 = something to fix; prints what)
# The timer is never turned on by an install alone (pg-review 2026-12-09: re-installing the OOM drop-ins must not undo
# "queue off"); every post still needs its approval code either way. The crosspost check timer only reads (YouTube, the
# queue) and posts nothing: the install turns it on (Kamil 2026-12-19: the short-to-LinkedIn rule must run, not be remembered)
# Why copies (2026-12-09): ~/Dane is LUKS and is mounted after the user manager loads its units. The units were symlinks
# into ~/Dane, so after the 09.12 boot vp-linkedin-run-due.timer was "not found" and the queue stopped until a manual
# daemon-reload. A copied unit loads at boot; its ConditionPathExists skips a tick while ~/Dane is still locked.
# Re-run after every change of a file in deploy/ (the copy does not follow the repo).
set -u
D="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
U="${VP_UNIT_DIR:-$HOME/.config/systemd/user}"
SC="${VP_SYSTEMCTL:-systemctl}"
UNITS=(vp-linkedin-run-due.service vp-linkedin-run-due.timer vp-linkedin-failed.service vp-crosspost-check.service vp-crosspost-check.timer vp-crosspost-failed.service)
DROPINS=("vp-.service.d/10-heavy-slice.conf" "vp-.service.d/20-oom-victim.conf" "app-com.anthropic.Claude-.scope.d/95-oom-avoid.conf")

check() {
  local bad=0 f
  for f in "${UNITS[@]}" "${DROPINS[@]}"; do
    if [ -L "$U/$f" ]; then echo "FAIL units: $U/$f is a link (gone after a reboot while ~/Dane is locked): run install-units.sh"; bad=1
    elif [ ! -f "$U/$f" ]; then echo "FAIL units: $U/$f missing: run install-units.sh"; bad=1
    elif ! cmp -s "$D/$f" "$U/$f"; then echo "FAIL units: $U/$f differs from the repo: run install-units.sh"; bad=1
    fi
  done
  local timer="enabled and active"
  if ! $SC --user is-enabled --quiet vp-linkedin-run-due.timer 2>/dev/null; then
    timer="OFF (queue off; --enable-timer turns it on)"
  elif ! $SC --user is-active --quiet vp-linkedin-run-due.timer 2>/dev/null; then
    echo "FAIL units: vp-linkedin-run-due.timer enabled but not active: systemctl --user start vp-linkedin-run-due.timer"; bad=1
  fi
  if ! $SC --user is-active --quiet vp-crosspost-check.timer 2>/dev/null; then
    echo "FAIL units: vp-crosspost-check.timer not active (shorts without a LinkedIn post go unseen): run install-units.sh"; bad=1
  fi
  [ $bad -eq 0 ] && echo "units OK: ${#UNITS[@]} units + ${#DROPINS[@]} drop-ins are copies matching the repo, timer $timer"
  return $bad
}

[ "${1:-}" = --check ] && { check; exit $?; }
mkdir -p "$U"
for f in "${UNITS[@]}" "${DROPINS[@]}"; do
  mkdir -p "$(dirname "$U/$f")"
  # the new copy next to the old one, then renamed over it: a failed copy leaves the working unit in place, and mv replaces
  # a link itself (install onto a link would write through it into the repo)
  install -m 0644 "$D/$f" "$U/$f.new" || { rm -f "$U/$f.new"; echo "FAIL install $f (the unit in place is unchanged)"; exit 1; }
  mv -f -T "$U/$f.new" "$U/$f" || { echo "FAIL install $f"; exit 1; }
done
$SC --user daemon-reload || { echo "FAIL daemon-reload"; exit 1; }
$SC --user enable --now vp-crosspost-check.timer || { echo "FAIL enable vp-crosspost-check.timer"; exit 1; }
if [ "${1:-}" = --enable-timer ]; then
  $SC --user enable --now vp-linkedin-run-due.timer || { echo "FAIL enable timer"; exit 1; }
fi
check
