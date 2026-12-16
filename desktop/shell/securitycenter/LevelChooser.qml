pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components

// The three security profiles with what each of them does.
Column {
    id: root

    readonly property var icons: ({ "daily": "shield", "secure-network": "shield-check", "lockdown": "shield-lock" })

    spacing: 6
    Component.onCompleted: Security.loadLevels()

    Repeater {
        model: Security.levels

        Rectangle {
            id: level

            required property var modelData
            readonly property bool current: Security.known && modelData.id === Security.level

            width: root.width
            height: text.implicitHeight + 22
            radius: Theme.radius
            color: current ? Theme.cardActive : Theme.card
            border.width: 1
            border.color: current ? Theme.lineStrong : Theme.line
            Accessible.role: Accessible.RadioButton
            Accessible.name: modelData.name
            Accessible.checked: current

            MouseArea {
                id: area

                anchors.fill: parent
                enabled: !level.current && !Cli.isBusy("security")
                hoverEnabled: true
                cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                onClicked: Security.setLevel(level.modelData.id)
            }

            HoverFill {
                area: area
            }

            Icon {
                x: 12
                anchors.verticalCenter: parent.verticalCenter
                size: 22
                name: root.icons[level.modelData.id] || "shield"
                color: level.current ? Theme.fg : Theme.fgDim
            }

            Column {
                id: text

                x: 46
                width: parent.width - 86
                anchors.verticalCenter: parent.verticalCenter
                spacing: 3

                Txt {
                    width: parent.width
                    font.weight: Font.DemiBold
                    text: level.modelData.name
                }

                Txt {
                    width: parent.width
                    visible: text !== ""
                    kind: "caption"
                    wrapMode: Text.Wrap
                    text: level.modelData.description
                }
            }

            Icon {
                anchors.right: parent.right
                anchors.rightMargin: 14
                anchors.verticalCenter: parent.verticalCenter
                visible: level.current
                name: "check"
                size: 17
            }
        }
    }
}
