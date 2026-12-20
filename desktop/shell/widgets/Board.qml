pragma Singleton
import QtQuick
import Quickshell
import qs.services
import "catalog.js" as Catalog

// The list of desktop widgets of the active profile, and everything that changes it. The editor
// on the desktop and the settings page both go through here; Editor saves and applies.
//
// Widgets sit on a grid of cells (catalog.js) and never cover each other. Each entry keeps its
// generic place as fractions of the screen (x, y, w, h) and, in `config.place`, the cells it
// covers on each screen and resolution where it was arranged: { "<screen>_<w>x<h>": [col, row, cols, rows] }.
// A screen without its own place starts from the generic one; collisions are then resolved by
// moving widgets to the nearest free cells.
Singleton {
    id: root

    readonly property var entries: Editor.value("shell.widgets", [])
    property int selected: -1
    // Widget being moved or resized on one screen: { index, key, cells }.
    property var moving: null
    // List to come back to when the user cancels the current editing session.
    property var before: null
    readonly property bool dirty: before !== null && JSON.stringify(before) !== JSON.stringify(entries)
    // Layouts already resolved, by screen key.
    property var memo: ({})

    function begin(): void {
        before = entries;
        selected = -1;
    }

    function cancel(): void {
        moving = null;
        if (dirty)
            Editor.commit("shell.widgets", before);
        end();
    }

    function end(): void {
        before = null;
        selected = -1;
        moving = null;
        Ui.editWidgets = false;
    }

    function at(index: int): var {
        return entries[index] || {};
    }

    function onScreen(entry: var, name: string): bool {
        return !entry.monitor || entry.monitor === "*" || entry.monitor === name;
    }

    function shownOn(entry: var, name: string): bool {
        return Catalog.kind(entry.id) !== null && entry.enabled !== false && onScreen(entry, name);
    }

    function kindName(id: string): string {
        const kind = Catalog.kind(id);
        return kind ? kind.id : id;
    }

    function indexOf(id: string): int {
        return entries.findIndex(e => kindName(e.id) === id);
    }

    function isOn(id: string): bool {
        return entries.some(e => kindName(e.id) === id && e.enabled !== false);
    }

    // Name under which the places of one screen at one resolution are stored.
    function screenKey(name: string, width: real, height: real): string {
        const clean = String(name || "screen").replace(/[^A-Za-z0-9_-]+/g, "-").slice(0, 24);
        return (/^[A-Za-z]/.test(clean) ? clean : "s" + clean) + "_" + Math.round(width) + "x" + Math.round(height);
    }

    function placeOf(entry: var, key: string): var {
        const p = entry.config && entry.config.place ? entry.config.place[key] : null;
        if (!Array.isArray(p) || p.length !== 4 || !p.every(n => typeof n === "number" && isFinite(n)))
            return null;
        return { col: p[0], row: p[1], cols: p[2], rows: p[3] };
    }

    // Pixel rectangle of the generic place, never smaller than the widget can draw.
    function generic(entry: var, width: real, height: real): var {
        const kind = Catalog.kind(entry.id);
        const least = kind ? kind.least : [80, 40];
        const size = kind ? kind.size : [240, 140];
        const w = Math.min(width, Math.max(least[0], Math.round(entry.w === undefined ? size[0] : entry.w * width)));
        const h = Math.min(height, Math.max(least[1], Math.round(entry.h === undefined ? size[1] : entry.h * height)));
        return { x: Math.round((entry.x || 0) * width), y: Math.round((entry.y || 0) * height), width: w, height: h };
    }

    // Cells that no widget may cover: the bar, when it stays on screen.
    function reserved(g: var, height: real): var {
        const extent = ShellState.bar.autohide ? 0 : ShellState.barExtent;
        if (extent <= 0)
            return [];
        if (ShellState.bar.position === "top") {
            const rows = Math.ceil((extent - g.y) / Catalog.CELL);
            return rows > 0 ? [{ col: 0, row: 0, cols: g.cols, rows: rows }] : [];
        }
        const first = Math.floor((height - extent - g.y) / Catalog.CELL);
        return first < g.rows ? [{ col: 0, row: first, cols: g.cols, rows: g.rows - first }] : [];
    }

    // Where every widget goes on one screen: { key, grid, blocked, cells[index], boxes[index] }.
    // A widget that is not on that screen, or that fits nowhere, has null.
    function layout(name: string, width: real, height: real): var {
        const key = screenKey(name, width, height);
        const g = Catalog.grid(width, height);
        const blocked = reserved(g, height);
        const stamp = JSON.stringify(blocked);
        const known = memo[key];
        if (known && known.entries === entries && known.moving === moving && known.stamp === stamp)
            return known;
        const shown = [];
        entries.forEach((e, i) => {
            if (shownOn(e, name))
                shown.push(i);
        });
        // The widget in hand first, then those already arranged on this screen, then the others.
        const rank = i => moving !== null && moving.index === i && moving.key === key ? 0 : placeOf(entries[i], key) ? 1 : 2;
        const order = shown.slice().sort((a, b) => rank(a) - rank(b) || a - b);
        const wanted = order.map(i => {
            const least = Catalog.least(g, Catalog.kind(entries[i].id));
            if (rank(i) === 0)
                return { cells: moving.cells, least: least };
            return { cells: placeOf(entries[i], key) || Catalog.toCells(g, generic(entries[i], width, height)), least: least };
        });
        const cells = Catalog.resolve(g, wanted, blocked);
        const result = { entries: entries, moving: moving, stamp: stamp, key: key, grid: g, blocked: blocked, cells: [], boxes: [] };
        order.forEach((i, n) => {
            result.cells[i] = cells[n];
            result.boxes[i] = cells[n] ? Catalog.toPixels(g, cells[n]) : null;
        });
        memo[key] = result;
        return result;
    }

    function layoutOn(screen: var): var {
        return layout(screen.name, screen.width, screen.height);
    }

    function screenName(width: real, height: real): string {
        const screen = Quickshell.screens.find(s => s.width === width && s.height === height);
        return screen ? screen.name : "";
    }

    function box(entry: var, plan: var): rect {
        let index = entries.indexOf(entry);
        if (index < 0)
            index = entries.findIndex(e => JSON.stringify(e) === JSON.stringify(entry));
        const b = index >= 0 ? plan.boxes[index] : null;
        return b ? Qt.rect(b.x, b.y, b.width, b.height) : Qt.rect(0, 0, 0, 0);
    }

    // Pixel rectangle of an entry on a screen; empty when it is not shown there.
    function rectOn(entry: var, screen: var): rect {
        return box(entry, layoutOn(screen));
    }

    // Same, for callers that only know the size of the screen.
    function rect(entry: var, width: real, height: real): rect {
        return box(entry, layout(screenName(width, height), width, height));
    }

    // Cells taken on a screen by everything but one widget.
    function taken(index: int, screen: var): var {
        const plan = layoutOn(screen);
        return plan.blocked.concat(plan.cells.filter((c, i) => c && i !== index));
    }

    function share(value: real, total: real): real {
        return Math.round(value / total * 100000) / 100000;
    }

    // Copy of an entry placed on the given cells of one screen; `everywhere` also moves its
    // generic place, used by the screens where it was never arranged.
    function placed(entry: var, key: string, c: var, g: var, screen: var, everywhere: bool): var {
        const place = Object.assign({}, entry.config && entry.config.place);
        delete place[key];
        const keys = Object.keys(place);
        while (keys.length >= 16)
            delete place[keys.shift()];
        place[key] = [c.col, c.row, c.cols, c.rows];
        const next = Object.assign({}, entry, { config: Object.assign({}, entry.config, { place: place }) });
        if (everywhere) {
            const r = Catalog.toPixels(g, c);
            Object.assign(next, { x: share(r.x, screen.width), y: share(r.y, screen.height), w: share(r.width, screen.width), h: share(r.height, screen.height) });
        }
        return next;
    }

    function save(next: var): void {
        Editor.commit("shell.widgets", next);
    }

    function patch(index: int, changes: var): void {
        if (index < 0 || index >= entries.length)
            return;
        save(entries.map((e, i) => i === index ? Object.assign({}, e, changes) : e));
    }

    // Shows a widget on new cells while it is being moved; nothing is saved before drop().
    function drag(index: int, screen: var, cells: var): void {
        moving = { index: index, key: layoutOn(screen).key, cells: cells };
    }

    // Saves the layout of the screen as it is shown, so that it stays the same on the next start.
    function drop(screen: var): void {
        if (moving === null)
            return;
        const plan = layoutOn(screen);
        const index = moving.index;
        const next = entries.map((e, i) => plan.cells[i] ? placed(e, plan.key, plan.cells[i], plan.grid, screen, i === index) : e);
        moving = null;
        save(next);
    }

    // Puts every widget of the screen in tidy columns from the right edge, none covering another.
    function arrange(screen: var): void {
        const plan = layoutOn(screen);
        const g = plan.grid;
        const shown = [];
        entries.forEach((e, i) => {
            if (shownOn(e, screen.name))
                shown.push(i);
        });
        const wanted = shown.map(i => {
            const kind = Catalog.kind(entries[i].id);
            return { cells: plan.cells[i] || Catalog.defaultCells(g, kind, screen.width, screen.height), least: Catalog.least(g, kind) };
        });
        const cells = Catalog.arrange(g, wanted, plan.blocked);
        const next = entries.slice();
        shown.forEach((i, n) => {
            if (cells[n])
                next[i] = placed(entries[i], plan.key, cells[n], g, screen, true);
        });
        moving = null;
        save(next);
    }

    function setOption(index: int, key: string, value: var): void {
        patch(index, { config: Object.assign({}, entries[index].config, { [key]: value }) });
    }

    function remove(index: int): void {
        selected = -1;
        moving = null;
        save(entries.filter((e, i) => i !== index));
    }

    function setEnabled(id: string, on: bool, screen: var): void {
        const index = indexOf(id);
        if (index >= 0)
            patch(index, { enabled: on });
        else if (on)
            add(id, screen);
    }

    function add(id: string, screen: var): void {
        const index = indexOf(id);
        const target = screen || Ui.focusedScreen;
        if (index >= 0) {
            if (entries[index].enabled === false)
                patch(index, { enabled: true });
            selected = index;
            return;
        }
        const kind = Catalog.kind(id);
        if (!kind || !target)
            return;
        const plan = layoutOn(target);
        const g = plan.grid;
        const spot = Catalog.arrange(g, [{ cells: Catalog.defaultCells(g, kind, target.width, target.height), least: Catalog.least(g, kind) }], taken(-1, target))[0];
        const entry = { id: id, enabled: true, monitor: "*", x: 0, y: 0, w: share(kind.size[0], target.width), h: share(kind.size[1], target.height), config: {} };
        save([...entries, spot ? placed(entry, plan.key, spot, g, target, true) : entry]);
        selected = entries.length - 1;
    }
}
