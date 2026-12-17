"""Validation of the personal configuration, and return to the defaults."""
import os
import shutil
from pathlib import Path

from . import backup, engine, hypr, paths, profiles, state, theme, util
from .errors import NoctisError, UsageError

# Files that belong to the user and that "reset" brings back from /etc/skel.
# ~/.config/hypr/user.lua is never in this list.
SKELETON = {
    "hypr": ("hypr/hyprland.lua", "hypr/hyprlock.conf", "hypr/hypridle.conf"),
    "kitty": ("kitty",), "btop": ("btop",), "cava": ("cava",), "fastfetch": ("fastfetch",), "rofi": ("rofi",),
    "gtk": ("gtk-3.0", "gtk-4.0"), "qt": ("qt6ct",),
}
STATE = {"theme": ("theme", "look"), "wallpaper": ("wallpaper",), "shell": ("session",)}
COPIES = 10  # copies kept for each component
COMPONENTS = ("theme", "wallpaper", "shell", *SKELETON, "all")


def validate():
    """Check profiles, generated files and Hyprland's configuration, the user's file included."""
    errors = []
    for identifier in profiles.user_ids():
        try:
            profiles.resolve(identifier)
        except NoctisError as error:
            errors.append(error.message)
    files, verified = {}, False
    try:
        _, files, _ = engine.build(state.load())
    except NoctisError as error:
        errors.append(error.message)
    if files:
        lua = {name.removeprefix("hypr/"): text for name, text in files.items() if name.startswith("hypr/")}
        user = paths.config_home() / "hypr/user.lua"
        verified, problems = hypr.verify(lua, user if user.is_file() else None)
        errors += problems
    entry = paths.config_home() / "hypr/hyprland.lua"
    if entry.parent.is_dir() and not entry.is_file():
        errors.append("~/.config/hypr/hyprland.lua est absent : noctis config reset hypr")
    return {"valid": not errors, "errors": errors, "hyprland_checked": verified}


def _from_skeleton(component):
    """Copy the default files back. Returns the paths that were replaced or created."""
    source, done = Path(paths.system("/etc/skel/.config")), []
    for name in SKELETON[component]:
        origin, target = source / name, paths.config_home() / name
        if not origin.exists():
            continue
        for file in [origin] if origin.is_file() else sorted(item for item in origin.rglob("*") if item.is_file() or item.is_symlink()):
            place = paths.config_home() / file.relative_to(source)
            if place.name == "user.lua":
                continue
            place.parent.mkdir(parents=True, exist_ok=True)
            if file.is_symlink():
                place.unlink(missing_ok=True)
                place.symlink_to(os.readlink(file))
            else:
                if place.is_symlink():
                    place.unlink()
                util.write_atomic(place, file.read_bytes(), 0o644)
            done.append(paths.display(place))
        if not target.exists():
            raise NoctisError(f"Copie impossible vers {paths.display(target)}")
    return done


def _contents(base, names):
    """{relative path: content} of every file of a component below base."""
    found = {}
    for name in names:
        for file in [base / name] if (base / name).is_file() else (base / name).rglob("*"):
            if file.is_symlink() or file.is_file():
                found[str(file.relative_to(base))] = os.readlink(file) if file.is_symlink() else file.read_bytes()
    return found


def _keep_copy(component):
    """Files outside ~/.config/noctis and ~/.config/hypr are not in the archive: copy them aside.

    Returns the directory that holds them, or None when the reset replaces nothing.
    """
    names = [name for name in SKELETON[component] if not name.startswith("hypr/")]
    current = _contents(paths.config_home(), names)
    default = _contents(Path(paths.system("/etc/skel/.config")), names)
    if all(current.get(name, content) == content for name, content in default.items()):
        return None
    copies = sorted(backup._folder().glob(f"reset-{component}-*"), key=lambda item: util.stamp_key(item.name))
    if copies and _contents(copies[-1], names) == current:
        return copies[-1]
    target = backup._folder() / f"reset-{component}-{util.next_stamp(item.name for item in copies)}"
    for name in names:
        source = paths.config_home() / name
        if source.exists():
            (target / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(source, target / name, symlinks=True) if source.is_dir() else shutil.copy2(source, target / name)
    for old in copies[:1 - COPIES]:
        shutil.rmtree(old, ignore_errors=True)
    return target


def reset(component):
    if component not in COMPONENTS:
        raise UsageError(f"Élément inconnu : {component}. Possibles : {', '.join(COMPONENTS)}")
    chosen = [name for name in COMPONENTS if name != "all"] if component == "all" else [component]
    with util.lock():
        previous, skipped = None, []
        if any((paths.config_home() / name).is_dir() for name in backup.PARTS):
            previous = backup.archive(f"Avant réinitialisation de {component}", automatic=True, warnings=skipped)
        files, copies = [], []
        document = state.load()
        for name in chosen:
            for key in STATE.get(name, ()):
                document.pop(key, None)
            if name == "theme":
                theme.forget_applied()
            if name in SKELETON:
                copy = _keep_copy(name)
                copies += [paths.display(copy)] if copy else []
                files += _from_skeleton(name)
        if component == "all":
            document["graphics_profile"] = state.system_default()
        state.save(document)
        # Generated files are removed first, so that a damaged one cannot survive.
        for name in {"theme", "hypr", "shell"} & ({*chosen} if component != "all" else {"theme", "hypr", "shell"}):
            shutil.rmtree(paths.generated() / name, ignore_errors=True)
        result = engine.activate(state.load(), f"config reset {component}", keep_point=False)
    return {"component": component, "files": files, "generated": result["changed"], "previous": previous, "copies": copies,
            "warnings": skipped + result["warnings"], "_profile": result["profile"]}
