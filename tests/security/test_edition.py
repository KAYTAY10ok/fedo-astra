"""Editions, privileged part, without touching the machine.    python3 -B -m unittest tests/security/test_edition.py"""
import contextlib
import shutil
import sys
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_unit import REPOSITORY, Sandbox, core, finished, system  # noqa: E402

import noctis_edition as edition  # noqa: E402
from noctis_helper import HelperError, UsageError  # noqa: E402

LITE = "/usr/share/noctis/editions/lite/files"


class Edition(Sandbox):
    def setUp(self):
        super().setUp()
        shutil.copytree(REPOSITORY / "editions", self.root / "usr/share/noctis/editions")
        self.packages, self.calls, self.online = {"tuned", "tuned-ppd"}, [], True
        self.file("/run/systemd/system/x")
        for target, name, value in ((edition, "run", self.program), (system, "dnf", self.dnf), (system, "exclusive", contextlib.nullcontext),
                                    (core, "tool", lambda name: f"/usr/bin/{name}")):
            patcher = mock.patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def program(self, argv, **_options):
        self.calls.append(argv)
        return finished(argv, 0 if argv[0] != "rpm" or argv[2] in self.packages else 1)

    def dnf(self, *arguments):
        if not self.online:
            raise HelperError("DNF a signalé une erreur.", detail="Could not resolve host: x")
        self.packages -= {arguments[1]}
        self.packages |= {arguments[-1]}

    def files(self):
        return {name: core.path(name).read_text() for name in edition.FILES if core.path(name).exists()}

    def shipped(self):
        return {name: core.path(LITE + name).read_text() for name in edition.FILES}

    def test_there_and_back(self):
        answer = edition.verb_edition_apply(["lite"])
        self.assertEqual((answer["previous"], answer["warnings"], answer["reboot_required"]), ("standard", [], True))
        self.assertEqual(self.files(), self.shipped())
        self.assertEqual((edition.current(), self.packages), ("lite", {"tuned", "power-profiles-daemon"}))
        self.assertIn(["systemctl", "disable", "--now", "tuned.service"], self.calls)
        self.assertIn(["systemctl", "enable", "--now", "power-profiles-daemon.service"], self.calls)
        self.assertFalse(edition.verb_edition_apply(["lite"])["reboot_required"])
        edition.verb_edition_apply(["standard"])
        self.assertEqual((self.files(), edition.current(), self.packages), ({}, "standard", {"tuned", "tuned-ppd"}))
        self.assertIn(["systemctl", "enable", "--now", "tuned.service", "tuned-ppd.service"], self.calls)

    def test_offline_keeps_the_previous_service(self):
        self.online = False
        answer = edition.verb_edition_apply(["lite"])
        self.assertIn("Internet", answer["warnings"][0])
        self.assertEqual((edition.current(), len(self.files())), ("lite", 3))
        self.assertFalse([call for call in self.calls if call[0] == "systemctl"], "the power modes must keep working")

    def test_files_of_the_owner_are_kept(self):
        mine = self.file(edition.SYSCTL, "vm.swappiness = 10\n")
        self.assertIn(edition.SYSCTL, edition.verb_edition_apply(["lite"])["warnings"][0])
        edition.verb_edition_apply(["standard"])
        edition.forget()
        self.assertEqual(mine.read_text(), "vm.swappiness = 10\n")

    def test_swap_on_a_disk(self):
        self.file("/proc/swaps", "Filename Type Size Used Priority\n/dev/zram0 partition 1 0 100\n/dev/nvme0n1p3 partition 1 0 -2\n")
        self.assertIn("disque", edition.verb_edition_apply(["lite"])["warnings"][0])
        self.assertEqual(list(self.files()), [edition.FIREFOX], "only the memory settings depend on zram")

    def test_removal_takes_the_files_away(self):
        edition.verb_edition_apply(["lite"])
        edition.forget()
        self.assertEqual(self.files(), {})

    def test_a_package_update_refreshes_the_files(self):
        edition.refresh()
        self.assertEqual(self.files(), {}, "no edition was ever chosen")
        edition.verb_edition_apply(["lite"])
        source = core.path(LITE + edition.SYSCTL)
        source.write_text("vm.swappiness = 150\n")
        mine = core.path(edition.FIREFOX)
        mine.write_text("// mine\n")
        edition.refresh()
        self.assertEqual((core.path(edition.SYSCTL).read_text(), mine.read_text()), ("vm.swappiness = 150\n", "// mine\n"))
        edition.forget()
        self.assertEqual(self.files(), {edition.FIREFOX: "// mine\n"})

    def test_not_started_in_the_installer(self):
        shutil.rmtree(self.root / "run/systemd")
        edition.verb_edition_apply(["lite"])
        self.assertFalse([call for call in self.calls if "--now" in call or call[0] == "sysctl"])

    def test_arguments(self):
        for arguments in ([], ["lite", "x"], ["../lite"], ["devbox"]):
            with self.assertRaises(UsageError):
                edition.verb_edition_apply(arguments)

    def test_definitions_only_use_known_files(self):
        for identifier in edition.EDITIONS:
            self.assertEqual(edition.definition(identifier)["id"], identifier)
        top = REPOSITORY / "editions"
        for item in top.glob("*/files/**/*"):
            if item.is_file():
                self.assertIn("/" + str(item.relative_to(top)).split("/files/", 1)[1], edition.FILES)
        self.assertEqual(sorted(path.stem for path in top.glob("*.json")), sorted(edition.EDITIONS))
        for source in ("cli/noctis/edition.py", "installer/assistant/ksgen.py"):
            text = (REPOSITORY / source).read_text("utf-8")
            line = next(line for line in text.splitlines() if line.startswith(("ORDER =", "EDITIONS =")))
            for identifier in edition.EDITIONS:
                self.assertIn(f'"{identifier}"', line, source)


del Sandbox
