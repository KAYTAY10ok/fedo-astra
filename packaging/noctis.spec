# Built by packaging/build_rpm.sh, which defines noctis_version and noctis_stamp (date of the commit).
# The content is the payload of build/build_payload.py, the same as on the installation image.
%global debug_package %{nil}
# The payload is final: no shebang, permission or byte-code rewriting.
%global __os_install_post %{nil}

Name:           noctis
Version:        %{noctis_version}
Release:        %{noctis_stamp}%{?dist}
Summary:        Desktop, settings and tools added to Fedora by this remix
License:        GPL-3.0-or-later AND CC-BY-SA-4.0
URL:            https://github.com/KAYTAY10ok/fedo-astra
Source0:        payload.tar.zst
Source1:        payload.manifest
Source2:        filelist.py
Source3:        noctis.repo
BuildArch:      noarch
BuildRequires:  python3 zstd
# Programs are chosen by the installer (packages/*.list); only what the scripts below need is required.
AutoReqProv:    no
Requires:       bash coreutils findutils jq python3

%description
Hyprland and KDE configuration, Quickshell interface, themes, security levels and command line of this
personal Fedora remix. Packages and their updates remain those of Fedora.

%prep
%build

%install
mkdir -p %{buildroot}
tar --zstd -xpf %{SOURCE0} -C %{buildroot}
install -D -m 0644 %{SOURCE1} %{buildroot}/usr/share/noctis/payload.manifest
# The update repository is only declared once its public key exists: no unsigned source, ever.
if [ -f %{buildroot}/usr/share/noctis/keys/noctis-packages.asc ]; then
  install -D -m 0644 %{SOURCE3} %{buildroot}/etc/yum.repos.d/noctis.repo
fi
python3 %{SOURCE2} %{buildroot} %{SOURCE1} files.list

%pre
# What is about to be replaced, so that noctis-after-update only rebuilds the boot files that changed.
find /usr/share/plymouth/themes/noctis-cinematic /usr/share/plymouth/themes/noctis-minimal /usr/share/noctis/grub \
  /usr/lib/dracut/dracut.conf.d/50-noctis-plymouth.conf /etc/grub.d/42_noctis -type f -exec sha256sum {} + \
  2>/dev/null > /run/noctis-before-update || :

%posttrans
/usr/libexec/noctis/noctis-after-update || :

%preun
# Final removal only: nothing may keep pointing at files that disappear.
if [ "$1" -eq 0 ]; then
  /usr/libexec/noctis/noctis-after-update --remove || :
fi

%files -f files.list
