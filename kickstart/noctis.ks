# Noctis installation, on top of the official Fedora 45 installer.
#
# %pre runs the assistant on its own console. Nothing is written to a disk before the
# confirmation phrase has been typed there. Storage, account and package commands come from
# the generated file included below.

%pre --interpreter=/usr/bin/bash --erroronfail --log=/tmp/noctis-pre.log
set -u
APP=/usr/share/noctis-installer/assistant/assistant.py
OUT=/tmp/noctis-include.ks
export LANG=C.UTF-8 LC_ALL=C.UTF-8
rm -f "$OUT"

answers=
for arg in $(< /proc/cmdline); do
  case "$arg" in noctis.answers=*) answers=${arg#noctis.answers=} ;; esac
done

if [ -n "$answers" ]; then
  # Unattended test mode: only when typed on the kernel command line.
  label=${answers%%:*} file=${answers#*:}
  mkdir -p /run/noctis-answers
  mount -o ro "/dev/disk/by-label/$label" /run/noctis-answers || exit 1
  python3 -BI "$APP" --answers "/run/noctis-answers/$file"
  status=$?
  umount /run/noctis-answers
  [ "$status" = 0 ] && exit 0
  exit 1
fi

vt=5
tty=/dev/tty$vt
previous=$(sed 's/^tty//' /sys/class/tty/tty0/active 2>/dev/null || echo 1)
chvt $vt
setfont -C $tty eurlatgr 2>/dev/null
kbd_mode -u -C $tty 2>/dev/null
# Keep kernel messages away from the interface.
printk=$(cat /proc/sys/kernel/printk)
echo "1 4 1 7" > /proc/sys/kernel/printk

TERM=linux python3 -BI "$APP" < $tty > $tty 2> /tmp/noctis-assistant.err
status=$?
echo "$printk" > /proc/sys/kernel/printk

if [ "$status" = 10 ]; then
  printf '\033c' > $tty
  echo "Aucune modification. Redémarrage…" > $tty
  systemctl --no-wall reboot
  sleep 60
fi
if [ "$status" != 0 ]; then
  {
    printf '\033c'
    echo "L'assistant s'est arrêté. Aucun disque n'a été modifié."
    echo
    cat /tmp/noctis-assistant.err
    echo
    echo "Entrée pour redémarrer."
  } > $tty
  read -r _ < $tty
  systemctl --no-wall reboot
  sleep 60
fi
printf '\033c' > $tty
chvt "$previous"
exit 0
%end

%include /tmp/noctis-include.ks

%post --nochroot --interpreter=/usr/bin/bash --erroronfail --log=/mnt/sysroot/root/noctis-payload.log
set -euo pipefail
ROOT=/mnt/sysroot
MEDIA=/run/install/repo/noctis
cd "$MEDIA"
sha256sum --strict -c payload.sha256
tar --zstd -xpf payload.tar.zst -C "$ROOT" --no-same-owner --keep-directory-symlink
install -D -m 0644 /tmp/noctis-choices.json "$ROOT/etc/noctis/install-choices.json"
%end

%post --interpreter=/usr/bin/bash --erroronfail --log=/root/noctis-post.log
/usr/lib/noctis/install/configure.sh
%end

%post --nochroot --interpreter=/usr/bin/bash
# The disk passphrase must not survive in a log or a copy of the configuration.
ROOT=/mnt/sysroot
rm -f /tmp/noctis-include.ks
for f in "$ROOT"/root/*-ks.cfg "$ROOT"/var/log/anaconda/*; do
  [ -f "$f" ] && sed -i -E 's/(--passphrase=)("[^"]*"|'"'"'[^'"'"']*'"'"'|[^ ]+)/\1REDACTED/g' "$f"
done
true
%end
