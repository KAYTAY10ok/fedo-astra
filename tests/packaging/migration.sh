#!/usr/bin/env bash
# Update of an installed machine, from the files of the first installation image to the package, with
# the real rpm and dnf. Replaces files of the system it runs on: only for a throwaway Fedora 45 container.
# Usage: migration.sh --throwaway         (root)
set -euo pipefail
[[ "${1:-}" == --throwaway && $EUID == 0 ]] || { sed -n '2,4p' "$0"; exit 2; }
[[ ! -e /usr/share/noctis ]] || { echo "this machine already has Noctis" >&2; exit 2; }
TOP=$(cd "$(dirname "$0")/../.." && pwd)
FIRST=0fde8bc     # last commit before the display fixes: what the first machines run
git config --global --add safe.directory '*'
pass=0
check() { if "${@:2}"; then pass=$((pass + 1)); echo "ok   $1"; else echo "FAIL $1" >&2; exit 1; fi; }
same() { cmp -s "$1" "$2"; }
absent() { [[ ! -e "$1" ]]; }

# Container images leave the documentation out; an installed machine has it.
sed -i '/^tsflags=/d' /etc/dnf/dnf.conf

echo "== machine installed from the first image"
git clone -q "$TOP" /var/tmp/first && git -C /var/tmp/first checkout -q "$FIRST"
python3 /var/tmp/first/build/build_payload.py /var/tmp/first/out
tar --zstd -xpf /var/tmp/first/out/payload.tar.zst -C / --no-same-owner --keep-directory-symlink
install -m 0644 /var/tmp/first/out/payload.manifest /usr/share/noctis/payload.manifest
install -d /etc/noctis /var/lib/noctis
echo '{"steps": [{"step": "Services", "status": "ok"}]}' > /var/lib/noctis/install-report.json
# What the owner did since: a changed setting, a changed browser policy, a personal file.
echo 'PROFILE=lockdown' > /etc/noctis/security.conf
echo '{"policies": {"mine": true}}' > /etc/firefox/policies/policies.json
install -d /home/alex/.config/hypr && echo '-- mine' > /home/alex/.config/hypr/user.lua
# A file that Noctis no longer ships, untouched, and another one that the owner changed.
for name in gone kept; do
  echo "$name" > "/usr/share/noctis/$name.txt"
  printf '/usr/share/noctis/%s.txt\t0644\t%s\n' "$name" "$(sha256sum < "/usr/share/noctis/$name.txt" | cut -d' ' -f1)" >> /usr/share/noctis/payload.manifest
done
echo changed >> /usr/share/noctis/kept.txt
page=/usr/share/noctis/shell/controlcenter/pages/LayoutPage.qml
check "the machine has the old page" bash -c "! cmp -s $page $TOP/desktop/shell/controlcenter/pages/LayoutPage.qml"

echo "== first update"
bash "$TOP/packaging/install.sh" --yes
check "package installed" rpm -q noctis
check "display fixes arrived" same "$page" "$TOP/desktop/shell/controlcenter/pages/LayoutPage.qml"
check "dock fix arrived" same /usr/share/noctis/shell/dock/DockTile.qml "$TOP/desktop/shell/dock/DockTile.qml"
check "fastfetch fix arrived" same /etc/profile.d/noctis-fastfetch.sh "$TOP/system/rootfs/etc/profile.d/noctis-fastfetch.sh"
check "changed policy kept" grep -q mine /etc/firefox/policies/policies.json
check "security level kept" grep -qx PROFILE=lockdown /etc/noctis/security.conf
check "personal file kept" grep -q mine /home/alex/.config/hypr/user.lua
check "obsolete file removed" absent /usr/share/noctis/gone.txt
check "obsolete but changed file kept" test -e /usr/share/noctis/kept.txt
check "file of pam still Noctis's" grep -qx 'deny = 8' /etc/security/faillock.conf
check "no step failed" jq -e '.failed == []' /var/lib/noctis/after-update.json
check "files of other packages survive, even without them" test -e /etc/fwupd/fwupd.conf
check "every file belongs to the package" bash -c "cut -f1 /usr/share/noctis/payload.manifest | grep -vxE '/etc/(fwupd/fwupd|security/faillock)\.conf' | xargs -d '\n' rpm -qf --qf '%{NAME}\n' > /dev/null"
archive=(/var/lib/noctis/backups/avant-paquet-*.tar.gz)
mkdir /var/tmp/restored && tar -xzf "${archive[0]}" -C /var/tmp/restored
check "backup holds the old page" same "/var/tmp/restored$page" /var/tmp/first/desktop/shell/controlcenter/pages/LayoutPage.qml
check "backup is private" test "$(stat -c %a "${archive[0]}")" = 600
check "doctor accepts the package built here" bash -c "noctis --json doctor --only signatures | grep -q 'construit sur cet ordinateur'"
check "second run changes nothing" bash -c "bash '$TOP/packaging/install.sh' --yes | grep -q 'déjà à jour'"

echo "== next update, from a signed repository"
git clone -q "$TOP" /var/tmp/next && cd /var/tmp/next
git config user.name test && git config user.email test@localhost
dnf -y -q install rpm-sign createrepo_c gnupg2 > /dev/null
NOCTIS_KEY_FILE=/var/tmp/private.asc bash packaging/make-signing-key.sh > /dev/null
# shellcheck disable=SC2016
sed -i 's#^baseurl=.*#baseurl=file:///var/tmp/site/fedora-$releasever/#' packaging/noctis.repo
echo '// next version' >> desktop/shell/dock/DockTile.qml
git add -A && GIT_COMMITTER_DATE="$(date -d '+1 minute' -R)" git commit -q -m next
package=$(bash packaging/build_rpm.sh /var/tmp/next-out | tail -n 1)
NOCTIS_SIGNING_KEY=$(cat /var/tmp/private.asc) bash packaging/make_repo.sh "$package" /var/tmp/site
install -m 0644 packaging/noctis.repo /etc/yum.repos.d/noctis.repo
install -m 0644 installer/keys/noctis-packages.asc /usr/share/noctis/keys/
dnf -y --refresh --repo=noctis upgrade
check "signed update installed by dnf" grep -q 'next version' /usr/share/noctis/shell/dock/DockTile.qml
check "the package is signed" bash -c "rpm -q --qf '%|RSAHEADER?{%{RSAHEADER:pgpsig}}:{%|OPENPGP?{%{OPENPGP:pgpsig}}:{none}|}|' noctis | grep -qi 'key id'"
check "changed policy still kept" grep -q mine /etc/firefox/policies/policies.json

echo "== a package signed by somebody else is refused"
mv /var/tmp/private.asc /var/tmp/first-private.asc
git rm -q --cached installer/keys/noctis-packages.asc && rm installer/keys/noctis-packages.asc
NOCTIS_KEY_FILE=/var/tmp/other.asc bash packaging/make-signing-key.sh > /dev/null
echo '// intruder' >> desktop/shell/dock/DockTile.qml
git add -A && GIT_COMMITTER_DATE="$(date -d '+2 minutes' -R)" git commit -q -m intruder
package=$(bash packaging/build_rpm.sh /var/tmp/intruder-out | tail -n 1)
rm -rf /var/tmp/site
NOCTIS_SIGNING_KEY=$(cat /var/tmp/other.asc) bash packaging/make_repo.sh "$package" /var/tmp/site
dnf -y --refresh --repo=noctis upgrade > /var/tmp/refused.log 2>&1 && echo "dnf accepted it" >&2 || true
check "dnf says why" grep -qiE 'signature|openpgp|gpg' /var/tmp/refused.log
check "foreign signature refused" bash -c '! grep -q intruder /usr/share/noctis/shell/dock/DockTile.qml'

echo "== removal"
dnf -y -q remove noctis > /dev/null
check "files removed" absent /usr/share/noctis/shell
check "personal file still there" test -e /home/alex/.config/hypr/user.lua
echo "$pass checks passed"
