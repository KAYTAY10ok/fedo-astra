"""Profiles: schema, inheritance, editing, import and export."""
import json
import unittest

from support import Case

from noctis import profiles, schema
from noctis.errors import NoctisError, UsageError


def valid(**fields):
    return {"schema": 1, "id": "essai", "name": "Essai", **fields}


class Schema(unittest.TestCase):
    def refuse(self, document, *words):
        errors = schema.validate(document)
        self.assertTrue(errors, f"accepted: {document}")
        for word in words:
            self.assertIn(word, " | ".join(errors))

    def test_accepts_the_minimum(self):
        self.assertEqual(schema.validate(valid()), [])

    def test_mandatory_keys(self):
        for key in ("schema", "id", "name"):
            document = valid()
            del document[key]
            self.refuse(document, key)
        self.refuse([], "objet")

    def test_unknown_keys_are_refused_at_every_level(self):
        self.refuse(valid(exec="rm"), "exec")
        self.refuse(valid(hyprland={"exec_once": "x"}), "hyprland.exec_once")
        self.refuse(valid(hyprland={"blur": {"shader": "x"}}), "hyprland.blur.shader")

    def test_types_and_ranges(self):
        for hyprland in ({"rounding": 41}, {"rounding": -1}, {"rounding": 1.5}, {"rounding": True}, {"rounding": "8"}, {"active_opacity": 0.1},
                         {"layout": "grid"}, {"layout": ["dwindle"]}, {"animations": "../x"}, {"dim_inactive": 1}, {"blur": {"variant": "none"}}):
            self.refuse(valid(hyprland=hyprland), "hyprland.")
        self.assertEqual(schema.validate(valid(hyprland={"blur": {"variant": "frost", "passes": 3}})), [])

    def test_identifiers_cannot_leave_the_directory(self):
        for identifier in ("../evil", "a/b", "", ".hidden", "Majuscule", "é", "a" * 49, "a\n"):
            self.refuse(valid(id=identifier), "id")

    def test_text_without_control_characters(self):
        self.refuse(valid(name="a\x1b[31m"), "name")
        self.refuse(valid(session={"autostart": ["a\nb"]}), "session.autostart[0]")
        self.refuse(valid(name=""), "name")

    def test_widget_options_are_plain_data(self):
        widget = {"id": "clock-big", "config": {"format": "HH:mm", "colors": ["#fff"], "nested": {"on": True}}}
        self.assertEqual(schema.validate(valid(shell={"widgets": [widget]})), [])
        self.refuse(valid(shell={"widgets": [{"enabled": True}]}), "widgets[0].id")
        self.refuse(valid(shell={"widgets": [{"id": "a", "config": {"bad key": 1}}]}), "config")
        self.refuse(valid(shell={"widgets": [{"id": "a", "config": {"a": {"b": {"c": {"d": 1}}}}}]}), "config")

    def test_parser_refuses_ambiguous_json(self):
        for text in ('{"a": 1, "a": 2}', '{"a": NaN}', '{"a": Infinity}', "{", "[" * 200000):
            with self.assertRaises(ValueError):
                schema.parse(text)


class Inheritance(Case):
    def test_merge(self):
        base = {"a": {"x": 1, "y": [1, 2]}, "b": 1}
        result = profiles.merge(base, {"a": {"y": [3], "z": None}, "c": {"d": 1}})
        self.assertEqual(result, {"a": {"x": 1, "y": [3], "z": None}, "b": 1, "c": {"d": 1}})
        result["a"]["y"].append(4)
        self.assertEqual(base["a"]["y"], [1, 2], "the parent must not be modified")

    def test_shipped_profiles_resolve(self):
        self.assertEqual(profiles.builtin_ids(), list(profiles.ORDER))
        for identifier in profiles.ORDER:
            self.assertEqual(profiles.resolve(identifier)["id"], identifier)

    def test_user_profile_extends_a_builtin(self):
        self.write_profile("perso", extends="mono", hyprland={"rounding": 3})
        resolved, parent = profiles.resolve("perso"), profiles.resolve("mono")
        self.assertEqual(resolved["hyprland"]["rounding"], 3)
        self.assertEqual(resolved["hyprland"]["layout"], parent["hyprland"]["layout"])
        self.assertEqual(resolved["extends"], "mono")
        self.assertNotIn("description", resolved)

    def test_cycles_and_missing_parents(self):
        self.write_profile("un", extends="deux")
        self.write_profile("deux", extends="un")
        with self.assertRaisesRegex(NoctisError, "circulaire"):
            profiles.resolve("un")
        self.write_profile("trois", extends="absent")
        with self.assertRaisesRegex(NoctisError, "inconnu"):
            profiles.resolve("trois")

    def test_builtin_profiles_cannot_be_shadowed(self):
        self.write_profile("mono", hyprland={"rounding": 40})
        self.assertNotIn("mono", profiles.user_ids())
        self.assertNotEqual(profiles.resolve("mono").get("hyprland", {}).get("rounding"), 40)

    def test_name_of_the_file_must_match(self):
        self.write_profile("perso")
        (self.config / "profiles/perso.json").rename(self.config / "profiles/autre.json")
        with self.assertRaisesRegex(NoctisError, "nom du fichier"):
            profiles.resolve("autre")


class Commands(Case):
    def test_list_shows_damaged_profiles_without_failing(self):
        (self.config / "profiles").mkdir(parents=True)
        (self.config / "profiles/casse.json").write_text("{")
        rows = {row["id"]: row for row in self.ask("profile", "list")["profiles"]}
        self.assertFalse(rows["casse"]["valid"])
        self.assertTrue(rows["mono"]["builtin"])

    def test_create_and_delete(self):
        self.ask("profile", "new", "perso", "--from", "dev", "--name", "Le mien")
        self.assertEqual(profiles.resolve("perso")["name"], "Le mien")
        self.assertEqual(profiles.resolve("perso")["hyprland"], profiles.resolve("dev")["hyprland"])
        self.ask("profile", "new", "perso", "--from", "dev", code=1)
        self.ask("profile", "new", "mono", "--from", "dev", code=1)
        self.ask("profile", "new", "../x", "--from", "dev", code=2)
        self.ask("profile", "new", "fin", "--from", "perso", "--extend")
        self.assertIn("dépend", self.ask("profile", "delete", "perso", code=1)["error"])
        self.ask("profile", "delete", "fin")
        self.ask("profile", "delete", "perso")
        self.ask("profile", "delete", "mono", code=1)

    def test_the_active_profile_cannot_be_deleted(self):
        self.ask("profile", "new", "perso", "--from", "mono")
        self.ask("profile", "apply", "perso")
        self.assertIn("actif", self.ask("profile", "delete", "perso", code=1)["error"])

    def test_set_changes_and_applies(self):
        self.ask("profile", "new", "perso", "--from", "mono")
        self.ask("profile", "apply", "perso")
        answer = self.ask("profile", "set", "perso", "hyprland.rounding", "21", "theme.scheme", "light", "shell.bar.position", '"left"')
        self.assertTrue(answer["applied"])
        self.assertIn("rounding = 21", (self.generated / "hypr/profile.lua").read_text())
        self.assertEqual(json.loads((self.generated / "shell/state.json").read_text())["shell"]["bar"]["position"], "left")
        self.assertEqual(json.loads((self.generated / "theme/colors.json").read_text())["scheme"], "light")

    def test_set_refuses_bad_values_and_keeps_the_file(self):
        self.ask("profile", "new", "perso", "--from", "mono")
        before = (self.config / "profiles/perso.json").read_text()
        for where, value in (("hyprland.rounding", "900"), ("hyprland.exec", '"x"'), ("id", '"x"'), ("a..b", "1"), ("extends", '"perso"'), ("name.x", "1")):
            self.assertIn(self.noctis("profile", "set", "perso", where, value)[0], (1, 2), where)
            self.assertEqual((self.config / "profiles/perso.json").read_text(), before, where)
        self.ask("profile", "set", "perso", "hyprland.rounding", code=2)
        self.ask("profile", "set", "mono", "hyprland.rounding", "3", code=1)

    def test_set_null_returns_to_the_parent(self):
        self.write_profile("perso", extends="mono", hyprland={"rounding": 3})
        self.ask("profile", "set", "perso", "hyprland.rounding", "null")
        self.assertEqual(profiles.resolve("perso")["hyprland"].get("rounding"), profiles.resolve("mono")["hyprland"].get("rounding"))

    def test_rename(self):
        self.ask("profile", "new", "perso", "--from", "mono")
        self.assertEqual(self.ask("profile", "rename", "perso", "  Nuit   d'été ")["name"], "Nuit d'été")
        self.ask("profile", "rename", "perso", "", code=2)


class Exchange(Case):
    def write(self, document, name="recu.noctisprofile"):
        file = self.root / name
        file.write_text(document if isinstance(document, str) else json.dumps(document), "utf-8")
        return file

    def test_round_trip(self):
        self.write_profile("perso", extends="mono", hyprland={"rounding": 3})
        path = self.ask("profile", "export", "perso", self.root / "sortie")["path"]
        self.assertTrue(path.endswith(".noctisprofile"))
        with open(path, encoding="utf-8") as handle:
            self.assertIsNone(json.load(handle)["extends"])
        self.ask("profile", "delete", "perso")
        self.assertEqual(self.ask("profile", "import", path)["id"], "perso")
        self.assertEqual(profiles.resolve("perso")["hyprland"]["rounding"], 3)
        self.ask("profile", "import", path, code=1)
        self.ask("profile", "import", path, "--force")

    def test_programs_are_removed(self):
        file = self.write(valid(session={"autostart": ["xterm -e something"]}, shell={"widgets": [
            {"id": "clock-big", "config": {"command": "x", "format": "HH:mm", "more": {"onClick": "y", "size": 3}}}]}))
        answer = self.ask("profile", "import", file)
        self.assertEqual(sorted(answer["removed"]), ["session.autostart", "shell.widgets[0].config.command", "shell.widgets[0].config.more.onClick"])
        self.assertTrue(answer["warnings"])
        stored = json.loads((self.config / "profiles/essai.json").read_text())
        self.assertEqual(stored["session"]["autostart"], [])
        self.assertEqual(stored["shell"]["widgets"][0]["config"], {"format": "HH:mm", "more": {"size": 3}})

    def test_programs_stay_when_asked(self):
        file = self.write(valid(session={"autostart": ["kitty"]}))
        self.assertEqual(self.ask("profile", "import", file, "--allow-autostart")["removed"], [])
        self.assertEqual(profiles.resolve("essai")["session"]["autostart"], ["kitty"])

    def test_hostile_files_are_refused(self):
        def stored():
            return self.tree(self.config / "profiles") if (self.config / "profiles").exists() else {}
        for document in (valid(id="../../.bashrc"), valid(id="/etc/x"), valid(id="mono"), valid(evil=1), valid(extends="essai"),
                         valid(extends="absent"), valid(extends="../x"), valid(hyprland={"layout": 'dwindle", exec="x'}), "{", "[]", "null",
                         '{"schema":1,"id":"a","id":"b","name":"x"}', json.dumps(valid(description="x" * 300000))):
            self.assertIn(self.noctis("profile", "import", self.write(document), "--json")[0], (1, 2), str(document)[:80])
        self.assertEqual(stored(), {})
        self.ask("profile", "import", self.root / "absent", code=1)

    def test_a_refused_forced_import_keeps_the_profile_it_would_replace(self):
        self.write_profile("a", hyprland={"rounding": 3})
        self.write_profile("b", extends="a")
        before = (self.config / "profiles/a.json").read_bytes()
        self.assertIn("circulaire", self.ask("profile", "import", self.write(valid(id="a", extends="b")), "--force", code=1)["error"])
        self.assertEqual((self.config / "profiles/a.json").read_bytes(), before)
        self.assertEqual(profiles.resolve("b")["hyprland"]["rounding"], 3)

    def test_missing_wallpaper_is_only_a_warning(self):
        answer = self.ask("profile", "import", self.write(valid(wallpaper={"path": "/home/autre/photo.png", "fps_limit": 24})))
        self.assertIn("Fond", answer["warnings"][0])
        self.assertEqual(profiles.read("essai")["wallpaper"], {"fps_limit": 24})

    def test_import_under_another_name(self):
        self.assertEqual(self.ask("profile", "import", self.write(valid(id="mono")), "--id", "mono-ami")["id"], "mono-ami")
        with self.assertRaises(UsageError):
            profiles.check_id("mono ami")
