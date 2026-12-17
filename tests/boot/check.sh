#!/usr/bin/bash
# Static checks of boot/ and login/. Runs on Fedora, without root and without a virtual machine.
#   dnf install ShellCheck grub2-tools qt6-qtdeclarative-devel desktop-file-utils
#   tests/boot/check.sh
set -uo pipefail
cd "$(dirname "$0")/../.." || exit 1
failures=0
pass() { echo "ok    $1"; }
fail() { echo "FAIL  $1"; failures=$((failures + 1)); }
check() { # description command...
  local description=$1 output
  shift
  if output=$("$@" 2>&1); then pass "$description"; else fail "$description"; head -n 15 <<< "$output" | sed 's/^/        /'; fi
}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

# --- scripts -----------------------------------------------------------------------------------
check "shellcheck" shellcheck -s bash -e SC1090,SC1091,SC2016 boot/build.sh boot/rootfs/etc/grub.d/42_noctis \
  boot/rootfs/usr/libexec/noctis/noctis-boot-entry boot/rootfs/usr/lib/kernel/install.d/96-noctis-boot-entry.install \
  tests/boot/check.sh tests/boot/greeter.sh tests/boot/plymouth.sh

# --- GRUB theme --------------------------------------------------------------------------------
theme_is_complete() { # theme.txt
  local dir file font size status=0
  dir=$(dirname "$1")
  while read -r file; do
    if [[ "$file" == *\** ]]; then
      for size in nw n ne w c e sw s se; do
        [[ -s "$dir/${file/\*/$size}" ]] || { echo "missing ${file/\*/$size}"; status=1; }
      done
    else
      [[ -s "$dir/$file" ]] || { echo "missing $file"; status=1; }
    fi
  done < <(sed -nE 's/^ *(file|item_pixmap_style|selected_item_pixmap_style|scrollbar_thumb) *= *"([^"]+)".*/\2/p' "$1")
  for file in bar_n bar_c bar_s fill_c; do
    [[ -s "$dir/$file.png" ]] || { echo "missing $file.png"; status=1; }
  done
  # GRUB silently falls back to its default font when a name does not match.
  while read -r font; do
    grep -qazF "$font" boot/grub/noctis/*.pf2 boot/grub/noctis/f/*.pf2 || { echo "no pf2 is named $font"; status=1; }
  done < <(sed -nE 's/^ *([a-z_-]*font) *[=:] *"([^"]+)".*/\2/p' "$1" | sort -u)
  grep -q 'id = "brand"' "$1" || { echo "no label with the id \"brand\""; status=1; }
  return "$status"
}
for theme in boot/grub/noctis/theme.txt boot/grub/noctis/hidpi/theme.txt; do
  check "$theme: files and fonts" theme_is_complete "$theme"
done
icons_exist() {
  local class dir status=0
  for dir in boot/grub/noctis/icons boot/grub/noctis/hidpi/icons; do
    for class in fedora noctis noctis-performance windows linux gnu-linux recovery firmware uefi-firmware; do
      [[ -s "$dir/$class.png" ]] || { echo "$dir/$class.png"; status=1; }
    done
  done
  return "$status"
}
check "GRUB icons for every class" icons_exist
png_are_rgba8() { # GRUB and Plymouth only decode 8-bit, non-interlaced pictures
  local file header status=0
  while read -r file; do
    header=$(od -An -tu1 -j24 -N5 "$file" | xargs)
    [[ "$header" == "8 6 0 0 0" ]] || { echo "$file: $header"; status=1; }
  done < <(find boot -name '*.png')
  return "$status"
}
check "PNG are 8-bit RGBA, not interlaced" png_are_rgba8

# --- Ultra Performance entry, on a made-up /boot --------------------------------------------------
entry_matches() {
  local boot=$work/boot out
  mkdir -p "$boot/loader/entries" "$boot/grub2"
  printf 'title Old\nversion 6.1\nlinux /vmlinuz-6.1\ninitrd /initramfs-6.1.img\noptions root=UUID=1 ro\n' > "$boot/loader/entries/abc-6.1.0-1.conf"
  printf 'title New\nversion 6.10\nlinux /vmlinuz-6.10\ninitrd /initramfs-6.10.img $tuned_initrd\noptions root=UUID=1 ro rhgb quiet $tuned_params\n' > "$boot/loader/entries/abc-6.10.0-1.conf"
  printf 'title Rescue\nlinux /vmlinuz-0-rescue-abc\n' > "$boot/loader/entries/abc-0-rescue.conf"
  out=$(NOCTIS_BOOT=$boot bash boot/rootfs/usr/libexec/noctis/noctis-boot-entry print) || { echo "$out"; return 1; }
  echo "$out"
  grep -q 'linux (\$root)/vmlinuz-6.10 root=UUID=1 ro rhgb quiet \$tuned_params plymouth.enable=0 noctis.profile=performance$' <<< "$out" \
    && grep -q 'initrd (\$root)/initramfs-6.10.img \$noctis_initrd$' <<< "$out" \
    && grub2-script-check <(echo "$out")
}
if grub2-probe --target=device "$work" > /dev/null 2>&1; then
  check "Ultra Performance follows the newest BLS entry" entry_matches
else
  echo "skip  Ultra Performance entry: grub2-probe needs root"
fi

# --- Plymouth -----------------------------------------------------------------------------------
plymouth_theme() { # name
  local dir=boot/plymouth/$1 file status=0
  while read -r file; do
    [[ -s "$dir/$file" ]] || { echo "missing $file"; status=1; }
  done < <(sed -nE 's/.*Image\("([^"]+)"\).*/\1/p' "$dir/$1.script")
  grep -q "^ScriptFile=/usr/share/plymouth/themes/$1/$1.script\$" "$dir/$1.plymouth" || { echo "ScriptFile"; status=1; }
  grep -q '^BrandName=' "$dir/$1.plymouth" || { echo "BrandName"; status=1; }
  for file in SetDisplayPasswordFunction SetDisplayQuestionFunction SetDisplayNormalFunction SetDisplayMessageFunction SetSystemUpdateFunction; do
    grep -q "Plymouth.$file" "$dir/$1.script" || { echo "$file"; status=1; }
  done
  [[ "$(tr -cd '{' < "$dir/$1.script" | wc -c)" == "$(tr -cd '}' < "$dir/$1.script" | wc -c)" ]] || { echo "unbalanced braces"; status=1; }
  return "$status"
}
check "noctis-cinematic" plymouth_theme noctis-cinematic
check "noctis-minimal" plymouth_theme noctis-minimal

# --- SDDM ---------------------------------------------------------------------------------------
qmllint=$(command -v qmllint-qt6 || echo /usr/lib64/qt6/bin/qmllint)
qml_is_clean() {
  # SDDM injects its objects in the context, hence the unqualified names; items of a Repeater
  # have no static type.
  local output
  output=$("$qmllint" --unqualified disable --missing-property disable login/sddm/noctis/Main.qml login/sddm/noctis/components/*.qml tests/boot/greeter-harness.qml 2>&1)
  ! grep -E '^(Warning|Error)' <<< "$output"
}
check "qmllint" qml_is_clean
sddm_metadata() {
  local file=login/sddm/noctis/metadata.desktop
  grep -qx 'QtVersion=6' "$file" && grep -qx 'MainScript=Main.qml' "$file" && grep -qx 'ConfigFile=theme.conf' "$file" \
    && grep -qx 'Current=noctis' login/rootfs/etc/sddm.conf.d/10-noctis.conf
}
check "SDDM metadata and selection" sddm_metadata
options_exist() {
  local key status=0
  while read -r key; do
    grep -q "^$key=" login/sddm/noctis/theme.conf || { echo "$key is not in theme.conf"; status=1; }
  done < <(grep -ohE 'config\.[a-z]+Value\("[A-Za-z]+"\)' login/sddm/noctis/Main.qml | sed 's/.*"\(.*\)".*/\1/' | sort -u)
  return "$status"
}
check "every option of the theme is in theme.conf" options_exist

echo
if ((failures > 0)); then
  echo "$failures check(s) failed"
  exit 1
fi
echo "all checks passed"
