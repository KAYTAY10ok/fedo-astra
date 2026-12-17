pragma ComponentBehavior: Bound
import QtQuick
import Quickshell.Hyprland
import qs.services
import qs.components

Item {
    id: root

    required property var view
    required property int modelData
    required property int index
    readonly property int workspaceId: modelData
    readonly property bool current: workspaceId === view.activeId
    readonly property bool target: drop.containsDrag
    readonly property var workspace: Hyprland.workspaces.values.find(w => w.id === workspaceId) || null
    readonly property var windows: Hyprland.toplevels.values.filter(t => t.workspace && t.workspace.id === workspaceId)
    readonly property real factor: view.cellWidth / view.screen.width

    width: view.cellWidth
    height: view.cellWidth * view.ratio + 30
    // Keep the source cell above its neighbours while one of its windows is dragged out.
    z: view.dragged && windows.includes(view.dragged) ? 2 : 1

    Rectangle {
        id: desk

        width: parent.width
        height: parent.width * root.view.ratio
        radius: Theme.radiusCard
        color: Theme.alpha(Theme.bgAlt, 0.72)
        border.width: root.target || root.index === root.view.keyIndex ? 2 : 1
        border.color: root.target ? Theme.accent : root.index === root.view.keyIndex ? Theme.lineStrong : Theme.line

        MouseArea {
            id: area

            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onPositionChanged: mouse => {
                if (root.view.pointer.moved(area, mouse))
                    root.view.keyIndex = root.index;
            }
            onClicked: root.view.go(root.workspaceId)
        }

        DropArea {
            id: drop

            anchors.fill: parent
            onDropped: {
                const window = root.view.dragged;
                if (window && (!window.workspace || window.workspace.id !== root.workspaceId))
                    Hypr.moveWindow(window.address, root.workspaceId);
            }
        }

        Icon {
            anchors.centerIn: parent
            visible: root.windows.length === 0
            name: "plus"
            size: 26
            color: Theme.muted
            weight: 1.3
        }

        Repeater {
            model: root.windows

            WindowPreview {
                view: root.view
                factor: root.factor
            }
        }
    }

    Row {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        spacing: 7

        Rectangle {
            anchors.verticalCenter: parent.verticalCenter
            visible: root.current
            width: 6
            height: 6
            radius: 3
            color: Theme.accent
        }

        Txt {
            kind: root.current ? "body" : "dim"
            font.weight: root.current ? Font.DemiBold : Font.Normal
            text: root.workspace && root.workspace.name !== String(root.workspaceId) ? root.workspace.name : "Espace " + root.workspaceId
        }
    }
}
