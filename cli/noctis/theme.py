"""Theme engine: palette (docs/CONTRACTS.md section 7), contrast guarantees and templates."""
import json
import os
import re
import signal
from pathlib import Path

from . import branding, color, paths, state, util
from .errors import NoctisError, UsageError

MONO = {
    "dark": {"bg": "#0b0b0c", "bg_alt": "#141416", "surface": "#1b1b1e", "surface_alt": "#242428",
             "fg": "#ededed", "fg_dim": "#a6a6ad", "muted": "#6e6e76", "border": "#3a3a40",
             "accent": "#d8d8d8", "danger": "#ff5f5f", "warning": "#e5c07b", "ok": "#9ad19a"},
    "light": {"bg": "#f4f4f6", "bg_alt": "#eaeaed", "surface": "#fdfdfe", "surface_alt": "#e2e2e6",
              "fg": "#17171a", "fg_dim": "#4c4c54", "muted": "#7c7c85", "border": "#c6c6cd",
              "accent": "#2b2b30", "danger": "#b3261e", "warning": "#8a5d00", "ok": "#2c6e37"},
}
# Accents written by the built-in dark profiles: they mean "no particular accent" in a light scheme.
NEUTRAL_ACCENTS = ("#d8d8d8", "#e6e6e6")
ORDER = ("scheme", "source", "bg", "bg_alt", "surface", "surface_alt", "fg", "fg_dim", "muted", "border", "accent",
         "accent_fg", "danger", "warning", "ok", "font_ui", "font_mono", "radius")


# Used when the user has not chosen anything else ("look" in state.json).
ICONS = {"dark": "Papirus-Dark", "light": "Papirus-Light"}
FONTS = {"font_ui": "Inter", "font_mono": "JetBrains Mono"}
FONT_NAME = re.compile(r"[^\W_][\w .&+-]{0,79}")
ICON_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._+-]{0,79}")


def guarantee_contrast(tokens):
    """Adjust the foreground colours so that text stays readable on every surface."""
    # The surface closest to the text decides, so that a ratio reached there holds everywhere.
    surfaces = [tokens[name] for name in ("bg", "bg_alt", "surface", "surface_alt")]
    hardest = min(surfaces, key=lambda item: color.contrast(tokens["fg"], item))
    tokens["fg"] = color.ensure(tokens["fg"], hardest, 7.0)
    tokens["fg_dim"] = color.ensure(tokens["fg_dim"], hardest, 4.5)
    tokens["muted"] = color.ensure(tokens["muted"], tokens["bg"], 3.0)
    for name in ("accent", "danger", "warning", "ok"):
        tokens[name] = color.ensure(tokens[name], hardest, 3.0)
    tokens["accent_fg"] = color.ensure(tokens.get("accent_fg") or color.readable_on(tokens["accent"]), tokens["accent"], 4.5)
    return tokens


def finish(tokens, scheme, source, radius=8):
    tokens = guarantee_contrast(dict(tokens))
    tokens.update(FONTS, scheme=scheme, source=source, radius=radius)
    return {key: tokens[key] for key in ORDER}


def mono(scheme, accent=None, radius=8):
    tokens = dict(MONO[scheme])
    if accent and not (scheme == "light" and accent.lower() in NEUTRAL_ACCENTS):
        tokens["accent"] = accent.lower()
    return finish(tokens, scheme, "mono", radius)


def extract(image, scheme):
    """Ask matugen for a Material palette of an image. Returns its colour roles."""
    if not util.have("matugen"):
        raise NoctisError("matugen n'est pas installé : impossible d'extraire les couleurs.")

    def ask(kind):
        # --fallback-color: without it an image without any hue yields Material's default blue.
        result = util.run(["matugen", "image", image, "--json", "hex", "--dry-run", "--mode", scheme, "--type", kind,
                           "--fallback-color", "#808080"], timeout=40)
        try:
            roles = json.loads(result.stdout)["colors"]
            return {name: shades[scheme] for name, shades in roles.items()}
        except (ValueError, KeyError, TypeError):
            detail = result.stderr.strip().splitlines()[-1:] or ["réponse illisible"]
            raise NoctisError(f"matugen n'a pas pu analyser l'image : {detail[0]}") from None

    roles = ask("scheme-tonal-spot")
    if color.chroma(roles["source_color"]) < 0.03:
        roles = ask("scheme-monochrome")
    return roles


def from_roles(roles, scheme, accent=None, radius=8):
    """Map Material roles to Noctis tokens, staying close to black or white."""
    anchor = MONO[scheme]
    tokens = {
        # Material surfaces are tinted greys; pulling them half-way to the neutral palette keeps
        # the restrained look while the wallpaper still shows through.
        "bg": color.mix(roles["surface_container_lowest" if scheme == "dark" else "surface"], anchor["bg"], 0.5),
        "bg_alt": color.mix(roles["surface_container_low"], anchor["bg_alt"], 0.35),
        "surface": color.mix(roles["surface_container" if scheme == "dark" else "surface_container_lowest"], anchor["surface"], 0.35),
        "surface_alt": color.mix(roles["surface_container_high"], anchor["surface_alt"], 0.25),
        "fg": roles["on_surface"], "fg_dim": roles["on_surface_variant"], "muted": roles["outline"],
        "border": roles["outline_variant"], "accent": accent or roles["primary"],
        "accent_fg": None if accent else roles["on_primary"],
        "danger": roles["error"], "warning": anchor["warning"], "ok": anchor["ok"],
    }
    return finish(tokens, scheme, "wallpaper", radius)


def effective(profile, document=None):
    """Theme settings of a profile with the user's own choices on top."""
    document = document or state.load()
    settings = {"scheme": "dark", "palette": "mono"}
    settings.update(profile.get("theme") or {})
    override = document["theme"].get(profile["id"])
    if isinstance(override, dict):
        for key in ("scheme", "palette", "accent"):
            if key in override:
                settings[key] = override[key]
        if settings["palette"] == "wallpaper" and "accent" not in override:
            settings.pop("accent", None)
    if settings["scheme"] not in MONO:
        settings["scheme"] = "dark"
    return settings


def tokens_for(profile, wallpaper_path, document=None):
    """Palette and fonts of a profile. Returns (tokens, warnings)."""
    document = document or state.load()
    tokens, warnings = _palette(profile, wallpaper_path, document)
    tokens.update({key: value for key, value in _look(document).items() if key in FONTS})
    return tokens, warnings


def _palette(profile, wallpaper_path, document):
    """Falls back to the neutral palette with a warning."""
    settings = effective(profile, document)
    radius = int((profile.get("hyprland") or {}).get("rounding", 8))
    if settings["palette"] == "wallpaper" and wallpaper_path:
        from . import media
        chosen = (document["theme"].get(profile["id"]) or {}).get("image")
        if isinstance(chosen, str) and media.kind(chosen):
            wallpaper_path = chosen
        accent = settings.get("accent") if "accent" in (document["theme"].get(profile["id"]) or {}) else None
        try:
            roles = extract(media.preview(wallpaper_path), settings["scheme"])
            return from_roles(roles, settings["scheme"], accent, radius), []
        except NoctisError as error:
            return mono(settings["scheme"], settings.get("accent"), radius), [error.message]
    return mono(settings["scheme"], settings.get("accent"), radius), []


def choose(document, profile_id, **changes):
    """Record the user's theme choices for one profile. A value of None forgets a choice."""
    override = document["theme"].setdefault(profile_id, {})
    for key, value in changes.items():
        if value is None:
            override.pop(key, None)
        else:
            override[key] = value
    if not override:
        del document["theme"][profile_id]


def _look(document):
    """Icon theme and fonts chosen by the user, whatever the profile."""
    chosen = document.get("look")
    return {key: value for key, value in chosen.items() if isinstance(value, str) and value} if isinstance(chosen, dict) else {}


def icons(document, scheme):
    return _look(document).get("icons") or ICONS[scheme]


def choose_look(document, **changes):
    """Record the icon theme or a font. "auto" returns to the default."""
    look = _look(document)
    for key, value in changes.items():
        if value == "auto":
            look.pop(key, None)
        else:
            look[key] = value
    document["look"] = look
    if not look:
        del document["look"]


def check_icons(name):
    if name == "auto":
        return name
    places = (paths.home() / ".local/share/icons", paths.home() / ".icons", paths.system("/usr/share/icons"), Path("/usr/share/icons"))
    if not ICON_NAME.fullmatch(name):
        raise UsageError(f"Nom de thème d'icônes non valide : {name!r}")
    if not any((place / name / "index.theme").is_file() for place in places):
        raise NoctisError(f"Thème d'icônes absent de cette machine : {name}")
    return name


def check_font(family):
    if family == "auto":
        return family
    if not FONT_NAME.fullmatch(family):
        raise UsageError(f"Nom de police non valide : {family!r}")
    result = util.run(["fc-list", "--format", "%{family}\n"], timeout=30)
    if result.returncode == 0 and family.lower() not in {name.strip().lower() for line in result.stdout.splitlines() for name in line.split(",")}:
        raise NoctisError(f"Police absente de cette machine : {family}")
    return family


def check_accent(value):
    value = value.strip().lower()
    if re.fullmatch(r"#?[0-9a-f]{3}", value):
        value = "#" + "".join(char * 2 for char in value.lstrip("#"))
    if re.fullmatch(r"[0-9a-f]{6}", value):
        value = f"#{value}"
    if not re.fullmatch(r"#[0-9a-f]{6}", value):
        raise UsageError("Couleur attendue au format #rrggbb.")
    return value


# Templates ------------------------------------------------------------------------------------

_FIELD = re.compile(r"\{\{\s*([a-z_]+)((?:\s*\|\s*[a-z]+(?::[^|}\s]+)*)*)\s*\}\}")


def _filter(text, name, arguments, values):
    if name == "strip":
        return text.lstrip("#")
    if name == "rgba":
        return "rgba({}, {}, {}, {})".format(*color.parse(text), arguments[0])
    if name == "rgb":
        return "{},{},{}".format(*color.parse(text))
    if name == "hypr":
        return f"rgba({text.lstrip('#')}{arguments[0] if arguments else 'ff'})"
    if name == "alpha":
        return f"{text}{arguments[0]}"
    if name == "argb":
        return f"#{arguments[0]}{text.lstrip('#')}"
    if name == "mix":
        return color.mix(text, values[arguments[0]], float(arguments[1]))
    if name == "json":
        return json.dumps(text, ensure_ascii=False)[1:-1]
    if name == "hyprlang":
        if re.search(r"[\x00-\x1f\x7f]", text):
            raise ValueError("caractère de contrôle refusé")
        return text.replace("#", "##")
    if name == "pango":
        return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    raise KeyError(name)


def render(text, values):
    """Expand {{token}} and {{token|filter:argument}}. An unknown name is an error."""
    def expand(match):
        result = str(values[match[1]])
        for part in filter(None, (piece.strip() for piece in match[2].split("|"))):
            name, *arguments = part.split(":")
            result = _filter(result, name, arguments, values)
        return result
    return _FIELD.sub(expand, text)


def templates():
    directory = paths.share() / "theme/templates"
    manifest = util.read_json(directory / "manifest.json")
    if not isinstance(manifest, dict):
        raise NoctisError(f"Modèles de thème introuvables dans {directory}")
    return directory, manifest


def values_for(tokens, profile, still=""):
    look, brand = profile.get("hyprland") or {}, branding.load()
    blur = bool((look.get("blur") or {}).get("enabled", True))
    opacity = look.get("terminal_opacity", look.get("inactive_opacity", 0.8))
    # Without blur, a transparent terminal over a wallpaper is hard to read.
    opacity = max(opacity, 0.94) if not blur else opacity
    motion = look.get("animations", "smooth") != "off"
    return dict(tokens, brand=re.sub(r"[\x00-\x1f\x7f]", " ", brand["NAME"]), tagline=brand["TAGLINE"], logo=brand["LOGO_SVG"],
                terminal_opacity=f"{opacity:.2f}", overlay_hex=f"{round(255 * (0.78 if blur else 0.97)):02x}",
                overlay=0.78 if blur else 0.97, scheme_is_dark="true" if tokens["scheme"] == "dark" else "false",
                shadow_alpha="a6" if tokens["scheme"] == "dark" else "40", lock_blur="3" if blur else "0", motion="true" if motion else "false",
                wallpaper_still=still, home=str(paths.home()),
                cava_fps="60" if motion else "30", gtk_theme="adw-gtk3-dark" if tokens["scheme"] == "dark" else "adw-gtk3")


def in_plasma():
    return "KDE" in os.environ.get("XDG_CURRENT_DESKTOP", "").split(":")


# GTK reads the same gtk.css in every session: the colours of a Hyprland profile stay out of Plasma.
PLASMA_GTK = "/* Generated by \"noctis session prepare\": Plasma chooses the colours of GTK programs itself. */\n"


def render_all(tokens, profile, still=""):
    """Every themed file, as {path below generated/: text}. Nothing is written here."""
    directory, manifest = templates()
    values, files = values_for(tokens, profile, str(still or "")), {}
    for name, target in manifest.items():
        try:
            files[target] = render((directory / name).read_text("utf-8"), values)
        except (OSError, KeyError, ValueError, IndexError) as error:
            raise NoctisError(f"Modèle de thème {name} : {error}") from None
    files["theme/colors.json"] = json.dumps(tokens, indent=2) + "\n"
    if in_plasma():
        files["theme/gtk.css"] = PLASMA_GTK
    return files


# Programs without an include mechanism read a file of their own: it is a link to the generated
# one, created only where the user has nothing.
LINKS = {"btop/themes/noctis.theme": "theme/btop.theme"}


def link_consumers():
    for place, target in LINKS.items():
        link, wanted = paths.config_home() / place, paths.generated() / target
        if link.is_symlink() and not link.exists() or not link.exists():
            link.parent.mkdir(parents=True, exist_ok=True)
            if link.is_symlink():
                link.unlink()
            link.symlink_to(os.path.relpath(wanted, link.parent))


def reload_programs(scheme):
    """Ask running programs to read the new colours. Returns what was told to reload."""
    told = {"kitty": util.signal_if_handled(signal.SIGUSR1, "kitty"),
            "cava": util.signal_if_handled(signal.SIGUSR2, "cava"),
            "btop": util.signal_if_handled(signal.SIGUSR2, "btop")}
    document = state.load()
    wanted = {"icons": icons(document, scheme), **FONTS}
    wanted.update({key: value for key, value in _look(document).items() if key in FONTS})
    applied = util.read_json(_applied(), {})
    applied = applied if isinstance(applied, dict) else {}
    if in_plasma():
        tell_plasma()
        return told
    _tell_qt(wanted, applied)
    _tell_gtk(wanted, applied, scheme)
    util.write_json(_applied(), wanted)
    return told


def _applied():
    """Last icon theme and fonts written by Noctis in the settings of GTK and Qt. A different value
    found there was set by hand, and stays."""
    return paths.state() / "toolkits.json"


def forget_applied():
    _applied().unlink(missing_ok=True)


def qt_settings(text, wanted, applied):
    """qt6ct.conf with the icon theme and the font families replaced, sizes kept."""
    for key, pattern in (("icons", r"(?m)^(icon_theme=)(.*)$"), ("font_ui", r'(?m)^(general=")([^",]*)'), ("font_mono", r'(?m)^(fixed=")([^",]*)')):
        def replace(match, key=key):
            by_hand = key in applied and match[2] not in (applied[key], wanted[key])
            return match[0] if by_hand else match[1] + wanted[key]
        text = re.sub(pattern, replace, text)
    return text


def _tell_qt(wanted, applied):
    # qt6ct watches its directory: replacing the file makes running Qt programs follow.
    file = paths.config_home() / "qt6ct/qt6ct.conf"
    if file.is_file() and not file.is_symlink():
        try:
            util.write_atomic(file, qt_settings(file.read_text("utf-8"), wanted, applied), file.stat().st_mode & 0o777)
        except (OSError, UnicodeDecodeError):
            pass


def _tell_gtk(wanted, applied, scheme):
    if not (util.have("gsettings") and os.environ.get("DBUS_SESSION_BUS_ADDRESS")):
        return
    group, dark = "org.gnome.desktop.interface", scheme == "dark"
    present = {}
    for line in util.run(["gsettings", "list-recursively", group], timeout=5).stdout.splitlines():
        fields = line.split(None, 2)
        if len(fields) == 3:
            present[fields[1]] = fields[2].strip("'")
    values = {"color-scheme": "prefer-dark" if dark else "prefer-light", "gtk-theme": "adw-gtk3-dark" if dark else "adw-gtk3"}
    for key, name, size in (("icon-theme", "icons", ""), ("font-name", "font_ui", " 10"), ("monospace-font-name", "font_mono", " 10")):
        if name not in applied or present.get(key) in (applied[name] + size, wanted[name] + size):
            values[key] = wanted[name] + size
    for key, value in values.items():
        if present.get(key) != value:
            util.run(["gsettings", "set", group, key, value], timeout=5)


def tell_plasma():
    """Make the GTK theme as dark or light as the colour scheme of Plasma; kde-gtk-config does the rest."""
    if not (util.have("gsettings") and util.have("kreadconfig6") and os.environ.get("DBUS_SESSION_BUS_ADDRESS")):
        return
    # Where Plasma keeps the defaults of the chosen global theme; early in its start, not listed yet.
    places = [str(paths.config_home() / "kdedefaults"), *(os.environ.get("XDG_CONFIG_DIRS") or "/etc/xdg").split(":")]
    answer = util.run(["kreadconfig6", "--group", "Colors:Window", "--key", "BackgroundNormal"], timeout=5,
                      env=dict(os.environ, XDG_CONFIG_DIRS=":".join(places))).stdout
    match = re.fullmatch(r"(\d{1,3}),(\d{1,3}),(\d{1,3})(,\d+)?\s*", answer)
    if match is None:
        return
    dark = color.luminance(color.render(int(part) for part in match.groups()[:3])) < 0.18
    for key, value in (("color-scheme", "prefer-dark" if dark else "prefer-light"), ("gtk-theme", "adw-gtk3-dark" if dark else "adw-gtk3")):
        util.run(["gsettings", "set", "org.gnome.desktop.interface", key, value], timeout=5)


def current():
    """Palette in use, or the one of the built-in neutral theme before the first apply."""
    document = util.read_json(paths.generated() / "theme/colors.json")
    return document if isinstance(document, dict) and "bg" in document else mono("dark")


def status():
    """Tokens in use, with the choices that produced them. "tokens" repeats them apart, because the
    colour named "ok" gives way to the "ok" of the answer itself in --json."""
    document, tokens = state.load(), current()
    override = document["theme"].get(state.current_profile(document))
    look = _look(document)
    return {**tokens, "tokens": tokens, "palette": "wallpaper" if tokens.get("source") == "wallpaper" else "mono", "icons": icons(document, tokens["scheme"]),
            "chosen": {**(override if isinstance(override, dict) else {}), **look}}
