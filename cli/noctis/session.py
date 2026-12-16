"""Start of a Hyprland session: generated files, terminal layout preset, programs of the profile.

Presets are data (/usr/share/noctis/hypr/sessions/<id>.json): terminals opened in order, each one
placed by splitting the area of an earlier one.
"""
import contextlib
import os
import re
import shlex
import time
from pathlib import Path

from . import engine, hypr, paths, profiles, schema, state, util
from .errors import NoctisError

TILE = re.compile(r"noctis-tile-[a-z0-9-]{1,40}")
SIDES = {"right": "r", "down": "d", "left": "l", "up": "u"}
OPEN_TIMEOUT = 6.0


# First files ----------------------------------------------------------------------------------

def boot_profile():
    """Profile asked for by the boot menu entry (noctis.profile=performance), for this boot only."""
    try:
        line = Path(paths.system("/proc/cmdline")).read_text()
    except OSError:
        return None
    match = re.search(r"(?:^|\s)noctis\.profile=([a-z0-9-]+)(?:\s|$)", line)
    return match[1] if match and schema.ID.fullmatch(match[1]) and profiles.is_builtin(match[1]) else None


def follow_boot(document, wanted):
    """Apply the boot menu's choice without forgetting the user's own. True when something changed."""
    usual = document.get("profile_before_boot")
    if wanted:
        if state.current_profile(document) == wanted or usual:
            return False
        document["profile_before_boot"] = state.current_profile(document)
        document["graphics_profile"] = wanted
        return True
    if usual:
        document["graphics_profile"] = document.pop("profile_before_boot")
        return True
    return False


def prepare():
    """Render the generated files before anything reads them. Must never prevent a login."""
    with util.lock():
        document = state.load()
        first = "graphics_profile" not in document
        if first:
            document["graphics_profile"] = state.system_default()
        follow_boot(document, boot_profile())
        warnings = []
        try:
            result = engine.activate(document, "ouverture de session", keep_point=False)
        except NoctisError as error:
            if state.current_profile(document) == state.DEFAULT_PROFILE:
                raise
            # A damaged profile must not leave the user without an interface.
            warnings.append(f"Profil {state.current_profile(document)} inutilisable, retour au profil par défaut : {error.message}")
            document["graphics_profile"] = state.DEFAULT_PROFILE
            result = engine.activate(document, "ouverture de session", keep_point=False)
    if warnings:
        util.notify("Profil graphique", warnings[0], "critical")
    return {"profile": result["profile"]["id"], "first": first, "changed": result["changed"], "warnings": warnings + result["warnings"]}


# Layout presets -------------------------------------------------------------------------------

def preset(identifier):
    """A checked preset, or None when the profile asks for none or the file is absent."""
    if not identifier or not schema.ID.fullmatch(identifier):
        return None
    document = util.read_json(paths.share() / f"hypr/sessions/{identifier}.json")
    if document is None:
        return None
    tiles = document.get("tiles") if isinstance(document, dict) else None
    if not isinstance(tiles, list) or document.get("schema") != 1:
        raise NoctisError(f"Disposition {identifier} non valide.")
    seen = set()
    for tile in tiles:
        valid = (isinstance(tile, dict) and isinstance(tile.get("id"), str) and TILE.fullmatch(str(tile.get("class")))
                 and isinstance(tile.get("command"), list) and tile["command"] and all(isinstance(part, str) for part in tile["command"])
                 and ("of" not in tile or tile["of"] in seen and tile.get("split") in SIDES
                      and isinstance(tile.get("size"), (int, float)) and 0.05 <= tile["size"] <= 0.95))
        if not valid:
            raise NoctisError(f"Disposition {identifier} non valide : fenêtre {tile.get('id') if isinstance(tile, dict) else tile!r}")
        seen.add(tile["id"])
    return document


def wanted_preset(profile):
    return preset((profile.get("session") or {}).get("layout_preset"))


def _clients():
    answer = hypr.query("clients")
    return [item for item in answer if isinstance(item, dict)] if isinstance(answer, list) else []


def opened_tiles():
    """{class: client} of the layout terminals that are on screen."""
    return {item["class"]: item for item in _clients() if TILE.fullmatch(str(item.get("class"))) and item.get("mapped", True)}


def _wait_for(name):
    deadline = time.monotonic() + OPEN_TIMEOUT
    while time.monotonic() < deadline:
        if name in opened_tiles():
            return True
        time.sleep(0.05)
    return False


def _focus(name):
    return hypr.dispatch(f'hl.dsp.focus({{ window = "class:^({name})$" }})')


def ratio(tile):
    """Argument of dwindle's "splitratio exact": the first child of a split gets ratio/2 of the area."""
    share = tile["size"] if tile["split"] in ("left", "up") else 1 - tile["size"]
    return f"{2 * share:.3f}"


def open_tiles(document):
    """Open the terminals of a preset that are not there yet. Returns (opened, missing)."""
    workspace = document.get("workspace") if document.get("workspace") in range(1, 10) else 1
    present = opened_tiles()
    strangers = [item for item in _clients() if (item.get("workspace") or {}).get("id") == workspace
                 and not TILE.fullmatch(str(item.get("class"))) and not item.get("floating")]
    if strangers:
        # The user is already working there: rearranging that workspace would be rude.
        return [], []
    if all(tile["class"] in present for tile in document["tiles"]):
        return [], []
    hypr.dispatch(f"hl.dsp.focus({{ workspace = {workspace} }})")
    active = hypr.query("activeworkspace") or {}
    spiral = active.get("tiledLayout", "dwindle") == "dwindle"
    classes = {tile["id"]: tile["class"] for tile in document["tiles"]}
    done, missing = [], []
    for tile in document["tiles"]:
        if tile["class"] in present:
            continue
        placed = spiral and "of" in tile and classes[tile["of"]] in present
        if placed:
            _focus(classes[tile["of"]])
            hypr.dispatch(f'hl.dsp.layout("preselect {SIDES[tile["split"]]}")')
        command = [str(paths.asset(tile["command"][0])) if tile["command"][0].startswith("/") else tile["command"][0], *tile["command"][1:]]
        try:
            util.spawn(command)
        except OSError:
            missing.append(tile["id"])
            continue
        if not _wait_for(tile["class"]):
            missing.append(tile["id"])
            continue
        present[tile["class"]] = True
        done.append(tile["id"])
        if placed:
            _focus(tile["class"])
            hypr.dispatch(f'hl.dsp.layout("splitratio exact {ratio(tile)}")')
    if classes.get(document.get("focus")) in present:
        _focus(classes[document["focus"]])
    return done, missing


def _running_tiles():
    """Ids of the tiles whose own program still runs. A tile that became a shell belongs to the user."""
    found, uid = set(), os.getuid()
    for entry in os.scandir("/proc"):
        with contextlib.suppress(OSError, ValueError):
            if entry.name.isdigit() and entry.stat().st_uid == uid:
                arguments = Path(entry.path, "cmdline").read_bytes().decode("utf-8", "replace").split("\0")
                if "--inside" in arguments and any(part.endswith("/noctis-tile") for part in arguments):
                    found.add(arguments[arguments.index("--inside") + 1])
    return found


def close_tiles(keep=()):
    """Close layout terminals except the classes in keep and those that hold a shell."""
    closed, running = [], _running_tiles()
    for name, client in opened_tiles().items():
        identifier = name.removeprefix("noctis-tile-")
        if name not in keep and identifier in running:
            if hypr.dispatch(f'hl.dsp.window.close({{ window = "address:{client["address"]}" }})'):
                closed.append(identifier)
    return closed


def tiles_enabled(document=None):
    return (document or state.load())["session"].get("tiles", True) is not False


def sync_tiles():
    """Make the terminals on screen match the active profile."""
    if not hypr.running():
        raise NoctisError("Les terminaux de session ont besoin de Hyprland.")
    with util.lock("session", 60):
        if not tiles_enabled():
            return {"opened": [], "missing": [], "closed": [], "enabled": False}
        document = wanted_preset(profiles.resolve(state.current_profile()))
        closed = close_tiles({tile["class"] for tile in document["tiles"]} if document else ())
        opened, missing = open_tiles(document) if document else ([], [])
        return {"opened": opened, "missing": missing, "closed": closed, "enabled": True}


def tiles_status():
    document = wanted_preset(profiles.resolve(state.current_profile()))
    return {"enabled": tiles_enabled(), "preset": document["id"] if document else None,
            "open": sorted(name.removeprefix("noctis-tile-") for name in opened_tiles())}


def set_tiles(enabled):
    with util.lock():
        document = state.load()
        document["session"]["tiles"] = enabled
        state.save(document)
    if not hypr.running():
        return tiles_status()
    if enabled:
        sync_tiles()
    else:
        with util.lock("session", 60):
            close_tiles()
    return tiles_status()


def follow_profile(previous, profile):
    """After a profile switch: adapt the terminals in the background, so that the switch is instant."""
    def name(item):
        return (item.get("session") or {}).get("layout_preset") if item else None
    if hypr.running() and tiles_enabled() and name(previous) != name(profile):
        util.spawn([paths.command(), "session", "tiles", "sync"])


# Start ----------------------------------------------------------------------------------------

def start():
    """Once per session: terminals, then the programs listed by the profile."""
    if not hypr.running():
        raise NoctisError("Aucune session Hyprland en cours.")
    signature = re.sub(r"[^A-Za-z0-9_-]", "_", os.environ.get("HYPRLAND_INSTANCE_SIGNATURE", ""))[-60:]
    marker = paths.runtime() / f"started-{signature}"
    marker.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        marker.touch(exist_ok=False)
    except FileExistsError:
        return {"started": False, "opened": [], "missing": [], "programs": [], "warnings": []}
    warnings, programs = [], []
    try:
        tiles = sync_tiles()
    except NoctisError as error:
        tiles = {"opened": [], "missing": []}
        warnings.append(error.message)
    profile = profiles.resolve(state.current_profile())
    for line in (profile.get("session") or {}).get("autostart") or []:
        try:
            command = shlex.split(line)
            if command:
                util.spawn(command)
                programs.append(command[0])
        except (OSError, ValueError) as error:
            warnings.append(f"Programme non démarré ({line}) : {error}")
    if warnings:
        util.notify("Ouverture de session", "\n".join(warnings))
    return {"started": True, "opened": tiles["opened"], "missing": tiles["missing"], "programs": programs, "warnings": warnings}


# First run assistant --------------------------------------------------------------------------

def welcome(done=None):
    if done is not None:
        with util.lock():
            document = state.load()
            if done:
                document["welcome_done"] = True
            else:
                document.pop("welcome_done", None)
            document.setdefault("graphics_profile", state.system_default())
            state.save(document)
    return {"done": state.load().get("welcome_done") is True}
