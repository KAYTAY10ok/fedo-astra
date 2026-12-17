"""Wallpaper files: type detection, still frames and thumbnails."""
import hashlib
import os
import re
from pathlib import Path

from . import paths, util
from .errors import NoctisError

IMAGES = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".jxl", ".avif"}
VIDEOS = {".mp4", ".webm", ".mkv", ".mov", ".avi", ".m4v"}
# Paths end up in configuration files: a line break there would start a directive of its own, and a
# name that is not UTF-8 cannot be written at all.
_UNSAFE = re.compile(r"[\x00-\x1f\x7f\ud800-\udfff]")


def writable(path):
    """True when the path can be written in a configuration file."""
    return not _UNSAFE.search(str(path))


def kind(path):
    """"image", "gif", "video", or None for anything else. Based on content first."""
    path = Path(path)
    try:
        with open(path, "rb") as handle:
            head = handle.read(64)
    except OSError:
        return None
    if head.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    if head.startswith(b"\x1aE\xdf\xa3") or (head[4:8] == b"ftyp" and head[8:12] not in (b"avif", b"avis", b"heic", b"mif1")) \
            or (head.startswith(b"RIFF") and head[8:11] == b"AVI"):
        return "video"
    if head.startswith((b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff", b"BM", b"\xff\x0a", b"\0\0\0\x0cJXL ")) \
            or (head.startswith(b"RIFF") and head[8:12] == b"WEBP") or head[4:12] in (b"ftypavif", b"ftypavis"):
        return "image"
    return None


def _cached(path, size):
    information = Path(path).stat()
    key = hashlib.sha256(f"{os.path.realpath(path)}\0{information.st_mtime_ns}\0{information.st_size}\0{size}".encode()).hexdigest()[:32]
    return paths.cache() / "thumbnails" / f"{key}.png"


def _convert(path, target, size, media):
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(f".{target.name}.{os.getpid()}.png")
    scale = f"scale='min({size},iw)':-2:flags=lanczos"
    seek = ["-ss", "1"] if media == "video" else []
    attempts = [["ffmpeg", "-v", "error", "-y", *seek, "-i", path, "-frames:v", "1", "-vf", scale, temporary],
                ["ffmpeg", "-v", "error", "-y", "-i", path, "-frames:v", "1", "-vf", scale, temporary],
                ["magick", f"{path}[0]", "-auto-orient", "-resize", f"{size}x>", temporary]]
    if media != "video":
        attempts.reverse()
    error = ""
    try:
        for command in attempts:
            result = util.run(command, timeout=60)
            if result.returncode == 0 and temporary.is_file() and temporary.stat().st_size:
                os.replace(temporary, target)
                return target
            error = result.stderr.strip().splitlines()[-1] if result.stderr.strip() else error
    finally:
        temporary.unlink(missing_ok=True)
    raise NoctisError(f"Aperçu impossible pour {Path(path).name} : {error or 'ffmpeg ou ImageMagick requis'}")


def preview(path, size=512):
    """Cached PNG preview of any wallpaper."""
    media = kind(path)
    if media is None:
        raise NoctisError(f"Format non pris en charge : {path}")
    target = _cached(path, size)
    return target if target.is_file() else _convert(path, target, size, media)


def still(path):
    """An image that programs without video support can show: the file itself, or a full-size frame."""
    media = kind(path)
    if media == "image":
        return Path(path)
    return preview(path, 3840)
