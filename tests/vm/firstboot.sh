#!/usr/bin/env bash
# Start an installed test VM like a person would: boot menu, disk passphrase, login screen, desktop.
# Then collect facts from a text console with guest/check.sh.
# Usage: firstboot.sh NAME [uefi|secureboot|bios] [none|user]      (root, build host; VM made by install.sh)
# MEM (MiB) and CPUS size the machine.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
NAME=$1 FIRMWARE=${2:-uefi} NET=${3:-none}
DISKS=/var/tmp/noctis/disks SHOTS=${SHOTS:-/var/tmp/noctis/shots/$NAME-boot} RESULTS=/var/tmp/noctis/disks/$NAME.results
vm() { python3 "$HERE/vm.py" "$@"; }
mkdir -p "$SHOTS"; rm -f "$SHOTS"/*.png "$RESULTS"
vm kill "$NAME"; sleep 2
vm start "$NAME" --disk "$DISKS/$NAME.qcow2" --firmware "$FIRMWARE" --boot disk --mem "${MEM:-6144}" --cpus "${CPUS:-8}" --net "$NET" \
  --tests "$HERE/guest" --results "$RESULTS"

n=0
shot() { n=$((n + 1)); vm shot "$NAME" "$SHOTS/$(printf %02d $n)-$1.png"; }
see() { n=$((n + 1)); vm wait "$NAME" "$2" --timeout "${3:-90}" --shot "$SHOTS/$(printf %02d $n)-$1.png" || { echo "not seen: $2"; vm read "$NAME"; return 1; }; }
key() { vm key "$NAME" "$@"; sleep 0.4; }
text() { vm type "$NAME" "$1" --layout ch-fr; sleep 0.3; }

see menu "Ultra Performance|firmware" 60 || true
key ret
see phrase "Phrase de passe|passphrase" 120
text 'azur zebre yeti 42'; shot phrase-saisie; key ret
sleep 3; shot demarrage
see connexion "Alex|Mot de passe|Password" 240
sleep 2; shot connexion-2
text 'motdepasse1'; shot connexion-saisie; key ret
for i in 2 6 12 25; do sleep "$i"; shot "bureau-$i"; done
key ctrl+alt+f3
see console "login:" 60
text alex; key ret; sleep 2; text motdepasse1; key ret; sleep 3
text 'sudo mount LABEL=NOCTISTEST /mnt && (sudo setsid -f python3 /mnt/agent.py; true)'; key ret; sleep 2; text motdepasse1; key ret; sleep 2
vm run "$NAME" 'bash /mnt/check.sh premier' --timeout 400
mkdir -p "$SHOTS/faits"; tar -C "$SHOTS/faits" -xf "$RESULTS" && ls "$SHOTS/faits"
