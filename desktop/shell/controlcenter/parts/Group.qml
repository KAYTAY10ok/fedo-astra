import QtQuick
import qs.services
import qs.components

// Titled card holding SettingRow children, or any content when `inset` is set.
Column {
    id: root

    property string title: ""
    property string note: ""
    property int inset: 0
    property alias spacingInside: rows.spacing
    property alias actions: tail.data
    default property alias content: rows.data

    width: parent ? parent.width : 400
    spacing: 8

    Item {
        visible: root.title !== ""
        width: parent.width
        height: Math.max(label.height, tail.height)

        Txt {
            id: label

            x: 4
            anchors.verticalCenter: parent.verticalCenter
            kind: "label"
            text: root.title
        }

        Row {
            id: tail

            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            spacing: 6
        }
    }

    Rectangle {
        visible: rows.height > 0
        width: parent.width
        height: rows.height + root.inset * 2
        radius: Theme.radiusCard
        color: Theme.card
        border.width: 1
        border.color: Theme.line

        Column {
            id: rows

            x: root.inset
            y: root.inset
            width: parent.width - root.inset * 2
        }
    }

    Txt {
        visible: text !== ""
        x: 4
        width: parent.width - 8
        wrapMode: Text.Wrap
        kind: "caption"
        lineHeight: 1.15
        text: root.note
    }
}
