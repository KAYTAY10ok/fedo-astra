#!/usr/bin/bash
# Runs as root inside an installed test VM: collects facts and writes them to the results disk.
# Usage (in the guest): sudo mount /dev/disk/by-label/NOCTISTEST /mnt && sudo bash /mnt/check.sh [label]
export LC_ALL=C.UTF-8
out=$(mktemp -d)/${1:-check}; mkdir -p "$out"
user=$(awk -F: '$3 >= 1000 && $3 < 60000 {print $1; exit}' /etc/passwd)
take() { local name=$1; shift; { echo "\$ $*"; "$@"; echo "rc=$?"; } > "$out/$name.txt" 2>&1; }
take os cat /etc/os-release
take kernel uname -a
take cmdline cat /proc/cmdline
take enforce sestatus
take failed systemctl --failed --no-legend --all
take user-failed systemctl --user -M "$user@" --failed --no-legend
take boot systemd-analyze time
take blame systemd-analyze blame --no-pager
take secureboot mokutil --sb-state
take disks lsblk -o NAME,SIZE,TYPE,FSTYPE,LABEL,MOUNTPOINTS
take luks sh -c 'for d in $(lsblk -rno PATH,FSTYPE | awk "\$2==\"crypto_LUKS\"{print \$1}"); do cryptsetup luksDump "$d" | head -40; done'
take mounts findmnt -t btrfs,ext4,vfat
take df df -h
take listen ss -tulpn
take firewall sh -c 'firewall-cmd --get-default-zone; firewall-cmd --list-all; nft list ruleset | head -200'
take enabled systemctl list-unit-files --state=enabled --no-legend
take timers systemctl list-timers --all --no-pager
take avc ausearch -m AVC,USER_AVC -ts boot
take journal journalctl -b -p warning --no-pager -o short-monotonic
take report cat /var/lib/noctis/install-report.json
take security-state cat /var/lib/noctis/security-state.json
take doctor noctis doctor --json
take doctor-user runuser -u "$user" -- noctis doctor
take status runuser -u "$user" -- noctis status
take snapper sh -c 'snapper list-configs; snapper -c root list; snapper -c home list'
take repos dnf5 repolist
take countme dnf5 --dump-main-config
take unsigned sh -c 'rpm -qa --qf "%{NVRA} %|OPENPGP?{%{OPENPGP:pgpsig}}:{none}|\n" | grep -v "^gpg-pubkey" | grep -ciE "none$"; rpm -qa | wc -l'
take secrets sh -c 'grep -rIlE "azur zebre|motdepasse1" /root /etc /var/log /boot /var/lib/noctis /tmp 2>/dev/null; echo "files above contain a test secret"'
take kickstart sh -c 'ls -la /root; grep -nE "passphrase|rootpw|user " /root/*.cfg | sed "s/password=[^ ]*/password=(hash)/"'
take grub sh -c 'cat /etc/default/grub; grep -nE "menuentry |set theme|source " /boot/grub2/grub.cfg; ls -R /boot/grub2/themes /boot/loader/entries'
take efi sh -c 'efibootmgr -v; find /boot/efi -maxdepth 3'
take plymouth plymouth-set-default-theme
take labels sh -c 'cut -f1 /usr/share/noctis/payload.manifest | xargs -d "\n" restorecon -nv 2>&1 | head -50'
take payload sh -c 'python3 - <<PY
import hashlib
bad = 0
for line in open("/usr/share/noctis/payload.manifest"):
    path, mode, digest = line.rstrip("\n").split("\t")[:3]
    try:
        data = open(path, "rb").read()
    except OSError as e:
        print("missing", path); bad += 1; continue
    if hashlib.sha256(data).hexdigest() != digest:
        print("changed", path); bad += 1
print("differences:", bad)
PY'
take memory free -m
take home ls -laR --ignore=.cache "/home/$user/.config"
cp /var/log/anaconda/ks-script-*.log /var/log/anaconda/anaconda.log "$out/" 2>/dev/null
tar -C "$(dirname "$out")" -cf /dev/disk/by-id/virtio-results "$(basename "$out")" && sync && echo "RESULTATS ECRITS"
