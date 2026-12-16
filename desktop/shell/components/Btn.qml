import QtQuick
import qs.services

// Text button. kind: "normal", "primary", "ghost" or "danger".
Item {
    id: root

    property string text: ""
    property string icon: ""
    property string kind: "normal"
    property bool busy: false
    property int alignment: Qt.AlignHCenter
    property real size: 34
    readonly property color ink: kind === "primary" ? Theme.accentFg : kind === "danger" ? Theme.danger : Theme.fg
    signal clicked

    implicitWidth: row.implicitWidth + (text === "" ? 16 : 30)
    implicitHeight: size
    enabled: !busy
    opacity: enabled || busy ? 1 : 0.4
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: text
    Accessible.onPressAction: clicked()
    Keys.onReturnPressed: clicked()
    Keys.onSpacePressed: clicked()

    Rectangle {
        id: face

        anchors.fill: parent
        radius: Theme.radius
        color: root.kind === "primary" ? Theme.accent : root.kind === "danger" ? Theme.alpha(Theme.danger, 0.12) : root.kind === "ghost" ? "transparent" : Theme.card
        border.width: root.kind === "primary" || (root.kind === "ghost" && !root.activeFocus) ? 0 : 1
        border.color: root.activeFocus ? Theme.fgDim : root.kind === "danger" ? Theme.alpha(Theme.danger, 0.4) : Theme.line

        HoverFill {
            area: area
        }
    }

    Row {
        id: row

        spacing: 8
        anchors.verticalCenter: parent.verticalCenter
        x: root.alignment === Qt.AlignLeft ? 12 : (root.width - width) / 2

        Spinner {
            anchors.verticalCenter: parent.verticalCenter
            visible: root.busy
            size: 14
            color: root.ink
        }

        Icon {
            anchors.verticalCenter: parent.verticalCenter
            visible: root.icon !== "" && !root.busy
            name: root.icon || "check"
            size: 16
            color: root.ink
        }

        Txt {
            anchors.verticalCenter: parent.verticalCenter
            visible: root.text !== ""
            text: root.text
            color: root.ink
            font.weight: root.kind === "primary" ? Font.DemiBold : Font.Medium
        }
    }

    MouseArea {
        id: area

        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: root.clicked()
    }
}
