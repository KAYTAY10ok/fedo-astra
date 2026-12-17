"""Generated files: atomic activation, verification, rollback, reset."""
import errno
import json
import os
import time
from unittest import mock

from support import PNG, REPOSITORY, Case

from noctis import engine, hypr, profiles, state, util

# Accepts or refuses like "Hyprland --verify-config": the word of $VERDICT decides.
VERIFY = r"""
for last; do :; done
[ -f "$(dirname "$last")/../noctis/generated/hypr/profile.lua" ] || exit 9
echo "Config parsing result:"
if grep -q 'rounding = 13' "$(dirname "$last")/../noctis/generated/hypr/profile.lua"; then
  echo "$last:1: field 'rounding' refused"; echo "stack traceback:"; exit 1
fi
echo "config ok"
"""


class Activation(Case):
    def setUp(self):
        super().setUp()
        self.ask("profile", "apply", "cinematic")

    def test_everything_is_generated(self):
        for name in ("hypr/profile.lua", "hypr/colors.lua", "shell/state.json", "theme/colors.json", "theme/kitty.conf", "theme/gtk.css"):
            self.assertTrue((self.generated / name).is_file(), name)
        self.assertEqual(json.loads((self.generated / "shell/state.json").read_text()), profiles.resolve("cinematic"))
        self.assertFalse([file for file in self.config.rglob(".*") if file.is_file()], "no temporary file may stay")

    def test_applying_again_changes_nothing(self):
        self.assertEqual(self.ask("profile", "apply", "cinematic")["changed"], [])
        self.assertEqual(engine.points(), [])

    def test_unknown_profile_changes_nothing(self):
        before = self.tree(self.config)
        self.ask("profile", "apply", "absent", code=1)
        self.assertEqual(self.tree(self.config), before)

    def test_rollback_returns_to_the_previous_files(self):
        before, saved = self.tree(), state.load()
        self.assertTrue(self.ask("profile", "apply", "minimal-light")["rollback"])
        self.assertNotEqual(self.tree(), before)
        self.assertEqual(self.ask("profile", "rollback")["id"], "cinematic")
        self.assertEqual(self.tree(), before)
        self.assertEqual(state.load(), saved)
        self.assertIn("Aucun", self.ask("profile", "rollback", code=1)["error"])

    def test_rollback_goes_back_several_steps(self):
        for identifier in ("mono", "dev", "performance"):
            self.ask("profile", "apply", identifier)
        self.assertEqual([self.ask("profile", "rollback")["id"] for _ in range(3)], ["dev", "mono", "cinematic"])

    def test_rollback_to_a_named_point_refuses_paths(self):
        self.ask("profile", "apply", "mono")
        for point in ("../rollback", "absent", ".x", "a/b"):
            self.ask("profile", "rollback", point, code=1)

    def test_a_copy_keeps_the_chosen_colours(self):
        self.ask("profile", "apply", "mono")
        self.ask("theme", "set-scheme", "light")
        self.ask("profile", "new", "copie", "--from", "mono")
        self.ask("profile", "apply", "copie")
        self.assertEqual(self.ask("theme", "show")["scheme"], "light")

    def test_rollback_restores_an_edited_profile(self):
        self.ask("profile", "new", "perso", "--from", "mono")
        self.ask("profile", "apply", "perso")
        before = profiles.resolve("perso")
        self.ask("profile", "set", "perso", "hyprland.rounding", "33")
        self.ask("profile", "rollback")
        self.assertEqual(profiles.resolve("perso"), before)
        self.ask("profile", "apply", "perso")
        self.assertNotIn("rounding = 33", (self.generated / "hypr/profile.lua").read_text())

    def test_rollback_restores_a_deleted_profile(self):
        self.ask("profile", "new", "perso", "--from", "mono")
        self.ask("profile", "apply", "perso")
        self.ask("profile", "apply", "dev")
        self.ask("profile", "delete", "perso")
        self.assertEqual(self.ask("profile", "rollback")["id"], "perso")
        self.assertEqual(profiles.resolve("perso")["name"], "Cyberpunk monochrome (copie)")

    def test_rollback_keeps_what_is_not_a_look(self):
        self.ask("profile", "apply", "mono")
        self.ask("welcome", "done")
        self.ask("profile", "rollback")
        self.assertTrue(self.ask("welcome", "status")["done"])

    def test_only_ten_points_are_kept(self):
        for index in range(13):
            self.ask("profile", "apply", ("mono", "dev")[index % 2])
        self.assertEqual(len(engine.points()), engine.KEEP)
        self.assertEqual(len([item for item in os.listdir(self.home / ".local/state/noctis/rollback")]), engine.KEEP)

    def test_points_follow_their_order_when_the_clock_goes_back(self):
        def zone(name):
            os.environ["TZ"] = name
            time.tzset()
        self.addCleanup(time.tzset)
        self.addCleanup(os.environ.pop, "TZ", None)
        zone("UTC-14")
        for index in range(engine.KEEP):
            self.ask("profile", "apply", ("mono", "dev")[index % 2])
        zone("UTC+12")
        self.ask("profile", "apply", "mono")
        point = self.ask("profile", "apply", "performance")["rollback"]
        self.assertTrue((self.home / ".local/state/noctis/rollback" / point).is_dir())
        self.assertEqual(self.ask("profile", "rollback")["id"], "mono")

    def test_a_failed_copy_leaves_nothing_behind(self):
        rollback = self.home / ".local/state/noctis/rollback"
        (rollback / ".20200101-000000.partial").mkdir(parents=True)
        before = self.tree()
        with mock.patch("shutil.copytree", side_effect=OSError(errno.ENOSPC, "No space left on device")):
            for _ in range(3):
                self.ask("profile", "apply", "dev", code=1)
        self.assertEqual([item.name for item in rollback.iterdir() if item.name.startswith(".")], [])
        self.assertEqual(self.tree(), before)
        self.ask("profile", "apply", "dev")
        self.assertEqual([item.name for item in rollback.iterdir() if item.name.startswith(".")], [])

    def test_repeated_edits_share_one_point(self):
        for accent in ("#ff8800", "#ff8811", "#ff8822", "#ff8833"):
            self.ask("theme", "set-accent", accent)
        self.assertEqual([point["reason"] for point in engine.points()], ["theme set-accent"])
        self.ask("profile", "rollback")
        self.assertEqual(state.load()["theme"], {})

    def test_damaged_state_is_not_fatal(self):
        for text in ("{", "[]", '{"theme": 3, "wallpaper": {"choices": []}, "graphics_profile": 7}'):
            state.path().write_text(text)
            self.assertEqual(self.ask("profile", "current")["id"], "cinematic")

    def test_damaged_state_comes_back_from_the_newest_point(self):
        self.ask("profile", "apply", "mono")
        self.ask("theme", "set-accent", "#ff3030")
        self.ask("profile", "apply", "dev")
        damaged = state.path().read_text() + ","
        state.path().write_text(damaged)
        answer = self.ask("session", "prepare")
        self.assertEqual((answer["profile"], answer["first"]), ("mono", False))
        self.assertEqual(state.load()["theme"]["mono"]["accent"], "#ff3030")
        aside = list(self.config.glob("state.json.damaged-*"))
        self.assertEqual([file.read_text() for file in aside], [damaged])

    def test_default_comes_from_the_installer(self):
        state.path().unlink()
        (self.prefix / "etc/noctis/defaults.json").write_text('{"graphics_profile": "dev"}')
        self.assertEqual(self.ask("session", "prepare")["profile"], "dev")
        self.assertEqual(state.load()["graphics_profile"], "dev")


class Verification(Case):
    def setUp(self):
        super().setUp()
        self.ordinary_user()
        self.program("Hyprland", VERIFY)
        self.borrow("dirname", "grep")

    def test_accepted(self):
        self.assertTrue(self.ask("profile", "apply", "mono")["verified"])

    def test_refused_configuration_leaves_everything_in_place(self):
        self.ask("profile", "new", "perso", "--from", "mono")
        self.ask("profile", "apply", "perso")
        before, document = self.tree(), (self.config / "profiles/perso.json").read_text()
        answer = self.ask("profile", "set", "perso", "hyprland.rounding", "13", code=1)
        self.assertIn("refusée", answer["error"])
        self.assertIn("refused", answer["errors"][0])
        self.assertEqual(self.tree(), before)
        self.assertEqual((self.config / "profiles/perso.json").read_text(), document)

    def test_validate(self):
        self.ask("profile", "apply", "mono")
        (self.home / ".config/hypr").mkdir(parents=True)
        (self.home / ".config/hypr/hyprland.lua").write_text("")
        self.assertTrue(self.ask("config", "validate")["hyprland_checked"])
        self.write_profile("casse", hyprland={"rounding": 400})
        answer = self.ask("config", "validate", code=1)
        self.assertFalse(answer["valid"])
        self.assertIn("casse", answer["errors"][0])

    def test_live_error_brings_the_previous_state_back(self):
        self.ask("profile", "apply", "mono")
        before = self.tree()
        answers = iter([[], ["profile.lua: broken"]])
        with mock.patch.object(hypr, "running", return_value=True), mock.patch.object(hypr, "reload", return_value=True), \
                mock.patch.object(hypr, "config_errors", side_effect=lambda: next(answers)), mock.patch.object(hypr, "query", return_value=[]):
            self.assertIn("broken", self.ask("profile", "apply", "dev", code=1)["error"])
        self.assertEqual(self.tree(), before)
        self.assertEqual(state.current_profile(), "mono")


    def test_live_error_after_a_repeated_edit_brings_the_previous_state_back(self):
        self.ask("profile", "new", "perso", "--from", "mono")
        self.ask("profile", "apply", "perso")
        self.ask("profile", "set", "perso", "hyprland.rounding", "3")
        before, document = self.tree(), (self.config / "profiles/perso.json").read_text()
        answers = iter([[], ["profile.lua: broken"]])
        with mock.patch.object(hypr, "running", return_value=True), mock.patch.object(hypr, "reload", return_value=True), \
                mock.patch.object(hypr, "config_errors", side_effect=lambda: next(answers, [])), mock.patch.object(hypr, "query", return_value=[]):
            self.assertIn("broken", self.ask("profile", "set", "perso", "hyprland.rounding", "4", code=1)["error"])
        self.assertEqual(self.tree(), before)
        self.assertEqual((self.config / "profiles/perso.json").read_text(), document)

    def test_mistakes_of_the_user_file_do_not_block_a_profile(self):
        self.ask("profile", "apply", "mono")
        answers = iter([[], ["/home/a/.config/hypr/user.lua:25: boom\nstack traceback:\n/usr/share/noctis/hypr/init.lua:50: x"]])
        with mock.patch.object(hypr, "running", return_value=True), mock.patch.object(hypr, "reload", return_value=True), \
                mock.patch.object(hypr, "config_errors", side_effect=lambda: next(answers)), mock.patch.object(hypr, "query", return_value=[]):
            self.assertIn("user.lua:25: boom", " ".join(self.ask("profile", "apply", "dev")["warnings"]))
        self.assertEqual(state.current_profile(), "dev")


class Files(Case):
    def test_atomic_write_keeps_the_old_file_on_failure(self):
        target = self.root / "f"
        util.write_atomic(target, "one")
        self.assertEqual(target.stat().st_mode & 0o777, 0o600)
        with mock.patch("os.replace", side_effect=OSError("full")), self.assertRaises(OSError):
            util.write_atomic(target, "two")
        self.assertEqual(target.read_text(), "one")
        self.assertEqual([item.name for item in self.root.iterdir() if item.name.startswith(".f")], [])

    def test_lock_refuses_to_wait_for_ever(self):
        from noctis.errors import NoctisError
        with util.lock("x"), self.assertRaises(NoctisError), util.lock("x", timeout=0.1):
            pass


class Reset(Case):
    def setUp(self):
        super().setUp()
        skeleton = self.prefix / "etc/skel/.config"
        for name in ("hypr/hyprland.lua", "hypr/user.lua", "kitty/kitty.conf"):
            (skeleton / name).parent.mkdir(parents=True, exist_ok=True)
            (skeleton / name).write_bytes((REPOSITORY / "desktop/skel/.config" / name).read_bytes())
            (self.home / ".config" / name).parent.mkdir(parents=True, exist_ok=True)
            (self.home / ".config" / name).write_text("mine")

    def test_the_file_of_the_user_is_never_touched(self):
        self.ask("config", "reset", "hypr")
        self.assertEqual((self.home / ".config/hypr/user.lua").read_text(), "mine")
        self.assertNotEqual((self.home / ".config/hypr/hyprland.lua").read_text(), "mine")
        self.assertEqual((self.home / ".config/kitty/kitty.conf").read_text(), "mine")

    def test_reset_can_be_undone(self):
        answer = self.ask("config", "reset", "hypr")
        self.ask("backup", "restore-config", answer["previous"])
        self.assertEqual((self.home / ".config/hypr/hyprland.lua").read_text(), "mine")

    def test_reset_all(self):
        self.ask("theme", "set-accent", "#ff8800")
        self.ask("profile", "apply", "dev")
        answer = self.ask("config", "reset", "all")
        self.assertEqual((state.current_profile(), state.load()["theme"]), ("cinematic", {}))
        self.assertEqual((self.home / ".config/hypr/user.lua").read_text(), "mine")
        copies = list((self.home / ".local/state/noctis/backups").glob("reset-kitty-*/kitty/kitty.conf"))
        self.assertTrue(answer["copies"])
        self.assertEqual([copy.read_text() for copy in copies], ["mine"])

    def test_resetting_twice_keeps_the_files_of_the_user(self):
        first = self.ask("config", "reset", "kitty")["copies"]
        self.assertEqual(self.ask("config", "reset", "kitty")["copies"], [], "nothing but defaults to keep")
        (self.home / ".config/kitty/kitty.conf").write_text("second")
        second = self.ask("config", "reset", "kitty")["copies"]
        self.assertNotEqual(first, second)
        folder = self.home / ".local/state/noctis/backups"
        self.assertEqual(sorted(file.read_text() for file in folder.glob("reset-kitty-*/kitty/kitty.conf")), ["mine", "second"])

    def test_unknown_component(self):
        self.ask("config", "reset", "absent", code=2)


class Wallpaper(Case):
    def add(self, name, data=PNG):
        file = self.config / "wallpapers" / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)
        return file

    def test_choice_and_rollback(self):
        self.ask("session", "prepare")
        mine = self.add("mien.png")
        self.assertEqual(self.ask("wallpaper", "set", mine)["current"], str(mine))
        self.assertIn(str(mine), (self.generated / "theme/hyprlock.conf").read_text())
        self.ask("profile", "rollback")
        self.assertEqual(self.ask("wallpaper", "status")["current"], str(self.wallpaper))

    def test_other_profile_and_monitor(self):
        mine = self.add("mien.png")
        self.ask("wallpaper", "set", mine, "--profile", "dev", "--monitor", "DP-1")
        self.assertEqual(state.load()["wallpaper"]["choices"], {"dev": {"DP-1": str(mine)}})
        self.ask("wallpaper", "set", mine, "--monitor", "DP-1; x", code=2)
        self.ask("wallpaper", "set", mine, "--profile", "absent", code=1)

    def test_files_are_judged_by_content(self):
        self.ask("wallpaper", "set", self.add("texte.png", b"hello"), code=1)
        self.ask("wallpaper", "set", self.root / "absent.png", code=1)
        self.assertEqual([row["name"] for row in self.ask("wallpaper", "list")["wallpapers"]], ["noctis test"])

    def test_names_with_control_characters_are_never_used(self):
        self.ask("session", "prepare")
        hostile = self.add("nuit\nlabel {\n text = cmd[update:1000] x\n}\n$x = .png")
        self.assertEqual([row["name"] for row in self.ask("wallpaper", "list")["wallpapers"]], ["noctis test"])
        self.ask("wallpaper", "set", hostile, code=1)
        self.assertEqual(self.ask("wallpaper", "next")["current"], str(self.wallpaper))
        document = state.load()
        document["wallpaper"]["choices"]["cinematic"] = {"*": str(hostile)}
        state.save(document)
        self.ask("profile", "apply", "cinematic")
        self.assertNotIn("cmd[", (self.generated / "theme/hyprlock.conf").read_text())

    def test_next_goes_round(self):
        second = self.add("a.png")
        self.assertEqual([self.ask("wallpaper", "next")["current"] for _ in range(3)], [str(second), str(self.wallpaper), str(second)])

    def test_settings(self):
        self.assertEqual(self.ask("wallpaper", "settings")["pause_on_battery"], True)
        answer = self.ask("wallpaper", "settings", "--slideshow", "15", "--pause-on-battery", "off")
        self.assertEqual((answer["slideshow_minutes"], answer["pause_on_battery"]), (15, False))
        self.ask("wallpaper", "settings", "--slideshow", "-4", code=2)
        self.ask("wallpaper", "settings", "--slideshow", "x", code=2)
