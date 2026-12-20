"""noctis_fit.py, the kitty watcher that shrinks the font of a small window instead of folding lines.

Run from the repository: python3 -m unittest discover -s tests/desktop
The arithmetic is checked without kitty; the configuration must load it from where it is installed.
"""
import math
import re
import runpy
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KITTY = ROOT / "desktop/themes/kitty"
fit = runpy.run_path(str(KITTY / "noctis_fit.py"), run_name="__kitty_watcher__")


def cells(size):
    """Cell of JetBrains Mono at 96 dpi, rounded like kitty does: about proportional to the size."""
    return max(1, round(size * 0.8)), max(1, math.ceil(size * 1.62))


def settle(size, base, room, wanted, rounds=30):
    """Applies the watcher until it stops changing the size, as kitty would on each resize."""
    seen = []
    may_grow = True
    for _ in range(rounds):
        new = fit["fitted"](size, base, cells(size), room, wanted, may_grow)
        may_grow = False  # the same window: only the font changed
        if new == size:
            return size, seen
        seen.append(new)
        size = new
    raise AssertionError(f"no stable size: {seen}")


class Arithmetic(unittest.TestCase):
    def test_small_window_gets_a_smaller_font_that_fits(self):
        for width, height in ((640, 420), (700, 450), (760, 380)):
            size, _ = settle(11.0, 11.0, (width, height), (90, 24))
            columns, lines = width // cells(size)[0], height // cells(size)[1]
            self.assertLess(size, 11.0)
            self.assertGreaterEqual(size, fit["MINIMUM"])
            self.assertTrue((columns >= 90 and lines >= 24) or size == fit["MINIMUM"], (width, height, size))

    def test_never_under_the_minimum_nor_over_the_configured_size(self):
        self.assertEqual(settle(11.0, 11.0, (200, 120), (90, 24))[0], fit["MINIMUM"])
        self.assertEqual(settle(8.0, 11.0, (3000, 2000), (90, 24))[0], 11.0)
        self.assertEqual(settle(10.0, 10.0, (3000, 2000), (18, 6))[0], 10.0)

    def test_grows_back_only_when_the_window_grows(self):
        small, _ = settle(11.0, 11.0, (640, 420), (90, 24))
        self.assertEqual(fit["fitted"](small, 11.0, cells(small), (640, 420), (90, 24), False), small)
        self.assertGreater(fit["fitted"](small, 11.0, cells(small), (1100, 700), (90, 24), True), small)

    def test_does_not_oscillate(self):
        for width in range(300, 1400, 37):
            for height in range(200, 900, 53):
                settle(11.0, 11.0, (width, height), (90, 24))

    def test_setting_and_targets(self):
        self.assertIsNone(fit["setting"]({"NOCTIS_TERM_FIT": "0"}, {}))
        self.assertIsNone(fit["setting"]({}, {"NOCTIS_TERM_FIT": "off"}))
        self.assertEqual(fit["setting"]({}, {"NOCTIS_TERM_FIT": "100x30"}), (100, 30))
        self.assertEqual(fit["setting"]({"NOCTIS_TERM_FIT": "80x20"}, {"NOCTIS_TERM_FIT": "0"}), (80, 20), "kitty.conf wins")
        self.assertEqual(fit["setting"]({}, {}), (90, 24))
        self.assertEqual(fit["target"]("kitty", (90, 24)), (90, 24))
        self.assertEqual(fit["target"]("noctis-tile-clock", (90, 24)), (18, 6))
        self.assertIsNone(fit["target"]("noctis-tile-matrix", (90, 24)), "cava and cmatrix draw at any size")
        tiles = re.search(r"titles=\((.*?)\)", (ROOT / "desktop/hyprland/bin/noctis-tile").read_text(), re.S)[1]
        self.assertLessEqual(set(fit["TILES"]), set(re.findall(r"\[(\w+)\]", tiles)))


class Configuration(unittest.TestCase):
    def test_loaded_from_where_it_is_installed_without_remote_control(self):
        layout = (ROOT / "build/layout.map").read_text()
        target = re.search(r"^desktop/themes \| (\S+) \|", layout, re.M)[1]
        installed = f"{target}/kitty/noctis_fit.py"
        for name in ("noctis.conf", "tile.conf"):
            text = (KITTY / name).read_text()
            self.assertIn(f"\nwatcher {installed}\n", text, name)
            self.assertNotRegex(text, r"(?m)^allow_remote_control\s+(yes|socket|password)")
            self.assertNotRegex(text, r"(?m)^listen_on\b")
        self.assertRegex((KITTY / "noctis.conf").read_text(), r"(?m)^allow_remote_control no$")


if __name__ == "__main__":
    unittest.main()
