#!/usr/bin/bash
# Draw the login theme in a headless compositor and save screenshots. Nothing is logged in.
#   dnf install sddm sway grim qt6-qtdeclarative-devel
#   tests/boot/greeter.sh <wallpaper> <output directory> [1920x1080]
# Run as a normal user: sway refuses root.
set -euo pipefail
[[ $# -ge 2 ]] || { sed -n '2,5s/^# \{0,1\}//p' "$0"; exit 2; }
wallpaper=$(realpath "$1")
mkdir -p "$2"
output=$(realpath "$2")
size=${3:-1920x1080}
here=$(cd "$(dirname "$0")" && pwd)

# Fixed path: the harness knows it.
work=/tmp/sddmt
rm -rf "$work"
mkdir "$work"
pids=()
cleanup() {
  ((${#pids[@]} == 0)) || kill "${pids[@]}" 2> /dev/null || true
  rm -rf "$work"
}
trap cleanup EXIT
cp -r "$here/../../login/sddm/noctis" "$work/noctis"
cp "$wallpaper" "$work/wall.png"
cp "$here/../../branding/avatars/croissant.png" "$work/face.png"
printf '[General]\nbackground="%s"\n' "$work/wall.png" > "$work/noctis/theme.conf.user"
mkdir "$work/run"
chmod 700 "$work/run"
export XDG_RUNTIME_DIR=$work/run WLR_BACKENDS=headless WLR_LIBINPUT_NO_DEVICES=1 WLR_RENDERER=pixman
export LIBGL_ALWAYS_SOFTWARE=1 QT_FORCE_STDERR_LOGGING=1 QML_XHR_ALLOW_FILE_READ=1

printf 'output HEADLESS-1 mode %s\ndefault_border none\nseat * hide_cursor 1\n' "$size" > "$work/sway.conf"
sway -c "$work/sway.conf" > "$work/sway.log" 2>&1 &
pids+=($!)
for _ in {1..50}; do
  socket=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -name 'wayland-?' -printf '%f\n' | head -n 1)
  [[ -z "$socket" ]] || break
  sleep 0.1
done
export WAYLAND_DISPLAY=${socket:?sway did not start} QT_QPA_PLATFORM=wayland

sddm-greeter-qt6 --test-mode --theme "$work/noctis" > "$work/greeter.log" 2>&1 &
greeter=$!
sleep 4
grim "$output/sddm-greeter.png"
kill "$greeter"
grep -E 'Main\.qml:|components/.*\.qml:' "$work/greeter.log" && { echo "the greeter reported QML errors" >&2; exit 1; }

"$(command -v qml-qt6 || echo /usr/lib64/qt6/bin/qml)" "$here/greeter-harness.qml" -- "$work/noctis" > "$work/harness.log" 2>&1 &
harness=$!
last=
while [[ -d /proc/$harness ]]; do
  shot=$(grep -oE 'SHOT [a-z]+' "$work/harness.log" | tail -n 1 | cut -d' ' -f2 || true)
  if [[ -n "$shot" && "$shot" != "$last" ]]; then
    grim "$output/sddm-$shot.png"
    last=$shot
  fi
  sleep 0.1
done
grep -E 'ASSERT|\.qml:[0-9]+' "$work/harness.log" && { echo "the theme does not behave as expected" >&2; exit 1; }
grep -q DONE "$work/harness.log" || { cat "$work/harness.log" >&2; exit 1; }
echo "screenshots in $output"
