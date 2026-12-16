"""Display name and logo: /etc/noctis/branding.conf and the copies that start before the desktop.

GRUB, Plymouth and the login screen cannot read branding.conf, so this module writes the values in
the form each of them expects. Fedora's own identity (/etc/os-release) is never touched.
"""

import os
import pwd
import re
import shutil
import struct
import subprocess
import xml.etree.ElementTree as ElementTree
from pathlib import Path

import noctis_helper as core
from noctis_helper import HelperError, UsageError, log, ok, tool
from noctis_system import exclusive, parse_options, plymouth_theme, rebuild_initramfs

CONF = "/etc/noctis/branding.conf"
SHIPPED_CONF = "/usr/share/noctis/branding/branding.conf"
SHIPPED_LOGO = "/usr/share/noctis/branding/noctis-mark.svg"
# Same drawing in the light tone used on the black screens before the desktop.
SHIPPED_LOGO_LIGHT = "/usr/share/noctis/branding/logo/noctis-mark-light.svg"
CUSTOM_LOGO = "/etc/noctis/branding/logo.svg"

GRUB_SOURCE = "/usr/share/noctis/grub"
GRUB_THEME = "/boot/grub2/themes/noctis"
PLYMOUTH_THEMES = ("noctis-cinematic", "noctis-minimal")
SDDM_THEME = "/usr/share/sddm/themes/noctis"
BOOT_ENTRY = "/usr/libexec/noctis/noctis-boot-entry"

MAX_LOGO = 1 << 20


# ---------------------------------------------------------------------------------- values


def valid_name(value):
    """The name is written into shell-style files, theme descriptions and QML text."""
    value = core.valid_text(value, "nom", 40)
    if re.search(r"""["\\$`<>{}]""", value):
        raise UsageError("Le nom ne peut pas contenir les caractères \" \\ $ ` < > { }.")
    return value


def read_as_caller(source):
    """Read a file with the rights of the person who asked, not those of root."""
    uid = core.caller_uid() or 0
    try:
        account = pwd.getpwuid(uid)
    except KeyError:
        raise HelperError("Compte utilisateur inconnu.") from None
    try:
        result = subprocess.run(
            ["/usr/bin/head", "--bytes", str(MAX_LOGO + 1), "--", source], stdin=subprocess.DEVNULL, capture_output=True, timeout=10,
            env=core.ENVIRONMENT, cwd="/", user=uid, group=account.pw_gid, extra_groups=os.getgrouplist(account.pw_name, account.pw_gid), check=False,
        )
    except subprocess.TimeoutExpired:
        raise HelperError("Le fichier du logo ne peut pas être lu.") from None
    if result.returncode != 0:
        raise HelperError("Le fichier du logo ne peut pas être lu.")
    return result.stdout


def valid_svg(data):
    """Accept drawings only: no script, no external resource, no entity."""
    if not data or len(data) > MAX_LOGO:
        raise HelperError("Le logo est vide ou dépasse 1 Mio.")
    if re.search(rb"<!(DOCTYPE|ENTITY)", data, re.I):
        raise HelperError("Logo refusé : les déclarations DOCTYPE et ENTITY ne sont pas acceptées.")
    try:
        root = ElementTree.fromstring(data)
    except (ElementTree.ParseError, ValueError, LookupError):
        raise HelperError("Le logo n'est pas une image SVG valide.") from None
    if root.tag != "{http://www.w3.org/2000/svg}svg":
        raise HelperError("Le logo n'est pas une image SVG valide.")
    for element in root.iter():
        tag = element.tag.rsplit("}", 1)[-1].lower() if isinstance(element.tag, str) else ""
        styles = [element.text or ""] if tag == "style" else []
        if tag in ("script", "foreignobject", "iframe", "audio", "video", "handler", "listener"):
            raise HelperError(f"Logo refusé : élément « {tag} » interdit.")
        for name, value in element.attrib.items():
            name = name.rsplit("}", 1)[-1].lower()
            if name.startswith("on"):
                raise HelperError("Logo refusé : il contient du code.")
            if name in ("href", "src") and not re.match(r"\s*(#|data:image/(png|jpeg);base64,)", value):
                raise HelperError("Logo refusé : il fait référence à un fichier extérieur.")
            styles.append(value)
        if any(re.search(r"@import|url\(\s*['\"]?\s*(?!['\"]?#)", text, re.I) for text in styles):
            raise HelperError("Logo refusé : il fait référence à un fichier extérieur.")
    return data


def render(svg, size):
    """Square PNG of an SVG, drawn by an unprivileged process that only sees its two pipes."""
    if tool("rsvg-convert"):
        command = ["/usr/bin/rsvg-convert", "--keep-aspect-ratio", "--width", str(size), "--height", str(size),
                   "--page-width", str(size), "--page-height", str(size), "--format", "png"]
    elif tool("magick"):
        command = ["/usr/bin/magick", "-background", "none", "-density", "288", "svg:-", "-resize", f"{size}x{size}", "-gravity", "center",
                   "-extent", f"{size}x{size}", "-strip", "png32:-"]
    else:
        raise HelperError("Aucun programme ne peut dessiner le logo (ImageMagick est absent).")
    try:
        result = subprocess.run(command, input=svg, capture_output=True, timeout=60, env={**core.ENVIRONMENT, "HOME": "/"}, cwd="/",
                                user="nobody", group="nobody", extra_groups=[], check=False)
    except subprocess.TimeoutExpired:
        raise HelperError("Le logo est trop complexe pour être dessiné.") from None
    if result.returncode != 0 or png_size(result.stdout) != (size, size):
        raise HelperError("Le logo n'a pas pu être dessiné.", detail=result.stderr.decode("utf-8", "replace")[-300:])
    return result.stdout


def png_size(data):
    if data[:8] != b"\x89PNG\r\n\x1a\n" or len(data) < 24:
        return None
    return struct.unpack(">II", data[16:24])


# ------------------------------------------------------------------------------- consumers


class Brand:
    def __init__(self):
        source = core.path(CONF)
        self.text = core.read_text(source) or core.read_text(core.path(SHIPPED_CONF))
        values = core.read_conf(source if source.exists() else core.path(SHIPPED_CONF))
        self.name = values.get("NAME") or "Noctis"
        self.logo = values.get("LOGO_SVG") or SHIPPED_LOGO

    def save(self):
        lines = [line for line in self.text.splitlines() if not re.match(r"\s*(NAME|LOGO_SVG)=", line)]
        core.atomic_write(core.path(CONF), "\n".join([*lines, f'NAME="{self.name}"', f"LOGO_SVG={self.logo}"]) + "\n")

    def drawing(self):
        """The SVG to render on a black background."""
        source = core.path(SHIPPED_LOGO_LIGHT if self.logo == SHIPPED_LOGO else self.logo)
        data = valid_svg(source.read_bytes() if source.is_file() else b"")
        return data


def replace_label(text, name):
    """Set the text of the GRUB label whose id is "brand"."""
    def change(match):
        block = match[0]
        if not re.search(r'^\s*id\s*=\s*"brand"', block, re.M):
            return block
        return re.sub(r'^(\s*text\s*=\s*)".*"$', lambda line: f'{line[1]}"{name}"', block, flags=re.M)

    return re.sub(r"^\+ label \{.*?^\}", change, text, flags=re.M | re.S)


def apply_grub(brand, svg):
    source, target = core.path(GRUB_SOURCE), core.path(GRUB_THEME)
    if not (source / "theme.txt").is_file() or not target.parent.parent.is_dir():
        return False
    core.ensure_directory(target.parent)
    fresh, old = target.with_name(".noctis-new"), target.with_name(".noctis-old")
    for leftover in (fresh, old):
        shutil.rmtree(leftover, ignore_errors=True)
    try:
        shutil.copytree(source, fresh)
        for description in fresh.rglob("theme.txt"):
            description.write_text(replace_label(description.read_text("utf-8"), brand.name), "utf-8")
        if brand.logo != SHIPPED_LOGO:
            for picture in fresh.rglob("mark.png"):
                picture.write_bytes(render(svg, png_size(picture.read_bytes())[0]))
        for item in (fresh, *fresh.rglob("*")):
            item.chmod(0o755 if item.is_dir() else 0o644)
        if target.exists():
            os.replace(target, old)
        os.replace(fresh, target)
    finally:
        for leftover in (fresh, old):
            shutil.rmtree(leftover, ignore_errors=True)
    if core.path(BOOT_ENTRY).exists():
        ok([str(core.path(BOOT_ENTRY)), "update"], timeout=60)
    return True


def apply_plymouth(brand, svg):
    """Returns the themes whose files changed."""
    changed = []
    for theme in PLYMOUTH_THEMES:
        directory = core.path(f"/usr/share/plymouth/themes/{theme}")
        description, picture = directory / f"{theme}.plymouth", directory / "mark.png"
        if not description.is_file():
            continue
        before = core.read_text(description)
        after = re.sub(r"^BrandName=.*$", lambda _line: f"BrandName={brand.name}", before, flags=re.M)
        image = picture.read_bytes() if picture.is_file() else b""
        size = png_size(image)
        drawn = render(svg, size[0]) if size else image
        if after != before:
            core.atomic_write(description, after)
        if drawn != image:
            core.atomic_write(picture, drawn)
        if after != before or drawn != image:
            changed.append(theme)
    return changed


def apply_sddm(brand, svg):
    """theme.conf.user is SDDM's own override file: the theme itself stays untouched."""
    directory = core.path(SDDM_THEME)
    if not (directory / "theme.conf").is_file():
        return False
    logo = directory / "logo.user.png"
    values = {"brandName": brand.name}
    if brand.logo == SHIPPED_LOGO:
        logo.unlink(missing_ok=True)
    else:
        core.atomic_write(logo, render(svg, 512))
        values["brandLogo"] = logo.name
    target = directory / "theme.conf.user"
    lines = [line for line in core.read_text(target).splitlines() if line.strip() and not re.match(r"\s*(\[General\]|brandName=|brandLogo=)", line)]
    core.atomic_write(target, "\n".join(["[General]", *(f'{key}="{value}"' for key, value in values.items()), *lines]) + "\n")
    return True


def verb_brand_apply(args):
    options = parse_options(args, {"--name", "--logo"})
    with exclusive():
        brand = Brand()
        previous = brand.text
        if "--name" in options:
            brand.name = valid_name(options["--name"])
        if options.get("--logo") == "default":
            brand.logo = SHIPPED_LOGO
        elif "--logo" in options:
            source = options["--logo"]
            if not source.startswith("/"):
                raise UsageError("Indiquez le chemin complet du logo, ou « default ».")
            svg = valid_svg(read_as_caller(source))
            render(svg, 128)
            core.atomic_write(core.path(CUSTOM_LOGO), svg)
            brand.logo = CUSTOM_LOGO
        brand.name = valid_name(brand.name)
        svg = brand.drawing()
        brand.save()
        try:
            updated = []
            if apply_grub(brand, svg):
                updated.append("grub")
            if apply_sddm(brand, svg):
                updated.append("sddm")
            themes = apply_plymouth(brand, svg)
            if themes:
                updated.append("plymouth")
            if plymouth_theme() in themes and tool("dracut"):
                core.progress("Mise à jour de l'image de démarrage…")
                rebuild_initramfs(plymouth_theme())
        except (HelperError, OSError) as error:
            core.atomic_write(core.path(CONF), previous)
            if isinstance(error, HelperError):
                raise
            raise HelperError(f"Écriture impossible : {error.strerror} ({Path(str(error.filename)).name}).") from None
        log(f"branding applied to: {' '.join(updated) or 'nothing'}")
        return {"name": brand.name, "logo": brand.logo, "updated": updated}
