"""Updates: an explicit check, its cached result, and the privileged transaction."""
import json
import re

from . import paths, privileged, util
from .errors import AuthError, NoctisError

TIMER = "dnf5-automatic.timer"
_NEVRA = re.compile(r"(.+)-(?:\d+:)?[^-]+-[^-]+\.[^.]+")


def _cache():
    return paths.cache() / "updates.json"


def _json(command, timeout=300):
    """Output of a dnf5 command as JSON. Empty output means "nothing to report", unless the command
    failed (check-upgrade answers 100 when there is something to install)."""
    result = util.run(command, timeout=timeout)
    if result.returncode == 127:
        raise NoctisError("dnf5 n'est pas installé.")
    text = result.stdout.strip()
    if not text and result.returncode not in (0, 100):
        _fail(result)
    try:
        return json.loads(text) if text else None
    except ValueError:
        return None if result.returncode == 0 else _fail(result)


def _fail(result):
    raise NoctisError(f"La recherche de mises à jour a échoué : {util.last_line(result.stderr, 'dépôts injoignables ?')}")


def packages_of(upgrades, advisories):
    """Merge "check-upgrade" and the security advisories into the list shown to the user."""
    names = set()
    for item in advisories if isinstance(advisories, list) else []:
        match = _NEVRA.fullmatch(str(item.get("nevra", ""))) if isinstance(item, dict) else None
        if match and item.get("type", "security") == "security":
            names.add(match[1])
    rows = upgrades.get("upgrades", []) if isinstance(upgrades, dict) else []
    found = [{"name": row["name"], "version": re.sub(r"^\d+:", "", str(row.get("evr", ""))), "security": row["name"] in names,
              "source": row.get("repository", "")} for row in rows if isinstance(row, dict) and row.get("name")]
    unique = {(row["name"], row["version"]): row for row in found}
    return sorted(unique.values(), key=lambda row: (not row["security"], row["name"].lower()))


def flatpaks():
    """Pending updates of the user's own Flatpak applications."""
    if not util.have("flatpak") or not util.run(["flatpak", "list", "--user", "--columns=application"], timeout=20).stdout.strip():
        return []
    result = util.run(["flatpak", "remote-ls", "--user", "--updates", "--columns=application,version"], timeout=120)
    rows = [line.split("\t") for line in result.stdout.splitlines() if line.strip()]
    return [{"name": row[0].strip(), "version": row[1].strip() if len(row) > 1 else "", "security": False, "source": "flatpak"} for row in rows]


def reboot_required():
    try:
        document = _json(["dnf5", "-C", "-q", "needs-restarting", "--json"], 60)
    except NoctisError:
        return False
    return any(isinstance(row, dict) and row.get("reboot_required") is True for row in document) if isinstance(document, list) else False


def _save(packages):
    document = {"available": len(packages), "security": sum(row["security"] for row in packages), "packages": packages,
                "last_check": util.now()}
    util.write_json(_cache(), document)
    return document


def cached():
    """Result of the last check, without any network access."""
    document = util.read_json(_cache(), {})
    if not isinstance(document, dict) or not isinstance(document.get("packages"), list):
        return {"available": None, "security": None, "packages": [], "last_check": None}
    return document


def check(refresh=True):
    """Ask the repositories. This is the only update command that uses the network by itself."""
    prefix = ["dnf5", "-q", *(["--refresh"] if refresh else [])]
    upgrades = _json([*prefix, "check-upgrade", "--json"])
    advisories = _json(["dnf5", "-q", "-C", "advisory", "list", "--updates", "--security", "--json"], 120)
    return {**_save(packages_of(upgrades, advisories) + flatpaks()), "reboot_required": reboot_required(), **automatic()}


def status():
    return {**cached(), "reboot_required": reboot_required(), **automatic()}


def apply(offline=False):
    util.progress("Installation des mises à jour…")
    answer = privileged.call("system", "update-apply", *(["--offline"] if offline else []), live=True)
    warnings = list(answer.pop("warnings", None) or [])
    if flatpaks() and util.chatter(["flatpak", "update", "--user", "--noninteractive", "-y"]) != 0:
        warnings.append("Certaines applications Flatpak n'ont pas pu être mises à jour.")
    try:
        # The transaction is done: look again in the metadata that is already there.
        remaining = _save([] if offline else packages_of(_json(["dnf5", "-q", "check-upgrade", "--json"]), None) + flatpaks())
    except NoctisError:
        remaining = cached()
    return {**remaining, "reboot_required": reboot_required(), **answer, "warnings": warnings}


def automatic():
    """State of the automatic security updates."""
    result = util.run(["systemctl", "is-enabled", TIMER], timeout=10)
    word = result.stdout.strip()
    return {"auto": word == "enabled", "auto_available": word not in ("", "not-found")}


def auto_status():
    state = automatic()
    return {"auto": state["auto"], "available": state["auto_available"]}


def set_automatic(enabled):
    if not automatic()["auto_available"]:
        raise NoctisError("Les mises à jour automatiques (dnf5-plugin-automatic) ne sont pas installées.")
    # systemd asks polkit itself: no helper verb is needed for a plain unit change.
    result = util.run(["systemctl", "enable" if enabled else "disable", "--now", TIMER], timeout=None)
    if result.returncode != 0:
        text = result.stderr.lower()
        if "authentication" in text or "access denied" in text or "not authorized" in text or "permission" in text:
            raise AuthError("Autorisation refusée ou annulée.")
        raise NoctisError(f"Modification impossible : {util.last_line(result.stderr)}")
    return auto_status()
