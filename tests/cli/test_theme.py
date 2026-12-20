"""Palette, contrast, templates, and the settings handed to GTK and Qt."""
import json
import re
import sys
import unittest
from unittest import mock

from support import PNG, Case

from noctis import color, luagen, profiles, state, theme
from noctis.errors import NoctisError, UsageError


def assert_readable(test, tokens):
    for surface in ("bg", "bg_alt", "surface", "surface_alt"):
        test.assertGreaterEqual(color.contrast(tokens["fg"], tokens[surface]), 6.99, surface)
        test.assertGreaterEqual(color.contrast(tokens["fg_dim"], tokens[surface]), 4.49, surface)
        for name in ("accent", "danger", "warning", "ok"):
            test.assertGreaterEqual(color.contrast(tokens[name], tokens[surface]), 2.99, f"{name} on {surface}")
    test.assertGreaterEqual(color.contrast(tokens["accent_fg"], tokens["accent"]), 4.49)


class Colour(unittest.TestCase):
    def test_contrast_reference_values(self):
        self.assertAlmostEqual(color.contrast("#000000", "#ffffff"), 21, places=3)
        self.assertAlmostEqual(color.contrast("#777777", "#ffffff"), 4.48, places=2)
        self.assertEqual(color.contrast("#123456", "#123456"), 1)

    def test_mix_ends(self):
        self.assertEqual((color.mix("#102030", "#ffffff", 0), color.mix("#102030", "#ffffff", 1)), ("#102030", "#ffffff"))

    def test_ensure_keeps_a_good_colour(self):
        self.assertEqual(color.ensure("#ffffff", "#000000", 7), "#ffffff")
        self.assertGreaterEqual(color.contrast(color.ensure("#101010", "#000000", 7), "#000000"), 6.99)

    def test_every_accent_stays_readable(self):
        for scheme in theme.MONO:
            for accent in ("#000000", "#ffffff", "#ff0000", "#00ff00", "#0000ff", "#808080", "#ffee00", "#2b2b30"):
                assert_readable(self, theme.mono(scheme, accent))

    def test_contract_tokens(self):
        tokens = theme.mono("dark", "#d8d8d8")
        self.assertEqual(tuple(tokens), theme.ORDER)
        self.assertEqual((tokens["bg"], tokens["fg"], tokens["accent"], tokens["accent_fg"], tokens["font_ui"]),
                         ("#0b0b0c", "#ededed", "#d8d8d8", "#0b0b0c", "Inter"))
        self.assertNotEqual(theme.mono("light", "#d8d8d8")["accent"], "#d8d8d8", "the dark accent has no place on white")

    def test_accent_formats(self):
        self.assertEqual([theme.check_accent(value) for value in ("#ABC", "112233", " #AbCdEf ")], ["#aabbcc", "#112233", "#abcdef"])
        for value in ("red", "#12345", "#1234567", "rgb(1,2,3)", ""):
            with self.assertRaises(UsageError):
                theme.check_accent(value)


class Templates(Case):
    def test_filters(self):
        values = {"accent": "#d8d8d8", "bg": "#000000", "name": 'a"b\\c', "label": "Nuit #1 <b>&"}
        for text, expected in (("{{accent}}", "#d8d8d8"), ("{{ accent | strip }}", "d8d8d8"), ("{{accent|hypr:80}}", "rgba(d8d8d880)"),
                               ("{{accent|hypr}}", "rgba(d8d8d8ff)"), ("{{accent|rgba:0.5}}", "rgba(216, 216, 216, 0.5)"), ("{{accent|rgb}}", "216,216,216"),
                               ("{{accent|argb:ff}}", "#ffd8d8d8"), ("{{accent|alpha:cc}}", "#d8d8d8cc"), ("{{accent|mix:bg:1}}", "#000000"),
                               ("{{name|json}}", 'a\\"b\\\\c'), ("{{label|pango|hyprlang}}", "Nuit ##1 &lt;b&gt;&amp;"), ("{ {x} }", "{ {x} }")):
            self.assertEqual(theme.render(text, values), expected)
        for text in ("{{absent}}", "{{accent|absent}}"):
            with self.assertRaises(KeyError):
                theme.render(text, values)

    def test_hyprlang_refuses_line_breaks(self):
        for text in ("a\nlabel {", "a\rb", "a\x7f"):
            with self.assertRaises(ValueError):
                theme.render("{{x|hyprlang}}", {"x": text})

    def test_plasma_keeps_its_own_gtk_colours(self):
        profile = profiles.resolve("minimal-light")
        tokens, _ = theme.tokens_for(profile, None, state.load())
        self.assertIn("window_bg_color", theme.render_all(tokens, profile)["theme/gtk.css"])
        with mock.patch.dict("os.environ", XDG_CURRENT_DESKTOP="KDE"):
            self.assertEqual(theme.render_all(tokens, profile)["theme/gtk.css"], theme.PLASMA_GTK)

    def test_values_are_not_expanded_twice(self):
        self.assertEqual(theme.render("{{brand}}", {"brand": "{{accent}}", "accent": "x"}), "{{accent}}")

    def test_shipped_templates_render_for_every_profile(self):
        for identifier in profiles.builtin_ids():
            profile = profiles.resolve(identifier)
            profile.setdefault("theme", {})["palette"] = "mono"
            tokens, _ = theme.tokens_for(profile, None, state.load())
            assert_readable(self, tokens)
            for name, text in theme.render_all(tokens, profile, self.wallpaper).items():
                self.assertNotIn("{{", text, f"{identifier}: {name}")

    def test_focused_window_stands_out(self):
        for scheme in theme.MONO:
            for accent in (None, "#000000", "#ffffff", "#808080", "#2b2b30", "#3a3a40", "#c6c6cd"):
                tokens = theme.mono(scheme, accent)
                files = theme.render_all(tokens, {"id": "x"}, "")
                borders = dict((name, (rgb, alpha)) for name, rgb, alpha
                               in re.findall(r'(border_\w+) = "rgba\((\w{6})(\w{2})\)"', files["hypr/colors.lua"]))
                active, inactive = borders["border_active"], borders["border_inactive"]
                self.assertEqual(active[1], "ff")
                self.assertGreaterEqual(color.contrast("#" + active[0], "#" + inactive[0]), 2.0, f"{scheme} {accent}")
                kitty = files["theme/kitty.conf"]
                cursor = re.search(r"^cursor (#\w{6})$", kitty, re.M)[1]
                cursor_text = re.search(r"^cursor_text_color (#\w{6})$", kitty, re.M)[1]
                self.assertGreaterEqual(color.contrast(cursor, tokens["bg"]), 6.99, f"{scheme} {accent}")
                self.assertGreaterEqual(color.contrast(cursor, cursor_text), 6.99, f"{scheme} {accent}")

    def test_hostile_brand_stays_data(self):
        (self.prefix / "etc/noctis/branding.conf").write_text("NAME='Nuit \"x\" #1'\n")
        files = theme.render_all(theme.mono("dark"), {"id": "x"}, "")
        json.loads(re.sub(r"(?m)^\s*//.*$", "", files["theme/fastfetch.jsonc"]))

    def test_missing_template_is_an_error_not_a_crash(self):
        (self.share / "theme/templates/kitty.conf").unlink()
        self.assertIn("kitty.conf", self.ask("theme", "set-scheme", "light", code=1)["error"])


class Lua(unittest.TestCase):
    def test_quote_and_keys(self):
        self.assertEqual(luagen.quote('a"b\\c\n\x07é'), '"a\\"b\\\\c\\n\\007é"')
        text = luagen.module({"end": 1, "a b": True, "ok": [1.5, "x"], "no": None, "empty": {}}, "one\ntwo")
        self.assertIn('["end"] = 1', text)
        self.assertIn('["a b"] = true', text)
        self.assertNotIn("no =", text)
        self.assertTrue(text.startswith("-- one\n-- two\nreturn {"))
        for bad in (float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                luagen.value(bad)
        with self.assertRaises(TypeError):
            luagen.value(object())


MATUGEN = """
import json, sys
names = ("source_color surface surface_container_lowest surface_container_low surface_container surface_container_high "
         "on_surface on_surface_variant outline outline_variant primary on_primary error").split()
with open({log!r}, "a") as log:
    log.write(sys.argv[sys.argv.index("--type") + 1] + "\\n")
known = {{"on_surface": "#e6e6e6", "on_surface_variant": "#c0c0c0", "outline": "#909090", "primary": "#9ecbff", "source_color": {source!r}, "error": "#ffb4ab"}}
print(json.dumps({{"colors": {{name: {{"dark": known.get(name, "#111318"), "light": known.get(name, "#111318")}} for name in names}}}}))
"""


class Commands(Case):
    def tokens(self):
        return json.loads((self.generated / "theme/colors.json").read_text())

    def matugen(self, source="#3366cc"):
        self.program("matugen", MATUGEN.format(log=str(self.root / "matugen.log"), source=source), sys.executable)
        self.program("magick", f'cp "{self.wallpaper}" "${{@: -1}}"')
        self.borrow("cp")

    def test_scheme_and_accent(self):
        self.assertEqual(self.ask("theme", "set-scheme", "light")["scheme"], "light")
        self.assertEqual(self.ask("theme", "set-accent", "#2244aa")["accent"], "#2244aa")
        self.assertEqual(self.tokens()["accent"], "#2244aa")
        self.assertEqual(state.load()["theme"], {"cinematic": {"scheme": "light", "accent": "#2244aa"}})
        self.assertEqual(self.ask("theme", "reset")["chosen"], {})
        self.assertEqual(self.tokens()["scheme"], "dark")

    def test_choices_belong_to_one_profile(self):
        self.ask("theme", "set-accent", "#ee5577")
        self.ask("profile", "apply", "mono")
        self.assertNotEqual(self.tokens()["accent"], "#ee5577")
        self.ask("profile", "apply", "cinematic")
        self.assertEqual(self.tokens()["accent"], "#ee5577")

    def test_palette_of_the_wallpaper(self):
        self.matugen()
        tokens = self.ask("theme", "from-wallpaper")
        self.assertEqual((tokens["source"], tokens["palette"]), ("wallpaper", "wallpaper"))
        assert_readable(self, tokens["tokens"])
        self.assertEqual(self.calls("matugen"), ["scheme-tonal-spot"])
        self.assertEqual(self.ask("theme", "set-palette", "mono")["source"], "mono")

    def test_grey_wallpaper_keeps_a_grey_palette(self):
        self.matugen("#808080")
        self.ask("theme", "from-wallpaper")
        self.assertEqual(self.calls("matugen"), ["scheme-tonal-spot", "scheme-monochrome"])

    def test_palette_of_another_image(self):
        self.matugen()
        other = self.root / "autre.png"
        other.write_bytes(PNG)
        self.assertEqual(self.ask("theme", "from-wallpaper", other)["chosen"]["image"], str(other))
        self.ask("theme", "from-wallpaper", self.root / "absent.png", code=1)

    def test_without_matugen_the_neutral_palette_is_used(self):
        answer = self.ask("theme", "from-wallpaper")
        self.assertEqual(answer["source"], "mono")
        self.assertTrue(answer["warnings"])

    def test_fonts(self):
        self.program("fc-list", "printf 'Inter\\nFira Code,Fira Code Light\\n'")
        self.assertEqual(self.ask("theme", "set-fonts", "--mono", "Fira Code")["font_mono"], "Fira Code")
        self.assertIn('family="Fira Code"', (self.generated / "theme/kitty.conf").read_text())
        self.ask("profile", "apply", "mono")
        self.assertEqual(self.tokens()["font_mono"], "Fira Code", "fonts hold for every profile")
        self.ask("theme", "set-fonts", "--ui", "Absente", code=1)
        self.ask("theme", "set-fonts", "--ui", 'x"; y', code=2)
        self.ask("theme", "set-fonts", code=2)
        self.assertEqual(self.ask("theme", "set-fonts", "--mono", "auto")["font_mono"], "JetBrains Mono")

    def test_icons_survive_a_scheme_change(self):
        icons = self.home / ".local/share/icons/Tela-dark"
        icons.mkdir(parents=True)
        (icons / "index.theme").write_text("[Icon Theme]\n")
        settings = self.home / ".config/qt6ct/qt6ct.conf"
        settings.parent.mkdir(parents=True)
        settings.write_text('[Appearance]\nicon_theme=Papirus-Dark\n[Fonts]\nfixed="JetBrains Mono,10,-1"\ngeneral="Inter,11,-1"\n')
        self.assertEqual(self.ask("theme", "set-scheme", "light")["icons"], "Papirus-Light")
        self.assertIn("icon_theme=Papirus-Light", settings.read_text())
        self.assertEqual(self.ask("theme", "set-icons", "Tela-dark")["icons"], "Tela-dark")
        self.ask("theme", "set-scheme", "dark")
        self.assertIn("icon_theme=Tela-dark", settings.read_text())
        self.ask("theme", "set-icons", "../x", code=2)
        self.ask("theme", "set-icons", "Absent", code=1)

    def test_settings_changed_by_hand_are_kept(self):
        wanted = {"icons": "Papirus-Light", "font_ui": "Inter", "font_mono": "JetBrains Mono"}
        text = 'icon_theme=Breeze\ngeneral="Cantarell,11,-1"\nfixed="JetBrains Mono,10"\n'
        self.assertEqual(theme.qt_settings(text, wanted, {**wanted, "icons": "Papirus-Dark"}), text)
        self.assertIn("icon_theme=Papirus-Light", theme.qt_settings(text, wanted, {}))

    def test_gsettings(self):
        self.program("gsettings", 'if [ "$1" = list-recursively ]; then echo "org.gnome.desktop.interface icon-theme \'Papirus-Dark\'"; fi')
        with mock.patch.dict("os.environ", DBUS_SESSION_BUS_ADDRESS="unix:path=/x"):
            self.ask("theme", "set-scheme", "light")
        calls = self.calls("gsettings")
        self.assertIn("set org.gnome.desktop.interface color-scheme prefer-light", calls)
        self.assertIn("set org.gnome.desktop.interface icon-theme Papirus-Light", calls)
        self.assertIn("set org.gnome.desktop.interface font-name Inter 10", calls)

    def test_extraction_errors(self):
        self.program("matugen", "echo boom >&2; exit 1")
        with self.assertRaisesRegex(NoctisError, "boom"):
            theme.extract(self.wallpaper, "dark")
