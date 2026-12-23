#!/usr/bin/env bash
# Met à jour Noctis sur un ordinateur déjà installé, sans réinstaller le système.
#
#   git clone --depth 1 https://github.com/KAYTAY10ok/fedo-astra && bash fedo-astra/packaging/install.sh
#
# La première fois, les fichiers copiés par l'installateur deviennent un paquet RPM ; une archive des
# fichiers remplacés est gardée dans /var/lib/noctis/backups. Peut être relancé sans risque.
# Options : --package FICHIER  installer un paquet déjà construit au lieu de le construire ici
#           --yes              ne pas demander de confirmation
set -euo pipefail
TOP=$(cd "$(dirname "$0")/.." && pwd)
STATE=/var/lib/noctis
MANIFEST=/usr/share/noctis/payload.manifest
PACKAGE=
YES=false
while (($#)); do
  case "$1" in
    --package) PACKAGE=$(realpath "${2:?--package attend un fichier}"); shift 2 ;;
    --yes) YES=true; shift ;;
    *) sed -n '2,10p' "$0"; exit 2 ;;
  esac
done

say() { printf '\n\033[1m%s\033[0m\n' "$*"; }
die() { printf '\n\033[31m%s\033[0m\n' "$*" >&2; exit 1; }
root() { if ((EUID == 0)); then "$@"; else sudo "$@"; fi; }

# shellcheck source=/dev/null
[[ "$(. /etc/os-release && echo "$ID-$VERSION_ID")" == fedora-45 ]] || die "Ce script est prévu pour Fedora 45."
[[ -f "$MANIFEST" && ( -f "$STATE/install-report.json" || -f "$STATE/install-done" ) ]] \
  || die "Noctis n'est pas installé sur cet ordinateur (lancez ce script sur le portable, pas sur le PC de construction)."

WORK=$(mktemp -d /var/tmp/noctis-update.XXXXXX)
trap 'rm -rf "$WORK"' EXIT

if [[ -z "$PACKAGE" ]]; then
  needed=()
  for pair in rpmbuild:rpm-build git:git zstd:zstd python3:python3; do
    command -v "${pair%%:*}" > /dev/null || needed+=("${pair#*:}")
  done
  if ((${#needed[@]})); then
    say "Installation des outils de construction : ${needed[*]}"
    root dnf -y install "${needed[@]}"
  fi
  say "Construction du paquet…"
  PACKAGE=$(bash "$TOP/packaging/build_rpm.sh" "$WORK" | tail -n 1)
fi
[[ "$(rpm -qp --qf '%{NAME}' "$PACKAGE" 2> /dev/null)" == noctis ]] || die "$PACKAGE n'est pas le paquet Noctis."

wanted=$(rpm -qp --qf '%{VERSION}-%{RELEASE}' "$PACKAGE" 2> /dev/null)
current=$(rpm -q --qf '%{VERSION}-%{RELEASE}' noctis 2> /dev/null) || current=
if [[ "$current" == "$wanted" ]]; then
  say "Noctis est déjà à jour ($current)."
  exit 0
fi
if [[ -n "$current" && "$(rpm --eval "%{lua:print(rpm.vercmp('$wanted', '$current'))}")" == -1 ]]; then
  die "La version installée ($current) est plus récente que celle-ci ($wanted)."
fi

if [[ "$YES" != true ]]; then
  say "Mise à jour de Noctis : ${current:-première version} → $wanted"
  read -r -p "Continuer ? [o/N] " answer
  [[ "$answer" == [oOyY]* ]] || die "Annulé, rien n'a changé."
fi

if [[ -z "$current" ]]; then
  say "Sauvegarde des fichiers actuels…"
  cp "$MANIFEST" "$WORK/old.manifest"
  rpm -qpl "$PACKAGE" 2> /dev/null > "$WORK/new.paths"
  { cut -f1 "$WORK/old.manifest"; cat "$WORK/new.paths"; } | sort -u \
    | while IFS= read -r path; do [[ -f "$path" || -L "$path" ]] && printf '%s\n' "${path#/}"; done > "$WORK/saved" || true
  [[ -d /etc/noctis ]] && echo etc/noctis >> "$WORK/saved"
  root install -d -m 0700 "$STATE/backups"
  archive=$STATE/backups/avant-paquet-$(date +%Y%m%d-%H%M%S).tar.gz
  root tar -czpf "$archive" -C / -T "$WORK/saved"
  root chmod 0600 "$archive"
  root tar -tzf "$archive" > /dev/null || die "La sauvegarde est illisible, rien n'a été modifié."
  echo "$archive"
fi

say "Installation…"
# The package has just been built here from the sources: it has no signature. This only concerns the
# local file; packages coming from repositories are still checked.
root dnf -y --setopt=localpkg_gpgcheck=0 install "$PACKAGE"
[[ "$(rpm -q --qf '%{VERSION}-%{RELEASE}' noctis)" == "$wanted" ]] || die "Le paquet n'a pas été installé."

if [[ -z "$current" ]]; then
  # Files of the installer that no longer exist in Noctis, only when nobody changed them.
  while IFS=$'\t' read -r path _ hash; do
    # The files of Fedora packages that Noctis replaces are kept even when that package is absent.
    [[ -f "$path" && ! -e "/usr/share/noctis/overrides$path" ]] || continue
    if grep -qxF -- "$path" "$WORK/new.paths" || rpm -qf "$path" > /dev/null 2>&1; then continue; fi
    [[ "$(root sha256sum "$path" | cut -d' ' -f1)" == "$hash" ]] || continue
    root rm -f -- "$path" && echo "retiré, ne sert plus : $path"
  done < "$WORK/old.manifest"
fi

# "noctis doctor" refuses unsigned packages: remember that this one was built here, by its checksum.
if [[ "$(rpm -q --qf '%|RSAHEADER?{signed}:{%|OPENPGP?{signed}:{none}|}|' noctis)" == none ]]; then
  rpm -q --qf '%{SHA256HEADER}\n' noctis | root tee "$STATE/local-package" > /dev/null
  root chmod 0644 "$STATE/local-package"
fi

if problems=$(rpm -V --nomtime noctis | grep -v ' c /'); then
  printf 'Fichiers différents du paquet (normal avec un logo personnalisé) :\n%s\n' "$problems"
fi
kept=$(find /etc -name '*.rpmnew' -newer "$WORK" 2> /dev/null || true)
[[ -z "$kept" ]] || printf 'Vos réglages ont été gardés ; la nouvelle version est à côté :\n%s\n' "$kept"

say "Noctis $wanted est installé. Fermez la session puis rouvrez-la pour voir les changements."
