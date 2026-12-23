#!/usr/bin/env bash
# Build the package from the committed files. Needs rpm-build, git, zstd and python3; no root.
# Usage: build_rpm.sh <output dir>          Prints the path of the package on the last line.
set -euo pipefail
TOP=$(cd "$(dirname "$0")/.." && pwd)
OUT=${1:?usage: build_rpm.sh <output dir>}
git() { command git -c safe.directory='*' -C "$TOP" "$@"; }

mkdir -p "$OUT"
OUT=$(cd "$OUT" && pwd)
WORK=$(mktemp -d /var/tmp/noctis-rpm.XXXXXX)
trap 'rm -rf "$WORK"' EXIT

[[ -z "$(git status --porcelain --untracked-files=no)" ]] \
  || echo "attention : des fichiers modifiés ne sont pas enregistrés dans Git, le numéro de version ne change pas" >&2

mkdir -p "$WORK"/{SOURCES,BUILD,RPMS,SRPMS}
python3 "$TOP/build/build_payload.py" "$WORK/SOURCES" >&2
cp "$TOP"/packaging/{filelist.py,noctis.repo} "$WORK/SOURCES/"
version=$(sed -n 's/^__version__ = "\(.*\)"$/\1/p' "$TOP/cli/noctis/__init__.py")
# The date of the commit always grows and, unlike a number of commits, is right in a shallow clone.
stamp=$(TZ=UTC git log -1 --date=format-local:%Y%m%d%H%M%S --format=%cd)
[[ -n "$version" && "$stamp" =~ ^[0-9]{14}$ ]] || { echo "no version: $version $stamp" >&2; exit 1; }
SOURCE_DATE_EPOCH=$(git log -1 --format=%ct) rpmbuild -bb --quiet \
  --define "_topdir $WORK" --define "noctis_version $version" --define "noctis_stamp $stamp" \
  --define "use_source_date_epoch_as_buildtime 1" --define "clamp_mtime_to_source_date_epoch 1" \
  --define "_buildhost localhost" "$TOP/packaging/noctis.spec" >&2
package=$(find "$WORK/RPMS" -name '*.rpm')
cp "$package" "$OUT/"
echo "$OUT/$(basename "$package")"
