#!/usr/bin/env bash
# Crée la clé qui signe les mises à jour. À lancer une seule fois, sur votre ordinateur (Linux ou WSL).
# La clé publique va dans le dépôt Git ; la clé privée n'y va jamais.
#
#   bash packaging/make-signing-key.sh
#
# Si « gh » est connecté, la clé privée est enregistrée comme secret du dépôt (NOCTIS_SIGNING_KEY).
set -euo pipefail
umask 077
TOP=$(cd "$(dirname "$0")/.." && pwd)
PUBLIC=$TOP/installer/keys/noctis-packages.asc
PRIVATE=${NOCTIS_KEY_FILE:-$HOME/noctis-signing-key.asc}
for program in gpg python3; do command -v "$program" > /dev/null || { echo "$program est absent" >&2; exit 1; }; done
if [[ -e "$PUBLIC" || -e "$PRIVATE" ]]; then
  echo "Une clé existe déjà ($PUBLIC ou $PRIVATE) : la remplacer empêcherait les ordinateurs installés de se mettre à jour." >&2
  exit 1
fi

GNUPGHOME=$(mktemp -d)
export GNUPGHOME
trap 'gpgconf --kill all 2> /dev/null || true; rm -rf "$GNUPGHOME"' EXIT
gpg --batch --quiet --passphrase '' --quick-generate-key 'Noctis packages' rsa4096 sign never
fingerprint=$(gpg --batch --with-colons --list-secret-keys | awk -F: '$1 == "fpr" { print $10; exit }')
gpg --batch --armor --export-secret-keys "$fingerprint" > "$PRIVATE"
gpg --batch --armor --export "$fingerprint" > "$PUBLIC"
chmod 0644 "$PUBLIC"
python3 - "$TOP/installer/keys/trusted-keys.json" "$fingerprint" <<'PY'
import json, sys
path, digits = sys.argv[1:]
with open(path, encoding="utf-8") as f:
    document = json.load(f)
document["keys"].append({"fingerprint": " ".join(digits[i:i + 4] for i in range(0, 40, 4)), "owner": "Noctis packages",
                         "used_for": "noctis (updates of the desktop itself)"})
with open(path, "w", encoding="utf-8") as f:
    f.write(json.dumps(document, indent=2, ensure_ascii=False) + "\n")
PY

echo "Clé $fingerprint créée."
if command -v gh > /dev/null && (cd "$TOP" && gh secret set NOCTIS_SIGNING_KEY < "$PRIVATE"); then
  echo "Clé privée enregistrée dans les secrets GitHub du dépôt."
else
  echo "À faire : GitHub, Settings, Secrets and variables, Actions, New repository secret,"
  echo "  nom NOCTIS_SIGNING_KEY, valeur : le contenu de $PRIVATE"
fi
echo "Gardez une copie de $PRIVATE dans votre gestionnaire de mots de passe, puis supprimez ce fichier."
echo "Enregistrez ensuite la clé publique : git add installer/keys && git commit -m 'Update signing key' && git push"
