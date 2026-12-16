import QtQuick
import Quickshell.Widgets
import qs.services

// Rounded picture with a glyph fallback while there is nothing to show.
ClippingRectangle {
    id: root

    property string source: ""
    property string fallback: "music"
    property int decode: Math.ceil(Math.max(width, height) * 2)
    readonly property bool ready: image.status === Image.Ready

    radius: Theme.radius
    color: Theme.card

    Icon {
        anchors.centerIn: parent
        visible: !root.ready
        name: root.fallback
        size: Math.min(root.width, root.height) * 0.4
        color: Theme.muted
    }

    Image {
        id: image

        anchors.fill: parent
        source: root.source
        visible: root.ready
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        sourceSize: Qt.size(root.decode, root.decode)
    }
}
