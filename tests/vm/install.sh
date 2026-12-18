#!/usr/bin/env bash
# Install Noctis in a throwaway VM by typing in the real assistant, paced by what the screen shows.
# Usage: install.sh NAME ISO [uefi|secureboot|bios] [none|user] [erase|free]      (root, build host)
# The account is alex / motdepasse1 and the disk passphrase "azur zebre yeti 42": test values only.
# Environment: BUNDLES=1 keeps the default software groups, KEEP_DISK=1 reuses an existing disk image,
# VENTOY=1 goes through the menus of a Ventoy key, MEM (MiB) and CPUS size the machine.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
NAME=$1 ISO=$2 FIRMWARE=${3:-uefi} NET=${4:-none} MODE=${5:-erase}
DISKS=/var/tmp/noctis/disks SHOTS=${SHOTS:-/var/tmp/noctis/shots/$NAME}
vm() { python3 "$HERE/vm.py" "$@"; }
mkdir -p "$DISKS" "$SHOTS"; rm -f "$SHOTS"/*.png
vm kill "$NAME"; sleep 2
[[ "${KEEP_DISK:-0}" == 1 ]] || rm -f "$DISKS/$NAME.qcow2" "/var/tmp/noctis/vm/$NAME"/vars-*.qcow2
vm start "$NAME" --iso "$ISO" --disk "$DISKS/$NAME.qcow2:64G" --firmware "$FIRMWARE" --mem "${MEM:-5120}" --cpus "${CPUS:-8}" --net "$NET"

n=0
shot() { n=$((n + 1)); vm shot "$NAME" "$SHOTS/$(printf %02d $n)-$1.png"; }
see() { n=$((n + 1)); vm wait "$NAME" "$2" --timeout "${3:-90}" --shot "$SHOTS/$(printf %02d $n)-$1.png" || { vm read "$NAME"; exit 1; }; }
key() { vm key "$NAME" "$@"; sleep 0.4; }
text() { vm type "$NAME" "$1" --layout ch-fr; sleep 0.3; }

if [[ "${VENTOY:-0}" == 1 ]]; then  # ISO is then the image of a Ventoy key that holds only the Noctis image
  see ventoy "noctis-45" 60; key ret; see ventoy-mode "normal mode" 30; key ret
fi
see menu "Installer Noctis" 60; key up ret
see accueil "Entrée pour commencer" 400; key ret
see langue "Langue du"; key ret
see clavier "Disposition du clavier"; key ret
see essai "Essaie ton clavier"; text 'zy-_/:'; sleep 1; shot essai-saisi; key ret
see mode "Que veux-tu installer"; [[ "$MODE" == free ]] && key down; key ret
see source "Source des" 90; [[ "$NET" == user && "${ONLINE:-0}" == 1 ]] && key down; key ret
see disque "Sur quel disque" 90; key ret
if [[ "$MODE" == free ]]; then see cohabitation "Installation à côté|Contenu actuel"; key ret; fi
see chiffrement "Chiffrement du disque"; key ret
see phrase "Encore une fois"; text 'azur zebre yeti 42'; key ret; text 'azur zebre yeti 42'; key ret
see compte "Ton compte"; text 'Alex Test'; key ret; text 'alex'; key ret; key ret
text 'motdepasse1'; key ret; text 'motdepasse1'; key ret
see fuseau "Fuseau horaire"; key ret
see apparence "Apparence au premier"; key ret
see securite "Profil de sécurité"; key ret
see demarrage "Expérience de démarrage"; key ret
see logiciels "Logiciels"; [[ "${BUNDLES:-0}" == 1 ]] || key spc down spc down spc
shot logiciels-choisis; key ret
see resume "Contenu actuel"
[[ "$MODE" == free ]] && text 'INSTALLER nvme0n1' || text 'EFFACER nvme0n1'
sleep 1; shot resume-confirme; key ret
echo "confirmed $(date +%T)"
start=$SECONDS
while ((SECONDS - start < ${INSTALL_TIMEOUT:-5400})); do
  sleep 20
  [[ "$(vm status "$NAME")" == off ]] && { echo "powered off after $((SECONDS - start)) s"; exit 0; }
  seen=$(vm read "$NAME" | tr '\n' ' ')
  if grep -qiE "Installer Noctis|phrase de passe.*luks|Please enter passphrase|BdsDxe|Failed to load image" <<< "$seen"; then
    shot redemarrage; echo "installed, rebooted after $((SECONDS - start)) s"; vm kill "$NAME"; exit 0
  fi
  if grep -qiE "erreur|error occurred|s'est arrêté|a échoué" <<< "$seen"; then shot erreur; echo "$seen"; exit 1; fi
done
shot delai; echo "timeout"; exit 1
