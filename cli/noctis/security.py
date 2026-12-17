"""Security profiles, emergency network cut and VPN: thin layer over the helper and NetworkManager."""
import re
from pathlib import Path

from . import paths, privileged, util
from .errors import AuthError, NoctisError, UsageError

STRICTNESS = {"daily": 0, "secure-network": 1, "lockdown": 2}
# Interfaces that exist without any link to the outside.
_VIRTUAL = re.compile(r"^(lo|virbr|vnet|veth|docker|podman|br-|tap|dummy)")


# Profiles -------------------------------------------------------------------------------------

def _conf():
    values = {}
    try:
        text = (paths.etc() / "security.conf").read_text("utf-8")
    except (OSError, UnicodeDecodeError):
        return values
    for line in text.splitlines():
        key, separator, value = line.partition("=")
        if separator and not line.lstrip().startswith("#"):
            values[key.strip()] = value.strip().strip("\"'")
    return values


def configured():
    """Same rule as the helper: an unreadable value counts as the strictest profile."""
    if not (paths.etc() / "security.conf").exists():
        return "daily"
    value = _conf().get("PROFILE", "")
    return value if value in STRICTNESS else "lockdown"


def definitions():
    active, rows = configured(), []
    for identifier, level in STRICTNESS.items():
        document = util.read_json(paths.share() / f"profiles/security/{identifier}.json", {})
        if not isinstance(document, dict) or not document:
            continue
        rows.append({"id": identifier, "name": document.get("name", identifier), "description": document.get("description", ""),
                     "details": document.get("details", []), "limits": document.get("limits", []), "level": level,
                     "active": identifier == active})
    return rows


def name_of(identifier):
    return next((row["name"] for row in definitions() if row["id"] == identifier), identifier)


def selinux():
    try:
        return "enforcing" if Path("/sys/fs/selinux/enforce").read_text().strip() == "1" else "permissive"
    except OSError:
        return "disabled"


def _observed():
    """What an ordinary user can see when the helper has not written its report."""
    try:
        active = [item for item in connections() if item["active"]]
    except NoctisError:
        active = []  # no NetworkManager, hence no connection of its own
    firewall = util.run(["systemctl", "is-active", "firewalld.service"], timeout=8).stdout.strip() == "active"
    return {"profile": configured(), "selinux": selinux(), "firewall": "running" if firewall else "stopped", "panic": None,
            "vpn": {"active": bool(active), "name": active[0]["name"] if active else None, "killswitch": None},
            "network_cut": None, "usbguard": None, "updated": None, "partial": True}


def state(refresh=False):
    """Live state for the indicators. The helper owns the report; refreshing it needs no password."""
    if refresh or not (paths.run() / "security-state.json").is_file():
        try:
            document = privileged.call("state", "refresh", timeout=20)
            if isinstance(document.get("state"), dict):
                return document["state"]
        except NoctisError:
            pass
    document = util.read_json(paths.run() / "security-state.json")
    return document if isinstance(document, dict) and document.get("profile") in STRICTNESS else _observed()


def _after(answer):
    """Helper answers carry the new state; keep the rest (warnings, notes) beside it."""
    fresh = answer.pop("state", None)
    return {**answer, **(fresh if isinstance(fresh, dict) else state())}


def apply(identifier):
    if identifier not in STRICTNESS:
        raise UsageError(f"Niveau de sécurité inconnu : {identifier} (daily, secure-network ou lockdown)")
    # The helper compares again: this only selects the launcher, hence the polkit question.
    relax = STRICTNESS[identifier] < STRICTNESS[configured()]
    return _after(privileged.call("relax" if relax else "security", "apply", identifier))


# Network --------------------------------------------------------------------------------------

def links():
    """Network interfaces with their real state, without any external program."""
    found = []
    root = paths.system("/sys/class/net")
    for directory in sorted(root.iterdir()) if root.is_dir() else []:
        if directory.name == "lo" or not directory.is_dir():
            continue

        def value(name, directory=directory):
            try:
                return (directory / name).read_text().strip()
            except OSError:
                return ""
        kind = "wifi" if (directory / "wireless").exists() else "virtual" if _VIRTUAL.match(directory.name) else \
            "tunnel" if (directory / "tun_flags").exists() or "wireguard" in value("uevent") else "ethernet"
        found.append({"name": directory.name, "type": kind, "up": value("operstate") == "up" or value("carrier") == "1"})
    return found


def radios():
    found = []
    root = paths.system("/sys/class/rfkill")
    for directory in sorted(root.iterdir()) if root.is_dir() else []:
        try:
            kind, soft, hard = ((directory / name).read_text().strip() for name in ("type", "soft", "hard"))
        except OSError:
            continue
        found.append({"type": kind, "blocked": soft == "1" or hard == "1", "hardware": hard == "1"})
    return found


def default_routes():
    """Interfaces that carry a default route, IPv4 then IPv6."""
    found = []
    try:
        for line in Path(paths.system("/proc/net/route")).read_text().splitlines()[1:]:
            fields = line.split()
            if len(fields) > 7 and fields[1] == fields[7] == "00000000":
                found.append(fields[0])
    except OSError:
        pass
    try:
        for line in Path(paths.system("/proc/net/ipv6_route")).read_text().splitlines():
            fields = line.split()
            # The kernel keeps an unreachable default route on lo.
            if len(fields) > 9 and set(fields[0]) == {"0"} and fields[1] == "00" and fields[9] != "lo":
                found.append(fields[9])
    except OSError:
        pass
    return sorted(set(found))


def network_status():
    return {**state(), "interfaces": links(), "radios": radios(), "default_routes": default_routes()}


def _cut_checks(answer):
    """Verification shown to the user: the helper's report, checked again from this side."""
    filtered = answer.get("packet_filter") is True
    remaining = list(answer.get("remaining_interfaces") or [])
    loud = list(answer.get("remaining_radios") or []) or sorted({item["type"] for item in radios() if not item["blocked"]})
    physical = [item["name"] for item in links() if item["type"] in ("wifi", "ethernet")]
    routes = default_routes()
    return [
        {"name": "firewall", "label": "Filtre de coupure chargé", "ok": filtered,
         "detail": "Tout paquet entrant ou sortant est rejeté" if filtered else "La table nftables de coupure est absente"},
        {"name": "links", "label": "Interfaces réseau désactivées", "ok": not remaining,
         "detail": "Encore actives : " + ", ".join(remaining) if remaining else ", ".join(physical) or "Aucune interface physique"},
        {"name": "radios", "label": "Radios coupées", "ok": not loud,
         "detail": "Encore allumées : " + ", ".join(loud) if loud else "Wi-Fi, Bluetooth et modem éteints" if radios() else "Aucune radio sur cette machine"},
        {"name": "route", "label": "Aucune route vers l'extérieur", "ok": not routes,
         "detail": "Route restante par " + ", ".join(routes) if routes else ""},
    ]


def cut():
    answer = privileged.call("kill", "net-kill", timeout=60)
    checks = _cut_checks(answer)
    verified = answer.get("verified") is True and all(check["ok"] for check in checks)
    document = {**_after(answer), "verified": verified, "checks": checks}
    if not verified:
        failed = [f"{check['label']} : {check['detail']}" for check in checks if not check["ok"]] or answer.get("warnings") or ["contrôle incomplet"]
        raise NoctisError("Coupure demandée mais non vérifiée. " + " ; ".join(failed), **document)
    return document


def restore():
    answer = privileged.call("restore", "net-restore")
    fresh = _after(answer)
    up = [item["name"] for item in links() if item["up"] and item["type"] != "virtual"]
    checks = [{"name": "firewall", "label": "Filtre de coupure retiré", "ok": not fresh.get("panic"), "detail": ""},
              {"name": "links", "label": "Interfaces réseau rétablies", "ok": bool(up),
               "detail": ", ".join(up) if up else "Aucun lien actif pour l'instant : choisissez un réseau ou branchez un câble"}]
    return {**fresh, "verified": not fresh.get("panic"), "checks": checks}


# VPN ------------------------------------------------------------------------------------------

def split_terse(line):
    """Fields of "nmcli --terse --escape yes"."""
    fields, current, escaped = [], "", False
    for char in line:
        if escaped:
            current, escaped = current + char, False
        elif char == "\\":
            escaped = True
        elif char == ":":
            fields.append(current)
            current = ""
        else:
            current += char
    return [*fields, current]


def _nmcli(*arguments, timeout=15):
    if not util.have("nmcli"):
        raise NoctisError("NetworkManager (nmcli) n'est pas installé.")
    return util.run(["nmcli", *arguments], timeout=timeout)


def connections():
    """VPN connections known to NetworkManager."""
    result = _nmcli("--terse", "--escape", "yes", "--fields", "UUID,TYPE,ACTIVE,STATE,NAME", "connection", "show")
    if result.returncode != 0:
        raise NoctisError(f"NetworkManager ne répond pas : {util.last_line(result.stderr, 'service arrêté ?')}")
    found = []
    for line in result.stdout.splitlines():
        fields = split_terse(line)
        if len(fields) < 5 or fields[1] not in ("vpn", "wireguard"):
            continue
        uuid, kind, active, progress = fields[:4]
        if kind == "vpn":
            service = _nmcli("--get-values", "vpn.service-type", "connection", "show", "uuid", uuid).stdout.strip()
            kind = service.rsplit(".", 1)[-1] or "vpn"
        found.append({"name": ":".join(fields[4:]), "uuid": uuid, "type": kind, "active": active == "yes" and progress in ("activated", "")})
    return sorted(found, key=lambda item: item["name"].lower())


def vpn_listing():
    return {"vpns": connections(), "killswitch": bool((state().get("vpn") or {}).get("killswitch"))}


def _refused(text):
    return "not authorized" in text.lower() or "insufficient privileges" in text.lower() or "non autoris" in text.lower()


def vpn_up(name, ask=False):
    target = next((item for item in connections() if name in (item["name"], item["uuid"])), None)
    if target is None:
        raise NoctisError(f"VPN inconnu : {name}")
    if not target["active"]:
        command = ["--wait", "45", *(["--ask"] if ask else []), "connection", "up", "uuid", target["uuid"]]
        if ask:
            code, text = util.interactive(["nmcli", *command]), ""
        else:
            result = _nmcli(*command, timeout=60)
            code, text = result.returncode, result.stderr.strip() or result.stdout.strip()
        if code != 0:
            if _refused(text):
                raise AuthError("NetworkManager a refusé la connexion à ce compte.")
            raise NoctisError(f"Connexion à « {target['name']} » impossible" + (f" : {util.last_line(text)}" if text else "."))
    return state(refresh=True)


def vpn_down(name=None):
    active = [item for item in connections() if item["active"] and name in (None, item["name"], item["uuid"])]
    if name is not None and not active:
        raise NoctisError(f"Ce VPN n'est pas connecté : {name}")
    for item in active:
        result = _nmcli("--wait", "15", "connection", "down", "uuid", item["uuid"], timeout=25)
        if result.returncode != 0:
            raise (AuthError if _refused(result.stderr) else NoctisError)(
                f"Déconnexion de « {item['name']} » impossible : {util.last_line(result.stderr)}")
    return state(refresh=True)


def killswitch(enabled):
    return _after(privileged.call("vpn", "killswitch", "on" if enabled else "off"))
