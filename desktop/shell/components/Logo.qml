import QtQuick
import QtQuick.Effects
import qs.services

// Brand mark from branding.conf, tinted with the foreground so that it works in both schemes.
Item {
    id: root

    property real size: 20
    property color color: Theme.fg

    implicitWidth: size
    implicitHeight: size

    Image {
        id: mark

        anchors.fill: parent
        source: Brand.logo ? Paths.fileUrl(Brand.logo) : ""
        sourceSize: Qt.size(Math.ceil(root.size * 2), Math.ceil(root.size * 2))
        fillMode: Image.PreserveAspectFit
        visible: false
        layer.enabled: true
    }

    MultiEffect {
        anchors.fill: parent
        visible: mark.status === Image.Ready
        source: mark
        colorization: 1
        brightness: 1
        colorizationColor: root.color
    }

    Icon {
        anchors.fill: parent
        visible: mark.status !== Image.Ready
        name: "noctis"
        size: root.size
        color: root.color
    }
}
