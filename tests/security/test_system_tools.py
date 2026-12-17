"""noctis-helper-system with the real GRUB, dracut, Plymouth, Snapper and Btrfs tools.

    sudo python3 -B -m unittest -v tests/security/test_system_tools.py

The helper runs in a chroot that looks like an installed Noctis: "/" is the subvolume "root" of a
small Btrfs image, /boot an ext4 image, /usr the programs of this machine below a temporary layer.
Everything is mounted in a private mount namespace: the machine itself is not modified.
"""

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[2]
TOOLS = ("mkfs.btrfs", "mkfs.ext4", "btrfs", "losetup", "snapper", "grub2-mkconfig", "dracut", "plymouth-set-default-theme", "chroot")
SOURCES = ("helper", "profiles/security", "boot/grub/noctis", "boot/plymouth", "login/sddm/noctis", "branding", "boot/rootfs")
LOGO = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect x="8" y="8" width="48" height="48" fill="#ff0000"/></svg>'
WINDOWS = """#!/usr/bin/bash
[[ "$GRUB_DISABLE_OS_PROBER" == false && -e /etc/lab-windows ]] || exit 0
cat << 'EOF'
menuentry 'Windows Boot Manager (on /dev/sdz1)' --class windows --class os $menuentry_id_option 'osprober-efi-AAAA-BBBB' {
  chainloader /EFI/Microsoft/Boot/bootmgfw.efi
}
EOF
"""


def kernels():
    return sorted(item.parent.name for item in Path("/usr/lib/modules").glob("*/vmlinuz"))


def usable():
    return os.geteuid() == 0 and all(shutil.which(name) for name in TOOLS) and kernels() and Path("/dev/loop-control").exists()


def sh(*argv, check=True, stdin=None):
    result = subprocess.run([str(item) for item in argv], input=stdin, capture_output=True, text=True, check=False)
    if check and result.returncode:
        raise RuntimeError(f"{' '.join(map(str, argv))}: {result.stderr.strip()[-600:]}")
    return result.stdout.strip()


class Machine:
    """The throwaway system. start() and stop() stand for a boot and a shutdown."""

    def __init__(self):
        self.kernel = kernels()[-1]
        self.work = Path(tempfile.mkdtemp(prefix="noctis-lab-", dir="/var/tmp"))
        self.root = self.work / "system"
        self.devices = []

    def __enter__(self):
        os.unshare(os.CLONE_NEWNS)
        sh("mount", "--make-rprivate", "/")
        try:
            for name, size, command in (("disk", "2G", ["mkfs.btrfs", "-q"]), ("boot", "500M", ["mkfs.ext4", "-q"])):
                image = self.work / f"{name}.img"
                sh("truncate", "-s", size, image)
                sh(*command, image)
                self.devices.append(sh("losetup", "--find", "--show", image))
            for name in ("system", "top", "layer"):
                (self.work / name).mkdir()
            sh("mount", "-t", "tmpfs", "-o", "mode=755", "tmpfs", self.work / "layer")
            (self.work / "layer/upper").mkdir()
            (self.work / "layer/work").mkdir()
            self.install()
        except BaseException:
            self.__exit__()
            raise
        return self

    def __exit__(self, *_exc):
        self.stop(check=False)
        sh("umount", "--lazy", self.work / "layer", check=False)
        for device in self.devices:
            sh("losetup", "--detach", device, check=False)
        if not sh("findmnt", "--noheadings", "--raw", "--output", "TARGET", check=False).count(str(self.work)):
            shutil.rmtree(self.work)

    def file(self, name, content, mode=0o644):
        target = self.root / name.lstrip("/")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, "utf-8")
        target.chmod(mode)

    def read(self, name):
        return (self.root / name.lstrip("/")).read_text("utf-8", "replace")

    def install(self):
        top = self.work / "top"
        sh("mount", self.devices[0], top)
        for name in ("root", "home"):
            sh("btrfs", "subvolume", "create", top / name)
        system = top / "root"
        for name in ("usr", "var/lib/noctis", "var/tmp", "run", "proc", "sys", "dev", "tmp", "boot", "home", "root", f"usr/lib/modules/{self.kernel}"):
            (system / name).mkdir(parents=True, exist_ok=True)
        sh("btrfs", "subvolume", "create", system / "var/lib/machines")
        # The only part of /usr that the snapshots of this laboratory need.
        (system / f"usr/lib/modules/{self.kernel}/modules.dep").touch()
        for name in ("bin", "sbin", "lib", "lib64"):
            (system / name).symlink_to(f"usr/{name}")
        sh("cp", "-a", "/etc", system / "etc")
        shutil.rmtree(system / "etc/noctis", ignore_errors=True)
        for item in (system / "etc/snapper/configs").glob("*"):
            item.unlink()
        (system / "etc/sysconfig/snapper").write_text('SNAPPER_CONFIGS=""\n')
        (system / "etc/fstab").write_text(f"{self.devices[0]} / btrfs subvol=root 0 0\n")
        sh("umount", top)

        self.start()
        sh("chmod", "a-x", self.root / "etc/grub.d/30_os-prober")  # it would search the disks of this machine
        self.payload()
        self.file("/etc/grub.d/30_lab-windows", WINDOWS, 0o755)
        self.file("/etc/default/grub", 'GRUB_TIMEOUT=5\nGRUB_DEFAULT=saved\nGRUB_DISABLE_SUBMENU=true\nGRUB_TERMINAL_OUTPUT="gfxterm"\n'
                  'GRUB_CMDLINE_LINUX="rhgb quiet"\nGRUB_ENABLE_BLSCFG=true\nGRUB_DISABLE_OS_PROBER=true\n')
        self.file("/etc/plymouth/plymouthd.conf", "[Daemon]\nTheme=noctis-cinematic\n")
        shutil.copy2(f"/usr/lib/modules/{self.kernel}/vmlinuz", self.root / f"boot/vmlinuz-{self.kernel}")
        (self.root / "boot/grub2").mkdir(exist_ok=True)
        sh("grub2-editenv", self.root / "boot/grub2/grubenv", "create")
        self.file(f"/boot/initramfs-{self.kernel}.img", "placeholder", 0o600)
        self.entry(self.kernel)
        self.chroot("grub2-mkconfig", "-o", "/boot/grub2/grub.cfg")
        for name, path in (("root", "/"), ("home", "/home")):
            self.chroot("snapper", "--no-dbus", "-c", name, "create-config", path)

    def entry(self, kernel):
        self.file(f"/boot/loader/entries/0123-{kernel}.conf",
                  f"title Fedora Linux ({kernel}) 45\nversion {kernel}\nlinux /vmlinuz-{kernel}\ninitrd /initramfs-{kernel}.img\n"
                  f"options root={self.devices[0]} ro rootflags=subvol=root rhgb quiet\ngrub_users $grub_users\ngrub_arg --unrestricted\ngrub_class fedora\n")

    def payload(self):
        for line in (REPOSITORY / "build/layout.map").read_text("utf-8").splitlines():
            source, _, rest = line.partition(" | ")
            if source not in SOURCES:
                continue
            for item in (REPOSITORY / source).rglob("*"):
                if item.is_file() and item.suffix != ".pyc":
                    target = self.root / rest.split(" | ")[0].strip("/ ") / item.relative_to(REPOSITORY / source)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(item, target)
                    with open(item, "rb") as handle:
                        target.chmod(0o755 if handle.read(2) == b"#!" else 0o644)

    def start(self):
        root = self.root
        sh("mount", "-o", "subvol=root", self.devices[0], root)
        sh("mount", "-o", "subvol=home", self.devices[0], root / "home")
        sh("mount", self.devices[1], root / "boot")
        sh("mount", "-t", "overlay", "-o", f"lowerdir=/usr,upperdir={self.work}/layer/upper,workdir={self.work}/layer/work", "overlay", root / "usr")
        sh("mount", "-t", "proc", "proc", root / "proc")
        sh("mount", "--rbind", "/dev", root / "dev")
        sh("mount", "--bind", "/sys", root / "sys")
        for name in ("run", "tmp"):
            sh("mount", "-t", "tmpfs", "tmpfs", root / name)
        cmdline = self.work / "cmdline"
        cmdline.write_text(f"BOOT_IMAGE=(hd0,gpt2)/vmlinuz-{self.kernel} root={self.devices[0]} ro rootflags=subvol=root rhgb quiet\n")
        sh("mount", "--bind", cmdline, root / "proc/cmdline")

    def stop(self, check=True):
        mounted = [line for line in sh("findmnt", "--noheadings", "--raw", "--output", "TARGET").splitlines() if line.startswith(str(self.root))]
        for target in reversed(mounted):
            sh("umount", target, check=False)
        left = [line for line in sh("findmnt", "--noheadings", "--raw", "--output", "TARGET").splitlines() if line.startswith(str(self.root))]
        if left and not check:
            sh("umount", "--lazy", "--recursive", self.root, check=False)
        elif left:
            raise RuntimeError(f"still mounted: {left}")

    def chroot(self, *argv, check=True):
        return sh("chroot", self.root, *argv, check=check)

    def helper(self, *arguments):
        result = subprocess.run(["chroot", self.root, "/usr/libexec/noctis/noctis-helper-system", *arguments], capture_output=True, text=True, check=False)
        lines = result.stdout.splitlines()
        if len(lines) != 1:
            raise RuntimeError(f"one JSON line expected: {result.stdout!r} {result.stderr[-600:]!r}")
        answer = json.loads(lines[0])
        if (result.returncode == 0) != answer["ok"]:
            raise RuntimeError(f"exit code {result.returncode} for {answer}")
        return answer


@unittest.skipUnless(usable(), "needs root, loop devices, a Fedora kernel and the boot and snapshot tools")
class RealTools(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.machine = cls.enterClassContext(Machine())

    def helper(self, *arguments, ok=True):
        answer = self.machine.helper(*arguments)
        self.assertEqual(answer["ok"], ok, answer)
        return answer

    def initramfs(self):
        return self.machine.chroot("lsinitrd", f"/boot/initramfs-{self.machine.kernel}.img")

    def leftovers(self):
        return [item.name for item in (self.machine.root / "boot").rglob("*") if item.name.endswith(".noctis-new")]

    def test_1_boot_mode(self):
        machine = self.machine
        answer = self.helper("boot-mode", "performance")
        self.assertEqual((answer["kernels"], answer["menu"]["timeout"], answer["reboot_required"]), ([machine.kernel], 2, True))
        self.assertIn("Theme=noctis-minimal", machine.read("/etc/plymouth/plymouthd.conf"))
        listing = self.initramfs()
        self.assertIn("plymouth/themes/noctis-minimal/noctis-minimal.plymouth", listing)
        menu = machine.read("/boot/grub2/grub.cfg")
        self.assertIn("set timeout=2", menu)
        self.assertIn("blscfg", menu)
        self.assertTrue(machine.read("/boot/grub2/grub.cfg.noctis-previous"))
        self.assertEqual(self.helper("boot-mode", "performance")["kernels"], [], "nothing to rebuild the second time")
        self.helper("boot-mode", "cinematic")
        self.assertIn("plymouth/themes/noctis-cinematic/noctis-cinematic.plymouth", self.initramfs())
        self.assertEqual(self.leftovers(), [])

    def test_2_boot_menu(self):
        machine = self.machine
        self.assertEqual(self.helper("boot-menu", "--timeout", "9", "--default", "saved")["menu"], {"timeout": 9, "default": "saved"})
        self.assertIn("save_default=true", machine.chroot("grub2-editenv", "-", "list"))
        before = machine.read("/etc/default/grub"), machine.read("/boot/grub2/grub.cfg")
        self.assertIn("Windows", self.helper("boot-menu", "--default", "windows", ok=False)["error"])
        self.assertEqual((machine.read("/etc/default/grub"), machine.read("/boot/grub2/grub.cfg")), before)
        machine.file("/etc/lab-windows", "")
        self.assertEqual(self.helper("boot-menu", "--default", "windows")["menu"], {"timeout": 9, "default": "windows"})
        self.assertIn('default="osprober-efi-AAAA-BBBB"', machine.read("/boot/grub2/grub.cfg"))
        self.helper("boot-menu", "--default", "fedora")
        self.assertIn('default="0"', machine.read("/boot/grub2/grub.cfg"))
        self.assertIn('GRUB_CMDLINE_LINUX="rhgb quiet"', machine.read("/etc/default/grub"))

    def test_3_boot_menu_failures(self):
        machine = self.machine
        before = machine.read("/etc/default/grub"), machine.read("/boot/grub2/grub.cfg")
        for script in ("#!/usr/bin/bash\nexit 1\n", "#!/usr/bin/bash\necho 'if true; then menuentry {'\n"):
            machine.file("/etc/grub.d/99_broken", script, 0o755)
            with self.subTest(script):
                self.helper("boot-menu", "--timeout", "30", ok=False)
                self.assertEqual((machine.read("/etc/default/grub"), machine.read("/boot/grub2/grub.cfg")), before)
                self.assertEqual(self.leftovers(), [])
        (machine.root / "etc/grub.d/99_broken").unlink()

    def test_4_branding(self):
        machine = self.machine
        machine.file("/tmp/logo.svg", LOGO)
        answer = self.helper("brand-apply", "--name", "Café Noir", "--logo", "/tmp/logo.svg")
        self.assertEqual((answer["name"], answer["logo"]), ("Café Noir", "/etc/noctis/branding/logo.svg"))
        self.assertLessEqual({"grub", "plymouth"}, set(answer["updated"]))
        self.assertIn('NAME="Café Noir"', machine.read("/etc/noctis/branding.conf"))
        self.assertIn('text = "Café Noir"', machine.read("/boot/grub2/themes/noctis/theme.txt"))
        self.assertIn("BrandName=Café Noir", machine.read("/usr/share/plymouth/themes/noctis-cinematic/noctis-cinematic.plymouth"))
        self.assertIn("Café Noir Ultra Performance", machine.read("/boot/grub2/noctis-performance.cfg"))
        shown = machine.chroot("lsinitrd", "-f", "usr/share/plymouth/themes/noctis-cinematic/noctis-cinematic.plymouth", f"/boot/initramfs-{machine.kernel}.img")
        self.assertIn("BrandName=Café Noir", shown, "the animation of the next start shows the new name")
        mark = machine.root / "boot/grub2/themes/noctis/mark.png"
        self.assertNotEqual(mark.read_bytes(), (REPOSITORY / "boot/grub/noctis/mark.png").read_bytes())
        self.helper("brand-apply", "--name", "Noctis", "--logo", "default")
        self.assertEqual(mark.read_bytes(), (REPOSITORY / "boot/grub/noctis/mark.png").read_bytes())
        self.assertIn('text = "Noctis"', machine.read("/boot/grub2/themes/noctis/theme.txt"))

    def test_5_snapshots(self):
        machine = self.machine
        machine.file("/etc/marker", "before")
        machine.file("/var/lib/machines/guest", "kept")
        machine.file("/home/document", "mine")
        (machine.root / "system-update").symlink_to("/usr/lib/sysimage/libdnf5/offline")
        created = self.helper("snapshot-create", "Avant l'essai")["snapshots"]
        self.assertEqual([item["config"] for item in created], ["root", "home"])
        number = created[0]["number"]
        listed = {(item["config"], item["number"]): item for item in self.helper("snapshot-list")["snapshots"]}
        self.assertEqual(listed["root", number]["description"], "Avant l'essai")
        machine.file("/etc/marker", "after")
        machine.file("/etc/added", "x")
        machine.file("/home/document", "mine, edited")
        # A kernel installed after the snapshot: its modules are not in there.
        # Protection raised since then, and an update that was waiting when the snapshot was taken.
        self.assertIn("PROFILE", machine.file("/etc/noctis/security.conf", "PROFILE=lockdown\nKILLSWITCH=on\n") or machine.read("/etc/noctis/security.conf"))
        machine.file("/var/lib/noctis/nft/egress.nft", "egress", 0o600)
        machine.file("/var/lib/noctis/nft/killswitch.nft", "killswitch", 0o600)
        machine.file("/var/lib/noctis/security-applied.json", '{"profile": "lockdown"}')
        (machine.root / "system-update").unlink()
        newer = "9.9.9-1.fc45.x86_64"
        machine.file(f"/boot/vmlinuz-{newer}", "x")
        machine.entry(newer)
        machine.chroot("/usr/libexec/noctis/noctis-boot-entry", "update")
        self.assertIn(newer, machine.read("/boot/grub2/noctis-performance.cfg"))

        self.helper("snapshot-restore", "999", ok=False)
        answer = self.helper("snapshot-restore", str(number))
        self.assertTrue(answer["reboot_required"])
        self.assertTrue(any(newer in text for text in answer["warnings"]), answer["warnings"])
        self.assertIn(f"vmlinuz-{machine.kernel} ", machine.read("/boot/grub2/noctis-performance.cfg"), "Ultra Performance follows")
        for text in ("mise à jour était programmée", "niveau de sécurité actuel", "coupe-circuit VPN"):
            self.assertTrue(any(text in warning for warning in answer["warnings"]), answer["warnings"])
        self.assertEqual(machine.read("/etc/marker"), "after", "the running system is not modified")
        for arguments in (["snapshot-restore", str(number)], ["snapshot-create", "x"], ["update-apply"], ["boot-menu", "--timeout", "3"]):
            self.assertIn("attend le redémarrage", self.helper(*arguments, ok=False)["error"])
        self.assertTrue(self.helper("snapshot-list")["restore_pending"])

        machine.stop()
        machine.start()
        self.assertEqual((machine.read("/etc/marker"), (machine.root / "etc/added").exists()), ("before", False))
        self.assertFalse((machine.root / "system-update").is_symlink(), "the old update does not start again")
        self.assertRegex(machine.read("/etc/noctis/security.conf"), r"PROFILE=lockdown\nKILLSWITCH=on\n$")
        self.assertEqual((machine.read("/var/lib/noctis/nft/egress.nft"), machine.read("/var/lib/noctis/nft/killswitch.nft")), ("egress", "killswitch"))
        self.assertFalse((machine.root / "var/lib/noctis/security-applied.json").exists())
        self.assertEqual(machine.read("/var/lib/machines/guest"), "kept", "nested subvolumes follow")
        self.assertEqual(machine.read("/home/document"), "mine, edited", "personal files are not part of a system restoration")
        entries = [item.name for item in (machine.root / "boot/loader/entries").iterdir()]
        self.assertEqual(entries, [f"0123-{machine.kernel}.conf"])

        # The restoration itself can be undone with the snapshot that it took.
        numbers = [item["number"] for item in self.helper("snapshot-list")["snapshots"] if item["config"] == "root"]
        self.assertIn(answer["safety_snapshot"], numbers)
        self.helper("snapshot-restore", str(answer["safety_snapshot"]))
        machine.stop()
        machine.start()
        self.assertEqual((machine.read("/etc/marker"), machine.read("/etc/added"), machine.read("/var/lib/machines/guest")), ("after", "x", "kept"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
