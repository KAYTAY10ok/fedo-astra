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

from . import engine, hypr, paths, profiles, schema, state, theme, util
from .errors import NoctisError

TILE = re.compile(r"noctis-tile-[a-z0-9-]{1,40}")
SIDES = {"right": "r", "down": "d", "left": "l", "up": "u"}
OPEN_TIMEOUT = 6.0
CLOSE_TIMEOUT = 3.0
STRIP = 0.22  # height left to the shells that are not part of a preset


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
        util.announce("Profil graphique", warnings[0])
    if theme.in_plasma():
        theme.tell_plasma()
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


def _wait_gone(clients):
    """Until closed terminals left the screen, and their kitty process too when it has none left:
    a kitty that is about to exit would swallow the request for the next terminal."""
    names, deadline = {item["class"] for item in clients}, time.monotonic() + CLOSE_TIMEOUT
    while time.monotonic() < deadline:
        left = opened_tiles()
        ending = {item.get("pid") for item in clients} - {item.get("pid") for item in left.values()} - {None}
        if not names & left.keys() and not any(os.path.exists(f"/proc/{pid}") for pid in ending):
            return
        time.sleep(0.05)


def _focus(name):
    return hypr.dispatch(f'hl.dsp.focus({{ window = "class:^({name})$" }})')


def _float(client, floating):
    action = "enable" if floating else "disable"
    return hypr.dispatch(f'hl.dsp.window.float({{ action = "{action}", window = "address:{client["address"]}" }})')


def ratio(tile):
    """Argument of dwindle's "splitratio <ratio> exact": the first child of a split gets ratio/2 of the area."""
    share = tile["size"] if tile["split"] in ("left", "up") else 1 - tile["size"]
    return f"{2 * share:.3f}"


def _workspace(document):
    return document.get("workspace") if document.get("workspace") in range(1, 10) else 1


def _in_use(workspace):
    """True when the user tiled a window of his own there: rearranging that workspace would be rude."""
    return any((item.get("workspace") or {}).get("id") == workspace and not item.get("floating")
               and not TILE.fullmatch(str(item.get("class"))) for item in _clients())


def open_tiles(document):
    """Open the terminals of a preset that are not there yet. Returns (opened, missing).

    Terminals that are already there are shells in use: they are kept and put back in their place,
    or in a strip under the preset when they are not part of it.
    """
    workspace, present = _workspace(document), opened_tiles()
    hypr.dispatch(f"hl.dsp.focus({{ workspace = {workspace} }})")
    spiral = (hypr.query("activeworkspace") or {}).get("tiledLayout", "dwindle") == "dwindle"
    classes = {tile["id"]: tile["class"] for tile in document["tiles"]}
    here = {name: item for name, item in present.items() if (item.get("workspace") or {}).get("id") == workspace}
    laid, opened, missing, strip = set(), [], [], None

    def place(name, show, of=None, where=None):
        """Show a window, as a part of an earlier one when it is known."""
        split = spiral and of in laid
        if split:
            _focus(of)
            hypr.dispatch(f'hl.dsp.layout("preselect {SIDES[where["split"]]}")')
        if not show():
            return False
        laid.add(name)
        if split:
            _focus(name)
            hypr.dispatch(f'hl.dsp.layout("splitratio {ratio(where)} exact")')
        return True

    if spiral:
        for client in here.values():
            _float(client, True)
        for name, client in here.items():
            if name not in classes.values():
                place(name, lambda client=client: _float(client, False), strip, {"split": "right", "size": 0.5})
                strip = strip or name
    for tile in document["tiles"]:
        name, client = tile["class"], present.get(tile["class"])
        of, where = (classes[tile["of"]], tile) if "of" in tile else (strip, {"split": "up", "size": 1 - STRIP})
        if client is None:
            if place(name, lambda tile=tile: _open(tile), of, where):
                opened.append(tile["id"])
            else:
                missing.append(tile["id"])
        elif spiral and name in here:
            place(name, lambda client=client: _float(client, False), of, where)
    focus = classes.get(document.get("focus"))
    if focus in laid or focus in present:
        _focus(focus)
    return opened, missing


def _open(tile):
    program, *arguments = tile["command"]
    try:
        util.spawn([str(paths.asset(program)) if program.startswith("/") else program, *arguments])
    except OSError:
        return False
    return _wait_for(tile["class"])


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


def close_tiles():
    """Close the layout terminals, except those that hold a shell. Returns their windows."""
    running = _running_tiles()
    closed = [client for name, client in opened_tiles().items() if name.removeprefix("noctis-tile-") in running
              and hypr.dispatch(f'hl.dsp.window.close({{ window = "address:{client["address"]}" }})')]
    _wait_gone(closed)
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
        before, opened, missing = opened_tiles(), [], []
        if document is None:
            close_tiles()
        elif not _in_use(_workspace(document)):
            wanted = {tile["class"] for tile in document["tiles"]}
            foreign = {f"noctis-tile-{name}" for name in _running_tiles()} & before.keys() - wanted
            if foreign or wanted - before.keys():
                # Places depend on the order of opening: the programs, which hold no state, start again.
                close_tiles()
                opened, missing = open_tiles(document)
        after = opened_tiles()
        return {"opened": [name for name in opened if f"noctis-tile-{name}" not in before], "missing": missing,
                "closed": sorted(name.removeprefix("noctis-tile-") for name in before.keys() - after.keys()), "enabled": True}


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
    warnings, programs = util.pending_notices(), []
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
