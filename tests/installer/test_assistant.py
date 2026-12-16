"""Unit tests of the install assistant (no disk is touched).

Run: python3 -m unittest discover -s tests/installer -p 'test_assistant.py'
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

TOP = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(TOP, "installer/assistant"))
import assistant  # noqa: E402
import detect  # noqa: E402
import ksgen  # noqa: E402

GIB = 1024 ** 3


def choices(**changes):
    base = {
        "mode": "erase", "lang": "fr_CH.UTF-8", "keyboard": "ch-fr", "source": "offline", "timezone": "Europe/Zurich",
        "hostname": "noctis", "bundles": [], "graphics": "cinematic", "security": "daily", "boot_mode": "cinematic",
        "encrypt": True, "passphrase": "correct horse battery", "disk": {"name": "sda"},
        "user": {"name": "alex", "gecos": "Alex L'Hôte", "password_hash": "$y$j9T$abc$def"},
    }
    base.update(changes)
    return base


def device(name, **kw):
    d = {"name": name, "path": "/dev/" + name, "type": "disk", "size": 500 * GIB, "mountpoints": [None],
         "fstype": None, "label": None, "ro": False, "rm": False, "tran": "sata", "pttype": "gpt"}
    d.update(kw)
    return d


class Storage(unittest.TestCase):
    def test_erase_is_limited_to_the_confirmed_disk(self):
        lines = ksgen.storage_commands(choices())
        self.assertEqual(lines[0], "ignoredisk --only-use=sda")
        self.assertIn("clearpart --all --initlabel --disklabel=gpt --drives=sda", lines)

    def test_free_space_mode_never_removes_anything(self):
        text = "\n".join(ksgen.storage_commands(choices(mode="free")))
        self.assertIn("clearpart --none", text)
        for word in ("--all", "zerombr", "--initlabel", "--linux", "reqpart", "resize"):
            self.assertNotIn(word, text)

    def test_expert_mode_has_no_storage_command(self):
        text = ksgen.render(choices(mode="expert"), ["@core\n"])
        for word in ("clearpart", "autopart", "zerombr", "ignoredisk", "user --name"):
            self.assertNotIn(word, text)

    def test_confirmation_names_the_disk(self):
        self.assertEqual(ksgen.confirmation_phrase(choices()), "EFFACER sda")
        self.assertEqual(ksgen.confirmation_phrase(choices(mode="free")), "INSTALLER sda")


class Validation(unittest.TestCase):
    def refuse(self, **changes):
        with self.assertRaises(ksgen.ChoiceError):
            ksgen.validate(choices(**changes))

    def test_injection_is_refused(self):
        self.refuse(disk={"name": "sda --drives=sdb"})
        self.refuse(timezone="Europe/Zurich\nclearpart --all")
        self.refuse(hostname="a b")
        self.refuse(user={"name": "root", "gecos": "", "password_hash": "$y$a"})
        self.refuse(user={"name": "alex", "gecos": "a\nzerombr", "password_hash": "$y$a"})

    def test_plain_password_is_refused(self):
        self.refuse(user={"name": "alex", "gecos": "", "password_hash": "secret"})

    def test_weak_or_accented_passphrase(self):
        self.refuse(passphrase="short")
        self.refuse(passphrase="une phrase accentuée")


class Kickstart(unittest.TestCase):
    def lists(self, names):
        texts = []
        for n in names:
            with open(os.path.join(TOP, "packages", n + ".list"), encoding="utf-8") as f:
                texts.append(f.read())
        return texts

    def test_rendered_kickstart_is_valid(self):
        if not shutil.which("ksvalidator"):
            self.skipTest("ksvalidator is not installed")
        for mode in ("erase", "free", "expert"):
            for source in ("online", "offline"):
                c = choices(mode=mode, source=source, bundles=list(ksgen.BUNDLES), passphrase="it's \"quoted\" $x #y")
                text = ksgen.render(c, self.lists(["base", "desktop"] + c["bundles"]))
                with tempfile.NamedTemporaryFile("w", suffix=".ks", encoding="utf-8") as f:
                    f.write(text)
                    f.flush()
                    p = subprocess.run(["ksvalidator", "-v", "F45", f.name], capture_output=True, text=True)
                self.assertEqual(p.returncode, 0, f"{mode}/{source}: {p.stdout}{p.stderr}")

    def test_passphrase_survives_kickstart_quoting(self):
        import shlex
        secret = "it's \"quoted\" $x #y \\z"
        line = next(x for x in ksgen.storage_commands(choices(passphrase=secret)) if x.startswith("autopart"))
        self.assertIn("--passphrase=" + secret, shlex.split(line, comments=True))

    def test_public_choices_hold_no_secret(self):
        text = repr(ksgen.public_choices(choices()))
        self.assertNotIn("correct horse", text)
        self.assertNotIn("$y$", text)

    def test_copr_filter_matches_the_installed_repository(self):
        with open(os.path.join(TOP, "installer/repos/noctis-hyprland.repo"), encoding="utf-8") as f:
            allowed = re.search(r"^includepkgs=(.*)$", f.read(), re.M).group(1).split(",")
        self.assertEqual(set(allowed), set(ksgen.COPR_PACKAGES))

    def test_every_copr_package_passes_the_filter(self):
        import fnmatch
        for line in "\n".join(self.lists(["base", "desktop"])).splitlines():
            if "# copr" in line and not line.startswith("#"):
                name = line.split()[0]
                self.assertTrue(any(fnmatch.fnmatch(name, p) for p in ksgen.COPR_PACKAGES), name)


class Detection(unittest.TestCase):
    def test_install_media_is_never_listed(self):
        tree = [
            device("sda", children=[device("sda1", type="part", mountpoints=["/run/install/repo"])]),
            device("sdb", fstype="iso9660", label="NOCTIS-45"),
            device("sdc", children=[device("sdc1", type="part", label="NOCTIS_REPO", fstype="ext4")]),
            device("zram0"), device("sr0", type="rom"), device("sdd", ro=True),
            device("sde", children=[device("sde1", type="part", mountpoints=["/mnt/data"])]),
            device("nvme0n1"),
        ]
        with mock.patch.object(detect, "lsblk", return_value=tree), \
                mock.patch.object(detect, "free_regions", return_value=[]):
            self.assertEqual([d["name"] for d in detect.disks()], ["nvme0n1"])

    def test_free_regions(self):
        text = ("BYT;\n/dev/sda:214748364800B:scsi:512:512:gpt:QEMU:;\n"
                "1:17408B:1048575B:1031168B:free;\n"
                "1:1048576B:105906175B:104857600B:fat32:EFI system partition:boot, esp;\n"
                "1:105906176B:214748347391B:214642441216B:free;\n")
        regions = detect.parse_free_regions(text)
        self.assertEqual([r["size"] for r in regions], [214642441216])

    def test_hibernation_header(self):
        for header, expected in ((b"HIBR", True), (b"hibr", True), (b"wake", False), (b"\0\0\0\0", False)):
            with tempfile.TemporaryDirectory() as d:
                with open(os.path.join(d, "HiberFil.sys"), "wb") as f:
                    f.write(header + b"\0" * 64)
                self.assertIs(detect.hibernation_state(d), expected)

    def test_dual_boot_report(self):
        part = {"path": "/dev/sda3", "role": None, "os": "Windows (BitLocker)", "bitlocker": True, "hibernated": False}
        disk = {"partitions": [part], "free": [{"size": 10 * GIB}], "table": "gpt", "systems": ["Windows (BitLocker)"]}
        with mock.patch.object(detect, "is_uefi", return_value=True):
            blockers, warnings, _ = detect.dual_boot_report(disk)
        self.assertEqual((blockers, warnings), (["space"], ["bitlocker"]))


class Assistant(unittest.TestCase):
    def test_password_hash(self):
        try:
            value = assistant.hash_password("pässword with spaces")
        except OSError:
            self.skipTest("libcrypt.so.2 is not available")
        self.assertRegex(value, r"^\$y\$")

    def test_changed_disk_is_refused(self):
        disk = {"name": "sda", "size": 1, "serial": "A", "model": "M", "partitions": []}
        with mock.patch.object(detect, "disks", return_value=[dict(disk, serial="B")]):
            with self.assertRaises(ksgen.ChoiceError):
                assistant.recheck_disk(choices(disk=disk))


if __name__ == "__main__":
    unittest.main()
