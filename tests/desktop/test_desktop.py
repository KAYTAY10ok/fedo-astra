"""Static checks of the Hyprland tree, the graphics profiles, the layout presets and /etc/skel.

Run from the repository: python3 -m unittest discover -s tests/desktop
The tests that need lua or Hyprland are skipped where these programs are absent. Hyprland refuses
to run as root: run as an ordinary user with XDG_RUNTIME_DIR set to include its own verification.
"""
import configparser
import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HYPR = ROOT / "desktop/hyprland"
SKEL = ROOT / "desktop/skel"
THEMES = ROOT / "desktop/themes"
PROFILES = ROOT / "profiles/graphics"
sys.path.insert(0, str(ROOT / "cli"))

from noctis import color, luagen, schema, theme  # noqa: E402

IDS = ("cinematic", "mono", "freeform", "dev", "minimal-dark", "minimal-light", "performance")
WIDGETS = set("""cpu gpu ram vram temperatures fans frequencies power battery storage disk network connections firewall vpn
selinux updates clock-big clock calendar weather music visualizer clipboard notifications processes workspaces shortcuts
backup""".split())
SHORTCUTS = {
    "SUPER + Return", "SUPER + D", "SUPER + Space", "SUPER + E", "SUPER + B", "SUPER + C", "SUPER + Q", "SUPER + F", "SUPER + M",
    "SUPER + G", "SUPER + SHIFT + G", "SUPER + Tab", "SUPER + L", "SUPER + N", "SUPER + W", "SUPER + S", "SUPER + SHIFT + Escape",
    "Print", "SUPER + V", "SUPER + F10", "SUPER + P",
    *(f"SUPER + F{index}" for index in range(1, 8)),
    # Digits are bound by key code (code:10 is "1") to work on AZERTY and Swiss keyboards.
    *(f"SUPER + code:{index + 9}" for index in range(1, 10)), *(f"SUPER + SHIFT + code:{index + 9}" for index in range(1, 10)),
    *(f"SUPER + {extra}{arrow}" for extra in ("", "SHIFT + ", "CTRL + ") for arrow in ("left", "right", "up", "down")),
}


def profile(identifier):
    return schema.parse((PROFILES / f"{identifier}.json").read_text("utf-8"))


def generated(document):
    """The two data files that "noctis profile apply" renders for a profile."""
    tokens = theme.mono(document["theme"]["scheme"], document["theme"]["accent"], document["hyprland"]["rounding"])
    values = theme.values_for(tokens, document)
    data = {"id": document["id"], "name": document["name"], "hyprland": document["hyprland"]}
    return {"profile.lua": luagen.module(data, "test"),
            "colors.lua": theme.render((THEMES / "templates/colors.lua").read_text("utf-8"), values)}


class Profiles(unittest.TestCase):
    def test_exactly_the_built_in_ids(self):
        self.assertEqual({file.stem for file in PROFILES.glob("*.json")}, set(IDS))

    def test_schema(self):
        for identifier in IDS:
            with self.subTest(identifier):
                document = profile(identifier)
                self.assertEqual(schema.validate(document), [])
                self.assertEqual(document["id"], identifier)

    def test_widgets_are_known_and_stay_on_screen(self):
        for identifier in IDS:
            widgets = profile(identifier)["shell"]["widgets"]
            for widget in widgets:
                with self.subTest(identifier, widget=widget["id"]):
                    self.assertIn(widget["id"], WIDGETS)
                    self.assertNotEqual(widget["id"], "weather", "the weather needs the Internet: never on by default")
                    self.assertLessEqual(widget["x"] + widget["w"], 1)
                    self.assertLessEqual(widget["y"] + widget["h"], 1)
            for index, one in enumerate(widgets):
                for other in widgets[index + 1:]:
                    apart = (one["x"] + one["w"] <= other["x"] or other["x"] + other["w"] <= one["x"]
                             or one["y"] + one["h"] <= other["y"] or other["y"] + other["h"] <= one["y"])
                    self.assertTrue(apart, f"{identifier}: {one['id']} overlaps {other['id']}")

    def test_presets_exist(self):
        for identifier in IDS:
            preset = profile(identifier)["session"]["layout_preset"]
            if preset:
                self.assertTrue((HYPR / f"sessions/{preset}.json").is_file(), preset)

    def test_performance_switches_every_effect_off(self):
        document = profile("performance")
        look, shell = document["hyprland"], document["shell"]
        self.assertFalse(look["blur"]["enabled"] or look["shadow"]["enabled"] or shell["animations"])
        self.assertEqual(look["animations"], "off")
        self.assertEqual(shell["widgets"], [])
        self.assertEqual((look["active_opacity"], look["inactive_opacity"], look["terminal_opacity"]), (1.0, 1.0, 1.0))
        self.assertNotIn(Path(document["wallpaper"]["path"]).suffix, (".webm", ".mp4", ".gif"))

    def test_text_contrast(self):
        for identifier in IDS:
            settings = profile(identifier)["theme"]
            tokens = theme.mono(settings["scheme"], settings["accent"])
            with self.subTest(identifier):
                self.assertGreaterEqual(color.contrast(tokens["fg"], tokens["bg"]), 7)
                self.assertGreaterEqual(color.contrast(tokens["accent_fg"], tokens["accent"]), 4.5)


class Presets(unittest.TestCase):
    def test_structure(self):
        for file in (HYPR / "sessions").glob("*.json"):
            preset = json.loads(file.read_text("utf-8"))
            with self.subTest(file.stem):
                self.assertEqual((preset["schema"], preset["id"]), (1, file.stem))
                seen = set()
                for index, tile in enumerate(preset["tiles"]):
                    self.assertEqual(tile["class"], f"noctis-tile-{tile['id']}")
                    self.assertNotIn(tile["id"], seen)
                    self.assertEqual("of" in tile, index > 0)
                    if index:
                        self.assertIn(tile["of"], seen, "a tile splits one that is already open")
                        self.assertIn(tile["split"], ("right", "down", "left", "up"))
                        self.assertTrue(0.1 <= tile["size"] <= 0.9)
                    self.assertTrue((HYPR / "bin" / Path(tile["command"][0]).name).is_file())
                    seen.add(tile["id"])
                self.assertIn(preset["focus"], seen)

    def test_tile_ids_are_known_by_the_launcher(self):
        known = set(re.findall(r"\[(\w+)\]=", (HYPR / "bin/noctis-tile").read_text("utf-8")))
        for file in (HYPR / "sessions").glob("*.json"):
            self.assertLessEqual({tile["id"] for tile in json.loads(file.read_text("utf-8"))["tiles"]}, known)


class Shortcuts(unittest.TestCase):
    @unittest.skipUnless(shutil.which("lua"), "lua is not installed")
    def test_complete_unique_and_described(self):
        result = subprocess.run(["lua", ROOT / "tests/desktop/fake_hl.lua", HYPR], capture_output=True, text=True,
                                env=dict(os.environ, HOME="/nonexistent", XDG_CONFIG_HOME=""))
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = [line.split("\t") for line in result.stdout.splitlines()]
        self.assertEqual([row for row in rows if row[0] == "PROBLEM"], [])
        keys = [row[0] for row in rows]
        self.assertEqual(SHORTCUTS - set(keys), set())
        self.assertEqual([row[0] for row in rows if not row[1].strip()], [])
        normal = [key.lower() for key in keys]
        self.assertEqual({key for key in normal if normal.count(key) > 1}, set())


# Loads the tree with an "hl" that knows two screens and reads the lid state from arg[2].
LID = r"""
local anything
anything = setmetatable({}, { __index = function() return anything end, __call = function() return anything end })
local open = io.open
io.open = function(path, ...)
  if path:match("^/proc/acpi/button/lid/") then return open(path:match("/LID0/") and arg[2] or "/nonexistent", ...) end
  return open(path, ...)
end
hl = setmetatable({
  get_monitors = function() return { { name = "eDP-1" }, { name = "DP-1" } } end,
  monitor = function(rule) if rule.output == "eDP-1" then print("eDP-1", tostring(rule.disabled)) end end,
  bind = function() return anything end,
}, { __index = function() return anything end })
dofile(arg[1] .. "/init.lua")
"""


class Lid(unittest.TestCase):
    @unittest.skipUnless(shutil.which("lua"), "lua is not installed")
    def test_a_reload_with_the_lid_closed_keeps_the_panel_off(self):
        with tempfile.TemporaryDirectory(prefix="noctis-test-") as directory:
            (Path(directory) / "harness.lua").write_text(LID, "utf-8")
            for text, expected in (("state:      closed\n", "eDP-1\ttrue\n"), ("state:      open\n", "")):
                (Path(directory) / "state").write_text(text, "utf-8")
                result = subprocess.run(["lua", Path(directory) / "harness.lua", HYPR, Path(directory) / "state"], capture_output=True,
                                        text=True, env=dict(os.environ, HOME="/nonexistent", XDG_CONFIG_HOME=""))
                self.assertEqual((result.returncode, result.stdout), (0, expected), result.stderr)


class Lock(unittest.TestCase):
    def test_only_the_lock_screen_of_this_account_counts(self):
        # pidof sees the processes of every account: the hyprlock of another session would keep this one open.
        for file in [*HYPR.rglob("*"), *SKEL.rglob("*")]:
            if file.is_file() and file.suffix != ".png" and file.name != ".face":
                code = [line for line in file.read_text("utf-8").splitlines() if not line.lstrip().startswith(("#", "--"))]
                self.assertFalse([line for line in code if "pidof" in line], str(file))
        self.assertIn('pgrep -u "$UID" -x hyprlock', (HYPR / "bin/noctis-lock").read_text("utf-8"))
        self.assertIn("lock_cmd = /usr/share/noctis/hypr/bin/noctis-lock\n", (SKEL / ".config/hypr/hypridle.conf").read_text("utf-8"))


class Verification(unittest.TestCase):
    """Hyprland's own parser on the base tree and on each rendered profile."""

    def setUp(self):
        if not shutil.which("Hyprland") or os.getuid() == 0 or not os.environ.get("XDG_RUNTIME_DIR"):
            self.skipTest("needs Hyprland, an ordinary user and XDG_RUNTIME_DIR")

    def verify(self, files, user=None):
        with tempfile.TemporaryDirectory(prefix="noctis-test-") as directory:
            tree = Path(directory)
            target = tree / "noctis/generated/hypr"
            target.mkdir(parents=True)
            (tree / "hypr").mkdir()
            for name, text in files.items():
                (target / name).write_text(text, "utf-8")
            if user:
                (tree / "hypr/user.lua").write_text(user, "utf-8")
            entry = tree / "hypr/hyprland.lua"
            entry.write_text(f'dofile("{HYPR}/init.lua")\n', "utf-8")
            result = subprocess.run(["Hyprland", "--verify-config", "-c", entry], capture_output=True, text=True, timeout=60,
                                    env=dict(os.environ, XDG_CONFIG_HOME=directory, NOCTIS_VERIFY="1"))
            report = result.stdout + result.stderr
            return "config ok" in report, report[-1500:]

    def test_base_tree_alone(self):
        valid, report = self.verify({})
        self.assertTrue(valid, report)

    def test_every_profile(self):
        for identifier in IDS:
            with self.subTest(identifier):
                valid, report = self.verify(generated(profile(identifier)))
                self.assertTrue(valid, report)

    def test_shipped_user_file_and_its_examples(self):
        text = (SKEL / ".config/hypr/user.lua").read_text("utf-8")
        valid, report = self.verify({}, text)
        self.assertTrue(valid, report)
        examples = "\n".join(re.findall(r"^-- (hl\..*)$", text, re.M))
        self.assertGreaterEqual(examples.count("hl."), 6)
        valid, report = self.verify({}, examples)
        self.assertTrue(valid, report)

    def test_a_broken_file_is_detected(self):
        self.assertFalse(self.verify({"profile.lua": 'return { hyprland = { layout = 12, gaps_in = "x" } }\n'})[0])


class Skeleton(unittest.TestCase):
    FILES = """.face .config/hypr/hyprland.lua .config/hypr/user.lua .config/hypr/hypridle.conf .config/hypr/hyprlock.conf
    .config/kitty/kitty.conf .config/fastfetch/config.jsonc .config/btop/btop.conf .config/cava/config .config/rofi/config.rasi
    .config/qt6ct/qt6ct.conf .config/gtk-3.0/settings.ini .config/gtk-3.0/gtk.css .config/gtk-4.0/settings.ini
    .config/gtk-4.0/gtk.css .config/mimeapps.list .config/xdg-desktop-portal/hyprland-portals.conf
    .config/environment.d/50-noctis.conf .config/user-dirs.conf""".split()

    def test_files(self):
        self.assertEqual([name for name in self.FILES if not (SKEL / name).is_file()], [])

    def test_user_lua_is_comments_only(self):
        for line in (SKEL / ".config/hypr/user.lua").read_text("utf-8").splitlines():
            self.assertTrue(not line.strip() or line.startswith("--"), line)

    def test_ini_files_parse(self):
        for name in (".config/mimeapps.list", ".config/qt6ct/qt6ct.conf", ".config/gtk-3.0/settings.ini", ".config/gtk-4.0/settings.ini",
                     ".config/xdg-desktop-portal/hyprland-portals.conf"):
            parser = configparser.RawConfigParser(strict=True, delimiters=("=",))
            parser.read_string((SKEL / name).read_text("utf-8"))
            self.assertTrue(parser.sections(), name)

    def test_shipped_paths_exist_in_the_source_tree(self):
        places = {"/usr/share/noctis/hypr/": HYPR, "/usr/share/noctis/theme/": THEMES}
        for file in [*SKEL.rglob("*"), *THEMES.rglob("*"), *(HYPR / "sessions").glob("*")]:
            if not file.is_file() or file.suffix == ".png" or file.name == ".face":
                continue
            for prefix, source in places.items():
                for name in re.findall(re.escape(prefix) + r"([\w./-]+)", file.read_text("utf-8")):
                    self.assertTrue((source / name).exists(), f"{file.name}: {prefix}{name}")


class Files(unittest.TestCase):
    def test_line_endings_and_shebangs(self):
        for base in (HYPR, SKEL, THEMES, PROFILES):
            for file in base.rglob("*"):
                if file.is_file() and file.name != ".face" and file.suffix != ".png":
                    self.assertNotIn(b"\r", file.read_bytes(), str(file))
        for file in (HYPR / "bin").iterdir():
            self.assertTrue(file.read_bytes().startswith(b"#!/bin/bash\n"), file.name)

    @unittest.skipUnless(shutil.which("bash") and os.name == "posix", "needs bash")
    def test_shell_syntax(self):
        for file in (HYPR / "bin").iterdir():
            self.assertEqual(subprocess.run(["bash", "-n", file], capture_output=True, text=True).stderr, "", file.name)

    @unittest.skipUnless(shutil.which("bash") and os.name == "posix", "needs bash")
    def test_profile_script_syntax(self):
        file = ROOT / "system/rootfs/etc/profile.d/noctis-fastfetch.sh"
        self.assertNotIn(b"\r", file.read_bytes())
        self.assertEqual(subprocess.run(["bash", "-n", file], capture_output=True, text=True).stderr, "")

    def test_cava_uses_an_input_that_fedora_builds(self):
        for file in (THEMES / "templates/cava.conf", SKEL / ".config/cava/config"):
            self.assertIn("\nmethod = pulse\n", file.read_text("utf-8"), str(file))

    def test_every_template_renders(self):
        directory = THEMES / "templates"
        manifest = json.loads((directory / "manifest.json").read_text("utf-8"))
        self.assertEqual(set(manifest), {file.name for file in directory.iterdir()} - {"manifest.json"})
        document = profile("cinematic")
        values = theme.values_for(theme.mono("dark"), document, "/tmp/still #1.png")
        for name in manifest:
            self.assertNotIn("{{", theme.render((directory / name).read_text("utf-8"), values))


def in_terminal(command, rows, columns, seconds=1.5):
    """Everything "command" writes in the first seconds, in a terminal of rows x columns."""
    import fcntl, pty, select, signal, struct, termios, time  # noqa: E401  POSIX only
    pid, fd = pty.fork()
    if pid == 0:
        fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack("HHHH", rows, columns, 0, 0))
        os.execvp("bash", ["bash", "-c", command])
    output, end = b"", time.monotonic() + seconds
    try:
        while time.monotonic() < end:
            if select.select([fd], [], [], 0.1)[0]:
                try:
                    output += os.read(fd, 65536)
                except OSError:
                    break
    finally:
        with contextlib.suppress(OSError):
            os.killpg(pid, signal.SIGHUP)
        os.waitpid(pid, 0)
        os.close(fd)
    return output.decode("utf-8", "replace")


@unittest.skipUnless(shutil.which("bash") and os.name == "posix", "needs bash and a terminal")
class Terminals(unittest.TestCase):
    def test_the_clock_stays_inside_its_tile(self):
        for rows, columns in ((40, 140), (12, 63), (4, 20), (3, 17), (2, 12), (1, 4)):
            output = in_terminal(f"LC_ALL=C.UTF-8 exec {HYPR / 'bin/noctis-clock'}", rows, columns)
            self.assertIn("\x1b[?7l", output, "autowrap is off")
            drawn = re.findall(r"\x1b\[(\d+);(\d+)H(?:\x1b\[[\d;]*m)*([^\x1b]*)", output)
            self.assertTrue(drawn, (rows, columns))
            for row, column, text in drawn:
                self.assertLessEqual(int(row), rows, (rows, columns, text))
                self.assertLessEqual(int(column) - 1 + len(text), columns, (rows, columns, text))
            digits = "".join(text for _, _, text in drawn)
            self.assertTrue("█" in digits or re.search(r"\d\d:?\d\d", digits), (rows, columns))

    @unittest.skipUnless(shutil.which("fastfetch"), "fastfetch is not installed")
    def test_fastfetch_never_scrolls_its_logo_away(self):
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory, "fetch.sh")
            script.write_text((ROOT / "system/rootfs/etc/profile.d/noctis-fastfetch.sh").read_text("utf-8")
                              .replace("/usr/share/noctis/theme", str(THEMES)), "utf-8")
            config = Path(directory, "config.jsonc")
            config.write_text((SKEL / ".config/fastfetch/config.jsonc").read_text("utf-8")
                              .replace("/usr/share/noctis/theme", str(THEMES)), "utf-8")
            for rows, columns in ((40, 120), (19, 115), (24, 75), (12, 50)):
                output = in_terminal(f". {script}; noctis_fetch --config {config}; echo PROMPT", rows, columns, 5)
                self.assertIn("PROMPT", output)
                printed = output[:output.index("PROMPT")]
                if "@@" in printed:
                    self.assertLessEqual(printed.count("\n") + 1, rows, f"{rows}x{columns}: the logo scrolled")
                    plain = re.sub(r"\x1b\[[\d;?]*[A-Za-z]", "", printed).replace("\r", "").split("\n")
                    self.assertEqual(plain[-2].strip(), "", "an empty line before the prompt")
            self.assertNotIn("@@", printed, "no logo in a terminal of 12 lines")


if __name__ == "__main__":
    unittest.main()
