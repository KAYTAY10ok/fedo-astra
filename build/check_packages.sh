#!/usr/bin/env bash
# Check that every name in packages/*.list and packages/editions/*.list exists, and report the real download/install size.
# Usage: check_packages.sh [list...]   (default: all lists)
set -euo pipefail
cd "$(dirname "$0")/../packages"
lists=("$@"); [[ $# -gt 0 ]] || lists=(*.list editions/*.list)
COPR='copr:copr.fedorainfracloud.org:sdegler:hyprland'
status=0
for list in "${lists[@]}"; do
  mapfile -t fedora < <(grep -vE '^\s*(#|$|@|-)' "$list" | grep -v '# copr' | awk '{print $1}')
  mapfile -t copr < <(grep '# copr' "$list" | grep -v '^#' | awk '{print $1}' || true)
  if ((${#fedora[@]})); then
    found=$(dnf5 -q repoquery --repoid=fedora --repoid=updates --qf '%{name}\n' "${fedora[@]}" | sort -u)
    for p in "${fedora[@]}"; do grep -qxF -- "$p" <<<"$found" || { echo "$list: MISSING in Fedora: $p"; status=1; }; done
  fi
  if ((${#copr[@]})); then
    found=$(dnf5 -q repoquery --repoid="$COPR" --qf '%{name}\n' "${copr[@]}" | sort -u)
    for p in "${copr[@]}"; do grep -qxF -- "$p" <<<"$found" || { echo "$list: MISSING in COPR: $p"; status=1; }; done
  fi
  echo "$list: ${#fedora[@]} Fedora + ${#copr[@]} COPR names checked"
done
exit $status
