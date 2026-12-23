#!/usr/bin/env python3
"""Write the %files list of the package from the payload manifest, and move what RPM cannot own.

Usage: filelist.py <build root> <payload.manifest> <output list>

Rules:
* a file of /etc that people edit is %config(noreplace): their version stays, the new one arrives as .rpmnew;
* code that happens to live in /etc is replaced like the rest of the system, otherwise fixes would never arrive;
* two files belong to Fedora packages (fwupd, pam). They are shipped aside and noctis-after-update puts them in place.
"""
import os
import sys

OVERRIDES = "/usr/share/noctis/overrides"
FOREIGN = ("/etc/fwupd/fwupd.conf", "/etc/security/faillock.conf")
CODE = ("/etc/skel/", "/etc/profile.d/", "/etc/grub.d/", "/etc/xdg/plasma-workspace/env/")


def entry(path):
    if path.startswith("/etc/") and not path.startswith(CODE):
        return f'%config(noreplace) "{path}"'
    if path.startswith("/usr/share/licenses/"):
        return f'%license "{path}"'
    if path.startswith("/usr/share/doc/"):
        return f'%doc "{path}"'
    return f'"{path}"'


def own_directories(paths):
    """Directories that exist only because of Noctis: the first one that carries its name, and those below."""
    found = set()
    for path in paths:
        parts = path.strip("/").split("/")[:-1]
        for index, part in enumerate(parts):
            if "noctis" in part.lower():
                found.update("/" + "/".join(parts[:end]) for end in range(index + 1, len(parts) + 1))
                break
    return found


def listing(paths):
    return [f'%dir "{path}"' for path in sorted(own_directories(paths))] + [entry(path) for path in sorted(paths)]


def main(root, manifest, out):
    with open(manifest, encoding="utf-8") as f:
        paths = [line.split("\t")[0] for line in f if line.strip()]
    if any('"' in path or "%" in path or "\n" in path for path in paths):
        sys.exit("a file name cannot be written in a spec file")
    for path in FOREIGN:
        if path in paths:
            target = OVERRIDES + path
            os.makedirs(os.path.dirname(root + target), exist_ok=True)
            os.replace(root + path, root + target)
            paths[paths.index(path)] = target
    # Added by the spec file, outside the payload.
    paths += [path for path in ("/usr/share/noctis/payload.manifest", "/etc/yum.repos.d/noctis.repo") if os.path.exists(root + path)]
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(listing(paths)) + "\n")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
