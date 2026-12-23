"""Turn validated choices into the kickstart fragment included by noctis.ks.

This module has no side effect, so the exact storage commands can be unit-tested.
"""
import re
import shlex

RELEASE = "45"
MIRRORS = "https://mirrors.fedoraproject.org/metalink?repo={repo}&arch=x86_64"
# Accounts and groups of Fedora's setup package and of the packages Noctis installs.
RESERVED_NAMES = frozenset("""
    adm audio avahi bin brlapi builder cdrom chrony clamupdate clevis clock colord daemon dbus dhcpcd dialout disk
    dnsconfd dnsmasq empower flatpak floppy ftp games geoclue gluster gnome-remote-desktop halt input install
    jackuser kmem kvm libvirt lock lp mail man mem mysql nfsnobody nm-openvpn nobody noctis openvpn operator passim
    pcscd pipewire polkitd postgres printadmin qat qemu rdma render root rpc rpcuser rtkit sddm seat setroubleshoot
    sgx shutdown sshd sssd sync sys systemd tape tcpdump toranon tss tty unbound usbmon usbmuxd users utempter utmp
    video virusgroup wheel wireshark
""".split())
COPR_URL = "https://download.copr.fedorainfracloud.org/results/sdegler/hyprland/fedora-45-x86_64/"
# Only these packages may come from COPR: it also carries newer builds of Fedora packages.
COPR_PACKAGES = ("hypr*", "aquamarine", "mpvpaper", "satty", "swww", "uwsm", "xdg-desktop-portal-hyprland")
OFFLINE_URL = "file:///run/install/repo/noctis/repo"
MIN_PASSPHRASE = 12
MIN_PASSWORD = 8

KEYBOARDS = {
    "ch-fr": ("Suisse romand", "ch-fr", "ch (fr)"),
    "ch": ("Suisse allemand", "ch", "ch"),
    "fr": ("Français (AZERTY)", "fr", "fr"),
    "fr-bepo": ("Français (BÉPO)", "fr-bepo", "fr (bepo)"),
    "be": ("Belge", "be", "be"),
    "ca": ("Canadien français", "ca", "ca"),
    "us": ("Américain (QWERTY)", "us", "us"),
    "us-intl": ("Américain international", "us-intl", "us (intl)"),
    "gb": ("Britannique", "gb", "gb"),
    "de": ("Allemand", "de", "de"),
    "it": ("Italien", "it", "it"),
    "es": ("Espagnol", "es", "es"),
    "pt": ("Portugais", "pt", "pt"),
}
LANGUAGES = {
    "fr_CH.UTF-8": "Français (Suisse)", "fr_FR.UTF-8": "Français (France)",
    "fr_BE.UTF-8": "Français (Belgique)", "fr_CA.UTF-8": "Français (Canada)",
    "en_US.UTF-8": "English (United States)", "en_GB.UTF-8": "English (United Kingdom)",
    "de_CH.UTF-8": "Deutsch (Schweiz)", "de_DE.UTF-8": "Deutsch (Deutschland)",
    "it_CH.UTF-8": "Italiano (Svizzera)", "it_IT.UTF-8": "Italiano (Italia)",
    "es_ES.UTF-8": "Español (España)",
}
BUNDLES = {
    "dev": "Développement (.NET, JS/TS, PHP, Python, Rust, Podman)",
    "virt": "Machines virtuelles et bac à sable jetable",
    "security": "Analyse de sécurité (Wireshark, Nmap, YARA…)",
    "office": "Bureautique (LibreOffice, Thunderbird)",
    "creative": "Création (GIMP, Krita, Kdenlive, Blender…)",
}
GRAPHICS = {
    "cinematic": "Cinematic Cyberpunk", "mono": "Cyberpunk monochrome", "freeform": "Cinématique libre",
    "dev": "Développement", "minimal-dark": "Minimaliste sombre", "minimal-light": "Minimaliste clair",
    "performance": "Ultra Performance",
}
EDITIONS = {"standard": "Standard : effets, widgets, tous les réglages", "lite": "Lite : mêmes outils, pour environ 4 Go de mémoire"}
BOOT_MODES = {"cinematic": "Cinématique", "performance": "Ultra Performance"}
SECURITY = {"daily": "Quotidien", "secure-network": "Réseau sécurisé", "lockdown": "Confinement"}


class ChoiceError(ValueError):
    """The choices are incomplete or unsafe."""


def confirmation_phrase(choices):
    if choices["mode"] == "erase":
        return "EFFACER " + choices["disk"]["name"]
    return "INSTALLER " + choices["disk"]["name"]


def check_username(name):
    if not re.fullmatch(r"[a-z_][a-z0-9_-]{0,30}", name or ""):
        raise ChoiceError("Nom d'utilisateur : minuscules, chiffres, - et _, en commençant par une lettre.")
    if name in RESERVED_NAMES or name.startswith("systemd-"):
        raise ChoiceError("Ce nom est réservé par le système.")


def check_hostname(name):
    if not re.fullmatch(r"(?=.{1,63}$)[a-z0-9]([a-z0-9-]*[a-z0-9])?", name or ""):
        raise ChoiceError("Nom de machine : lettres minuscules, chiffres et tirets (63 caractères au plus).")


def check_passphrase(value):
    if len(value) < MIN_PASSPHRASE:
        raise ChoiceError(f"La phrase de passe du disque doit contenir au moins {MIN_PASSPHRASE} caractères.")
    if not value.isprintable() or not value.isascii():
        raise ChoiceError("N'utilise que des caractères sans accent : le clavier du démarrage est limité.")


def validate(choices):
    if choices["mode"] not in ("erase", "free", "expert"):
        raise ChoiceError("mode inconnu")
    if choices["lang"] not in LANGUAGES or choices["keyboard"] not in KEYBOARDS:
        raise ChoiceError("langue ou clavier inconnu")
    if choices["source"] not in ("online", "offline"):
        raise ChoiceError("source inconnue")
    for bundle in choices["bundles"]:
        if bundle not in BUNDLES:
            raise ChoiceError(f"groupe inconnu : {bundle}")
    if choices["graphics"] not in GRAPHICS or choices["security"] not in SECURITY \
            or choices["boot_mode"] not in BOOT_MODES or choices.get("edition", "standard") not in EDITIONS:
        raise ChoiceError("profil inconnu")
    if not re.fullmatch(r"[A-Za-z0-9_+-]+(/[A-Za-z0-9_+-]+)*", choices["timezone"]):
        raise ChoiceError("fuseau horaire invalide")
    if choices["mode"] == "expert":
        return
    if not re.fullmatch(r"[a-z0-9]+", choices["disk"]["name"]):
        raise ChoiceError("nom de disque invalide")
    check_username(choices["user"]["name"])
    check_hostname(choices["hostname"])
    if not re.match(r"\$(y|6)\$", choices["user"]["password_hash"]):
        raise ChoiceError("le mot de passe doit être haché")
    if any(c in choices["user"]["gecos"] for c in ":,\n\r\""):
        raise ChoiceError("Le nom complet ne peut pas contenir : , ou \"")
    if choices["encrypt"]:
        check_passphrase(choices["passphrase"])


def storage_commands(choices):
    disk = choices["disk"]["name"]
    lines = [f"ignoredisk --only-use={disk}"]
    if choices["mode"] == "erase":
        lines += ["zerombr", f"clearpart --all --initlabel --disklabel=gpt --drives={disk}"]
    else:
        # Mode B: no partition is removed, resized or reformatted; only free space is used.
        lines.append("clearpart --none")
    lines.append(f"bootloader --boot-drive={disk}")
    autopart = "autopart --type=btrfs --noswap"
    if choices["encrypt"]:
        autopart += " --encrypted --luks-version=luks2 --passphrase=" + shlex.quote(choices["passphrase"])
    lines.append(autopart)
    return lines


def source_commands(choices):
    if choices["source"] == "offline":
        return [f"url --url={OFFLINE_URL}"]
    return [
        'url --metalink="{}"'.format(MIRRORS.format(repo="fedora-" + RELEASE)),
        'repo --name=updates --metalink="{}"'.format(MIRRORS.format(repo="updates-released-f" + RELEASE)),
        'repo --name=noctis-hyprland --baseurl={} --includepkgs={}'.format(COPR_URL, ",".join(COPR_PACKAGES)),
    ]


def read_package_list(text):
    """Return (wanted, excluded) from a packages/*.list file."""
    wanted, excluded = [], []
    for line in text.splitlines():
        name = line.split("#", 1)[0].strip()
        if name.startswith("-"):
            excluded.append(name[1:])
        elif name:
            wanted.append(name)
    return wanted, excluded


def packages_section(package_lists):
    wanted, excluded = [], []
    for text in package_lists:
        w, e = read_package_list(text)
        # A later list may replace a package of an earlier one (editions).
        wanted = [name for name in wanted if name not in e] + w
        excluded += e
    lines = ["%packages"] + list(dict.fromkeys(wanted)) + ["-" + p for p in dict.fromkeys(excluded)] + ["%end"]
    return lines


def kept_systems(choices):
    """Systems still present after the installation, on the chosen disk or on the others."""
    disks = list(choices.get("other_disks", []))
    if choices["mode"] == "free":
        disks.append(choices["disk"])
    return [name for d in disks for name in d.get("systems", []) + d.get("loaders", [])]


def render(choices, package_lists):
    validate(choices)
    _, vckeymap, xlayout = KEYBOARDS[choices["keyboard"]]
    # Windows reads the hardware clock as local time.
    clock = "" if any("Windows" in name for name in kept_systems(choices)) else " --utc"
    lines = [
        "# Generated by the Noctis assistant.",
        f"lang {choices['lang']}",
        f"keyboard --vckeymap={vckeymap} --xlayouts='{xlayout}'",
        "selinux --enforcing",
        "firewall --enabled",
        "firstboot --disable",
        "rootpw --lock",
        f"timezone {choices['timezone']}{clock}",
    ]
    lines += source_commands(choices)
    if choices["mode"] != "expert":
        user = choices["user"]
        lines += [
            f"network --hostname={choices['hostname']}",
            "user --name={} --gecos={} --groups=wheel --password={} --iscrypted".format(
                user["name"], shlex.quote(user["gecos"]), shlex.quote(user["password_hash"])),
        ]
        lines += storage_commands(choices)
        lines.append(choices.get("finish", "reboot"))
    lines += packages_section(package_lists)
    return "\n".join(lines) + "\n"


def public_choices(choices):
    """What the installed system needs to know. Never contains a secret."""
    return {
        "mode": choices["mode"], "graphics_profile": choices["graphics"], "security_profile": choices["security"],
        "boot_mode": choices["boot_mode"], "edition": choices.get("edition", "standard"), "bundles": choices["bundles"], "source": choices["source"],
        "dual_boot": choices["mode"] != "erase" or bool(kept_systems(choices)), "user": choices.get("user", {}).get("name"),
        "lang": choices["lang"], "keyboard": choices["keyboard"],
    }
