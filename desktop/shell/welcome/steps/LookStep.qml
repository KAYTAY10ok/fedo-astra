pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components
import "../../controlcenter/parts"

Step {
    id: root

    Component.onCompleted: Profiles.refresh()

    Banner {
        visible: Profiles.error !== ""
        width: parent.width
        kind: "danger"
        text: Profiles.error
    }

    Grid {
        id: grid

        width: parent.width
        columns: 3
        spacing: 14

        Repeater {
            model: Profiles.list

            Item {
                id: tile

                required property var modelData
                readonly property bool current: modelData.id === Profiles.current
                readonly property bool busy: Cli.isBusy("profile-" + modelData.id)

                width: (grid.width - grid.spacing * 2) / 3
                height: picture.height + 54
                activeFocusOnTab: true
                Accessible.role: Accessible.RadioButton
                Accessible.name: modelData.name
                Accessible.checked: current
                Keys.onReturnPressed: choose()
                Keys.onSpacePressed: choose()

                function choose(): void {
                    if (!current && !busy)
                        Profiles.apply(modelData.id, null);
                }

                ProfilePreview {
                    id: picture

                    width: parent.width
                    height: Math.round(width * 9 / 16)
                    profileId: tile.modelData.id
                }

                Rectangle {
                    anchors.fill: picture
                    anchors.margins: -3
                    radius: picture.radius + 3
                    color: "transparent"
                    border.width: tile.current ? 2 : tile.activeFocus || area.containsMouse ? 1 : 0
                    border.color: tile.current ? Theme.accent : Theme.fgDim
                }

                Rectangle {
                    anchors.fill: picture
                    visible: tile.busy
                    radius: picture.radius
                    color: Theme.scrim

                    Spinner {
                        anchors.centerIn: parent
                        size: 22
                    }
                }

                Column {
                    anchors.top: picture.bottom
                    anchors.topMargin: 9
                    width: parent.width
                    spacing: 2

                    Txt {
                        width: parent.width
                        font.weight: tile.current ? Font.DemiBold : Font.Normal
                        text: tile.modelData.name
                    }

                    Txt {
                        width: parent.width
                        kind: "caption"
                        text: tile.modelData.description
                    }
                }

                MouseArea {
                    id: area

                    anchors.fill: parent
                    enabled: !tile.current && !tile.busy
                    hoverEnabled: true
                    cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                    onClicked: tile.choose()
                }
            }
        }
    }
}
