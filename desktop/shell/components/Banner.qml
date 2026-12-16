import QtQuick
import qs.services

// Inline message. kind: "info", "warning", "danger" or "ok".
Rectangle {
    id: root

    property string kind: "info"
    property string text: ""
    readonly property color tone: kind === "danger" ? Theme.danger : kind === "warning" ? Theme.warning : kind === "ok" ? Theme.ok : Theme.fgDim

    implicitWidth: 300
    implicitHeight: label.implicitHeight + 20
    radius: Theme.radius
    color: Theme.alpha(tone, 0.10)
    border.width: 1
    border.color: Theme.alpha(tone, 0.32)

    Icon {
        x: 12
        y: 11
        name: root.kind === "ok" ? "check" : root.kind === "info" ? "info" : "warning"
        size: 16
        color: root.tone
    }

    Txt {
        id: label

        anchors.left: parent.left
        anchors.right: parent.right
        anchors.leftMargin: 38
        anchors.rightMargin: 12
        anchors.verticalCenter: parent.verticalCenter
        wrapMode: Text.Wrap
        size: 12
        text: root.text
        lineHeight: 1.15
    }
}
