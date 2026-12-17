#!/usr/bin/bash
# Runs once as root inside the base image of noctis-sandbox, started by cloud-init from the seed
# disc mounted on /run/noctis. Arguments: NONCE PACKAGE...
# The serial console is read by noctis-sandbox --setup.
set -Eeuo pipefail

report() { printf 'NOCTIS-%s\n' "$*" >/dev/ttyS0; }
trap 'report "FAILED line $LINENO"; systemctl --no-block poweroff; exit 1' ERR

nonce=$1
shift
seed=/run/noctis

report "STEP Mise à jour de l'image…"
dnf -y --refresh upgrade >/dev/ttyS0 2>&1
report "STEP Installation des visionneuses…"
dnf -y --setopt=install_weak_deps=False install "$@" >/dev/ttyS0 2>&1
dnf clean all >/dev/null

report "STEP Configuration de la session…"
install -D -m 0644 "$seed/autologin.conf" /etc/systemd/system/getty@tty1.service.d/50-noctis.conf
install -D -m 0644 "$seed/session.sh" /usr/local/share/noctis/session.sh
install -D -m 0644 "$seed/menu.xml" /etc/xdg/labwc/menu.xml
install -D -m 0644 "$seed/mimeapps.list" /etc/xdg/mimeapps.list
if [[ -f $seed/policies.json ]]; then
    install -D -m 0644 "$seed/policies.json" /etc/firefox/policies/policies.json
fi
echo 'source /usr/local/share/noctis/session.sh' >/home/sandbox/.bash_profile
chown sandbox:sandbox /home/sandbox/.bash_profile
mkdir -p /fichiers
echo 'LABEL=NOCTIS_FILES /fichiers iso9660 ro,nosuid,nodev,noexec,nofail,x-systemd.device-timeout=10s 0 0' >>/etc/fstab

# Nothing listens, nothing waits for a network that is usually absent, nobody logs in remotely.
for unit in sshd.service sshd.socket NetworkManager-wait-online.service dnf5-makecache.timer fstrim.timer; do
    systemctl disable "$unit" 2>/dev/null || true
done
systemctl mask sshd.service >/dev/null 2>&1
systemctl set-default multi-user.target >/dev/null 2>&1
systemctl enable getty@tty1.service >/dev/null 2>&1
# The disposable machines have no serial port.
systemctl mask serial-getty@ttyS0.service >/dev/null 2>&1
rm -f /etc/ssh/ssh_host_*
touch /etc/cloud/cloud-init.disabled

if command -v restorecon >/dev/null; then
    restorecon -RF /etc /usr/local /home/sandbox /fichiers
fi
fstrim --all || true
sync
report "DONE $nonce"
systemctl --no-block poweroff
