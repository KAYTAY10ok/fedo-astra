"""Every location used by the CLI.

NOCTIS_PREFIX relocates the system directories so that the whole tool runs from a staged tree.
Values are computed on each access: tests change the environment between calls.
"""
import os
import pwd
from pathlib import Path


def prefix():
    return Path(os.environ.get("NOCTIS_PREFIX") or "/")


def relocated():
    return prefix() != Path("/")


def system(path):
    """Map an absolute system path below the prefix; leave paths already inside it alone."""
    path, root = Path(path), prefix()
    if root == Path("/") or path.is_relative_to(root):
        return path
    return root / path.relative_to("/")


def asset(path):
    """Map a path written in a profile: shipped assets follow the prefix, user files do not."""
    path = Path(path)
    return system(path) if path.is_relative_to("/usr/share/noctis") else path


def share():
    return system("/usr/share/noctis")


def etc():
    return system("/etc/noctis")


def run():
    return system("/run/noctis")


def libexec():
    return system("/usr/libexec/noctis")


def home():
    return Path(os.environ.get("HOME") or pwd.getpwuid(os.getuid()).pw_dir)


def _xdg(variable, default):
    value = os.environ.get(variable)
    # The XDG specification says that relative values must be ignored.
    return Path(value) if value and value.startswith("/") else home() / default


def config_home():
    return _xdg("XDG_CONFIG_HOME", ".config")


def config():
    return config_home() / "noctis"


def generated():
    return config() / "generated"


def state():
    return _xdg("XDG_STATE_HOME", ".local/state") / "noctis"


def cache():
    return _xdg("XDG_CACHE_HOME", ".cache") / "noctis"


def runtime():
    base = os.environ.get("XDG_RUNTIME_DIR")
    return Path(base) / "noctis" if base else state() / "run"


def pictures():
    """Localised pictures directory, from user-dirs.dirs."""
    try:
        for line in (config_home() / "user-dirs.dirs").read_text("utf-8").splitlines():
            if line.startswith("XDG_PICTURES_DIR="):
                value = line.split("=", 1)[1].strip().strip('"').replace("$HOME", str(home()))
                if value.startswith("/") and Path(value) != home():
                    return Path(value)
    except (OSError, UnicodeDecodeError):
        pass
    return home() / "Images"


def display(path):
    """Shorten the home directory for messages."""
    try:
        return "~/" + str(Path(path).relative_to(home()))
    except ValueError:
        return str(path)


def profiles_builtin():
    return share() / "profiles/graphics"


def profiles_user():
    return config() / "profiles"


def rollback():
    return state() / "rollback"


def command():
    """The noctis program itself, for what it starts in the background."""
    installed = system("/usr/bin/noctis")
    return installed if installed.is_file() else Path(__file__).resolve().parent.parent / "bin/noctis"
