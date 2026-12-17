#!/bin/bash
# Second stage of session.sh, already inside a private session bus.
set -u
work=$1; here=$2
pids=()
trap 'kill "${pids[@]}" 2>/dev/null' EXIT INT TERM

# A private "system" bus carries the mocked NetworkManager, UPower, BlueZ and power profiles,
# so the real services of the host are never contacted.
dbus-daemon --session --nofork --nopidfile --address="unix:path=$work/run/fake_system_bus" >"$work/log/sysbus.log" 2>&1 & pids+=($!)
export DBUS_SYSTEM_BUS_ADDRESS="unix:path=$work/run/fake_system_bus"
sleep 0.5
if [ -z "${NOCTIS_TEST_BARE:-}" ]; then
  python3 "$here/mock-services.py" >"$work/log/mocks.log" 2>&1 & pids+=($!)
  pipewire >"$work/log/pipewire.log" 2>&1 & pids+=($!)
  sleep 0.5
  for _ in $(seq 100); do grep -q "mocks ready" "$work/log/mocks.log" && break; sleep 0.1; done
  wireplumber >"$work/log/wireplumber.log" 2>&1 & pids+=($!)
  pipewire-pulse >"$work/log/pipewire-pulse.log" 2>&1 & pids+=($!)
fi

cat >"$work/sway.conf" <<SWAY
output HEADLESS-1 resolution ${NOCTIS_TEST_MODE:-1920x1080} position 0 0
output HEADLESS-1 bg $work/wallpaper.png fill
default_border none
font pango:JetBrains Mono 10
focus_follows_mouse no
for_window [app_id=".*"] floating enable
SWAY
export WLR_BACKENDS=headless WLR_RENDERER=pixman WLR_LIBINPUT_NO_DEVICES=1
sway -c "$work/sway.conf" >"$work/log/sway.log" 2>&1 & pids+=($!)
for _ in $(seq 50); do
  sock=$(ls "$XDG_RUNTIME_DIR" | grep -E '^wayland-[0-9]+$' | head -1)
  [ -n "$sock" ] && break; sleep 0.1
done
[ -n "$sock" ] || { echo "compositor did not start" >&2; exit 1; }
export WAYLAND_DISPLAY=$sock
export SWAYSOCK=$(ls "$XDG_RUNTIME_DIR"/sway-ipc.*.sock | head -1)

mode=${NOCTIS_TEST_MODE:-1920x1080}
python3 "$here/pointer.py" serve "$work/run/pointer.sock" "${mode%x*}" "${mode#*x}" >"$work/log/pointer.log" 2>&1 & pids+=($!)

# Holds one virtual keyboard open: without it the seat loses its keyboard, and the shell its
# focus, every time a later wtype call ends.
wtype -s 2000000000 >"$work/log/keyboard.log" 2>&1 & pids+=($!)

if [ -z "${NOCTIS_TEST_BARE:-}" ]; then
  export HYPRLAND_INSTANCE_SIGNATURE=noctis_test
  python3 "$here/hyprland-mock.py" "$work" >"$work/log/hyprmock.log" 2>&1 & pids+=($!)
  sleep 0.5
fi

env | grep -E '^(HOME|XDG_|PATH|NOCTIS_|LANG|LIBGL|QT_|WAYLAND|SWAYSOCK|HYPRLAND|DBUS_|PULSE_)' | sed "s/^/export /; s/=\(.*\)/='\1'/" >"$work/env.sh"

if [ -z "${NOCTIS_TEST_BARE:-}" ]; then bash "$here/clients.sh" "$work" >"$work/log/clients.log" 2>&1; fi

qs -p "$work/shell" >"$work/log/qs.log" 2>&1 & pids+=($!)
wait $!
echo "qs exited with $?" >>"$work/log/qs.log"
wait
