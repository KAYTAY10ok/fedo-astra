pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components
import Quickshell.Hyprland

Tile {
    id: root

    readonly property var spaces: Hyprland.workspaces.values.filter(w => w.id > 0)

    icon: "overview"
    title: "Espaces de travail"

    Row {
        id: row

        anchors.fill: parent
        spacing: 8

        Repeater {
            model: root.spaces.slice(0, Math.max(1, Math.floor((root.body.width + 8) / 52)))

            Rectangle {
                id: space

                required property var modelData
                readonly property int windows: modelData.toplevels.values.length

                width: Math.min(96, (row.width - 8 * (Math.min(root.spaces.length, Math.floor((root.body.width + 8) / 52)) - 1)) / Math.min(root.spaces.length, Math.floor((root.body.width + 8) / 52)))
                height: row.height
                radius: Theme.radius
                color: modelData.active ? Theme.accent : Theme.card
                border.width: 1
                border.color: Theme.line

                Column {
                    anchors.centerIn: parent
                    spacing: 5

                    Txt {
                        anchors.horizontalCenter: parent.horizontalCenter
                        size: 15
                        font.weight: Font.DemiBold
                        color: space.modelData.active ? Theme.accentFg : Theme.fg
                        text: space.modelData.name
                    }

                    Row {
                        anchors.horizontalCenter: parent.horizontalCenter
                        visible: space.windows > 0 && space.height > 44
                        spacing: 3

                        Repeater {
                            model: Math.min(5, space.windows)

                            Rectangle {
                                width: 4
                                height: 4
                                radius: 2
                                color: space.modelData.active ? Theme.accentFg : Theme.fgDim
                            }
                        }
                    }
                }

                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: Hypr.focusWorkspace(space.modelData.name)
                }
            }
        }
    }

    Txt {
        anchors.centerIn: parent
        visible: root.spaces.length === 0
        kind: "caption"
        text: "Hyprland n'est pas joignable."
    }
}
