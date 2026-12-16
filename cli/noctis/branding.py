"""Display name, tagline and logo: /etc/noctis/branding.conf."""
import re
import shlex

from . import paths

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
