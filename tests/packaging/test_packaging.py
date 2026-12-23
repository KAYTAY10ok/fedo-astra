"""The file list of the package, and noctis-after-update in a temporary tree."""
import importlib.machinery
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(TOP / "helper"), str(TOP / "packaging"), str(TOP / "build")]

import build_payload  # noqa: E402
import filelist  # noqa: E402

if os.name == "posix":
    import noctis_branding as branding
    import noctis_helper as core
    import noctis_system as system

    loader = importlib.machinery.SourceFileLoader("after_update", str(TOP / "helper/noctis-after-update"))
    after = importlib.util.module_from_spec(importlib.util.spec_from_loader("after_update", loader))
    loader.exec_module(after)

POLICY = "/etc/security/faillock.conf"


class FileList(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)

    def test_real_payload(self):
        paths = sorted(build_payload.collect())
        manifest, out = self.root / "manifest", self.root / "list"
        manifest.write_text("".join(f"{path}\t0644\tx\n" for path in paths))
        for path in filelist.FOREIGN:
            self.assertIn(path, paths)
            (self.root / path[1:]).parent.mkdir(parents=True, exist_ok=True)
            (self.root / path[1:]).write_text("x")
        filelist.main(str(self.root), str(manifest), str(out))
        lines = out.read_text().splitlines()
        self.assertEqual(len(lines), len(set(lines)))
        self.assertEqual(sum(not line.startswith("%dir") for line in lines), len(paths))
        text = "\n".join(lines)
        for path in filelist.FOREIGN:
            self.assertNotIn(f'"{path}"', text)
            self.assertIn(f'"{filelist.OVERRIDES}{path}"', text)
            self.assertTrue((self.root / (filelist.OVERRIDES + path)[1:]).is_file())
        self.assertIn('%config(noreplace) "/etc/firefox/policies/policies.json"', lines)
        self.assertIn('"/etc/profile.d/noctis-fastfetch.sh"', lines)
        # Never a directory that belongs to Fedora.
        for line in lines:
            if line.startswith("%dir"):
                self.assertIn("noctis", line.lower())


@unittest.skipUnless(os.name == "posix", "Linux only")
class AfterUpdate(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        for patch in (mock.patch.object(core, "ROOT", str(self.root)), mock.patch.object(core, "progress"), mock.patch.object(core, "log")):
            patch.start()
            self.addCleanup(patch.stop)
        self.rebuild = self.patch(system, "rebuild_initramfs")
        self.menu = self.patch(system, "update_grub")
        self.look = self.patch(branding, "apply_grub")
        self.write("/var/lib/noctis/install-done", "")
        self.write("/usr/share/noctis/branding/branding.conf", 'NAME="Noctis"\n')
        self.write("/usr/share/noctis/branding/logo/noctis-mark-light.svg", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1"/>')
        self.write(system.PLYMOUTH_CONF, "[Daemon]\nTheme=noctis-cinematic\n")
        self.theme = "/usr/share/plymouth/themes/noctis-cinematic/noctis-cinematic.plymouth"
        self.write(self.theme, "BrandName=Noctis\n")
        self.write(branding.GRUB_SOURCE + "/theme.txt", "a")
        self.write(branding.GRUB_THEME + "/theme.txt", "a")
        self.write(system.GRUB_CFG, "menuentry x")
        self.write(after.GRUB_SCRIPT, "a")
        self.remember()

    def patch(self, module, name):
        patch = mock.patch.object(module, name)
        self.addCleanup(patch.stop)
        return patch.start()

    def write(self, name, text):
        target = self.root / name[1:]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
        return target

    def remember(self):
        """What %pre writes."""
        rows = {}
        for name in ("/usr/share/plymouth/themes/noctis-cinematic", branding.GRUB_SOURCE, after.GRUB_SCRIPT, after.DRACUT):
            rows.update(after.digests(name))
        self.write(after.BEFORE, "".join(f"{value}  {name}\n" for name, value in rows.items()))

    def run_it(self):
        self.assertEqual(after.main([]), 0)
        return json.loads((self.root / "var/lib/noctis/after-update.json").read_text())["failed"]

    def test_nothing_is_rebuilt_without_a_change(self):
        self.assertEqual(self.run_it(), [])
        for call in (self.rebuild, self.menu, self.look):
            call.assert_not_called()

    def test_each_change_rebuilds_its_own_part(self):
        self.write(self.theme, "BrandName=Noctis\nnew\n")
        self.assertEqual(self.run_it(), [])
        self.rebuild.assert_called_once_with("noctis-cinematic")
        self.menu.assert_not_called()
        self.remember()
        self.write(branding.GRUB_SOURCE + "/theme.txt", "b")
        self.run_it()
        self.look.assert_called_once()
        self.menu.assert_not_called()
        self.remember()
        self.write(after.GRUB_SCRIPT, "b")
        self.run_it()
        self.menu.assert_called_once_with({})
        self.rebuild.assert_called_once()

    def test_a_theme_chosen_elsewhere_is_left_alone(self):
        self.write(system.PLYMOUTH_CONF, "[Daemon]\nTheme=bgrt\n")
        self.write(self.theme, "new\n")
        self.run_it()
        self.rebuild.assert_not_called()

    def test_the_name_of_the_owner_comes_back(self):
        self.write("/etc/noctis/branding.conf", 'NAME="Maison"\n')
        self.write(self.theme, "BrandName=Maison\n")
        self.remember()
        self.write(self.theme, "BrandName=Noctis\n")  # the package
        self.assertEqual(self.run_it(), [])
        self.assertEqual((self.root / self.theme[1:]).read_text(), "BrandName=Maison\n")
        self.rebuild.assert_not_called()

    def test_files_of_fedora_packages(self):
        shipped, target = after.OVERRIDES + POLICY, self.root / POLICY[1:]
        self.write(shipped, "one")
        self.write(POLICY, "one")  # written by the installer
        self.run_it()
        self.write(shipped, "two")
        self.run_it()
        self.assertEqual(target.read_text(), "two")
        target.write_text("mine")
        self.write(shipped, "three")
        self.run_it()
        self.assertEqual(target.read_text(), "mine")

    def test_a_failure_is_recorded_and_never_raised(self):
        self.rebuild.side_effect = core.HelperError("plein")
        self.write(self.theme, "new\n")
        self.assertEqual(self.run_it(), [{"step": "image de démarrage", "error": "plein"}])

    def test_a_broken_menu_does_not_stop_the_rest(self):
        self.menu.side_effect = core.HelperError("grub")
        self.write(after.GRUB_SCRIPT, "b")
        self.write(self.theme, "new\n")
        self.assertEqual([item["step"] for item in self.run_it()], ["menu de démarrage"])
        self.rebuild.assert_called_once()

    def test_a_machine_without_noctis_is_not_configured(self):
        (self.root / "var/lib/noctis/install-done").unlink()
        self.write(self.theme, "new\n")
        self.assertEqual(after.main([]), 0)
        self.rebuild.assert_not_called()


if __name__ == "__main__":
    unittest.main()
