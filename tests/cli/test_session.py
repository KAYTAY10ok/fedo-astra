"""Session start, terminal layouts, animated wallpapers and configuration archives."""
import io
import itertools
import json
import os
import tarfile
import unittest
import warnings
from unittest import mock

from support import GIF, MP4, PNG, REPOSITORY, Case

from noctis import backup, hypr, media, paths, session, state, util, wallpaper, wallpaperd
from noctis.errors import BusyError, NoctisError


class Boot(Case):
    def cmdline(self, text):
        file = self.prefix / "proc/cmdline"
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)

    def test_profile_of_the_boot_menu_lasts_one_boot(self):
        self.ask("profile", "apply", "mono")
        self.cmdline("ro quiet noctis.profile=performance rhgb")
        self.assertEqual(self.ask("session", "prepare")["profile"], "performance")
        self.assertEqual(self.ask("session", "prepare")["profile"], "performance", "a second session of the same boot")
        self.cmdline("ro quiet")
        self.assertEqual(self.ask("session", "prepare")["profile"], "mono")
        self.assertNotIn("profile_before_boot", state.load())

    def test_choosing_a_profile_during_such_a_boot_wins(self):
        self.ask("profile", "apply", "mono")
        self.cmdline("noctis.profile=performance")
        self.ask("session", "prepare")
        self.ask("profile", "apply", "dev")
        self.cmdline("")
        self.assertEqual(self.ask("session", "prepare")["profile"], "dev")

    def test_only_known_profiles_are_accepted(self):
        for value in ("absent", "../x", ""):
            self.cmdline(f"noctis.profile={value}")
            self.assertIsNone(session.boot_profile())

    def test_a_damaged_profile_never_prevents_the_login(self):
        self.ask("profile", "new", "perso", "--from", "mono")
        self.ask("profile", "apply", "perso")
        (self.config / "profiles/perso.json").write_text("{")
        answer = self.ask("session", "prepare")
        self.assertEqual(answer["profile"], "cinematic")
        self.assertIn("perso", answer["warnings"][0])

    def test_welcome(self):
        self.assertFalse(self.ask("welcome", "status")["done"])
        self.assertTrue(self.ask("welcome", "done")["done"])
        self.ask("config", "reset", "theme")
        self.assertTrue(self.ask("welcome", "status")["done"])
        self.assertFalse(self.ask("welcome", "reset")["done"])


class Compositor:
    """Stands in for Hyprland: a program that starts opens its window at once."""

    def __init__(self, layout="dwindle"):
        self.layout, self.windows, self.dispatched, self.addresses = layout, [], [], itertools.count(1)

    def query(self, name):
        return {"clients": self.windows, "activeworkspace": {"tiledLayout": self.layout}, "monitors": []}.get(name)

    def dispatch(self, code):
        self.dispatched.append(code)
        if "window.close" in code:
            self.windows = [item for item in self.windows if item["address"] not in code]
        return True

    def placements(self):
        """What was asked of the layout: (parent, side) then the window placed there."""
        return [code for code in self.dispatched if "preselect" in code or "float" in code or "splitratio" in code]

    def spawn(self, command, **_):
        self.windows.append({"class": f"noctis-tile-{command[-1]}", "address": f"0x{next(self.addresses):x}", "mapped": True, "workspace": {"id": 1}})


class Tiles(Case):
    def setUp(self):
        super().setUp()
        self.desk = Compositor()
        self.programs = []

        def spawn(command, **options):
            if str(command[0]).endswith("noctis-tile"):
                self.desk.spawn(command)
            else:
                self.programs.append(command)
        for target, name, value in ((hypr, "query", self.desk.query), (hypr, "dispatch", self.desk.dispatch), (hypr, "running", lambda: True),
                                    (util, "spawn", spawn), (session, "OPEN_TIMEOUT", 0.2)):
            patcher = mock.patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        os.environ["HYPRLAND_INSTANCE_SIGNATURE"] = "abc/../def"

    def classes(self):
        return [item["class"] for item in self.desk.windows]

    def test_shipped_presets_are_valid(self):
        for file in (self.share / "hypr/sessions").glob("*.json"):
            self.assertIsNotNone(session.preset(file.stem), file.stem)
        for identifier in (None, "", "absent", "../x"):
            self.assertIsNone(session.preset(identifier))

    def test_profiles_ask_for_presets_that_exist(self):
        from noctis import profiles
        for identifier in profiles.builtin_ids():
            wanted = (profiles.resolve(identifier).get("session") or {}).get("layout_preset")
            self.assertTrue(wanted is None or session.preset(wanted), f"{identifier}: {wanted}")

    def test_invalid_presets_are_refused(self):
        tile = {"id": "a", "class": "noctis-tile-a", "command": ["x"]}
        for tiles in ([{**tile, "class": "firefox"}], [{**tile, "class": 'noctis-tile-a" })'}], [{**tile, "command": "rm"}], [{**tile, "command": []}],
                      [{**tile, "of": "b", "split": "right", "size": 0.5}], [tile, {**tile, "id": "b", "of": "a", "split": "in", "size": 0.5}], "x"):
            (self.share / "hypr/sessions/essai.json").write_text(json.dumps({"schema": 1, "id": "essai", "workspace": 1, "tiles": tiles}))
            with self.assertRaises(NoctisError):
                session.preset("essai")

    def test_started_once(self):
        self.ask("session", "prepare")
        wanted = [tile["class"] for tile in session.wanted_preset(self.ask("profile", "current")["profile"])["tiles"]]
        answer = self.ask("session", "start")
        self.assertTrue(answer["started"])
        self.assertEqual(self.classes(), wanted)
        self.assertEqual(answer["missing"], [])
        self.assertFalse(self.ask("session", "start")["started"])
        self.ask("session", "tiles", "sync")
        self.assertEqual(self.classes(), wanted, "no terminal may be duplicated")

    def test_missing_terminals_come_back_alone(self):
        self.ask("session", "prepare")
        self.ask("session", "start")
        everything = sorted(self.classes())
        self.desk.windows.pop(1)
        self.assertEqual(len(self.ask("session", "tiles", "sync")["opened"]), 1)
        self.assertEqual(sorted(self.classes()), everything)

    def switch(self, before, after, shells):
        """Sync from one preset to another while some terminals hold a shell."""
        self.ask("profile", "apply", before)
        self.ask("session", "start")
        kept = {item["class"]: item["address"] for item in self.desk.windows if item["class"].removeprefix("noctis-tile-") in shells}
        self.desk.dispatched.clear()
        self.programs.clear()
        self.ask("profile", "apply", after)
        self.assertEqual([command[1:] for command in self.programs], [["session", "tiles", "sync"]])
        running = lambda: {name.removeprefix("noctis-tile-") for name in self.classes()} - set(shells)
        with mock.patch.object(session, "_running_tiles", running):
            answer = self.ask("session", "tiles", "sync")
            asked = len(self.desk.dispatched)
            again = self.ask("session", "tiles", "sync")
        self.assertEqual((again["opened"], again["closed"], len(self.desk.dispatched)), ([], [], asked), "a second sync has nothing to do")
        self.assertTrue(kept.items() <= {item["class"]: item["address"] for item in self.desk.windows}.items(), "shells belong to the user")
        return answer

    def test_another_preset_is_arranged_anew(self):
        answer = self.switch("mono", "cinematic", ["fetch"])
        wanted = [tile["class"] for tile in session.preset("fibonacci-terminals")["tiles"]]
        self.assertEqual(self.classes(), wanted, "every terminal is opened in the order of the new preset")
        self.assertEqual((answer["closed"], sorted(answer["opened"])), (["gpu"], ["fetch"]))
        self.assertFalse([code for code in self.desk.dispatched if "float" in code])

    def test_shells_of_the_former_preset_keep_a_strip(self):
        answer = self.switch("cinematic", "mono", ["fetch"])
        wanted = [tile["class"] for tile in session.preset("mono-desk")["tiles"]]
        self.assertEqual(self.classes(), ["noctis-tile-fetch", *wanted])
        self.assertEqual(answer["closed"], [])
        self.assertEqual(self.desk.placements()[:4], [
            'hl.dsp.window.float({ action = "enable", window = "address:0x1" })', 'hl.dsp.window.float({ action = "disable", window = "address:0x1" })',
            'hl.dsp.layout("preselect u")', 'hl.dsp.layout("splitratio 1.560 exact")'])

    def test_shells_of_the_new_preset_take_their_place(self):
        self.switch("mono", "cinematic", ["gpu", "system"])
        placements = self.desk.placements()
        shells = {item["class"]: item["address"] for item in self.desk.windows}
        back = placements.index(f'hl.dsp.window.float({{ action = "disable", window = "address:{shells["noctis-tile-system"]}" }})')
        self.assertEqual((placements[back - 1], placements[back + 1]), ('hl.dsp.layout("preselect r")', 'hl.dsp.layout("splitratio 1.000 exact")'))

    def test_other_layouts_are_not_arranged(self):
        self.desk.layout = "master"
        self.switch("cinematic", "mono", ["fetch"])
        self.assertEqual(self.desk.placements(), [])

    def test_no_preset_closes_the_programs(self):
        self.assertEqual(self.switch("mono", "performance", ["gpu"])["closed"], ["audio", "clock", "matrix", "system"])
        self.assertEqual(self.classes(), ["noctis-tile-gpu"])

    def test_a_workspace_in_use_is_left_alone(self):
        self.ask("session", "prepare")
        self.desk.windows.append({"class": "firefox", "address": "0x99", "workspace": {"id": 1}, "floating": False})
        self.assertEqual(self.ask("session", "tiles", "sync")["opened"], [])
        self.assertEqual(self.classes(), ["firefox"])

    def test_turned_off(self):
        self.ask("session", "prepare")
        self.assertFalse(self.ask("session", "tiles", "close")["enabled"])
        self.assertEqual(self.ask("session", "start")["opened"], [])
        self.assertTrue(self.ask("session", "tiles", "toggle")["enabled"])
        self.assertTrue(self.classes())

    def test_programs_of_the_profile_run_without_a_shell(self):
        self.write_profile("perso", extends="performance", session={"layout_preset": None, "autostart": ["foot -e 'a b' ; x", "unclosed '"]})
        self.ask("profile", "apply", "perso")
        self.programs.clear()
        answer = self.ask("session", "start")
        self.assertEqual(self.programs, [["foot", "-e", "a b", ";", "x"]])
        self.assertEqual((answer["programs"], len(answer["warnings"])), (["foot"], 1))

    def test_split_ratio(self):
        self.assertEqual([session.ratio({"size": 0.3, "split": side}) for side in ("right", "down", "left", "up")], ["1.400", "1.400", "0.600", "0.600"])


class NoCompositor(Case):
    def test_clear_errors(self):
        for arguments in (["session", "start"], ["session", "tiles", "sync"], ["wallpaperd"], ["capture", "screen"], ["session", "menu"]):
            self.ask(*arguments, code=1)


class Covered(unittest.TestCase):
    SCREEN = {"id": 0, "x": 0, "y": 0, "width": 2000, "height": 1000, "scale": 1, "reserved": [0, 0, 0, 0], "activeWorkspace": {"id": 1}, "dpmsStatus": True}
    OPTIONS = {"manual": False, "battery": False, "pause_when_covered": True}

    def window(self, **more):
        return {"class": "a", "monitor": 0, "workspace": {"id": 1}, "at": [0, 0], "size": [2000, 1000], "fullscreen": 0, **more}

    def reasons(self, *windows, screen=None, **options):
        return wallpaperd.reasons_for({**self.SCREEN, **(screen or {})}, list(windows), {**self.OPTIONS, **options})

    def test_union_of_rectangles(self):
        area = (0, 0, 100, 100)
        self.assertEqual(wallpaperd.covered_share(area, []), 0)
        self.assertEqual(wallpaperd.covered_share(area, [(0, 0, 50, 100), (25, 0, 50, 100)]), 0.75)
        self.assertEqual(wallpaperd.covered_share(area, [(-50, -50, 500, 500)]), 1)
        self.assertEqual(wallpaperd.covered_share(area, [(0, 0, 100, 10), (0, 20, 100, 10), (0, 5, 100, 10)]), 0.25)
        self.assertEqual(wallpaperd.covered_share((0, 0, 0, 0), [(0, 0, 1, 1)]), 0)

    def test_reasons(self):
        self.assertEqual(self.reasons(), [])
        self.assertEqual(self.reasons(self.window()), ["covered"])
        self.assertEqual(self.reasons(self.window(size=[1000, 1000])), [])
        self.assertEqual(self.reasons(self.window(), pause_when_covered=False), [])
        self.assertEqual(self.reasons(self.window(workspace={"id": 2})), [])
        self.assertEqual(self.reasons(self.window(monitor=1)), [])
        self.assertEqual(self.reasons(self.window(hidden=True)), [])
        self.assertEqual(self.reasons(self.window(size=[1, 1], fullscreen=2)), ["fullscreen"])
        self.assertEqual(self.reasons(self.window(**{"class": "noctis-tile-clock"})), [], "session terminals are translucent")
        self.assertEqual(self.reasons(battery=True, manual=True, screen={"dpmsStatus": False}), ["manual", "battery", "dpms"])
        self.assertEqual(self.reasons(self.window(size=[1000, 500]), screen={"scale": 2}), ["covered"])

    def test_special_workspace(self):
        self.assertEqual(self.reasons(self.window(workspace={"id": -98}), screen={"specialWorkspace": {"id": -98}}), ["covered"])

    def test_screens_turning_off_are_looked_for(self):
        # Hyprland 0.57 posts no event when a screen turns off or on.
        self.assertNotIn(b"dpms", wallpaperd.EVENTS)
        video = {"type": "video", "paused": []}
        self.assertEqual(wallpaperd.look_after({"DP-1": video, "DP-2": {"type": "image", "paused": []}}), wallpaperd.LOOK_PLAYING)
        self.assertEqual(wallpaperd.look_after({"DP-1": dict(video, paused=["battery", "dpms"])}), wallpaperd.LOOK_DARK)
        self.assertIsNone(wallpaperd.look_after({"DP-1": dict(video, paused=["covered"])}))
        self.assertIsNone(wallpaperd.look_after({"DP-1": {"type": "image", "paused": []}}))


class Players(Case):
    """Animated wallpapers with stand-ins for the painter and mpvpaper."""

    def setUp(self):
        super().setUp()
        self.borrow("sleep")
        # Players outlive the Popen objects on purpose, as they do for real.
        self.enterContext(warnings.catch_warnings())
        warnings.simplefilter("ignore", ResourceWarning)
        self.program("awww", 'case "$*" in *DP-2*) echo "DP-2 refusé" >&2; exit 1;; esac')
        self.program("awww-daemon", "")
        self.program("mpvpaper", "trap 'kill $!; exit' TERM\nsleep 30 &\nwait")
        self.screens = [{"name": "DP-1"}, {"name": "DP-2"}]
        for patcher in (mock.patch.object(hypr, "running", return_value=True), mock.patch.object(media, "still", return_value=self.wallpaper),
                        mock.patch.object(wallpaper, "monitors", side_effect=lambda: self.screens)):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.addCleanup(self.stop_players)

    def stop_players(self):
        for entry in wallpaper.shown()["outputs"].values():
            wallpaper._stop(entry)

    def choose(self, name, data):
        file = self.config / "wallpapers" / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)
        document = state.load()
        wallpaper.choose(document, "x", file)
        return document

    def test_a_failing_screen_does_not_lose_the_player_of_another(self):
        document, profile = self.choose("film.mp4", MP4), {"id": "x", "wallpaper": {"fps_limit": 24}}
        for _ in range(2):
            with self.assertRaisesRegex(NoctisError, "DP-2"):
                wallpaper.show(profile, document)
            outputs = wallpaper.shown()["outputs"]
            self.assertEqual(list(outputs), ["DP-1"])
            self.assertTrue(wallpaper._alive(outputs["DP-1"]))
            self.assertEqual(len(util.processes("mpvpaper")), 1)

    def test_animated_pictures_follow_the_frame_rate_limit(self):
        self.screens = self.screens[:1]
        document = self.choose("neige.gif", GIF)
        for fps in (10, 20):
            wallpaper.show({"id": "x", "wallpaper": {"fps_limit": fps}}, document)
        self.assertEqual([("vf=fps=10" in line, "vf=fps=20" in line) for line in self.calls("mpvpaper")], [(True, False), (False, True)])
        entry = wallpaper.shown()["outputs"]["DP-1"]
        self.assertEqual((entry["type"], entry["fps"], wallpaper._alive(entry)), ("gif", 20, True))
        self.assertEqual(len(util.processes("mpvpaper")), 1)

    def test_the_daemon_tries_again_when_the_lock_is_busy(self):
        self.choose("film.mp4", MP4)
        util.write_json(wallpaper._record(), {"outputs": {"DP-1": {"type": "video", "path": "x", "paused": []}}, "paused": False})
        daemon = wallpaperd.Daemon()
        with mock.patch.object(hypr, "query", return_value=[]), mock.patch.object(util, "lock", side_effect=BusyError("occupé")):
            self.assertFalse(daemon.watch())
            self.assertFalse(daemon.show())


class Media(Case):
    def test_detection_by_content(self):
        for data, kind in ((PNG, "image"), (GIF, "gif"), (MP4, "video"), (b"\x1aE\xdf\xa3....", "video"), (b"\xff\xd8\xff\xe0", "image"),
                           (b"RIFF\0\0\0\0WEBPVP8 ", "image"), (b"RIFF\0\0\0\0AVI LIST", "video"), (b"\0\0\0\x1cftypavif", "image"), (b"#!/bin/sh", None), (b"", None)):
            file = self.root / "x.bin"
            file.write_bytes(data)
            self.assertEqual(media.kind(file), kind, data[:12])
        self.assertIsNone(media.kind(self.root))

    def test_still_pictures_prefer_the_maintained_program(self):
        self.assertIsNone(wallpaper.painter())
        with self.assertRaisesRegex(NoctisError, "awww"):
            wallpaper._painter_ready()
        self.program("swww", "")
        self.program("swww-daemon", "")
        self.assertEqual(wallpaper.painter(), "swww")
        self.program("awww", "")
        self.assertEqual(wallpaper.painter(), "swww", "a client without its daemon is useless")
        self.program("awww-daemon", "")
        wallpaper._painter_ready()
        wallpaper._paint("DP-1", "/a b.png", False)
        self.assertEqual(self.calls("awww"), ["query", "img --outputs DP-1 --resize crop --transition-type none /a b.png"])
        self.assertEqual(self.calls("swww"), [])

    def test_player_options_are_one_argument_without_audio(self):
        options = wallpaper.mpv_options("DP-1", 30)
        for word in ("no-audio", "no-config", "load-scripts=no", "ytdl=no", "vf=fps=30"):
            self.assertIn(word, options.split())


class Archives(Case):
    def setUp(self):
        super().setUp()
        self.ask("profile", "apply", "mono")
        (self.home / ".config/hypr").mkdir()
        (self.home / ".config/hypr/user.lua").write_text("mine")

    def test_save_and_restore(self):
        identifier = self.ask("backup", "config", "avant", "essai")["id"]
        (self.home / ".config/hypr/user.lua").write_text("other")
        self.ask("profile", "apply", "dev")
        rows = self.ask("backup", "list")["configs"]
        self.assertIn(("avant essai", "archive"), [(row["reason"], row["kind"]) for row in rows])
        answer = self.ask("backup", "restore-config", identifier)
        self.assertEqual((answer["profile"], (self.home / ".config/hypr/user.lua").read_text()), ("mono", "mine"))
        self.ask("backup", "restore-config", answer["previous"])
        self.assertEqual((state.current_profile(), (self.home / ".config/hypr/user.lua").read_text()), ("dev", "other"))

    def test_archives_are_private_and_small(self):
        (self.config / "wallpapers").mkdir()
        (self.config / "wallpapers/big.png").write_bytes(bytes(1000))
        file = paths.state() / f"backups/{self.ask('backup', 'config')['id']}.tar.gz"
        self.assertEqual(file.stat().st_mode & 0o777, 0o600)
        with tarfile.open(file) as tar:
            names = tar.getnames()
        self.assertFalse([name for name in names if "wallpapers" in name or "generated" in name])

    def test_restore_a_rollback_point(self):
        self.ask("profile", "apply", "dev")
        point = self.ask("backup", "list")["configs"][0]
        self.assertEqual(point["kind"], "point")
        self.assertEqual(self.ask("backup", "restore-config", point["id"])["profile"], "mono")

    def test_links_leading_nowhere_are_named_not_fatal(self):
        (self.home / ".config/hypr/old.conf").symlink_to("/nowhere/x")
        answer = self.ask("backup", "config")
        self.assertIn("old.conf", " ".join(answer["warnings"]))
        self.assertIn("old.conf", " ".join(self.ask("backup", "restore-config", answer["id"])["warnings"]))
        self.assertEqual((self.home / ".config/hypr/user.lua").read_text(), "mine")

    def test_hostile_archives_are_refused(self):
        def member(name, kind=tarfile.REGTYPE, link=""):
            entry = tarfile.TarInfo(name)
            entry.type, entry.linkname = kind, link
            return entry
        folder = paths.state() / "backups"
        folder.mkdir(parents=True, exist_ok=True)
        before = self.tree(self.home / ".config")
        for number, entry in enumerate((member("config/noctis/../../../../evil"), member("/etc/evil"), member("config/kitty/x"), member("../evil"),
                                        member("config/noctis/link", tarfile.SYMTYPE, "/etc/passwd"), member("config/hypr/fifo", tarfile.FIFOTYPE))):
            identifier = f"config-20260101-00000{number}"
            with tarfile.open(folder / f"{identifier}.tar.gz", "w:gz") as tar:
                tar.addfile(entry, io.BytesIO())
            self.assertIn("refusée", self.ask("backup", "restore-config", identifier, code=1)["error"])
        (folder / "config-20260101-000009.tar.gz").write_bytes(b"not a tar file")
        self.ask("backup", "restore-config", "config-20260101-000009", code=1)
        self.ask("backup", "restore-config", "../x", code=1)
        self.assertEqual(self.tree(self.home / ".config"), before)

    def test_snapshots(self):
        rows = {"ok": True, "snapshots": [{"config": "root", "number": 4, "date": "2026-12-01T10:00:00", "description": "a", "type": "pre"},
                                          {"config": "home", "number": 7, "date": "2026-12-02T10:00:00", "description": "b"}]}
        self.helper("system", rows)
        self.ordinary_user()
        self.program("pkexec", 'exec "$@"')
        document = self.ask("backup", "list")
        self.assertIsNone(document["snapshots"])
        self.assertTrue(document["snapshots_error"])
        self.assertEqual(self.calls("pkexec"), [], "opening a page must never ask for a password")
        self.assertEqual([row["id"] for row in self.ask("backup", "list", "--admin")["snapshots"]], ["home:7", 4])
        self.assertEqual(self.ask("backup", "snapshot", "avant", "essai")["id"], 4)
        self.ask("backup", "snapshot", "-x" * 50, code=2)
        self.ask("backup", "restore-snapshot", "home:7", code=2)
        self.assertEqual(self.calls("helper-system"), ["snapshot-list", "snapshot-create avant essai"])


class External(Case):
    RESTIC = ('case "$*" in *" init") mkdir -p "$2/keys"; : > "$2/config" ;; *" backup "*) '
              'echo \'{"message_type":"summary","snapshot_id":"abc","data_added":2048,"total_files_processed":3}\' ;; esac')

    def setUp(self):
        super().setUp()
        self.target, self.secret = self.root / "disque", self.root / "secret"
        self.target.mkdir()
        self.secret.write_text("x")
        self.secret.chmod(0o600)
        self.program("restic", self.RESTIC)
        self.borrow("mkdir")

    def test_creates_then_reuses_the_repository(self):
        answer = self.ask("backup", "external", self.target, "--password-file", self.secret)
        self.assertEqual((answer["path"], answer["snapshot"], answer["bytes_added"]), (str(self.target), "abc", 2048))
        self.ask("backup", "external", self.target, "--password-file", self.secret)
        calls = self.calls("restic")
        self.assertEqual(sum(line.endswith(" init") for line in calls), 1)
        self.assertTrue(calls[-1].endswith(f"-- {self.home}"))
        self.assertIn(f"--exclude {self.home}/.cache", calls[-1])

    def test_a_directory_in_use_gets_a_folder(self):
        (self.target / "photos").mkdir()
        self.assertEqual(self.ask("backup", "external", self.target, "--password-file", self.secret)["path"], str(self.target / "noctis-restic"))

    def test_refusals(self):
        self.ask("backup", "external", self.target, "--password-file", self.root / "absent", code=1)
        self.ask("backup", "external", self.root / "absent/absent", "--password-file", self.secret, code=1)
        self.ask("backup", "external", self.target, "--password-file", self.secret, "--include", self.root / "absent", code=1)
        with mock.patch("sys.stdin", io.StringIO()):
            self.ask("backup", "external", self.target, code=2)
        (self.bin / "restic").unlink()
        self.assertIn("restic", self.ask("backup", "external", self.target, "--password-file", self.secret, code=1)["error"])

    def test_wrong_password(self):
        (self.target / "keys").mkdir()
        (self.target / "config").write_text("")
        self.program("restic", "exit 12")
        self.assertIn("mot de passe incorrect", self.ask("backup", "external", self.target, "--password-file", self.secret, code=1)["error"])

    def test_readable_password_file_is_reported(self):
        self.secret.chmod(0o644)
        self.assertIn("chmod 600", " ".join(self.ask("backup", "external", self.target, "--password-file", self.secret)["warnings"]))


class Shipped(unittest.TestCase):
    def test_scripts_used_by_the_commands_exist(self):
        for name in ("noctis-capture", "noctis-power-menu"):
            self.assertTrue((REPOSITORY / "desktop/hyprland/bin" / name).is_file(), name)

    def test_automatic_archives_are_limited(self):
        self.assertGreaterEqual(backup.AUTOMATIC_KEEP, 5)
