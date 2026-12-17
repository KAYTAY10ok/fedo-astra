#!/usr/bin/bash
# Configure GRUB: boot_mode (cinematic|performance) and dual boot (true|false).
# With "keep", the delay, the default entry and the search for other systems stay as they are.
# Replaced values are limited to the keys below; the previous file is kept once as .noctis-orig.
set -euo pipefail
MODE=${1:-cinematic}
DUAL=${2:-false}
FILE=/etc/default/grub
[[ -f "$FILE" ]] || { echo "$FILE is missing" >&2; exit 1; }
[[ -f "$FILE.noctis-orig" ]] || cp -p "$FILE" "$FILE.noctis-orig"

set_key() { sed -i "/^#\?$1=/d" "$FILE"; printf '%s=%s\n' "$1" "$2" >> "$FILE"; }

if [[ "$MODE" != keep ]]; then
  set_key GRUB_TIMEOUT "$([[ "$MODE" == performance ]] && echo 2 || echo 5)"
  set_key GRUB_TIMEOUT_STYLE menu
  set_key GRUB_DEFAULT saved
  set_key GRUB_DISABLE_OS_PROBER "$([[ "$DUAL" == true ]] && echo false || echo true)"
fi
# The first mode the firmware offers wins. "auto" alone gives 640x480 on many BIOS machines, too
# small for the theme.
set_key GRUB_GFXMODE 1920x1080,1600x900,1366x768,1280x720,1280x1024,1024x768,auto
set_key GRUB_GFXPAYLOAD_LINUX keep
sed -i '/^GRUB_TERMINAL_OUTPUT=/d' "$FILE"
if [[ -f /usr/share/noctis/grub/theme.txt ]]; then
  install -d /boot/grub2/themes/noctis
  cp -r /usr/share/noctis/grub/. /boot/grub2/themes/noctis/
  set_key GRUB_THEME /boot/grub2/themes/noctis/theme.txt
  set_key GRUB_TERMINAL_OUTPUT gfxterm
fi

# 42_noctis adds the firmware entry with its icon and its French title; Fedora's script would add a second one.
[[ ! -f /etc/grub.d/30_uefi-firmware || ! -x /etc/grub.d/42_noctis ]] || chmod -x /etc/grub.d/30_uefi-firmware

grub2-mkconfig -o /boot/grub2/grub.cfg
