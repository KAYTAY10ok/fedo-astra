#!/usr/bin/env python3
"""Assemble the files that Noctis adds to a Fedora installation, as one reproducible archive.

Usage: build_payload.py <output dir>
Creates payload.tar.zst, payload.sha256 and payload.manifest (path, mode, SHA-256).

Rules: layout.map maps sources to targets; a file that starts with "#!" is executable; nothing
outside Git (ignored files, caches, test data) and no file above 100 MiB is ever included.
"""
import hashlib
import io
import os
import subprocess
import sys
import tarfile

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_NAMES = {"__pycache__", ".gitkeep", "references", "rootfs", "check_modules.py", "generator"}
SKIP_SUFFIXES = (".pyc", ".swp", "~")


def layout():
    with open(os.path.join(TOP, "build/layout.map"), encoding="utf-8") as f:
        for line in f:
            line = line.split("#", 1)[0].strip()
            if line:
                source, target, mode = (x.strip() for x in line.split("|"))
                yield source, target, int(mode, 8)


def tracked():
    out = subprocess.run(
        ["git", "-c", "safe.directory=*", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=TOP, capture_output=True, check=True).stdout
    return {os.path.join(TOP, p) for p in out.decode().split("\0") if p}


def collect():
    allowed = tracked()
    files = {}
    for source, target, mode in layout():
        base = os.path.join(TOP, source)
        if not os.path.isdir(base):
            continue
        for folder, dirs, names in os.walk(base):
            # "rootfs" trees have their own rule, except when they are the source itself.
            dirs[:] = sorted(d for d in dirs if d not in SKIP_NAMES)
            for name in sorted(names):
                path = os.path.join(folder, name)
                if name in SKIP_NAMES or path == os.path.join(TOP, "wallpapers/build.py") or name.endswith(SKIP_SUFFIXES) or path not in allowed:
                    continue
                dest = os.path.normpath(os.path.join(target, os.path.relpath(path, base)))
                if dest in files:
                    sys.exit(f"two sources for {dest}: {files[dest][0]} and {path}")
                files[dest] = (path, mode)
    return files


def main(out):
    os.makedirs(out, exist_ok=True)
    epoch = int(subprocess.run(["git", "-c", "safe.directory=*", "log", "-1", "--format=%ct"], cwd=TOP,
                               capture_output=True, text=True, check=True).stdout)
    files = collect()
    raw = io.BytesIO()
    manifest = []
    done = set()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.PAX_FORMAT) as tar:
        for dest in sorted(files):
            path, mode = files[dest]
            parts = dest.strip("/").split("/")
            for i in range(1, len(parts)):
                folder = "/".join(parts[:i])
                if folder not in done:
                    done.add(folder)
                    info = tarfile.TarInfo(folder)
                    info.type, info.mode, info.mtime = tarfile.DIRTYPE, 0o755, epoch
                    info.uname = info.gname = "root"
                    tar.addfile(info)
            with open(path, "rb") as f:
                data = f.read()
            if len(data) > 100 * 1024 ** 2:
                sys.exit(f"{path} is too large")
            script = data.startswith(b"#!")
            if script and b"\r\n" in data:
                sys.exit(f"{path}: CRLF line endings in a script")
            info = tarfile.TarInfo("/".join(parts))
            info.size, info.mtime = len(data), epoch
            info.mode = 0o440 if dest.startswith("/etc/sudoers.d/") else (0o755 if script else mode)
            info.uname = info.gname = "root"
            tar.addfile(info, io.BytesIO(data))
            manifest.append(f"{dest}\t{info.mode:04o}\t{hashlib.sha256(data).hexdigest()}")
    archive = os.path.join(out, "payload.tar.zst")
    subprocess.run(["zstd", "-q", "-19", "-T0", "-f", "-o", archive], input=raw.getvalue(), check=True)
    with open(archive, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    with open(os.path.join(out, "payload.sha256"), "w", encoding="utf-8") as f:
        f.write(f"{digest}  payload.tar.zst\n")
    with open(os.path.join(out, "payload.manifest"), "w", encoding="utf-8") as f:
        f.write("\n".join(manifest) + "\n")
    print(f"payload: {len(manifest)} files, {os.path.getsize(archive) / 1024 ** 2:.1f} MiB, sha256 {digest}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
