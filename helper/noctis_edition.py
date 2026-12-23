"""Editions: the same Noctis, adjusted to the machine it runs on.

An edition is data (/usr/share/noctis/editions/<id>.json, plus the files below <id>/files). This
module only places the files listed in FILES and exchanges the service of the power modes. Nothing
here touches the security settings, and going back to "standard" undoes everything.
"""

import hashlib
import json

import noctis_helper as core
import noctis_system as system
from noctis_helper import HelperError, UsageError, log, run

EDITIONS = ("standard", "lite")
SHARE = "/usr/share/noctis/editions"
CONF = "/etc/noctis/edition.conf"
SYSCTL = "/etc/sysctl.d/70-noctis-edition.conf"
RECORD = "/var/lib/noctis/edition-files.json"
# The only files an edition may place.
FIREFOX = "/etc/firefox/defaults/pref/noctis-edition.js"
FILES = (SYSCTL, "/etc/systemd/zram-generator.conf.d/70-noctis-edition.conf", FIREFOX)
# service -> (package, units). Both packages offer the same D-Bus interface and exclude each other.
POWER = {
    "tuned": ("tuned-ppd", ("tuned.service", "tuned-ppd.service")),
    "power-profiles-daemon": ("power-profiles-daemon", ("power-profiles-daemon.service",)),
}


def current():
    name = core.read_conf(core.path(CONF)).get("EDITION")
    return name if name in EDITIONS else "standard"


def definition(identifier):
    document = core.read_json(core.path(f"{SHARE}/{identifier}.json"))
    if not isinstance(document, dict) or document.get("id") != identifier or document.get("power_service") not in POWER:
        raise HelperError(f"Édition {identifier} absente ou non valide.")
    return document


def swap_on_disk():
    """The memory settings suit compressed memory only: on a disk they would slow everything down."""
    rows = core.read_text(core.path("/proc/swaps")).splitlines()[1:]
    return any(row.strip() and not row.startswith("/dev/zram") for row in rows)


def digest(target):
    try:
        return hashlib.sha256(target.read_bytes()).hexdigest()
    except OSError:
        return None


def placed():
    """{path: SHA-256} of the files put in place by an edition."""
    record = core.read_json(core.path(RECORD))
    return {name: value for name, value in record.items() if name in FILES} if isinstance(record, dict) else {}


def place_files(identifier, skip=()):
    """Copy the files of this edition, remove those of another one. A file that the owner wrote or
    changed is theirs: it is kept and reported. Copies, because zram-generator ignores links."""
    kept, record = [], placed()
    for name in FILES:
        target, source = core.path(name), core.path(f"{SHARE}/{identifier}/files{name}")
        present = digest(target)
        if present is not None and present != record.get(name):
            kept.append(name)
            record.pop(name, None)
        elif name not in skip and source.is_file():
            record[name] = digest(source)
            if present != record[name]:
                core.atomic_write(target, source.read_bytes())
        else:
            target.unlink(missing_ok=True)
            record.pop(name, None)
    core.atomic_write(core.path(RECORD), json.dumps(record, indent=1) + "\n")
    return kept


def unsuitable():
    return [name for name in FILES if name != FIREFOX] if swap_on_disk() else []


def label():
    if core.tool("restorecon"):
        run(["restorecon", "-F", CONF, *FILES], check=False)


def installed(package):
    return run(["rpm", "-q", package], check=False).returncode == 0


def set_power_service(wanted, live):
    """Returns a warning, or None. Without the exchange the previous service simply stays."""
    package, units = POWER[wanted]
    other_package, other_units = next(value for name, value in POWER.items() if name != wanted)
    if not installed(package):
        try:
            if installed(other_package):
                system.dnf("swap", other_package, package)
            else:
                system.dnf("install", package)
        except HelperError as error:
            if not installed(package):
                return ("Le service des modes d'alimentation n'a pas été remplacé, l'ancien reste en place. Relancez la même "
                        f"commande avec Internet. {system.dnf_error(error)}")
    now = ["--now"] if live else []
    # The other package is gone, but tuned itself stays installed: it must not keep running.
    for unit in other_units:
        run(["systemctl", "disable", *now, unit], check=False)
    result = run(["systemctl", "enable", *now, *units], check=False)
    if result.returncode != 0:
        return "Le service des modes d'alimentation n'a pas démarré (systemctl status " + units[-1] + ")."
    return None


def verb_edition_apply(args):
    if len(args) != 1 or args[0] not in EDITIONS:
        raise UsageError("Utilisation : edition-apply " + "|".join(EDITIONS) + ".")
    identifier, before = args[0], current()
    wanted = definition(identifier)
    # False in the installer, where the target system is not running.
    live = core.path("/run/systemd/system").is_dir()
    with system.exclusive():
        skip = unsuitable()
        warnings = [f"Conservé tel que vous l'avez écrit : {name}" for name in place_files(identifier, skip)]
        if skip and core.path(f"{SHARE}/{identifier}/files").is_dir():
            warnings.append("Cet ordinateur a un espace d'échange sur disque : les réglages de mémoire, prévus pour zram, ne sont pas posés.")
        if live and SYSCTL in placed():
            run(["sysctl", "-q", "-p", SYSCTL], check=False)
        core.atomic_write(core.path(CONF), f"# Written by \"noctis edition apply\".\nEDITION={identifier}\n")
        problem = set_power_service(wanted["power_service"], live)
        if problem:
            warnings.append(problem)
        label()
    log(f"edition {before} -> {identifier}, {len(warnings)} warning(s)")
    return {"edition": identifier, "previous": before, "warnings": warnings, "reboot_required": before != identifier}


def refresh():
    """After a package update: new content for the files of the active edition."""
    if core.path(CONF).is_file():
        place_files(current(), unsuitable())
        label()


def forget():
    """The package leaves for good, so do its files."""
    for name, value in placed().items():
        if digest(core.path(name)) == value:
            core.path(name).unlink()
    core.path(RECORD).unlink(missing_ok=True)
