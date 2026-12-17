"""Tests of installer/target in a temporary tree: the real functions, with their paths redirected."""
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest

TOP = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PATHS = ("/etc/noctis", "/etc/skel", "/etc/passwd", "/etc/default/grub", "/etc/grub.d", "/var/lib/noctis", "/boot/efi",
         "/boot/grub2", "/usr/lib/efi", "/usr/share/noctis", "/sys/firmware/efi")


@unittest.skipUnless(shutil.which("bash") and shutil.which("jq") and os.name == "posix", "needs bash and jq")
class Target(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root)
        self.write("/etc/noctis/install-choices.json", json.dumps(
            {"security_profile": "daily", "graphics_profile": "mono", "boot_mode": "cinematic", "user": "alex"}))
        self.write("/usr/share/noctis/branding/branding.conf", "NAME=Noctis\n")
        self.functions = self.redirect("installer/target/configure.sh").split("\nstep must ", 1)[0]

    def redirect(self, name):
        with open(os.path.join(TOP, name), encoding="utf-8") as f:
            return re.sub("(?<![\\w/])(" + "|".join(PATHS) + ")", lambda m: self.root + m.group(1), f.read())

    def write(self, name, text):
        path = self.root + name
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def read(self, name):
        with open(self.root + name, encoding="utf-8") as f:
            return f.read()

    def bash(self, text, *args):
        return subprocess.run(["bash", "-c", text, "test", *args], capture_output=True, text=True)

    def call(self, text):
        return self.bash(self.functions + "\n" + text)

    def test_second_run_keeps_the_security_profile(self):
        self.assertEqual(self.call("identity").returncode, 0)
        self.assertEqual(self.read("/etc/noctis/security.conf"), "PROFILE=daily\n")
        self.assertEqual(json.loads(self.read("/etc/noctis/defaults.json"))["graphics_profile"], "mono")
        self.write("/etc/noctis/security.conf", "PROFILE=lockdown\nKILLSWITCH=on\n")
        self.assertEqual(self.call("identity").returncode, 0)
        self.assertEqual(self.read("/etc/noctis/security.conf"), "PROFILE=lockdown\nKILLSWITCH=on\n")

    def test_preferences_are_applied_once(self):
        text = "once warn A false; once warn A true; once warn A false; printf '%s\\n' \"${results[@]}\""
        self.assertEqual(self.call(text).stdout.splitlines()[-3:], ["A=failed", "A=ok", "A=ok"])

    def test_earlier_installation_keeps_its_preferences(self):
        self.write("/var/lib/noctis/install-report.json", json.dumps({"steps": [
            {"step": "Services", "status": "ok"}, {"step": "Pare-feu", "status": "ok"},
            {"step": "Instantanés", "status": "failed"}]}))
        self.assertEqual(self.call("true").returncode, 0)
        self.assertEqual(self.read("/var/lib/noctis/install-done").split("\n"),
                         ["Services", "Services inactifs", "Pare-feu", ""])
        text = "once warn Pare-feu false; once warn Instantanés true; printf '%s\\n' \"${results[@]}\""
        self.assertEqual(self.call(text).stdout.splitlines()[-2:], ["Pare-feu=ok", "Instantanés=ok"])

    @unittest.skipUnless(hasattr(os, "geteuid") and os.geteuid() == 0, "needs root")
    def test_homes_are_initialised_once(self):
        home = self.root + "/home/alex"
        self.write("/etc/skel/.config/hypr/hyprland.lua", "")
        self.write("/etc/passwd", "root:x:0:0::/root:/bin/bash\n")
        os.makedirs(home)
        self.assertEqual(self.call("user_files").returncode, 1)
        self.write("/etc/passwd", f"alex:x:54321:54321::{home}:/bin/bash\n")
        # Files of another owner are left alone even on the first run.
        self.write("/home/alex/container", "")
        os.chown(home + "/container", 100999, 100999)
        self.assertEqual(self.call("usermod() { :; }; user_files").returncode, 0)
        self.assertEqual(os.stat(home + "/.config/hypr/hyprland.lua").st_uid, 54321)
        self.assertEqual(os.stat(home).st_uid, 54321)
        self.assertEqual(os.stat(home + "/container").st_uid, 100999)
        os.chmod(home, 0o711)
        self.assertEqual(self.call("user_files").returncode, 0)
        self.assertEqual(os.stat(home + "/container").st_uid, 100999)
        self.assertEqual(os.stat(home).st_mode & 0o777, 0o711)

    def test_truncated_efi_files_are_refused(self):
        files = ("shim/16.1-7/EFI/fedora/shimx64.efi", "grub2/1:2.12-83.fc45/EFI/fedora/grubx64.efi")
        for name in files:
            self.write("/usr/lib/efi/" + name, "loader")
            self.write("/boot/efi/EFI/fedora/" + os.path.basename(name), "")
        self.write("/usr/lib/efi/grub2/1:2.12-83.fc45/EFI/fedora/grub.cfg", "differs")
        self.assertEqual(self.call("esp_files").returncode, 0, "legacy BIOS")
        os.makedirs(self.root + "/sys/firmware/efi")
        self.assertEqual(self.call("esp_files").returncode, 1)
        for name in files:
            self.write("/boot/efi/EFI/fedora/" + os.path.basename(name), "loader")
        self.assertEqual(self.call("esp_files").returncode, 0)

    def test_second_run_keeps_the_boot_menu(self):
        script = "grub2-mkconfig() { :; }\n" + self.redirect("installer/target/boot.sh")
        self.write("/etc/default/grub", "GRUB_TIMEOUT=1\n")
        self.assertEqual(self.bash(script, "cinematic", "true").returncode, 0)
        self.assertIn("GRUB_TIMEOUT=5\n", self.read("/etc/default/grub"))
        self.assertIn("GRUB_DISABLE_OS_PROBER=false\n", self.read("/etc/default/grub"))
        mine = "GRUB_TIMEOUT=30\nGRUB_DEFAULT=osprober-efi-1234\nGRUB_DISABLE_OS_PROBER=false\n"
        self.write("/etc/default/grub", mine)
        self.assertEqual(self.bash(script, "keep").returncode, 0)
        self.assertTrue(self.read("/etc/default/grub").startswith(mine))


if __name__ == "__main__":
    unittest.main()
