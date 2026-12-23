#!/usr/bin/env bash
# Sign the package and make the update repository. Needs rpm-sign, createrepo_c and gnupg2.
# Usage: make_repo.sh <package.rpm> <output dir>
# The private key is read from the variable NOCTIS_SIGNING_KEY (armoured) and only lives in a
# temporary keyring. It must match installer/keys/noctis-packages.asc, the key machines trust.
set -euo pipefail
TOP=$(cd "$(dirname "$0")/.." && pwd)
PACKAGE=${1:?usage: make_repo.sh <package.rpm> <output dir>}
OUT=${2:?usage: make_repo.sh <package.rpm> <output dir>}
PUBLIC=$TOP/installer/keys/noctis-packages.asc
[[ -n "${NOCTIS_SIGNING_KEY:-}" ]] || { echo "NOCTIS_SIGNING_KEY is empty" >&2; exit 1; }
[[ -f "$PUBLIC" ]] || { echo "no public key: run packaging/make-signing-key.sh first" >&2; exit 1; }

GNUPGHOME=$(mktemp -d)
export GNUPGHOME
trap 'gpgconf --kill all 2> /dev/null || true; rm -rf "$GNUPGHOME"' EXIT
gpg --batch --quiet --import <<< "$NOCTIS_SIGNING_KEY"
unset NOCTIS_SIGNING_KEY
fingerprint() { gpg --batch --with-colons "$@" 2> /dev/null | awk -F: '$1 == "fpr" { print $10; exit }'; }
private=$(fingerprint --list-secret-keys)
public=$(fingerprint --show-keys "$PUBLIC")
[[ -n "$private" && "$private" == "$public" ]] || { echo "the private key does not match $PUBLIC" >&2; exit 1; }

folder=$OUT/fedora-45
mkdir -p "$folder"
cp "$PACKAGE" "$folder/"
signed=$folder/$(basename "$PACKAGE")
rpmsign --define "_openpgp_sign_id $private" --define "_gpg_name $private" --addsign "$signed" > /dev/null

# Check with the public key alone, in an empty database, exactly what a machine will check.
database=$(mktemp -d)
rpmkeys --dbpath "$database" --import "$PUBLIC"
rpmkeys --dbpath "$database" --define '_pkgverify_level signature' --checksig "$signed"
rm -rf "$database"
createrepo_c --quiet "$folder"
cp "$PUBLIC" "$OUT/noctis-packages.asc"
echo "$folder: $(basename "$signed"), key $public"
