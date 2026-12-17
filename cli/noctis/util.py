"""Small helpers shared by all commands: atomic files, locks, child processes."""
import contextlib
import fcntl
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from . import paths
from .errors import BusyError, NoctisError


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text("utf-8"))
    except FileNotFoundError:
        return default
    except (OSError, ValueError):
        return default


def write_atomic(path, text, mode=0o600):
    """Write next to the target, flush to disk, then rename: readers never see half a file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = text.encode("utf-8") if isinstance(text, str) else text
    handle, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(handle, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(temporary)
        raise


def write_json(path, document):
    write_atomic(path, json.dumps(document, ensure_ascii=False, indent=2) + "\n")


@contextlib.contextmanager
def lock(name="engine", timeout=20):
    """Serialise commands that rewrite generated files (two shortcuts pressed in a row)."""
    directory = paths.state()
    directory.mkdir(parents=True, exist_ok=True)
    with open(directory / f"{name}.lock", "w") as handle:
        deadline = time.monotonic() + timeout
        while True:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() > deadline:
                    raise BusyError("Une autre opération Noctis est en cours, réessayez dans un instant.") from None
                time.sleep(0.05)
        yield


_STAMP = re.compile(r"(\d{8}-\d{6})(?:-(\d+))?$")


def stamp_key(name):
    """Sort key of a name that ends with a stamp of next_stamp()."""
    match = _STAMP.search(name)
    return (match[1], int(match[2] or 1)) if match else ("", 0)


def next_stamp(names):
    """<date>-<time>[-<serial>], always after every stamp in names: the local clock goes back with
    daylight saving time, when travelling, or after Windows wrote its own time to the hardware clock."""
    now, last = time.strftime("%Y%m%d-%H%M%S"), max(map(stamp_key, names), default=("", 0))
    return now if (now, 1) > last else f"{last[0]}-{last[1] + 1}"


def have(program):
    return shutil.which(program) is not None


def run(command, timeout=30, stdin=None, env=None, cwd=None):
    """Run a program and capture its output. Never raises: a missing program is exit code 127.

    The output is meant to be parsed, so programs answer in English whatever the language of the session.
    """
    if env is None:
        env = dict(os.environ, LC_ALL="C.UTF-8", LANGUAGE="C")
    try:
        return subprocess.run([str(part) for part in command], input=stdin, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=timeout, env=env, cwd=cwd,
                              stdin=subprocess.DEVNULL if stdin is None else None)
    except FileNotFoundError:
        return subprocess.CompletedProcess(command, 127, "", f"{command[0]} : programme introuvable")
    except PermissionError as error:
        return subprocess.CompletedProcess(command, 126, "", str(error))
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(command, 124, "", f"{command[0]} : délai dépassé ({timeout} s)")


def spawn(command, env=None, log=None):
    """Start a long-lived program that survives this command."""
    output = subprocess.DEVNULL
    if log:
        log.parent.mkdir(parents=True, exist_ok=True)
        output = open(log, "wb")
    try:
        return subprocess.Popen([str(part) for part in command], stdin=subprocess.DEVNULL, stdout=output,
                                stderr=subprocess.STDOUT if log else subprocess.DEVNULL, start_new_session=True,
                                env=env, cwd=paths.home() if paths.home().is_dir() else "/")
    finally:
        if log:
            output.close()


def processes(*names):
    """Processes of the current user whose command name is in names, as (pid, name)."""
    found, uid = [], os.getuid()
    for entry in os.scandir("/proc"):
        if not entry.name.isdigit():
            continue
        try:
            if entry.stat().st_uid != uid:
                continue
            with open(f"/proc/{entry.name}/comm") as handle:
                name = handle.read().strip()
        except OSError:
            continue
        if name in names:
            found.append((int(entry.name), name))
    return found


def signal_if_handled(signum, *names):
    """Send a reload signal, but only to processes that installed a handler for it.

    The default action of SIGUSR1/SIGUSR2 is to terminate, so a program that is still starting
    up (or an unrelated one with the same name) must be skipped.
    """
    count = 0
    for pid, _name in processes(*names):
        try:
            with open(f"/proc/{pid}/status") as handle:
                caught = next((int(line.split()[1], 16) for line in handle if line.startswith("SigCgt:")), 0)
            if caught >> (signum - 1) & 1:
                os.kill(pid, signum)
                count += 1
        except (OSError, ValueError):
            continue
    return count


def terminate(pid, timeout=2.0):
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.kill(pid, signal.SIGTERM)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            os.kill(pid, 0)
            with contextlib.suppress(ChildProcessError):
                os.waitpid(pid, os.WNOHANG)
            time.sleep(0.02)
        os.kill(pid, signal.SIGKILL)


def notify(title, body="", urgency="normal"):
    """Returns False when nobody could show it."""
    return bool(os.environ.get("WAYLAND_DISPLAY")) and have("notify-send") and \
        run(["notify-send", "-a", "Noctis", "-u", urgency, "-i", "preferences-desktop-theme", title, body], timeout=5).returncode == 0


def _notices():
    return paths.runtime() / "notices.json"


def announce(title, body):
    """Tell something that must not be missed: now, or at the start of the session when nothing
    shows notifications yet."""
    progress(f"{title} : {body}")
    if not notify(title, body, "critical"):
        waiting = read_json(_notices(), [])
        with contextlib.suppress(OSError):
            write_json(_notices(), [*(waiting if isinstance(waiting, list) else []), body])


def pending_notices():
    """What announce() could not show. Asking empties the list."""
    waiting = read_json(_notices(), [])
    with contextlib.suppress(OSError):
        _notices().unlink(missing_ok=True)
    return [item for item in waiting if isinstance(item, str)] if isinstance(waiting, list) else []


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def human_size(value):
    for unit in ("o", "Kio", "Mio", "Gio"):
        if value < 1024 or unit == "Gio":
            return f"{value:.0f} {unit}" if unit == "o" else f"{value:.1f} {unit}"
        value /= 1024


def stream(command, env=None):
    """Run a program whose progress (stderr) the user must see. Its stdout is captured."""
    sys.stderr.flush()
    try:
        return subprocess.run([str(part) for part in command], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True,
                              encoding="utf-8", errors="replace", env=env)
    except FileNotFoundError:
        return subprocess.CompletedProcess(command, 127, "", f"{command[0]} : programme introuvable")
    except PermissionError as error:
        return subprocess.CompletedProcess(command, 126, "", str(error))


def chatter(command, env=None):
    """Like stream(), for programs that write their progress to stdout: everything goes to stderr,
    because stdout is reserved for the JSON document. Returns the exit code."""
    sys.stderr.flush()
    try:
        return subprocess.run([str(part) for part in command], stdin=subprocess.DEVNULL, stdout=2, env=env).returncode
    except FileNotFoundError:
        return 127
    except PermissionError:
        return 126


def progress(message):
    print(message, file=sys.stderr, flush=True)


def last_line(text, default=""):
    lines = [line.strip() for line in (text or "").splitlines() if line.strip()]
    return lines[-1] if lines else default


def confirm(question):
    """Ask on the terminal. False when nobody can answer."""
    if not (sys.stdin.isatty() and sys.stderr.isatty()):
        return False
    print(f"{question} [o/N] ", end="", file=sys.stderr, flush=True)
    return sys.stdin.readline().strip().lower() in ("o", "oui", "y", "yes")


def interactive(command):
    """Run a program that talks to the user directly; stdout stays reserved for the JSON document."""
    sys.stderr.flush()
    try:
        return subprocess.run([str(part) for part in command], stdout=2).returncode
    except FileNotFoundError:
        return 127
