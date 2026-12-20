"""Noctis: a smaller font instead of folded lines, in a kitty window that gets small.

kitty loads this file with the "watcher" line of noctis.conf (and tile.conf). It runs inside kitty:
no remote control, no socket. When a window changes size, the font size of its OS window is chosen
so that it shows at least a number of columns and lines: 90 x 24 for a terminal (the full
fastfetch with the Noctis logo), what the program of a layout tile needs for a tile. The size never
goes under 6.5 pt, nor above the font_size of the configuration; it grows back with the window.

Each OS window has its own size: the other windows do not change. A window split in several
terminals, or whose font was changed by hand (ctrl+shift+= or -), is left as it is; the reset
shortcut (ctrl+shift+backspace) hands it back.

To turn it off, or choose other numbers, in ~/.config/kitty/kitty.conf:
    env NOCTIS_TERM_FIT=0        # never change the font size
    env NOCTIS_TERM_FIT=100x30   # columns x lines wanted in a terminal
The same variable in kitty's environment works too; the line of kitty.conf wins.
"""
import math
import os
import time

MINIMUM = 6.5
STEP = 0.25
TERMINAL = (90, 24)
# Tiles of the layout presets (class "noctis-tile-<id>", see noctis-tile). cava and cmatrix draw at
# any size: their tile keeps its font.
TILES = {
    "fetch": (56, 18),  # fastfetch without a logo, or with the small one
    "gpu": (56, 18),  # nvtop, or fastfetch when there is no graphics card to show
    "system": (60, 12),  # a btop preset with the processor and the memory
    "clock": (18, 6),  # the pixel clock (17 columns) and its date
}
DELAY = 0.06
# More changes than this in BURST seconds is a loop: the window is left alone for a while.
CHANGES, BURST = 10, 3.0

_windows = {}


def setting(conf_env=None, environ=None):
    """None: off. Otherwise the (columns, lines) wanted in a terminal."""
    value = None
    if conf_env:
        value = conf_env.get("NOCTIS_TERM_FIT")
    if value is None:
        value = (os.environ if environ is None else environ).get("NOCTIS_TERM_FIT")
    value = (value or "").strip().lower()
    if value in ("0", "no", "off", "false"):
        return None
    columns, _, lines = value.partition("x")
    if columns.isdigit() and lines.isdigit() and int(columns) > 0 and int(lines) > 0:
        return int(columns), int(lines)
    return TERMINAL


def target(wm_class, terminal):
    """(columns, lines) wanted in an OS window of this class, None when its font stays as it is."""
    if wm_class and wm_class.startswith("noctis-tile-"):
        return TILES.get(wm_class[len("noctis-tile-"):])
    return terminal


def fitted(current, base, cell, room, wanted, may_grow):
    """Font size for a window of "room" pixels (width, height) whose cells measure "cell" at the
    "current" size. A cell is about proportional to the font size."""
    (cell_width, cell_height), (width, height), (columns, lines) = cell, room, wanted
    if cell_width <= 0 or cell_height <= 0 or width <= 0 or height <= 0:
        return current
    ceiling = max(base, MINIMUM)
    ideal = current * min(width / (columns * cell_width), height / (lines * cell_height))
    ideal = min(ceiling, max(MINIMUM, math.floor(ideal / STEP + 1e-6) * STEP))
    if width // cell_width >= columns and height // cell_height >= lines:
        # It fits: never smaller, larger only when the window itself grew.
        return max(current, min(ideal, ceiling)) if may_grow and current < ceiling else min(current, ceiling)
    # It does not: at least one step down, even when the estimate is a little off.
    return max(MINIMUM, min(ideal, current - STEP))


def _room(geometry):
    spare = geometry.compensatory
    return (geometry.right - geometry.left + spare.left + spare.right,
            geometry.bottom - geometry.top + spare.top + spare.bottom)


def _fit(boss, os_window_id):
    from kitty.fast_data_types import cell_size_for_window, get_options, os_window_font_size

    state = _windows.get(os_window_id)
    if state is None:
        return
    state["timer"] = None
    manager = boss.os_window_map.get(os_window_id)
    if manager is None:
        _windows.pop(os_window_id, None)
        return
    options = get_options()
    terminal = setting(getattr(options, "env", None))
    wanted = target(getattr(manager, "wm_class", ""), terminal) if terminal else None
    tab = manager.active_tab
    window = tab.active_window if tab is not None else None
    if wanted is None or window is None or tab.num_window_groups != 1:
        return
    current = os_window_font_size(os_window_id)
    base = options.font_size
    if not current:
        return
    if state["size"] is not None and abs(current - state["size"]) > 1e-3 and abs(current - base) > 1e-3:
        return  # changed by hand
    room = _room(window.geometry)
    if state["settling"]:
        # The first size seen after a change of font is the reference: a tab bar, whose height
        # follows the font, must not make it grow again.
        state["settling"] = False
        state["room"] = room
    may_grow = state["room"] is None or room[0] > state["room"][0] + 2 or room[1] > state["room"][1] + 2
    state["room"] = room
    size = fitted(current, base, cell_size_for_window(os_window_id), room, wanted, may_grow)
    state["size"] = current
    if abs(size - current) < 1e-3:
        return
    now = time.monotonic()
    state["changes"] = [moment for moment in state["changes"] if now - moment < BURST] + [now]
    if len(state["changes"]) > CHANGES:
        return
    state["size"] = size
    state["settling"] = True
    change = getattr(boss, "_change_font_size", None)
    if callable(change):
        change({os_window_id: size})
    else:
        os_window_font_size(os_window_id, size)
        manager.resize()


def on_resize(boss, window, data):
    """kitty calls it before the new geometry is stored: the fit runs a moment later, once for a
    burst of resizes, outside the layout that is in progress."""
    from kitty.fast_data_types import add_timer

    os_window_id = window.os_window_id
    state = _windows.setdefault(os_window_id, {"size": None, "room": None, "settling": False, "timer": None, "changes": []})
    if state["timer"] is not None:
        return

    def run(timer_id=None):
        try:
            _fit(boss, os_window_id)
        finally:
            if os_window_id in _windows:
                _windows[os_window_id]["timer"] = None

    state["timer"] = add_timer(run, DELAY, False)
