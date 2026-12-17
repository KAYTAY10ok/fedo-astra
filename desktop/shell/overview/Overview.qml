pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Hyprland
import Quickshell.Wayland
import qs.services
import qs.components

// Workspace overview: live window previews, click to switch, drag a window to another workspace.
PanelWindow {
    id: root

    property bool up: false
    property var dragged: null
    property int hoveredWorkspace: -1
    readonly property PointerGuard pointer: PointerGuard {}
    property int keyIndex: Math.max(0, ids.indexOf(activeId))
    readonly property var monitor: Hyprland.monitors.values.find(m => m.name === root.screen?.name) || null
    readonly property int activeId: monitor && monitor.activeWorkspace ? monitor.activeWorkspace.id : 1
    readonly property var ids: {
        const used = Hyprland.workspaces.values.filter(w => w.id > 0).map(w => w.id);
        const all = new Set([...used, activeId]);
        for (let i = 1; i <= 4; i++)
            all.add(i);
        // One spare workspace to drop windows on.
        all.add(Math.max(...all) + 1);
        return [...all].sort((a, b) => a - b).slice(0, 12);
    }
    readonly property int columns: ids.length <= 4 ? 2 : ids.length <= 9 ? 3 : 4
    readonly property int rows: Math.ceil(ids.length / columns)
    readonly property real ratio: screen.height / screen.width
    readonly property real cellWidth: Math.min((width - 120 - (columns - 1) * 20) / columns, (height - 200 - (rows - 1) * 48) / rows / ratio)

    function go(id: int): void {
        Ui.close();
        Hypr.focusWorkspace(id);
    }

    screen: Ui.screen
    color: "transparent"
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.namespace: "noctis-popup"
    WlrLayershell.keyboardFocus: up ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
    Component.onCompleted: {
        // In this order: Quickshell 0.2 crashes on a window whose workspace it does not know yet.
        Hyprland.refreshWorkspaces();
        Hyprland.refreshToplevels();
        up = Qt.binding(() => Ui.active === "overview");
    }

    anchors {
        top: true
        bottom: true
        left: true
        right: true
    }

    Rectangle {
        anchors.fill: parent
        color: Theme.veil
        opacity: root.up ? 1 : 0

        Behavior on opacity {
            NumberAnimation {
                duration: Theme.normal
            }
        }

        MouseArea {
            anchors.fill: parent
            onClicked: Ui.close()
        }
    }

    Empty {
        anchors.centerIn: parent
        visible: !Hypr.available
        icon: "overview"
        text: "La vue d'ensemble demande une session Hyprland."
    }

    Grid {
        id: grid

        visible: Hypr.available
        anchors.centerIn: parent
        columns: root.columns
        columnSpacing: 20
        rowSpacing: 18
        opacity: root.up ? 1 : 0
        scale: root.up ? 1 : 1.04

        Behavior on opacity {
            NumberAnimation {
                duration: Theme.normal
            }
        }

        Behavior on scale {
            NumberAnimation {
                duration: Theme.slow
                easing.type: Easing.OutCubic
            }
        }

        Repeater {
            model: root.ids

            WorkspaceCell {
                view: root
            }
        }
    }

    Item {
        focus: true
        Keys.onPressed: event => {
            const n = root.ids.length;
            event.accepted = true;
            if (event.key === Qt.Key_Escape)
                Ui.close();
            else if (event.key === Qt.Key_Left || event.key === Qt.Key_Backtab)
                root.keyIndex = (root.keyIndex + n - 1) % n;
            else if (event.key === Qt.Key_Right || event.key === Qt.Key_Tab)
                root.keyIndex = (root.keyIndex + 1) % n;
            else if (event.key === Qt.Key_Up)
                root.keyIndex = Math.max(0, root.keyIndex - root.columns);
            else if (event.key === Qt.Key_Down)
                root.keyIndex = Math.min(n - 1, root.keyIndex + root.columns);
            else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter)
                root.go(root.ids[root.keyIndex]);
            else if (event.key >= Qt.Key_1 && event.key <= Qt.Key_9)
                root.go(event.key - Qt.Key_0);
            else
                event.accepted = false;
        }
    }
}
