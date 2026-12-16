import QtQuick
import qs.services

Item {
    id: root

    required property string icon
    property string tip: ""
    property real size: 32
    property real iconSize: Math.round(size * 0.54)
    property bool active: false
    property bool filled: false
    property bool danger: false
    property color tint: Theme.fg
    readonly property bool hovered: area.containsMouse
    signal clicked
    signal secondaryClicked

    implicitWidth: size
    implicitHeight: size
    opacity: enabled ? 1 : 0.35
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: tip
    Accessible.onPressAction: clicked()
    Keys.onReturnPressed: clicked()
    Keys.onSpacePressed: clicked()

    Rectangle {
        anchors.fill: parent
        radius: height / 2
        color: root.active ? Theme.accent : root.danger ? Theme.danger : root.filled ? Theme.card : "transparent"
        border.width: root.activeFocus || root.filled ? 1 : 0
        border.color: root.activeFocus ? Theme.fgDim : Theme.line

        HoverFill {
            area: area
        }
    }

    Icon {
        anchors.centerIn: parent
        name: root.icon
        size: root.iconSize
        color: root.active ? Theme.accentFg : root.danger ? Theme.bg : root.tint
    }

    MouseArea {
        id: area

        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        onClicked: mouse => mouse.button === Qt.RightButton ? root.secondaryClicked() : root.clicked()
    }

    Tip {
        text: root.tip
        shown: area.containsMouse && !area.pressed
    }
}
