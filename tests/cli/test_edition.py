"""noctis edition: the command and what it does to the account.    python3 -B -m unittest tests/cli/test_edition.py"""
import json

from support import Case

from noctis import edition, state


class Edition(Case):
    def setUp(self):
        super().setUp()
        self.ordinary_user()
        self.program("pkexec", 'exec "$@"')
        self.helper("system", {"ok": True, "edition": "lite", "previous": "standard", "warnings": [], "reboot_required": True})

    def installed(self, identifier):
        (self.prefix / "etc/noctis/edition.conf").write_text(f"# x\nEDITION={identifier}\n")

    def memory(self, kib):
        (self.prefix / "proc").mkdir(exist_ok=True)
        (self.prefix / "proc/meminfo").write_text(f"MemTotal:       {kib} kB\nMemFree: 1 kB\n")

    def test_list_advises_by_memory(self):
        for kib, advised in ((3_900_000, "lite"), (16_000_000, "standard")):
            self.memory(kib)
            answer = self.ask("edition", "list")
            self.assertEqual((answer["advised"], answer["current"]), (advised, "standard"))
            self.assertEqual([row["id"] for row in answer["editions"]], ["standard", "lite"])

    def test_current_ignores_an_unknown_name(self):
        self.installed("../../etc")
        self.assertEqual(self.ask("edition", "current")["id"], "standard")
        self.installed("lite")
        self.assertEqual((self.ask("edition", "current")["id"], self.ask("status")["edition"]), ("lite", "lite"))

    def test_apply_changes_the_profile_and_gives_it_back(self):
        self.ask("profile", "apply", "mono")
        answer = self.ask("edition", "apply", "lite")
        self.assertEqual((answer["profile"], answer["reboot_required"]), ("performance", True))
        self.assertEqual(self.ask("edition", "apply", "lite")["profile"], "performance", "a second time changes nothing")
        self.assertEqual(self.ask("edition", "apply", "standard")["profile"], "mono")
        self.assertNotIn("profile_before_edition", state.load())

    def test_a_profile_chosen_in_lite_stays(self):
        self.ask("profile", "apply", "mono")
        self.ask("edition", "apply", "lite")
        self.ask("profile", "apply", "minimal-dark")
        self.assertEqual(self.ask("edition", "apply", "standard")["profile"], "minimal-dark")

    def test_refusal_leaves_the_account_alone(self):
        self.ask("profile", "apply", "mono")
        self.helper("system", {"ok": False, "error": "refusé par le test"}, 1)
        self.assertEqual(self.ask("edition", "apply", "lite", code=1)["error"], "refusé par le test")
        self.assertEqual(self.ask("profile", "current")["id"], "mono")

    def test_shipped_definitions(self):
        for identifier in edition.ORDER:
            document = json.loads((self.share / f"editions/{identifier}.json").read_text("utf-8"))
            self.assertTrue((self.share / f"profiles/graphics/{document['graphics_profile']}.json").is_file())
