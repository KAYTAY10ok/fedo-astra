"""Hyprland: request socket, event socket and offline verification of a configuration."""
import json
import os
import shutil
import socket
import tempfile
from pathlib import Path

from . import luagen, paths, util


def _directory():
    runtime, signature = os.environ.get("XDG_RUNTIME_DIR"), os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")
    if runtime and signature:
        directory = Path(runtime) / "hypr" / signature
        if (directory / ".socket.sock").exists():
            return directory
    return None


def running():
    return _directory() is not None


def request(message, timeout=5.0):
    """Send one request to the running compositor. None when there is no compositor."""
    directory = _directory()
    if directory is None:
        return None
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
            connection.settimeout(timeout)
            connection.connect(str(directory / ".socket.sock"))
            connection.sendall(message.encode())
            chunks = []
            while chunk := connection.recv(65536):
                chunks.append(chunk)
    except OSError:
        return None
    return b"".join(chunks).decode("utf-8", "replace")


def query(command):
    """A "-j" request, decoded. None on any failure."""
    answer = request(f"j/{command}")
    if answer is None:
        return None
    try:
        return json.loads(answer)
    except ValueError:
        return None


def dispatch(code):
    return (request(f"/dispatch {code}") or "").strip() == "ok"


def evaluate(code):
    return (request(f"/eval {code}") or "").strip() == "ok"


def reload():
    return (request("/reload") or "").strip() == "ok"


def config_errors():
    """Errors of the running configuration (a list of strings, empty when it is healthy)."""
    answer = query("configerrors")
    return [entry for entry in answer if isinstance(entry, str) and entry.strip()] if isinstance(answer, list) else []


def from_user_file(error):
    """True when the first place named by an error is the user's own file, which Noctis never writes."""
    return "/hypr/user.lua:" in error.split("\n", 1)[0]


def events():
    """Connected event socket (socket2), or None."""
    directory = _directory()
    if directory is None:
        return None
    connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM | socket.SOCK_CLOEXEC)
    try:
        connection.connect(str(directory / ".socket2.sock"))
        return connection
    except OSError:
        connection.close()
        return None


def can_verify():
    """Hyprland refuses to run as root and needs a runtime directory, even to check a file."""
    return os.getuid() != 0 and bool(os.environ.get("XDG_RUNTIME_DIR")) and util.have("Hyprland")


def verify(files, user_file=None):
    """Check generated files with Hyprland's own parser, in a temporary configuration tree.

    files maps names below generated/hypr/ to their text. Returns (verified, errors); verified is
    False when the check could not run (no Hyprland here), which is not an error by itself.
    The user's own user.lua only takes part when given: its mistakes must not block a profile.
    """
    if not can_verify():
        return False, []
    with tempfile.TemporaryDirectory(prefix="noctis-verify-") as directory:
        tree = Path(directory)
        generated = tree / "noctis/generated/hypr"
        generated.mkdir(parents=True)
        (tree / "hypr").mkdir()
        for name, text in files.items():
            (generated / name).write_text(text, "utf-8")
        if user_file is not None:
            shutil.copyfile(user_file, tree / "hypr/user.lua")
        entry = tree / "hypr/hyprland.lua"
        entry.write_text(f"dofile({luagen.quote(str(paths.share() / 'hypr/init.lua'))})\n", "utf-8")
        environment = dict(os.environ, XDG_CONFIG_HOME=str(tree), NOCTIS_VERIFY="1")
        environment.pop("HYPRLAND_INSTANCE_SIGNATURE", None)
        result = util.run(["Hyprland", "--verify-config", "-c", entry], timeout=20, env=environment)
        output = result.stdout + result.stderr
        _, marker, report = output.partition("Config parsing result:")
        if result.returncode == 0 and "config ok" in report:
            return True, []
        if not marker:
            return False, [f"Hyprland n'a pas pu vérifier la configuration (code {result.returncode})"]
        lines = [line.strip().replace(str(tree), "~/.config") for line in report.splitlines()]
        # Lua appends a stack traceback to every message: keep the messages.
        errors = [line for line in lines if line and not line.startswith(("[C]", "stack traceback", "config ok", "=", "("))]
        return True, errors[:12] or ["configuration refusée par Hyprland"]
