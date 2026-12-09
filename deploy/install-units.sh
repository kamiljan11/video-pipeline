#!/bin/bash
# install-units.sh: the repo's systemd user units and drop-ins as COPIES in ~/.config/systemd/user, then a self-check.
#   bash deploy/install-units.sh          install + enable the LinkedIn timer + check
#   bash deploy/install-units.sh --check  only the check (exit 1 = something to fix; prints what)
# Why copies (2026-12-09): ~/Dane is LUKS and is mounted after the user manager loads its units. The units were symlinks
# into ~/Dane, so after the 09.12 boot vp-linkedin-run-due.timer was "not found" and the queue stopped until a manual
# daemon-reload. A copied unit loads at boot; its ConditionPathExists skips a tick while ~/Dane is still locked.
# Re-run after every change of a file in deploy/ (the copy does not follow the repo).
set -u
D="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
U="${VP_UNIT_DIR:-$HOME/.config/systemd/user}"
SC="${VP_SYSTEMCTL:-systemctl}"
UNITS=(vp-linkedin-run-due.service vp-linkedin-run-due.timer vp-linkedin-failed.service)
DROPINS=("vp-.service.d/10-heavy-slice.conf" "vp-.service.d/20-oom-victim.conf" "app-com.anthropic.Claude-.scope.d/95-oom-avoid.conf")

check() {
  local bad=0 f
  for f in "${UNITS[@]}" "${DROPINS[@]}"; do
    if [ -L "$U/$f" ]; then echo "FAIL units: $U/$f is a link (gone after a reboot while ~/Dane is locked): run install-units.sh"; bad=1
    elif [ ! -f "$U/$f" ]; then echo "FAIL units: $U/$f missing: run install-units.sh"; bad=1
    elif ! cmp -s "$D/$f" "$U/$f"; then echo "FAIL units: $U/$f differs from the repo: run install-units.sh"; bad=1
    fi
  done
  if ! $SC --user is-enabled --quiet vp-linkedin-run-due.timer 2>/dev/null; then echo "FAIL units: vp-linkedin-run-due.timer not enabled"; bad=1; fi
  if ! $SC --user is-active --quiet vp-linkedin-run-due.timer 2>/dev/null; then echo "FAIL units: vp-linkedin-run-due.timer not active"; bad=1; fi
  [ $bad -eq 0 ] && echo "units OK: ${#UNITS[@]} units + ${#DROPINS[@]} drop-ins are copies matching the repo, timer enabled and active"
  return $bad
}

[ "${1:-}" = --check ] && { check; exit $?; }
mkdir -p "$U"
for f in "${UNITS[@]}" "${DROPINS[@]}"; do
  mkdir -p "$(dirname "$U/$f")"
  rm -f "$U/$f"  # a link first: install would write through it into the repo
  install -m 0644 "$D/$f" "$U/$f" || { echo "FAIL install $f"; exit 1; }
done
$SC --user daemon-reload || { echo "FAIL daemon-reload"; exit 1; }
$SC --user enable --now vp-linkedin-run-due.timer || { echo "FAIL enable timer"; exit 1; }
check
