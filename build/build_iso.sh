#!/usr/bin/env bash
# Build the Noctis installation image from the verified official Fedora netinst image.
# Usage: build_iso.sh [--repo DIR] [--base ISO] <output.iso>       (root, on Fedora 45)
#   --repo DIR   embed an offline repository made by build_offline_repo.sh (full edition)
set -euo pipefail
TOP=$(cd "$(dirname "$0")/.." && pwd)
BASE=/var/tmp/noctis/base/Fedora-Everything-netinst-x86_64-45-1.4.iso
REPO=
OUT=
while (($#)); do
  case "$1" in
    --repo) REPO=$2; shift 2 ;;
    --base) BASE=$2; shift 2 ;;
    *) OUT=$1; shift ;;
  esac
done
[[ -n "$OUT" ]] || { sed -n '2,5p' "$0"; exit 2; }
VOLID=NOCTIS-45
WORK=$(mktemp -d /var/tmp/noctis-iso.XXXXXX)
cleanup() { mountpoint -q "$WORK/stage2" && umount "$WORK/stage2"; mountpoint -q "$WORK/base" && umount "$WORK/base"; rm -rf "$WORK"; }
trap cleanup EXIT

# The base image must match the checksum of the signed Fedora CHECKSUM file.
checksum_file=$(ls "$(dirname "$BASE")"/*-CHECKSUM)
gpgv --keyring "$(dirname "$BASE")/fedora.gpg" "$checksum_file" 2>/dev/null || { echo "CHECKSUM: bad signature" >&2; exit 1; }
expected=$(sed -n "s/^SHA256 ($(basename "$BASE")) = //p" "$checksum_file")
[[ "$(sha256sum "$BASE" | cut -d' ' -f1)" == "$expected" ]] || { echo "base image: wrong SHA-256" >&2; exit 1; }
echo "base image verified: $(basename "$BASE")"

mkdir -p "$WORK"/{base,stage2,updates,noctis/packages}
mount -o loop,ro "$BASE" "$WORK/base"
mount -o loop,ro "$WORK/base/images/install.img" "$WORK/stage2"
python3 "$TOP/build/patch_anaconda.py" "$WORK/stage2" "$WORK/updates" "$TOP"
(cd "$WORK/updates" && find . -print0 | sort -z | cpio --null -o -H newc --owner=0:0 --quiet | gzip -9n) > "$WORK/updates.img"
umount "$WORK/stage2"; umount "$WORK/base"

python3 "$TOP/build/build_payload.py" "$WORK/noctis"
cp "$TOP"/packages/*.list "$WORK/noctis/packages/"
cp -r "$TOP/packages/editions" "$WORK/noctis/packages/"
if [[ -n "$REPO" ]]; then
  [[ -f "$REPO/repodata/repomd.xml" ]] || { echo "no repository in $REPO" >&2; exit 1; }
  mkdir "$WORK/noctis/repo"
  # Hard links keep the build from duplicating several GiB.
  cp -al "$REPO/packages" "$REPO/repodata" "$WORK/noctis/repo/" 2>/dev/null || cp -a "$REPO/packages" "$REPO/repodata" "$WORK/noctis/repo/"
  cp "$REPO/signatures.txt" "$WORK/noctis/"
fi
cp "$TOP/kickstart/noctis.ks" "$WORK/noctis.ks"
ksvalidator -v F45 "$WORK/noctis.ks"

rm -f "$OUT"
mkdir -p "$(dirname "$OUT")"
# The media check is not the default entry: Windows rewrites the partition table header of any key it sees (the
# backup header moves to the end of the key), which is harmless but makes that check fail.
mkksiso --ks "$WORK/noctis.ks" --updates "$WORK/updates.img" --add "$WORK/noctis" --volid "$VOLID" \
  --replace "Test this media & install Fedora 45" "Vérifier la clé, puis installer Noctis" \
  --replace "Install Fedora 45 in basic graphics mode" "Installer Noctis (affichage de base)" \
  --replace "Install Fedora 45" "Installer Noctis" \
  --replace "Rescue a Fedora system" "Réparer un système installé" \
  --replace 'set default="1"' 'set default="0"' \
  --replace "Troubleshooting -->" "Dépannage -->" --tmp /var/tmp "$BASE" "$OUT" > "$WORK/mkksiso.log" 2>&1 \
  || { tail -40 "$WORK/mkksiso.log" >&2; exit 1; }
(cd "$(dirname "$OUT")" && sha256sum "$(basename "$OUT")" > "$(basename "$OUT").sha256")
echo "built $OUT: $(stat -c %s "$OUT") bytes"
cat "$OUT.sha256"
