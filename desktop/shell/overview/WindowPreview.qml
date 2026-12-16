pragma ComponentBehavior: Bound
import QtQuick
import Quickshell.Hyprland
import Quickshell.Wayland
import Quickshell.Widgets
import qs.services
import qs.components

// Miniature of one window at its real position. Falls back to its icon when the compositor
// cannot capture it.
Item {
    id: root

    required property var view
    required property HyprlandToplevel modelData
    required property real factor
    readonly property var ipc: modelData.lastIpcObject || ({})
    readonly property var at: ipc.at || [0, 0]
    readonly property var size: ipc.size || [800, 500]
    readonly property string appId: modelData.wayland ? modelData.wayland.appId : ipc.class || ""
    readonly property real homeX: (at[0] - (view.monitor ? view.monitor.x : 0)) * factor
    readonly property real homeY: (at[1] - (view.monitor ? view.monitor.y : 0)) * factor

    x: homeX
    y: homeY
    width: Math.max(24, size[0] * factor)
    height: Math.max(18, size[1] * factor)
    z: area.drag.active ? 10 : 1
    Drag.active: area.drag.active
    Drag.hotSpot: Qt.point(width / 2, height / 2)

    ClippingRectangle {
        anchors.fill: parent
        radius: Math.max(3, Theme.radius * 0.6)
        color: Theme.surface
        border.width: 1
        border.color: area.containsMouse ? Theme.fgDim : Theme.lineStrong

        ScreencopyView {
            id: copy

            anchors.fill: parent
            captureSource: root.modelData.wayland
            live: root.view.up && Theme.animated
        }

        Column {
            anchors.centerIn: parent
            visible: !copy.hasContent
            spacing: 8

            AppIcon {
                anchors.horizontalCenter: parent.horizontalCenter
                size: Math.min(48, root.height * 0.4)
                source: Apps.iconFor(root.appId)
                name: root.modelData.title || root.appId
            }

            Txt {
                anchors.horizontalCenter: parent.horizontalCenter
                visible: root.height > 90
                width: Math.min(implicitWidth, root.width - 16)
                kind: "caption"
                text: root.modelData.title
            }
        }
    }

    IconButton {
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.margins: 5
        visible: area.containsMouse || hovered
        z: 2
        size: 24
        active: true
        icon: "close"
        tip: "Fermer la fenêtre"
        onClicked: Hypr.closeWindow(root.modelData.address)
    }

    MouseArea {
        id: area

        anchors.fill: parent
        hoverEnabled: true
        cursorShape: drag.active ? Qt.ClosedHandCursor : Qt.PointingHandCursor
        drag.target: root
        drag.threshold: 6
        drag.onActiveChanged: {
            if (drag.active)
                root.view.dragged = root.modelData;
        }
        onReleased: {
            if (!drag.active)
                return;
            root.Drag.drop();
            root.view.dragged = null;
            // The window jumps back unless the compositor confirms the move.
            root.x = Qt.binding(() => root.homeX);
            root.y = Qt.binding(() => root.homeY);
        }
        onClicked: {
            Ui.close();
            Hypr.focusWindow(root.modelData.address);
        }
    }
}
