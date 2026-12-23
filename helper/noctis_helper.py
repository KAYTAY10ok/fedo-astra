"""Noctis privileged helper: common runtime and command dispatch.

Every launcher in /usr/libexec/noctis imports this module and calls main(<group>).
pkexec selects the polkit action from the launcher path, so a launcher must only ever
accept the verbs of its own group. Rules that hold for the whole helper:

* no shell is ever involved, programs are started from absolute paths with a fixed environment;
* every argument is validated against an allow-list or a strict pattern before use;
* exactly one JSON document is printed on stdout;
* actions are written to the journal (identifier "noctis-helper"), never with secrets.
"""

import contextlib
import fcntl
import importlib
import json
import os
import re
import stat
import subprocess
import sys
import syslog
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

# Only the test-suite changes this prefix; it is deliberately not configurable from outside.
ROOT = ""

ENVIRONMENT = {
    "PATH": "/usr/sbin:/usr/bin",
    "LANG": "C.UTF-8",
    "LC_ALL": "C.UTF-8",
    "HOME": "/root",
    "TERM": "dumb",
}

STRICTNESS = {"daily": 0, "secure-network": 1, "lockdown": 2}

ID_PATTERN = re.compile(r"[a-z0-9][a-z0-9-]{0,47}")


class HelperError(Exception):
    """An expected failure. The message is French and shown to the user as is."""

    def __init__(self, message, code=1, **details):
        super().__init__(message)
        self.code = code
        self.details = details


class UsageError(HelperError):
    def __init__(self, message):
        super().__init__(message, code=2)


# --------------------------------------------------------------------------- paths and files


def path(absolute):
    return Path(ROOT + absolute) if ROOT else Path(absolute)


def ensure_directory(target, mode=0o755):
    """Create missing directories with an explicit mode: the umask of the helper (077) would make
    them unreadable for the services that need them."""
    target = Path(target)
    missing = []
    while not target.exists():
        missing.append(target)
        target = target.parent
    for directory in reversed(missing):
        directory.mkdir(exist_ok=True)
        directory.chmod(mode)


def atomic_write(target, data, mode=0o644):
    """Write through a temporary file in the same directory, then rename."""
    target = Path(target)
    ensure_directory(target.parent)
    if isinstance(data, str):
        data = data.encode("utf-8")
    fd, tmp = tempfile.mkstemp(prefix=f".{target.name}.", dir=target.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fchmod(handle.fileno(), mode)
            os.fsync(handle.fileno())
        os.replace(tmp, target)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    relabel(target)


def relabel(target):
    """Give a file the SELinux label its final path calls for (mkstemp inherits the directory's)."""
    if not ROOT and str(target).startswith(("/etc/", "/usr/", "/opt/")) and tool("restorecon"):
        run(["restorecon", "-F", str(target)], check=False)


def read_text(target, default=""):
    try:
        return Path(target).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return default


def read_json(target, default=None):
    try:
        return json.loads(Path(target).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def write_json(target, data, mode=0o644):
    atomic_write(target, json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n", mode)


def read_conf(target):
    """Parse KEY=value lines; quotes are optional, nothing is expanded or executed."""
    values = {}
    for line in read_text(target).splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        values[key.strip()] = value
    return values


def conf_bool(values, key, default=False):
    raw = values.get(key)
    if raw is None:
        return default
    return raw.strip().lower() in ("yes", "true", "on", "1", "oui")


def require_trusted(target):
    """Refuse configuration that somebody other than root could have written."""
    info = os.stat(target)
    if not ROOT and (info.st_uid != 0 or info.st_mode & (stat.S_IWGRP | stat.S_IWOTH)):
        raise HelperError(f"{target} doit appartenir à root et n'être modifiable que par root.")


# ------------------------------------------------------------------------------- processes


def tool(name):
    """Absolute path of a program, or None when the package is not installed."""
    candidate = f"/usr/bin/{name}"
    return candidate if os.access(candidate, os.X_OK) else None


def run(argv, check=True, timeout=60, stdin=None, env=None, **kwargs):
    """Run a program found in /usr/bin (or given by absolute path) without any shell."""
    program = argv[0] if argv[0].startswith("/") else tool(argv[0])
    if program is None:
        if check:
            raise HelperError(f"Programme requis absent : {argv[0]}.")
        return subprocess.CompletedProcess(argv, 127, "", f"{argv[0]}: not installed")
    try:
        result = subprocess.run(
            [program, *argv[1:]],
            input=stdin,
            stdin=subprocess.DEVNULL if stdin is None else None,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            errors="replace",
            timeout=timeout,
            env=ENVIRONMENT if env is None else env,
            cwd="/",
            umask=0o022,
            **kwargs,
        )
    except subprocess.TimeoutExpired:
        if check:
            raise HelperError(f"{argv[0]} n'a pas répondu en {timeout} s.") from None
        return subprocess.CompletedProcess(argv, 124, "", "timeout")
    if check and result.returncode != 0:
        detail = (result.stderr or result.stdout).strip().splitlines()
        log(f"{Path(program).name} failed with status {result.returncode}: {detail[-1] if detail else ''}", syslog.LOG_ERR)
        raise HelperError(
            f"Échec de {Path(program).name} (code {result.returncode}).",
            detail="\n".join(detail[-12:]),
        )
    return result


def ok(argv, timeout=20, **kwargs):
    return run(argv, check=False, timeout=timeout, **kwargs).returncode == 0


def output(argv, timeout=20, **kwargs):
    result = run(argv, check=False, timeout=timeout, **kwargs)
    return result.stdout.strip() if result.returncode == 0 else ""


def progress(message):
    """Show a step of a long operation to whoever watches; stdout only carries the JSON document."""
    with contextlib.suppress(OSError, ValueError):
        sys.stderr.write(message.rstrip("\n") + "\n")
        sys.stderr.flush()


def log(message, priority=syslog.LOG_INFO):
    message = "".join(ch if ch.isprintable() else " " for ch in message)
    syslog.syslog(priority, message[:900])


# ------------------------------------------------------------------------------------ locks


class Lock:
    """Serialise helpers. Network actions and package actions use different locks so that an
    emergency cut never waits for a package transaction."""

    def __init__(self, name, wait=30.0):
        self.file = path("/run/noctis") / f"{name}.lock"
        self.wait = wait
        self.handle = None

    def __enter__(self):
        ensure_directory(self.file.parent)
        self.handle = open(self.file, "a+", encoding="ascii")
        os.fchmod(self.handle.fileno(), 0o600)
        deadline = time.monotonic() + self.wait
        while True:
            try:
                fcntl.flock(self.handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return self
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    self.handle.close()
                    raise HelperError("Une autre opération Noctis est en cours. Réessayez dans un instant.") from None
                time.sleep(0.1)

    def __exit__(self, *_exc):
        self.handle.close()


# ------------------------------------------------------------------------------- validation


def valid_id(value, what="identifiant"):
    if not isinstance(value, str) or not ID_PATTERN.fullmatch(value):
        raise UsageError(f"{what} invalide.")
    return value


def valid_text(value, what, maximum=80):
    value = value.strip()
    if not value or len(value) > maximum or value.startswith("-") or not all(ch.isprintable() for ch in value):
        raise UsageError(f"{what} invalide (1 à {maximum} caractères imprimables, sans tiret initial).")
    return value


def valid_int(value, low, high, what):
    if not re.fullmatch(r"[0-9]{1,9}", value) or not low <= int(value) <= high:
        raise UsageError(f"{what} invalide (attendu : entre {low} et {high}).")
    return int(value)


def no_arguments(args):
    if args:
        raise UsageError("Cette commande n'accepte aucun argument.")


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def caller_uid():
    for key in ("PKEXEC_UID", "SUDO_UID"):
        raw = _CALLER.get(key, "")
        if re.fullmatch(r"[0-9]{1,10}", raw):
            return int(raw)
    return None


def event_interface():
    """Tunnel interface announced by the NetworkManager dispatcher for a VPN coming up."""
    name = _CALLER.get("VPN_IP_IFACE", "")
    if _CALLER.get("NM_DISPATCHER_ACTION") == "vpn-up" and re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,14}", name):
        return name
    return None


# The only values ever taken from the caller's environment, which is then replaced.
_CALLER = {key: os.environ[key] for key in ("PKEXEC_UID", "SUDO_UID", "VPN_IP_IFACE", "NM_DISPATCHER_ACTION") if key in os.environ}


# --------------------------------------------------------------------------------- dispatch


# Group -> module and functions. Each launcher loads its own module only: a defect in the module
# catalogue, for example, must never prevent an emergency network cut.
GROUPS = {
    "security": ("noctis_security", {"apply": "verb_apply_stricter"}),
    "relax": ("noctis_security", {"apply": "verb_apply_any"}),
    "kill": ("noctis_security", {"net-kill": "verb_net_kill"}),
    "restore": ("noctis_security", {"net-restore": "verb_net_restore"}),
    "vpn": ("noctis_security", {"killswitch": "verb_killswitch"}),
    "state": ("noctis_security", {"refresh": "verb_refresh"}),
    "system": ("noctis_system", {
        "boot-mode": "verb_boot_mode",
        "boot-menu": "verb_boot_menu",
        "brand-apply": "verb_brand_apply",
        "edition-apply": "verb_edition_apply",
        "snapshot-create": "verb_snapshot_create",
        "snapshot-list": "verb_snapshot_list",
        "snapshot-restore": "verb_snapshot_restore",
        "update-apply": "verb_update_apply",
    }),
    "module": ("noctis_modules", {"install": "verb_install", "remove": "verb_remove"}),
    # Started by systemd and the NetworkManager dispatcher only: no polkit action exists for it.
    "boot": ("noctis_security", {"early": "verb_boot_early", "late": "verb_boot_late", "network-event": "verb_network_event"}),
}


def harden_process():
    os.environ.clear()
    os.environ.update(ENVIRONMENT)
    os.umask(0o077)
    os.chdir("/")


def emit(document):
    sys.stdout.write(json.dumps(document, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main(group, argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    harden_process()
    syslog.openlog("noctis-helper", syslog.LOG_PID, syslog.LOG_AUTHPRIV)
    verb = argv[0] if argv else ""
    try:
        module, verbs = GROUPS[group]
        if verb not in verbs:
            raise UsageError("Commande inconnue. Commandes acceptées : " + ", ".join(sorted(verbs)) + ".")
        if len(argv) > 8 or any(len(arg) > 512 or "\0" in arg for arg in argv):
            raise UsageError("Arguments invalides.")
        if os.geteuid() != 0:
            raise HelperError("Cette commande doit être lancée avec les droits d'administration.", code=3)
        if group != "state":
            log(f"{group}: {' '.join(argv)} (uid {caller_uid()})")
        result = getattr(importlib.import_module(module), verbs[verb])(argv[1:]) or {}
        document = {"ok": True, **result}
        code = 0 if document["ok"] else 1
    except HelperError as error:
        log(f"{group}: {verb} failed: {error}", syslog.LOG_WARNING)
        document = {"ok": False, "error": str(error), **error.details}
        code = error.code
    except Exception as error:  # the UI must always receive its JSON document
        log(f"{group}: {verb} crashed: {type(error).__name__}: {error}", syslog.LOG_ERR)
        document = {"ok": False, "error": f"Erreur interne ({type(error).__name__}). Détails : journalctl -t noctis-helper."}
        code = 1
    emit(document)
    return code
