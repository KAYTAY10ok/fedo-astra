"""Health, privacy and security checks. Nothing here changes the system and nothing uses the network.

Each check returns (status, message, hint) with status ok, warn, fail or unknown. The parsing is
kept in functions without side effects so that it can be tested with recorded outputs.
"""
import json
import os
import re
import shutil
import time
from pathlib import Path

from . import catalog, hypr, paths, security, update, util
from .errors import NoctisError

EFI_GLOBAL = "8be4df61-93ca-11d2-aa0d-00e098032b8c"
RPM_FORMAT = r"%{NAME}\t%{NVRA}\t%|RSAHEADER?{%{RSAHEADER:pgpsig}}:{%|OPENPGP?{%{OPENPGP:pgpsig}}:{none}|}|\n"
_KEY = re.compile(r"key (?:id|fingerprint):?\s*([0-9a-f]{16,64})", re.I)


def _read(path):
    try:
        return Path(paths.system(path)).read_text("utf-8", errors="replace").strip()
    except OSError:
        return None


def _active(unit):
    return util.run(["systemctl", "is-active", unit], timeout=10).stdout.strip()


def _names(items, limit=6):
    items = list(items)
    return ", ".join(items[:limit]) + (f" et {len(items) - limit} autres" if len(items) > limit else "")


# Parsers --------------------------------------------------------------------------------------

def encrypted_mounts(document):
    """{mount point: below a LUKS device?} from "lsblk -J". Swap shows as [SWAP]."""
    found = {}

    def walk(node, covered):
        covered = covered or node.get("type") == "crypt"
        for place in node.get("mountpoints") or []:
            if place:
                found[place] = covered
        for child in node.get("children") or []:
            walk(child, covered)
    for device in (document or {}).get("blockdevices") or []:
        walk(device, False)
    return found


def parse_repositories(text):
    """{repository: {option: value}} from "dnf5 --dump-repo-config='*'"."""
    found, current = {}, None
    for line in text.splitlines():
        title = re.match(r'=+ "(.+)" repository configuration', line)
        if title:
            current = found.setdefault(title[1], {})
        elif current is not None and " = " in line:
            key, _, value = line.partition(" = ")
            current[key.strip()] = value.strip()
    return found


def trusted_key_ids(fingerprints):
    """Short form printed by rpm: the last 16 digits of a fingerprint."""
    return {re.sub(r"\s", "", item).lower()[-16:] for item in fingerprints if item}


def untrusted_packages(text, trusted):
    """Packages of "rpm -qa" whose signing key is not in trusted: (unsigned, {key id: [packages]})."""
    unsigned, unknown = [], {}
    for line in text.splitlines():
        name, nvra, signature = (line.split("\t") + ["", ""])[:3]
        # Imported public keys are stored as pseudo-packages.
        if not name or name == "gpg-pubkey":
            continue
        key = _KEY.search(signature)
        if key is None:
            unsigned.append((name, nvra))
        elif key[1].lower()[-16:] not in trusted:
            unknown.setdefault(key[1].lower()[-16:], []).append((name, nvra))
    return unsigned, unknown


def secure_boot(data):
    """Value of the SecureBoot variable: 4 bytes of attributes, then one byte."""
    return None if data is None or len(data) < 5 else data[4] == 1


def failed_units(text):
    try:
        rows = json.loads(text or "[]")
    except ValueError:
        return []
    return [row["unit"] for row in rows if isinstance(row, dict) and row.get("unit")]


def swaps(text):
    """(zram present, names of swap areas on a disk) from /proc/swaps."""
    devices = [line.split()[0] for line in (text or "").splitlines()[1:] if line.split()]
    return any("zram" in device for device in devices), [device for device in devices if "zram" not in device]


def report_failures(document):
    steps = document.get("steps") if isinstance(document, dict) else None
    return [str(step.get("step", "?")) for step in steps or [] if isinstance(step, dict) and step.get("status") != "ok"]


# Checks ---------------------------------------------------------------------------------------

def check_selinux():
    mode = security.selinux()
    configured = re.search(r"^SELINUX=(\w+)", _read("/etc/selinux/config") or "", re.M)
    if mode == "enforcing" and (not configured or configured[1] == "enforcing"):
        return "ok", "Actif en mode enforcing", ""
    if mode == "enforcing":
        return "warn", f"Actif maintenant, mais réglé sur « {configured[1]} » au prochain démarrage", "Remettez SELINUX=enforcing dans /etc/selinux/config"
    if mode == "permissive":
        return "fail", "Mode permissif : les violations sont notées mais pas bloquées", "sudo setenforce 1, puis SELINUX=enforcing dans /etc/selinux/config"
    return "fail", "Désactivé", "Remettez SELINUX=enforcing dans /etc/selinux/config, puis redémarrez"


def check_firewall():
    if _active("firewalld.service") != "active":
        return "fail", "firewalld n'est pas actif : rien ne filtre les connexions entrantes", "sudo systemctl enable --now firewalld"
    zone = util.run(["firewall-cmd", "--get-default-zone"], timeout=10).stdout.strip()
    if zone and zone not in ("noctis", "noctis-lan", "noctis-lockdown", "public", "drop", "block"):
        return "warn", f"firewalld actif, zone par défaut « {zone} » plus ouverte que celle de Noctis", "sudo firewall-cmd --set-default-zone=noctis"
    return "ok", "firewalld actif" + (f", zone « {zone} »" if zone else ""), ""


def check_security_profile():
    state = security.state()
    name = security.name_of(state["profile"])
    if state.get("partial"):
        return "unknown", f"Niveau « {name} » ; l'état détaillé n'a pas pu être lu", "noctis security current, ou redémarrez"
    if state.get("degraded"):
        return "fail", f"Niveau « {name} » demandé, mais des règles manquent : {', '.join(state['degraded'])}", f"noctis security apply {state['profile']}"
    if state.get("network_cut"):
        return "warn", "Le réseau est coupé par l'arrêt d'urgence", "noctis net restore"
    return "ok", f"Niveau « {name} » appliqué", ""


def check_encryption():
    result = util.run(["lsblk", "-J", "-o", "NAME,TYPE,FSTYPE,MOUNTPOINTS"], timeout=15)
    try:
        mounts = encrypted_mounts(json.loads(result.stdout))
    except ValueError:
        return "unknown", "La liste des disques n'a pas pu être lue", ""
    places = [place for place in ("/", "/home", "/var") if place in mounts]
    if not places:
        return "unknown", "Le disque du système n'a pas été reconnu", "lsblk"
    clear = [place for place in places if not mounts[place]]
    if len(clear) == len(places):
        return "warn", "Les données sont lisibles par quiconque accède au disque", "Le chiffrement LUKS se choisit à l'installation : sauvegardez, puis réinstallez avec l'option de chiffrement"
    if clear:
        return "warn", f"Partitions non chiffrées : {', '.join(clear)}", "Déplacez vos données sensibles vers une partition chiffrée"
    return "ok", "Chiffré avec LUKS (" + ", ".join(places) + ")", ""


def check_secure_boot():
    if not Path(paths.system("/sys/firmware/efi")).is_dir():
        return "warn", "Démarrage en mode BIOS : Secure Boot n'existe pas dans ce mode", "Choisissez le démarrage UEFI dans les réglages de la carte mère"
    try:
        data = Path(paths.system(f"/sys/firmware/efi/efivars/SecureBoot-{EFI_GLOBAL}")).read_bytes()
    except OSError:
        data = None
    enabled = secure_boot(data)
    if enabled is None:
        return "unknown", "L'état n'est pas fourni par le micrologiciel", "mokutil --sb-state"
    return ("ok", "Activé", "") if enabled else ("warn", "Désactivé : un noyau modifié pourrait démarrer sans alerte", "Activez Secure Boot dans les réglages UEFI (Fedora le prend en charge)")


def check_vulnerabilities():
    if re.search(r"\bmitigations=off\b", _read("/proc/cmdline") or ""):
        return "fail", "Les protections du processeur sont désactivées (mitigations=off)", "sudo grubby --update-kernel=ALL --remove-args=mitigations=off, puis redémarrez"
    folder = Path(paths.system("/sys/devices/system/cpu/vulnerabilities"))
    if not folder.is_dir():
        return "unknown", "Le noyau ne publie pas cette information", ""
    open_ones = [file.name for file in sorted(folder.iterdir()) if (_read(file) or "").startswith("Vulnerable")]
    if open_ones:
        return "warn", f"Failles du processeur sans correctif complet : {_names(open_ones)}", "Mettez à jour le micrologiciel : fwupdmgr update, et le système : noctis update apply"
    return "ok", "Toutes les failles connues du processeur sont traitées", ""


def check_repositories():
    result = util.run(["dnf5", "--dump-repo-config=*"], timeout=30)
    repositories = {name: options for name, options in parse_repositories(result.stdout).items() if options.get("enabled") == "1"}
    if not repositories:
        return "unknown", "La configuration de DNF n'a pas pu être lue", ""
    unsafe = [name for name, options in repositories.items() if options.get("gpgcheck") == "0" or options.get("pkg_gpgcheck") == "0"]
    if unsafe:
        return "fail", f"Dépôts sans vérification de signature : {_names(unsafe)}", "Remettez gpgcheck=1 dans /etc/yum.repos.d"
    counted = [name for name, options in repositories.items() if options.get("countme") == "1"]
    if counted:
        return "warn", f"Comptage hebdomadaire des machines (countme) actif : {_names(counted)}", "sudo dnf config-manager setopt '*.countme=0'"
    return "ok", f"{len(repositories)} dépôts actifs, signatures exigées, comptage (countme) désactivé", ""


def _trust():
    """(trusted key ids, names of packages that a module installs unsigned, pinned by hash)."""
    fingerprints, pinned = [], set()
    document = util.read_json(paths.share() / "keys/trusted-keys.json", {})
    for key in document.get("keys", []) if isinstance(document, dict) else []:
        fingerprints.append(key.get("fingerprint", ""))
    installed = catalog.Installed()
    for module in catalog.load():
        repositories = [item for item in [module.get("repo"), *(module.get("extra_repos") or [])] if isinstance(item, dict)]
        if module["kind"] in catalog.SYSTEM and (repositories or module.get("gpg_fingerprint") or module["kind"] == "archive") and installed.has(module):
            fingerprints.append(module.get("gpg_fingerprint", ""))
            for repository in repositories:
                fingerprints += repository.get("fingerprints", [])
            if module["kind"] == "archive" and module.get("signed") is False:
                pinned.update(module.get("packages", []))
    return trusted_key_ids(fingerprints), pinned


def _built_here():
    """True when the noctis package is the one packaging/install.sh built on this machine (checksum kept by root)."""
    expected = _read("/var/lib/noctis/local-package")
    return bool(expected) and util.run(["rpm", "-q", "--qf", r"%{SHA256HEADER}\n", "noctis"], timeout=20).stdout.strip() == expected


def check_signatures():
    trusted, pinned = _trust()
    if not trusted:
        return "unknown", "Liste des clés de confiance absente", f"Réinstallez {paths.share() / 'keys/trusted-keys.json'}"
    result = util.run(["rpm", "-qa", "--qf", RPM_FORMAT], timeout=90)
    if result.returncode != 0 or not result.stdout:
        return "unknown", "La base des paquets n'a pas pu être lue", "sudo rpm --rebuilddb"
    total = sum(1 for line in result.stdout.splitlines() if not line.startswith("gpg-pubkey\t"))
    unsigned, unknown = untrusted_packages(result.stdout, trusted)
    here = any(name == "noctis" for name, _ in unsigned) and _built_here()
    unsigned = [(name, nvra) for name, nvra in unsigned if not (here and name == "noctis")]
    accepted = [name for name, _ in unsigned if name in pinned]
    unsigned = [nvra for name, nvra in unsigned if name not in pinned]
    foreign = [f"{nvra} (clé {key})" for key, rows in unknown.items() for _, nvra in rows]
    if unsigned:
        return "fail", f"{len(unsigned)} paquets sans signature : {_names(unsigned)}", "Retirez-les (sudo dnf remove …) ou réinstallez-les depuis un dépôt signé"
    if foreign:
        return "warn", f"{len(foreign)} paquets signés par une clé inconnue de Noctis : {_names(foreign, 4)}", "Vérifiez que vous avez ajouté ce dépôt vous-même : rpmkeys --list"
    extra = f" ; {_names(accepted)} : non signé par son éditeur, contrôlé par somme SHA-256" if accepted else ""
    extra += " ; noctis : construit sur cet ordinateur" if here else ""
    return "ok", f"{total} paquets, tous signés par une clé approuvée{extra}", ""


def check_units():
    failed = failed_units(util.run(["systemctl", "--failed", "--output=json", "--no-pager"], timeout=15).stdout)
    mine = failed_units(util.run(["systemctl", "--user", "--failed", "--output=json", "--no-pager"], timeout=15).stdout)
    if not failed and not mine:
        return "ok", "Aucun service en échec", ""
    first = failed[0] if failed else f"--user {mine[0]}"
    return "warn", f"En échec : {_names(failed + mine)}", f"systemctl status {first}"


def check_memory():
    compressed, disks = swaps(_read("/proc/swaps"))
    try:
        mounts = encrypted_mounts(json.loads(util.run(["lsblk", "-J", "-o", "NAME,TYPE,FSTYPE,MOUNTPOINTS"], timeout=15).stdout))
    except ValueError:
        mounts = {}
    if disks and mounts.get("[SWAP]") is False:
        return "warn", f"Échange sur un disque non chiffré ({', '.join(disks)}) : des secrets peuvent y rester", "Utilisez zram seul, ou placez l'échange dans le volume chiffré"
    if not compressed:
        return "warn", "Mémoire compressée (zram) inactive", "sudo dnf install zram-generator-defaults, puis redémarrez"
    return "ok", "Mémoire compressée (zram) active, rien n'est écrit en clair sur le disque", ""


def check_snapshots():
    kind = util.run(["findmnt", "-n", "-o", "FSTYPE", "/"], timeout=10).stdout.strip()
    if kind and kind != "btrfs":
        return "warn", f"Système de fichiers {kind} : pas d'instantanés possibles", "Sauvegardez avec : noctis backup external <disque>"
    folder = Path(paths.system("/etc/snapper/configs"))
    names = sorted(file.name for file in folder.iterdir()) if folder.is_dir() else []
    if "root" not in names:
        return "warn", "Snapper n'est pas configuré pour le système", "sudo snapper -c root create-config /"
    if _active("snapper-cleanup.timer") != "active":
        return "warn", "Le nettoyage des instantanés est arrêté : le disque peut se remplir", "sudo systemctl enable --now snapper-cleanup.timer"
    return "ok", f"Instantanés configurés : {', '.join(names)}", ""


def check_install_report():
    after = util.read_json(paths.system("/var/lib/noctis/after-update.json"), {})
    unfinished = [item.get("step", "?") for item in (after.get("failed") if isinstance(after, dict) else None) or []]
    if unfinished:
        return "warn", f"Dernière mise à jour de Noctis incomplète : {_names(unfinished)}", "Détails : /var/lib/noctis/after-update.json"
    document = util.read_json(paths.system("/var/lib/noctis/install-report.json"))
    if document is None:
        return "unknown", "Pas de rapport d'installation sur cette machine", ""
    failed = report_failures(document)
    if failed:
        return "warn", f"Étapes d'installation incomplètes : {_names(failed)}", "sudo /usr/lib/noctis/install/configure.sh (peut être relancé sans risque)"
    return "ok", f"Installation complète ({len(document.get('steps') or [])} étapes)", ""


def check_updates():
    state = update.cached()
    if update.reboot_required():
        return "warn", "Un redémarrage est nécessaire pour terminer les mises à jour", "Redémarrez quand cela vous arrange"
    if not state["last_check"]:
        return "unknown", "Aucune recherche de mises à jour depuis ce compte", "noctis update check"
    if state["security"]:
        return "warn", f"{state['security']} mises à jour de sécurité en attente", "noctis update apply"
    try:
        age = (time.time() - time.mktime(time.strptime(state["last_check"][:19], "%Y-%m-%dT%H:%M:%S"))) / 86400
    except ValueError:
        age = 0
    if age > 14:
        return "warn", f"Dernière recherche il y a {age:.0f} jours", "noctis update check"
    return "ok", f"À jour côté sécurité, {state['available']} mises à jour ordinaires disponibles", ""


def check_disk():
    usage = shutil.disk_usage(paths.home() if paths.home().is_dir() else "/")
    share = 100 * usage.used / usage.total if usage.total else 0
    free = util.human_size(usage.free)
    if share >= 97:
        return "fail", f"Disque plein à {share:.0f} % ({free} libres)", "Supprimez des fichiers, puis : sudo dnf clean packages, noctis backup list --admin"
    if share >= 90:
        return "warn", f"Disque rempli à {share:.0f} % ({free} libres)", "Faites de la place avant la prochaine mise à jour"
    return "ok", f"{free} libres ({share:.0f} % utilisés)", ""


def check_desktop():
    if not hypr.running():
        return "unknown", "Hyprland ne tourne pas dans cette session : configuration non vérifiée en direct", "noctis config validate"
    from . import configuration
    # Hyprland forgets its errors as soon as a program changes an option: the files are checked too.
    errors = hypr.config_errors() or configuration.validate()["errors"]
    if errors:
        return "warn", f"À corriger : {errors[0].splitlines()[0]}", "noctis config validate, puis corrigez ~/.config/hypr/user.lua"
    return "ok", "Configuration de Hyprland sans erreur", ""


# (id, name, function, what an administrator would see on top of it)
CHECKS = (
    ("selinux", "SELinux", check_selinux, ""),
    ("firewall", "Pare-feu", check_firewall, "les règles chargées (sudo nft list ruleset)"),
    ("security-profile", "Niveau de sécurité", check_security_profile, ""),
    ("luks", "Chiffrement du disque", check_encryption, ""),
    ("secureboot", "Secure Boot", check_secure_boot, ""),
    ("cpu", "Failles du processeur", check_vulnerabilities, ""),
    ("repositories", "Dépôts et comptage", check_repositories, ""),
    ("signatures", "Signatures des paquets", check_signatures, ""),
    ("updates", "Mises à jour", check_updates, ""),
    ("units", "Services", check_units, ""),
    ("zram", "Mémoire d'échange", check_memory, ""),
    ("snapper", "Instantanés", check_snapshots, "la liste et les limites des instantanés (noctis backup list --admin)"),
    ("install-report", "Installation", check_install_report, ""),
    ("disk", "Espace disque", check_disk, ""),
    ("desktop", "Bureau Hyprland", check_desktop, ""),
)


def run(only=None, progress=None):
    """Run the checks in order. One that breaks is reported, it never hides the others."""
    rows = []
    for identifier, name, function, admin in CHECKS:
        if only and identifier not in only:
            continue
        if progress:
            progress(name)
        try:
            status, message, hint = function()
        except NoctisError as error:
            status, message, hint = "unknown", error.message, ""
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            status, message, hint = "unknown", f"Vérification impossible ({type(error).__name__} : {error})", ""
        row = {"id": identifier, "name": name, "status": status, "message": message, "hint": hint,
               "root": bool(admin) and os.geteuid() != 0}
        if row["root"]:
            row["root_detail"] = f"Avec les droits d'administration : {admin}"
        rows.append(row)
    counts = {status: sum(row["status"] == status for row in rows) for status in ("ok", "warn", "fail", "unknown")}
    return {"checks": rows, "summary": counts}
