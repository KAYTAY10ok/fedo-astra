import QtQuick
import qs.services
import qs.components

// One setting: label and explanation on the left, its control on the right.
Item {
    id: root

    property string icon: ""
    property string title: ""
    property string detail: ""
    property color detailColor: Theme.fgDim
    property real minimum: 52
    default property alias control: tail.data

    width: parent ? parent.width : 400
    implicitHeight: Math.max(minimum, labels.height + 22, tail.height + 18)
    height: implicitHeight
    opacity: enabled ? 1 : 0.5

    Rectangle {
        visible: root.y > 0
        x: 16
        width: parent.width - 32
        height: 1
        color: Theme.line
    }

    Icon {
        id: glyph

        visible: root.icon !== ""
        x: 16
        anchors.verticalCenter: parent.verticalCenter
        name: root.icon || "check"
        size: 19
        color: Theme.fgDim
    }

    Column {
        id: labels

        anchors.left: parent.left
        anchors.leftMargin: root.icon !== "" ? 48 : 16
        anchors.right: tail.left
        anchors.rightMargin: 18
        anchors.verticalCenter: parent.verticalCenter
        spacing: 3

        Txt {
            width: parent.width
            text: root.title
        }

        Txt {
            width: parent.width
            visible: text !== ""
            wrapMode: Text.Wrap
            kind: "caption"
            color: root.detailColor
            lineHeight: 1.1
            text: root.detail
        }
    }

    Row {
        id: tail

        anchors.right: parent.right
        anchors.rightMargin: 16
        anchors.verticalCenter: parent.verticalCenter
        spacing: 10
    }
}
