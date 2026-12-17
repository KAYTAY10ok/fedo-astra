#!/bin/bash
# Opens every surface of the shell in a headless compositor and fails on any QML warning.
# Usage (unprivileged user, Fedora with sway, quickshell, foot, grim, wtype, python3-dbusmock):
#   tests/shell/smoke.sh [<directory for screenshots>]
# Variables: NOCTIS_TEST_PROFILE (mono), NOCTIS_TEST_MODE (1920x1080), NOCTIS_TEST_BARE=1 (no mocked services).
set -u
here=$(cd "$(dirname "$0")" && pwd)
shots=${1:-}
work=$(mktemp -d "${TMPDIR:-/tmp}/noctis-shell.XXXXXX")
control() { bash "$here/harness/control.sh" "$work" "$@"; }
finish() { bash "$here/harness/stop.sh" "$work"; rm -rf "${work:?}"; }
trap finish EXIT

setsid bash "$here/harness/session.sh" "$work" >"$work.out" 2>&1 &
for _ in $(seq 160); do grep -qa 'Configuration Loaded' "$work/log/qs.log" 2>/dev/null && break; sleep 0.25; done
rm -f "$work.out"
if ! grep -qa 'Configuration Loaded' "$work/log/qs.log"; then
  echo "the shell did not start:"; tail -20 "$work/log/qs.log"; exit 1
fi
sleep 2

failed=0
step() {
  local name=$1; shift
  if ! control ipc "$@" >"$work/log/ipc.log" 2>&1 || grep -q 'not found\|No running' "$work/log/ipc.log"; then
    echo "FAIL  $*: $(head -1 "$work/log/ipc.log")"; failed=1
  fi
  sleep 1.2
  if [ -n "$shots" ]; then mkdir -p "$shots"; control shot "$shots/$name.png"; fi
}

for target in dashboard launcher clipboard wallpapers overview power security notifications; do
  step "$target" "$target" toggle; control ipc "$target" toggle >/dev/null 2>&1; sleep 0.5
done
for panel in menu quick network bluetooth audio battery media; do
  step "panel-$panel" panel toggle "$panel"; control ipc panel toggle "$panel" >/dev/null 2>&1; sleep 0.5
done
step bar-hidden bar toggle; control ipc bar toggle >/dev/null
step dock-hidden dock toggle; control ipc dock toggle >/dev/null
step controlcenter controlcenter open profiles; control ipc controlcenter close >/dev/null; sleep 0.5
step widgets widgets edit; control key -k Escape; sleep 0.5
step welcome welcome open

# Not ours: partial UPower mock, and the toplevel mapping protocol that only Hyprland offers.
ignore='dbus\.properties|toplevel-mapping|propertyCache'
# Without any service Quickshell itself reports each absent one, once.
[ -n "${NOCTIS_TEST_BARE:-}" ] && ignore="$ignore|quickshell\.(network|bluetooth|dbus|service|hyprland)|HYPRLAND_INSTANCE_SIGNATURE"
if grep -aE 'WARN|ERROR|CRITICAL|exited' "$work/log/qs.log" | grep -avE "$ignore" | sort | uniq -c | grep . ; then failed=1; fi
[ "$failed" = 0 ] && echo "shell smoke test passed (${NOCTIS_TEST_PROFILE:-mono}, ${NOCTIS_TEST_MODE:-1920x1080})"
exit "$failed"
