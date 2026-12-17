"""Daemon that pauses animated wallpapers when nobody can see them.

Started once by the Hyprland session. It sleeps in poll() and wakes up only for a compositor
event, a power event from the kernel, a command from the CLI, or the slideshow timer. Hyprland
announces no event when a screen turns off or on: while that matters, it also looks now and then.
"""
import contextlib
import fcntl
import os
import select
import signal
import socket
import sys
import time

from . import hypr, paths, power, profiles, state, util, wallpaper
from .errors import BusyError, NoctisError

EVENTS = frozenset((b"openwindow", b"closewindow", b"movewindowv2", b"workspacev2", b"focusedmonv2", b"fullscreen",
                    b"changefloatingmode", b"activespecialv2", b"moveworkspacev2", b"activewindowv2", b"configreloaded",
                    b"monitoraddedv2", b"monitorremovedv2"))
SCREENS = frozenset((b"monitoraddedv2", b"monitorremovedv2"))
SETTLE = 0.2
LOOK_PLAYING = 20.0  # seconds before a screen that turned off is noticed
LOOK_DARK = 5.0  # and before one that turned on again is
RETRY = 5.0
COVERED = 0.92


def covered_share(area, windows):
    """Share of a rectangle (x, y, w, h) hidden by the union of other rectangles."""
    left, top, width, height = area
    boxes = [(max(x, left), max(y, top), min(x + w, left + width), min(y + h, top + height)) for x, y, w, h in windows]
    boxes = [box for box in boxes if box[0] < box[2] and box[1] < box[3]]
    if not boxes or width <= 0 or height <= 0:
        return 0.0
    edges = sorted({edge for box in boxes for edge in (box[0], box[2])})
    total = 0
    for start, end in zip(edges, edges[1:]):
        spans = sorted((box[1], box[3]) for box in boxes if box[0] <= start and box[2] >= end)
        reached = None
        for low, high in spans:
            if reached is None or low > reached:
                total += (high - low) * (end - start)
                reached = high
            elif high > reached:
                total += (high - reached) * (end - start)
                reached = high
    return total / (width * height)


def reasons_for(screen, clients, options):
    """Why the wallpaper of a monitor should be paused: a list, empty to let it play."""
    reasons = []
    if options["manual"]:
        reasons.append("manual")
    if options["battery"]:
        reasons.append("battery")
    if not screen.get("dpmsStatus", True):
        reasons.append("dpms")
    if not options["pause_when_covered"]:
        return reasons
    spaces = {(screen.get("activeWorkspace") or {}).get("id"), (screen.get("specialWorkspace") or {}).get("id") or None} - {None}
    visible = [item for item in clients if (item.get("workspace") or {}).get("id") in spaces and item.get("mapped", True)
               and not item.get("hidden") and item.get("monitor") == screen.get("id")]
    if any(item.get("fullscreen") in (1, 2, 3) for item in visible):
        reasons.append("fullscreen")
        return reasons
    # Session tiles are translucent on purpose: the wallpaper stays visible through them.
    boxes = [(*item["at"], *item["size"]) for item in visible if not str(item.get("class", "")).startswith("noctis-tile")]
    scale = screen.get("scale") or 1
    width, height = screen["width"] / scale, screen["height"] / scale
    if screen.get("transform", 0) % 2:
        width, height = height, width
    reserved = (screen.get("reserved") or [0, 0, 0, 0])
    area = (screen["x"] + reserved[0], screen["y"] + reserved[1], width - reserved[0] - reserved[2], height - reserved[1] - reserved[3])
    if covered_share(area, boxes) >= COVERED:
        reasons.append("covered")
    return reasons


def look_after(outputs):
    """Seconds until the state of the screens must be read again, None when nothing depends on it."""
    reasons = [entry.get("paused") or [] for entry in outputs.values() if entry.get("type") in ("gif", "video")]
    if any("dpms" in item for item in reasons):
        return LOOK_DARK
    return LOOK_PLAYING if not all(reasons) else None


class Daemon:
    def __init__(self):
        self.next_slide = self.next_look = None
        self.options = {}
        self.read_options()

    def read_options(self):
        document = state.load()
        self.document = document
        try:
            self.profile = profiles.resolve(state.current_profile(document))
        except NoctisError:
            self.profile = {"id": state.current_profile(document)}
        settings = document["wallpaper"]
        self.pause_on_battery = settings.get("pause_on_battery", True) is not False
        self.pause_when_covered = (self.profile.get("wallpaper") or {}).get("pause_when_covered", True)
        minutes = settings.get("slideshow_minutes")
        self.slide_every = minutes * 60 if isinstance(minutes, (int, float)) and minutes > 0 else None
        if self.slide_every is None:
            self.next_slide = None
        elif self.next_slide is None or self.next_slide - time.monotonic() > self.slide_every:
            self.next_slide = time.monotonic() + self.slide_every

    def show(self):
        """Returns False when it must be tried again."""
        try:
            wallpaper.show(self.profile, self.document)
        except BusyError:
            return False
        except (NoctisError, OSError):
            pass
        return True

    def slide(self):
        from . import engine
        with contextlib.suppress(NoctisError, OSError), util.lock():
            document = state.load()
            profile = profiles.resolve(state.current_profile(document))
            wallpaper.choose(document, profile["id"], wallpaper.following(profile, document))
            engine.activate(document, "diaporama", keep_point=False)
            wallpaper.show(profile, document)
        self.next_slide = time.monotonic() + self.slide_every if self.slide_every else None
        self.read_options()

    def watch(self):
        """evaluate(), and when to do it again. Returns False when it must be tried again."""
        try:
            self.evaluate()
        except (NoctisError, OSError):
            return False
        wait = look_after(wallpaper.shown()["outputs"])
        self.next_look = None if wait is None else time.monotonic() + wait
        return True

    def evaluate(self):
        record = wallpaper.shown()
        animated = {name: entry for name, entry in record["outputs"].items() if entry.get("type") in ("gif", "video")}
        if not animated:
            return
        screens = {item["name"]: item for item in wallpaper.monitors()}
        clients = hypr.query("clients") or []
        options = {"manual": bool(record.get("paused")), "battery": self.pause_on_battery and power.on_battery(),
                   "pause_when_covered": self.pause_when_covered}
        with util.lock("wallpaper"):
            record = wallpaper.shown()
            dirty = False
            for name in animated:
                entry, screen = record["outputs"].get(name), screens.get(name)
                if entry is None or screen is None or entry.get("type") == "image":
                    continue
                wanted = reasons_for(screen, clients, options)
                if wanted != entry.get("paused"):
                    wallpaper.set_paused(name, entry, wanted)
                    dirty = True
            if dirty:
                wallpaper._save_shown(record)

    def stop(self):
        """The compositor is gone: nothing can draw any more."""
        with contextlib.suppress(NoctisError, OSError), util.lock("wallpaper"):
            for entry in wallpaper.shown()["outputs"].values():
                wallpaper._stop(entry)
            wallpaper._save_shown({"outputs": {}, "paused": False})


def _control():
    path = paths.runtime() / "wallpaperd.sock"
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.unlink(missing_ok=True)
    connection = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM | socket.SOCK_CLOEXEC | socket.SOCK_NONBLOCK)
    connection.bind(str(path))
    return connection


def main():
    if not hypr.running():
        raise NoctisError("wallpaperd a besoin d'une session Hyprland.")
    paths.runtime().mkdir(parents=True, exist_ok=True, mode=0o700)
    guard = open(paths.runtime() / "wallpaperd.lock", "w")
    try:
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return
    events = hypr.events()
    if events is None:
        raise NoctisError("Flux d'événements Hyprland inaccessible.")
    control, supply, daemon = _control(), power.monitor(), Daemon()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    poller = select.poll()
    for connection in filter(None, (events, control, supply)):
        poller.register(connection, select.POLLIN)
    # A previous session may have left its record behind.
    with util.lock("wallpaper", 120):
        wallpaper._save_shown({"outputs": {}, "paused": False})
        wallpaper.stop_strays()
    buffer, due, screens_changed = b"", time.monotonic(), not daemon.show()
    supply_state = power.on_battery()
    try:
        while True:
            deadlines = [moment for moment in (due, daemon.next_slide, daemon.next_look) if moment is not None]
            timeout = None if not deadlines else max(0, min(deadlines) - time.monotonic()) * 1000
            ready = {descriptor for descriptor, _ in poller.poll(timeout)}
            if events.fileno() in ready:
                data = events.recv(65536)
                if not data:
                    break
                *lines, buffer = (buffer + data).split(b"\n")
                names = {line.split(b">>", 1)[0] for line in lines}
                if names & EVENTS and due is None:
                    due = time.monotonic() + SETTLE
                screens_changed = screens_changed or bool(names & SCREENS)
            if control.fileno() in ready:
                with contextlib.suppress(BlockingIOError):
                    while message := control.recv(256):
                        if message == b"refresh":
                            daemon.read_options()
                            due = time.monotonic()
            if supply is not None and supply.fileno() in ready:
                with contextlib.suppress(BlockingIOError, OSError):
                    while True:
                        if power.is_power_event(supply.recv(65536)) and power.on_battery() != supply_state:
                            supply_state, due = power.on_battery(), time.monotonic()
            now = time.monotonic()
            if any(moment is not None and now >= moment for moment in (due, daemon.next_look)):
                due = daemon.next_look = None
                if screens_changed:
                    screens_changed = not daemon.show()
                if not daemon.watch() or screens_changed:
                    due = time.monotonic() + RETRY
            if daemon.next_slide is not None and now >= daemon.next_slide:
                daemon.slide()
    except SystemExit:
        pass
    finally:
        with contextlib.suppress(OSError):
            (paths.runtime() / "wallpaperd.sock").unlink()
        daemon.stop()
        # The daemon that draws still pictures follows the compositor down by itself.
        os.close(guard.fileno())
