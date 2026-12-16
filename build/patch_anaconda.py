#!/usr/bin/env python3
"""Create the Anaconda updates tree: signature enforcement, assistant and trusted keys.

Usage: patch_anaconda.py <stage2 root> <output tree> <repo root>

Only dnf_manager.py is modified. Each replacement must match exactly once, so a new
Anaconda version makes the build fail instead of silently losing the verification.
"""
import compileall
import glob
import os
import shutil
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
    if not compileall.compile_dir(out, quiet=1, legacy=False):
        sys.exit("syntax error in the updates tree")
    for cache in glob.glob(os.path.join(out, "**/__pycache__"), recursive=True):
        shutil.rmtree(cache)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
