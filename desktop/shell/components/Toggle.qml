import QtQuick
import qs.services

Item {
    id: root

    property bool checked: false
    property string label: ""
    signal toggled(bool on)

    implicitWidth: 40
    implicitHeight: 23
    opacity: enabled ? 1 : 0.4
    activeFocusOnTab: true
    Accessible.role: Accessible.CheckBox
    Accessible.name: label
    Accessible.checked: checked
    Accessible.onToggleAction: toggled(!checked)
    Keys.onSpacePressed: toggled(!checked)
    Keys.onReturnPressed: toggled(!checked)

    Rectangle {
        anchors.fill: parent
        radius: height / 2
        color: root.checked ? Theme.accent : Theme.cardActive
        border.width: root.activeFocus ? 1 : 0
        border.color: Theme.fgDim

        Behavior on color {
            ColorAnimation {
                duration: Theme.fast
            }
        }
    }

    Rectangle {
        width: 17
        height: 17
        radius: 8.5
        y: 3
        x: root.checked ? parent.width - width - 3 : 3
        color: root.checked ? Theme.accentFg : Theme.fgDim

        Behavior on x {
            NumberAnimation {
                duration: Theme.fast
                easing.type: Easing.OutCubic
            }
        }
    }

    MouseArea {
        anchors.fill: parent
        cursorShape: Qt.PointingHandCursor
        onClicked: root.toggled(!root.checked)
    }
}
