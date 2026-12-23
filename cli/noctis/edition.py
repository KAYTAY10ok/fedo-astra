"""Editions: the same Noctis adjusted to the machine. Reading needs no privilege, changing goes through the helper."""
from . import boot, paths, privileged, state, util
from .errors import NoctisError, UsageError

ORDER = ("standard", "lite")
LIGHT_GIB = 6  # same limit as the installer (detect.low_memory)


def current():
    name = boot._values(paths.etc() / "edition.conf").get("EDITION")
    return name if name in ORDER else ORDER[0]


def definition(identifier):
    if identifier not in ORDER:
        raise UsageError(f"Édition inconnue : {identifier}. Éditions : {', '.join(ORDER)}.")
    document = util.read_json(paths.share() / f"editions/{identifier}.json")
    if not isinstance(document, dict) or document.get("id") != identifier:
        raise NoctisError(f"Édition {identifier} absente : mettez Noctis à jour.")
    return document


def advised():
    """The edition that suits the memory of this machine."""
    try:
        with open(paths.system("/proc/meminfo"), encoding="ascii") as file:
            total = next(int(line.split()[1]) for line in file if line.startswith("MemTotal:"))
    except (OSError, StopIteration, ValueError, IndexError):
        return ORDER[0]
    return "lite" if total < LIGHT_GIB * 1024 * 1024 else ORDER[0]


def listing():
    active, best = current(), advised()
    return [{**{key: item.get(key) for key in ("id", "name", "description", "graphics_profile")},
             "active": item["id"] == active, "advised": item["id"] == best} for item in map(definition, ORDER)]


def apply_system(identifier):
    definition(identifier)
    return privileged.call("system", "edition-apply", identifier, live=True)


def follow(document, identifier):
    """Edit the user state: Lite brings its light profile and remembers the one to give back."""
    wanted, usual = definition(identifier)["graphics_profile"], state.current_profile(document)
    if identifier == ORDER[0]:
        # A profile chosen while the other edition was active is a choice: it stays.
        before = document.pop("profile_before_edition", None)
        if before and usual == before.get("applied"):
            document["graphics_profile"] = before.get("usual") or wanted
    elif usual != wanted:
        document["profile_before_edition"] = {"usual": usual, "applied": wanted}
        document["graphics_profile"] = wanted
        document.pop("profile_before_boot", None)
