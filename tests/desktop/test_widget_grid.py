"""Placement grid of the desktop widgets (desktop/shell/widgets/catalog.js), run with node.

Run from the repository: python3 -m unittest discover -s tests/desktop
Skipped where node is absent.
"""
import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "desktop/shell/widgets/catalog.js"
PROFILES = ROOT / "profiles/graphics"
sys.path.insert(0, str(ROOT / "cli"))

from noctis import schema  # noqa: E402

SCREENS = [(1920, 1080), (1280, 720), (1366, 768), (1024, 600), (2560, 1440)]

# Same steps as Board.layout(): generic place -> cells -> resolution of the collisions.
SCRIPT = r"""
const fs = require("fs");
eval(fs.readFileSync(process.argv[1], "utf8").replace(".pragma library", "") +
     "\n;globalThis.C = { grid, toCells, toPixels, least, resolve, arrange, stretch, slide, overlaps, fits, kind, defaultCells };");
const input = JSON.parse(fs.readFileSync(0, "utf8"));
function generic(e, width, height) {
    const k = C.kind(e.id), least = k ? k.least : [80, 40], size = k ? k.size : [240, 140];
    const w = Math.min(width, Math.max(least[0], Math.round(e.w === undefined ? size[0] : e.w * width)));
    const h = Math.min(height, Math.max(least[1], Math.round(e.h === undefined ? size[1] : e.h * height)));
    return { x: Math.round((e.x || 0) * width), y: Math.round((e.y || 0) * height), width: w, height: h };
}
const out = input.cases.map(c => {
    const g = C.grid(c.width, c.height);
    const blocked = [{ col: 0, row: 0, cols: g.cols, rows: Math.ceil((44 - g.y) / 24) }];
    const wanted = c.widgets.map(e => ({ cells: C.toCells(g, generic(e, c.width, c.height)), least: C.least(g, C.kind(e.id)) }));
    const resolved = C.resolve(g, wanted, blocked);
    const arranged = C.arrange(g, resolved.map((r, i) => ({ cells: r || wanted[i].cells, least: wanted[i].least })), blocked);
    return { grid: g, blocked, least: wanted.map(w => w.least), resolved, arranged,
             pixels: resolved.map(r => r && C.toPixels(g, r)) };
});
const g = C.grid(1920, 1080);
const a = { col: 10, row: 10, cols: 10, rows: 10 }, b = { col: 25, row: 10, cols: 10, rows: 10 };
console.log(JSON.stringify({ cases: out, stretch: C.stretch(g, a, { col: 10, row: 10, cols: 30, rows: 10 }, [b]),
                             slide: C.slide(g, a, 1, 0, [{ col: 11, row: 10, cols: 10, rows: 10 }]) }));
"""


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class Grid(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cases = []
        for file in sorted(PROFILES.glob("*.json")):
            widgets = [w for w in json.loads(file.read_text("utf-8"))["shell"]["widgets"] if w.get("enabled", True)]
            # Hand-made overlap, as an old profile may have.
            widgets.append({"id": "clock", "x": 0.83, "y": 0.08, "w": 0.14, "h": 0.2})
            for width, height in SCREENS:
                cases.append({"profile": file.stem, "width": width, "height": height, "widgets": widgets})
        answer = subprocess.run(["node", "-e", SCRIPT, str(CATALOG)], input=json.dumps({"cases": cases}),
                                capture_output=True, text=True, check=True)
        cls.cases, cls.result = cases, json.loads(answer.stdout)

    def assert_apart(self, boxes, blocked, label):
        boxes = [b for b in boxes if b]
        for index, one in enumerate(boxes):
            for other in boxes[index + 1:] + blocked:
                self.assertFalse(one["col"] < other["col"] + other["cols"] and other["col"] < one["col"] + one["cols"]
                                 and one["row"] < other["row"] + other["rows"] and other["row"] < one["row"] + one["rows"],
                                 f"{label}: {one} covers {other}")

    def test_no_widget_covers_another(self):
        for case, out in zip(self.cases, self.result["cases"]):
            label = f"{case['profile']} {case['width']}x{case['height']}"
            with self.subTest(label):
                self.assert_apart(out["resolved"], out["blocked"], label)
                self.assert_apart(out["arranged"], out["blocked"], label + " arranged")

    def test_widgets_stay_on_screen_and_readable(self):
        for case, out in zip(self.cases, self.result["cases"]):
            g = out["grid"]
            for box, least in zip(out["resolved"], out["least"]):
                if box is None:
                    continue
                with self.subTest(f"{case['profile']} {case['width']}x{case['height']}", box=box):
                    self.assertGreaterEqual(min(box["col"], box["row"]), 0)
                    self.assertLessEqual(box["col"] + box["cols"], g["cols"])
                    self.assertLessEqual(box["row"] + box["rows"], g["rows"])
                    self.assertGreaterEqual(box["cols"], least["cols"])
                    self.assertGreaterEqual(box["rows"], least["rows"])

    def test_every_widget_finds_room_on_a_laptop(self):
        for case, out in zip(self.cases, self.result["cases"]):
            if case["width"] >= 1280:
                self.assertNotIn(None, out["resolved"], f"{case['profile']} {case['width']}x{case['height']}")

    def test_resize_stops_at_the_neighbour(self):
        self.assertEqual(self.result["stretch"], {"col": 10, "row": 10, "cols": 15, "rows": 10})

    def test_keyboard_jumps_over_a_neighbour(self):
        self.assertEqual(self.result["slide"], {"col": 21, "row": 10, "cols": 10, "rows": 10})

    def test_places_pass_the_profile_schema(self):
        widget = {"id": "calendar", "x": 0.8, "y": 0.1, "w": 0.15, "h": 0.25,
                  "config": {"place": {"eDP-1_1920x1080": [60, 2, 12, 13], "HDMI-A-1_1280x720": [40, 2, 12, 11]}}}
        document = json.loads((PROFILES / "freeform.json").read_text("utf-8"))
        document["shell"]["widgets"] = [widget]
        self.assertEqual(schema.validate(document), [])


if __name__ == "__main__":
    unittest.main()
