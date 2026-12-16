pragma ComponentBehavior: Bound
import QtQuick
import qs.services

// Exclusive choice between a few options: [{ id, name, icon? }].
Rectangle {
    id: root

    property var options: []
    property var value
    property bool stretch: false
    signal chosen(var id)

    implicitWidth: row.implicitWidth + 6
    implicitHeight: 32
    radius: Theme.radius
    color: Theme.card
    border.width: 1
    border.color: Theme.line
    opacity: enabled ? 1 : 0.4

    Row {
        id: row

        x: 3
        y: 3

        Repeater {
            model: root.options

            Rectangle {
                id: option

                required property var modelData
                readonly property bool selected: modelData.id === root.value

                width: root.stretch ? (root.width - 6) / root.options.length : content.implicitWidth + 24
                height: root.height - 6
                radius: Theme.radius - 2
                color: selected ? Theme.accent : "transparent"
                activeFocusOnTab: true
                border.width: activeFocus ? 1 : 0
                border.color: Theme.fgDim
                Accessible.role: Accessible.RadioButton
                Accessible.name: modelData.name
                Accessible.checked: selected
                Keys.onSpacePressed: root.chosen(modelData.id)
                Keys.onReturnPressed: root.chosen(modelData.id)

                HoverFill {
                    area: area
                    visible: !option.selected
                }

                Row {
                    id: content

                    anchors.centerIn: parent
                    spacing: 7

                    Icon {
                        visible: Boolean(option.modelData.icon)
                        anchors.verticalCenter: parent.verticalCenter
                        name: option.modelData.icon || "check"
                        size: 15
                        color: option.selected ? Theme.accentFg : Theme.fgDim
                    }

                    Txt {
                        anchors.verticalCenter: parent.verticalCenter
                        visible: text !== ""
                        text: option.modelData.name
                        color: option.selected ? Theme.accentFg : Theme.fg
                        font.weight: Font.Medium
                        size: 12
                    }
                }

                MouseArea {
                    id: area

                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.chosen(option.modelData.id)
                }
            }
        }
    }
}
