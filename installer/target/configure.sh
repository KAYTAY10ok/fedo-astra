#!/usr/bin/bash
# Final configuration of an installed system. Runs in the target (chroot) from %post, and can be
# run again later as root: what the user may have changed since the installation is kept.
#
# "must" steps stop the installation when they fail. The others are recorded in
# /var/lib/noctis/install-report.json, which `noctis doctor` reads.
set -uo pipefail
export PATH=/usr/sbin:/usr/bin LANG=C.UTF-8
CHOICES=/etc/noctis/install-choices.json
REPORT=/var/lib/noctis/install-report.json
DONE=/var/lib/noctis/install-done
install -d -m 0755 /etc/noctis /var/lib/noctis
results=()
if [[ ! -f "$DONE" && -f "$REPORT" ]]; then
  # Installed before this list existed: the report holds the steps that succeeded ("Services" then included both).
  jq -r '.steps[] | select(.status == "ok") | .step | if . == "Services" then ., "Services inactifs" else . end' \
    "$REPORT" > "$DONE"
fi

choice() { jq -r --arg k "$1" '.[$k] // empty | if type == "array" then join(" ") else tostring end' "$CHOICES"; }

step() {
  local level=$1 name=$2 status=ok
  shift 2
  echo "== $name"
  if ! "$@"; then
    status=failed
    echo "!! $name failed" >&2
    [[ "$level" == must ]] && { write_report "${results[@]}" "$name=failed"; exit 1; }
  fi
  results+=("$name=$status")
  [[ "$status" == failed ]] || is_done "$name" || echo "$name" >> "$DONE"
}

is_done() { grep -qxF -- "$1" "$DONE" 2>/dev/null; }

once() {
  # For initial preferences: a step that has already succeeded is never applied again.
  if is_done "$2"; then
    echo "== $2 (kept)"
    results+=("$2=ok")
  else
    step "$@"
  fi
}

write_report() {
  printf '%s\n' "$@" | jq -R 'split("=") | {step: .[0], status: .[1]}' \
    | jq -s --arg date "$(date -u +%FT%TZ)" '{date: $date, steps: .}' > "$REPORT"
}

has_unit() { systemctl list-unit-files "$1" --no-legend 2>/dev/null | grep -q .; }

enable_units() {
  local unit missing=0
  for unit in "$@"; do
    if has_unit "$unit"; then systemctl enable "$unit" || missing=1; else echo "absent: $unit"; fi
  done
  return $missing
}

trusted_keys() {
  # rpm must be able to verify updates from the first run, without a network key import.
  rpm --import /usr/share/noctis/keys/fedora-45.asc && rpm --import /usr/share/noctis/keys/copr-sdegler-hyprland.asc
}

signature_audit() {
  # Every installed package must carry a signature made by one of the two trusted keys.
  local allowed bad
  allowed=$(jq -r '.keys[].fingerprint' /usr/share/noctis/keys/trusted-keys.json | tr -d ' ' | tr 'A-F' 'a-f' \
    | sed -E 's/.*(.{16})$/\1/' | paste -sd'|')
  bad=$(rpm -qa --qf '%{NAME}\t%{NVRA}\t%|RSAHEADER?{%{RSAHEADER:pgpsig}}:{%|OPENPGP?{%{OPENPGP:pgpsig}}:{none}|}|\n' \
    | awk -F'\t' '$1 != "gpg-pubkey"' | grep -vE "($allowed)$" || true)
  if [[ -n "$bad" ]]; then
    echo "packages without a trusted signature:"; echo "$bad"
    return 1
  fi
}

services() {
  systemctl set-default graphical.target
  enable_units sddm.service NetworkManager.service firewalld.service bluetooth.service tuned.service tuned-ppd.service \
    fstrim.timer systemd-oomd.service auditd.service noctis-security.service noctis-security-late.service \
    noctis-killswitch.path snapper-cleanup.timer snapper-timeline.timer
}

automatic_updates() {
  # Only at installation: the owner may turn them off later, a new run must not undo that.
  enable_units dnf5-automatic.timer
}

idle_services() {
  # Analysis and server tools are installed, never started by themselves.
  local unit
  for unit in sshd.service clamav-freshclam.service postgresql.service mariadb.service avahi-daemon.service \
    avahi-daemon.socket cups-browsed.service ModemManager.service usbguard.service docker.service; do
    has_unit "$unit" && systemctl disable "$unit"
  done
  # passim announces firmware metadata on the local network; fwupd works without it.
  systemctl mask passim.service
  return 0
}

default_session() {
  # Hyprland is preselected on the login screen until somebody chooses another session.
  [[ -s /var/lib/sddm/state.conf ]] && return 0
  [[ -f /usr/share/wayland-sessions/hyprland.desktop ]] || return 1
  install -d -o sddm -g sddm -m 0750 /var/lib/sddm
  printf '[Last]\nSession=/usr/share/wayland-sessions/hyprland.desktop\n' > /var/lib/sddm/state.conf
  chown sddm:sddm /var/lib/sddm/state.conf && chmod 0600 /var/lib/sddm/state.conf && restorecon -RF /var/lib/sddm
}

edition() {
  # Chosen in the assistant, or active since: a later run must not go back to the first choice.
  local name
  name=$(sed -n 's/^EDITION=//p' /etc/noctis/edition.conf 2>/dev/null)
  name=${name:-$(choice edition)}
  /usr/libexec/noctis/noctis-helper-system edition-apply "${name:-standard}"
}

login_lockout() {
  # Slows down password guessing. The limits are in /etc/security/faillock.conf.
  authselect enable-feature with-faillock && authselect check
}

identity() {
  [[ -f /etc/noctis/branding.conf ]] || install -m 0644 /usr/share/noctis/branding/branding.conf /etc/noctis/branding.conf
  [[ -s /etc/noctis/defaults.json ]] \
    || jq '{graphics_profile, security_profile, boot_mode}' "$CHOICES" > /etc/noctis/defaults.json || return 1
  # The security helper keeps the current profile and the kill switch in this file.
  [[ -s /etc/noctis/security.conf ]] || printf 'PROFILE=%s\n' "$(choice security_profile)" > /etc/noctis/security.conf
  chmod 0644 /etc/noctis/*.json /etc/noctis/security.conf
}

user_files() {
  # The account was created before this payload existed, so /etc/skel is applied here.
  local name home uid gid wanted accounts=0
  wanted=$(choice user)
  while IFS=: read -r name _ uid gid _ home _; do
    ((uid >= 1000 && uid < 60000)) && [[ -d "$home" ]] || continue
    accounts=1
    # Already initialised: permissions, labels and container storage now belong to the user.
    [[ "$(stat -c %u "$home/.config/hypr/hyprland.lua" 2>/dev/null)" == "$uid" ]] && continue
    cp -rn --no-preserve=ownership /etc/skel/. "$home/"
    find "$home" -xdev -uid 0 -exec chown -h "$uid:$gid" {} +
    chmod 0700 "$home"
    command -v restorecon > /dev/null && restorecon -RF "$home"
    for group in libvirt wireshark; do getent group "$group" > /dev/null && usermod -aG "$group" "$name"; done
  done < /etc/passwd
  # Anaconda only logs a warning when it cannot create the account, and root is locked.
  if [[ -n "$wanted" ]] && ((accounts == 0)); then
    echo "the account $wanted was not created"
    return 1
  fi
}

selinux_labels() {
  grep -q '^SELINUX=enforcing' /etc/selinux/config || return 1
  local path paths=()
  for path in /etc/noctis /usr/share/noctis /usr/lib/noctis /usr/libexec/noctis /etc/yum.repos.d /var/lib/noctis \
    /etc/skel /usr/share/plymouth /usr/share/sddm; do
    [[ -e "$path" ]] && paths+=("$path")
  done
  if ! { cut -f1 /usr/share/noctis/payload.manifest | xargs -r -d '\n' restorecon -F && restorecon -RF "${paths[@]}"; }; then
    echo "labels are incomplete: a full relabel will run at the first start"
    touch /.autorelabel
  fi
}

plymouth_theme() {
  local theme=noctis-cinematic
  [[ "$(choice boot_mode)" == performance ]] && theme=noctis-minimal
  plymouth-set-default-theme "$theme"
}

esp_files() {
  # The shim and GRUB scriptlets ignore copy errors: a full EFI partition would leave truncated loaders.
  [[ -d /sys/firmware/efi ]] || return 0
  local package source file status=0
  for package in shim grub2; do
    source=$(printf '%s\n' /usr/lib/efi/"$package"/*/EFI | sort -V | tail -n 1)
    [[ -d "$source" ]] || continue
    while IFS= read -r file; do
      cmp "$source/$file" "/boot/efi/EFI/$file" || status=1
    done < <(cd "$source" && find . -type f -iname '*.efi')
  done
  ((status == 0)) || { echo "damaged loaders in the EFI partition:"; df -h /boot/efi; }
  return $status
}

bootloader() {
  if is_done "Chargeur d'amorçage"; then
    /usr/lib/noctis/install/boot.sh keep
  else
    /usr/lib/noctis/install/boot.sh "$(choice boot_mode)" "$(choice dual_boot)"
  fi
}

initramfs() {
  local kernel
  for kernel in /usr/lib/modules/*/; do
    dracut --force --quiet "/boot/initramfs-$(basename "$kernel").img" "$(basename "$kernel")" || return 1
  done
}

snapshots() {
  [[ "$(stat -f -c %T /)" == btrfs ]] || { echo "root is not btrfs, no snapshots"; return 0; }
  local name path
  for pair in root:/ home:/home; do
    name=${pair%%:*} path=${pair#*:}
    [[ -f "/etc/snapper/configs/$name" ]] || snapper --no-dbus -c "$name" create-config "$path" || return 1
  done
  snapper --no-dbus -c root set-config NUMBER_LIMIT=12 NUMBER_LIMIT_IMPORTANT=6 TIMELINE_CREATE=no || return 1
  snapper --no-dbus -c home set-config TIMELINE_CREATE=yes TIMELINE_LIMIT_HOURLY=6 TIMELINE_LIMIT_DAILY=7 \
    TIMELINE_LIMIT_WEEKLY=2 TIMELINE_LIMIT_MONTHLY=0 TIMELINE_LIMIT_YEARLY=0 NUMBER_LIMIT=10 || return 1
  snapper --no-dbus -c root create --description "Installation de Noctis" --cleanup-algorithm number --userdata important=yes
}

firewall() {
  [[ -f /etc/firewalld/zones/noctis.xml || -f /usr/lib/firewalld/zones/noctis.xml ]] || return 1
  firewall-offline-cmd --set-default-zone=noctis
}

step must "Clés de confiance" trusted_keys
step must "Identité et profils" identity
step must "Fichiers du compte" user_files
step must "Services" services
once must "Services inactifs" idle_services
step warn "Édition" edition
once warn "Mises à jour automatiques" automatic_updates
step warn "Session par défaut" default_session
step warn "Verrouillage après erreurs" login_lockout
once warn "Pare-feu" firewall
once warn "Thème de démarrage" plymouth_theme
step must "Partition EFI" esp_files
step must "Chargeur d'amorçage" bootloader
step must "Initramfs" initramfs
step must "Étiquettes SELinux" selinux_labels
step warn "Audit des signatures" signature_audit
once warn "Instantanés" snapshots
write_report "${results[@]}"
restorecon -F "$REPORT"
exit 0
