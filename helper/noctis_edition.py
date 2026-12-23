"""Editions: the same Noctis, adjusted to the machine it runs on.

An edition is data (/usr/share/noctis/editions/<id>.json, plus the files below <id>/files). This
module only places the files listed in FILES and exchanges the service of the power modes. Nothing
here touches the security settings, and going back to "standard" undoes everything.
"""

import os

import noctis_helper as core
import noctis_system as system
from noctis_helper import HelperError, UsageError, log, run

EDITIONS = ("standard", "lite")
SHARE = "/usr/share/noctis/editions"
CONF = "/etc/noctis/edition.conf"
SYSCTL = "/etc/sysctl.d/70-noctis-edition.conf"
# The only files an edition may place. They are links: a package update changes their content.
FILES = (SYSCTL, "/etc/systemd/zram-generator.conf.d/70-noctis-edition.conf")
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


def place_files(identifier, skip=()):
    """Link the files of this edition, remove the links of another one. A file written by the owner
    under the same name is theirs: it is kept and reported."""
    kept = []
    for name in FILES:
        target, source = core.path(name), f"{SHARE}/{identifier}/files{name}"
        if target.exists() and not target.is_symlink():
            kept.append(name)
            continue
        if name not in skip and core.path(source).is_file():
            if target.is_symlink() and os.readlink(target) == source:
                continue
            core.ensure_directory(target.parent)
            target.unlink(missing_ok=True)
            target.symlink_to(source)
        else:
            target.unlink(missing_ok=True)
    return kept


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
        skip = FILES if swap_on_disk() else ()
        warnings = [f"Conservé tel que vous l'avez écrit : {name}" for name in place_files(identifier, skip)]
        if skip and core.path(f"{SHARE}/{identifier}/files").is_dir():
            warnings.append("Cet ordinateur a un espace d'échange sur disque : les réglages de mémoire, prévus pour zram, ne sont pas posés.")
        if live and core.path(SYSCTL).is_symlink():
            run(["sysctl", "-q", "-p", SYSCTL], check=False)
        core.atomic_write(core.path(CONF), f"# Written by \"noctis edition apply\".\nEDITION={identifier}\n")
        problem = set_power_service(wanted["power_service"], live)
        if problem:
            warnings.append(problem)
        if core.tool("restorecon"):
            run(["restorecon", "-F", CONF, *FILES], check=False)
    log(f"edition {before} -> {identifier}, {len(warnings)} warning(s)")
    return {"edition": identifier, "previous": before, "warnings": warnings, "reboot_required": before != identifier}


def forget():
    """The package leaves for good: no link may keep pointing at files that disappear."""
    for name in FILES:
        target = core.path(name)
        if target.is_symlink() and os.readlink(target).startswith(SHARE + "/"):
            target.unlink()

