#!/bin/bash
# Runs the Noctis shell inside a headless compositor with mocked system services.
# Usage (as an unprivileged user):  session.sh <work-dir> [<shell-dir>]
# The session stays up until it is killed; control.sh talks to it.
set -u
here=$(cd "$(dirname "$0")" && pwd)
work=${1:?work directory}
shell=${2:-$(cd "$here/../../../desktop/shell" && pwd)}

if [ "$(id -u)" = 0 ]; then echo "refusing to run as root" >&2; exit 1; fi

mkdir -p "$work"/{home,bin,log,run}
# stop.sh ends every process of this session through its session id.
ps -o sid= -p $$ | tr -d ' ' >"$work/session-id"
chmod 700 "$work/run"
rm -rf "$work/shell"; cp -r "$shell" "$work/shell"
install -m755 "$here/../stub/noctis" "$work/bin/noctis"
for tool in "$here"/../stub/bin/*; do [ -e "$tool" ] && install -m755 "$tool" "$work/bin/"; done
[ -e "$work/home/.config/noctis/state.json" ] || python3 "$here/seed-home.py" "$work" "${NOCTIS_TEST_PROFILE:-mono}"

export HOME=$work/home XDG_RUNTIME_DIR=$work/run PATH=$work/bin:$PATH
export XDG_CONFIG_HOME=$HOME/.config XDG_STATE_HOME=$HOME/.local/state XDG_CACHE_HOME=$HOME/.cache XDG_DATA_HOME=$HOME/.local/share
export NOCTIS_PREFIX=$work/prefix
export LANG=fr_FR.UTF-8 LIBGL_ALWAYS_SOFTWARE=1 QT_QPA_PLATFORM=wayland QT_LOGGING_RULES="qt.qpa.*=false"
# The host may point PulseAudio clients at its own server (WSLg does).
export PULSE_SERVER=unix:$work/run/pulse/native
unset DISPLAY WAYLAND_DISPLAY HYPRLAND_INSTANCE_SIGNATURE

exec dbus-run-session -- bash "$here/inner.sh" "$work" "$here"
