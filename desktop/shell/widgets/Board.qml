pragma Singleton
import QtQuick
import Quickshell
import qs.services
import "catalog.js" as Catalog

// The list of desktop widgets of the active profile, and everything that changes it. The editor
// on the desktop and the settings page both go through here; Editor saves and applies.
Singleton {
    id: root

    readonly property var entries: Editor.value("shell.widgets", [])
    property int selected: -1
    // Geometry of the widget being dragged: { index, values }.
    property var moving: null
    // List to come back to when the user cancels the current editing session.
    property var before: null
    readonly property bool dirty: before !== null && JSON.stringify(before) !== JSON.stringify(entries)

    function begin(): void {
        before = entries;
        selected = -1;
    }

    function cancel(): void {
        if (dirty)
            Editor.commit("shell.widgets", before);
        end();
    }

    function end(): void {
        before = null;
        selected = -1;
        Ui.editWidgets = false;
    }

    function at(index: int): var {
        const entry = entries[index] || {};
        return moving !== null && moving.index === index ? Object.assign({}, entry, moving.values) : entry;
    }

    function onScreen(entry: var, name: string): bool {
        return !entry.monitor || entry.monitor === "*" || entry.monitor === name;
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

    // Pixel rectangle of an entry, never smaller than the widget can draw and always on screen.
    function rect(entry: var, width: real, height: real): rect {
        const kind = Catalog.kind(entry.id);
        const least = kind ? kind.least : [80, 40];
        const size = kind ? kind.size : [240, 140];
        const w = Math.min(width, Math.max(least[0], Math.round(entry.w === undefined ? size[0] : entry.w * width)));
        const h = Math.min(height, Math.max(least[1], Math.round(entry.h === undefined ? size[1] : entry.h * height)));
        return Qt.rect(Math.max(0, Math.min(width - w, Math.round((entry.x || 0) * width))), Math.max(0, Math.min(height - h, Math.round((entry.y || 0) * height))), w, h);
    }

    function share(value: real, total: real): real {
        return Math.round(value / total * 100000) / 100000;
    }

    function save(next: var): void {
        Editor.commit("shell.widgets", next);
    }

    function patch(index: int, changes: var): void {
        if (index < 0 || index >= entries.length)
            return;
        save(entries.map((e, i) => i === index ? Object.assign({}, e, changes) : e));
    }

    function drag(index: int, box: rect, width: real, height: real): void {
        moving = { index: index, values: { x: share(box.x, width), y: share(box.y, height), w: share(box.width, width), h: share(box.height, height) } };
    }

    function drop(): void {
        const last = moving;
        if (last !== null)
            patch(last.index, last.values);
        moving = null;
    }

    function setOption(index: int, key: string, value: var): void {
        patch(index, { config: Object.assign({}, entries[index].config, { [key]: value }) });
    }

    function remove(index: int): void {
        selected = -1;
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
        const spot = freeSpot(kind.size[0], kind.size[1], target);
        const entry = {
            id: id, enabled: true, monitor: "*",
            x: share(spot.x, target.width), y: share(spot.y, target.height), w: share(kind.size[0], target.width), h: share(kind.size[1], target.height),
            config: {}
        };
        save([...entries, entry]);
        selected = entries.length - 1;
    }

    // First place, from the top right corner, where a widget of that size covers no other.
    function freeSpot(w: real, h: real, screen: var): point {
        const gap = 16;
        const top = (ShellState.bar.position === "top" ? ShellState.barExtent : 0) + gap;
        const taken = entries.filter(e => e.enabled !== false && onScreen(e, screen.name)).map(e => rect(e, screen.width, screen.height));
        for (let x = screen.width - w - gap * 2; x >= gap; x -= 24) {
            for (let y = top; y + h + gap <= screen.height; y += 24) {
                if (!taken.some(t => x < t.x + t.width + gap && x + w + gap > t.x && y < t.y + t.height + gap && y + h + gap > t.y))
                    return Qt.point(x, y);
            }
        }
        return Qt.point(Math.round((screen.width - w) / 2), Math.round((screen.height - h) / 2));
    }
}
