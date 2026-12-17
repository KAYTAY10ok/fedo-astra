"""Command line: exit codes, JSON output, privileged calls, security and VPN."""
import io
import json
import os
import subprocess
import sys
import unittest
from unittest import mock

from support import REPOSITORY, Case

from noctis import __version__, boot, branding, cli, security

STATE = {"profile": "daily", "selinux": "enforcing", "firewall": "running", "panic": False,
         "vpn": {"active": False, "name": None, "killswitch": False}, "network_cut": False, "usbguard": "off", "updated": "2026-12-14T15:00:00Z"}


class Interface(Case):
    def test_usage_errors(self):
        for arguments in (["absent"], ["profile"], ["profile", "apply"], ["profile", "apply", "a", "b"], ["security", "apply", "none"],
                          ["boot", "menu"], ["boot", "menu", "--timeout", "900"], ["boot", "menu", "--timeout", "x"], ["theme", "set-scheme", "blue"],
                          ["profile", "new", "x"], ["wallpaper", "list", "--thumb"], ["update", "auto"], ["doctor", "--only", "absent"]):
            self.ask(*arguments, code=2)

    def test_usage_errors_for_people(self):
        code, out, err = self.noctis("profile", "apply")
        self.assertEqual((code, out), (2, ""))
        self.assertIn("il manque : id", err)
        self.assertIn("Utilisation : noctis profile apply", err)
        self.assertIn("peut-être « profile »", self.noctis("profil", "list")[2])

    def test_no_command(self):
        code, out, err = self.noctis()
        self.assertEqual((code, out), (2, ""))
        self.assertIn("commandes", err)
        self.assertIn("error", json.loads(self.noctis("--json")[1]))

    def test_json_is_accepted_anywhere(self):
        for arguments in (["--json", "profile", "current"], ["profile", "--json", "current"], ["profile", "current", "--json"]):
            code, out, _ = self.noctis(*arguments)
            self.assertEqual((code, json.loads(out)["id"]), (0, "cinematic"))

    def test_text_output(self):
        for arguments in (["status"], ["profile", "list"], ["security", "list"], ["theme", "show"], ["wallpaper", "list"], ["boot", "status"],
                          ["brand", "show"], ["module", "list"], ["backup", "list"], ["net", "status"], ["vpn", "status"], ["profile", "show", "mono"]):
            code, out, err = self.noctis(*arguments)
            self.assertEqual(code, 0, f"{arguments}: {err}")
            self.assertTrue(out.strip(), arguments)

    def test_status(self):
        (self.prefix / "run/noctis/security-state.json").write_text(json.dumps(STATE))
        document = self.ask("status")
        self.assertEqual((document["version"], document["profile"], document["security"]), (__version__, "cinematic", STATE))
        self.assertEqual(set(document["updates"]) & {"available", "security"}, {"available", "security"})

    def test_every_command_of_the_contract_exists(self):
        parser = cli.build()
        for line in ("status", "profile list", "profile current", "profile apply x", "profile rollback", "profile new a --from b", "profile delete a",
                     "profile export a f", "profile import f", "security list", "security current", "security apply lockdown", "net kill", "net restore",
                     "net status", "vpn list", "vpn up a", "vpn down", "vpn killswitch on", "vpn status", "wallpaper set f --monitor DP-1 --profile a",
                     "wallpaper next", "wallpaper list", "wallpaper pause", "wallpaper resume", "wallpaper status", "theme from-wallpaper",
                     "theme from-wallpaper f", "theme set-scheme dark", "theme set-accent #ffffff", "boot mode cinematic", "boot status",
                     "boot menu --timeout 5 --default windows", "brand set-name a", "brand set-logo f", "module list", "module info a", "module install a",
                     "module remove a", "backup snapshot a", "backup list", "backup restore-config a", "backup external f", "update check", "update apply",
                     "update status", "doctor", "config validate", "config reset theme", "session prepare", "session start", "session menu", "wallpaperd"):
            self.assertTrue(callable(parser.parse_args(line.split()).handler), line)

    def test_unexpected_errors_stay_machine_readable(self):
        with mock.patch.object(security, "state", side_effect=ZeroDivisionError("x")):
            self.assertIn("ZeroDivisionError", self.ask("status", code=1)["error"])

    def test_interrupted(self):
        with mock.patch.object(security, "state", side_effect=KeyboardInterrupt):
            self.assertEqual(self.noctis("status")[0], 130)

    def test_sudo_never_writes_in_the_home_of_root(self):
        with mock.patch("os.geteuid", return_value=0), mock.patch.dict(os.environ, SUDO_UID="1000"):
            for arguments in (["profile", "apply", "mono"], ["theme", "set-scheme", "light"], ["wallpaper", "next"], ["config", "reset", "theme"],
                              ["session", "prepare"], ["welcome", "done"], ["backup", "config"], ["profile", "new", "a", "--from", "mono"]):
                self.assertIn("sans sudo", self.ask(*arguments, code=1)["error"])
            self.ask("profile", "list")
        self.assertFalse((self.home / ".config").exists())

    def test_launcher(self):
        """The installed entry point, in a process of its own."""
        launcher = [sys.executable, "-I", str(REPOSITORY / "cli/bin/noctis")]
        result = subprocess.run([*launcher, "profile", "current", "--json"], capture_output=True, text=True, timeout=60)
        self.assertEqual((result.returncode, json.loads(result.stdout)["id"], result.stderr), (0, "cinematic", ""))
        result = subprocess.run([*launcher, "profile", "absent"], capture_output=True, text=True, timeout=60)
        self.assertEqual((result.returncode, result.stdout), (2, ""))

    def test_closed_pipe(self):
        process = subprocess.Popen([sys.executable, "-I", str(REPOSITORY / "cli/bin/noctis"), "profile", "show", "cinematic"],
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        process.stdout.close()
        self.assertEqual((process.stderr.read(), process.wait(60)), (b"", 0))
        process.stderr.close()


class Privileged(Case):
    def setUp(self):
        super().setUp()
        self.ordinary_user()

    def pkexec(self, body='exec "$@"'):
        self.program("pkexec", body)

    def test_authorisation_refused(self):
        self.helper("system", {"ok": True})
        for code in (126, 127):
            self.pkexec(f"exit {code}")
            self.assertIn("Autorisation", self.ask("boot", "mode", "performance", code=3)["error"])
        self.pkexec("echo 'Error: No authentication agent found.' >&2; exit 127")
        self.assertIn("sudo", self.ask("boot", "mode", "performance", code=3)["error"])

    def test_codes_of_the_helper_are_kept(self):
        self.pkexec()
        for code in (1, 2, 3):
            self.helper("system", {"ok": False, "error": "refusé par le test"}, code)
            self.assertEqual(self.ask("boot", "mode", "performance", code=code)["error"], "refusé par le test")

    def test_helper_absent_or_mute(self):
        self.assertIn("absent", self.ask("boot", "mode", "performance", code=1)["error"])
        self.pkexec("exit 0")
        self.helper("system", {"ok": True})
        self.assertIn("pas répondu", self.ask("boot", "mode", "performance", code=1)["error"])

    def test_pkexec_absent(self):
        self.helper("system", {"ok": True})
        self.assertIn("pkexec", self.ask("boot", "mode", "performance", code=1)["error"])

    def test_boot_menu_arguments(self):
        self.pkexec()
        self.helper("system", {"ok": True})
        self.ask("boot", "menu", "--timeout", "0", "--default", "saved")
        self.assertEqual(self.calls("helper-system"), ["boot-menu --timeout 0 --default saved"])

    def test_the_stricter_profile_needs_no_password(self):
        self.pkexec()
        (self.prefix / "etc/noctis/security.conf").write_text("# comment\nPROFILE=secure-network\n")
        for group in ("security", "relax"):
            self.helper(group, {"ok": True, "state": STATE, "warnings": ["w"]})
        self.assertEqual(self.ask("security", "apply", "lockdown")["profile"], "daily")
        self.assertEqual(self.ask("security", "apply", "daily")["warnings"], ["w"])
        self.assertEqual((self.calls("helper-security"), self.calls("helper-relax")), (["apply lockdown"], ["apply daily"]))

    def test_an_unreadable_level_counts_as_the_strictest(self):
        self.assertEqual(security.configured(), "daily")
        (self.prefix / "etc/noctis/security.conf").write_text("PROFILE=nothing\n")
        self.assertEqual(security.configured(), "lockdown")

    def test_cut_is_only_announced_when_verified(self):
        self.pkexec()
        self.helper("kill", {"ok": True, "state": {**STATE, "network_cut": True, "panic": True}, "packet_filter": True, "verified": True,
                             "remaining_interfaces": [], "remaining_radios": []})
        document = self.ask("net", "kill")
        self.assertTrue(document["verified"] and document["network_cut"])
        self.assertTrue(all(set(check) == {"name", "label", "ok", "detail"} for check in document["checks"]))
        self.helper("kill", {"ok": True, "state": STATE, "packet_filter": True, "verified": False, "remaining_interfaces": ["wlan0"]})
        document = self.ask("net", "kill", code=1)
        self.assertIn("wlan0", document["error"])
        self.assertFalse(document["verified"])

    def test_cut_sees_a_route_that_the_helper_missed(self):
        self.pkexec()
        self.helper("kill", {"ok": True, "state": STATE, "packet_filter": True, "verified": True, "remaining_interfaces": []})
        routes = self.prefix / "proc/net/route"
        routes.parent.mkdir(parents=True)
        routes.write_text("Iface\tDestination\tGateway\tFlags\tRefCnt\tUse\tMetric\tMask\nwg0\t00000000\t00000000\t0001\t0\t0\t0\t00000000\n")
        self.assertIn("wg0", self.ask("net", "kill", code=1)["error"])


NMCLI = r"""
case "$*" in
  *"connection show") printf '%s\n' 'u-1:wireguard:yes:activated:Domicile\: Paris' 'u-2:vpn:no::Travail' 'u-3:802-3-ethernet:yes:activated:Câble' ;;
  *service-type*) echo org.freedesktop.NetworkManager.openvpn ;;
  *"up uuid u-2") echo "Error: Connection activation failed: Not authorized to control networking." >&2; exit 4 ;;
esac
"""


class Vpn(Case):
    def setUp(self):
        super().setUp()
        self.program("nmcli", NMCLI)
        (self.prefix / "run/noctis/security-state.json").write_text(json.dumps(STATE))

    def test_terse_fields(self):
        self.assertEqual(security.split_terse(r"a\:b:c\\d::e"), ["a:b", "c\\d", "", "e"])

    def test_list(self):
        document = self.ask("vpn", "list")
        self.assertEqual([(row["name"], row["type"], row["active"]) for row in document["vpns"]],
                         [("Domicile: Paris", "wireguard", True), ("Travail", "openvpn", False)])
        self.assertIs(document["killswitch"], False)

    def test_up_and_down(self):
        self.ask("vpn", "up", "Domicile: Paris")
        self.ask("vpn", "up", "Travail", code=3)
        self.ask("vpn", "up", "Absent", code=1)
        self.ask("vpn", "down", "Travail", code=1)
        self.ask("vpn", "down")
        self.assertIn("--wait 15 connection down uuid u-1", self.calls("nmcli"))

    def test_without_network_manager(self):
        (self.prefix / "run/noctis/security-state.json").unlink()
        self.program("nmcli", "echo 'NetworkManager is not running.' >&2; exit 8")
        self.assertFalse(self.ask("status")["security"]["vpn"]["active"])
        self.ask("vpn", "list", code=1)
        (self.bin / "nmcli").unlink()
        self.ask("status")
        self.assertIn("NetworkManager", self.ask("vpn", "list", code=1)["error"])


class BootStatus(Case):
    def write(self, path, data):
        file = self.prefix / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data if isinstance(data, bytes) else data.encode())

    def test_values(self):
        self.write("etc/default/grub", 'GRUB_TIMEOUT=7\nGRUB_DEFAULT=saved\nGRUB_SAVEDEFAULT="true"\n')
        self.write("etc/plymouth/plymouthd.conf", "[Daemon]\nTheme=noctis-minimal\n")
        status = boot.status()
        self.assertEqual((status["timeout"], status["default"], status["mode"], status["entries"]), (7, "saved", "performance", ["fedora", "saved"]))

    def test_saved_without_record_means_fedora(self):
        self.write("etc/default/grub", "GRUB_DEFAULT=saved\n")
        self.assertEqual(boot.status()["default"], "fedora")

    def test_windows_is_found_in_the_firmware(self):
        def entry(name, active=1):
            return b"\x07\0\0\0" + active.to_bytes(4, "little") + b"\x04\0" + name.encode("utf-16-le") + b"\0\0" + b"\x7f\xff\x04\0"
        folder = "sys/firmware/efi/efivars/Boot000%d-8be4df61-93ca-11d2-aa0d-00e098032b8c"
        self.write(folder % 1, entry("Fedora"))
        self.write(folder % 2, entry("Windows Boot Manager", 0))
        self.assertFalse(boot.has_windows(), "an inactive entry does not count")
        self.write(folder % 3, entry("Windows Boot Manager"))
        self.assertEqual(boot.status()["entries"], ["fedora", "windows", "saved"])


class Branding(Case):
    def test_configuration_is_data(self):
        values = branding.parse('NAME="Nuit $(id) `id`"\nTAGLINE=Après\\ minuit\nEVIL=1\nLOGO_SVG="unclosed\n# NAME=x\n')
        self.assertEqual((values["NAME"], values["TAGLINE"], values["LOGO_SVG"]), ("Nuit $(id) `id`", "Après minuit", branding.DEFAULTS["LOGO_SVG"]))
        self.assertNotIn("EVIL", values)

    def test_names(self):
        self.helper("system", {"ok": True})
        with mock.patch("os.geteuid", return_value=0):
            self.ask("brand", "set-name", "  Ma   distribution ")
            for name in ("", " ", "x" * 41, "a\nb\x07"):
                self.ask("brand", "set-name", name, code=2)
        self.assertEqual(self.calls("helper-system"), ["brand-apply --name Ma distribution"])

    def test_logo(self):
        self.helper("system", {"ok": True})
        svg, other = self.root / "logo.svg", self.root / "logo.png"
        svg.write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
        other.write_bytes(b"\x89PNG")
        with mock.patch("os.geteuid", return_value=0):
            self.ask("brand", "set-logo", svg)
            self.ask("brand", "set-logo", other, code=1)
            self.ask("brand", "set-logo", self.root / "absent.svg", code=1)
        self.assertEqual(self.calls("helper-system"), [f"brand-apply --logo {svg}"])


class Confirmation(unittest.TestCase):
    def test_nobody_to_ask_means_no(self):
        from noctis import util
        with mock.patch("sys.stdin", io.StringIO("o\n")):
            self.assertFalse(util.confirm("?"))
