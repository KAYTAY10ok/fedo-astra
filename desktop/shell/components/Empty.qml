import QtQuick
import qs.services

// Centred placeholder for lists that have nothing to show.
Column {
    id: root

    property string icon: "info"
    property string text: ""
    property string detail: ""
    property real maxWidth: parent && parent.width > 40 ? Math.min(360, parent.width - 16) : 360

    spacing: 8

    Icon {
        anchors.horizontalCenter: parent.horizontalCenter
        name: root.icon
        size: 30
        color: Theme.muted
        weight: 1.4
    }

    Txt {
        anchors.horizontalCenter: parent.horizontalCenter
        width: Math.min(implicitWidth, root.maxWidth)
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.Wrap
        kind: "dim"
        text: root.text
    }

    Txt {
        anchors.horizontalCenter: parent.horizontalCenter
        visible: text !== ""
        width: Math.min(implicitWidth, root.maxWidth)
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.Wrap
        kind: "caption"
        color: Theme.muted
        text: root.detail
    }
}
