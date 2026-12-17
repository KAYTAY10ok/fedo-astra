pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Wayland
import Quickshell.Hyprland
import qs.services
import qs.components

PanelWindow {
    id: root

    required property var modelData
    readonly property bool editing: Ui.editWidgets
    property bool typing: false
    readonly property var monitor: Hypr.available ? Hyprland.monitorFor(modelData) : null
    readonly property var workspace: monitor ? monitor.activeWorkspace : null
    readonly property bool hiddenByFullscreen: workspace !== null && workspace.hasFullscreen
    // Rectangles of the windows on the visible workspace, relative to this screen.
    readonly property var windows: {
        if (editing || workspace === null)
            return [];
        return workspace.toplevels.values.map(t => t.lastIpcObject).filter(w => w && w.at && w.size && w.hidden !== true).map(w => ({
            x: w.at[0] - modelData.x, y: w.at[1] - modelData.y, w: w.size[0], h: w.size[1]
        }));
    }
    property var hot: []

    function covered(box: rect): bool {
        const inside = (x, y) => windows.some(w => x >= w.x && x <= w.x + w.w && y >= w.y && y <= w.y + w.h);
        for (let i = 0; i < 5; i++) {
            for (let j = 0; j < 4; j++) {
                if (!inside(box.x + box.width * (i + 0.5) / 5, box.y + box.height * (j + 0.5) / 4))
                    return false;
            }
        }
        return true;
    }

    function collect(): void {
        const shown = Array.from({ length: board.count }, (_, i) => board.itemAt(i)).filter(i => i && i.interactive && i.visible);
        hot = shown.map(i => i.zone);
        typing = shown.some(i => i.typing);
    }

    screen: modelData
    color: "transparent"
    exclusionMode: ExclusionMode.Ignore
    anchors {
        top: true
        bottom: true
        left: true
        right: true
    }
    WlrLayershell.namespace: "noctis-widget"
    WlrLayershell.layer: editing ? WlrLayer.Overlay : WlrLayer.Bottom
    WlrLayershell.keyboardFocus: editing ? WlrKeyboardFocus.Exclusive : typing ? WlrKeyboardFocus.OnDemand : WlrKeyboardFocus.None
    // Only the widgets that react to clicks take the pointer; the desktop keeps the rest.
    mask: editing ? null : clicks

    Region {
        id: clicks

        regions: root.hot
    }

    Rectangle {
        anchors.fill: parent
        visible: opacity > 0
        opacity: root.editing ? 1 : 0
        // The light veil hides the wallpaper, which is what widgets are placed against.
        color: Theme.dark ? Theme.veil : Theme.alpha(Theme.bg, 0.45)

        Behavior on opacity {
            NumberAnimation {
                duration: Theme.normal
            }
        }
    }

    Loader {
        id: editor

        anchors.fill: parent
        active: root.editing
        focus: true
        z: 2

        sourceComponent: WidgetEditor {
            screen: root.modelData
        }
    }

    Repeater {
        id: board

        // A count rather than the list itself: a change then updates the widgets in place.
        model: Board.entries.length
        onItemAdded: Qt.callLater(root.collect)
        onItemRemoved: Qt.callLater(root.collect)

        WidgetHost {
            required property int index

            entry: Board.at(index)
            screen: root.modelData
            editing: root.editing
            suspended: root.hiddenByFullscreen || root.covered(Qt.rect(x, y, width, height))
            onZoneChanged: Qt.callLater(root.collect)
            onVisibleChanged: Qt.callLater(root.collect)
            onInteractiveChanged: Qt.callLater(root.collect)
            onTypingChanged: Qt.callLater(root.collect)
        }
    }
}
