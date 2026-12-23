#!/usr/bin/env bash
# Build the offline package repository that is embedded in the full ISO.
# Every RPM must be signed by a key of installer/keys; the build stops at the first other one.
# Usage: build_offline_repo.sh <output dir>      (run as root on Fedora)
set -euo pipefail
OUT=${1:?output directory}
TOP=$(cd "$(dirname "$0")/.." && pwd)
REL=45
WORK=$(mktemp -d /var/tmp/noctis-repo.XXXXXX)
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/repos" "$WORK/root" "$WORK/rpmdb" "$OUT/packages"

sed "s#file:///usr/share/noctis/keys#file://$TOP/installer/keys#" \
  "$TOP/installer/repos/noctis-hyprland.repo" > "$WORK/repos/noctis-hyprland.repo"

dnf_args=(--installroot="$WORK/root" --use-host-config --releasever=$REL
  --setopt=reposdir=/usr/share/dnf5/repos.d,"$WORK/repos"
  --setopt=cachedir=/var/tmp/noctis-dnf-cache --setopt=max_parallel_downloads=10
  --repo=fedora --repo=updates --repo=noctis-hyprland)

mapfile -t wanted < <(grep -hvE '^\s*(#|$|-)' "$TOP"/packages/*.list | sed 's/#.*//' | awk 'NF{print $1}' | sort -u)
# Packages that Anaconda adds by itself, depending on the firmware, the language or the file systems.
wanted+=(authselect chrony grubby langpacks-core-fr langpacks-core-en langpacks-core-de langpacks-core-it
  langpacks-core-es langpacks-fonts-fr langpacks-fonts-en mdadm lvm2 device-mapper-multipath
  virt-what fedora-gpg-keys fedora-repos rpm dnf5 dracut-config-generic)
excluded=$(grep -hE '^-' "$TOP"/packages/*.list | sed 's/^-//' | paste -sd,)

# Reuse packages of a previous build: dnf checks their checksum before accepting them.
if compgen -G "$OUT/packages/*.rpm" > /dev/null; then
  dnf5 "${dnf_args[@]}" makecache > /dev/null 2>&1
  for repo in /var/tmp/noctis-dnf-cache/*/; do
    [[ -d "$repo/repodata" ]] || continue
    mkdir -p "$repo/packages"
    find "$OUT/packages" -name '*.rpm' -exec ln -f -t "$repo/packages" {} +
  done
fi
# --store resolves and downloads the exact transaction without running it.
dnf5 -y "${dnf_args[@]}" --exclude="$excluded" --setopt=keepcache=1 install --store="$WORK/transaction" "${wanted[@]}" \
  > "$OUT/resolve.log" 2>&1 || { tail -30 "$OUT/resolve.log" >&2; exit 1; }
rm -f "$OUT"/packages/*.rpm
find "$WORK/transaction" -name '*.rpm' -exec mv -t "$OUT/packages" {} +
# Editions replace some packages by others that exclude them: each one is resolved on its own.
edition_names() { # names of base, desktop and an edition, without those the edition removes
  grep -hvE '^\s*(#|$|-)' "$TOP"/packages/{base,desktop}.list "$1" | sed 's/#.*//' | awk 'NF{print $1}' \
    | grep -vxF -f <(sed -n 's/^-//p' "$1"; echo "#")
}
for list in "$TOP"/packages/editions/*.list; do
  mapfile -t names < <(edition_names "$list")
  dnf5 -y "${dnf_args[@]}" --exclude="$excluded,$(sed -n 's/^-//p' "$list" | paste -sd,)" --setopt=keepcache=1 \
    install --store="$WORK/edition" "${names[@]}" > "$OUT/resolve-edition.log" 2>&1 || { tail -30 "$OUT/resolve-edition.log" >&2; exit 1; }
  find "$WORK/edition" -name '*.rpm' -exec mv -n -t "$OUT/packages" {} +
  rm -rf "$WORK/edition"
done
[[ -n "$(find "$OUT/packages" -name '*.rpm' -print -quit)" ]] || { echo "no package downloaded" >&2; exit 1; }

rpmkeys --dbpath "$WORK/rpmdb" --import "$TOP"/installer/keys/*.asc
mkdir "$WORK/sig"
# One output file per batch: parallel writes to a shared file would mix lines.
find "$OUT/packages" -name '*.rpm' -print0 | xargs -0 -P8 -n50 sh -c \
  'db=$1 out=$2; shift 2; rpmkeys --dbpath "$db" --checksig "$@" > "$out/$$" || true' sh "$WORK/rpmdb" "$WORK/sig"
cat "$WORK"/sig/* | sort > "$OUT/signatures.txt"
bad=$(grep -vc 'digests signatures OK$' "$OUT/signatures.txt" || true)
total=$(find "$OUT/packages" -name '*.rpm' | wc -l)
checked=$(wc -l < "$OUT/signatures.txt")
if [[ "$bad" != 0 || "$checked" != "$total" ]]; then
  grep -v 'digests signatures OK$' "$OUT/signatures.txt" | head >&2
  echo "signature check failed: $bad bad, $checked checked, $total files" >&2
  exit 1
fi

# Group definitions (@core, ...) come from the official Fedora metadata.
comps=$(find /var/tmp/noctis-dnf-cache -path '*fedora-*/repodata/*comps*' | grep -v updates | head -1)
[[ -n "$comps" ]] || { echo "comps metadata not found" >&2; exit 1; }
case "$comps" in
  *.zst) zstd -dcq "$comps" ;; *.xz) xz -dc "$comps" ;; *.gz) gzip -dc "$comps" ;; *) cat "$comps" ;;
esac > "$WORK/comps.xml"
createrepo_c --quiet -g "$WORK/comps.xml" --revision "noctis-$REL" "$OUT"

# The repository must be self-sufficient for every combination offered by the assistant.
for extra in "" dev virt security office creative all editions/lite; do
  lists=("$TOP"/packages/base.list "$TOP"/packages/desktop.list) without=$excluded
  case "$extra" in "") ;; all) lists=("$TOP"/packages/*.list) ;; *) lists+=("$TOP/packages/$extra.list") ;; esac
  mapfile -t names < <(grep -hvE '^\s*(#|$|-)' "${lists[@]}" | sed 's/#.*//' | awk 'NF{print $1}')
  if [[ "$extra" == editions/* ]]; then
    mapfile -t names < <(edition_names "$TOP/packages/$extra.list")
    without+=",$(sed -n 's/^-//p' "$TOP/packages/$extra.list" | paste -sd,)"
  fi
  dnf5 --installroot="$WORK/closure" --releasever=$REL --setopt=reposdir="$WORK/none" --setopt=cachedir="$WORK/closure-cache" \
    --repofrompath=offline,"file://$OUT" --repo=offline --exclude="$without" --no-gpgchecks --assumeno install "${names[@]}" > "$WORK/closure.log" 2>&1 || true
  if ! grep -q 'Installing:' "$WORK/closure.log" || grep -qE 'Problem|No match|Skipping' "$WORK/closure.log"; then
    grep -E 'Problem|No match|nothing provides|Skipping' "$WORK/closure.log" | head >&2
    echo "offline repository incomplete for: base desktop $extra" >&2
    exit 1
  fi
  echo "closure ok: base desktop $extra ($(sed -n 's/^ *Installing: *//p' "$WORK/closure.log"))"
done
rm -rf /var/tmp/noctis-dnf-cache
echo "offline repository: $total packages, all signatures valid, $(du -sh "$OUT" | cut -f1)"
