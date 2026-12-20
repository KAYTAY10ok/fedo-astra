pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Wayland
import qs.services

PanelWindow {
    id: root

    required property var modelData
    readonly property string side: ShellState.dock.position
    readonly property bool vertical: side !== "bottom"
    readonly property bool magnify: Prefs.get("dockMagnify") && Theme.animated
    readonly property real growth: magnify ? 0.42 : 0
    readonly property real pad: 8
    readonly property real spacing: 6
    readonly property int slots: 1 + (Hypr.available ? 1 : 0) + entries.length
    // Length left for the slots once the plate, the separator and the gaps are counted.
    readonly property real room: (vertical ? modelData.height - 96 : modelData.width - 32) - pad * 2 - (entries.length > 0 ? spacing + 1 : 0) - spacing * (slots - 1)
    // The chosen size, reduced when the entries would not fit along the screen.
    readonly property real unit: Math.floor(Math.max(20, Math.min(Math.max(28, Math.min(96, ShellState.dock.size)), room / slots)))
    readonly property real thickness: unit + pad * 2
    readonly property int edge: 8
    readonly property bool autohide: ShellState.dock.autohide || Ui.dockHidden
    // The wallpaper carousel uses the same part of the screen.
    readonly property bool covered: Ui.active === "wallpapers" && Ui.screen === screen && side === "bottom"
    readonly property bool revealed: !covered && (!autohide || hover.hovered || menuFor !== null)
    property var menuFor: null
    property real pointer: -1
    // Where the slots start along the dock: magnification is computed from these resting places.
    readonly property real origin: vertical ? shelf.y + plate.y + items.y : shelf.x + plate.x + items.x
    // While the pointer is on the dock, the input region also covers the magnified tiles.
    readonly property real reach: magnify && hover.hovered ? unit * growth : 0

    // Favourites first, then running applications that are not pinned.
    readonly property var entries: {
        const items = Prefs.get("dockFavorites").map(id => Apps.find(id)).filter(e => e).map(e => ({ id: e.id, entry: e, pinned: true, windows: [] }));
        for (const window of ToplevelManager.toplevels.values) {
            if (Apps.isShell(window.appId)) {
                // Each shell window is its own item, drawn with a shell glyph.
                const welcome = window.title === "Bienvenue";
                items.push({ id: "shell:" + (window.title || "Réglages"), entry: null, pinned: false, windows: [window], title: window.title || "Réglages", glyph: welcome ? "noctis" : "gear" });
                continue;
            }
            const entry = Apps.find(window.appId);
            const id = entry ? entry.id : window.appId;
            let item = items.find(i => i.id === id);
            if (!item) {
                item = { id: id, entry: entry, pinned: false, windows: [] };
                items.push(item);
            }
            item.windows.push(window);
        }
        return items;
    }

    function activate(item: var): void {
        if (item.windows.length === 0) {
            Apps.launch(item.entry);
            return;
        }
        // Cycle through the windows of the application.
        const at = item.windows.findIndex(w => w.activated);
        item.windows[(at + 1) % item.windows.length].activate();
    }

    function setPinned(item: var, on: bool): void {
        const list = Prefs.get("dockFavorites").filter(id => {
            const entry = Apps.find(id);
            return entry && entry.id !== item.id;
        });
        Prefs.set("dockFavorites", on ? [...list, item.id] : list);
    }

    screen: modelData
    color: "transparent"
    implicitWidth: thickness + edge + unit * growth + 4
    implicitHeight: thickness + edge + unit * growth + 4
    exclusiveZone: autohide ? 0 : thickness + edge
    WlrLayershell.layer: WlrLayer.Top
    WlrLayershell.namespace: "noctis-dock"
    // Follows only the number of entries and the hover state, never the magnification itself.
    mask: Region {
        x: root.revealed ? shelf.x - (root.side === "right" ? root.reach : 0) : root.side === "right" ? root.width - 2 : root.vertical ? 0 : shelf.x
        y: root.revealed ? shelf.y - (root.vertical ? 0 : root.reach) : root.vertical ? shelf.y : root.height - 2
        width: !root.revealed && root.vertical ? 2 : shelf.width + (root.revealed && root.vertical ? root.reach : 0)
        height: !root.revealed && !root.vertical ? 2 : shelf.height + (root.revealed && !root.vertical ? root.reach : 0)
    }

    anchors {
        bottom: true
        top: root.vertical
        left: root.side !== "right"
        right: root.side !== "left"
    }

    HoverHandler {
        id: hover

        onPointChanged: root.pointer = hovered ? (root.vertical ? point.position.y : point.position.x) : -1
        onHoveredChanged: {
            if (!hovered)
                root.pointer = -1;
        }
    }

    // Hit area: the plate plus the margin to the screen edge, so that the edge itself reacts.
    Item {
        id: shelf

        readonly property real hidden: root.revealed ? 0 : root.thickness + root.edge

        width: root.vertical ? root.thickness + root.edge : plate.width
        height: root.vertical ? plate.height : root.thickness + root.edge
        x: root.side === "left" ? -hidden : root.side === "right" ? root.width - width + hidden : (root.width - width) / 2
        y: root.vertical ? (root.height - height) / 2 : root.height - height + hidden
        opacity: root.revealed ? 1 : 0

        Behavior on x {
            enabled: root.vertical
            NumberAnimation {
                duration: Theme.normal
                easing.type: Easing.OutCubic
            }
        }

        Behavior on y {
            enabled: !root.vertical
            NumberAnimation {
                duration: Theme.normal
                easing.type: Easing.OutCubic
            }
        }

        Behavior on opacity {
            NumberAnimation {
                duration: Theme.normal
            }
        }

        Rectangle {
            id: plate

            width: root.vertical ? root.thickness : items.implicitWidth + root.pad * 2
            height: root.vertical ? items.implicitHeight + root.pad * 2 : root.thickness
            x: root.side === "left" ? root.edge : 0
            radius: Math.min(root.thickness / 2.6, Theme.radiusPanel + 6)
            color: Theme.panel
            border.width: 1
            border.color: Theme.line

            Grid {
                id: items

                anchors.centerIn: parent
                columns: root.vertical ? 1 : Math.max(1, root.slots + 1)
                spacing: root.spacing
                horizontalItemAlignment: Grid.AlignHCenter
                verticalItemAlignment: Grid.AlignVCenter

                DockButton {
                    dock: root
                    icon: "apps"
                    tip: "Applications"
                    onActivated: {
                        Ui.launcherMode = "apps";
                        Ui.toggle("launcher", root.screen, -1);
                    }
                }

                DockButton {
                    dock: root
                    icon: "overview"
                    tip: "Vue d'ensemble"
                    visible: Hypr.available
                    onActivated: Ui.toggle("overview", root.screen, -1)
                }

                Rectangle {
                    visible: root.entries.length > 0
                    width: root.vertical ? root.unit * 0.6 : 1
                    height: root.vertical ? 1 : root.unit * 0.6
                    color: Theme.lineStrong
                }

                Repeater {
                    model: ScriptModel {
                        values: root.entries
                        objectProp: "id"
                    }

                    DockItem {
                        dock: root
                    }
                }
            }
        }
    }

    LazyLoader {
        active: root.menuFor !== null

        DockMenu {
            dock: root
        }
    }
}
