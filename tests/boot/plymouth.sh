#!/usr/bin/bash
# Run the Plymouth themes with a real plymouthd in a small virtme-ng guest and save screenshots
# of the virtual graphics card: progress, passphrase, refused passphrase, caps lock, question.
#   dnf install virtme-ng qemu-system-x86-core socat ImageMagick plymouth plymouth-plugin-script plymouth-plugin-label kernel-core
#   tests/boot/plymouth.sh <output directory> 1920x1080 "noctis-cinematic boot" "noctis-minimal shutdown"...
# Modes: boot shutdown reboot updates system-upgrade firmware-upgrade. Needs root and /dev/kvm.
set -euo pipefail

guest() {
  local share=$1 theme mode name prompt="Please enter passphrase for disk Samsung SSD 990 PRO (luks-8f2c41d0):"
  ask() { # shot NAME | keys K1 K2...
    echo "$*" > "$share/request.new"
    mv "$share/request.new" "$share/request"
    for _ in {1..200}; do [[ -f "$share/done" ]] && break; sleep 0.1; done
    rm -f "$share/done"
  }
  set +e
  modprobe virtio-gpu
  mkdir -p /run/udev /run/plymouth /usr/share/plymouth/themes
  /usr/lib/systemd/systemd-udevd --daemon
  udevadm trigger
  udevadm settle -t 8
  cp -r "$share"/themes/noctis-* /usr/share/plymouth/themes/
  # As in an initramfs: no Pango, one font, C.UTF-8.
  rm -f /usr/lib64/plymouth/label-pango.so
  ln -sf "$(fc-match -f '%{file}')" /usr/share/fonts/Plymouth.ttf
  export LC_ALL=C.UTF-8
  while read -r theme mode; do
    name=$theme-$mode
    echo "== $name"
    printf '[Daemon]\nTheme=%s\nShowDelay=0\n' "$theme" > /etc/plymouth/plymouthd.conf
    plymouthd --mode="$mode" --pid-file=/tmp/plymouth.pid --tty=/dev/tty1 \
      --kernel-command-line="rhgb quiet splash plymouth.ignore-serial-consoles plymouth.debug=file:/tmp/plymouth.log"
    timeout 5 plymouth show-splash
    sleep 1.5
    timeout 2 plymouth update --status="NetworkManager.service"
    timeout 2 plymouth system-update --progress=42
    sleep 2
    ask shot "$name-progress"
    if [[ "$mode" == boot ]]; then
      timeout 2 plymouth display-message --text="Vérification du système de fichiers"
      timeout 40 plymouth ask-for-password --prompt="$prompt" > /tmp/answer &
      sleep 1
      ask shot "$name-prompt"
      timeout 2 plymouth hide-message --text="Vérification du système de fichiers"
      ask keys s e c r e t
      sleep 1
      ask shot "$name-typed"
      ask keys ret
      sleep 1
      [[ "$(< /tmp/answer)" == secret ]] && echo "passphrase received" || echo "ERROR: passphrase not received"
      timeout 40 plymouth ask-for-password --prompt="$prompt" > /tmp/answer &
      sleep 1
      ask shot "$name-refused"
      ask keys caps_lock
      sleep 2
      ask shot "$name-capslock"
      ask keys caps_lock ret
      sleep 1
      timeout 40 plymouth ask-question --prompt="Nom de la machine" > /tmp/answer &
      sleep 1
      ask keys n o c t i s
      sleep 2
      ask shot "$name-question"
      ask keys ret
      sleep 1
      [[ "$(< /tmp/answer)" == noctis ]] && echo "answer received" || echo "ERROR: answer not received"
    fi
    timeout 5 plymouth quit
    sleep 0.5
    pgrep -x plymouthd > /dev/null && { echo "ERROR: plymouthd did not quit"; pkill -9 -x plymouthd; }
    grep -iE 'script.*error|could not load image' /tmp/plymouth.log | head -n 5 | sed 's/^/ERROR: /'
    rm -f /tmp/plymouth.log
  done < "$share/list"
  echo finished
  sync
}

if [[ "${1:-}" == --guest ]]; then
  guest "$2" > "$2/log" 2>&1
  exit
fi

[[ $# -ge 3 && "$2" == *x* ]] || { sed -n '2,6s/^# \{0,1\}//p' "$0"; exit 2; }
mkdir -p "$1"
output=$(realpath "$1")
size=$2
shift 2
here=$(cd "$(dirname "$0")" && pwd)
kernel=$(find /usr/lib/modules -maxdepth 2 -name vmlinuz | sort -V | tail -n 1)
[[ -n "$kernel" ]] || { echo "no kernel in /usr/lib/modules" >&2; exit 1; }
share=$(mktemp -d /root/noctis-plymouth.XXXX)
trap 'rm -rf "$share"' EXIT
cp "$here/plymouth.sh" "$share/"
cp -r "$here/../../boot/plymouth" "$share/themes"
printf '%s\n' "$@" > "$share/list"

timeout 300 vng -r "$kernel" --disable-microvm --overlay-rwdir=/var --overlay-rwdir=/etc --overlay-rwdir=/usr --rwdir="$share" \
  --user root --cpus 4 --memory 2G \
  --qemu-opts="-device virtio-gpu-pci,xres=${size%x*},yres=${size#*x} -monitor unix:$share/monitor,server,nowait" \
  -- bash "$share/plymouth.sh" --guest "$share" > "$share/vng.log" 2>&1 &
vm=$!
# One connection for the whole run: reconnecting for every key loses some of them.
for _ in {1..100}; do [[ -S "$share/monitor" ]] && break; sleep 0.1; done
mkfifo "$share/monitor.in"
socat -u "open:$share/monitor.in,rdonly" "unix-connect:$share/monitor" > /dev/null 2>&1 &
exec 3> "$share/monitor.in"
monitor() { echo "$1" >&3 || true; sleep 0.25; }
trap '' PIPE
while kill -0 "$vm" 2> /dev/null; do
  if [[ -f "$share/request" ]]; then
    read -r kind arguments < "$share/request"
    rm -f "$share/request"
    case $kind in
      shot)
        monitor "screendump $share/$arguments.ppm"
        sleep 0.4
        ;;
      keys)
        for key in $arguments; do monitor "sendkey $key"; done
        ;;
    esac
    touch "$share/done"
  fi
  sleep 0.1
done
wait "$vm" || true
exec 3>&-
for picture in "$share"/*.ppm; do
  [[ -f "$picture" ]] && magick "$picture" "$output/plymouth-$(basename "$picture" .ppm).png"
done
cat "$share/log" 2> /dev/null || { tail -n 20 "$share/vng.log" >&2; exit 1; }
grep -q '^finished' "$share/log" && ! grep -q '^ERROR' "$share/log"
