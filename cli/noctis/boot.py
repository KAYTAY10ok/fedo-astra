"""Boot experience and GRUB menu. Reading needs no privilege, changing goes through the helper."""
import struct
from pathlib import Path

from . import paths, privileged, util
from .errors import UsageError

MODES = ("cinematic", "performance")
DEFAULTS = ("fedora", "windows", "saved")
_GLOBAL_VARIABLE = "8be4df61-93ca-11d2-aa0d-00e098032b8c"


def _values(path):
    values = {}
    try:
        text = Path(paths.system(path)).read_text("utf-8", errors="replace")
    except OSError:
        return values
    for line in text.splitlines():
        key, separator, value = line.strip().partition("=")
        if separator and not key.startswith("#"):
            values[key.strip()] = value.strip().strip("\"'")
    return values


def firmware_entries():
    """Descriptions of the UEFI boot entries, read from the variables themselves."""
    found = []
    directory = Path(paths.system("/sys/firmware/efi/efivars"))
    for file in sorted(directory.glob(f"Boot[0-9A-F][0-9A-F][0-9A-F][0-9A-F]-{_GLOBAL_VARIABLE}")):
        try:
            data = file.read_bytes()
        except OSError:
            continue
        # 4 bytes added by efivarfs, then EFI_LOAD_OPTION: attributes, path length, UTF-16 text.
        if len(data) < 12:
            continue
        text = data[10:]
        end = next((index for index in range(0, len(text) - 1, 2) if text[index:index + 2] == b"\0\0"), len(text) & ~1)
        if struct.unpack("<I", data[4:8])[0] & 1:
            found.append(text[:end].decode("utf-16-le", "replace"))
    return found


def has_windows():
    if any("windows" in entry.lower() for entry in firmware_entries()):
        return True
    choices = util.read_json(paths.etc() / "install-choices.json", {})
    return isinstance(choices, dict) and choices.get("dual_boot") in (True, "true")


def status():
    grub = _values("/etc/default/grub")
    theme = _values("/etc/plymouth/plymouthd.conf").get("Theme", "")
    default = grub.get("GRUB_DEFAULT", "0")
    timeout = grub.get("GRUB_TIMEOUT", "")
    # Same reading as the helper: "saved" only means "last choice" when GRUB records that choice.
    remembers = default == "saved" and grub.get("GRUB_SAVEDEFAULT", "").lower() in ("true", "yes", "1")
    chosen = "saved" if remembers else "windows" if default.startswith("osprober-") else "fedora"
    entries = [name for name in DEFAULTS if name != "windows" or has_windows() or chosen == "windows"]
    if theme:
        mode = "performance" if theme == "noctis-minimal" else "cinematic"
    else:
        defaults = util.read_json(paths.etc() / "defaults.json", {})
        mode = defaults.get("boot_mode") if isinstance(defaults, dict) and defaults.get("boot_mode") in MODES else "cinematic"
    return {"mode": mode, "theme": theme or None, "timeout": int(timeout) if timeout.isdigit() else None, "default": chosen,
            "entries": entries, "configured": bool(grub)}


def set_mode(mode):
    if mode not in MODES:
        raise UsageError("Mode de démarrage inconnu : cinematic ou performance")
    util.progress("Préparation du démarrage (l'image de démarrage est reconstruite, cela peut prendre une minute)…")
    answer = privileged.call("system", "boot-mode", mode)
    return {**status(), "reboot_required": bool(answer.get("reboot_required", True))}


def set_menu(timeout=None, default=None):
    arguments = []
    if timeout is not None:
        if not 0 <= timeout <= 60:
            raise UsageError("Le délai du menu doit être compris entre 0 et 60 secondes.")
        arguments += ["--timeout", str(timeout)]
    if default is not None:
        if default not in DEFAULTS:
            raise UsageError("Entrée par défaut inconnue : fedora, windows ou saved")
        arguments += ["--default", default]
    if not arguments:
        raise UsageError("Précisez --timeout et/ou --default.")
    privileged.call("system", "boot-menu", *arguments)
    return status()
