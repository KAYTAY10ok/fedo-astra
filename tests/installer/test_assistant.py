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
from contextlib import contextmanager
from unittest import mock

TOP = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(TOP, "installer/assistant"))
import assistant  # noqa: E402
import detect  # noqa: E402
import ksgen  # noqa: E402

GIB = 1024 ** 3
ESP = "c12a7328-f81f-11d2-ba4b-00a0c93ec93b"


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


def part(name, **kw):
    return device(name, **{"type": "part", "pttype": None, "size": 20 * GIB, **kw})


def region(gib):
    return {"start": 0, "end": gib * GIB - 1, "size": gib * GIB}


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

    def test_system_names_are_refused(self):
        for name in ("video", "audio", "users", "mail", "games", "operator", "wireshark", "systemd-network"):
            with self.assertRaises(ksgen.ChoiceError):
                ksgen.check_username(name)
        ksgen.check_username("alex")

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

    def test_windows_on_another_disk(self):
        kept = [{"systems": [], "loaders": ["Windows"]}]
        c = choices(other_disks=kept)
        self.assertIs(ksgen.public_choices(c)["dual_boot"], True)
        self.assertIn("timezone Europe/Zurich\n", ksgen.render(c, []))
        self.assertIs(ksgen.public_choices(choices())["dual_boot"], False)
        self.assertIn("timezone Europe/Zurich --utc\n", ksgen.render(choices(), []))
        # The erased Windows does not count, the one next to which Noctis is installed does.
        disk = {"name": "sda", "systems": ["Windows"], "loaders": []}
        self.assertIn(" --utc\n", ksgen.render(choices(disk=disk), []))
        self.assertNotIn(" --utc\n", ksgen.render(choices(mode="free", disk=disk), []))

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


class LowMemory(unittest.TestCase):
    def detected(self, text):
        with tempfile.NamedTemporaryFile("w", delete=False) as f:
            f.write(text)
        self.addCleanup(os.unlink, f.name)
        return detect.low_memory(f.name)

    def test_threshold(self):
        self.assertTrue(self.detected("MemTotal:        3900000 kB\n"))
        self.assertFalse(self.detected("MemTotal:        7900000 kB\n"))
        self.assertFalse(self.detected("MemTotal:       32700000 kB\n"))
        self.assertFalse(self.detected("garbage\n"))

    def test_only_the_defaults_change(self):
        for low, graphics in ((True, "performance"), (False, "cinematic")):
            with mock.patch.object(detect, "low_memory", return_value=low):
                a = assistant.Assistant(None)
            self.assertEqual(a.c["graphics"], graphics)
            self.assertEqual(a.c["security"], "daily")
            self.assertTrue(a.c["encrypt"])
            self.assertEqual(bool(a.c["bundles"]), not low)
            self.assertEqual(a.c["edition"], "lite" if low else "standard")

    def test_edition_choice(self):
        for low, picked, expected in ((True, 0, ("standard", "cinematic")), (True, 1, ("lite", "performance")), (False, 1, ("lite", "performance"))):
            with mock.patch.object(detect, "low_memory", return_value=low):
                a = assistant.Assistant(mock.Mock(menu=mock.Mock(return_value=picked)))
            a.edition()
            self.assertEqual((a.c["edition"], a.c["graphics"]), expected)

    def test_lite_packages(self):
        with mock.patch.object(assistant, "MEDIA", str(TOP)):
            texts = {name: assistant.package_lists(choices(edition=name)) for name in ksgen.EDITIONS}
        sections = {name: ksgen.packages_section(lists) for name, lists in texts.items()}
        self.assertIn("tuned-ppd", sections["standard"])
        self.assertNotIn("tuned-ppd", sections["lite"])
        self.assertTrue({"-tuned-ppd", "-tuned", "power-profiles-daemon"} <= set(sections["lite"]))
        self.assertEqual(ksgen.public_choices(choices(edition="lite"))["edition"], "lite")
        with self.assertRaises(ksgen.ChoiceError):
            ksgen.validate(choices(edition="../x"))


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

    def describe(self, disk, regions=(), contents=None):
        """describe_disk() without mounting: contents maps a device name to a prepared directory."""
        @contextmanager
        def mounted(path, fstype):
            yield (contents or {}).get(os.path.basename(path))
        with mock.patch.object(detect, "mounted", mounted), \
                mock.patch.object(detect, "free_regions", return_value=[dict(r) for r in regions]):
            return detect.describe_disk(disk)

    def report(self, disk, uefi=True):
        with mock.patch.object(detect, "is_uefi", return_value=uefi):
            return detect.dual_boot_report(disk)[:2]

    def tree(self, *files):
        root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, root)
        for name, text in files:
            os.makedirs(os.path.dirname(os.path.join(root, name)), exist_ok=True)
            with open(os.path.join(root, name), "w", encoding="utf-8") as f:
                f.write(text)
        return root

    def test_bitlocker_hides_the_hibernation_state(self):
        disk = self.describe(device("sda", children=[part("sda3", fstype="BitLocker")]), [region(10)])
        self.assertEqual(self.report(disk), (["space"], ["bitlocker", "hibernation-unknown"]))

    def test_unreadable_ntfs_is_reported(self):
        disk = self.describe(device("sda", children=[part("sda3", fstype="ntfs")]), [region(60)])
        self.assertEqual(self.report(disk), ([], ["hibernation-unknown"]))

    def test_disk_formatted_without_partitions_is_not_empty(self):
        for fstype, expected in (("ext4", "ext4"), ("crypto_LUKS", "chiffrées"), ("LVM2_member", "LVM"),
                                 ("linux_raid_member", "RAID"), ("isw_raid_member", "RAID"), ("btrfs", "btrfs")):
            for table in (None, "dos"):
                disk = self.describe(device("sdb", pttype=table, fstype=fstype, label="PHOTOS"), [region(60)])
                text = assistant.contents(disk)
                self.assertIn(expected, text)
                self.assertIn("PHOTOS", text)
                self.assertNotIn("vide", text)
                self.assertEqual(disk["free"], [])
                self.assertEqual(self.report(disk)[0], ["no-table"])

    def test_blank_disk(self):
        disk = self.describe(device("sdb", pttype=None))
        self.assertEqual(assistant.contents(disk), "vide")
        self.assertEqual(self.report(disk)[0], ["no-table"])

    def test_encrypted_partition_is_named(self):
        disk = self.describe(device("sda", children=[part("sda2", fstype="crypto_LUKS")]))
        self.assertIn("données chiffrées (LUKS) sur sda2", assistant.contents(disk))

    def test_foreign_boot_loader_is_shown_before_erasing(self):
        esp = self.tree(("EFI/Microsoft/Boot/bootmgfw.efi", ""), ("EFI/Boot/bootx64.efi", ""))
        disk = self.describe(device("sda", children=[part("sda1", fstype="vfat", parttype=ESP)]), contents={"sda1": esp})
        self.assertIn("démarrage de Windows", assistant.contents(disk))
        app = assistant.Assistant(mock.Mock())
        app.c.update(mode="erase", disk=disk)
        with mock.patch.object(detect, "is_uefi", return_value=True):
            self.assertNotEqual(app.dual_boot(), "skip")
        self.assertIn("Windows", app.ui.message.call_args[0][1])
        disk["systems"] = ["Windows"]
        self.assertNotIn("démarrage de", assistant.contents(disk))

    def test_fedora_started_from_the_disk_but_installed_elsewhere(self):
        esp = self.tree(("EFI/Microsoft/Boot/bootmgfw.efi", ""), ("EFI/fedora/shimx64.efi", ""))
        disk = self.describe(device("sda", children=[part("sda1", fstype="vfat", parttype=ESP)]), contents={"sda1": esp})
        self.assertEqual(assistant.lost_loaders(choices(mode="free", disk=disk)), ["Fedora"])
        self.assertEqual(assistant.lost_loaders(choices(mode="erase", disk=disk)), ["Fedora", "Windows"])
        app = assistant.Assistant(mock.Mock())
        app.c.update(mode="free", disk=disk)
        with mock.patch.object(detect, "is_uefi", return_value=False):
            self.assertIn("Fedora", app.loader_notes()[0])
        disk["systems"] = ["Fedora Linux 44"]
        self.assertEqual(assistant.lost_loaders(choices(mode="free", disk=disk)), [])

    def fedora(self, **root):
        esp = self.tree(("EFI/fedora/shimx64.efi", ""))
        linux = self.tree(("etc/os-release", 'PRETTY_NAME="Fedora Linux 44 (KDE)"\n'))
        return self.describe(device("sda", children=[part("sda1", fstype="vfat", parttype=ESP), part("sda3", **root)]),
                             [region(60)], {"sda1": esp, "sda3": linux})

    def test_existing_fedora(self):
        with mock.patch.object(detect, "MIN_ESP_FREE", 0):
            self.assertEqual(self.report(self.fedora(fstype="ext4")), ([], ["fedora-loader"]))
            self.assertEqual(self.report(self.fedora(fstype="crypto_LUKS")), (["fedora-encrypted"], []))
            self.assertEqual(self.report(self.fedora(fstype="crypto_LUKS"), uefi=False)[0], [])

    def test_nearly_full_efi_partition(self):
        esp = self.tree(("EFI/Microsoft/Boot/bootmgfw.efi", ""))
        for free, expected in ((8, ["esp-full"]), (50, [])):
            with mock.patch.object(os, "statvfs", return_value=mock.Mock(f_bavail=free * 256, f_frsize=4096), create=True):
                disk = self.describe(device("sda", children=[part("sda1", fstype="vfat", parttype=ESP)]), [region(60)],
                                     {"sda1": esp})
            self.assertEqual(self.report(disk)[0], expected)

    def test_interrupted_installation_is_recognised(self):
        uuids = ["11111111-2222-3333-4444-55555555555" + str(i) for i in range(3)]
        boot = self.tree((".noctis-incomplete", "\n".join(uuids[1:]) + "\n"))
        disk = self.describe(device("sda", children=[
            part("sda1", fstype="BitLocker", partuuid=uuids[0]), part("sda2", fstype="ext4", partuuid=uuids[1]),
            part("sda3", fstype="crypto_LUKS", partuuid=uuids[2])]), [region(1)], {"sda2": boot})
        self.assertEqual(disk["leftovers"], ["sda2", "sda3"])
        self.assertEqual(self.report(disk)[0], ["leftovers"])
        self.assertNotIn("sda1", assistant.partition_list(disk))

    def mbr(self, *types):
        start = [2048 + i * 2 ** 20 for i in range(len(types))]
        return device("sda", pttype="dos", size=100 * GIB, children=[
            part(f"sda{i + 1}", partn=i + 1, parttype=t, start=s) for i, (t, s) in enumerate(zip(types, start))])

    def test_full_mbr(self):
        outside = {"start": 50 * GIB, "end": 100 * GIB - 1, "size": 50 * GIB}
        for types, expected in ((["0x7"] * 4, ["mbr-full"]), (["0x7"] * 3, []), (["0x7", "0x5", "0x7"], ["mbr-full"]),
                                (["0x7", "0x7", "0x7", "0xf"], []), (["0x7", "0x5"], [])):
            disk = self.describe(self.mbr(*types), [outside])
            self.assertEqual(self.report(disk, uefi=False)[0], expected, types)

    def test_every_blocker_has_a_message(self):
        with open(detect.__file__, encoding="utf-8") as f:
            names = re.findall(r'blockers\.append\("([a-z-]+)"\)', f.read())
        self.assertTrue(set(names) | {"no-table", "leftovers", "space"} <= set(assistant.BLOCKERS))


class Assistant(unittest.TestCase):
    def test_password_hash(self):
        try:
            value = assistant.hash_password("pässword with spaces")
        except OSError:
            self.skipTest("libcrypt.so.2 is not available")
        self.assertRegex(value, r"^\$y\$")

    def test_changed_disk_is_refused(self):
        disk = {"name": "sda", "size": 1, "serial": "A", "model": "M", "partitions": [], "table": None, "whole": None}
        with mock.patch.object(detect, "disks", return_value=[dict(disk, serial="B")]):
            with self.assertRaises(ksgen.ChoiceError):
                assistant.recheck_disk(choices(disk=disk))
        changed = dict(disk, whole={"fstype": "ext4", "label": None})
        with mock.patch.object(detect, "disks", return_value=[changed]):
            with self.assertRaises(ksgen.ChoiceError):
                assistant.recheck_disk(choices(disk=disk))
        with mock.patch.object(detect, "disks", return_value=[dict(disk)]):
            assistant.recheck_disk(choices(disk=disk))


if __name__ == "__main__":
    unittest.main()
