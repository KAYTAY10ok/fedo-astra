"""Calls to the root helper. Each launcher has its own polkit action (docs/CONTRACTS.md section 5)."""
import json
import os

from . import paths, util
from .errors import AuthError, NoctisError

GROUPS = ("security", "relax", "kill", "restore", "vpn", "state", "system", "module")


def launcher(group):
    if group not in GROUPS:
        raise ValueError(group)
    return paths.libexec() / f"noctis-helper-{group}"


def available(group):
    return launcher(group).is_file()


def _document(text):
    """The helper prints one JSON document, on the last non-empty line."""
    try:
        document = json.loads(util.last_line(text))
    except ValueError:
        return None
    return document if isinstance(document, dict) else None


def call(group, *arguments, timeout=None, live=False):
    """Run one helper verb and return its document. live: let its progress reach the terminal.

    No timeout by default: the user may need a while to type a password.
    """
    program = launcher(group)
    if not program.is_file():
        raise NoctisError(f"Assistant d'administration absent : {program}")
    command = [program, *arguments]
    if os.geteuid() != 0:
        if not util.have("pkexec"):
            raise NoctisError("pkexec est absent : relancez la commande avec sudo.")
        command.insert(0, "pkexec")
    result = util.stream(command) if live else util.run(command, timeout=timeout)
    document, code = _document(result.stdout), result.returncode
    if document is None:
        # pkexec: 126 when the dialog was dismissed, 127 when the authorisation was denied.
        if code in (126, 127) and command[0] == "pkexec":
            if "authentication agent" in (result.stderr or ""):
                raise AuthError("Aucun agent d'authentification dans cette session : relancez la commande avec sudo.")
            raise AuthError("Autorisation refusée ou annulée.")
        if code == 124:
            raise NoctisError(result.stderr)
        raise NoctisError("L'assistant d'administration n'a pas répondu correctement (journalctl -t noctis-helper).",
                          detail=util.last_line(result.stderr))
    if code != 0 or document.get("ok") is False:
        message = document.pop("error", None) or f"L'opération a échoué (code {code})."
        document.pop("ok", None)
        raise NoctisError(message, code=code if code in (1, 2, 3) else 1, **document)
    document.pop("ok", None)
    return document
