"""User state: ~/.config/noctis/state.json.

{"graphics_profile": "cinematic",
 "theme": {"<profile>": {"scheme"?, "accent"?, "palette"?}},       user choices on top of a profile
 "wallpaper": {"choices": {"<profile>": {"*" | "<monitor>": path}},
               "pause_on_battery": true, "slideshow_minutes": 0},
 "look": {"icons"?, "font_ui"?, "font_mono"?},                     for every profile
 "session": {"tiles": true}, "welcome_done"?: true}
"""
import json
import os
import shutil

from . import paths, util

DEFAULT_PROFILE = "cinematic"


def path():
    return paths.config() / "state.json"


def _recover():
    """The file is there but cannot be read: set it aside and return to the newest recorded state."""
    document, origin = {}, "les réglages par défaut"
    for directory in sorted(paths.rollback().glob("[!.]*"), key=lambda item: util.stamp_key(item.name), reverse=True):
        recorded = util.read_json(directory / "state.json")
        if isinstance(recorded, dict):
            document, origin = recorded, "ceux du dernier point de restauration"
            break
    aside = path().with_name(f"state.json.damaged-{util.next_stamp(item.name for item in path().parent.glob('state.json.damaged-*'))}")
    try:
        try:
            shutil.copyfile(path(), aside)
        except OSError:
            os.rename(path(), aside)
        save(document)
    except OSError as error:
        util.progress(f"state.json est illisible et n'a pas pu être remplacé : {error}")
    else:
        util.announce("Réglages Noctis", f"state.json était illisible : {origin} le remplacent. L'ancien fichier est conservé : {paths.display(aside)}")
    return document


def load():
    try:
        document = json.loads(path().read_text("utf-8"))
    except FileNotFoundError:
        document = {}
    except (OSError, ValueError):
        document = None
    if not isinstance(document, dict):
        document = _recover()
    for key in ("theme", "wallpaper", "session"):
        if not isinstance(document.get(key), dict):
            document[key] = {}
    if not isinstance(document["wallpaper"].get("choices"), dict):
        document["wallpaper"]["choices"] = {}
    return document


def save(document):
    util.write_json(path(), document)


def system_default():
    """Profile chosen at installation for new accounts."""
    document = util.read_json(paths.etc() / "defaults.json", {})
    value = document.get("graphics_profile") if isinstance(document, dict) else None
    return value if isinstance(value, str) else DEFAULT_PROFILE


def current_profile(document=None):
    value = (document or load()).get("graphics_profile")
    return value if isinstance(value, str) and value else system_default()
