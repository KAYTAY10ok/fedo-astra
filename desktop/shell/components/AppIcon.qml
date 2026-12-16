import QtQuick
import qs.services

// Themed application icon, with the first letter of the name when the theme has none.
Item {
    id: root

    property string source: ""
    property string name: ""
    property real size: 32

    implicitWidth: size
    implicitHeight: size

    Image {
        id: image

        anchors.fill: parent
        source: root.source
        sourceSize: Qt.size(Math.ceil(root.size * 2), Math.ceil(root.size * 2))
        fillMode: Image.PreserveAspectFit
        asynchronous: true
        smooth: true
    }

    Rectangle {
        anchors.fill: parent
        visible: image.status !== Image.Ready && image.status !== Image.Loading
        radius: root.size * 0.24
        color: Theme.surfaceAlt
        border.width: 1
        border.color: Theme.line

        Txt {
            anchors.centerIn: parent
            size: Math.round(root.size * 0.42)
            font.weight: Font.DemiBold
            text: root.name.charAt(0).toUpperCase() || "?"
        }
    }
}
