"""Wallpapers: choice per profile and per monitor, and the programs that draw them.

awww (or swww, its name until October 2025) draws pictures and GIF, mpvpaper draws videos.
What is on screen is recorded in $XDG_RUNTIME_DIR/noctis/wallpaper.json, shared with the daemon
(wallpaperd) that pauses animations.
"""
import contextlib
import json
import os
import re
import socket
import time
from pathlib import Path

from . import hypr, media, paths, util
from .errors import NoctisError, UsageError

MONITOR = re.compile(r"[A-Za-z0-9 ._-]{1,64}")


def directories():
    return [paths.share() / "wallpapers", paths.config() / "wallpapers", paths.pictures() / "Fonds d'écran", paths.pictures() / "Wallpapers"]


def library():
    """Available wallpapers: shipped ones first, then the user's."""
    found, seen = [], set()
    for index, directory in enumerate(directories()):
        if not directory.is_dir():
            continue
        for file in sorted(directory.iterdir(), key=lambda item: item.name.lower()):
            if file.name.startswith(".") or file.suffix.lower() not in media.IMAGES | media.VIDEOS | {".gif"} or not file.is_file():
                continue
            kind, real = media.kind(file), file.resolve()
            if kind and real not in seen:
                seen.add(real)
                found.append({"path": str(file), "name": file.stem.replace("-", " ").replace("_", " "), "type": kind, "builtin": index == 0})
    return found


def _usable(path):
    return bool(path) and media.kind(paths.asset(path)) is not None


def choices(profile, document):
    """{"*": path, "<monitor>": path} for a profile, user choices first."""
    chosen = document["wallpaper"]["choices"].get(profile["id"])
    result = {name: path for name, path in (chosen if isinstance(chosen, dict) else {}).items() if isinstance(path, str) and _usable(path)}
    if "*" not in result:
        default = (profile.get("wallpaper") or {}).get("path")
        if _usable(default):
            result["*"] = str(paths.asset(default))
        else:
            shipped = next((item["path"] for item in library() if item["builtin"]), None)
            if shipped:
                result["*"] = shipped
    return result


def main_picture(profile, document):
    """The wallpaper that drives the palette and the lock screen, with warnings."""
    wanted = (profile.get("wallpaper") or {}).get("path")
    picture = choices(profile, document).get("*")
    if picture is None:
        return None, ["Aucun fond d'écran utilisable n'a été trouvé."]
    if wanted and not _usable(wanted) and not document["wallpaper"]["choices"].get(profile["id"], {}).get("*"):
        return picture, [f"Fond d'écran du profil absent ({wanted}) : remplacé par {Path(picture).name}."]
    return picture, []


def still_only(profile):
    """Profiles without animations never decode video: they show one frame."""
    return (profile.get("hyprland") or {}).get("animations") == "off"


# What is on screen -----------------------------------------------------------------------------

def _record():
    return paths.runtime() / "wallpaper.json"


def shown():
    document = util.read_json(_record(), {})
    return document if isinstance(document, dict) and isinstance(document.get("outputs"), dict) else {"outputs": {}, "paused": False}


def _save_shown(document):
    util.write_json(_record(), document)


def _socket(monitor):
    return paths.runtime() / f"mpv-{re.sub(r'[^A-Za-z0-9-]', '_', monitor)}.sock"


def monitors():
    answer = hypr.query("monitors")
    return [item for item in answer if not item.get("disabled")] if isinstance(answer, list) else []


def painter():
    """Installed program that draws still pictures. Both understand the same commands."""
    return next((name for name in ("awww", "swww") if util.have(name) and util.have(f"{name}-daemon")), None)


def _painter_ready():
    """Start the daemon of the painter when needed."""
    name = painter()
    if name is None:
        raise NoctisError("Ni awww ni swww n'est installé : fond d'écran inchangé.")
    if util.run([name, "query"], timeout=5).returncode == 0:
        return
    util.spawn([f"{name}-daemon", "--no-cache"])
    for _ in range(60):
        time.sleep(0.05)
        if util.run([name, "query"], timeout=5).returncode == 0:
            return
    raise NoctisError(f"{name}-daemon ne démarre pas : fond d'écran inchangé.")


def _paint(monitor, path, fade):
    name = painter() or "swww"
    command = [name, "img", "--outputs", monitor, "--resize", "crop"]
    if fade:
        command += ["--transition-type", "fade", "--transition-duration", "1.1", "--transition-fps", "60", "--transition-bezier", ".3,0,.2,1"]
    else:
        command += ["--transition-type", "none"]
    result = util.run([*command, path], timeout=60)
    if result.returncode != 0:
        raise NoctisError(f"{name} : {(result.stderr.strip().splitlines() or ['échec'])[-1]}")


def mpv_options(monitor, fps):
    return " ".join(("no-audio", "no-config", "loop-file=inf", "hwdec=auto-safe", "panscan=1.0", "no-osc", "osd-level=0",
                     "no-input-default-bindings", "load-scripts=no", "ytdl=no", "cache=no", "video-sync=display-vdrop",
                     f"vf=fps={fps}", f"input-ipc-server={_socket(monitor)}"))


def _alive(entry):
    """True when the recorded pid is still our mpvpaper (pids are reused)."""
    try:
        return Path(f"/proc/{entry['pid']}/comm").read_text().strip() == "mpvpaper"
    except (KeyError, OSError, TypeError):
        return False


def _stop(entry):
    if _alive(entry):
        util.terminate(entry["pid"])


def mpv(monitor, *command):
    """Send one command to the mpv instance of a monitor."""
    with contextlib.suppress(OSError), socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.settimeout(2)
        connection.connect(str(_socket(monitor)))
        connection.sendall(json.dumps({"command": list(command)}).encode() + b"\n")
        return b'"error":"success"' in connection.recv(4096)
    return False


def show(profile, document, fade=True):
    """Make every connected monitor show its wallpaper. Returns {monitor: path}."""
    if not hypr.running():
        return {}
    chosen, screens, result = choices(profile, document), monitors(), {}
    fps = int((profile.get("wallpaper") or {}).get("fps_limit", 30))
    with util.lock("wallpaper", 30):
        record = shown()
        outputs, ready = record["outputs"], False
        for name in [name for name in outputs if name not in {screen["name"] for screen in screens}]:
            _stop(outputs.pop(name))
        for screen in screens:
            name = screen["name"]
            path = chosen.get(name) or chosen.get("*")
            if path is None:
                continue
            path, kind = str(paths.asset(path)), media.kind(paths.asset(path))
            if kind != "image" and still_only(profile):
                path, kind = str(media.still(path)), "image"
            previous = outputs.get(name) or {}
            same = previous.get("path") == path and previous.get("fps") == (fps if kind == "video" else None)
            if same and (kind != "video" or _alive(previous)):
                result[name] = path
                continue
            if not ready:
                _painter_ready()
                ready = True
            # The frame of a video is painted first: no black flash while mpv starts, and
            # something to show when it stops.
            _paint(name, media.still(path) if kind == "video" else path, fade)
            entry = {"path": path, "type": kind, "paused": [], "fps": None}
            if kind == "video":
                if not util.have("mpvpaper"):
                    raise NoctisError("mpvpaper n'est pas installé : impossible d'animer le fond d'écran.")
                _socket(name).unlink(missing_ok=True)
                player = util.spawn(["mpvpaper", "--mpv-options", mpv_options(name, fps), name, path])
                entry.update(pid=player.pid, fps=fps)
            _stop(previous)
            outputs[name] = entry
            result[name] = path
        _save_shown(record)
    poke("refresh")
    return result


def set_paused(monitor, entry, reasons):
    """Apply the reasons to pause one output. Returns True when the state changed."""
    was, entry["paused"] = bool(entry.get("paused")), list(reasons)
    if entry["type"] == "image" or was == bool(reasons):
        return False
    if entry["type"] == "video":
        return mpv(monitor, "set_property", "pause", bool(reasons))
    # The painter has no pause: a still frame replaces the GIF, and the GIF comes back on resume.
    with contextlib.suppress(NoctisError):
        _paint(monitor, media.still(entry["path"]) if reasons else entry["path"], False)
    return True


def poke(message):
    """Talk to the daemon. Returns False when it is not running."""
    with contextlib.suppress(OSError), socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as connection:
        connection.connect(str(paths.runtime() / "wallpaperd.sock"))
        connection.send(message.encode())
        return True
    return False


def pause(paused):
    """Pause or resume by hand: the choice holds until the opposite command."""
    with util.lock("wallpaper"):
        record = shown()
        record["paused"] = paused
        _save_shown(record)
    if not poke("refresh"):
        with util.lock("wallpaper"):
            record = shown()
            for name, entry in record["outputs"].items():
                set_paused(name, entry, ["manual"] if paused else [])
            _save_shown(record)


# Choices ---------------------------------------------------------------------------------------

def choose(document, profile_id, path, monitor=None):
    """Record a choice in the state document."""
    file = Path(path).expanduser().absolute()
    if not file.is_file():
        raise NoctisError(f"Fichier introuvable : {file}")
    if media.kind(file) is None:
        raise NoctisError(f"Format non pris en charge : {file.name}")
    if monitor and not MONITOR.fullmatch(monitor):
        raise UsageError("Nom d'écran non valide.")
    per_profile = document["wallpaper"]["choices"].setdefault(profile_id, {})
    if monitor:
        per_profile[monitor] = str(file)
    else:
        per_profile.clear()
        per_profile["*"] = str(file)
    return str(file)


def following(profile, document):
    """The wallpaper after the current one, in library order."""
    available = [item["path"] for item in library()]
    if not available:
        raise NoctisError("Aucun fond d'écran disponible.")
    current = choices(profile, document).get("*")
    position = available.index(current) if current in available else -1
    return available[(position + 1) % len(available)]


def status(profile, document):
    record = shown()
    outputs = [{"monitor": name, "path": entry.get("path"), "type": entry.get("type"), "paused": bool(entry.get("paused")),
                "reasons": entry.get("paused") or []} for name, entry in sorted(record["outputs"].items())]
    current = choices(profile, document).get("*")
    options = document["wallpaper"]
    return {"current": current, "type": media.kind(current) if current else None,
            "paused": bool(record.get("paused")) or any(item["paused"] for item in outputs), "outputs": outputs,
            "pause_on_battery": options.get("pause_on_battery", True) is not False,
            "slideshow_minutes": int(options.get("slideshow_minutes") or 0),
            "daemon": poke("ping")}


def thumbnails(items, size=512):
    """Fill the thumbnail cache. A file that cannot be decoded simply has no preview."""
    from concurrent.futures import ThreadPoolExecutor

    def one(item):
        try:
            item["thumbnail"] = str(media.preview(item["path"], size))
        except (NoctisError, OSError):
            item["thumbnail"] = None
        return item
    with ThreadPoolExecutor(max_workers=max(1, min(4, (os.cpu_count() or 2) - 1))) as pool:
        return list(pool.map(one, items))
