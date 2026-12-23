"""Doctor, updates and optional modules, fed with recorded outputs."""
import json
import os
import unittest
from unittest import mock

from support import Case

from noctis import catalog, doctor, hypr, security, update, util

FEDORA = "4F50A6114CD5C6976A7F1179655A4B02F577861E"
COPR = "64BBBF013D1CA5E4BE5B0552C0431042 07862204"


class Parsers(unittest.TestCase):
    def test_encryption_is_inherited(self):
        document = {"blockdevices": [
            {"name": "nvme0n1", "type": "disk", "mountpoints": [None], "children": [
                {"name": "nvme0n1p1", "type": "part", "mountpoints": ["/boot/efi"]},
                {"name": "nvme0n1p3", "type": "part", "mountpoints": [None], "children": [
                    {"name": "luks-1", "type": "crypt", "mountpoints": ["/home", "/"]}]},
                {"name": "nvme0n1p4", "type": "part", "mountpoints": ["[SWAP]"]}]}]}
        self.assertEqual(doctor.encrypted_mounts(document), {"/boot/efi": False, "/home": True, "/": True, "[SWAP]": False})
        self.assertEqual(doctor.encrypted_mounts(None), {})

    def test_repositories(self):
        text = '======== "fedora" repository configuration ========\n[fedora]\nenabled = 1\ncountme = 0\nname = Fedora = 45\n' \
               '======== "copr:x" repository configuration ========\nenabled = 0\n'
        self.assertEqual(doctor.parse_repositories(text), {"fedora": {"enabled": "1", "countme": "0", "name": "Fedora = 45"}, "copr:x": {"enabled": "0"}})

    def test_signatures(self):
        trusted = doctor.trusted_key_ids([FEDORA, COPR, ""])
        self.assertEqual(trusted, {"655a4b02f577861e", "c043104207862204"})
        text = ("bash\tbash-5.3-1.fc45.x86_64\tRSA/SHA256, Mon 14 Dec 2026, Key ID 655a4b02f577861e\n"
                "hyprland\thyprland-0.57.2-1.x86_64\tRSA/SHA256, Mon 14 Dec 2026, Key fingerprint: 64bbbf013d1ca5e4be5b0552c043104207862204\n"
                "gpg-pubkey\tgpg-pubkey-f577861e-1\tnone\n"
                "local\tlocal-1-1.noarch\tnone\n"
                "other\tother-1-1.x86_64\tRSA/SHA256, Mon 14 Dec 2026, Key ID 0123456789abcdef\n")
        unsigned, unknown = doctor.untrusted_packages(text, trusted)
        self.assertEqual(unsigned, [("local", "local-1-1.noarch")])
        self.assertEqual(unknown, {"0123456789abcdef": [("other", "other-1-1.x86_64")]})

    def test_secure_boot(self):
        self.assertEqual([doctor.secure_boot(data) for data in (b"\x06\0\0\0\x01", b"\x06\0\0\0\0", b"\x06", None)], [True, False, None, None])

    def test_small_parsers(self):
        self.assertEqual(doctor.failed_units('[{"unit": "a.service"}, {"x": 1}]'), ["a.service"])
        self.assertEqual(doctor.failed_units("not json"), [])
        self.assertEqual(doctor.swaps("Filename Type Size\n/dev/zram0 partition 8\n/dev/sda2 partition 4\n"), (True, ["/dev/sda2"]))
        self.assertEqual(doctor.swaps(None), (False, []))
        self.assertEqual(doctor.report_failures({"steps": [{"step": "a", "status": "ok"}, {"step": "b", "status": "failed"}]}), ["b"])
        self.assertEqual(doctor.report_failures(None), [])


class Doctor(Case):
    def check(self, identifier):
        return self.ask("doctor", "--only", identifier)["checks"][0]

    def keys(self, *fingerprints):
        file = self.share / "keys/trusted-keys.json"
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps({"keys": [{"fingerprint": item, "owner": "x", "used_for": "fedora"} for item in fingerprints]}))

    def test_runs_everywhere_without_any_tool(self):
        """No program at all in PATH, an empty system: every check answers, none raises."""
        document = self.ask("doctor")
        self.assertEqual([row["id"] for row in document["checks"]], [item[0] for item in doctor.CHECKS])
        for row in document["checks"]:
            self.assertIn(row["status"], ("ok", "warn", "fail", "unknown"))
            self.assertTrue(row["message"])
        self.assertEqual(sum(document["summary"].values()), len(document["checks"]))
        self.assertFalse([row for row in document["checks"] if "Vérification impossible" in row["message"]])

    def test_errors_forgotten_by_hyprland_are_found_in_the_files(self):
        with mock.patch.object(hypr, "running", return_value=True), mock.patch.object(hypr, "query", return_value=[""]):
            with mock.patch.object(hypr, "verify", return_value=(True, ["~/.config/hypr/user.lua:3: boom\nstack"])):
                row = self.check("desktop")
            self.assertEqual((row["status"], row["message"]), ("warn", "À corriger : ~/.config/hypr/user.lua:3: boom"))
            with mock.patch.object(hypr, "verify", return_value=(True, [])):
                self.assertEqual(self.check("desktop")["status"], "ok")

    def test_a_broken_check_hides_nothing(self):
        broken = tuple((identifier, name, (lambda: 1 / 0) if identifier == "luks" else function, admin)
                       for identifier, name, function, admin in doctor.CHECKS if identifier != "luks")
        failing = ("luks", "Chiffrement", lambda: json.loads("{"), "")
        with mock.patch.object(doctor, "CHECKS", (failing, *broken)):
            rows = self.ask("doctor")["checks"]
        self.assertEqual(len(rows), len(doctor.CHECKS))
        self.assertEqual(rows[0]["status"], "unknown")

    def test_strict(self):
        with mock.patch.object(security, "selinux", return_value="permissive"):
            self.assertEqual(self.ask("doctor", "--only", "selinux")["checks"][0]["status"], "fail")
            document = self.ask("doctor", "--only", "selinux", "--strict", code=1)
            self.assertEqual(document["checks"][0]["id"], "selinux")
            self.assertIn("échec", self.noctis("doctor", "--only", "selinux", "--strict")[1])

    def test_encryption(self):
        def disks(kind):
            return json.dumps({"blockdevices": [{"name": "a", "type": kind, "mountpoints": ["/", "/home"]}]})
        self.program("lsblk", f"echo '{disks('crypt')}'")
        self.assertEqual(self.check("luks")["status"], "ok")
        self.program("lsblk", f"echo '{disks('part')}'")
        self.assertEqual(self.check("luks")["status"], "warn")
        self.program("lsblk", "echo broken")
        self.assertEqual(self.check("luks")["status"], "unknown")

    def test_secure_boot(self):
        variables = self.prefix / "sys/firmware/efi/efivars"
        self.assertIn("BIOS", self.check("secureboot")["message"])
        variables.mkdir(parents=True)
        self.assertEqual(self.check("secureboot")["status"], "unknown")
        for value, status in ((1, "ok"), (0, "warn")):
            (variables / f"SecureBoot-{doctor.EFI_GLOBAL}").write_bytes(bytes((6, 0, 0, 0, value)))
            self.assertEqual(self.check("secureboot")["status"], status)

    def test_countme_and_signatures_of_repositories(self):
        def repository(**options):
            return '======== "fedora" repository configuration ========\n' + "\n".join(f"{key} = {value}" for key, value in {"enabled": 1, **options}.items())
        for options, status in (({"gpgcheck": 1, "countme": 0}, "ok"), ({"gpgcheck": 1, "countme": 1}, "warn"), ({"gpgcheck": 0}, "fail")):
            self.program("dnf5", f"echo '{repository(**options)}'")
            self.assertEqual(self.check("repositories")["status"], status)

    def test_signature_audit(self):
        self.assertEqual(self.check("signatures")["status"], "unknown")
        self.keys(FEDORA)
        rows = "bash\tbash-5.3-1.x86_64\tRSA/SHA256, Key ID 655a4b02f577861e\\n"
        self.program("rpm", f"printf '{rows}'")
        self.assertIn("1 paquets", self.check("signatures")["message"])
        self.assertEqual(self.check("signatures")["status"], "ok")
        self.program("rpm", f"printf '{rows}brave-browser\tbrave-1-1.x86_64\tRSA/SHA256, Key ID 0123456789abcdef\\n'")
        self.assertEqual(self.check("signatures")["status"], "warn")
        self.program("rpm", f"printf '{rows}evil\tevil-1-1.x86_64\tnone\\n'")
        self.assertEqual(self.check("signatures")["status"], "fail")

    def test_the_package_built_on_this_machine(self):
        """Unsigned, it is accepted only while its checksum is the one packaging/install.sh recorded."""
        self.keys(FEDORA)
        self.program("rpm", 'case "$1" in -q) echo abc123 ;; *) printf "noctis\\tnoctis-1-1.noarch\\tnone\\n" ;; esac')
        self.assertEqual(self.check("signatures")["status"], "fail")
        record = self.prefix / "var/lib/noctis/local-package"
        record.parent.mkdir(parents=True, exist_ok=True)
        record.write_text("another\n")
        self.assertEqual(self.check("signatures")["status"], "fail")
        record.write_text("abc123\n")
        row = self.check("signatures")
        self.assertEqual(row["status"], "ok")
        self.assertIn("construit sur cet ordinateur", row["message"])

    def test_an_unfinished_update_is_reported(self):
        folder = self.prefix / "var/lib/noctis"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "install-report.json").write_text('{"steps": [{"step": "a", "status": "ok"}]}')
        self.assertEqual(self.check("install-report")["status"], "ok")
        (folder / "after-update.json").write_text('{"failed": [{"step": "démarrage", "error": "x"}]}')
        self.assertIn("démarrage", self.check("install-report")["message"])
        (folder / "after-update.json").write_text('{"failed": []}')
        self.assertEqual(self.check("install-report")["status"], "ok")

    def test_the_key_of_an_installed_module_is_trusted(self):
        self.keys(FEDORA)
        module = {"schema": 1, "id": "essai", "name": "Essai", "kind": "repo+dnf", "packages": ["essai"], "gpg_fingerprint": "A" * 24 + "0123456789ABCDEF",
                  "repo": {"id": "essai", "fingerprints": ["A" * 24 + "0123456789ABCDEF"]}}
        (self.share / "modules/essai.json").write_text(json.dumps(module))
        row = "essai\tessai-1-1.x86_64\tRSA/SHA256, Key ID 0123456789abcdef\\n"
        self.program("rpm", f"case \"$*\" in *NVRA*) printf '{row}' ;; *) echo essai ;; esac")
        self.assertEqual(self.check("signatures")["status"], "ok")
        self.program("rpm", f"case \"$*\" in *NVRA*) printf '{row}' ;; *) echo bash ;; esac")
        self.assertEqual(self.check("signatures")["status"], "warn", "a module that is not installed lends no trust")

    def test_snapshots_units_and_report(self):
        self.program("findmnt", "echo btrfs")
        self.program("systemctl", "case \"$*\" in is-active*) echo active ;; *--user*) echo '[]' ;; *) echo '[{\"unit\":\"x.service\"}]' ;; esac")
        self.assertEqual(self.check("snapper")["status"], "warn")
        (self.prefix / "etc/snapper/configs").mkdir(parents=True)
        (self.prefix / "etc/snapper/configs/root").write_text("")
        self.assertEqual(self.check("snapper")["status"], "ok")
        self.assertIn("x.service", self.check("units")["message"])
        self.assertEqual(self.check("install-report")["status"], "unknown")
        report = self.prefix / "var/lib/noctis/install-report.json"
        report.parent.mkdir(parents=True)
        report.write_text('{"steps": [{"step": "btrfs", "status": "failed"}]}')
        self.assertIn("btrfs", self.check("install-report")["message"])

    def test_says_when_root_would_tell_more(self):
        self.ordinary_user()
        self.assertTrue(self.check("snapper")["root"])
        self.assertIn("administration", self.check("snapper")["root_detail"])


class Update(Case):
    UPGRADES = {"upgrades": [{"name": "kernel", "evr": "1:6.20.4-200.fc45", "repository": "updates"}, {"name": "kernel", "evr": "1:6.20.4-200.fc45"},
                             {"name": "Abc", "evr": "1-1"}, {"x": 1}]}

    def test_merge_with_advisories(self):
        rows = update.packages_of(self.UPGRADES, [{"nevra": "kernel-6.20.4-200.fc45.x86_64", "type": "security"}, {"nevra": "Abc-1-1.noarch", "type": "bugfix"}, 3])
        self.assertEqual([(row["name"], row["version"], row["security"]) for row in rows], [("kernel", "6.20.4-200.fc45", True), ("Abc", "1-1", False)])
        self.assertEqual(update.packages_of(None, None), [])

    def test_check_and_cache(self):
        self.assertIsNone(self.ask("update", "status")["available"])
        advisories = json.dumps([{"nevra": "kernel-6.20.4-200.fc45.x86_64", "type": "security"}])
        self.program("dnf5", f"case \"$*\" in *check-upgrade*) echo '{json.dumps(self.UPGRADES)}'; exit 100 ;; *advisory*) echo '{advisories}' ;; *) echo '[]' ;; esac")
        document = self.ask("update", "check")
        self.assertEqual((document["available"], document["security"], document["reboot_required"]), (2, 1, False))
        self.assertEqual(self.ask("update", "status")["available"], 2)
        self.assertEqual(self.ask("status")["updates"]["security"], 1)

    def test_unreachable_repositories(self):
        self.program("dnf5", "echo 'Failed to download metadata' >&2; exit 1")
        self.assertIn("metadata", self.ask("update", "check", code=1)["error"], "a failure must not read as an up-to-date system")
        self.assertIsNone(self.ask("update", "status")["available"])

    def test_apply(self):
        self.helper("system", {"ok": True, "updated": [], "count": 0, "reboot_required": True, "offline_scheduled": True})
        self.program("dnf5", "echo '[]'")
        with mock.patch("os.geteuid", return_value=0):
            self.assertTrue(self.ask("update", "apply", "--offline")["reboot_required"])
        self.assertEqual(self.calls("helper-system"), ["update-apply --offline"])

    def test_automatic(self):
        self.assertEqual({key: value for key, value in self.ask("update", "auto", "status").items() if key != "ok"}, {"auto": False, "available": False})
        self.ask("update", "auto", "on", code=1)
        self.program("systemctl", "[ \"$1\" = is-enabled ] && echo enabled")
        self.assertTrue(self.ask("update", "auto", "status")["auto"])
        self.program("systemctl", "[ \"$1\" = is-enabled ] && echo enabled && exit; echo 'Interactive authentication required.' >&2; exit 1")
        self.ask("update", "auto", "off", code=3)


class Modules(Case):
    def setUp(self):
        super().setUp()
        for file in (self.share / "modules").glob("*.json"):
            file.unlink()
        self.add("outil", "dnf", ["outil"])
        self.add("appli", "flatpak", ["org.example.Appli"], gpg_fingerprint="A" * 40, flathub_verified=False)
        self.add("python", "pipx", ["paquet"], lock="locks/pylock.essai.toml")
        self.add("guide", "docs", [], steps=["Un", "Deux"])
        (self.share / "modules/locks").mkdir(exist_ok=True)
        (self.share / "modules/locks/pylock.essai.toml").write_text("")
        (self.share / "modules/casse.json").write_text("{")

    def add(self, identifier, kind, packages, **more):
        document = {"schema": 1, "id": identifier, "name": identifier.title(), "category": "dev", "category_label": "Développement", "description": "d",
                    "kind": kind, "packages": packages, "source": "s", "size_hint": "1 Mo", "risk": "r", "homepage": "https://example.org", **more}
        (self.share / f"modules/{identifier}.json").write_text(json.dumps(document))

    def test_listing(self):
        self.program("rpm", "echo outil")
        rows = {row["id"]: row for row in self.ask("module", "list")["modules"]}
        self.assertEqual(sorted(rows), ["appli", "guide", "outil", "python"])
        self.assertTrue(rows["outil"]["installed"])
        self.assertFalse(rows["guide"]["installed"])
        self.assertEqual(rows["appli"]["trust_anchor"], " ".join(["AAAA"] * 10))
        for key in ("id", "name", "category", "description", "kind", "source", "trust_anchor", "packages", "size_hint", "risk", "homepage", "installed"):
            self.assertIn(key, rows["outil"])

    def test_names(self):
        self.ask("module", "info", "absent", code=1)
        for name in ("../x", "A", "", "a/b"):
            self.ask("module", "info", name, code=2)
        self.ask("module", "info", "casse", code=1)

    def test_docs_are_explained(self):
        self.assertEqual(self.ask("module", "install", "guide")["steps"], ["Un", "Deux"])
        self.assertIn("2. Deux", self.noctis("module", "install", "guide")[1])

    def test_confirmation_is_required(self):
        with mock.patch("sys.stdin", open(os.devnull)) as stdin:
            code, _, err = self.noctis("module", "install", "outil")
            stdin.close()
        self.assertEqual(code, 2)
        self.assertIn("Source    : s", err)
        self.assertEqual(self.calls("helper-module"), [])

    def test_system_module(self):
        with mock.patch("os.geteuid", return_value=0):
            self.helper("module", {"ok": True, "reboot_required": True})
            self.program("rpm", "echo bash")
            self.assertIn("malgré", self.ask("module", "install", "outil", code=1)["error"])
            self.program("rpm", "echo outil")
            self.assertTrue(self.ask("module", "install", "outil")["reboot_required"])
        self.assertEqual(self.calls("helper-module"), ["install outil", "install outil"])

    def test_flatpak_never_uses_the_helper(self):
        self.ordinary_user()
        reference = self.share / "keys/modules/flathub.flatpakrepo"
        marker = self.root / "installed"
        self.borrow("touch")
        self.program("flatpak", f'case "$1" in install) touch "{marker}" ;; list) [ -e "{marker}" ] && echo org.example.Appli ;; esac; true')
        self.assertIn("Flathub", self.ask("module", "install", "appli", code=1)["error"])
        reference.parent.mkdir(parents=True)
        reference.write_text("")
        self.assertTrue(self.ask("module", "install", "appli")["installed"])
        self.assertIn("install --user --noninteractive -y flathub org.example.Appli", self.calls("flatpak"))
        self.assertTrue(all("--user" in line for line in self.calls("flatpak") if not line.startswith("list")))

    def test_pipx_needs_its_lock(self):
        self.ordinary_user()
        self.program("pipx", "true")
        self.add("python", "pipx", ["paquet"], lock="../../../../etc/passwd")
        self.assertIn("Verrou", self.ask("module", "install", "python", code=1)["error"])
        self.add("python", "pipx", ["--index-url=https://evil"], lock="locks/pylock.essai.toml")
        self.ask("module", "install", "python", code=1)
        self.assertEqual(self.calls("pipx"), [])

    def test_conflicts(self):
        self.add("autre", "dnf", ["autre"], conflicts=["outil"])
        self.program("rpm", "echo outil")
        self.assertIn("incompatible", self.ask("module", "install", "autre", code=1)["error"])

    def test_summary_warns(self):
        self.assertIn("pas publié par les auteurs", catalog.summary(catalog.info("appli")))


class Units(unittest.TestCase):
    def test_sizes(self):
        self.assertEqual([util.human_size(value) for value in (12, 2048, 3 * 1024 ** 3)], ["12 o", "2.0 Kio", "3.0 Gio"])
