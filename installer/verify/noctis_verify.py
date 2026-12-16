"""Package signature enforcement for the Noctis installer.

Anaconda sets pkg_gpgcheck=False and never verifies RPM signatures, relying on HTTPS
metadata only. This module is called right before the RPM transaction and refuses to
continue unless every downloaded package is signed by one of the keys shipped in
KEY_DIR. The keys are pinned by fingerprint so that a modified key file is refused too.
"""
import glob
import json
import os

import libdnf5

KEY_DIR = "/usr/share/noctis-installer/keys"


class SignatureError(Exception):
    """A package or a key cannot be trusted."""


def load_trusted_keys(signature, key_dir=KEY_DIR):
    with open(os.path.join(key_dir, "trusted-keys.json"), encoding="utf-8") as f:
        allowed = {k["fingerprint"].replace(" ", "").upper() for k in json.load(f)["keys"]}
    keys = []
    for path in sorted(glob.glob(os.path.join(key_dir, "*.asc"))):
        for key in signature.parse_key_file(path):
            fingerprint = key.get_fingerprint().upper()
            if fingerprint not in allowed:
                raise SignatureError(f"key {fingerprint} in {path} is not in trusted-keys.json")
            keys.append(key)
    if not keys:
        raise SignatureError(f"no trusted key found in {key_dir}")
    return keys


def verify_transaction(base, transaction, log=None, key_dir=KEY_DIR):
    """Import the trusted keys in the target rpmdb, then check every inbound package.

    Returns the number of verified packages, raises SignatureError otherwise.
    """
    signature = libdnf5.rpm.RpmSignature(base)
    for key in load_trusted_keys(signature, key_dir):
        if not signature.key_present(key) and not signature.import_key(key):
            raise SignatureError(f"cannot import key {key.get_fingerprint()}")

    verified = 0
    refused = []
    for item in transaction.get_transaction_packages():
        if not libdnf5.transaction.transaction_item_action_is_inbound(item.get_action()):
            continue
        package = item.get_package()
        # CheckResult_SKIPPED means that gpgcheck is off for the repository: refuse it too.
        result = signature.check_package_signature(package)
        if result == libdnf5.rpm.RpmSignature.CheckResult_OK:
            verified += 1
        else:
            reason = libdnf5.rpm.RpmSignature.check_result_to_string(result)
            refused.append(f"{package.get_nevra()} ({package.get_repo_id()}): {reason}")

    if refused:
        raise SignatureError(
            f"{len(refused)} package(s) refused, nothing was installed:\n" + "\n".join(refused[:20])
        )
    if not verified:
        raise SignatureError("the transaction contains no package to verify")
    if log:
        log.info("Noctis: %d package signatures verified", verified)
    return verified
