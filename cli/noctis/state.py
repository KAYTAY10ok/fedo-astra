"""User state: ~/.config/noctis/state.json.

{"graphics_profile": "cinematic",
 "theme": {"<profile>": {"scheme"?, "accent"?, "palette"?}},       user choices on top of a profile
 "wallpaper": {"choices": {"<profile>": {"*" | "<monitor>": path}},
               "pause_on_battery": true, "slideshow_minutes": 0},
 "look": {"icons"?, "font_ui"?, "font_mono"?},                     for every profile
 "session": {"tiles": true}, "welcome_done"?: true}
"""
from . import paths, util

DEFAULT_PROFILE = "cinematic"


def path():
    return paths.config() / "state.json"


def load():
    document = util.read_json(path(), {})
    if not isinstance(document, dict):
        document = {}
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
