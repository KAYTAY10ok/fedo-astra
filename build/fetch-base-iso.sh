#!/usr/bin/env bash
# Download the official Fedora Everything netinst ISO and verify it:
#   1. the CHECKSUM file is OpenPGP-signed by a Fedora release key (fedora.gpg)
#   2. the ISO matches the SHA-256 in that signed file
# Usage: fetch-base-iso.sh <release> <destdir>
set -euo pipefail
REL="${1:-45}"
DEST="${2:-/var/tmp/noctis/base}"
ARCH=x86_64
MIRROR="${NOCTIS_MIRROR:-https://dl.fedoraproject.org/pub/fedora/linux/releases}"
KEYS_URL="https://fedoraproject.org/fedora.gpg"
mkdir -p "$DEST"
cd "$DEST"

idx="$MIRROR/$REL/Everything/$ARCH/iso/"
listing=$(curl -fsSL "$idx")
iso=$(grep -o "Fedora-Everything-netinst-$ARCH-$REL-[0-9.]*\.iso" <<<"$listing" | sort -u | tail -1)
csum=$(grep -o "Fedora-Everything-$REL-[0-9.]*-$ARCH-CHECKSUM" <<<"$listing" | sort -u | tail -1)
[[ -n "$iso" && -n "$csum" ]] || { echo "cannot find ISO/CHECKSUM in $idx" >&2; exit 1; }
echo "ISO:      $iso"
echo "CHECKSUM: $csum"

curl -fsSL -o fedora.gpg "$KEYS_URL"
curl -fsSL -o "$csum" "$idx$csum"
if [[ ! -f "$iso" ]]; then
  curl -fL --retry 5 --retry-delay 5 -C - -o "$iso.part" "$idx$iso"
  mv "$iso.part" "$iso"
fi

export GNUPGHOME
GNUPGHOME=$(mktemp -d)
gpgv --keyring ./fedora.gpg "$csum" 2>&1 | tee checksum-signature.txt
grep -q "Good signature" checksum-signature.txt
sha256sum -c --ignore-missing "$csum" | tee iso-sha256-check.txt
grep -q ": OK" iso-sha256-check.txt
rm -rf "$GNUPGHOME"
ln -sf "$iso" base.iso
echo "VERIFIED $DEST/$iso"
