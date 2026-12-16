"""Optional modules (/usr/share/noctis/modules, format in modules/SCHEMA.md).

System kinds are installed by the root helper. Flatpak and pipx stay in the user's home and
never go through it.
"""
import re
from pathlib import Path

from . import paths, privileged, util
from .errors import NoctisError, UsageError

ID = re.compile(r"[a-z0-9][a-z0-9-]{0,40}")
SYSTEM = ("dnf", "repo+dnf", "archive")
USER = ("flatpak", "pipx")
APPLICATION = re.compile(r"[A-Za-z_][\w-]*(\.[A-Za-z_][\w-]*){2,}")
PROJECT = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,80}")


def directory():
    return paths.share() / "modules"


def _valid(document, identifier):
    return (isinstance(document, dict) and document.get("id") == identifier and document.get("kind") in (*SYSTEM, *USER, "docs")
            and isinstance(document.get("name"), str) and isinstance(document.get("packages", []), list)
            and all(isinstance(name, str) for name in document.get("packages", [])))


def load():
    found = []
    for file in sorted(directory().glob("*.json")):
        document = util.read_json(file)
        if ID.fullmatch(file.stem) and _valid(document, file.stem):
            found.append(document)
    return found


def find(identifier):
    if not isinstance(identifier, str) or not ID.fullmatch(identifier):
        raise UsageError(f"Identifiant de module non valide : {identifier!r}")
    document = util.read_json(directory() / f"{identifier}.json")
    if document is None:
        raise NoctisError(f"Module inconnu : {identifier}")
    if not _valid(document, identifier):
        raise NoctisError(f"Description du module {identifier} non valide.")
    return document


class Installed:
    """What is installed, asked once per source and only when a module needs it."""

    def __init__(self):
        self._rpm = self._flatpak = None

    def rpm(self):
        if self._rpm is None:
            self._rpm = set(util.run(["rpm", "-qa", "--qf", "%{NAME}\\n"], timeout=60).stdout.split())
        return self._rpm

    def flatpak(self):
        if self._flatpak is None:
            self._flatpak = set(util.run(["flatpak", "list", "--columns=application"], timeout=30).stdout.split())
        return self._flatpak

    def has(self, module):
        kind, packages = module["kind"], module.get("packages", [])
        if kind == "archive" and module.get("format") == "zip":
            place = paths.system(Path(module.get("install_dir", "/opt/noctis/none")))
            return (place / str(module.get("exec", ""))).is_file()
        if kind in SYSTEM:
            return bool(packages) and self.rpm().issuperset(packages)
        if kind == "flatpak":
            return bool(packages) and self.flatpak().issuperset(packages)
        if kind == "pipx":
            return bool(packages) and (venvs() / packages[0].lower()).is_dir()
        return False


def venvs():
    return paths.home() / ".local/share/pipx/venvs"


def spaced(fingerprint):
    """Fingerprints in groups of four, as publishers print them."""
    compact = re.sub(r"\s", "", fingerprint or "").upper()
    return " ".join(compact[index:index + 4] for index in range(0, len(compact), 4))


def _fedora_key():
    for key in (util.read_json(paths.share() / "keys/trusted-keys.json", {}) or {}).get("keys", []):
        if "fedora" in str(key.get("used_for", "")).lower().split(",")[0]:
            return key.get("fingerprint", "")
    return ""


def describe(module, installed):
    """A module as the interface shows it."""
    anchor = module.get("gpg_fingerprint") or ("" if module["kind"] != "dnf" else _fedora_key())
    row = dict(module, category=module.get("category_label") or module.get("category", ""), category_id=module.get("category", ""),
               trust_anchor=spaced(anchor), installed=installed.has(module), installable=module["kind"] != "docs")
    if not anchor and module.get("sha256"):
        row["trust_anchor"] = f"SHA-256 {module['sha256']}"
    elif not anchor and module["kind"] == "pipx":
        row["trust_anchor"] = "SHA-256 de chaque fichier (verrou fourni par Noctis)"
    for key in ("size_hint", "risk", "homepage", "source", "description"):
        row.setdefault(key, "")
    return row


def listing():
    installed = Installed()
    return [describe(module, installed) for module in load()]


def info(identifier):
    return describe(find(identifier), Installed())


def summary(row):
    """What must be read before saying yes: origin, key, size and risk."""
    lines = [f"{row['name']} ({row['category']})", f"  {row['description']}", f"  Paquets   : {', '.join(row.get('packages', [])) or '-'}",
             f"  Source    : {row['source'] or '-'}", f"  Confiance : {row['trust_anchor'] or 'aucune signature'}",
             f"  Taille    : {row['size_hint'] or 'inconnue'}", f"  À savoir  : {row['risk'] or '-'}"]
    if row.get("flathub_verified") is False:
        lines.append("  Attention : sur Flathub, ce paquet n'est pas publié par les auteurs du logiciel.")
    if row.get("signed") is False:
        lines.append("  Attention : fichiers non signés par leur éditeur, vérifiés seulement par somme SHA-256.")
    return "\n".join(lines)


def _flatpak(*arguments):
    if not util.have("flatpak"):
        raise NoctisError("Flatpak n'est pas installé.")
    return util.chatter(["flatpak", *arguments])


def _checked(packages, pattern):
    """These names end up in an argument list: an option must never be mistaken for one."""
    if not packages or not all(pattern.fullmatch(name) for name in packages):
        raise NoctisError("Nom de paquet non valide dans la description du module.")
    return packages


def _install_flatpak(module):
    packages = _checked(module["packages"], APPLICATION)
    reference = paths.share() / "keys/modules/flathub.flatpakrepo"
    if not reference.is_file():
        raise NoctisError(f"Définition du dépôt Flathub absente : {reference}")
    util.progress("Dépôt Flathub (clé fournie par Noctis)…")
    if _flatpak("remote-add", "--user", "--if-not-exists", "--from", "flathub", reference) != 0:
        raise NoctisError("Le dépôt Flathub n'a pas pu être ajouté.")
    util.progress(f"Téléchargement et installation : {', '.join(packages)}…")
    if _flatpak("install", "--user", "--noninteractive", "-y", "flathub", *packages) != 0:
        raise NoctisError("L'installation Flatpak a échoué (détails ci-dessus).")


def _install_pipx(module):
    name = _checked(module["packages"][:1], PROJECT)[0]
    lock = str(module.get("lock", ""))
    file = directory() / lock
    if not lock or ".." in Path(lock).parts or Path(lock).is_absolute() or not file.is_file():
        raise NoctisError("Verrou de versions absent : installation refusée, rien ne garantirait les fichiers téléchargés.")
    if not util.have("pipx"):
        raise NoctisError("pipx n'est pas installé : sudo dnf install pipx")
    util.progress(f"Installation de {name} dans votre dossier personnel…")
    if util.chatter(["pipx", "install", name, "--lock", file]) != 0:
        raise NoctisError("L'installation pipx a échoué (détails ci-dessus).")


def install(identifier):
    module = find(identifier)
    state = Installed()
    for other in module.get("conflicts", []):
        if any(item["id"] == other and state.has(item) for item in load()):
            raise NoctisError(f"Retirez d'abord le module {other} : il est incompatible avec {identifier}.")
    answer = {}
    if module["kind"] == "docs":
        return {"id": identifier, "installed": False, "steps": module.get("steps", []), "reboot_required": False}
    if module["kind"] in SYSTEM:
        util.progress(f"Installation de {module['name']}…")
        answer = privileged.call("module", "install", identifier, live=True)
    elif not state.has(module):
        (_install_flatpak if module["kind"] == "flatpak" else _install_pipx)(module)
    if not Installed().has(module):
        raise NoctisError(f"{module['name']} n'est pas installé malgré l'absence d'erreur.")
    util.progress(f"{module['name']} est installé.")
    return {"id": identifier, "installed": True, "steps": module.get("steps", []),
            "reboot_required": bool(answer.get("reboot_required", module.get("reboot", False)))}


def remove(identifier):
    module = find(identifier)
    if module["kind"] == "docs":
        return {"id": identifier, "installed": False, "steps": module.get("steps", [])}
    if module["kind"] in SYSTEM:
        util.progress(f"Retrait de {module['name']}…")
        answer = privileged.call("module", "remove", identifier, live=True)
        return {"id": identifier, "installed": Installed().has(module), "removed": answer.get("removed", [])}
    if not Installed().has(module):
        raise NoctisError(f"{module['name']} n'est pas installé.")
    if module["kind"] == "flatpak":
        code = _flatpak("uninstall", "--user", "--noninteractive", "-y", *_checked(module["packages"], APPLICATION))
    else:
        code = util.chatter(["pipx", "uninstall", _checked(module["packages"][:1], PROJECT)[0]])
    if code != 0:
        raise NoctisError(f"Le retrait de {module['name']} a échoué (détails ci-dessus).")
    return {"id": identifier, "installed": False, "removed": module["packages"]}
