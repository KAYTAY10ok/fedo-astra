#!/usr/bin/env python3
"""Create the Anaconda updates tree: signature enforcement, assistant, trusted keys and artwork.

Usage: patch_anaconda.py <stage2 root> <output tree> <repo root>

In the installer's code, only dnf_manager.py is modified. Each replacement must match exactly once, so a new
Anaconda version makes the build fail instead of silently losing the verification.
"""
import compileall
import glob
import os
import shutil
import subprocess
import sys

REPLACEMENTS = [
    ("        config.pkg_gpgcheck = False\n",
     "        config.pkg_gpgcheck = True\n"),
    ("            transaction.set_callbacks(callbacks)\n"
     "            result = transaction.run()\n",
     "            transaction.set_callbacks(callbacks)\n"
     "            import noctis_verify\n"
     "            noctis_verify.verify_transaction(base, transaction, log)\n"
     "            result = transaction.run()\n"),
]


def artwork(out, repo):
    """Replace the distribution artwork (a remix must not carry the Fedora logo) and use dark widgets."""
    pixmaps = os.path.join(out, "usr/share/anaconda/pixmaps")
    os.makedirs(pixmaps)
    os.makedirs(os.path.join(out, "etc/gtk-3.0"))
    shutil.copy(os.path.join(repo, "installer/anaconda/noctis.css"), os.path.join(pixmaps, "fedora.css"))
    shutil.copy(os.path.join(repo, "installer/anaconda/settings.ini"), os.path.join(out, "etc/gtk-3.0"))
    logo = os.path.join(repo, "branding/logo/noctis-lockup-light.svg")
    subprocess.run(["rsvg-convert", "-w", "150", "-h", "150", "--keep-aspect-ratio", logo,
                    "-o", os.path.join(pixmaps, "sidebar-logo.png")], check=True)
    subprocess.run(["magick", "-size", "406x767", "gradient:#050506-#17171a", "-strip",
                    os.path.join(pixmaps, "sidebar-bg.png")], check=True)
    subprocess.run(["magick", "-size", "8x132", "xc:#050506", "-strip", os.path.join(pixmaps, "topbar-bg.png")],
                   check=True)


def main(stage2, out, repo):
    candidates = glob.glob(os.path.join(
        stage2, "usr/lib64/python3*/site-packages/pyanaconda/modules/payloads/payload/dnf/dnf_manager.py"))
    if len(candidates) != 1:
        sys.exit(f"dnf_manager.py: expected one file, found {candidates}")
    source = candidates[0]
    with open(source, encoding="utf-8") as f:
        text = f.read()
    for old, new in REPLACEMENTS:
        if text.count(old) != 1:
            sys.exit(f"Anaconda changed, cannot patch: {old.strip().splitlines()[0]!r}")
        text = text.replace(old, new)

    target = os.path.join(out, os.path.relpath(source, stage2))
    os.makedirs(os.path.dirname(target), exist_ok=True)
    with open(target, "w", encoding="utf-8") as f:
        f.write(text)
    site = os.path.join(out, os.path.relpath(source, stage2).split("pyanaconda")[0])
    shutil.copy(os.path.join(repo, "installer/verify/noctis_verify.py"), site)

    share = os.path.join(out, "usr/share/noctis-installer")
    os.makedirs(share, exist_ok=True)
    shutil.copytree(os.path.join(repo, "installer/keys"), os.path.join(share, "keys"))
    shutil.copytree(os.path.join(repo, "installer/assistant"), os.path.join(share, "assistant"),
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    artwork(out, repo)
    if not compileall.compile_dir(out, quiet=1, legacy=False):
        sys.exit("syntax error in the updates tree")
    for cache in glob.glob(os.path.join(out, "**/__pycache__"), recursive=True):
        shutil.rmtree(cache)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
