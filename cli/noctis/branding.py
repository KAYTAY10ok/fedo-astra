"""Display name, tagline, logo (/etc/noctis/branding.conf) and user picture."""
import os
import re
import shlex
import tempfile
from pathlib import Path

from . import media, paths, privileged, util
from .errors import NoctisError, UsageError

DEFAULTS = {"NAME": "Noctis", "TAGLINE": "Fedora, after dark",
            "LOGO_SVG": "/usr/share/noctis/branding/noctis-mark.svg", "ACCENT": "#d8d8d8"}


def parse(text):
    """Shell-style KEY=value lines, read as data: nothing is expanded or executed."""
    values = dict(DEFAULTS)
    for line in text.splitlines():
        match = re.match(r"\s*([A-Z_]+)=(.*)$", line)
        if not match or match[1] not in DEFAULTS:
            continue
        try:
            words = shlex.split(match[2], comments=True)
        except ValueError:
            continue
        if words:
            values[match[1]] = " ".join(words)
    return values


def load():
    try:
        return parse((paths.etc() / "branding.conf").read_text("utf-8"))
    except (OSError, UnicodeDecodeError):
        return dict(DEFAULTS)


def show():
    values = load()
    return {"name": values["NAME"], "tagline": values["TAGLINE"], "logo": str(paths.asset(values["LOGO_SVG"])), "accent": values["ACCENT"]}


def set_name(name):
    name = " ".join(name.split())
    if not 1 <= len(name) <= 40 or name.startswith("-") or not name.isprintable():
        raise UsageError("Le nom doit contenir de 1 à 40 caractères imprimables, sans tiret au début.")
    answer = privileged.call("system", "brand-apply", "--name", name)
    return {**show(), **answer}


def set_logo(source):
    """The helper checks the drawing again and keeps its own copy."""
    if source != "default":
        file = Path(source).expanduser().absolute()
        if not file.is_file():
            raise NoctisError(f"Fichier introuvable : {file}")
        if file.stat().st_size > 1024 * 1024:
            raise NoctisError("Logo trop volumineux (1 Mio au plus).")
        if b"<svg" not in file.read_bytes()[:4096]:
            raise NoctisError("Le logo doit être une image SVG.")
        source = str(file)
    answer = privileged.call("system", "brand-apply", "--logo", source)
    return {**show(), **answer}


def set_avatar(source):
    """Write ~/.face, then tell AccountsService, which serves the login screen."""
    file = Path(source).expanduser().absolute()
    if not file.is_file():
        raise NoctisError(f"Fichier introuvable : {file}")
    if media.kind(file) not in ("image", "gif"):
        raise NoctisError("Choisissez une image (PNG, JPEG, WebP, AVIF ou JPEG XL).")
    target, warnings = paths.home() / ".face", []
    with tempfile.TemporaryDirectory(prefix="noctis-avatar-") as directory:
        square = Path(directory) / "face.png"
        result = util.run(["magick", f"{file}[0]", "-auto-orient", "-resize", "512x512^", "-gravity", "center", "-extent", "512x512",
                           "-strip", square], timeout=60)
        if result.returncode != 0 or not square.is_file():
            raise NoctisError(f"Image illisible : {util.last_line(result.stderr, 'ImageMagick a échoué')}")
        util.write_atomic(target, square.read_bytes(), 0o644)
    icon = paths.home() / ".face.icon"
    if icon.is_symlink() or not icon.exists():
        icon.unlink(missing_ok=True)
        icon.symlink_to(".face")
    result = util.run(["busctl", "--system", "call", "org.freedesktop.Accounts", f"/org/freedesktop/Accounts/User{os.getuid()}",
                       "org.freedesktop.Accounts.User", "SetIconFile", "s", target], timeout=15)
    if result.returncode != 0:
        warnings.append("L'écran de connexion garde l'ancienne image : le service des comptes n'a pas accepté la nouvelle.")
    return {"path": str(target), "warnings": warnings}
