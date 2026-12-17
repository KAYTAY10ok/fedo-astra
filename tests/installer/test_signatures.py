#!/usr/bin/env python3
"""Integration test of installer/verify/noctis_verify.py with real packages (needs network, root)."""
import json
import os
import shutil
import sys
import tempfile

import libdnf5

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "installer/verify"))
import noctis_verify  # noqa: E402

KEYS = os.path.join(REPO, "installer/keys")


def transaction(root, cache):
    base = libdnf5.base.Base()
    base.load_config()
    config = base.get_config()
    config.installroot = root
    config.cachedir = cache
    config.reposdir = ["/usr/share/dnf5/repos.d"]
    config.install_weak_deps = False
    config.pkg_gpgcheck = True
    base.get_vars().set("releasever", "45")
    base.setup()
    sack = base.get_repo_sack()
    sack.create_repos_from_reposdir()
    for repo in libdnf5.repo.RepoQuery(base):
        (repo.enable if repo.get_id() == "fedora" else repo.disable)()
    sack.load_repos(libdnf5.repo.Repo.Type_AVAILABLE)
    goal = libdnf5.base.Goal(base)
    goal.add_install("fedora-gpg-keys")
    result = goal.resolve()
    result.download()
    return base, result


def case(name, expect_ok, keys, tamper=False):
    root = tempfile.mkdtemp(prefix="noctis-root-", dir="/var/tmp")
    cache = tempfile.mkdtemp(prefix="noctis-cache-", dir="/var/tmp")
    try:
        base, trans = transaction(root, cache)
        if tamper:
            path = next(iter(trans.get_transaction_packages())).get_package().get_package_path()
            with open(path, "r+b") as f:
                f.seek(-2000, os.SEEK_END)
                f.write(b"tampered")
        try:
            count = noctis_verify.verify_transaction(base, trans, key_dir=keys)
            got, detail = True, f"{count} verified"
        except noctis_verify.SignatureError as e:
            got, detail = False, str(e).splitlines()[0]
        print(f"{'PASS' if got == expect_ok else 'FAIL'}  {name}: {detail}")
        return got == expect_ok
    finally:
        shutil.rmtree(root)
        shutil.rmtree(cache)


def key_dir(names, fingerprints=None):
    path = tempfile.mkdtemp(prefix="noctis-keys-")
    for n in names:
        shutil.copy(os.path.join(KEYS, n), path)
    with open(os.path.join(KEYS, "trusted-keys.json")) as f:
        data = json.load(f)
    if fingerprints is not None:
        data["keys"] = [{"fingerprint": x} for x in fingerprints]
    with open(os.path.join(path, "trusted-keys.json"), "w") as f:
        json.dump(data, f)
    return path


import atexit
atexit.register(lambda: [shutil.rmtree(p, ignore_errors=True) for p in __import__("glob").glob(os.path.join(tempfile.gettempdir(), "noctis-keys-*"))])

results = [
    case("trusted key accepts Fedora packages", True, KEYS),
    case("missing Fedora key refuses the transaction", False, key_dir(["copr-sdegler-hyprland.asc"])),
    case("key that is not pinned is refused", False, key_dir(["fedora-45.asc"], ["00" * 20])),
    case("altered package is refused", False, KEYS, tamper=True),
]
sys.exit(0 if all(results) else 1)
